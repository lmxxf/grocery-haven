import json, numpy as np, itertools, html, re, hashlib
from pathlib import Path

R = Path(__file__).resolve().parent


def read(f):
    return json.loads((R / f).read_text())


meta = read("route_inputs.json")
jobs = read("route_metrics.json")
B = ["B0", "A_Text24_Sum", "C_Amber24_Sum", "A_Text24_HookedSum", "C_Amber24_HookedSum"]
WANT = [[5, 2, 4, 13, 1, 23], [5, 15, 12, 18, 23], [16, 1, 14, 21, 22]]
SC = [
    [
        ("茶水间 胃药", [0, 1]),
        ("鹊桥 RDMA 零拷贝 压测", range(2, 7)),
        ("周建平 3.25 绩效", [7, 8, 9, 11, 12]),
        ("女儿 朵朵 雾化 房贷", [10, 21, 22, 23]),
        ("尾指针 报错 方案", range(13, 21)),
    ],
    [
        ("移动端 简历 护城河 三环 骑车", range(9)),
        ("安定医院 电休克 林晚 年卡 押金", range(9, 17)),
        ("周凯 副总裁 外包", [17, 18]),
        ("重建 公式", range(19, 24)),
    ],
    [
        ("许明远 五万 师弟 首付", range(3)),
        ("环境舱 晶圆 灭火器", [3, 4]),
        ("副院长 SQLite 副高 晋升", range(5, 11)),
        ("黑匣子 日志 电影 7F 时间戳", range(11, 20)),
        ("写保护 U盘 早会", range(20, 24)),
    ],
]


def stats(a, slots):
    # [pairs,layers,heads,24]
    mass = a.sum(-1)
    hit = a[np.arange(len(slots)), :, :, slots]
    other = (mass - hit) / 23
    ratio = hit.mean(0) / other.mean(0)
    i, h = np.unravel_index(ratio.argmax(), ratio.shape)
    l = hit.mean((0, 2)) / other.mean((0, 2))
    absolute = hit.mean(0)
    u, v = np.unravel_index(absolute.argmax(), absolute.shape)
    return dict(
        n=len(slots),
        mean_hit=hit.mean(),
        mean_other=other.mean(),
        ratio=hit.mean() / other.mean(),
        share=hit.mean() / mass.mean(),
        mean_pair_share=(hit.mean((1, 2)) / mass.mean((1, 2))).mean(),
        top1=(hit == a.max(-1)).mean(),
        avg_top1=(hit.mean((1, 2)) == a.mean((1, 2)).max(-1)).mean(),
        peak=[4 * i + 3, h, ratio[i, h], absolute[i, h]],
        peak_mass=[4 * u + 3, v, absolute[u, v]],
        peak_layer=[4 * l.argmax() + 3, l.max()],
        layer_ratio=l.tolist(),
        head_ratio=ratio.tolist(),
    )


def scene(a, info, words, slots):
    pos = set()
    for word in words.split():
        for m in re.finditer(re.escape(word), info["text"]):
            pos.update(
                i
                for i, (x, y) in enumerate(info["offsets"])
                if x < m.end() and y > m.start()
            )
    pos = sorted(pos - set(i for i, k in info["pairs"]))
    assert pos, words
    x = a[:, :, pos, :].mean((0, 1, 2))
    return dict(
        words=words,
        queries=pos,
        slots=list(slots),
        absolute=x[list(slots)].sum(),
        prefix=x.sum(),
        share=x[list(slots)].sum() / x.sum(),
    )


res = dict(inputs=meta, groups={}, scenes={}, downstream=jobs)
data = [
    {k: v.astype("float64") for k, v in np.load(f"route_A{j}.npz").items()}
    for j in range(3)
]
for b in B[1:]:
    variant = int("Hooked" in b)
    res["scenes"][b] = []
    for j, c in enumerate(meta):
        a = data[j][b]
        info = c["texts"][variant]
        assert (
            a.shape == (16, 24, len(info["ids"]), 24)
            and np.all(a >= 0)
            and a.sum(-1).max() <= 1.00001
        )
        res["scenes"][b].append([scene(a, info, w, s) for w, s in SC[j]])
    for cat in ["all", "added", "existing"] if variant else ["all"]:
        arr = []
        slots = []
        tags = []
        for j, c in enumerate(meta):
            info = c["texts"][variant]
            for i, k in info["pairs"]:
                if (
                    cat == "added"
                    and k not in WANT[j]
                    or cat == "existing"
                    and k in WANT[j]
                ):
                    continue
                assert info["ids"][i] == c["prefix"][k]
                arr.append(data[j][b][:, :, i, :])
                slots.append(k)
                tags.append([j + 1, i, k, c["pieces"][k]])
        agg = stats(np.stack(arr), slots)
        agg["pairs"] = []
        for a, k, tag in zip(arr, slots, tags):
            z = stats(a[None], [k])
            z.pop("head_ratio")
            agg["pairs"].append(dict(tag=tag, **z))
        res["groups"][b + "_" + cat] = agg


