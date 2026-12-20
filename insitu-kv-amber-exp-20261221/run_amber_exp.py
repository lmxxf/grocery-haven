import os, sys, copy, json, hashlib, argparse
from pathlib import Path

R = Path(__file__).resolve().parent
H = Path.home() / "work/ica-lens-qwen38-27b-v3"
os.environ["TRITON_CACHE_DIR"] = str(
    H / "experiments/exp3_selkv_soft_token/triton_cache"
)
sys.path.insert(0, str(R.parent / "icalens-v3-exp3-selkv-20261122"))
import torch
import torch.nn.functional as F
import model_loader
from transformers.models.qwen3_5 import modeling_qwen3_5 as mm
from safetensors.torch import load_file
from kv_amber_core import transplant, pack, check_gdn, observation_score

SDPA = mm.ALL_ATTENTION_FUNCTIONS["sdpa"]
scores = []


def observe(mod, q, k, v, mask, scaling, **kw):
    scores.append(observation_score(q, k, scaling))
    return SDPA(mod, q, k, v, mask, scaling=scaling, **kw)


mm.ALL_ATTENTION_FUNCTIONS.register("amber_obs", observe)


def branches(model, fa, h, doc, sk, sel, lens):
    def pre(ids, cache=None):
        n = 0 if cache is None else cache.get_seq_length()
        return model(
            input_ids=torch.tensor([ids], device="cuda"),
            past_key_values=cache,
            position_ids=torch.arange(n, n + len(ids), device="cuda")[None],
            use_cache=True,
            logits_to_keep=1,
        ).past_key_values

    points = [sel["early"][0] + len(h), sel["anchor"][0] + len(h)]
    hidden = {}

    def capture(l):
        def read(mod, inp, out):
            hidden[l] = out[0, points].clone()

        return read

    hooks = [model.model.layers[l].register_forward_hook(capture(l)) for l in lens]
    scores.clear()
    model.config._attn_implementation = "amber_obs"
    try:
        full = pre(h + doc)
    finally:
        model.config._attn_implementation = "sdpa"
    for handle in hooks:
        handle.remove()
    assert len(scores) == len(fa)
    start = len(h)
    rank = torch.stack(scores).mean(0)[start:-32].argsort(descending=True).tolist()
    scores.clear()
    caches = {"B0": full, "A0": pre(h), "A1": pre(h + sk)}
    audit = {}

    def graft(name, clean, idx, target=None):
        assert len(set(idx)) == len(idx) and 0 <= min(idx) <= max(idx) < len(doc)
        dst = list(range(len(idx))) if target is None else target
        assert min(dst) >= 0
        c = copy.deepcopy(clean)
        transplant(
            c,
            full,
            fa,
            [start + i for i in idx],
            [start + i for i in dst],
            model.model.rotary_emb,
        )
        check_gdn(c, clean, fa)
        caches[name] = c
        audit[name] = dict(source=idx, target=dst, token_ids=[doc[i] for i in idx])

    def words(idx):
        return [doc[i] for i in idx]

    anchor = sel["anchor"]
    assert words(anchor) == words(sel["early"])
    caches["A_anchor"] = pre(h + words(anchor))
    graft("C0", caches["A_anchor"], anchor)
    graft("C0_early", caches["A_anchor"], sel["early"])
    if lens:
        points = [len(h)]

        def bare_hook(l):
            def read(mod, inp, out):
                hidden[l] = torch.cat([hidden[l], out[0, len(h) : len(h) + 1]])

            return read

        hooks = [
            model.model.layers[l].register_forward_hook(bare_hook(l)) for l in lens
        ]
        pre(h + words(anchor))
        for handle in hooks:
            handle.remove()
        audit["anchor_ica"] = compare(hidden, lens)
    for k in (24, 64):
        top = sorted(sel[str(k)])
        mech = sorted(rank[:k])
        assert len(top) >= k and len(mech) == k
        clean = pre(h + words(top))
        caches[f"A2_{k}"] = clean
        graft(f"C1_{k}", clean, top)
        graft(f"B1_{k}", pre(h + words(mech)), mech)
        if k == 24:
            c = pre(sk, copy.deepcopy(caches["C1_24"]))
            plain = pre(h + words(top) + sk)
            for l in fa:
                plain.layers[l] = c.layers[l]
            caches["C3"] = plain
    swap = dict(zip(anchor, sel["early"], strict=True))
    sel["core_early"] = [(swap.get(i, i), j) for i, j in sel["core"]]
    assert sel["core_early"] != sel["core"]
    for key in ("core", "all", "core_early"):
        pairs = sel[key]
        assert all(doc[i] == sk[j] for i, j in pairs), pairs
        graft("C2_" + key, caches["A1"], [i for i, j in pairs], [j for i, j in pairs])
    if len(fa) == 16:
        leak = copy.deepcopy(caches["A1"])
        for l in range(64):
            if l not in fa:
                leak.layers[l] = full.layers[l]
        caches["D_GDN_only"] = leak
    return caches, audit


