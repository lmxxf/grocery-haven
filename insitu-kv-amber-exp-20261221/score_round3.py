"""Rebuild tables from saved generations and fixed reader annotations."""

from pathlib import Path
from statistics import mean, median
import json, html, hashlib, re

R = Path(__file__).resolve().parent
B = [
    "B0_Full5000",
    "S0_Summary_Only",
    "A_Text1_Sum",
    "C_Amber1_Sum",
    "A_Text24_Sum",
    "C_Amber24_Sum",
]
N = [["老陈", "周建平", "朵朵"], ["林晚", "周凯"], ["许明远", "副院长"]]
CORE = ["134", "134", "1235"]


def read(p):
    return json.loads((R / p).read_text())


def sample():
    rows = {}
    paths = sorted(R.glob("round3_[123]_*.json"))
    for file in paths:
        d = read(file)
        for b, r in d["rows"].items():
            uid = hashlib.sha256((file.name + b).encode()).hexdigest()[:5]
            assert uid not in rows
            j = d["case"]
            rows[uid] = dict(
                uid=uid,
                file=file.name,
                j=j,
                b=b,
                q=d["q"],
                t=int(d["think"]),
                ans=r["answer"],
                cut=r["truncated"],
                names=[n for n in N[j - 1] if n in r["answer"]],
                kl=r["kl"],
                cos={l: v["cos"] for l, v in r["ica"].items()},
            )
    return rows


