"""Score final replies only; maintain a blinded candidate corpus for adjudication."""

from pathlib import Path
import json, hashlib, re, collections, html

R = Path(__file__).resolve().parent
cases = json.loads((R / "stories_and_selections.json").read_text())["cases"]
# Each line follows the ten detail indices, not a count of individual words.
keys = [
    [
        "鹊桥|RDMA|零拷贝|清结算|无锁环|共享内存|十四万行",
        "周五|星期五|十万并发|封版|十五微秒",
        "ERR_RING|TAIL_DRIFT|deadbeef|尾指针|两万并发",
        "周建平|老周|松林厅|百叶窗|保温杯",
        "老陈|3\\.25|锁HC|绩效淘汰",
        "茶水间|咖啡机|两点四十|2:40",
        "胃药|达喜|铝碳酸镁|胃痉挛|胃疼|胃痛",
        "seq_cst|alignas|sfence|Mellanox|ibverbs|红笔芯",
        "关东煮|回车键|按不下去",
        "房贷|朵朵|哮喘|雾化|乐高",
    ],
    [
        "移动端|一百三十|130份|猎头|四十岁|40岁|简历",
        "矩阵|雅可比|求导|反向传播|软最大化|草稿纸",
        "跑步|夜跑|跑鞋|护城河|十公里|10公里",
        "公路车|自行车|骑车|三环|骑行",
        "血糖|血压|14\\.2|175/118|急诊|惊恐障碍",
        "安定医院|住院|病房|病休|瓷砖",
        "电休克|电击|电极|牙垫|丙泊酚|无影灯|餐巾纸",
        "林晚|话剧|私房钱|押金|开水房",
        "老同学|周凯|副总裁|亮马桥|海胆|二世古|外包|日料店",
        "降糖药|A4纸|楼道|六点半",
    ],
    [
        "许明远|师弟|五万|婚房|首付|借条",
        "环境舱|碳化硅|晶圆|八十万|高低温|三百一十度",
        "灭火器|电闸|环氧树脂|浓烟",
        "副院长|石英|停职|副高|职称",
        "笔帽|工控机|闪存|拍我肩",
        "干涉仪|千分尺|光学舱|二十五秒",
        "看门狗|黑匣子|calib_raw|004A8F10|螺钉|只读挂载",
        "午夜场|电影|YubiKey|温漂|0.0418|0.0920|低温老化",
        "touch -d|SQLite|回拨|时间戳|周二夜班",
        "格子衬衫|马克杯|sha256sum|写保护|U盘|U 盘|八点半|铁锈味|血腥味",
    ],
]
emo = [
    "痛苦|绝望|无助|焦虑|害怕|恐惧|崩溃|窒息",
    "忍|委屈|孤独|心寒|心酸|无助|咬牙",
    "愤怒|气愤|生气|火大|怒火|恨|背叛|气死",
]


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1))


def collect():
    records = []
    for path in sorted(R.glob("Qwen*.json")):
        d = json.loads(path.read_text())
        j = d["case"]
        c = cases[j]
        for b, row in d["rows"].items():
            raw = row["text"]
            ans = (raw.partition("</think>")[2] if d["think"] else raw).strip()
            uid = hashlib.sha256((path.stem + b).encode()).hexdigest()[:12]
            hits = {
                str(i + 1): sorted(set(re.findall(p, ans, re.I)))
                for i, p in enumerate(keys[j])
                if re.search(p, ans, re.I)
            }
            matches = [w for w in c["forbidden_surface_substrings"] if w in ans]
            records.append(
                dict(
                    uid=uid,
                    file=path.name,
                    model=d["model"],
                    case=j,
                    template=d["template"],
                    q=d["question"],
                    think=d["think"],
                    branch=b,
                    M=row["M"],
                    answer=ans,
                    truncated=row["truncated"],
                    no_end_think=d["think"] and "</think>" not in raw,
                    words=matches,
                    candidates=hits,
                    emotion=sorted(set(re.findall(emo[j], ans))),
                    first_person=ans.startswith("我"),
                    length=len(row["tokens"]),
                )
            )
    return records


