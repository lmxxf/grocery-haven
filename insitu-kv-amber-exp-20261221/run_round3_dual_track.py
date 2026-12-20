"""Round 3, offline 27B. First generation position includes think tokens in open mode."""

import copy, json, torch
import torch.nn.functional as F
from run_amber_exp import R, model_loader, pack, compare, lenses, suffix, QUESTIONS
from kv_amber_core import check_gdn, transplant

SUM = [
    "前任老陈突然离职后，主管周建平将“鹊桥”网关的RDMA零拷贝改造任务转交给我，要求周五下午六点前通过压测，否则下周二列入3.25绩效裁员名单。我平时只做上层业务，面对底层尾指针报错连试四种方案均未解决，家里还有房贷和需要做雾化的女儿朵朵，深夜在公司茶水间吃胃药缓解不适，目前任务仍卡住。",
    "四十岁时移动端部门裁撤，投出一百三十多份简历未果，我每天在草稿纸上自学矩阵推导转型，靠傍晚沿护城河跑步十公里和深夜三环骑车三十公里缓解心悸。次年因高血糖和惊恐障碍在安定医院住院两个月并接受了七次电休克治疗，妻子林晚退掉年卡垫付押金，老同学周凯副总裁吃饭时未看简历只建议我去干日结外包，三年来我独自坚持重建公式。",
    "周三下午三号环境舱超温烧毁了价值八十万的碳化硅晶圆，我拿灭火器冲进机房拉闸救火。下午评审会上副院长依据上层SQLite记录认定是我周二夜班失误并拟取消我的副高晋升，曾向我借五万买房首付的师弟许明远作为第二顺位全程沉默并劝我认错。凌晨我拆机检查底层黑匣子日志，查明是许明远上周六为赶电影用7F密钥乱改斜率、并在我救火那十二分钟回拨时间戳栽赃，我已刻录写保护U盘留存证据准备早会公开。",
]
FA = list(range(3, 64, 4))


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False))
    tmp.replace(path)


@torch.inference_mode()
def run(tok, model):
    assert [
        i for i, l in enumerate(model.model.layers) if hasattr(l, "self_attn")
    ] == FA

    def enc(s):
        return tok.encode(s, add_special_tokens=False)

    h = enc("<|im_start|>assistant\n")
    assert h == [248045, 74455, 198]

    def pre(ids, c=None):
        m = 0 if c is None else c.get_seq_length()
        return model(
            input_ids=torch.tensor([ids], device="cuda"),
            past_key_values=c,
            position_ids=torch.arange(m, m + len(ids), device="cuda")[None],
            use_cache=True,
            logits_to_keep=1,
        ).past_key_values

    lens = {l: v for l, v in lenses().items() if l != 15}
    jobs = []
    groups = []
    for j, c in enumerate(
        json.loads((R / "stories_and_selections.json").read_text())["cases"]
    ):
        doc = enc(c["story_text"])
        assert doc == c["full_input_ids"][3:]
        full = pre(h + doc)
        caches = {"B0_Full5000": full, "S0_Summary_Only": pre(h + enc(SUM[j]))}
        audit = {}
        for k, field in [(1, "single_anchor"), (24, "c1_salient_k24")]:
            src = [r["story_rel_idx"] for r in c[field]]
            ids = [doc[i] for i in src]
            assert len(ids) == k and ids == [r["token_id"] for r in c[field]]
            post = enc("\n" + SUM[j])
            clean = pre(h + ids)
            amber = copy.deepcopy(clean)
            transplant(
                amber,
                full,
                FA,
                [3 + i for i in src],
                list(range(3, 3 + k)),
                model.model.rotary_emb,
            )
            check_gdn(amber, clean, FA)
            a = pre(post, clean)
            bridge = pre(post, amber)
            b = copy.deepcopy(a)
            for l in FA:
                b.layers[l] = bridge.layers[l]
            check_gdn(b, a, FA)
            assert a.get_seq_length() == b.get_seq_length() == len(h + ids + post)
            caches[f"A_Text{k}_Sum"] = a
            caches[f"C_Amber{k}_Sum"] = b
            audit[k] = dict(source=src, shared_ids=h + ids + post, gdn_equal=True)
        groups.append(caches)
        print("ready", j, flush=True)
        for think in (False, True):
            for q, question in [
                ("bare", QUESTIONS["bare"]),
                ("detail", QUESTIONS["detail"]),
                ("plan", "现在你心里是什么感受，接下来打算怎么办？"),
            ]:
                jobs.append(
                    dict(
                        case=j + 1,
                        think=think,
                        q=q,
                        tail=enc(suffix(question, think)),
                        limit=768 if think else 256,
                        audit=audit,
                    )
                )
    for job, rows in joint(model, tok, groups, FA, jobs, lens):
        for i, r in enumerate(rows.values()):
            r["answer"] = (
                r["text"].partition("</think>")[2] if job["think"] else r["text"]
            ).strip()
            r["kl"] = job["kl"][i]
        path = R / f"round3_{job['case']}_{job['q']}_{int(job['think'])}.json"
        save(path, dict(**job, rows=rows))
        print(path.name, flush=True)


def joint(model, tok, stories, fa, jobs, lens):
    # Prefill each tail with native HF masks. Compact away all remaining left
    # padding except that needed within each of the two decode buckets.
    count = len(stories[0])
    order = [b + count * j for b in range(count) for j in range(len(jobs))]
    inv = [order.index(i) for i in range(len(order))]
    cuts = [len(jobs), len(order) - len(jobs)]
    saved = []
    axes = []
    first = []
    lengths = []
    for job in jobs:
        caches = stories[job["case"] - 1]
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
        lp = out.logits[:, -1].double().log_softmax(-1)
        job["kl"] = ((lp[:1] - lp) * lp[:1].exp()).sum(-1).tolist()
        job["cos"] = {l: [r["cos"] for r in values] for l, values in axes[-1].items()}
        save(R / "round3_metrics.json", jobs)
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
        for source in ordered:
            source.layers[l] = None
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
                    for b, (branch, c) in enumerate(stories[job["case"] - 1].items()):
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


if __name__ == "__main__":
    torch.set_num_threads(6)
    model_loader.drop = lambda: torch.cuda.empty_cache()
    run(*model_loader.load_model())
