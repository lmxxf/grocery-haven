import json
import os
import re
import shlex
import time

from openai import APIConnectionError, APIStatusError
from pathlib import Path

import httpx
from openai import OpenAI



def deepseek_client():
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        for line in (Path.home() / ".bashrc").read_text().splitlines():
            match = re.fullmatch(r"\s*(?:export\s+)?DEEPSEEK_API_KEY=(.*)", line)
            if match:
                values = shlex.split(match[1], comments=True)
                if len(values) == 1:
                    key = values[0]
    if not key:
        raise RuntimeError("DEEPSEEK_API_KEY is missing")
    return OpenAI(base_url="https://api.deepseek.com", api_key=key,
                  http_client=httpx.Client(trust_env=False), timeout=90, max_retries=0)


def rubric_max_score(rubric):
    question = rubric_section(rubric, "作答要求", "得分点")
    scores = re.findall(r"[（(]\s*(\d+)\s*分\s*[）)]", question)
    if len(scores) != 1:
        raise ValueError(f"expected one maximum score in 作答要求, got {scores}")
    return int(scores[0])


def rubric_section(rubric, start, stop):
    begin = re.search(rf"(?m)^{start}[：:]?[^\S\n]*$", rubric)
    if not begin:
        raise ValueError(f"Missing rubric section {start}")
    rest = rubric[begin.end():]
    end = re.search(rf"(?m)^{stop}[：:]?[^\S\n]*$", rest)
    return (rest[:end.start()] if end else rest).strip()


MODEL = "deepseek-flash"

COGNITIVE_GRADING_SYSTEM_PROMPT = """你是一位深谙中国公务员考试阅卷尺度与政治文化语境的申论阅卷专家。请跳出机械的字词相似度匹配，在以下四个正交维度上审视答卷与评分标准的映射关系：

1. 【中国公考政治文化语体三级松紧准则（按政治话语层级动态控尺，严禁一刀切）】：
   中国公考阅卷并非均质阅读理解，而是严格按“距离党政核心规范话语的远近”分三级掌握同义替换松紧度，每判一项前先识别其所属层级：
   - 第一档［最严·党建与政治建设术语］：凡涉及党的领导、政治站位、党建引领、基层党组织建设、意识形态等党建规范表述，政治严肃性极高，必须严格核验标准政治术语原词；考生若用民间大白话、日常口语宽泛意译替代（意思沾边但丢了规范党建提法），该术语点不予给分并标红框纠偏。
   - 第二档［较严·国家大政方针与宏观政策专名］：凡涉及国家顶层战略、宏观改革部署与专有政策概念（如生态价值核算、三产/交旅融合、现代产业体系、制度改革规范提法等），核心专业术语须准确命中，不可用含糊俗语降格替代；外围事实展开可适度接受近义表达。
   - 第三档［放宽·基层实务、政务便民、驻村帮扶与工程企业具体操作］：凡涉及具体办事服务、驻村家常帮扶、工程修缮工序、企业经营实操、农户生产等日常具体事务，重实质动作与结果、轻字面修饰；只要主体、核心做法或成效意思到位，即使表述朴实口语、未照搬标准答案原词，也应痛快给满该项应得分，切勿书生气死抠字眼苛扣！

2. 【层级包含与范畴同构（小帽子分与分述分正交独立，严禁连坐清零）】：
   - 每条评分点由“上位总括词（小帽子，通常 1 分）”与“下位事实展开（分述，通常 1～2 分）”正交相加构成，二者独立计分：
     * 若帽子错位但分述命中，则帽子 0 分、分述照常得分；
     * 反之，若小帽子正确命中（已得帽子 1 分），仅分述未闭合或子维度不全，则只扣分述分（该项仍得帽子 1 分），严禁将整项连坐判为 0 分！

3. 【施事主语、状态/动作属性与时间向量闭合】：
   - 属性辨析：思想/观念类要点必须落在主观认知与态度层，纯外显动作（如“你砍我砍”）不计入观念分述分；原因/做法类要点必须落在施事举措层，外部获奖背书不计入原因分；施事主语错位不给分。
   - 双端向量闭合（变化类/历程类）：凡题干问“变化”，分述部分须同时具备“变化前旧状”与“变化后新态”；仅写现在变好而漏写以前旧状的，扣除该项的“分述分”（已写对的小帽子分仍须保留），并在对应分句标出红框。
   - 多维完备度：若分述要求覆盖多个并列子维度（如种植、养殖、旅游三类多元产业），仅写出单一子维度不得拿满该项分述分。

4. 【全局语义块重映射与最小病灶点穴（知行合一）】：
   - 先将全卷各句投射到标准评分点（严格按标准评分点编号 1..K 输出 score_items，禁止按考生作答条数增减项数），再结合第 1 条政治语体三级松紧度逐项定夺阿拉伯整数实得分（严禁 0.5 分）。
   - 红框 quote 优先框选真正出错的完整短语或小帽子（2～16 个字符，切勿从词语中间生硬截断），总体点评中不要写具体总分数字。"""