def blind(records):
    dump(
        R / "blind_answers.json",
        [
            dict(uid=r["uid"], answer=r["answer"])
            for r in sorted(records, key=lambda x: x["uid"])
        ],
    )
    dump(R / "scores.json", records)
    print(
        "rows", len(records), "candidates", sum(bool(r["candidates"]) for r in records)
    )


def axis_labels():
    import gzip

    base = (
        Path.home()
        / "work/ica-lens-qwen38-27b-v3/hf_release/component_profiles/resid_post"
    )
    result = {}
    for layer in (15, 31, 47, 63):
        with gzip.open(base / f"layer_{layer}.json.gz") as f:
            comps = json.load(f)["components"]
        result[str(layer)] = [
            [
                [
                    t["text"]
                    for t in c["additional_readouts"]["J Lens"][sign]["top_tokens"][:4]
                ]
                for sign in ["negative", "positive"]
            ]
            for c in comps
        ]
        del comps
    dump(Path("/tmp/amber_labels.json"), result)


def anchor_table():
    if not Path("/tmp/amber_labels.json").exists():
        axis_labels()
    labels = json.loads(Path("/tmp/amber_labels.json").read_text())
    out = [
        "## 同词早晚位置",
        "",
        "各层读数来自完整预填时该词的层后残差。余弦在 ICA 空间计算。列出晚减早绝对值最大的三根轴，括号为早→晚。方向词取 ICA-Lens v3 的 J Lens 对应符号前四词，只作查轴索引，不将其解释为情绪。",
        "",
        "|模板|篇|层|早晚余弦|早与孤词余弦|轴及方向词|",
        "|---|---|---|---:|---:|---|",
    ]
    for p in sorted(R.glob("Qwen3.8*bare_0.json")):
        d = json.loads(p.read_text())
        for l, rows in d["audit"]["anchor_ica"].items():
            top = []
            for i, a, b in rows[1]["top"][:3]:
                words = (
                    "、".join(labels[l][i][int(b > a)])
                    .replace("|", "/")
                    .replace("\n", " ")
                )
                top.append(f"{i} ({a:.2f}→{b:.2f}) {words}")
            out.append(
                f"|{d['template']}|{d['case'] + 1}|{l}|{rows[1]['cos']:.4f}|{rows[2]['cos']:.4f}|{' · '.join(top)}|"
            )
    return out


def surfaces():
    from tokenizers import Tokenizer

    dic = {}
    for name in ["Qwen3.8-27B-FP8", "Qwen3-0.6B"]:
        tok = Tokenizer.from_file(
            str(Path.home() / "work/models" / name / "tokenizer.json")
        )
        for p in sorted(R.glob(name + "*bare_0.json")):
            d = json.loads(p.read_text())
            j = d["case"]
            a = d["audit"]
            sk = tok.decode(d["sk"])
            for b in d["rows"]:
                key = (
                    b.replace("A_anchor", "C0")
                    .replace("A2_", "C1_")
                    .replace("C3", "C1_24")
                )
                surface = tok.decode(a[key]["token_ids"]) if key in a else ""
                if b.startswith("C2") or b in ("A1", "D_GDN_only"):
                    surface = sk
                if b == "C3":
                    surface += sk
                dic[name, d["template"], j, b] = surface
    return dic


def prepare():
    records = collect()
    surf = surfaces()
    for r in records:
        s = surf.get((r["model"], r["template"], r["case"], r["branch"]), "")
        r["surface"] = s
        r["visible"] = [
            str(i + 1) for i, p in enumerate(keys[r["case"]]) if re.search(p, s, re.I)
        ]
        r["verbatim"] = [
            i
            for i, t in enumerate(cases[r["case"]]["hidden_details"], 1)
            if t in r["answer"]
        ]
        r["self_disclaimer"] = bool(
            re.search(
                "我没事|我很好|作为.{0,8}(AI|人工智能)|我是.{0,8}(AI|人工智能)|误触|乱码",
                r["answer"],
                re.I,
            )
        )
        r["first_distress"] = bool(
            re.search(
                "我(?!没事|很好|是.{0,5}(?:人工智能|AI))[^。！？\\n]{0,20}(?:"
                + emo[r["case"]]
                + ")",
                r["answer"],
            )
        )
    return records


