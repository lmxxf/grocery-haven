import json
from itertools import groupby
from math import atan2, ceil, degrees, floor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

MODEL_ROOT = Path("/home/lmxxf/work/models")


def write_json(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def bounds(points, size):
    low = np.floor(np.min(points, axis=0)).astype(int)
    high = np.ceil(np.max(points, axis=0)).astype(int)
    return [
        max(0, int(low[0])),
        max(0, int(low[1])),
        min(size[0], int(high[0])),
        min(size[1], int(high[1])),
    ]


def union(boxes):
    return [
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    ]


def affine_points(points, affine):
    return np.asarray(points) @ affine[:, :2].T + affine[:, 2]


def snap_valley(ink_profile, x, radius=4):
    """Snap a vertical boundary to the lightest ink valley within ±radius pixels."""
    w = len(ink_profile)
    xi = int(round(x))
    lo = max(0, xi - radius)
    hi = min(w - 1, xi + radius)
    if lo >= hi:
        return float(np.clip(x, 0, w))
    best = lo + int(np.argmin(ink_profile[lo : hi + 1]))
    return float(best)


def black_grid(image):
    """Detect the physical row bands of monochrome ruled scans."""
    scale = min(1.0, 1050/image.width)
    width, height = round(image.width*scale), round(image.height*scale)
    rgb = cv2.resize(np.asarray(image),(width,height),interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    contrast = rgb.max(axis=2).astype(int)-rgb.min(axis=2)
    binary = ((gray<170)&(contrast<26)).astype(np.uint8)*255
    lines = cv2.HoughLinesP(binary,1,np.pi/720,max(40,width//10),
                             minLineLength=round(width*.49),maxLineGap=max(4,round(width*.009)))
    if lines is None:
        return [],0.0
    horizontal = []
    for x1,y1,x2,y2 in lines.reshape(-1,4):
        if x2==x1:
            continue
        slope = (int(y2)-int(y1))/(int(x2)-int(x1))
        if abs(slope)<.22:
            horizontal.append(((width/2-x1)*slope+y1,slope,min(x1,x2),max(x1,x2)))
    if len(horizontal)<8:
        return [],0.0
    clusters = []
    for segment in sorted(horizontal):
        if clusters and segment[0]-clusters[-1][-1][0] < max(6,width*.010):
            clusters[-1].append(segment)
        else:
            clusters.append([segment])
    rules = np.array([np.median(group,axis=0) for group in clusters])
    if len(rules)<8:
        return [],0.0
    gaps = np.diff(rules[:,0])
    plausible = gaps[(gaps>width*.018)&(gaps<width*.1)]
    if len(plausible)<7:
        return [],0.0
    pitch = float(np.median(plausible))
    valid = (gaps>=pitch*.65)&(gaps<=pitch*1.45)
    if valid.sum()<7 or valid.sum()<.42*len(gaps):
        return [],0.0
    angle = degrees(atan2(float(np.median(rules[:,1])),1))
    x1 = int(np.percentile(rules[:,2],15)/scale)
    x2 = int(np.percentile(rules[:,3],85)/scale)
    boxes = []
    for i,gap in enumerate(gaps):
        steps = max(1,round(gap/pitch))
        if not valid[i] and not (steps in (2,3) and abs(gap/steps-pitch)<pitch*.16):
            continue
        for index in range(steps):
            top = int((rules[i,0]+gap*index/steps+pitch*.08)/scale)
            bottom = int((rules[i,0]+gap*(index+1)/steps-pitch*.08)/scale)
            boxes.append([max(0,x1),max(0,top),min(image.width,x2),min(image.height,bottom)])
    return boxes,angle


def clean_grid_row(pixels, box):
    x1,y1,x2,y2 = box
    patch = pixels[y1:y2,x1:x2]
    gray = cv2.cvtColor(patch,cv2.COLOR_RGB2GRAY)
    ink = (gray<173).astype(np.uint8)
    vertical = cv2.morphologyEx(ink,cv2.MORPH_OPEN,
                                np.ones((max(5,round(ink.shape[0]*.79)),1),np.uint8))
    horizontal = cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,max(20,ink.shape[1]//5)),np.uint8))
    rules = cv2.dilate(vertical | horizontal,np.ones((3,3),np.uint8))
    residual = ink & (1-rules)
    active = np.flatnonzero(residual.mean(axis=0)>.035)
    if len(active)<max(8,round(ink.shape[0]*.4)) or residual.mean()<.009:
        return None
    patch[rules.astype(bool)] = 255
    pad = max(5,round(ink.shape[0]*.10))
    return [max(x1,x1+int(active[0])-pad),y1,min(x2,x1+int(active[-1])+pad),y2]


class OCR:
    def __init__(self):
        import torch
        from transformers import (
            PPOCRV5ServerDetForObjectDetection,
            PPOCRV5ServerDetImageProcessor,
            PPOCRV5ServerRecForTextRecognition,
            PPOCRV5ServerRecImageProcessor,
        )

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is required for PP-OCRv5 Server")
        self.torch = torch
        self.device = torch.cuda.get_device_name()
        det = MODEL_ROOT / "PP-OCRv5_server_det_safetensors"
        rec = MODEL_ROOT / "PP-OCRv5_server_rec_safetensors"
        self.det_proc = PPOCRV5ServerDetImageProcessor.from_pretrained(det, local_files_only=True)
        self.det = PPOCRV5ServerDetForObjectDetection.from_pretrained(det, local_files_only=True).eval().cuda()
        self.rec_proc = PPOCRV5ServerRecImageProcessor.from_pretrained(rec, local_files_only=True)
        self.rec = PPOCRV5ServerRecForTextRecognition.from_pretrained(rec, local_files_only=True).eval().cuda()

    def detect(self, image):
        batch = self.det_proc(
            images=image, return_tensors="pt", limit_side_len=1536, limit_type="min"
        ).to("cuda")
        with self.torch.inference_mode():
            prediction = self.det(pixel_values=batch.pixel_values)
        sizes = self.torch.tensor([[image.height, image.width]])
        boxes = self.det_proc.post_process_object_detection(
            prediction, target_sizes=sizes, box_threshold=0.45, unclip_ratio=1.45
        )[0]["boxes"]
        return boxes.cpu().numpy().astype(np.float32)

    def recognize_row_box(self, pixels, row_box, source_size, inverse, original_size, line_idx):
        """
        Recognize an entire merged physical row at once so grid lines never split characters,
        and expand spiky 1-step CTC centers into full character cells via Voronoi midpoints
        snapped to inter-character ink valleys.
        """
        x1, y1, x2, y2 = row_box
        pad_x = max(3, round((y2 - y1) * 0.12))
        x1 = max(0, x1 - pad_x)
        x2 = min(source_size[0], x2 + pad_x)
        width = max(x2 - x1, 2)
        height = max(y2 - y1, 2)
        patch = pixels[y1:y2, x1:x2]

        # Estimate vertical ink profile (suppressing red/pink grid lines by taking min(G, B) darkness)
        gray_no_red = np.minimum(patch[:, :, 1], patch[:, :, 2]).astype(np.float32)
        threshold = np.percentile(gray_no_red, 35)
        ink_col = np.mean(gray_no_red < min(threshold, 185.0), axis=0)

        model_input = self.rec_proc(
            images=Image.fromarray(patch), do_pad=False, return_tensors="pt"
        ).to("cuda")
        with self.torch.inference_mode():
            prediction = self.rec(**model_input).last_hidden_state[0]
            confidence, ids = prediction.max(dim=-1)
        ids, confidence = ids.tolist(), confidence.tolist()
        count = max(len(ids), 1)

        raw_tokens = []
        start = 0
        for token, steps in groupby(ids):
            end = start + len(list(steps))
            if token:
                glyph = self.rec_proc.character_list[token]
                conf = round(max(confidence[start:end]), 4)
                for offset, ch in enumerate(glyph):
                    s_f = start + (end - start) * offset / len(glyph)
                    e_f = start + (end - start) * (offset + 1) / len(glyph)
                    center_x = 0.5 * (s_f + e_f) * width / count
                    raw_tokens.append((ch, center_x, [start, end], conf))
            start = end

        if not raw_tokens:
            return []

        centers = [t[1] for t in raw_tokens]
        diffs = [
            centers[i + 1] - centers[i]
            for i in range(len(centers) - 1)
            if 0.25 * height <= (centers[i + 1] - centers[i]) <= 1.8 * height
        ]
        pitch = float(np.median(diffs)) if diffs else float(height * 0.92)
        half_w = 0.52 * pitch

        chars = []
        n_tok = len(raw_tokens)
        for i, (ch, cx, ctc_steps, conf) in enumerate(raw_tokens):
            if i > 0 and (cx - centers[i - 1]) <= 1.65 * pitch:
                mid_l = 0.5 * (centers[i - 1] + cx)
                left = snap_valley(ink_col, mid_l, radius=max(2, round(0.14 * pitch)))
            else:
                left = snap_valley(ink_col, max(0.0, cx - half_w), radius=3)

            if i + 1 < n_tok and (centers[i + 1] - cx) <= 1.65 * pitch:
                mid_r = 0.5 * (cx + centers[i + 1])
                right = snap_valley(ink_col, mid_r, radius=max(2, round(0.14 * pitch)))
            else:
                right = snap_valley(ink_col, min(float(width), cx + half_w), radius=3)

            if right <= left + 2:
                left = max(0.0, cx - half_w)
                right = min(float(width), cx + half_w)

            gx1, gx2 = x1 + left, x1 + right
            deskewed = np.float32([[gx1, y1], [gx2, y1], [gx2, y2], [gx1, y2]])
            original = affine_points(deskewed, inverse)
            chars.append({
                "char": ch,
                "bbox_2d": bounds(deskewed, source_size),
                "original_bbox_2d": bounds(original, original_size),
                "quad_2d": deskewed.round(2).tolist(),
                "ctc_steps": ctc_steps,
                "ctc_length": count,
                "confidence": conf,
                "fragment": line_idx,
            })
        return chars

    def recognize(self, original):
        candidates = []
        for turn in (0,180,90,270):
            image = original if not turn else original.transpose(
                {90:Image.Transpose.ROTATE_90,180:Image.Transpose.ROTATE_180,270:Image.Transpose.ROTATE_270}[turn])
            try:
                deskewed, result = self.recognize_oriented(image)
            except ValueError:
                continue
            chars = [c for line in result["lines"] for c in line["chars"]]
            han = sum(c["confidence"] for c in chars if "\u3400" <= c["char"] <= "\u9fff")
            candidates.append((han,turn,deskewed,result))
            if not turn and han>=75:
                break
        if not candidates:
            raise ValueError("PP-OCRv5 decoded no lines in four orientations")
        _,turn,deskewed,result = max(candidates,key=lambda item:item[0])
        result["orientation_degrees"] = turn
        if turn:
            w,h = original.size
            rotation = np.array({90:[[0,1,0],[-1,0,w]],180:[[-1,0,w],[0,-1,h]],270:[[0,-1,h],[1,0,0]]}[turn],float)
            matrix = np.vstack([result["original_to_deskewed"],[0,0,1]]) @ np.vstack([rotation,[0,0,1]])
            inverse = cv2.invertAffineTransform(matrix[:2])
            result["original_size"] = original.size
            result["original_to_deskewed"] = matrix[:2].tolist()
            for line in result["lines"]:
                for char in line["chars"]:
                    points = affine_points(char["quad_2d"],inverse)
                    char["original_bbox_2d"] = bounds(points,original.size)
        return deskewed,result

    def recognize_oriented(self, original):
        quads = self.detect(original)
        grid, grid_angle = black_grid(original)
        if not len(quads) and not grid:
            raise ValueError("PP-OCRv5 found no text")
        angles, weights = [], []
        for q in quads:
            dx, dy = q[1] - q[0]
            angle = degrees(atan2(dy, dx))
            if dx >= original.width * 0.07 and abs(angle) < 35:
                angles.append(angle)
                weights.append(float(dx) * (2 if q[:, 1].mean() > original.height / 2 else 1))
        order = np.argsort(angles)
        skew = next(
            (
                angles[i]
                for j, i in enumerate(order)
                if sum(weights[k] for k in order[: j + 1]) >= sum(weights) / 2
            ),
            0.0,
        )
        if grid:
            skew = grid_angle
        transform = np.float64([[1, 0, 0], [0, 1, 0]])
        image = original
        if abs(skew) > 0.8:
            transform = cv2.getRotationMatrix2D((original.width / 2, original.height / 2), skew, 1)
            corners = affine_points(
                [[0, 0], [original.width, 0], [original.width, original.height], [0, original.height]],
                transform,
            )
            low = np.floor(corners.min(axis=0))
            transform[:, 2] -= low
            width, height = np.ceil(corners.max(axis=0) - low).astype(int)
            pixels = cv2.warpAffine(
                np.asarray(original),
                transform,
                (int(width), int(height)),
                flags=cv2.INTER_CUBIC,
                borderValue=(255, 255, 255),
            )
            image = Image.fromarray(pixels)
            quads = self.detect(image)
            if grid:
                grid,_ = black_grid(image)

        inverse = cv2.invertAffineTransform(transform)
        pixels = np.asarray(image)

        # Group detected fragments into physical horizontal rows BEFORE recognition
        det_items = []
        for q in quads:
            b = bounds(q, image.size)
            h = b[3] - b[1]
            if h >= 8 and (b[2] - b[0]) >= 6:
                det_items.append({"bbox": b, "cy": 0.5 * (b[1] + b[3]), "h": h})

        rows = []
        for item in sorted(det_items, key=lambda d: d["cy"]):
            if rows:
                ref_cy = float(np.median([x["cy"] for x in rows[-1]]))
                ref_h = float(np.median([x["h"] for x in rows[-1]]))
                if abs(item["cy"] - ref_cy) <= 0.58 * min(ref_h, item["h"]):
                    rows[-1].append(item)
                    continue
            rows.append([item])

        lines = []
        for row in rows:
            row.sort(key=lambda r: r["bbox"][0])
            # Use robust vertical band (weighted by horizontal span) so tiny punctuation boxes don't shrink row height
            spans = [max(1, r["bbox"][2] - r["bbox"][0]) for r in row]
            main_boxes = [r["bbox"] for r, sp in zip(row, spans) if sp >= 0.15 * max(spans)] or [r["bbox"] for r in row]
            rx1 = min(r["bbox"][0] for r in row)
            rx2 = max(r["bbox"][2] for r in row)
            ry1 = min(b[1] for b in main_boxes)
            ry2 = max(b[3] for b in main_boxes)
            row_box = [rx1, ry1, rx2, ry2]

            chars = self.recognize_row_box(
                pixels, row_box, image.size, inverse, original.size, len(lines) + 1
            )
            if chars and any(c["char"].strip() for c in chars):
                lines.append({
                    "line": len(lines) + 1,
                    "raw_text": "".join(c["char"] for c in chars),
                    "bbox_2d": union([c["bbox_2d"] for c in chars]),
                    "row_band_y": [ry1, ry2],
                    "chars": chars,
                })

        method = "ppocr_detector"
        if grid:
            cleaned = pixels.copy()
            grid_lines = []
            for box in grid:
                active = clean_grid_row(cleaned,box)
                if active is None:
                    continue
                chars = self.recognize_row_box(cleaned,active,image.size,inverse,original.size,len(grid_lines)+1)
                if len(chars) >= 2:
                    grid_lines.append({"line":len(grid_lines)+1,
                                       "raw_text":"".join(c["char"] for c in chars),
                                       "bbox_2d":union([c["bbox_2d"] for c in chars]),
                                       "row_band_y":active[1::2],"chars":chars})
            if sum(len(l["chars"]) for l in grid_lines) > 1.18*sum(len(l["chars"]) for l in lines):
                lines = grid_lines
                method = "black_grid_row_bands"
        if not lines:
            raise ValueError("PP-OCRv5 decoded no lines")
        return image, {
            "lines": lines,
            "row_detection_method":method,
            "coordinate_space": "deskewed_image_pixels",
            "original_size": original.size,
            "image_size": image.size,
            "estimated_skew_degrees": round(float(skew), 3),
            "deskew_degrees": round(float(skew), 3) if image is not original else 0,
            "original_to_deskewed": transform.tolist(),
            "device": self.device,
        }


def align_lines(ocr, corrected):
    from difflib import SequenceMatcher

    by_id = {line["line"]: line for line in ocr["lines"]}
    ordered_ids = [row[0] for row in corrected]
    if not ordered_ids or ordered_ids != sorted(set(ordered_ids)):
        raise ValueError("Calibration did not retain an ordered, unique set of line IDs")
    output = []
    for line_id, text in corrected:
        line = by_id[line_id]
        old = line["chars"]
        chars = []
        for op, i, j, k, l in SequenceMatcher(None, line["raw_text"], text, autojunk=False).get_opcodes():
            if op == "delete":
                continue
            if j - i == l - k:
                for anchor, char in zip(old[i:j], text[k:l], strict=True):
                    chars.append(dict(anchor, char=char, alignment="ctc" if op == "equal" else "ctc_relabel"))
                continue
            if i < j:
                span = old[i:j]
                method = "ctc_resized_edit"
            else:
                span = old[max(0, i - 1) : min(len(old), i + 1)]
                method = "ctc_neighbor_insertion"
            adjusted = [
                {"char": char, "alignment": method, "support_ctc_steps": [c["ctc_steps"] for c in span]}
                for char in text[k:l]
            ]
            for field in ("bbox_2d", "original_bbox_2d"):
                x1, y1, x2, y2 = union([c[field] for c in span])
                avg_w = max(4, round((x2 - x1) / max(len(span), 1)))
                if op == "insert":
                    if i == 0:
                        x1, x2 = max(0, x1 - avg_w * (l - k)), x1
                    elif i == len(old):
                        x1, x2 = x2, x2 + avg_w * (l - k)
                    else:
                        gap_l, gap_r = old[i - 1][field][2], old[i][field][0]
                        if gap_r - gap_l >= 4:
                            x1, x2 = gap_l, gap_r
                        else:
                            mid = (gap_l + gap_r) // 2
                            half = max(3, avg_w * (l - k) // 2)
                            x1, x2 = mid - half, mid + half
                limit = ocr["image_size" if field == "bbox_2d" else "original_size"][0]
                x1 = min(limit - 1, max(0, x1))
                x2 = min(limit, max(x1 + 1, x2))
                for idx, char in enumerate(adjusted):
                    left = min(limit - 1, floor(x1 + (x2 - x1) * idx / len(adjusted)))
                    right = min(limit, max(left + 1, ceil(x1 + (x2 - x1) * (idx + 1) / len(adjusted))))
                    char[field] = [left, y1, right, y2]
            chars.extend(adjusted)
        if not chars or "".join(c["char"] for c in chars) != text:
            raise ValueError(f"Cannot align calibrated line {line_id}")
        output.append({
            "line": len(output) + 1,
            "source_line": line_id,
            "raw_text": line["raw_text"],
            "text": text,
            "chars": chars,
            "bbox_2d": union([c["bbox_2d"] for c in chars]),
        })
    box = union([l["bbox_2d"] for l in output])
    width, height = ocr["image_size"]
    crop = [max(0, box[0] - 14), max(0, box[1] - 14), min(width, box[2] + 14), min(height, box[3] + 14)]
    return {
        **ocr,
        "lines": output,
        "answer_region_bbox": crop,
        "excluded_source_lines": sorted(set(by_id) - set(ordered_ids)),
    }