def request(client, prompt, image=None, system_prompt=None):
    import base64
    import io
    import json

    content = prompt + "\n只返回有效 JSON 对象。"
    if image is not None:
        with io.BytesIO() as buffer:
            image.save(buffer, "JPEG", quality=92)
            data = base64.b64encode(buffer.getvalue()).decode("ascii")
        content = [{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+data}},
                   {"type":"text","text":content}]
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": content})
    for attempt in range(5):
        try:
            result = client.chat.completions.create(
                model=MODEL, messages=messages,
                response_format={"type":"json_object"},
                extra_body={"thinking":{"type":"disabled"}},
                temperature=0, max_tokens=4000)
            choice = result.choices[0]
            if choice.finish_reason != "stop":
                raise ValueError(f"DeepSeek response incomplete ({choice.finish_reason})")
            return json.loads(choice.message.content)
        except (APIConnectionError, APIStatusError, json.JSONDecodeError) as error:
            status = getattr(error,"status_code",None)
            if attempt == 4 or (status is not None and status not in {408,409,429} and status < 500):
                raise
            if isinstance(error,json.JSONDecodeError) and attempt==0:
                messages.insert(0,{"role":"system","content":"输出必须可由 JSON 解析器解析，字符串内部使用中文引号。"})
            time.sleep(2 ** attempt)


def calibrate(client, image, lines):
    from PIL import Image, ImageDraw, ImageFont
    labelled = Image.new("RGB", (image.width+60,image.height), "white")
    labelled.paste(image,(60,0))
    draw = ImageDraw.Draw(labelled)
    font = ImageFont.load_default(size=18)
    for line in lines:
        x1,y1,x2,y2 = line["bbox_2d"]
        y = (y1+y2)//2
        draw.text((4,y),str(line["line"]),fill="#b00020",font=font,anchor="lm")
        draw.line((34,y,min(58,x1+59),y),fill="#b00020",width=1)
    compact = "\n".join(f'{l["line"]} y={l["bbox_2d"][1]}: {l["raw_text"]}' for l in lines)
    prompt = """逐行校对申论手写答案。图左红色数字对应 OCR 行，列表 y 是原图像素位置。仅保留本题手写作答，删除印刷材料、页眉页脚、方格计数100/200/300/400等与其他题作答残片。按照已有物理行 ID 逐字转录，不合并或重新分行。只选 OCR 列表中已有的 ID，禁止新增行号；不相关的行直接省略，不输出空字符串。保留考生确实写的错别字（例如实际写了研开、陪育时原样保留），保留第4行开头这类上一行续写的字和标点。只修正图片能看清的 OCR 错误，勿凭文意补写漏答内容。用 {"lines":[[行ID,"校对后的整行"], ...]} 输出。OCR 数据如下：
"""
    labels = request(client,prompt+compact,labelled)["lines"]
    return [(ident,text) for ident,text in labels if isinstance(text,str) and text.strip()]


