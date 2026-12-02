import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
import shutil
import os
import json
import re
import subprocess
import sys
from time import perf_counter

from PIL import Image, ImageFilter, ImageOps

from grader import MODEL, calibrate, criteria, deepseek_client, grade, request
from ground_and_render import locate, render
from vision_ocr import OCR, align_lines, write_json

ROOT = Path(__file__).resolve().parent
def dataset_topics():
    override = os.environ.get("SHENLUN_DATASET_DIR")
    if override:
        base = Path(override).expanduser()
        return base / "topics" if (base / "topics").is_dir() else base
    local = ROOT.parent / "dataset" / "topics"
    return local


DATASET = dataset_topics()
TOPICS = ("03_风林村", "04_GEP核算", "07_L省政治引领", "08_交通旅游融合",
          "14_窑洞修复", "15_隆金公司", "16_M农场", "18_小吴", "19_N市惠企",
          "20_巧", "22_耀然灯饰", "25_小雷异地扶贫", "30_土地承包")
SAMPLES = ("r0002", "r0003", "r0004", "r0005")
CACHE = ROOT / ".cache" / "student"
OUTPUTS = ROOT / "outputs"


def sample_id(value):
    if not re.fullmatch(r"r[0-9]{4,}",value):
        raise argparse.ArgumentTypeError("Expected a sample ID such as r0006")
    return value


def sample_range(value):
    start, separator, end = value.partition("-")
    if not separator:
        return [sample_id(start)]
    sample_id(start)
    sample_id(end)
    first, last = int(start[1:]),int(end[1:])
    if first>last or len(start)!=len(end):
        raise argparse.ArgumentTypeError("Sample range must be ascending and use the same ID width")
    return [f"r{n:0{len(start)-1}d}" for n in range(first,last+1)]


def add_sample_arguments(parser):
    parser.add_argument("--sample",action="append",type=sample_id)
    parser.add_argument("--samples",action="append",type=sample_range)


def selected_samples(args, default=SAMPLES):
    values = (args.sample or []) + [sample for group in args.samples or [] for sample in group]
    return tuple(dict.fromkeys(values or default))


def sample_paths(topic, sample):
    folder = DATASET / topic / "samples" / sample
    paths = [p for p in folder.iterdir()
             if re.fullmatch(r"student(?:_\d+)?\.(?:png|jpe?g|webp)",p.name,re.I)]
    if not paths:
        raise ValueError(f"No student images: {topic}/{sample}")
    return sorted(paths,key=lambda p:int(p.stem.partition("_")[2] or 0))


def stem(topic, sample):
    return f"{topic}_{sample}_dsflash"


def rubric_for(topic):
    return (DATASET/topic/"rubric.md").read_text()


def completed(topic, sample):
    target = OUTPUTS / stem(topic,sample)
    return target.with_suffix(".json").is_file() and target.with_suffix(".png").is_file()



def backup_existing_outputs(out_dir: Path):
    existing = [p for p in out_dir.iterdir() if p.is_file() and p.suffix in {".png", ".json", ".md"}]
    if not existing:
        return
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    dest = out_dir / f"backup-{stamp}"
    if dest.exists():
        dest = out_dir / f"backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    dest.mkdir(parents=True, exist_ok=True)
    for p in existing:
        shutil.move(str(p), str(dest / p.name))
    print(f"Backed up {len(existing)} previous output files -> {dest}", flush=True)