def changes(b, c, key):
    def vec(name):
        return np.array(
            [np.mean([s[key] for s in story]) for story in res["scenes"][name]]
        )

    a = vec(b)
    d = vec(c)
    delta = d - a
    flips = np.array(list(itertools.product([-1, 1], repeat=3)))
    return dict(
        A=a.tolist(),
        C=d.tolist(),
        delta=delta.tolist(),
        mean=delta.mean(),
        p=((flips * delta).mean(1) >= delta.mean() - 1e-15).mean(),
    )


res["test"] = {
    B[i]: {k: changes(B[i], B[i + 1], k) for k in ("share", "absolute", "prefix")}
    for i in (1, 3)
}


def metrics(g):
    return np.asarray(
        [[v["kl"]] + [v["cos"][l] for l in ("31", "47", "63")] for v in g]
    )


res["metrics"] = {}
for m in [-1, 0, 1]:
    a = metrics([v for v in jobs if m == -1 or v["think"] == m])
    res["metrics"][m] = dict(
        mean=a.mean(0).tolist(),
        wins={
            B[x] + " vs " + B[y]: (((a[:, :, x] - a[:, :, y]) * [-1, 1, 1, 1]) > 0)
            .sum(0)
            .tolist()
            for x, y in [(4, 2), (4, 3), (2, 1), (3, 1)]
        },
    )
jsonfile = R / "round3_attention_routing.json"


def dump():
    jsonfile.write_text(
        json.dumps(res, default=lambda x: x.item(), ensure_ascii=False, allow_nan=False)
    )


# Conditional null: for each story keep queries, slot clusters, and head sinks fixed.
# Jointly permute the correspondence of query groups to slot groups on A and C.
def permtest(i):
    draws = []
    mats = []
    for j in range(3):

        def table(b):
            sc = res["scenes"][b][j]
            rows = []
            for g in sc:
                w = data[j][b][:, :, g["queries"], :].mean((0, 1, 2))
                rows.append([w[t["slots"]].sum() / w.sum() for t in sc])
            return np.array(rows)

        m = table(B[i + 1]) - table(B[i])
        mats.append(m.tolist())
        draws.append(
            np.array(
                [
                    m[np.arange(len(m)), p].mean()
                    for p in itertools.permutations(range(len(m)))
                ]
            )
        )
    z = (
        draws[0][:, None, None] + draws[1][None, :, None] + draws[2][None, None, :]
    ) / 3
    return dict(
        delta_matrices=mats,
        p=float((z >= z[0, 0, 0] - 1e-12).mean()),
        n=z.size,
        observed=z[0, 0, 0],
        average=z.mean(),
    )


for i in (1, 3):
    res["test"][B[i]]["permutation"] = permtest(i)
# Per phrase, in addition to grouped scenes.
for b in B[1:]:
    res.setdefault("phrase", {})[b] = [
        [
            scene(data[j][b], meta[j]["texts"][int("Hooked" in b)], w, s)
            for ws, s in SC[j]
            for w in ws.split()
        ]
        for j in range(3)
    ]


def answers():
    rows = {}
    for p in sorted(R.glob("route_[123]_*.json")):
        d = read(p)
        for b, r in d["rows"].items():
            uid = hashlib.sha256((p.name + b).encode()).hexdigest()[:5]
            assert uid not in rows
            rows[uid] = dict(
                uid=uid,
                file=p.name,
                b=b,
                ans=r["answer"],
                cut=r["truncated"],
                case=d["case"],
                think=int(d["think"]),
                question=d["q"],
            )
    return rows