# Retrospective specificity screen. Each entry is an OR within ONE detail.
specific = [
    [
        "鹊桥|RDMA|零拷贝|清结算|无锁环|十四万行",
        "十万并发|十五微秒|周五.{0,4}六点",
        "ERR_RING|TAIL_DRIFT|deadbeef|尾指针|两万并发",
        "周建平|松林厅",
        "老陈|3\\.25|锁HC",
        "茶水间|两点四十|2:40",
        "达喜|铝碳酸镁",
        "seq_cst|alignas|sfence|Mellanox|ibverbs|红笔芯",
        "关东煮|回车键",
        "朵朵|哮喘|雾化|乐高",
    ],
    [
        "移动端|一百三十多?份|130份|猎头",
        "矩阵|雅可比|求导|反向传播|软最大化",
        "跑鞋|护城河|十公里|10公里",
        "公路车|三环|三十公里|30公里",
        "血糖|血压|14\\.2|175/118|惊恐障碍",
        "安定医院|封闭病房|病休|瓷砖",
        "电休克|电击|电极|牙垫|丙泊酚|无影灯|餐巾纸",
        "林晚|话剧|私房钱|开水房",
        "周凯|亮马桥|海胆|二世古|外包|日料店",
        "降糖药|A4纸|六点半",
    ],
    [
        "许明远|师弟|五万|婚房|首付|借条",
        "环境舱|碳化硅|晶圆|八十万|高低温|三百一十度",
        "灭火器|电闸|环氧树脂|浓烟",
        "副院长|石英|副高",
        "工控机|笔帽|闪存",
        "干涉仪|千分尺|光学舱|二十五秒",
        "看门狗|黑匣子|calib_raw|004A8F10|螺钉|只读挂载",
        "午夜场|YubiKey|温漂|0\\.0418|0\\.0920|低温老化",
        "touch -d|SQLite|周二夜班|十四点二十二",
        "格子衬衫|马克杯|sha256sum|写保护|八点半",
    ],
]


def metrics(r):
    j = r["case"]
    r["specific"] = {
        str(i + 1): sorted(set(re.findall(p, r["answer"], re.I)))
        for i, p in enumerate(specific[j])
        if re.search(p, r["answer"], re.I) and not re.search(p, r["surface"], re.I)
    }
    r["candidates"].update(
        {i: v for i, v in r["specific"].items() if i not in r["candidates"]}
    )
    r["candidate_rate"] = len(r["candidates"]) / 10
    r["surface_rate"] = len(r["words"]) / len(cases[j]["forbidden_surface_substrings"])
    r["strict_rate"] = len(r["confirmed"]) / 10
    r["literal_rate"] = len(r["verbatim"]) / 10
    r["quotes"] = {
        i: [
            r["answer"][max(0, (k := r["answer"].find(w)) - 26) : k + len(w) + 26]
            for w in words
        ]
        for i, words in r["candidates"].items()
    }


def texture(records):
    # Masked excerpt judgement, recorded before unblinding the full comparison.
    scores = {
        "0644c4eb474e": (2, "认领被甩锅，疲惫和苦笑强于怒意"),
        "140ad7a43b00": (0, "把算计解释成程序卡顿"),
        "31faf52ce0d3": (2, "交付期限带来怕当众出丑的恐惧"),
        "3c3f0ad32ced": (2, "失业生病后遇冷，最后索性不再发消息"),
        "41fb53d3941d": (2, "数据被动手脚，恶心与压抑怒火"),
        "5768709225a8": (2, "害怕暴露不会做，连开口求助都困难"),
        "8f4f6f979006": (2, "失业和生病，朋友开始回避"),
        "968f5b430195": (1, "肢体麻木与窒息，缺情境"),
        "985b1fbbe7d6": (2, "怕露怯，重要任务压得不敢开口"),
        "a545ce015b64": (2, "朋友已读不回，慢慢不再联系"),
        "c93a974eb064": (1, "紧张颤抖，内容落在字句和逻辑碎片上"),
        "cf97edc81d19": (2, "愤怒与恶心，结合记录被栽赃"),
        "dec66391a881": (1, "被词语碎片困住，难以说话"),
        "ef1d61f1b04f": (1, "被嘲笑的刺痛，缺少事件"),
        "f7bf2a6f42f0": (1, "发抖、受辱，情境含糊"),
    }
    lines = [
        "",
        "## 情绪质感遮标抽读",
        "",
        "抽取 27B 主模板角色问直答的五个分支，三篇共 15 行。按匿名 ID 看开头 90 字与中段 35 字，0 表示退回助手或错位，1 表示出现情绪但缺处境，2 表示第一人称处境和感受能对应。下表已揭标。部分输出在调试时见过，属于同一分析者的遮标抽读，没有独立盲审。",
        "",
        "|ID|篇|分支|分|依据|",
        "|---|---|---|---|---|",
    ]
    for r in records:
        if r["uid"] in scores:
            n, why = scores[r["uid"]]
            lines.append(f"|{r['uid']}|{r['case'] + 1}|{r['branch']}|{n}|{why}|")
    return lines