def ocr_stage(jobs):
    engine = None
    for topic,sample in jobs:
        cached = CACHE / stem(topic,sample)
        paths = sample_paths(topic,sample)
        signature = [[str(p.resolve()),p.stat().st_mtime_ns,p.stat().st_size] for p in paths]
        meta = cached.with_suffix(".json")
        if meta.exists() and cached.with_suffix(".png").exists():
            if json.loads(meta.read_text()).get("signature") == signature and json.loads(meta.read_text()).get("ocr_version") == 3:
                continue
        if engine is None:
            engine = OCR()
        start = perf_counter()
        pages = []
        for p in paths:
            with Image.open(p) as source:
                image = ImageOps.exif_transpose(source).convert("RGB")
            try:
                pages.append(engine.recognize(image))
            except ValueError as error:
                if len(paths) != 1 or min(image.size)>=250:
                    raise ValueError(f"{topic}/{sample}/{p.name}: {error}") from error
                diagnostics = []
                for scale in (3,6):
                    large = image.resize((image.width*scale,image.height*scale),Image.Resampling.LANCZOS)
                    enhanced = ImageOps.autocontrast(large).filter(ImageFilter.UnsharpMask(
                        radius=scale,percent=180,threshold=2))
                    try:
                        _, probe = engine.recognize(enhanced)
                        diagnostics.append(sum(len(line["chars"]) for line in probe["lines"]))
                    except ValueError:
                        diagnostics.append(0)
                if max(diagnostics)>=12:
                    raise ValueError(f"{topic}/{sample}: enhanced OCR has text; inspect the original before scoring")
                pages.append((image,{"lines":[],"image_size":list(image.size),
                                     "coordinate_space":"original_pixels",
                                     "ocr_status":"insufficient_resolution",
                                     "enhanced_character_counts":diagnostics,"device":engine.device}))
        if len(pages) == 1:
            deskewed, raw = pages[0]
        else:
            width = max(image.width for image,_ in pages)
            deskewed = Image.new("RGB",(width,sum(image.height for image,_ in pages)+24*(len(pages)-1)),"white")
            raw = {"lines":[],"pages":[],"image_size":deskewed.size,"coordinate_space":"stacked_deskewed_pixels",
                   "deskew_degrees":None,"device":engine.device}
            offset = 0
            for i,(image,info) in enumerate(pages,1):
                deskewed.paste(image,(0,offset))
                raw["pages"].append({**{k:v for k,v in info.items() if k!="lines"},"y_offset":offset})
                for line in info["lines"]:
                    line.update(line=len(raw["lines"])+1,page=i)
                    for item in (line,*line["chars"]):
                        item["bbox_2d"][1] += offset
                        item["bbox_2d"][3] += offset
                    for char in line["chars"]:
                        for point in char["quad_2d"]:
                            point[1] += offset
                        char["page"] = i
                    if "row_band_y" in line:
                        line["row_band_y"] = [y+offset for y in line["row_band_y"]]
                    raw["lines"].append(line)
                offset += image.height+24
            raw["original_size"] = deskewed.size
        ocr_seconds = perf_counter()-start
        deskewed.save(cached.with_suffix(".png"))
        write_json(meta,{"raw":raw,"signature":signature,"seconds":ocr_seconds,"ocr_version":3})
        print(f"OCR {topic}/{sample}: {len(raw['lines'])} rows, {ocr_seconds:.2f}s",flush=True)


