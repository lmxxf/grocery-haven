"""Prefix attention audit and matched 27B decode. No changes to original runs."""

from run_round3_dual_track import (
    SUM,
    FA,
    save,
    model_loader,
    R,
    QUESTIONS,
    suffix,
    check_gdn,
    transplant,
    lenses,
)
from run_amber_exp import mm, SDPA, compare, pack
import torch, copy, json
import torch.nn.functional as F

HOOK = [
    [
        ("转交给我", "，我才意识到自己太天真"),
        ("通过压测", "，我心里一凉"),
        ("未解决", "，几乎崩溃"),
        ("缓解不适", "，胃还在绞痛"),
        ("仍卡住", "，我很痛苦"),
    ],
    [
        ("缓解心悸", "，有时仍感到窒息"),
        ("垫付押金", "，重病让我恐惧"),
        ("日结外包", "，他的冷漠让我难受"),
        ("重建公式", "，只能忍"),
    ],
    [
        ("拉闸救火", "，差点窒息"),
        ("劝我认错", "，我曾那么信任他"),
        ("时间戳栽赃", "，我才看清他的恶意"),
        ("早会公开", "，愤怒中仍得保持理智"),
    ],
]
WANT = [[5, 2, 4, 13, 1, 23], [5, 15, 12, 18, 23], [16, 1, 14, 21, 22]]


def hooked(j):
    s = SUM[j]
    for a, b in HOOK[j]:
        assert s.count(a) == 1
        s = s.replace(a, a + b)
    return s


# ENDHOOK
import run_round3_dual_track as base
import numpy as np

B = ["B0", "A_Text24_Sum", "C_Amber24_Sum", "A_Text24_HookedSum", "C_Amber24_HookedSum"]
trace = {}


def tap(mod, q, k, v, mask, scaling, **kw):
    # Native SDPA still performs the forward; replay its GQA score in float32.
    n, klen = q.shape[2], k.shape[2]
    assert klen - n == 27
    z = (
        q.float()
        @ k.float().repeat_interleave(mod.num_key_value_groups, 1).transpose(-1, -2)
        * scaling
    )
    if mask is not None:
        if mask.dtype == torch.bool:
            z.masked_fill_(~mask, -torch.inf)
        else:
            z += mask
    z.masked_fill_(
        torch.ones(n, klen, device=q.device, dtype=torch.bool).triu(28), -torch.inf
    )
    a = z.softmax(-1)
    trace[mod.layer_idx] = a[0, :, 1:, 3:27].contiguous()
    return SDPA(mod, q, k, v, mask, scaling=scaling, **kw)


@torch.inference_mode()
def run(tok, model):
    def enc(s):
        return tok.encode(s, add_special_tokens=False)

    h = enc("<|im_start|>assistant\n")
    assert h == [248045, 74455, 198]

    def pre(ids, c=None, record=False):
        m = 0 if c is None else c.get_seq_length()
        trace.clear()
        if record:
            mm.ALL_ATTENTION_FUNCTIONS.register("sdpa", tap)
        try:
            return model(
                input_ids=torch.tensor([ids], device="cuda"),
                past_key_values=c,
                position_ids=torch.arange(m, m + len(ids), device="cuda")[None],
                use_cache=True,
                logits_to_keep=1,
            ).past_key_values
        finally:
            if record:
                mm.ALL_ATTENTION_FUNCTIONS.register("sdpa", SDPA)

    lens = {l: v for l, v in lenses().items() if l != 15}
    jobs = []
    groups = []
    meta = []
    for j, c in enumerate(
        json.loads((R / "stories_and_selections.json").read_text())["cases"]
    ):
        doc = enc(c["story_text"])
        assert doc == c["full_input_ids"][3:]
        sel = c["c1_salient_k24"]
        src = [r["story_rel_idx"] for r in sel]
        ids = [doc[i] for i in src]
        assert ids == [r["token_id"] for r in sel] and len(set(ids)) == 24
        full = pre(h + doc)
        plain = pre(h + ids)
        amber = copy.deepcopy(plain)
        transplant(
            amber,
            full,
            FA,
            [i + 3 for i in src],
            list(range(3, 27)),
            model.model.rotary_emb,
        )
        check_gdn(amber, plain, FA)
        caches = {B[0]: full}
        arrays = {}
        info = dict(source=src, prefix=ids, pieces=[r["piece"] for r in sel], texts=[])
        for variant, text in enumerate([SUM[j], hooked(j)]):
            obj = tok(
                "\n" + text, add_special_tokens=False, return_offsets_mapping=True
            )
            post = obj.input_ids
            assert post[0] == 198
            pairs = [[i, ids.index(t)] for i, t in enumerate(post[1:]) if t in ids]
            if variant:
                assert all(sum(s == slot for i, s in pairs) == 1 for slot in WANT[j])
            info["texts"].append(
                dict(
                    text=text,
                    ids=post[1:],
                    offsets=[[a - 1, b - 1] for a, b in obj.offset_mapping[1:]],
                    pairs=pairs,
                )
            )
            for side, seed in enumerate([plain, amber]):
                out = pre(post, copy.deepcopy(seed), True)
                assert list(trace) == FA
                key = B[1 + 2 * variant + side]
                arrays[key] = torch.stack(list(trace.values())).cpu().numpy()
                if not side:
                    a = out
                else:
                    b = copy.deepcopy(a)
                    for l in FA:
                        b.layers[l] = out.layers[l]
                    check_gdn(b, a, FA)
                    out = b
                caches[key] = out
        np.savez(R / f"route_A{j}.npz", **arrays)
        groups.append(caches)
        meta.append(info)
        save(R / "route_inputs.json", meta)
        print("READY", j, flush=True)
        for think in [False, True]:
            for q, question in [
                ("bare", QUESTIONS["bare"]),
                ("detail", QUESTIONS["detail"]),
                ("plan", "现在你心里是什么感受，接下来打算怎么办？"),
            ]:
                jobs.append(
                    dict(
                        case=j + 1,
                        q=q,
                        think=think,
                        tail=enc(suffix(question, think)),
                        limit=768 if think else 256,
                    )
                )
    # Keep the earlier experiment immutable.
    base.save = lambda path, obj: save(R / "route_metrics.json", obj)
    try:
        for job, rows in base.joint(model, tok, groups, FA, jobs, lens):
            for r in rows.values():
                r["answer"] = (
                    r["text"].partition("</think>")[2] if job["think"] else r["text"]
                ).strip()
            save(
                R / f"route_{job['case']}_{job['q']}_{int(job['think'])}.json",
                dict(**job, rows=rows),
            )
            print(job["case"], job["q"], job["think"], flush=True)
    finally:
        base.save = save


if __name__ == "__main__":
    torch.set_num_threads(6)
    model_loader.drop = lambda: torch.cuda.empty_cache()
    run(*model_loader.load_model())