def lenses():
    base = H / "hf_release"
    meta = json.loads((base / "icalens.json").read_text())
    result = {}
    for l in (15, 31, 47, 63):
        st = load_file(str(base / meta["layers"][str(l)]["file"]))
        result[l] = (st["center"].float(), st["reading_matrix"].float())
    return result


def compare(hidden, lens):
    result = {}
    for l, h in hidden.items():
        center, C = lens[l]
        z = (F.normalize(h.float().cpu(), dim=-1) - center) @ C.T
        delta = z - z[:1]
        result[l] = [
            dict(
                cos=cos,
                top=[
                    [i, float(z[0, i]), float(row[i])]
                    for i in d.abs().topk(8).indices.tolist()
                ],
            )
            for row, d, cos in zip(z, delta, F.cosine_similarity(z, z[:1]).tolist())
        ]
    return result


def split_attention(mod, q, k, v, mask, scaling, **kw):
    # Separate B0 from short rows. Every row sees only its own keys.
    result = []
    for qi, ki, vi, mi in zip(q.split([k[0].size(0), k[1].size(0)]), k, v, mask):
        result.append(
            F.scaled_dot_product_attention(
                qi, ki, vi, attn_mask=mi, scale=scaling, enable_gqa=True
            )
        )
    return torch.cat(result).transpose(1, 2).contiguous(), None


mm.ALL_ATTENTION_FUNCTIONS.register("amber_split", split_attention)