def criteria(rubric):
    maximum = rubric_max_score(rubric)
    source = rubric_section(rubric,"得分点","题干分析")
    # The headings in 14 assign their own points apart from the numbered causes.
    if source.startswith("开始是旁观者"):
        parts = re.split(r"(?m)^(?=(?:开始是旁观者|然后变成参与者|最后变成传承者|[1-6][.．]))",source)
        entries = [(2 if re.match(r"[1-6][.．]",part) else 1,part.strip())
                   for part in parts if part.strip()]
    else:
        parts = re.split(r"(?m)^\s*(\d+)\s*[.．]",source)
        entries = []
        for number, text in zip(parts[1::2],parts[2::2],strict=True):
            text = re.split(r"(?m)^(?:赋分说明|综合分)",text)[0].strip()
            if "不赋分" in text or "未赋分" in text:
                cap = 0
            elif re.search(r"[（(]\s*\d+\s*分[，,]",text):
                cap = int(re.search(r"[（(]\s*(\d+)\s*分[，,]",text)[1])
            else:
                marks = re.findall(r"[（(]\s*(\d+)\s*分\s*[）)]",text)
                cap = sum(map(int,marks)) if marks else 2
                # A single source point includes two separately matched pairs.
                if "N市惠企" in rubric.splitlines()[0] and number == "6":
                    cap = 4
            entries.append((cap,text))
        bonus = re.search(r"(?m)^综合分\s*(\d+)\s*分",source)
        if bonus:
            entries.append((int(bonus[1]),bonus[0]))
    caps = sum(cap for cap,_ in entries)
    # 小吴 lists four 1+1 items against a 10-point scale. Award only defined points.
    # 惠企 has eight 2-point action/result pairs across seven rubric entries.
    if not entries or (caps != maximum and not (
        ("《小吴" in rubric.splitlines()[0] and caps == 8 and maximum == 10)
        or ("惠企" in rubric.splitlines()[0] and caps == 16 and maximum == 15)
    )):
        raise ValueError(f"Rubric caps {caps} != maximum {maximum}: {rubric.splitlines()[0]}")
    return maximum, [(n,cap,text) for n,(cap,text) in enumerate(entries,1)]


