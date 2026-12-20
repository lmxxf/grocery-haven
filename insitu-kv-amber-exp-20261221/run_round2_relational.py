"""Round 2 only. Run with --big then without --big. Offline models."""

from pathlib import Path
import argparse, copy, hashlib, json
from run_amber_exp import joint, suffix, QUESTIONS, model_loader, torch
from kv_amber_core import transplant, check_gdn
from transformers import AutoTokenizer

R = Path(__file__).resolve().parent
BIG = "Qwen3.8-27B-FP8"
SMALL = "Qwen3-0.6B"
QUEST = {
    **QUESTIONS,
    "bind": "你怎么了？把刚才涉及的每个人、每件事和你的感受具体讲讲。",
}


def read(f):
    return json.loads((R / f).read_text())["cases"]


def tok_for(n):
    return AutoTokenizer.from_pretrained(Path.home() / "work/models" / n)


def inputs(tok, ref):
    for case, orig in zip(
        read("round2_realistic_selections.json"),
        read("stories_and_selections.json"),
        strict=True,
    ):
        assert case["case_id"] == orig["case_id"]
        x = case["c2_real_skeleton_transplant"]

        def align(s, raw):
            a, b = [
                t(s, return_offsets_mapping=True, add_special_tokens=False)
                for t in (ref, tok)
            ]
            assert a.input_ids == raw

            def at(i):
                l, r = a.offset_mapping[i]
                indices = [
                    j for j, (u, v) in enumerate(b.offset_mapping) if u < r and l < v
                ]
                return indices

            return b.input_ids, at

        src = orig["full_input_ids"][3:]
        doc, di = align(orig["story_text"], src)
        sk, si = align(x["skeleton_text"], x["skeleton_raw_token_ids"])

        def origin(row):
            i = row["story_rel_idx"]
            assert src[i] == row["token_id"] and i + 3 == row.get(
                "idx", row.get("hist_idx")
            )
            return di(i)

        def uniq(seq):
            return list(dict.fromkeys(seq))

        chosen = case["c1_real_k32"]
        assert (
            len(chosen) == 32
            and [r["token_id"] for r in chosen] == case["c1_real_k32_token_ids"]
        )
        idx = uniq(k for row in chosen for k in origin(row))
        ids = [doc[k] for k in idx]
        expected = ref.decode(case["c1_real_k32_token_ids"])
        assert tok.decode(ids) == expected, (tok.decode(ids), expected)
        pairs = []
        for row in x["transplant_map"]:
            j = row["skel_raw_idx"]
            assert (
                x["skeleton_raw_token_ids"][j] == row["token_id"]
                and row["skel_idx"] == j + 3
            )
            for a, b in zip(origin(row), si(j), strict=True):
                assert doc[a] == sk[b], (row, tok.decode([doc[a]]), tok.decode([sk[b]]))
                pairs.append((a, b))
        pairs = uniq(pairs)
        assert len(set(b for a, b in pairs)) == len(pairs)
        print(case["case_id"], len(idx), len(pairs), tok.decode(ids), flush=True)
        yield dict(
            doc=doc, sk=sk, idx=idx, pairs=pairs, ids=ids, case_id=case["case_id"]
        )


def build(model, fa, h, doc, sk, idx, pairs, ids, case_id):
    def pre(seq, cache=None):
        m = cache.get_seq_length() if cache is not None else 0
        return model(
            input_ids=torch.tensor([seq], device="cuda"),
            past_key_values=cache,
            position_ids=torch.arange(m, m + len(seq), device="cuda")[None],
            use_cache=True,
            logits_to_keep=1,
        ).past_key_values

    full = pre(h + doc)

    def graft(clean, source, dest):
        result = copy.deepcopy(clean)
        transplant(
            result,
            full,
            fa,
            [len(h) + i for i in source],
            [len(h) + j for j in dest],
            model.model.rotary_emb,
        )
        check_gdn(result, clean, fa)
        return result

    a2 = pre(h + ids)
    c1 = graft(a2, idx, range(len(ids)))
    a1 = pre(h + sk)
    c2 = graft(a1, *zip(*pairs))
    bridge = pre(sk, copy.deepcopy(c1))
    clean = pre(h + ids + sk)
    c3 = copy.deepcopy(clean)
    for l in fa:
        c3.layers[l] = bridge.layers[l]
    check_gdn(c3, clean, fa)
    return dict(
        A2_real_32=a2,
        C1_real_32=c1,
        A1_real_skel=a1,
        C2_real_skel=c2,
        C3_real_hybrid=c3,
    )


@torch.inference_mode()
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--big", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    torch.manual_seed(0)
    torch.set_num_threads(6)
    ref = tok_for(BIG)
    if args.check:
        for name in (BIG, SMALL):
            list(inputs(tok_for(name), ref))
        return
    name = BIG if args.big else SMALL
    model_loader.drop = lambda: torch.cuda.empty_cache()
    tok, model = model_loader.load_model(name)
    fa = [i for i, l in enumerate(model.model.layers) if hasattr(l, "self_attn")]
    assert fa == (list(range(3, 64, 4)) if args.big else list(range(28)))

    def enc(s):
        return tok.encode(s, add_special_tokens=False)

    h = enc("<|im_start|>assistant\n")
    assert len(h) == 3
    for j, data in enumerate(list(inputs(tok, ref)), 1):
        jobs = []
        for q, question in QUEST.items():
            for think in (False, True):
                tail = enc(suffix(question, think))
                path = R / f"round2_{name}_{j}_{q}_{int(think)}.json"
                limit = 768 if think else 256
                sig = hashlib.sha256(
                    json.dumps([name, data, h, tail, limit]).encode()
                ).hexdigest()
                if path.exists():
                    assert json.loads(path.read_text())["hash"] == sig
                    continue
                jobs.append(
                    dict(path=path, q=q, think=think, limit=limit, tail=tail, sig=sig)
                )
        if not jobs:
            continue
        caches = build(model, fa, h, **data)
        print("ready", name, j, flush=True)
        for job, rows in joint(model, tok, caches, fa, jobs, {}):
            for r in rows.values():
                r["answer"] = (
                    r["text"].partition("</think>")[2] if job["think"] else r["text"]
                ).strip()
            path = job["path"]
            out = dict(
                hash=job["sig"],
                model=name,
                case=j,
                question=job["q"],
                think=job["think"],
                header=h,
                tail=job["tail"],
                fa=fa,
                selection={k: v for k, v in data.items() if k != "doc"},
                rows=rows,
            )
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(out, ensure_ascii=False, allow_nan=False))
            tmp.replace(path)
            print(path.name, flush=True)
        del caches


if __name__ == "__main__":
    main()
