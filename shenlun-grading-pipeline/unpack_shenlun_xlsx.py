#!/usr/bin/env python3
"""
将 16.8GB《概括题历史批改资料.xlsx》与《概括题赋分规则及解析.pdf》
无损解包为清晰的层级目录结构 dataset/，供后续 OCR 判分与人工抽检。
"""
import json
import os
import posixpath
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict

import fitz  # PyMuPDF

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
XLSX_PATH = os.path.join(BASE_DIR, "概括题历史批改资料.xlsx")
PDF_PATH = os.path.join(BASE_DIR, "概括题赋分规则及解析.pdf")
OUT_DIR = os.path.join(BASE_DIR, "dataset")


def col_to_idx(col_str: str) -> int:
    idx = 0
    for ch in col_str:
        if ch.isalpha():
            idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
    return idx - 1


def sanitize_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "_", s.strip())


def parse_pdf_rubrics(pdf_path: str):
    """按目录页码切分 PDF 中的 33 道申论概括题赋分规则与解析"""
    doc = fitz.open(pdf_path)
    toc_text = doc[0].get_text("text")
    entries = []
    for m in re.finditer(r"题目名称：《([^》]+)》\s*\.+\s*(\d+)", toc_text):
        title = m.group(1).strip()
        start_body_page = int(m.group(2))  # 正文页码 1 对应 doc[1]
        entries.append((title, start_body_page))

    rubrics = []
    for i, (title, start_p) in enumerate(entries):
        end_p = entries[i + 1][1] - 1 if i + 1 < len(entries) else (len(doc) - 1)
        pages_text = []
        for pno in range(start_p, end_p + 1):
            if pno < len(doc):
                txt = doc[pno].get_text("text").strip()
                # 去掉页脚孤立页码行
                lines = txt.splitlines()
                if lines and re.fullmatch(r"\d+", lines[-1].strip()):
                    lines = lines[:-1]
                pages_text.append("\n".join(lines))
        full_text = "\n\n".join(pages_text).strip()
        rubrics.append({
            "pdf_index": i + 1,
            "pdf_title": title,
            "pdf_pages": [start_p, end_p],
            "full_text": full_text,
        })
    return rubrics


# XLSX 简写列名 -> PDF 完整题目名 映射表
MANUAL_TOPIC_MAP = {
    "风林村": "风林村",
    "GEP核算": "GEP 核算",
    "L省政治引领": "L 省政治人才引领",
    "交通旅游融合": "交通旅游融合",
    "窑洞修复": "窑洞修复",
    "隆金公司": "隆金公司",
    "M农场": "M 农场",
    "小吴": "小吴发生了哪些变化",
    "N市惠企": "N 市惠企政策",
    "巧": "巧",
    "耀然灯饰": "耀然灯饰",
    "小雷异地扶贫": "小雷易地扶贫",
    "土地承包": "土地承包政策",
}