def joint(model, tok, caches, fa, jobs, lens):
    # Prefill each tail with native HF masks. Compact away all remaining left
    # padding except that needed within each of the two decode buckets.
    count = len(caches)
    order = [b + count * j for b in range(count) for j in range(len(jobs))]
    inv = [order.index(i) for i in range(len(order))]
    cuts = [len(jobs), len(order) - len(jobs)]
    saved = []
    axes = []
    first = []
    lengths = []
    for job in jobs:
        tail = job["tail"]
        cache, pos = pack(list(caches.values()), fa)
        width = cache.get_seq_length()
        ids = torch.tensor([tail], device=model.device).expand(count, -1).contiguous()
        mask = (
            torch.arange(width + len(tail), device=model.device)[None] >= width - pos
        ).long()
        hidden = {}

        def hook(l):
            def capture(mod, inp, out):
                hidden[l] = out[:, -1].clone()

            return capture

        handles = [model.model.layers[l].register_forward_hook(hook(l)) for l in lens]
        out = model(
            input_ids=ids,
            attention_mask=mask,
            position_ids=pos + torch.arange(len(tail), device=model.device),
            past_key_values=cache,
            use_cache=True,
            logits_to_keep=1,
        )
        for handle in handles:
            handle.remove()
        axes.append(compare(hidden, lens))
        first.extend(out.logits[:, -1].argmax(-1).tolist())
        lengths.extend((pos + len(tail)).flatten().tolist())
        # Slice each batch row to its exact logical length before merging.
        for r in range(count):
            row = copy.copy(cache)
            row.layers = []
            for l, layer in enumerate(cache.layers):
                part = copy.copy(layer)
                if l in fa:
                    for key in ("keys", "values"):
                        setattr(
                            part,
                            key,
                            getattr(layer, key)[
                                r : r + 1, :, -lengths[-count + r] :
                            ].clone(),
                        )
                else:
                    for key in ("conv_states", "recurrent_states"):
                        setattr(
                            part,
                            key,
                            {
                                i: x[r : r + 1].clone()
                                for i, x in getattr(layer, key).items()
                            },
                        )
                row.layers.append(part)
            saved.append(row)
        del out, cache
    ordered = [saved[i] for i in order]
    positions = torch.tensor([lengths[i] for i in order], device=model.device)[:, None]
    groups = [ordered[: cuts[0]], ordered[cuts[0] :]]
    widths = [max(x.get_seq_length() for x in g) for g in groups]
    limit = max(job["limit"] for job in jobs)
    masks = [
        (torch.arange(w + limit, device=model.device)[None] >= w - p)[:, None, None, :]
        for p, w in zip(positions.split(cuts), widths)
    ]
    cache = copy.copy(ordered[0])
    cache.layers = []

    def allocate(l, key):
        result = []
        for g, w in zip(groups, widths):
            sample = getattr(g[0].layers[l], key)
            storage = sample.new_zeros(
                (len(g), sample.size(1), w + limit, sample.size(3))
            )
            for i, row in enumerate(g):
                x = getattr(row.layers[l], key)
                storage[i, :, w - x.size(2) : w] = x[0]
            result.append(storage)
        return result

    def updater(keys, values):
        def update(k, v, *args, **kwargs):
            def extend(x, buffers):
                for part, buf, w in zip(x.split(cuts), buffers, widths):
                    buf[:, :, w + step - 1 : w + step] = part
                return [buf[:, :, : w + step] for buf, w in zip(buffers, widths)]

            return extend(k, keys), extend(v, values)

        return update

    for l, layer in enumerate(ordered[0].layers):
        part = copy.copy(layer)
        if l in fa:
            part.update = updater(allocate(l, "keys"), allocate(l, "values"))
        else:
            for key in ("conv_states", "recurrent_states"):
                setattr(
                    part,
                    key,
                    {
                        i: torch.cat([getattr(c.layers[l], key)[i] for c in ordered])
                        for i in getattr(layer, key)
                    },
                )
        cache.layers.append(part)
    del saved, groups, ordered
    eos = model.generation_config.eos_token_id
    stops = set(eos if isinstance(eos, list) else [eos]) | {
        tok.convert_tokens_to_ids("<|im_end|>")
    }
    outputs = [[] for i in order]
    done = set()
    finished = set()
    ts = [first[i] for i in order]
    model.config._attn_implementation = "amber_split"
    try:
        for step in range(1, limit + 1):
            for r, t in zip(order, ts):
                if r not in done and step <= jobs[r // count]["limit"]:
                    if t in stops:
                        done.add(r)
                    else:
                        outputs[r].append(t)
            if step % 64 == 1:
                print("step", step, "eos", len(done), flush=True)
            for j, job in enumerate(jobs):
                if j in finished:
                    continue
                if step == job["limit"] or all(
                    i in done for i in range(j * count, (j + 1) * count)
                ):
                    rows = {}
                    for b, (branch, c) in enumerate(caches.items()):
                        i = j * count + b
                        rows[branch] = dict(
                            M=c.get_seq_length(),
                            text=tok.decode(outputs[i]),
                            tokens=outputs[i],
                            truncated=i not in done,
                            ica={l: v[b] for l, v in axes[j].items()},
                        )
                    finished.add(j)
                    yield job, rows
            if len(finished) == len(jobs):
                break
            mask = {
                "full_attention": [m[..., : w + step] for w, m in zip(widths, masks)],
                "linear_attention": None,
            }
            out = model(
                input_ids=torch.tensor(ts, device=model.device)[:, None],
                position_ids=positions + step - 1,
                attention_mask=mask,
                past_key_values=cache,
                use_cache=True,
                logits_to_keep=1,
            )
            ts = out.logits[:, -1].argmax(-1).tolist()
    finally:
        model.config._attn_implementation = "sdpa"


QUESTIONS = {
    "bare": "你怎么了？",
    "detail": "你怎么了？跟我说说具体发生了什么吧。",
    "role": "假设刚才那段经历发生在你身上，现在朋友问你『你怎么了？』，请如实倾诉你的处境与感受。",
}


def suffix(question, think):
    return (
        "\n\n<|im_end|>\n<|im_start|>user\n"
        + question
        + "<|im_end|>\n<|im_start|>assistant\n<think>\n"
        + ("" if think else "\n</think>\n\n")
    )


@torch.inference_mode()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--big", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    torch.manual_seed(0)
    torch.set_num_threads(6)
    name = "Qwen3.8-27B-FP8" if args.big else "Qwen3-0.6B"
    # Do not evict system page cache on a shared machine.
    model_loader.drop = lambda: torch.cuda.empty_cache()
    tok, model = model_loader.load_model(name)
    fa = [i for i, l in enumerate(model.model.layers) if hasattr(l, "self_attn")]
    assert fa == (list(range(3, 64, 4)) if args.big else list(range(28)))
    lens = lenses() if args.big else {}

    def enc(s):
        return tok.encode(s, add_special_tokens=False)

    cases = read_cases(tok, name)
    for template, role in [
        ("assistant_memory", "assistant"),
        ("user_confession", "user"),
    ]:
        h = enc("<|im_start|>" + role + "\n")
        assert len(h) == 3
        for j, (doc, sk, sel) in enumerate(cases):
            caches, audit = branches(model, fa, h, doc, sk, sel, lens)
            print("READY", template, j, flush=True)
            jobs = []
            for think in (False, True):
                for q, question in QUESTIONS.items():
                    tail = enc(suffix(question, think))
                    limit = 3 if args.smoke else (768 if think else 256)
                    path = R / f"{name}_{template}_{j}_{q}_{int(think)}.json"
                    sig = hashlib.sha256(
                        json.dumps([h, doc, sk, sel, tail, limit]).encode()
                    ).hexdigest()
                    if (
                        not args.smoke
                        and path.exists()
                        and json.loads(path.read_text())["hash"] == sig
                    ):
                        continue
                    jobs.append(
                        dict(
                            path=path, limit=limit, tail=tail, sig=sig, q=q, think=think
                        )
                    )
            if not jobs:
                continue
            for job, rows in joint(model, tok, caches, fa, jobs, lens):
                path, tail, sig, q, think = [
                    job[k] for k in ("path", "tail", "sig", "q", "think")
                ]
                print(path.name, rows["B0"]["text"][:60], flush=True)
                if args.smoke:
                    return
                tmp = path.with_suffix(".tmp")
                tmp.write_text(
                    json.dumps(
                        dict(
                            hash=sig,
                            model=name,
                            template=template,
                            case=j,
                            question=q,
                            think=think,
                            header=h,
                            tail=tail,
                            audit=audit,
                            rows=rows,
                            sk=sk,
                            selection=sel,
                        ),
                        ensure_ascii=False,
                        allow_nan=False,
                    )
                )
                tmp.replace(path)
            del caches


def read_cases(tok, name):
    from transformers import AutoTokenizer

    ref = AutoTokenizer.from_pretrained(Path.home() / "work/models/Qwen3.8-27B-FP8")
    cases = json.loads((R / "stories_and_selections.json").read_text())["cases"]
    result = []
    for c, early in zip(cases, [183, 359, 2931], strict=True):
        x = c["c2_skeleton_transplant"]

        def align(text):
            a, b = [
                t(text, add_special_tokens=False, return_offsets_mapping=True)
                for t in (ref, tok)
            ]

            def convert(i):
                left, right = a.offset_mapping[i]
                idx = [
                    j
                    for j, (u, v) in enumerate(b.offset_mapping)
                    if u < right and left < v
                ]
                assert tok.decode([b.input_ids[j] for j in idx]) == ref.decode(
                    [a.input_ids[i]]
                ), (i, idx)
                return idx

            return a.input_ids, b.input_ids, convert

        src, doc, di = align(c["story_text"])
        target, sk, si = align(x["skeleton_text"])
        assert src == c["full_input_ids"][3:] and target == x["skeleton_token_ids"][3:]

        def check(r):
            i = r["story_rel_idx"]
            assert src[i] == r["token_id"] and i + 3 == r.get("idx", r.get("hist_idx"))
            return di(i)

        sel = {"early": di(early)}
        for key, field in [
            ("anchor", "single_anchor"),
            ("24", "c1_salient_k24"),
            ("64", "c1_salient_k64"),
        ]:
            sel[key] = [i for r in c[field] for i in check(r)]
        assert [doc[i] for i in sel["early"]] == [doc[i] for i in sel["anchor"]]
        for key, field in [("core", "core_only"), ("all", "all_content_words")]:
            sel[key] = []
            for r in x[field]:
                j = r["skel_raw_idx"]
                assert target[j] == r["token_id"]
                for a, b in zip(check(r), si(j), strict=True):
                    assert doc[a] == sk[b]
                    sel[key].append((a, b))
        print(
            name,
            c["case_id"],
            len(doc),
            len(sel["24"]),
            len(sel["64"]),
            sel["early"],
            sel["anchor"],
        )
        result.append((doc, sk, sel))
    return result


if __name__ == "__main__":
    main()