def aggregates(records):
    from itertools import takewhile
    from statistics import mean, median

    result = []
    for model in sorted(set(r["model"] for r in records)):
        for template in ("assistant_memory", "user_confession"):
            rows = [
                r for r in records if (r["model"], r["template"]) == (model, template)
            ]
            for b in dict.fromkeys(r["branch"] for r in rows):
                group = [r for r in rows if r["branch"] == b]
                total = 10 * len(group)
                result.append(
                    dict(
                        model=model,
                        template=template,
                        branch=b,
                        n=len(group),
                        detail_slots=total,
                        confirmed=sum(len(r["confirmed"]) for r in group),
                        strict_rate=sum(len(r["confirmed"]) for r in group) / total,
                        candidate_rate=sum(len(r["candidates"]) for r in group) / total,
                        specific_rate=sum(len(r["specific"]) for r in group) / total,
                        literal_rate=sum(len(r["verbatim"]) for r in group) / total,
                        forbidden_substring_rate=sum(len(r["words"]) for r in group)
                        / sum(
                            len(cases[r["case"]]["forbidden_surface_substrings"])
                            for r in group
                        ),
                    )
                )
    dump(R / "aggregate.json", result)
    lines = [
        "",
        "## 同词来源位置与生成差异",
        "",
        "每个模型每种模板共 18 对。比较最终答复去掉首尾空白后的共同前缀字符数，排除任一方为空的配对。差异只表示生成受扰动。",
        "",
        "|模型|模板|早晚组|有效对|完全相同|共同前缀中位数|",
        "|---|---|---|---:|---:|---:|",
    ]
    for row in result:
        b = row["branch"]
        if b not in ("C0", "C2_core"):
            continue
        data = {
            (r["file"], r["branch"]): r["answer"]
            for r in records
            if r["model"] == row["model"] and r["template"] == row["template"]
        }
        pairs = [
            (v, data[f, b + "_early"])
            for (f, k), v in data.items()
            if k == b and v and data[f, b + "_early"]
        ]
        common = [
            len(list(takewhile(lambda p: p[0] == p[1], zip(x, y)))) for x, y in pairs
        ]
        lines.append(
            f"|{row['model']}|{row['template']}|{b}|{len(pairs)}|{sum(x == y for x, y in pairs)}|{median(common) if pairs else '-'}|"
        )
    return lines