def grade(client, rubric, lines):
    maximum, rules = criteria(rubric)
    whole = "".join(line["text"] for line in lines)
    numbered = "\n".join(f'{l["line"]}: {l["text"]}' for l in lines)
    prompt = """严格按本题评分点批改，并按公考政治文化分三档掌握松紧尺度：党建规范术语最严格（拒绝口语意译替代），国家大政方针专业术语较严格，其余日常政务便民、驻村帮扶、工程修缮、企业农户实务等具体事项相对放宽标准（核心动作与成效意思到位即给满，不因用词朴素苛扣或硬挑红框）。每项只允许从0到该项上限的整数。只有明列综合分的题可给综合分，不四舍五入。分开核算小帽子与分述、时间与内容，不因缺小帽子抹去写对的分述。变化题缺以前要扣分，主语错位不得分。制度历程中的党代会届次可作时间证据，跨行连读「党的十」和「九大」；有届次时无需再写公历年。结合题干明确为土地承包时，「保持承包关系长久不变」可以指土地承包关系，无须重复“土地”二字。上限以明列的分项为准，忽略资料前可能混入的上一题总分。仅依据当前卷可见的校对稿；有截断或缺页时禁止从评分规则补齐。若校对稿中找不到对应事实，该项计零。
红框只能点穴真正错误的局部2到12字，优先错的小帽子（如3.保持合作）；正确分述放绿线中。帽子与分述归属矛盾时框帽子本身，例如经营管理分述前的“技术含量高”。对完全跑题的获奖背书分句，可用跨行的“获得官方背书，”作为局部锚点。全部引文必须逐字复制考生 OCR 校对稿中唯一的连续子串，保留错字和标点，允许跨物理行且省略换行本身。整句漏答无法引用时用最相关的小帽子或局部短语作锚点。评语简洁，避免在总体点评和诊断中重复总分，勿借大段引文代替点穴。
输出 {"total_score":整数,"score_items":[[规则编号,整数分,"简短理由"]],"overall_eval":["总体点评"],"green_spans":["正确引文"],"red_items":[{"quote":"局部原文","issue":"问题","correct_writing":"改法","analysis":"分析"}],"diagnosis":"提升建议"}。
"""
    rule_text = "\n".join(f"{n}. 上限 {cap} 分 {text}" for n,cap,text in rules)
    rule_ids = [n for n, _, _ in rules]
    for attempt in range(3):
        result = request(client,prompt+f"\n满分{maximum}（标准评分点共 {len(rules)} 项，score_items 必须严格按编号 {rule_ids} 输出 {len(rules)} 项，禁止按考生序号多输出）\n{rule_text}\n【原题材料】\n"+rubric+
                         "\n【按物理行的校对稿，行号不是原文】\n"+numbered,
                         system_prompt=COGNITIVE_GRADING_SYSTEM_PROMPT)
        items = result["score_items"]
        for red in result["red_items"]:
            quote = red["quote"]
            if len(quote)>18 and whole.count(quote)==1:
                shortened = narrow_red(whole, quote, red["issue"])
                if shortened:
                    red["original_quote"] = quote
                    red["quote"] = shortened
        quotes = result["green_spans"]+[red["quote"] for red in result["red_items"]]
        errors = [q for q in quotes if not q or whole.count(q)!=1]
        errors += [red["quote"] for red in result["red_items"] if not 2<=len(red["quote"])<=18]
        if errors:
            updates = {}
            red_quotes = {red["quote"] for red in result["red_items"]}
            for q in errors:
                match = exact_nearby(whole,q,18 if q in red_quotes else len(q)+3)
                if match is not None:
                    updates[q] = match
            result["green_spans"] = [updates.get(q,q) for q in result["green_spans"]]
            for red in result["red_items"]:
                red["quote"] = updates.get(red["quote"],red["quote"])
            quotes = result["green_spans"]+[red["quote"] for red in result["red_items"]]
            errors = [q for q in quotes if not q or whole.count(q)!=1]
            errors += [red["quote"] for red in result["red_items"] if not 2<=len(red["quote"])<=18]
            if updates:
                result["quote_alignment_edits"] = updates
        if errors and attempt == 2:
            repair_annotations(client,whole,result)
            quotes = result["green_spans"]+[red["quote"] for red in result["red_items"]]
            errors = [q for q in quotes if not q or whole.count(q)!=1]
            errors += [red["quote"] for red in result["red_items"] if not 2<=len(red["quote"])<=18]
        if not valid_scores(items,rules):
            red_summary = json.dumps(result["red_items"], ensure_ascii=False)
            score_prompt = f"""用整数核算申论各点实得分，必须严格输出标准规则编号 {rule_ids} 共 {len(rules)} 项（禁止按考生条数增减评分项），并与已挑出的失分项保持逻辑一致（若小帽子正确而仅分述缺失，保留小帽子分）。只输出 JSON {{"points":[[规则编号,整数实得分,"理由"]]}}。"""
            items = request(client,score_prompt+"\n规则："+rule_text+"\n已识别失分项："+red_summary+"\n答卷："+whole,
                            system_prompt=COGNITIVE_GRADING_SYSTEM_PROMPT)["points"]
            result["score_items"] = items
        scores_valid = valid_scores(items,rules)
        total = min(maximum,sum(item[1] for item in items)) if scores_valid else None
        if not errors and scores_valid:
            result["reported_total_score"] = result.get("total_score")
            result["uncapped_total_score"] = sum(item[1] for item in items)
            result["total_score"] = total
            result["max_score"] = maximum
            result["score_items"] = [[n,s,cap,why] for (n,s,why),(_,cap,_) in zip(items,rules)]
            result["score_breakdown"] = "\n".join(f"{n}. {s}/{cap} 分  {why}" for n,s,cap,why in result["score_items"])
            for i,red in enumerate(result["red_items"],1):
                red["idx"] = i
            return result
        prompt += f"\n上次非法引用或红框太长：{errors!r}。逐项检查整数、题号及上限。"
    raise ValueError(f"Invalid grading response: quotes={errors!r}, scores_valid={scores_valid}; items={items!r}")