def main():
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    rubrics_dir = os.path.join(OUT_DIR, "rubrics_pdf_all")
    topics_dir = os.path.join(OUT_DIR, "topics")
    os.makedirs(rubrics_dir, exist_ok=True)
    os.makedirs(topics_dir, exist_ok=True)

    print("[1/3] 解析 PDF 33 道标准赋分规则...")
    rubrics = parse_pdf_rubrics(PDF_PATH)
    rubric_by_title = {}
    for rb in rubrics:
        rubric_by_title[rb["pdf_title"]] = rb
        fname = f"{rb['pdf_index']:02d}_{sanitize_name(rb['pdf_title'])}.md"
        with open(os.path.join(rubrics_dir, fname), "w", encoding="utf-8") as f:
            f.write(f"# 《{rb['pdf_title']}》（PDF 正文页 {rb['pdf_pages'][0]}–{rb['pdf_pages'][1]}）\n\n")
            f.write(rb["full_text"] + "\n")
    print(f"      已提取 PDF 题目 {len(rubrics)} 道。")

    print("[2/3] 解析 XLSX XML 表格头与图片锚点坐标...")
    ns = {
        "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
        "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
    }

    with zipfile.ZipFile(XLSX_PATH, "r") as zf:
        sst = [
            "".join(t.text or "" for t in si.findall(".//main:t", ns))
            for si in ET.fromstring(zf.read("xl/sharedStrings.xml")).findall(".//main:si", ns)
        ]
        sroot = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        row1 = sroot.find(".//main:row[@r='1']", ns)
        headers = {}
        for c in row1.findall("main:c", ns):
            ref = c.attrib["r"]
            col_letters = "".join(ch for ch in ref if ch.isalpha())
            v = c.find("main:v", ns)
            val = sst[int(v.text)] if (c.attrib.get("t") == "s" and v is not None) else (v.text if v is not None else "")
            headers[col_to_idx(col_letters)] = (col_letters, val.strip())

        rels = {
            r.attrib["Id"]: posixpath.normpath("xl/drawings/" + r.attrib["Target"].lstrip("./"))
            for r in ET.fromstring(zf.read("xl/drawings/_rels/drawing1.xml.rels")).findall("pr:Relationship", ns)
        }
        droot = ET.fromstring(zf.read("xl/drawings/drawing1.xml"))
        anchors = droot.findall("xdr:twoCellAnchor", ns) + droot.findall("xdr:oneCellAnchor", ns)

        grid = defaultdict(list)
        for anc in anchors:
            fr = anc.find("xdr:from", ns)
            c_idx = int(fr.find("xdr:col", ns).text)
            r_idx = int(fr.find("xdr:row", ns).text)  # 0-based (row 0 is Excel Row 1)
            row_off = int(fr.find("xdr:rowOff", ns).text or 0)
            col_off = int(fr.find("xdr:colOff", ns).text or 0)
            blip = anc.find(".//a:blip", ns)
            rid = blip.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed") if blip is not None else None
            if rid and rid in rels:
                grid[(r_idx, c_idx)].append((row_off, col_off, rels[rid]))

        for k in grid:
            grid[k].sort(key=lambda x: (x[0], x[1]))

        max_col = max(headers.keys())
        manifest_path = os.path.join(OUT_DIR, "manifest.jsonl")
        summary_topics = []
        total_written_imgs = 0
        total_samples = 0

        print("[3/3] 流式解包 16,086 张图片至层级目录 topics/<ID_题目名>/samples/rXXXX/ ...")
        with open(manifest_path, "w", encoding="utf-8") as mf:
            for pair_idx, c in enumerate(range(0, max_col + 1, 2), start=1):
                col_q_letter, topic_name = headers.get(c, ("?", f"col_{c}"))
                col_a_letter, grade_col_name = headers.get(c + 1, ("?", f"col_{c+1}"))
                topic_slug = f"{pair_idx:02d}_{sanitize_name(topic_name)}"
                t_dir = os.path.join(topics_dir, topic_slug)
                s_root_dir = os.path.join(t_dir, "samples")
                os.makedirs(s_root_dir, exist_ok=True)

                pdf_title = MANUAL_TOPIC_MAP.get(topic_name)
                rb = rubric_by_title.get(pdf_title) if pdf_title else None
                rubric_rel = None
                if rb:
                    rubric_path = os.path.join(t_dir, "rubric.md")
                    with open(rubric_path, "w", encoding="utf-8") as rf:
                        rf.write(f"# 《{rb['pdf_title']}》（对应 XLSX 列：{topic_name}）\n\n")
                        rf.write(rb["full_text"] + "\n")
                    rubric_rel = os.path.relpath(rubric_path, OUT_DIR)

                active_rows = sorted({r for (r, col) in grid.keys() if col in (c, c + 1) and r >= 1})
                paired_cnt = 0
                student_only_cnt = 0
                teacher_only_cnt = 0
                topic_samples = []

                for r in active_rows:
                    excel_row = r + 1  # 1-based Excel row number
                    s_dir = os.path.join(s_root_dir, f"r{excel_row:04d}")
                    os.makedirs(s_dir, exist_ok=True)

                    q_items = grid.get((r, c), [])
                    a_items = grid.get((r, c + 1), [])

                    stu_files = []
                    for i_img, (_, _, z_member) in enumerate(q_items, start=1):
                        ext = os.path.splitext(z_member)[1].lower() or ".png"
                        fname = f"student{ext}" if len(q_items) == 1 else f"student_{i_img}{ext}"
                        out_p = os.path.join(s_dir, fname)
                        with zf.open(z_member) as src, open(out_p, "wb") as dst:
                            while True:
                                buf = src.read(1024 * 1024)
                                if not buf:
                                    break
                                dst.write(buf)
                        stu_files.append(os.path.relpath(out_p, OUT_DIR))
                        total_written_imgs += 1

                    tea_files = []
                    for i_img, (_, _, z_member) in enumerate(a_items, start=1):
                        ext = os.path.splitext(z_member)[1].lower() or ".png"
                        fname = f"teacher{ext}" if len(a_items) == 1 else f"teacher_{i_img}{ext}"
                        out_p = os.path.join(s_dir, fname)
                        with zf.open(z_member) as src, open(out_p, "wb") as dst:
                            while True:
                                buf = src.read(1024 * 1024)
                                if not buf:
                                    break
                                dst.write(buf)
                        tea_files.append(os.path.relpath(out_p, OUT_DIR))
                        total_written_imgs += 1

                    if stu_files and tea_files:
                        status = "paired"
                        paired_cnt += 1
                    elif stu_files:
                        status = "student_only"
                        student_only_cnt += 1
                    else:
                        status = "teacher_only"
                        teacher_only_cnt += 1

                    rec = {
                        "sample_id": f"t{pair_idx:02d}_r{excel_row:04d}",
                        "topic_id": pair_idx,
                        "topic_slug": topic_slug,
                        "topic_name": topic_name,
                        "excel_cols": [col_q_letter, col_a_letter],
                        "excel_row": excel_row,
                        "status": status,
                        "has_rubric": rb is not None,
                        "pdf_title": rb["pdf_title"] if rb else None,
                        "rubric_path": rubric_rel,
                        "student_images": stu_files,
                        "teacher_images": tea_files,
                    }
                    mf.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    topic_samples.append(rec)
                    total_samples += 1

                t_meta = {
                    "topic_id": pair_idx,
                    "topic_slug": topic_slug,
                    "topic_name": topic_name,
                    "grade_col_name": grade_col_name,
                    "excel_cols": [col_q_letter, col_a_letter],
                    "has_rubric": rb is not None,
                    "pdf_title": rb["pdf_title"] if rb else None,
                    "rubric_path": rubric_rel,
                    "counts": {
                        "total_rows": len(active_rows),
                        "paired": paired_cnt,
                        "student_only": student_only_cnt,
                        "teacher_only": teacher_only_cnt,
                    },
                }
                with open(os.path.join(t_dir, "meta.json"), "w", encoding="utf-8") as f:
                    json.dump(t_meta, f, ensure_ascii=False, indent=2)
                summary_topics.append(t_meta)
                print(
                    f"  [{pair_idx:02d}/31] {topic_slug:20s} | paired={paired_cnt:3d} "
                    f"| rubric={'YES (' + rb['pdf_title'] + ')' if rb else 'NO'}"
                )

    matched_pdf_titles = {t["pdf_title"] for t in summary_topics if t["pdf_title"]}
    unmatched_pdf_titles = [rb["pdf_title"] for rb in rubrics if rb["pdf_title"] not in matched_pdf_titles]

    index_data = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "source_xlsx": os.path.basename(XLSX_PATH),
        "source_pdf": os.path.basename(PDF_PATH),
        "totals": {
            "xlsx_topics": len(summary_topics),
            "pdf_rubrics": len(rubrics),
            "topics_with_rubric": sum(1 for t in summary_topics if t["has_rubric"]),
            "paired_samples_total": sum(t["counts"]["paired"] for t in summary_topics),
            "paired_samples_with_rubric": sum(t["counts"]["paired"] for t in summary_topics if t["has_rubric"]),
            "student_only_samples": sum(t["counts"]["student_only"] for t in summary_topics),
            "teacher_only_samples": sum(t["counts"]["teacher_only"] for t in summary_topics),
            "total_sample_dirs": total_samples,
            "total_extracted_images": total_written_imgs,
        },
        "pdf_rubrics_without_xlsx_samples": unmatched_pdf_titles,
        "topics": summary_topics,
    }
    with open(os.path.join(OUT_DIR, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index_data, f, ensure_ascii=False, indent=2)

    dt = time.time() - t0
    print(f"\nDone in {dt:.1f}s! Output -> {OUT_DIR}")
    print(json.dumps(index_data["totals"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