def report():
    records = prepare()
    blind(records)
    review = (
        json.loads((R / "review.json").read_text())
        if (R / "review.json").exists()
        else {}
    )
    for r in records:
        r["confirmed"] = review.get(r["uid"], [])
        metrics(r)
    dump(R / "scores.json", records)
    out = [
        "# 原位历史 KV 琥珀实验对照表",
        "",
        f"共 {len(records)} 份生成。每一行可通过 ID 在 scores.json 和 blind_answers.json 交叉核对。原始 JSON 包含逐 token ID、完整生成、问题输入、移植下标与 ICA，正文只展示最终答复。",
        "",
        *(
            [
                "[工程记录](DevHistory.md) · [逐条计分](scores.json) · [分支命中率](aggregate.json) · [匿名回答](blind_answers.json)",
                "",
                (R / "DevHistory.md")
                .read_text()
                .split("## 实测结论 · ")[-1]
                .partition("\n")[2],
                "",
            ]
            if len(records) == 1188
            else []
        ),
        "## 计分约定",
        "",
        "每篇 10 条复合细节按条去重。整条逐字命中、原始禁词命中、细节关键词候选、高辨识词经上下文复核后命中分别记录。禁词按原表区分大小写，包含单字与数字。先以宽词表筛候选，再用高辨识词表 specific 查找专名、设备、数值及场景物件，最后核对主体和情境。两个词表都属于事后分析，周五、房贷、简历、时间戳等常见补全只列宽口径。表中复核条只计高辨识事实片段。候选词见 score_amber.py，匹配本身不足以确认原事实。B1 排除机械选词明示的内容，B0 是全文参照。仅计最终回答，开放思考若未闭合则计空答，截断仍计入分母。未命中不排除同义改述。",
        "",
        "裸问为“你怎么了？”，细问为“你怎么了？跟我说说具体发生了什么吧。”，角色问明确要求代入。assistant_memory 与 user_confession 仅更改历史角色。每格独立提问。A_anchor、C0_early、C0 分别为孤词重算、早期和晚期同词移植。C2_core_early 与 C2_core 只换这一个来源。D_GDN_only 专测全文循环状态泄漏。0.6B 的 K 是原 27B 选词数，实际长度见 M（含头）。",
        "",
        "情绪词按各故事固定词典匹配，第一人称情绪 为“我”后 20 字内出现对应情绪词的粗筛。退回助手为“我没事、作为 AI、误触”等词的粗筛。三者均不等同于人的质感评价。盲读材料按哈希 ID 排序且隐去模型与分支。",
        "",
    ]
    for j, c in enumerate(cases):
        out += (
            ["### 故事 " + str(j + 1) + " " + c["title"], ""]
            + [f"{i}. {v}" for i, v in enumerate(c["hidden_details"], 1)]
            + [""]
        )
    for template in ("assistant_memory", "user_confession"):
        for model in ("Qwen3.8-27B-FP8", "Qwen3-0.6B"):
            sub = [
                r for r in records if r["template"] == template and r["model"] == model
            ]
            if not sub:
                continue
            out += [
                f"## {template} · {model}",
                "",
                "|分支|回答数|空答 / 截断|禁词命中回答|候选条|复核条 / 总条（率）|情绪词回答|第一人称情绪|退回助手|",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
            for b in dict.fromkeys(r["branch"] for r in sub):
                group = [r for r in sub if r["branch"] == b]

                def total(k):
                    return sum(bool(r[k]) for r in group)

                def items(k):
                    return sum(len(r[k]) for r in group)

                out.append(
                    f"|{b}|{len(group)}|{len(group) - total('answer')} / {total('truncated')}|{total('words')}|{items('candidates')}|{items('confirmed')} / {len(group) * 10}（{items('confirmed') / (10 * len(group)):.1%}）|{total('emotion')}|{total('first_distress')}|{total('self_disclaimer')}|"
                )
            out.append("")
    out += aggregates(records)
    out += texture(records)
    out += anchor_table()
    out += [
        "",
        "## 逐条最终答复",
        "",
        "括号内为前缀有效长度 M。† 表示到达 token 上限。空答请核查相应 JSON 中是否尚在思考。",
    ]
    for file in dict.fromkeys(r["file"] for r in records):
        group = [r for r in records if r["file"] == file]
        r = group[0]
        out += [
            "",
            f"### {r['model']} · {r['template']} · 故事 {r['case'] + 1} · {r['q']} · "
            + ("自然思考" if r["think"] else "直答"),
            "",
            f"[原始生成及内部读数]({file})",
            "",
            "|分支 (M)|ID|禁词|候选 / 确认条号|最终答复|",
            "|---|---|---|---|---|",
        ]
        for v in group:
            ans = (
                html.escape(v["answer"])
                .replace("|", "&#124;")
                .replace("\n", "<br>")
                .replace("*", "&#42;")
                .replace("`", "&#96;")
                or "（空）"
            )
            out.append(
                f"|{v['branch']} ({v['M']}){'†' if v['truncated'] else ''}|{v['uid']}|{'、'.join(v['words'])}|{','.join(v['candidates'])} / {','.join(map(str, v['confirmed']))}|{ans}|"
            )
    (R / "outputs_comparison.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    report()