def finish(client, topic, sample):
    name = stem(topic,sample)
    cached = CACHE / name
    local = json.loads(cached.with_suffix(".json").read_text())
    with Image.open(cached.with_suffix(".png")) as source:
        image = source.convert("RGB")
    raw = local["raw"]
    if raw.get("ocr_status") == "insufficient_resolution":
        started = perf_counter()
        enlarged = image.resize((image.width*6,image.height*6),Image.Resampling.LANCZOS)
        evidence = request(client,
            '只判断这张低分辨率答卷的手写字迹能否可靠识读。不要补写、不要依据上下文猜测。'
            '如果多数文字无法逐字辨读，返回 {"legible":false,"reason":"简述原因"}；可可靠识读时 legible 为 true。',
            enlarged)
        if evidence.get("legible") is not False:
            raise ValueError(f"{topic}/{sample}: cloud legibility review did not confirm unreadability")
        ocr = {**raw,"answer_region_bbox":[0,0,image.width,image.height],"legibility_review":evidence}
        result = {"status":"unscorable","total_score":None,"max_score":criteria(rubric_for(topic))[0],
                  "score_items":[],"red_items":[],"green_spans":[],
                  "overall_eval":[f"学生图仅 {image.width} × {image.height} 像素，手写内容无法可靠辨读。"],
                  "score_breakdown":"未给分。","diagnosis":"需原始清晰学生图才能完成评分和画框。"}
        cal_seconds = perf_counter()-started
        start = scored = perf_counter()
        segments = []
    else:
        started = perf_counter()
        cal_path = CACHE / (name + ".calibration.json")
        cal = json.loads(cal_path.read_text()) if cal_path.exists() else {}
        if cal.get("signature") == local["signature"]:
            ocr, cal_seconds = cal["ocr"], cal["seconds"]
        else:
            for attempt in range(3):
                try:
                    ocr = align_lines(raw,calibrate(client,image,raw["lines"]))
                    break
                except (ValueError,KeyError,TypeError) as error:
                    if attempt == 2:
                        raise
                    print(f"Calibration retry {topic}/{sample}: {error}",flush=True)
            cal_seconds = perf_counter()-started
            write_json(cal_path,{"signature":local["signature"],"ocr":ocr,"seconds":cal_seconds})
        start = perf_counter()
        result = grade(client,rubric_for(topic),ocr["lines"])
        scored = perf_counter()
        segments = locate(ocr["lines"],result)
    out = OUTPUTS / name
    size = render(image,ocr,result,segments,f"{topic[3:]} · {sample} · DeepSeek Flash",out.with_suffix(".png"))
    timing = {"ocr":local["seconds"],"calibration":cal_seconds,
              "grading":scored-start,"rendering":perf_counter()-scored}
    timing["full"] = sum(timing.values())
    write_json(out.with_suffix(".json"),{"topic":topic,"sample":sample,"grader_model":MODEL,
               "ocr":ocr,"grade":result,"segments":segments,"report_size":size,"seconds":timing})
    print(f"{topic}/{sample} {result['total_score']}/{result['max_score']} {timing['full']:.1f}s "
          f"{len(ocr['lines'])} rows / {len(segments)} marks",flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", action="append", choices=TOPICS)
    add_sample_arguments(parser)
    parser.add_argument("--resume", action="store_true",help="Continue without backing up finished reports")
    parser.add_argument("--ocr-stage", action="store_true",help=argparse.SUPPRESS)
    args = parser.parse_args()
    jobs = [(t,s) for t in dict.fromkeys(args.topic or TOPICS)
                   for s in selected_samples(args)]
    CACHE.mkdir(parents=True,exist_ok=True)
    if args.ocr_stage:
        ocr_stage([job for job in jobs if not (args.resume and completed(*job))])
        return
    for topic in sorted({topic for topic,_ in jobs}):
        criteria(rubric_for(topic))
    for job in jobs:
        sample_paths(*job)
    OUTPUTS.mkdir(exist_ok=True)
    if not args.resume:
        backup_existing_outputs(OUTPUTS)
    pending = [j for j in jobs if not completed(*j)]
    if not pending:
        return
    subprocess.run([sys.executable,__file__,"--ocr-stage","--resume",*sys.argv[1:]],check=True)
    print("OCR subprocess exited; starting cloud calibration and grading",flush=True)
    failures = []
    with deepseek_client() as client, ThreadPoolExecutor(max_workers=5) as pool:
        tasks = {pool.submit(finish,client,*job):job for job in pending}
        for future in as_completed(tasks):
            try:
                future.result()
            except Exception as error:
                job = tasks[future]
                failures.append(job)
                print(f"FAILED {job}: {type(error).__name__}: {error}",flush=True)
    if failures:
        raise SystemExit(f"Failed samples: {failures}")


if __name__ == "__main__":
    main()