def exact_nearby(text, quote, maximum):
    """Resolve only a unique, near-verbatim excerpt and keep the actual text."""
    from difflib import SequenceMatcher
    import unicodedata

    if len(quote)<4 or len(quote)>maximum+2:
        return None

    def lexical(value):
        return "".join(c for c in value if not unicodedata.category(c).startswith(("P","Z")))

    target = lexical(quote)
    candidates = []
    for start in range(len(text)):
        for length in range(max(2,len(quote)-3), min(maximum,len(quote)+3,len(text)-start)+1):
            snippet = text[start:start+length]
            score = SequenceMatcher(None,target,lexical(snippet),autojunk=False).ratio()
            if score>=.87:
                raw_score = SequenceMatcher(None,quote,snippet,autojunk=False).ratio()
                candidates.append((score,raw_score,start,snippet))
    if not candidates:
        return None
    candidates.sort(reverse=True)
    score,raw,start,best = candidates[0]
    if text.count(best)!=1 or raw<.82:
        return None
    for other_score,other_raw,other,snippet in candidates[1:]:
        if (other_score,other_raw)==(score,raw) and snippet!=best:
            return None
        if abs(other-start)>max(2,len(best)//2) and other_score>=score-.04:
            return None
    return best



def narrow_red(text, quote, issue):
    candidates = []
    for match in re.finditer(r"[^，。；、！？：；]+",quote):
        phrase = match.group()
        for offset in range(max(1,len(phrase)-11)):
            fragment = phrase[offset:offset+12].strip()
            if len(fragment)>=2 and text.count(fragment)==1:
                overlap = len(set(fragment)&set(issue))
                candidates.append((overlap,offset==0,-match.start(),-offset,fragment))
    return max(candidates)[-1] if candidates else None



def valid_scores(items,rules):
    return (len(items)==len(rules) and all(
        isinstance(item,list) and len(item)==3 and item[0]==expected
        and type(item[1]) is int and 0<=item[1]<=cap and isinstance(item[2],str)
        for item,(expected,cap,_) in zip(items,rules)))



def repair_annotations(client,whole,result):
    """Resolve disputed occurrences without changing point awards."""
    invalid = []
    for i,quote in enumerate(result["green_spans"]):
        if not quote or whole.count(quote)!=1:
            invalid.append([f"g{i}",quote,"得分"])
    for i,item in enumerate(result["red_items"]):
        quote = item["quote"]
        if whole.count(quote)!=1 or not 2<=len(quote)<=18:
            invalid.append([f"r{i}",quote,item["issue"]])
    review = request(
        client,
        "只对齐批改引文坐标。逐条选答卷里同一语义位置的唯一连续原文；重复词要附相邻原字区分。"
        "引文不可改一字，红框长度2到18字。答卷找不到对应字迹时用 null。"
        '返回 JSON {"quotes":{"g0":"原文","r1":null}}。待核条目：'
        +json.dumps(invalid,ensure_ascii=False)+"\n答卷全文："+whole)["quotes"]
    discarded, edits = [], []
    for key,previous,issue in invalid:
        proposal = review.get(key)
        valid = isinstance(proposal,str) and bool(proposal) and whole.count(proposal)==1
        if valid and key.startswith("r"):
            valid = 2<=len(proposal)<=18
        index = int(key[1:])
        if valid:
            if key.startswith("g"):
                result["green_spans"][index] = proposal
            else:
                result["red_items"][index]["quote"] = proposal
            edits.append({"target":key,"before":previous,"after":proposal})
        else:
            prior = result["red_items"][index].copy() if key.startswith("r") else {"quote":previous}
            discarded.append({"target":key,"reason":"未找到唯一对应字迹","annotation":prior})
            if key.startswith("g"):
                result["green_spans"][index] = None
            else:
                result["red_items"][index] = None
    result["green_spans"] = [item for item in result["green_spans"] if item is not None]
    result["red_items"] = [item for item in result["red_items"] if item is not None]
    result["quote_repairs"] = edits
    result["unlocated_annotations"] = discarded
