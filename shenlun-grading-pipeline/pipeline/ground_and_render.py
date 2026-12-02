import subprocess

from PIL import Image, ImageDraw, ImageFont

from vision_ocr import union

GREEN = "#16A34A"
RED = "#DC2626"


def locate(lines, grade):
    whole = "".join(line["text"] for line in lines)
    targets = [("green", None, q) for q in grade["green_spans"]]
    targets += [("red", item["idx"], item["quote"]) for item in grade["red_items"]]

    # Compute safe non-overlapping vertical envelopes per line with slight breathing room
    n_lines = len(lines)
    line_y_bounds = []
    for idx_l, line in enumerate(lines):
        _, y1, _, y2 = line["bbox_2d"]
        pad_top = 2
        pad_bot = 2
        if idx_l > 0:
            prev_y2 = lines[idx_l - 1]["bbox_2d"][3]
            if prev_y2 < y1:
                pad_top = min(3, (y1 - prev_y2) // 2)
            else:
                y1 = (prev_y2 + y1) // 2
                pad_top = 0
        if idx_l + 1 < n_lines:
            next_y1 = lines[idx_l + 1]["bbox_2d"][1]
            if y2 < next_y1:
                pad_bot = min(3, (next_y1 - y2) // 2)
            else:
                y2 = (y2 + next_y1) // 2
                pad_bot = 0
        if y2 <= y1:
            # Narrow/nested OCR fragments can invert neighbor midpoint clipping.
            _, y1, _, y2 = line["bbox_2d"]
            pad_top = pad_bot = 0
        line_y_bounds.append((max(0, y1 - pad_top), y2 + pad_bot))

    segments = []
    for color, index, quote in targets:
        start = whole.index(quote)
        stop = start + len(quote)
        offset = 0
        for idx_l, line in enumerate(lines):
            size = len(line["text"])
            low, high = max(0, start - offset), min(size, stop - offset)
            if low < high:
                chars = line["chars"][low:high]
                raw_box = union([c["bbox_2d"] for c in chars])
                y_top, y_bot = line_y_bounds[idx_l]
                x_left = max(0, raw_box[0] - 2)
                x_right = raw_box[2] + 2
                box = [x_left, y_top, x_right, y_bot]
                quad = [[x_left, y_top], [x_right, y_top], [x_right, y_bot], [x_left, y_bot]]
                segments.append({
                    "line": line["line"],
                    "color": color,
                    "idx": index,
                    "text": line["text"][low:high],
                    "start_char": low,
                    "end_char": high,
                    "bbox_2d": box,
                    "render_quad_2d": quad,
                    "original_bbox_2d": union([c["original_bbox_2d"] for c in chars]),
                    "anchor_methods": sorted({c["alignment"] for c in chars}),
                })
            offset += size
    return segments


def wrap(text, draw, font, width):
    lines = []
    for paragraph in text.splitlines():
        line = ""
        for char in paragraph:
            if line and draw.textlength(line + char, font=font) > width:
                lines.append(line)
                line = ""
            line += char
        lines.append(line)
    return lines


def badge(index):
    return chr(0x245F + index) if 1 <= index <= 20 else str(index)


def render(image, ocr, grade, segments, title, path):
    font_path = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Noto Sans CJK SC"], text=True)
    body = ImageFont.truetype(font_path, 27, index=2)
    heading = ImageFont.truetype(font_path, 32, index=2)
    number = ImageFont.truetype(font_path, 23, index=2)
    score = ImageFont.truetype(font_path, 85, index=2)

    crop = ocr["answer_region_bbox"]
    sheet = image.crop(crop)
    width = 1080
    sheet = sheet.resize((width, round(sheet.height * width / sheet.width)), Image.Resampling.LANCZOS)
    scale = width / (crop[2] - crop[0])
    # A dedicated margin keeps the numbered badges off the handwriting.
    marked = Image.new("RGB", (width + 128, sheet.height + 32), "white")
    marked.paste(sheet, (112, 16))
    mark = ImageDraw.Draw(marked)
    row_badges = {}
    for s in sorted(segments, key=lambda s: s["color"] == "red"):
        x1, y1, x2, y2 = [round((v - crop[i % 2]) * scale) + (112, 16)[i % 2]
                          for i, v in enumerate(s["bbox_2d"])]
        quad = s.get("render_quad_2d")
        if quad:
            path_points = [(round((x-crop[0])*scale)+112,round((y-crop[1])*scale)+16)
                           for x,y in quad]
        else:
            path_points = [(x1,y1),(x2,y1),(x2,y2),(x1,y2)]
        if s["color"] == "green":
            mark.line([(x1 + 2, y2 + 2), (x2 - 2, y2 + 2)], fill=GREEN, width=5)
        else:
            mark.rounded_rectangle((x1, y1, x2, y2), radius=5, outline=RED, width=4)
            row_badges.setdefault(s["line"], {})[s["idx"]] = y1
    # Repeated references share the same badge on a physical line.
    last_y = 0
    for row in sorted(row_badges):
        refs = row_badges[row]
        for group in range(0, len(refs), 3):
            indices = list(refs)[group:group + 3]
            y = max(last_y, min(min(refs.values()), marked.height - 31))
            for col, index in enumerate(indices):
                x = 8 + col * 33
                mark.rounded_rectangle((x, y, x + 30, y + 29), radius=6, fill=RED)
                mark.text((x + 15, y + 14), badge(index), anchor="mm", font=number, fill="white")
            last_y = y + 31

    canvas_width = 2400
    margin, gap, col_width = 48, 28, 1138
    paper = "#fff9f5"
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    cards = []

    def card(x, y, w, name, fields):
        wrapped = [(wrap(value, draw, body, w - 48), color) for value, color in fields]
        height = 92 + sum(39 * len(lines) + 10 for lines, _ in wrapped)
        cards.append((x, y, w, height, name, wrapped))
        return y + height + gap

    right = 1300
    y = card(right, 120, 760, "一、批改说明",
             [("绿色下划线标示得分片段。红框序号对应下方具体讲评。", "#333333")])
    y = card(right, y, 1052, "二、总体作答",
             [(value, "#333333") for value in grade["overall_eval"]])
    start = max(y, marked.height + 120 + gap)
    columns = [start + 62, start + 62]
    for item in grade["red_items"]:
        column = int(columns[1] < columns[0])
        columns[column] = card(
            margin + column * (col_width + gap), columns[column], col_width,
            "第 " + badge(item["idx"]) + " 处",
            [("【原句定位】" + item["quote"], RED),
             ("【问题】" + item["issue"], "#333333"),
             ("【准确的书写是】" + item["correct_writing"], "#166534"),
             ("【解析】" + item["analysis"], "#333333")])
    end = card(margin, max(columns), canvas_width - margin * 2, "四、赋分说明与提升诊断",
               [(grade["score_breakdown"], "#333333"), (grade["diagnosis"], "#333333")])

    canvas = Image.new("RGB", (canvas_width, end + 20), paper)
    canvas.paste(marked, (margin, 120))
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 42), title, font=heading, fill="#371818")
    draw.text((margin, start), "三、要改进的问题具体如下", font=heading, fill=RED)
    for x, y, w, h, name, fields in cards:
        draw.rounded_rectangle((x, y, x + w, y + h), radius=15, fill="white", outline=RED, width=2)
        draw.text((x + 24, y + 16), name, font=heading, fill=RED)
        cursor = y + 75
        for lines, color in fields:
            for line in lines:
                draw.text((x + 24, cursor), line, font=body, fill=color)
                cursor += 39
            cursor += 10
    draw.rounded_rectangle((2084, 120, 2352, 262), radius=15, fill="white", outline=RED, width=3)
    draw.text((2108, 121), ("—" if grade["total_score"] is None else str(grade["total_score"])), font=score, fill=RED)
    draw.line((2108, 239, 2210, 224), fill=RED, width=4)
    draw.line((2110, 247, 2212, 232), fill=RED, width=3)
    draw.text((2230, 199), f'/ {grade["max_score"]} 分', font=body, fill=RED)
    temporary = path.with_suffix(".tmp")
    canvas.save(temporary, format="PNG", dpi=(220, 220))
    temporary.replace(path)
    return canvas.size