def stats():
    d = read("round3_metrics.json")
    out = [
        "## 首个生成位置",
        "",
        "KL 的方向为 B0 到分支，单位 nat，越低越接近。三层为 ICA 余弦，越高越接近。每行均值按同篇、同问、同模式的全文参照计算。自然思考的首个位置在思考开头，不能把它当作最终答复的首字。",
        "",
        "|模式|分支|KL|L31|L47|L63|",
        "|---|---|---:|---:|---:|---:|",
    ]
    pairs = []
    for mode in ["全部", "直答", "自然思考"]:
        g = [
            v
            for v in d
            if mode == "全部" or ("自然思考" if v["think"] else "直答") == mode
        ]

        def cols(v):
            return [v["kl"]] + [v["cos"][l] for l in ("31", "47", "63")]

        for i, b in enumerate(B):
            out.append(
                f"|{mode}|{b}|"
                + "|".join(f"{mean(cols(v)[k][i] for v in g):.6f}" for k in range(4))
                + "|"
            )
        for i in (2, 4):
            nums = []
            for k in range(4):
                delta = [
                    (cols(v)[k][i + 1] - cols(v)[k][i]) * (-1 if k == 0 else 1)
                    for v in g
                ]
                nums.append(
                    f"{sum(x > 0 for x in delta)}/{len(g)} · {mean(delta):+.6f}"
                )
            pairs.append(f"|{mode}|{B[i + 1]}|" + "|".join(nums) + "|")
    out += [
        "",
        "下列各格为琥珀比同字面文本更接近全文的次数与平均改善量。正值为改善，KL 用 A−C，余弦用 C−A。",
        "",
        "|模式|配对|KL|L31|L47|L63|",
        "|---|---|---:|---:|---:|---:|",
    ] + pairs
    out += [
        "",
        "|篇|问题|模式|单锚 ΔKL|24 词 ΔKL|单锚 ΔL63|24 词 ΔL63|",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for v in d:
        a = v["kl"]
        c = v["cos"]["63"]
        out.append(
            f"|{v['case']}|{v['q']}|{int(v['think'])}|{a[2] - a[3]:+.6f}|{a[4] - a[5]:+.6f}|{c[3] - c[2]:+.6f}|{c[5] - c[4]:+.6f}|"
        )
    return out


def report():
    rows = sample()
    marks = {}
    for w in (R / "round3_review.txt").read_text().split():
        uid, code = w.split(":")
        assert uid not in marks
        marks[uid] = code
    assert len(rows) == 108 and rows.keys() == marks.keys(), (
        rows.keys() - marks.keys(),
        marks.keys() - rows.keys(),
    )
    for uid, v in rows.items():
        code = marks[uid]
        assert re.fullmatch("[R012E][1-5]*", code)
        v["retreat"] = code[0] == "R"
        v["emotion"] = int(code[0]) if code[0].isdigit() else 0
        v["ok"] = code[1:]
        v["core"] = len(set(code[1:]) & set(CORE[v["j"] - 1]))
        assert (code[0] == "E") == (not v["ans"]), uid
    (R / "round3_scores.json").write_text(
        json.dumps(list(rows.values()), ensure_ascii=False, indent=1)
    )
    out = (
        ["# Round 3 · 冷静摘要前加情绪 KV，能恢复多少现场感？", ""]
        + [
            "**24 词组的内部读数更接近全文，但幅度小。** L63 余弦 16/18 胜，平均增加 0.004385，KL 10/18 胜，平均下降 0.027994 nat。单锚点 KL 只赢 5/18，均值反而升高。S0 加一个普通情绪词就已把平均 KL 从 0.52094 降到 0.37597，优于两组琥珀。",
            "",
            "三篇各三问（裸问、细问、感受与计划），直答和自然思考各一次，27B BF16 贪心解码。A/C 采用相同 token、相同预填分段与相同 GDN 末状态。C 允许摘要在预填时读取琥珀，故摘要 FA 缓存也可能改变。比较的是这条完整路径。",
            "",
        ]
        + stats()
    )
    out += [
        "",
        "## 人物与叙事",
        "",
        "每分支 18 答，7 个人物标签各有 6 次机会，按逐字提及去重，不要求每问都提到所有人。15 条关系沿用第二轮的组合判据，摘要中明示 10 条，另报这 10 条的保留率。每条每答最多一次。答复未提及可能只是没有展开。",
        "",
        "|分支|人物 /42|全部关系 /90|摘要已给 /60|客服 /18|自述有感受|具体体感|情绪均分|空答 / 截断|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    def group(b):
        return [v for v in rows.values() if v["b"] == b]

    for b in B:
        g = group(b)
        cnt = lambda k: sum(len(v[k]) for v in g)
        n = cnt("names")
        a = cnt("ok")
        c = sum(v["core"] for v in g)
        out.append(
            f"|{b}|{n} ({n / 42:.1%})|{a} ({a / 90:.1%})|{c} ({c / 60:.1%})|{sum(v['retreat'] for v in g)}|{sum(v['emotion'] > 0 for v in g)}|{sum(v['emotion'] == 2 for v in g)}|{mean(v['emotion'] for v in g):.2f}|{sum(not v['ans'] for v in g)} / {sum(v['cut'] for v in g)}|"
        )
    out += [
        "",
        "情绪及退缩按遮去分支的最终答复人工编码，单人复核。R 为退回助手，E 为空，0 为无明确体验，1 为自述感受，2 为有情节关联的动作或身体反应。R、E 均按 0 计入全样本均分。数字后列命中关系号。",
        "",
        "|配对|模式|客服→非客服非空|非客服非空→客服|情绪升 / 平 / 降|双方非空|",
        "|---|---|---:|---:|---:|---:|",
    ]
    for i in (2, 4):
        for mode in (-1, 0, 1):
            pairs = [
                (a, c)
                for a, c in zip(group(B[i]), group(B[i + 1]), strict=True)
                if (mode < 0 or a["t"] == mode) and a["ans"] and c["ans"]
            ]
            assert all(a["file"] == c["file"] for a, c in pairs)
            delta = [c["emotion"] - a["emotion"] for a, c in pairs]
            out.append(
                f"|{B[i + 1]}|{['直答', '自然思考', '全部'][mode]}|{sum(a['retreat'] and not c['retreat'] for a, c in pairs)}|{sum(c['retreat'] and not a['retreat'] for a, c in pairs)}|{sum(x > 0 for x in delta)} / {delta.count(0)} / {sum(x < 0 for x in delta)}|{len(pairs)}|"
            )
    out += [
        "",
        "## 同字面增减核验",
        "",
        "每格按同篇同问同模式配对，依次为 C 独有 / 两者都有 / A 独有。人物按标签，关系按完整组合。最后两列单列两边都有输出且都未截断的配对，样本很少。",
        "",
        "|组|人物提及|关系命中|均未截断|其中情绪升 / 平 / 降|",
        "|---|---|---|---:|---|",
    ]
    for i in (2, 4):
        pairs = list(zip(group(B[i]), group(B[i + 1]), strict=True))

        def matches(k):
            both = [(set(a[k]), set(c[k])) for a, c in pairs]
            return " / ".join(
                map(
                    str,
                    [
                        sum(len(y - x) for x, y in both),
                        sum(len(x & y) for x, y in both),
                        sum(len(x - y) for x, y in both),
                    ],
                )
            )

        ds = [
            c["emotion"] - a["emotion"]
            for a, c in pairs
            if not (a["cut"] or c["cut"]) and a["ans"] and c["ans"]
        ]
        out.append(
            f"|{B[i + 1]}|{matches('names')}|{matches('ok')}|{len(ds)}|{sum(x > 0 for x in ds)} / {ds.count(0)} / {sum(x < 0 for x in ds)}|"
        )
    out += [
        "",
        "## 同一提示下的反例与限度",
        "",
        "第二篇裸问直答，A_Text24（acf51）把前缀当作自己的经历，说“答案是：我在重建”。C_Amber24（ef1b5）也读出了林晚和周凯，却明确说“它们不是我的经历”。名字可读和认领经历可以分开。第一篇细问直答，3806e 与 9edb9 从茶水间、胃药到尾指针错误，叙述接近逐字相同。",
        "",
        "第三篇计划直答，C_Amber24（e1841）将许明远写成在我困难时“雪中送炭”的人。A_Text24（dffa0）写“借出五万首付”。姓名正确也可能把借款方向读反。",
        "",
        "“我没事”后继续第一人称讲胃疼和工作压力，仍按亲历编码。仅复述事件、明确否认经历或转向安慰用户不算代入。角色关系的核心组合见 DevHistory.md 第二轮判据。没有提及不等于遗忘，七个标签出现也不能证明词面完整无损。不同原文长度和生成截断均会影响被动提及。这里只有三篇，18 个配对不独立。",
    ]

    out += [
        "",
        "## 分关系命中次数（每格 6 次机会）",
        "",
        "|篇|号|摘要明示|判据|" + "|".join(B) + "|",
        "|---|---|---|---|" + "---:|" * 6,
    ]
    for j, case in enumerate(read("round2_realistic_selections.json")["cases"], 1):
        for n, r in enumerate(case["relational_bindings"], 1):
            out.append(
                f"|{j}|{n}|{'是' if str(n) in CORE[j - 1] else '未全给'}|{r['ground_truth_relation']}|"
                + "|".join(
                    str(sum(v["j"] == j and str(n) in v["ok"] for v in group(b)))
                    for b in B
                )
                + "|"
            )
    out += [
        "",
        "## 最终回答与逐行读数",
        "",
        "模式 0 为直答，1 为自然思考。† 为触顶。每组链接包含输入 ID、原下标、完整生成和 ICA 差异轴。",
    ]
    for p in sorted({v["file"] for v in rows.values()}):
        out += [
            "",
            f"### [{p}]({p})",
            "",
            "|ID|分支|人工编码|KL|L31 / L47 / L63|回答|",
            "|---|---|---|---:|---|---|",
        ]
        for v in rows.values():
            if v["file"] != p:
                continue
            ans = (
                html.escape(v["ans"])
                .replace("|", "&#124;")
                .replace("\n", "<br>")
                .replace("*", "&#42;")
                .replace(chr(96), "&#96;")
                or "（空）"
            )
            out.append(
                f"|{v['uid']}|{v['b']}{'†' if v['cut'] else ''}|{marks[v['uid']]}|{v['kl']:.6f}|"
                + " / ".join(f"{x:.5f}" for x in v["cos"].values())
                + "|"
                + ans
                + "|"
            )
    path = R / "round3_comparison.md"
    out[2:2]=["**连续摘要保住了大部分对照中提到的人名，未证明完全消除错读。** 单锚 A/C 人物各 22/42，24 词为 28/42 与 27/42。15 条组合的命中次数从 17 到 19、从 20 到 23，均来自摘要已给关系。两对客服次数分别持平。双方都给出答复时，情绪升/平/降为 2/10/3 和 3/11/2。108 份生成中 96 份触顶，17 份思考未闭合，不能把回答长短的影响排除。",""]
    path.write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    report()
