"""Run after the student batch. Teacher OCR and adjudication never enter grading."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
import hashlib
import re
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys

from PIL import Image, ImageOps

from grader import criteria, deepseek_client, request
from run import DATASET, OUTPUTS, ROOT, TOPICS, add_sample_arguments, completed, rubric_for, selected_samples, stem
from vision_ocr import OCR, write_json

DEFAULT_SAMPLES = tuple(f"r{n:04d}" for n in range(6,11))
TEACHER_CACHE = ROOT / ".cache" / "teacher"
REPORTS = ROOT / "reports"
OLDER_REPORT = REPORTS / "eval_r02_r05_report.md"


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def lock_blind_results(jobs):
    files = {}
    for topic,sample in jobs:
        if not completed(topic,sample):
            raise RuntimeError(f"Blind grading is incomplete: {topic}/{sample}")
        target = OUTPUTS / stem(topic,sample)
        json_path, png_path = target.with_suffix(".json"), target.with_suffix(".png")
        report = json.loads(json_path.read_text())
        grade,ocr = report["grade"],report["ocr"]
        maximum,rules = criteria(rubric_for(topic))
        unscorable = (grade.get("status")=="unscorable" and grade["total_score"] is None
                      and not grade["score_items"] and not report["segments"]
                      and ocr.get("ocr_status")=="insufficient_resolution"
                      and ocr.get("legibility_review",{}).get("legible") is False)
        if ((report["topic"],report["sample"])!=(topic,sample)
            or grade["max_score"] != maximum):
            raise ValueError(f"Invalid report metadata: {topic}/{sample}")
        if not unscorable and (type(grade["total_score"]) is not int
            or [(row[0],row[2]) for row in grade["score_items"]] != [(n,cap) for n,cap,_ in rules]
            or any(type(p) is not int or not 0<=p<=cap for _,p,cap,_ in grade["score_items"])
            or min(maximum,sum(row[1] for row in grade["score_items"]))!=grade["total_score"]):
            raise ValueError(f"Invalid grade: {topic}/{sample}")
        width,height = ocr["image_size"]
        for segment in report["segments"]:
            line = ocr["lines"][segment["line"]-1]
            a,b,c,d = segment["bbox_2d"]
            # Rendering deliberately pads by up to three pixels around an edge.
            if not (0<=a<c<=width+3 and 0<=b<d<=height+3
                    and line["text"][segment["start_char"]:segment["end_char"]]==segment["text"]):
                raise ValueError(f"Invalid segment coordinates: {topic}/{sample} {segment}")
        with Image.open(png_path) as image:
            if list(image.size)!=report["report_size"]:
                raise ValueError(f"Report dimensions differ: {topic}/{sample}")
            image.verify()
        for path in (json_path,png_path):
            files[path.name] = file_digest(path)
    name = hashlib.sha256("\n".join(files).encode()).hexdigest()[:16]
    lock = TEACHER_CACHE / f"blind-{name}.json"
    payload = {"dataset":str(DATASET.resolve()),"files":files}
    if lock.exists():
        stored = json.loads(lock.read_text())
        if any(stored.get(key)!=value for key,value in payload.items()):
            raise RuntimeError(f"Blind outputs changed after the lock: {lock}")
    else:
        write_json(lock,{"locked_at":datetime.now().isoformat(timespec="seconds"),**payload})
    print(f"Blind lock verified for {len(jobs)} reports: {lock.name}",flush=True)
    return lock


def image_path(topic,sample):
    return DATASET / topic / "samples" / sample / "teacher.png"


def teacher_ocr(jobs):
    engine = None
    for topic,sample in jobs:
        source = image_path(topic,sample)
        cache = TEACHER_CACHE / f"{topic}_{sample}.ocr.json"
        fingerprint = [str(source.resolve()),source.stat().st_size,source.stat().st_mtime_ns]
        if cache.exists() and json.loads(cache.read_text()).get("fingerprint")==fingerprint:
            continue
        if engine is None:
            engine = OCR()
        with Image.open(source) as teacher:
            image = ImageOps.exif_transpose(teacher).convert("RGB")
        # Limit very large tablet screenshots. Teacher locations are evidence metadata only.
        image.thumbnail((2100,2400),Image.Resampling.LANCZOS)
        try:
            _,result = engine.recognize(image)
            rows = [{"text":line["raw_text"],"bbox":line["bbox_2d"]} for line in result["lines"]]
            note = None
        except ValueError as error:
            rows, note = [],str(error)
        write_json(cache,{"fingerprint":fingerprint,"rows":rows,"ocr_note":note})
        print(f"Teacher OCR {topic}/{sample}: {len(rows)} rows",flush=True)


def as_number(value):
    if type(value) in (int,float) and math.isfinite(value):
        return value
    return None


def teacher_pass(client, image, rows, second=False):
    first_prompt = """你在审计一张人类老师已批改的申论截图。只抄图上老师实际写出的本卷最终总得分。重点找右上角/上方的红色大分数，及下方“四、赋分说明/赋分情况”里的“总赋X分/总分X分”，两者分别抄录并核验。若整个图是单独批注卷面，仔细找手写大圈分。区分得分、满分、要点编号、学生作答数字和示例分。不要自评、不要仅把分项分值加总，严禁猜测。明确没有总分用 absent，模糊或冲突用 uncertain。输出 JSON {"status":"visible或absent或uncertain","top_score":数字或null,"bottom_score":数字或null,"score":数字或null,"printed_max":数字或null,"top_evidence":"抄图上原文并说位置","bottom_evidence":"抄图上原文并说位置"}。"""
    if second:
        first_prompt += "\n重点独立复核放大的右上角和底部两张裁切。若同一数同时出现在多个裁切中，按一处证据处理。"
    ocr = "\n".join(f'{row["bbox"]}: {row["text"]}' for row in rows)
    return request(client, first_prompt+"\n下列 OCR 仅作定位提示，以清晰可见的图中文字为准。\n"+ocr,image)


def evidence_preview(image):
    w,h = image.size
    whole = image.copy()
    whole.thumbnail((1350,1600),Image.Resampling.LANCZOS)
    top = image.crop((int(w*.70),0,w,max(1,int(h*.28))))
    bottom = image.crop((0,int(h*.63),w,h))
    top.thumbnail((780,640),Image.Resampling.LANCZOS)
    bottom.thumbnail((1100,720),Image.Resampling.LANCZOS)
    canvas = Image.new("RGB",(whole.width+max(top.width,bottom.width)+24,
                              max(whole.height,top.height+bottom.height+24)),"white")
    canvas.paste(whole,(0,0))
    canvas.paste(top,(whole.width+24,0))
    canvas.paste(bottom,(whole.width+24,top.height+24))
    return canvas


def read_teacher(client, job):
    topic,sample = job
    base = TEACHER_CACHE / f"{topic}_{sample}"
    record = json.loads(base.with_suffix(".ocr.json").read_text())
    cache = base.with_suffix(".json")
    if cache.exists():
        previous = json.loads(cache.read_text())
        if previous.get("fingerprint")==record["fingerprint"]:
            return previous
    with Image.open(image_path(topic,sample)) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    view = image.copy()
    view.thumbnail((1750,1950),Image.Resampling.LANCZOS)
    attempts = [teacher_pass(client,view,record["rows"])]
    first = attempts[0]
    top,bottom = as_number(first.get("top_score")),as_number(first.get("bottom_score"))
    value = as_number(first.get("score"))
    clean_consensus = (first.get("status")=="visible" and value is not None and
                       top == bottom == value and first.get("top_evidence") and first.get("bottom_evidence"))
    if not clean_consensus:
        attempts.append(teacher_pass(client,evidence_preview(image),record["rows"],second=True))
    numeric = [as_number(a.get("score")) for a in attempts if a.get("status")=="visible"]
    numeric = [n for n in numeric if n is not None]
    if clean_consensus:
        status,note = "visible","图上与赋分说明一致"
    elif len(numeric)==2 and numeric[0]==numeric[1]:
        status,note = "visible","两次图像复核一致"
    elif len(numeric)==1 and all(
        as_number(a.get("top_score"))==as_number(a.get("bottom_score"))==numeric[0]
        for a in attempts if a.get("status")=="visible"
    ):
        status,note = "visible","放大后两处标分一致"
    elif all(a.get("status")=="absent" for a in attempts):
        status,note = "absent","未标总分"
    else:
        status,note = "uncertain","总分需人工复核"
    score = numeric[0] if status=="visible" else None
    maximum = criteria(rubric_for(topic))[0]
    if score is not None and not 0<=score<=maximum:
        note = "可见总分超出题目量尺，需核实归档"
    result = {"topic":topic,"sample":sample,"score":score,"status":status,"note":note,
              "attempts":attempts,"fingerprint":record["fingerprint"],"ocr_note":record["ocr_note"]}
    write_json(cache,result)
    print(f"Teacher {topic}/{sample}: {score if score is not None else note}",flush=True)
    return result


def avg(values):
    return statistics.mean(values) if values else None


def format_number(value, digits=2, signed=False):
    if value is None:
        return "—"
    return f"{value:+.{digits}f}" if signed else f"{value:.{digits}f}"


def teacher_text(value):
    return f"{value:g}" if value is not None else "—"


def current_rows(records,jobs):
    rows = []
    for topic,sample in jobs:
        student = json.loads((OUTPUTS/(stem(topic,sample)+".json")).read_text())["grade"]
        record = records[topic,sample]
        rows.append({"topic":topic,"sample":sample,"max":student["max_score"],
                     "teacher":record["score"],"model":student["total_score"],
                     "note":record["note"] + ("；学生图分辨率不足，模型未评分"
                                                if student["total_score"] is None else ""),
                     "status":record["status"],
                     "mismatch":bool(record.get("rubric_mismatch") or record.get("coverage_mismatch"))})
    return rows


def archived_rows(path=OLDER_REPORT, first=2, last=5):
    topics = {t[3:]:t for t in TOPICS}
    rows = []
    for line in path.read_text().splitlines():
        fields = [cell.strip() for cell in line.strip("|").split("|")]
        if len(fields)!=8 or not fields[0].isdigit():
            continue
        _,title,sample,maximum,teacher,model,_,note = fields
        sample_id = re.fullmatch(r"\[(r\d+)\]\(.+\)",sample)[1]
        score = float(teacher) if teacher!="—" else None
        rows.append({"topic":topics[title],"sample":sample_id,"max":int(maximum),
                     "teacher":score,"model":int(model) if model!="—" else None,"note":note,
                     "status":"visible" if score is not None else "absent",
                     "mismatch": "错题入档" in note or "缺页配对" in note})
    expected = {(t,f"r{n:04d}") for t in TOPICS for n in range(first,last+1)}
    if len(rows)!=len(expected) or {(r["topic"],r["sample"]) for r in rows}!=expected:
        raise ValueError(f"Archived report {path} does not contain the expected {len(expected)} unique rows")
    return rows


def metrics(rows, comparable=False):
    valid = [r for r in rows if r["teacher"] is not None and r["model"] is not None and (not comparable or not r["mismatch"])]
    teachers, models = [r["teacher"] for r in valid],[r["model"] for r in valid]
    deltas = [m-t for t,m in zip(teachers,models,strict=True)]
    n = len(valid)
    return {"count":n,"mae":avg([abs(d) for d in deltas]),"bias":avg(deltas),
            "teacher":avg(teachers),"model":avg(models),
            "within1":sum(abs(d)<=1 for d in deltas)/n if n else None,
            "within2":sum(abs(d)<=2 for d in deltas)/n if n else None,
            "pearson":statistics.correlation(teachers,models)
            if len(set(teachers))>1 and len(set(models))>1 else None}


def metrics_table(batches):
    lines = ["| 批次 | 统计口径 | 有效对账 | MAE | Bias | ±1 分内 | ±2 分内 | Pearson r |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for label,rows in batches:
        for comparable,scope in ((False,"双方均有分"),(True,"剔除错题与缺页配对")):
            stat = metrics(rows,comparable)
            pct = [f"{stat[key]:.1%}" if stat[key] is not None else "—" for key in ("within1","within2")]
            lines.append(f"| {label} | {scope} | {stat['count']}/{len(rows)} | "
                         f"{format_number(stat['mae'])} | {format_number(stat['bias'],signed=True)} | "
                         f"{pct[0]} | {pct[1]} | {format_number(stat['pearson'],3)} |")
    return "\n".join(lines)


def subject_table(rows):
    lines = ["| 题目 | 满分 | 标分数 | 老师均分 | 模型均分 | Bias | MAE | 同题可比数 | 同题 MAE |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for topic in TOPICS:
        subset = [r for r in rows if r["topic"]==topic]
        if not subset:
            continue
        raw, clean = metrics(subset),metrics(subset,True)
        lines.append(f"| {topic[3:]} | {subset[0]['max']} | {raw['count']}/{len(subset)} | "
                     f"{format_number(raw['teacher'])} | {format_number(raw['model'])} | "
                     f"{format_number(raw['bias'],signed=True)} | {format_number(raw['mae'])} | "
                     f"{clean['count']}/{len(subset)} | {format_number(clean['mae'])} |")
    return "\n".join(lines)


def details_table(rows):
    lines = ["| 序号 | 题目 | 样本 | 满分 | 老师评分 | DeepSeek-Flash 评分 | 分差 | 简注 |",
             "|---:|---|---|---:|---:|---:|---:|---|"]
    outputs_link = os.path.relpath(REPORTS.resolve().parent / "pipeline" / "outputs", REPORTS.resolve()) if REPORTS.is_symlink() else "../outputs"
    for i,r in enumerate(rows,1):
        topic,sample,score,ds = r["topic"],r["sample"],r["teacher"],r["model"]
        diff = ds-score if score is not None and ds is not None else None
        note = r["note"].replace("|","\\|").replace("\n"," ")
        lines.append(f"| {i} | {topic[3:]} | [{sample}]({outputs_link}/{stem(topic,sample)}.png) | "
                     f"{r['max']} | {teacher_text(score)} | {teacher_text(ds)} | "
                     f"{format_number(diff,0 if diff is None or diff==int(diff) else 1,True)} | {note} |")
    return "\n".join(lines)



def prior_batches():
    return [
        ("r0002–r0005", archived_rows()),
        ("r0006–r0010", archived_rows(REPORTS/"eval_r06_r10_report.md",6,10)),
        ("r0011–r0015", archived_rows(REPORTS/"eval_r11_r15_report.md",11,15)),
    ]


def rule_comparison(old, new):
    a,b = metrics(old,True),metrics(new,True)
    metrics_change = (
        f"同题可比口径下，新批较旧批 MAE {b['mae']-a['mae']:+.2f} 分，"
        f"Bias {b['bias']-a['bias']:+.2f} 分，±1 分内 {100*(b['within1']-a['within1']):+.1f} 个百分点，"
        f"±2 分内 {100*(b['within2']-a['within2']):+.1f} 个百分点，"
        f"Pearson r {b['pearson']-a['pearson']:+.3f}。")
    lines = [
        "## 旧规则与四轴新规则对照",
        "",
        "前三批旧规则覆盖 182 卷，第四批新规则覆盖 65 卷。新规则按党建术语、国家大政方针专业术语、日常政务民生实务设置三级松紧度。"
        "两批使用不同样本，差值反映本次跨批观察，不能单独归因于提示词升级。",
        "",
        metrics_table([("前三批旧规则",old),("第四批新规则",new),("累计 247 卷",old+new)]),
        "",
        metrics_change,
        "",
        "下表使用同题可比卷。ΔBias 为新减旧，Δ|Bias| 小于零表示绝对偏差缩小。",
        "",
        "| 题目 | 旧可比数 | 新可比数 | 旧 Bias | 新 Bias | ΔBias | Δ｜Bias｜ |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    gaps = []
    for topic in TOPICS:
        before = metrics([r for r in old if r["topic"]==topic],True)
        after = metrics([r for r in new if r["topic"]==topic],True)
        a,b = before["bias"],after["bias"]
        change = b-a if a is not None and b is not None else None
        magnitude = abs(b)-abs(a) if change is not None else None
        if magnitude is not None:
            gaps.append(magnitude)
        lines.append(f"| {topic[3:]} | {before['count']} | {after['count']} | "
                     f"{format_number(a,signed=True)} | {format_number(b,signed=True)} | "
                     f"{format_number(change,signed=True)} | {format_number(magnitude,signed=True)} |")
    smaller = sum(gap < -1e-10 for gap in gaps)
    larger = sum(gap > 1e-10 for gap in gaps)
    lines.extend(["",f"{len(gaps)} 道可比题中，绝对 Bias 缩小 {smaller} 题、扩大 {larger} 题、持平 {len(gaps)-smaller-larger} 题。"])
    return "\n".join(lines)


def make_report(rows,samples,lock):
    REPORTS.mkdir(exist_ok=True)
    slug, ending = (f"r{int(sample[1:]):02}" for sample in (samples[0],samples[-1]))
    path = REPORTS / f"eval_{slug}_{ending}_report.md"
    title = f"{samples[0]}–{samples[-1]}"
    summary = metrics_table([(title,rows)])
    absent = sum(r["status"]=="absent" for r in rows)
    uncertain = sum(r["status"]=="uncertain" for r in rows)
    mismatch = sum(r["mismatch"] for r in rows)
    unscorable = sum(r["model"] is None for r in rows)
    locked_at = json.loads(lock.read_text())["locked_at"].replace("T"," ")
    notes = (f"本批 {len(rows)} 卷在 {locked_at} 校验成图、整数赋分和框坐标并锁定 SHA-256，之后独立提取老师总分。"
             f"教师未标总分 {absent} 卷，待核 {uncertain} 卷，模型无法评分 {unscorable} 卷，确认错题或缺页配对 {mismatch} 卷。"
             "误差统计使用双方均有明确分数的记录，另列同题可比口径。Pearson r 为未归一化的原始分相关系数。")
    anomalies = [f"- {r['topic'][3:]} {r['sample']}：{r['note']}"
                 for r in rows if r["mismatch"] or r["status"]!="visible" or r["model"] is None]
    notes += ("\n\n"+"\n".join(anomalies)) if anomalies else ""
    comparison = ""
    if tuple(samples)==tuple(f"r{n:04d}" for n in range(16,21)):
        old = [r for _,batch in prior_batches() for r in batch]
        comparison = rule_comparison(old,rows)+"\n\n"
    path.write_text(f"# 申论盲评对账 {title}（{len(rows)} 卷）\n\n{notes}\n\n"
                    f"## 整体对账\n\n{summary}\n\n## 分题汇总\n\n{subject_table(rows)}\n\n"
                    f"{comparison}## 逐卷明细\n\n{details_table(rows)}\n")
    print(summary,flush=True)
    return path,notes


def refresh_opinion(opinion, rows, latest):
    clean = metrics(rows,True)
    newest = metrics(latest,True)
    total = len(rows)
    bias, mae = format_number(clean["bias"],signed=True),format_number(clean["mae"])
    anomalies = [r for r in rows if r["teacher"] is None or r["model"] is None or r["mismatch"]]
    wrong = [r for r in rows if r["mismatch"] and "错题入档" in r["note"]]
    coverage = [r for r in rows if r["mismatch"] and "缺页配对" in r["note"]]
    missing = [r for r in rows if r["status"]=="absent"]
    uncertain = [r for r in rows if r["status"]=="uncertain"]
    topic = {t:metrics([r for r in rows if r["topic"]==t],True) for t in TOPICS}

    def replace(pattern,value):
        nonlocal opinion
        opinion, count = re.subn(pattern,lambda _:value,opinion,count=1,flags=re.M)
        if count!=1:
            raise ValueError(f"README 5.2 heading or paragraph not found: {pattern}")

    replace(r"^1\. \*\*Zero-Shot[^\n]*",
            f"1. **Zero-Shot 基线已打通盲评闭环，{clean['count']} 份同题可比卷的平均偏差为 `{bias} 分`**")
    replace(r"^   - (?:在完全未看过|三批累计|四批累计)[^\n]*",
            f"   - 四批累计 {total} 卷，{clean['count']} 份同题可比卷的 **MAE 为 `{mae} 分`**，"
            f"**`{clean['within2']:.1%}`** 的分差在 ±2 分内，Pearson r 为 **`{clean['pearson']:.3f}`**。"
            f"第四批 {newest['count']} 份同题可比卷的 MAE 为 `{newest['mae']:.2f} 分`，"
            f"±2 分内一致率为 `{newest['within2']:.1%}`。")
    replace(r"^2\. \*\*(?:剩余|累计净)[^\n]*",
            f"2. **累计净 MAE 为 `{mae} 分`，题级误差仍与近义表达和评分松紧度有关**")
    replace(r"^   - (?:观察 [^\n]*累计分题|\d+ 卷累计的同题可比分数)[^\n]*",
            f"   - {total} 卷累计的同题可比分数显示，各题存在方向不同的偏差，全局偏差为 `{bias} 分`。")
    replace(r"^     - (?:\*\*导氮严卡|《07_L省政治引领》)[^\n]*",
            f"     - 《07_L省政治引领》的同题 Bias 为 `{topic['07_L省政治引领']['bias']:+.2f}`。"
            "此前抽查发现，老师对规范政治词的要求比模型对近义表达的处理更严格。")
    replace(r"^     - (?:\*\*导氮实操|《19_N市惠企》)[^\n]*",
            f"     - 《19_N市惠企》与《14_窑洞修复》的同题 Bias 分别为 "
            f"`{topic['19_N市惠企']['bias']:+.2f}` 和 `{topic['14_窑洞修复']['bias']:+.2f}`。"
            "题级评估仍需对照实际踩点和扣分尺度。")
    replace(r"^3\. \*\*历史数据[^\n]*",
            f"3. **历史数据存在错题入档、缺页配对、漏标总分及规则缺项。"
            f"累计 {total} 卷中有 {len(anomalies)} 卷无法纳入同题可比统计（{len(anomalies)/total:.1%}）**")

    def listing(group):
        return "、".join(f"`{r['topic']} / {r['sample']}`" for r in group) or "无"

    replace(r"^   - \*\*错题入档[^\n]*",
            f"   - **错题入档（{len(wrong)} 卷）**：{listing(wrong)}。")
    replace(r"^   - \*\*学生与教师图缺页配对[^\n]*",
            f"   - **学生与教师图缺页配对（{len(coverage)} 卷）**：{listing(coverage)}。")
    replace(r"^   - \*\*老师漏标总分[^\n]*",
            f"   - **老师漏标总分（{len(missing)} 卷）**：{listing(missing)}。"
            + (f"另有待核 {len(uncertain)} 卷：{listing(uncertain)}。" if uncertain else ""))
    model_missing = [r for r in rows if r["model"] is None]
    if model_missing:
        detail = f"   - **学生图无法评分（{len(model_missing)} 卷）**：{listing(model_missing)}。\n"
        opinion = re.sub(r"(?m)^   - \*\*学生图无法评分[^\n]*\n","",opinion)
        opinion = opinion.replace("   - **PDF 赋分细则残缺**",detail+"   - **PDF 赋分细则残缺**",1)
    opinion = re.sub(r"将净 MAE 从 `[0-9.]+`",f"将净 MAE 从 `{mae}`",opinion)
    opinion = re.sub(r"上述约 `[0-9.]+%`",f"上述约 `{len(anomalies)/total:.1%}`",opinion)
    return opinion


def update_overview(rows,report,notes):
    batches = prior_batches()
    old = [r for _,batch in batches for r in batch]
    all_rows = old+rows
    expected = {(t,f"r{n:04d}") for t in TOPICS for n in range(2,21)}
    if len(rows)!=65 or len(all_rows)!=len(expected) or {(r["topic"],r["sample"]) for r in all_rows}!=expected:
        raise ValueError("Overview requires 182 archived and 65 newly graded unique samples")
    batches.append(("r0016–r0020",rows))
    overall = metrics_table([*batches,("累计 247 卷",all_rows)])
    readme = ROOT.parent/"README.md"
    reports_link = os.path.relpath(REPORTS.resolve(),readme.resolve().parent)
    names = ("eval_r02_r05_report.md","eval_r06_r10_report.md","eval_r11_r15_report.md",report.name)
    links = " · ".join(f"[{label} 对账]({reports_link}/{name})"
                       for (label,_),name in zip(batches,names,strict=True))
    comparison = rule_comparison(old,rows).replace("## 旧规则", "#### 旧规则",1)
    common = (notes+"\n\n"+comparison+"\n\n#### 四批统计\n\n"+overall+
              "\n\n#### 第四批分题汇总\n\n"+subject_table(rows)+
              "\n\n#### 四批累计分题汇总\n\n"+subject_table(all_rows)+"\n")
    content = readme.read_text()
    before = re.split(r"(?m)^## 五、",content,maxsplit=1)[0]
    before = before.replace("**三轴高维判分**：", "**四轴高维判分**：按党建术语、国家大政方针专业术语、日常政务民生实务设置三级松紧度。")
    opinion = re.search(r"(?ms)^### 5\.2 .*?(?=^## |\Z)",content)
    if not opinion:
        raise ValueError("README section 5.2 could not be found")
    refreshed = refresh_opinion(opinion[0],all_rows,rows)
    remainder = content[opinion.end():]
    readme.write_text(before+"## 五、247 份真卷（四批次）盲评对账与对评分的总体评估意见\n\n"
                      "按 13 道题目的 r0002–r0020 独立盲评并汇总。"+links+
                      "\n\n### 5.1 旧规则、新规则与累计 247 卷核心对账指标\n\n"+common+
                      "\n---\n\n"+refreshed+remainder)
    history = ROOT.parent/"DevHistory.md"
    marker = "<!-- r16-r20-overview -->"
    prefix = history.read_text().split(marker,1)[0].rstrip()
    history.write_text(prefix+f"\n\n{marker}\n\n## {datetime.now():%Y-%m-%d %H:%M} · 第四轮盲评与累计 247 卷\n\n"
                       f"续跑保留前三批 182 卷，第四批使用三级松紧准则。{links}\n\n"+common)
    print(comparison,flush=True)


def main():
    parser = argparse.ArgumentParser()
    add_sample_arguments(parser)
    parser.add_argument("--ocr-stage",action="store_true",help=argparse.SUPPRESS)
    parser.add_argument("--lock-only",action="store_true")
    parser.add_argument("--report-only",action="store_true")
    parser.add_argument("--extract-only",action="store_true")
    parser.add_argument("--update-overview",action="store_true")
    args = parser.parse_args()
    samples = selected_samples(args,DEFAULT_SAMPLES)
    jobs = [(topic,sample) for topic in TOPICS for sample in samples]
    TEACHER_CACHE.mkdir(parents=True,exist_ok=True)
    lock = lock_blind_results(jobs)
    if args.lock_only:
        return
    if args.ocr_stage:
        teacher_ocr(jobs)
        return
    if not args.report_only:
        child = [sys.executable,__file__,"--ocr-stage"]
        for sample in samples:
            child.extend(["--sample",sample])
        subprocess.run(child,check=True)
        with deepseek_client() as client,ThreadPoolExecutor(max_workers=5) as pool:
            futures = {pool.submit(read_teacher,client,job):job for job in jobs}
            records = {}
            for future in as_completed(futures):
                try:
                    records[futures[future]] = future.result()
                except Exception as error:
                    print(f"Teacher read failed {futures[future]}: {error}",flush=True)
            if len(records)!=len(jobs):
                raise RuntimeError("Teacher extraction incomplete; rerun to use the successful cache")
    else:
        records = {(t,s):json.loads((TEACHER_CACHE/f"{t}_{s}.json").read_text()) for t,s in jobs}
    if not args.extract_only:
        rows = current_rows(records,jobs)
        path,notes = make_report(rows,samples,lock)
        if args.update_overview:
            update_overview(rows,path,notes)


if __name__=="__main__":
    main()