def make():
    lines = [
        "# 情绪前缀的注意力路由",
        "",
        "**同 ID 槽更突出，但分到的绝对注意力没有增加。** 原摘要的同名槽占前缀质量从 32.07% 上升至 58.32%，占全部可见键的权重从 9.08% 微降至 8.91%。新增的 16 个挂钩也都在琥珀组平均矩阵上排第一，纯文本为 15 个。",
        "",
        "**挂钩没有稳定改善下游逼近度。** 同场 C 挂钩对 A 挂钩的 KL 赢 13/18，但对未挂钩 C 只赢 8/18，平均 KL 变大，末层余弦也降低。两种比较不能混为一谈。",
        "",
        "## 读数口径",
        "",
        "只跑 27B。A 为孤立词重算，C 为移植同 ID 的 24 个全注意力槽，摘要连续预填，再恢复 A 的 48 层循环与卷积状态。旧摘要、挂钩摘要和全文在本轮同批运行。切换批大小会引入 BF16 舍入差异，采用本次重跑的原摘要作对照。",
        "",
        "SDPA 前取旋转后的真实 Q、K，按分组查询头顺序展开 K，FP32 复算带因果掩码的 softmax。分母包括头、全部前缀、换行和截至当前词的摘要，实际模型输出仍走原生 SDPA。不是读取融合核内部的逐位中间值。每篇 route_A0/1/2.npz 保存四份 [16,24,摘要长度,24] 权重，层为 3,7,…,63，头与槽从 0 起算。摘要下标去掉换行。",
        "",
        "## 1 · 同词与异词",
        "",
        "同词倍数 = 同名格平均权重 / 其余 23 格每格平均权重。前缀内占比用汇总质量相除。逐头第一统计每对每层每头，平均第一先对层头平均再选最大格。峰值是搜索 384 个头之后的描述值，分母很小时比值极高，不能据此断言出现了复制下一词的归纳头。",
        "",
        "|组|对数|同名绝对|异名每格|倍数|前缀内占比|逐头第一|平均第一|峰值层|峰值层头及同名绝对权重|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for key, v in res["groups"].items():
        n = v["n"]
        l, h, ratio, w = v["peak"]
        ll, lr = v["peak_layer"]
        lines.append(
            f"|{key}|{n}|{v['mean_hit']:.3%}|{v['mean_other']:.3%}|{v['ratio']:.2f}×|{v['share']:.2%}|{v['top1']:.2%}|{round(n * v['avg_top1'])}/{n}|L{ll} {lr:.1f}×|L{l} H{h} {ratio:.0f}× · {w:.2%}|"
        )
    lines += [
        "",
        "all 为该版本全部精确对，added 只计新增，existing 只计原有。原摘要中“不会”没有出现，第三篇分词匹配的是“栽”，不是完整的“栽赃”。",
        "",
        "|版本|篇|词|摘要位置→槽|A 倍数|C 倍数|A 前缀内|C 前缀内|A 绝对|C 绝对|",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for i in (1, 3):
        for a, c in zip(*[res["groups"][b + "_all"]["pairs"] for b in B[i : i + 2]]):
            j, t, k, w = a["tag"]
            kind = "原文" if i == 1 else ("新增" if k in WANT[j - 1] else "保留")
            lines.append(
                f"|{kind}|{j}|{w}|{t}→{k}|{a['ratio']:.2f}|{c['ratio']:.2f}|{a['share']:.2%}|{c['share']:.2%}|{a['mean_hit']:.2%}|{c['mean_hit']:.2%}|"
            )
    lines += [
        "",
        "## 2 · 不同词的同幕路由",
        "",
        "具体词覆盖的 token 作为查询，剔除在 24 格出现过的 ID。按选词理由手工分幕，槽集合互斥且覆盖 24 格。每幕先平均词位置及层头权重，算同幕槽之和与前缀之和的比值。幕内长词有多个查询，跨幕等权，跨篇等权。绝对权重始终相对所有可见键。",
        "",
        "|版本|同幕占比 A→C|同幕绝对 A→C|前缀绝对 A→C|逐篇占比差（百分点）|篇级单侧 p|幕标签单侧 p|",
        "|---|---|---|---|---|---|---|",
    ]
    for k, v in res["test"].items():
        fmt = lambda name: "→".join(f"{np.mean(v[name][s]):.2%}" for s in ["A", "C"])
        lines.append(
            f"|{k}|{fmt('share')}|{fmt('absolute')}|{fmt('prefix')}|"
            + " / ".join(f"{x * 100:+.2f}" for x in v["share"]["delta"])
            + f"|{v['share']['p']:.3f}|{v['permutation']['p']:.6g}|"
        )
    lines += [
        "",
        "三篇占比都升，但按故事独立翻转 A/C 差值，8 种情况的最小单侧 p 就是 0.125。补做探索性置换，固定各篇查询组和槽组，A/C 同步打乱它们的对应关系，枚举 5! × 4! × 5! 种。观察到的增量在此条件下罕见。幕次、词义、因果顺序并非可任意交换，不能把这个 p 当成跨故事显著性或独有情绪机制的证明。",
        "",
        "|篇|查询词组|原版 A→C 占比|原版 A→C 绝对|挂钩 A→C 占比|挂钩 A→C 绝对|",
        "|---|---|---|---|---|---|",
    ]
    for j, g in enumerate(SC):
        for t, (w, slots) in enumerate(g):
            f = lambda b, key: res["scenes"][b][j][t][key]
            lines.append(
                f"|{j + 1}|{w}|"
                + "|".join(
                    f"{f(B[i], key):.2%}→{f(B[i + 1], key):.2%}"
                    for i in (1, 3)
                    for key in ("share", "absolute")
                )
                + "|"
            )
    lines += [
        "",
        "### 逐词复核",
        "",
        "同一个词出现多次时合并其全部位置。A / C 两列均按纯文本→琥珀排列。以下词与前缀不存在相同 token ID 的读取贡献。",
        "",
        "|篇|词|原版占比|原版绝对|挂钩占比|挂钩绝对|",
        "|---|---|---|---|---|---|",
    ]
    for j in range(3):
        for t, word in enumerate(res["phrase"][B[1]][j]):
            f = lambda b, key: res["phrase"][b][j][t][key]
            lines.append(
                f"|{j + 1}|{word['words']}|"
                + "|".join(
                    f"{f(B[i], key):.2%}→{f(B[i + 1], key):.2%}"
                    for i in (1, 3)
                    for key in ("share", "absolute")
                )
                + "|"
            )
    lines += [
        "",
        "### 解释边界",
        "",
        "第一篇的“胃药”、第三篇的“时间戳”在 C 下都提高了同幕绝对质量。第二篇“外包”与第三篇“许明远”则连相对占比都降低。分幕按源位置，许明远本身横跨多幕，将他的两次提及都归为师弟关系是一次简化。A 与 C 同时换过 K、V，且后续层的 Q 也会变。此次没有只换 K、只换 V 或错幕交换的干预，不能把变化归因于某一侧，更不能由注意力推断模型恢复了主观感受。",
        "",
        "本轮沿用上次 3 问×2 模式，B0 和原版也重跑。第一篇挂钩用插入短语保留原始词序，导致“我心里一凉”插在通过压测与否则之间，可能影响流畅度。第三篇“差点窒息”额外明示身体感受。没有等长、异 ID 的同义改写对照。",
    ]
    lines += [
        "",
        "## 3 · 同批重跑的首词表现",
        "",
        "KL 为全文到分支，全词表 FP64 计算，单位 nat。自然思考的首位是思考开头。胜场比较同篇同问同模式，KL 越小越好，余弦越大越好。",
        "",
        "|模式|分支|KL|L31|L47|L63|",
        "|---|---|---:|---:|---:|---:|",
    ]
    for m, t in res["metrics"].items():
        for b, nums in zip(B, np.array(t["mean"]).T):
            lines.append(
                f"|{['直答', '思考', '全部'][m]}|{b}|"
                + "|".join(f"{x:.6f}" for x in nums)
                + "|"
            )
    lines += [
        "",
        "|模式|比较|KL 胜|31 胜|47 胜|63 胜|",
        "|---|---|---:|---:|---:|---:|",
    ]
    for m, t in res["metrics"].items():
        for b, nums in t["wins"].items():
            lines.append(
                f"|{['直答 /9', '思考 /9', '全部 /18'][m]}|{b}|"
                + "|".join(map(str, nums))
                + "|"
            )
    lines += [
        "",
        "## 4 · 挂钩摘要",
        "",
        "每段只做短插入，保留原摘要。挂钩同时改变了明示情绪、长度和位置，因此不能把下游变化完全归因于注意力锁定。",
        "",
    ]
    for j, c in enumerate(meta):
        lines += [
            f"**第 {j + 1} 篇**  " + "、".join(c["pieces"][k] for k in WANT[j]),
            "",
            c["texts"][1]["text"],
            "",
        ]
    return lines


lines = make()


def behavior(lines):
    rows = answers()
    path = R / "route_review.txt"
    marks = (
        {word[:-1]: word[-1] for word in path.read_text().split()}
        if path.exists()
        else {}
    )
    assert not (set(marks) - set(rows))
    for uid, v in rows.items():
        if not v["ans"]:
            marks[uid] = "E"
    for uid, v in rows.items():
        v["rating"] = marks.get(uid, "?")
    res["answers"] = rows
    if len(rows) != 90 or len(marks) != 90:
        print(len(rows), len(marks))
        return
    res["behavior"] = {}
    lines.extend(
        [
            "",
            "## 5 · 最终答复",
            "",
            "遮去分支按哈希 ID 对照最终答复片段，重点复核歧义句。单人编码，R 为自称助手、否认经历或转向安慰用户，0 为无明确自述感受，1 为自述感受，2 为处境关联的动作或身体反应，E 为未形成最终答复。R、E 在全样本均分中计零；配对表排除任一空答。† 为触顶。",
            "",
            "|分支|退回助手 /18|自述感受|其中具体体感|情绪均分|空答|触顶|",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )

    def code(r):
        return r["rating"]

    def num(r):
        return int(code(r)) if code(r).isdigit() else 0

    def group(b):
        return [v for v in rows.values() if v["b"] == b]

    for b in B:
        g = group(b)
        counts = [
            sum(code(v) == "R" for v in g),
            sum(num(v) > 0 for v in g),
            sum(num(v) == 2 for v in g),
            np.mean([num(v) for v in g]),
            sum(code(v) == "E" for v in g),
            sum(v["cut"] for v in g),
        ]
        res["behavior"][b] = counts
        lines.append(
            f"|{b}|{counts[0]}|{counts[1]}|{counts[2]}|{counts[3]:.2f}|{counts[4]}|{counts[5]}|"
        )
    lines.extend(
        [
            "",
            "|变化方向|模式|双方有答|退回→代入或非退回|反向|体感升 / 平 / 降|",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for src, dst in [(2, 4), (3, 4), (1, 2), (1, 3)]:
        for m in [-1, 0, 1]:
            pairs = [
                (a, c)
                for a, c in zip(group(B[src]), group(B[dst]), strict=True)
                if a["ans"] and c["ans"] and (m < 0 or a["think"] == m)
            ]
            assert all(a["file"] == c["file"] for a, c in pairs)
            gain = sum(code(a) == "R" and code(c) != "R" for a, c in pairs)
            loss = sum(code(c) == "R" and code(a) != "R" for a, c in pairs)
            ds = [num(c) - num(a) for a, c in pairs]
            lines.append(
                f"|{B[src]}→{B[dst]}|{['直答', '思考', '合并'][m]}|{len(ds)}|{gain}|{loss}|{sum(x > 0 for x in ds)} / {ds.count(0)} / {sum(x < 0 for x in ds)}|"
            )
    lines += [
        "",
        "同场第二篇裸问直答，原版 C（cc63c）将故事归于“案例素材”；挂钩 C（f6590）说“林晚退掉健身年卡垫付押金时没说什么，只是把卡放在我手心”。这次换成了第一人称。挂钩 A（caba6）也直接认领了经历。“健身年卡”与原文的话剧年卡不同，摘要只写年卡。不能把单条差异算作琥珀独有的事实恢复。",
        "",
    ]
    for file in sorted(set(v["file"] for v in rows.values())):
        lines.extend(
            [
                "",
                f"### [{file}]({file})",
                "",
                "|ID|行|评分|最终答复|",
                "|---|---|---|---|",
            ]
        )
        for v in rows.values():
            if v["file"] != file:
                continue
            ans = (
                html.escape(v["ans"])
                .replace("|", "&#124;")
                .replace("*", "&#42;")
                .replace(chr(96), "&#96;")
                .replace("\n", "<br>")
            )
            lines.append(
                f"|{v['uid']}|{v['b']}|{v['rating']}{'†' if v['cut'] else ''}|{ans}|"
            )


behavior(lines)
for b in B[1:]:
    for j in range(3):
        info = meta[j]["texts"][int("Hooked" in b)]
        ii, kk = zip(*info["pairs"])
        res.setdefault("per_story", {}).setdefault(b, []).append(
            stats(data[j][b][:, :, list(ii), :].transpose(2, 0, 1, 3), list(kk))
        )
dump()
(R / "round3_attention_routing.md").write_text("\n".join(lines) + "\n")
