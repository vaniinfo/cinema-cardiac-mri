"""Record a returned doctor question sheet (fillable PDF). No model is run; nothing earlier is changed.

Reads the ticks and typed comments from the PDF form fields word for word, sorts them into definite answers,
tentative answers, free-text comments and requests for cine review (the rule is written into the output), and
recovers the two points the reader drew on the Question 7 picture as scan-grid coordinates. The points are kept as
Point 1 / Point 2: no anterior / inferior label is assigned without the reader's confirmation. The returned PDF is
copied unchanged into a new run folder.

Qualitative answers are NOT turned into numbers here: no slice is removed, no contour is changed and no volume is
recalculated. One reader, one case: this is expert feedback, not validation. Research prototype - not clinically validated.

    "$PY" -I scripts/record_doctor_response.py --pdf <returned.pdf> --sheet runs/<doctor_questions folder>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pymupdf  # noqa: E402

import review_case as rc  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
from cinepipe.measure import LV, MYO  # noqa: E402

BOX = "☐"


def read_form(doc) -> list[dict]:
    """Ticked boxes and typed text, each with the printed words around it (question, prompt, row, option)."""
    out = []
    for page in doc:
        words = [w for w in page.get_text("words") if w[4] != BOX]
        blocks = [b for b in page.get_text("blocks") if b[6] == 0]
        heading = next((b[4].strip().replace("\n", " ") for b in blocks if b[4].strip().startswith("Question")), None)
        prompts = [(b[1], " ".join(b[4].replace(BOX, " ").split())) for b in blocks if BOX not in b[4] and b[4].strip().endswith(("?", ":", "apply."))]
        # a bullet list printed just above a question can land in the same text block: keep only the bold question line(s)
        bold = [(ln["bbox"], " ".join(s["text"] for s in ln["spans"]).strip()) for blk in page.get_text("dict")["blocks"] if blk["type"] == 0
                for ln in blk["lines"] if ln["spans"] and all(s["flags"] & 16 for s in ln["spans"] if s["text"].strip())]  # fmt: skip
        for k, b in enumerate(blocks):
            if "•" in b[4] and BOX not in b[4] and b[4].strip().endswith(("?", ":", "apply.")):
                keep = [t for bb, t in bold if b[1] - 1 <= bb[1] <= b[3] + 1 and t and not t.startswith("Please watch")]
                prompts = [(y, " ".join(keep)) if y == b[1] and keep else (y, t) for y, t in prompts]
        widgets = list(page.widgets())
        boxes = [w for w in widgets if w.field_type_string == "CheckBox"]
        for w in widgets:
            r, val = w.rect, w.field_value
            if val in (None, "", "Off", False):
                continue
            same = lambda q: abs((q[1] + q[3]) / 2 - (r.y0 + r.y1) / 2) < 5  # noqa: E731
            line = sorted((q for q in words if same(q)), key=lambda q: q[0])
            row_boxes = sorted((b.rect.x0 for b in boxes if abs(b.rect.y0 - r.y0) < 5))
            above = [p for p in prompts if p[0] < r.y0]
            rec = {"page": page.number + 1, "question": heading, "prompt": above[-1][1] if above else None, "field": w.field_name}
            if w.field_type_string == "CheckBox":
                nxt = min((x for x in row_boxes if x > r.x0 + 1), default=1e9)
                rec["row"] = " ".join(q[4] for q in line if q[2] <= row_boxes[0]) or None
                rec["ticked"] = " ".join(q[4] for q in line if r.x1 - 1 <= q[0] < nxt)
                if nxt == 1e9:  # last box on its line: the label may wrap onto the next line
                    wrap = [q for q in words if r.y1 < (q[1] + q[3]) / 2 < r.y1 + 16 and not any(abs(b.rect.y0 - q[1]) < 6 for b in widgets)]
                    rec["ticked"] = " ".join([rec["ticked"], *(q[4] for q in sorted(wrap, key=lambda q: q[0]))])
            else:
                rec["label"] = " ".join(q[4] for q in line if q[2] <= r.x0 + 1)
                rec["text"] = str(val).strip()
            out.append(rec)
    return out


def drawn_marks(page, bbox) -> list[tuple[float, float]]:
    """Centres (PDF points) of coloured shapes drawn on top of the picture. Grey/black/white page furniture is ignored."""
    rects = []
    inside = lambda r: bbox.contains(pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))  # noqa: E731
    for g in page.get_drawings():
        f, r = g.get("fill") or g.get("color"), g["rect"]
        if f and max(f) - min(f) > 0.2 and inside(r):
            rects.append(pymupdf.Rect(r))
    for a in page.annots() or []:  # marks made with a PDF viewer's pen / highlighter are stored as annotations
        if a.type[1] in ("Ink", "Circle", "Square", "Line", "PolyLine", "Polygon", "Stamp") and inside(a.rect):
            rects.append(pymupdf.Rect(a.rect))
    groups: list[pymupdf.Rect] = []
    for r in rects:
        for g in groups:
            if abs((g.x0 + g.x1) - (r.x0 + r.x1)) < 24 and abs((g.y0 + g.y1) - (r.y0 + r.y1)) < 24:
                g |= r
                break
        else:
            groups.append(pymupdf.Rect(r))
    return [((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2) for g in groups]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True, type=Path)
    ap.add_argument("--sheet", required=True, type=Path, help="the doctor_questions run folder that was sent")
    ap.add_argument("--reader", default="not recorded on the sheet")
    args = ap.parse_args()
    sheet = args.sheet if args.sheet.is_absolute() else ROOT / args.sheet
    sman = json.loads((sheet / "manifest.json").read_text())
    v2 = ROOT / sman["source_v2_run"]
    man = json.loads((v2 / "manifest.json").read_text())
    conv, case, series = man["conversion"], man["case"], man["series"]
    grid = lambda g: Grid(tuple(g["origin"]), tuple(g["spacing"]), tuple(g["direction"]), tuple(g["size"]))  # noqa: E731
    native = grid(conv["native_grid"])
    models = list(man["models"])
    ph = json.loads((v2 / "review" / "phase_selection.json").read_text())
    ed = ph["reference_ed_phase"]

    doc = pymupdf.open(args.pdf)
    form = read_form(doc)

    # ---- Question 7: the reader's two marks -> scan-grid index and patient (LPS) coordinates
    # A follow-up sheet (case-specific follow-up script, kept local) shows the earlier marks again on its Question 5 picture.
    followup = "doctor_response_run" in sman
    prev = json.loads((ROOT / sman["doctor_response_run"] / "q7_landmarks.json").read_text())["landmarks"] if followup else None
    qn = 5 if followup else 7
    page = next(p for p in doc if p.get_text().lstrip().startswith(f"Question {qn}"))
    info = max(page.get_image_info(), key=lambda i: i["width"] * i["height"])
    bbox = pymupdf.Rect(info["bbox"])
    marks = drawn_marks(page, bbox)
    z_mid = prev["scan_slice"] if followup else sman["slices"]["q1_q2_q7_q8_mid"]["original_scan_slice"]
    if followup:
        ed = prev["frame"]
    export = Path(conv["source"]).parts[2]
    image = rc.read_xyzt(ROOT / "data/processed" / export / case / f"S{series}" / "sax_native.nii.gz").astype(np.float32)
    centre_s = np.argwhere(np.isin(rc.read_xyzt(v2 / models[0] / "mask_scan_grid_prob_restored.nii.gz")[..., ed], (LV, MYO)))[:, :2].mean(axis=0)
    win = np.percentile(image[:, :, z_mid, :], [1.0, 99.5])
    # same figure geometry as doctor_questions_docx.py (Question 7 picture); the PDF picture is this whole figure
    fig, ax = plt.subplots(figsize=(7.2, 7.3), facecolor="white")
    rc.draw_model_panel(ax, image[:, :, z_mid, ed], None, None, native.spacing, win, centre_s)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.01)
    fig.canvas.draw()
    inv = ax.transData.inverted()
    to_index = lambda x, y: inv.transform(((x - bbox.x0) / bbox.width * fig.bbox.width, (1 - (y - bbox.y0) / bbox.height) * fig.bbox.height))  # noqa: E731
    pts = [np.asarray(to_index(*m), float) for m in marks]
    mm_per_pt = float(abs(to_index(bbox.x0 + 1, bbox.y0)[0] - to_index(bbox.x0, bbox.y0)[0]) * native.spacing[0])
    landmarks = None
    if followup and len(pts) == 2:
        # Each new mark belongs to the earlier point it is nearest to (the two points are far apart).
        old = {k: np.array(prev[k]["index_xy"]) for k in ("point_1_upper_on_page", "point_2_lower_on_page")}
        near = [min(old, key=lambda k: np.linalg.norm(old[k] - p)) for p in pts]
        ticks = {r["prompt"]: [x["ticked"] for x in form if "ticked" in x and x["prompt"] == r["prompt"]] for r in form if "ticked" in r and (r["prompt"] or "").startswith("Point ")}
        names = {k: ticks.get(f"Point {n} is the:", []) for n, k in ((1, "point_1_upper_on_page"), (2, "point_2_lower_on_page"))}
        clear = sorted(near) == sorted(old) and all(len(v) == 1 and not v[0].lower().startswith("cannot") for v in names.values()) and len({v[0] for v in names.values() if v}) == 2
        landmarks = {"scan_slice": z_mid, "frame": ed, "source": f"reader marks drawn again on follow-up Question 5 ({args.reader})"}
        for p, k in zip(pts, near):
            lps = native.index_to_physical([*p, float(z_mid)])
            landmarks[k] = {
                "index_xy": [round(float(v), 2) for v in p], "lps_mm": [round(float(v), 2) for v in lps],
                "earlier_mark_index_xy": prev[k]["index_xy"], "moved_from_earlier_mark_mm": round(float(np.linalg.norm((p - old[k]) * np.array(native.spacing[:2]))), 1),
                "reader_ticked": names[k],
            }  # fmt: skip
        if sorted(near) == sorted(old):
            landmarks["separation_mm"] = round(float(np.linalg.norm(np.array(landmarks["point_1_upper_on_page"]["lps_mm"]) - np.array(landmarks["point_2_lower_on_page"]["lps_mm"]))), 1)
        landmarks["anterior_inferior_labels"] = (
            "CONFIRMED BY THE READER: " + "; ".join(f"Point {n} = {names[k][0]}" for n, k in ((1, "point_1_upper_on_page"), (2, "point_2_lower_on_page")))
            if clear else "NOT ASSIGNED. The reader's ticks do not give one clear, different label for each point.")
        landmarks["precision"] = f"each drawn mark is about {10 * mm_per_pt:.0f} mm across on the image; treat each point as +/- {5 * mm_per_pt:.1f} mm"
        landmarks["status"] = "one reader, one slice, one frame. Preserved only; not used for any regional result. The earlier marks are kept in the earlier response folder."
    elif len(pts) == 2:
        order = np.argsort([p[1] for p in pts])  # Point 1 = the upper mark on the page, Point 2 = the lower one
        pts = [pts[i] for i in order]
        lps = [native.index_to_physical([*p, float(z_mid)]) for p in pts]
        landmarks = {
            "scan_slice": z_mid, "frame": ed, "source": f"reader marks on Question 7 ({args.reader})",
            "point_1_upper_on_page": {"index_xy": [round(float(v), 2) for v in pts[0]], "lps_mm": [round(float(v), 2) for v in lps[0]]},
            "point_2_lower_on_page": {"index_xy": [round(float(v), 2) for v in pts[1]], "lps_mm": [round(float(v), 2) for v in lps[1]]},
            "separation_mm": round(float(np.linalg.norm(lps[0] - lps[1])), 1),
            "anterior_inferior_labels": "NOT ASSIGNED. The reader did not write A / I on the marks. Do not label them without the reader's confirmation.",
            "precision": f"each drawn mark is about {9 * mm_per_pt:.0f} mm across on the image; treat each point as +/- {4.5 * mm_per_pt:.1f} mm",
            "status": "one reader, one slice, one frame. Preserved only; not used for any regional result.",
        }  # fmt: skip

    # ---- sort the answers. Rule (also written to the output): see RULE below. Wording is never changed.
    hedges = ('i believe', 'i think', "i dont think", "i don't think", 'probably', 'maybe', 'not sure')
    cine_words = ('full cine', 'cine images', 'other views')
    by_q: dict = {}
    for r in form:
        by_q.setdefault(r['question'], []).append(r)
    sorted_out = {'definite_answers': [], 'tentative_answers': [], 'comments_verbatim': [], 'requests_for_cine_review': []}
    for q, items in by_q.items():
        asks_cine = any('text' in r and any(w in r['text'].lower() for w in cine_words) for r in items)
        hedged_q = followup and any('text' in r and any(h in r['text'].lower() for h in hedges) for r in items)
        for r in items:
            if 'text' in r:
                kind = 'requests_for_cine_review' if any(w in r['text'].lower() for w in cine_words) else 'comments_verbatim'
                sorted_out[kind].append({'question': q, 'field_label': r['label'], 'text': r['text'], 'hedged_wording': any(h in r['text'].lower() for h in hedges)})
                continue
            same = [x for x in items if 'ticked' in x and x['prompt'] == r['prompt'] and x.get('row') == r.get('row')]
            multi_ok = 'all that apply' in (r['prompt'] or '').lower()
            reasons = []
            if len(same) > 1 and not multi_ok:
                reasons.append('more than one box ticked for this item: ' + ' + '.join(x['ticked'] for x in same))
            if r['ticked'].lower().startswith('cannot assess'):
                reasons.append('the reader ticked Cannot assess')
            if asks_cine:
                reasons.append('the reader asked for cine review on this question')
            if hedged_q:
                reasons.append("the reader's typed comment on this question uses hedged wording (maybe / I don't think)")
            rec = {'question': q, 'prompt': r['prompt'], 'row': r.get('row'), 'ticked': r['ticked']}
            if reasons:
                sorted_out['tentative_answers'].append({**rec, 'why_tentative': reasons})
            else:
                sorted_out['definite_answers'].append(rec)
    RULE = ('A tick is DEFINITE when it is the only box ticked for its item (or the item says select all that apply), it is not Cannot assess, and the reader did not ask for '
            'cine review anywhere on that question. Otherwise it is TENTATIVE, with the reason. Typed text is kept word for word: text that asks for the cine or other views is '
            'listed under requests for cine review, all other text under comments. hedged_wording flags phrases such as I believe / I think. This sorting is ours, not the reader.')
    if followup:
        RULE += ' Follow-up sheets only: ticks on a question whose typed comment uses hedged wording are also TENTATIVE.'

    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_{case}_S{series}_{'followup_response' if followup else 'doctor_response_v2'}"
    out.mkdir(parents=True)
    kept = out / "returned_sheet_as_received.pdf"
    shutil.copy2(args.pdf, kept)

    # ---- check picture: the reader's page next to the recovered points on the scan slice
    pm = page.get_pixmap(dpi=200, clip=bbox)
    shot = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width, pm.n)[..., :3]
    for p in pts:
        ax.plot(p[0], p[1], marker="o", ms=16, mfc="none", mec="cyan", mew=1.6)
    ax.set_title(f"Recovered points (cyan rings) on scan slice {z_mid}, frame {ed}", fontsize=11)
    fig.canvas.draw()
    mine = np.asarray(fig.canvas.buffer_rgba())[..., :3]
    plt.close(fig)
    f2, axs = plt.subplots(1, 2, figsize=(15, 7.7), facecolor="white")
    for a_, im, t in ((axs[0], shot, "Reader's marks, as returned"), (axs[1], mine, "Our reading of the marks")):
        a_.imshow(im)
        a_.set_title(t, fontsize=12)
        a_.axis("off")
    f2.tight_layout()
    f2.savefig(out / f"q{qn}_marks_check.png", dpi=130)
    plt.close(f2)

    extra = []
    if followup:  # the reader's names for the long-axis views (we did not name them)
        views = {}
        for v in sman["long_axis_views"]:
            t = [r["ticked"] for r in form if "ticked" in r and (r.get("row") or "").strip() == f"View {v['view']}:"]
            views[f"view_{v['view']}"] = {"series": v["series"], "reader_ticked": t, "name_from_reader": t[0] if len(t) == 1 and t[0] not in ("Other", "Not sure") else None}
        (out / "long_axis_view_names_from_reader.json").write_text(json.dumps({"source": f"follow-up Question 1 ({args.reader})", "views": views,
            "status": "one reader. Names are the reader's, not ours."}, indent=1))  # fmt: skip
        extra = ["long_axis_view_names_from_reader.json"]

    (out / "responses.json").write_text(json.dumps(form, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / f"q{qn}_landmarks.json").write_text(json.dumps({"marks_found": len(pts), "landmarks": landmarks}, indent=1))
    (out / "responses_sorted.json").write_text(json.dumps({"rule": RULE, "counts": {k: len(v) for k, v in sorted_out.items()}, **sorted_out,
        "not_done_on_purpose": "No slice removed, no contour changed, no volume recalculated from these qualitative answers."}, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps({
        "created": datetime.now().isoformat(timespec="seconds"), "what": "record of a returned doctor question sheet (no model run)",
        "command": f"python scripts/record_doctor_response.py --pdf <returned pdf> --sheet {sheet.relative_to(ROOT).as_posix()}",
        "case": case, "series": series, "sheet_sent": sheet.relative_to(ROOT).as_posix(), "source_v2_run": v2.relative_to(ROOT).as_posix(),
        "reader": args.reader, "returned_pdf_sha256": hashlib.sha256(kept.read_bytes()).hexdigest(),
        "fields_filled": len(form), "boxes_ticked": sum("ticked" in r for r in form), f"q{qn}_marks_found": len(pts),
        "outputs": ["returned_sheet_as_received.pdf", "responses.json", "responses_sorted.json", f"q{qn}_landmarks.json", f"q{qn}_marks_check.png", *extra],
        "note": "Expert feedback from one reader on one case. Not validation. The reader saw the per-slice areas printed on the pictures.",
    }, indent=1))  # fmt: skip
    print(out.relative_to(ROOT).as_posix())
    for r in form:
        print(f"  p{r['page']} | {r.get('prompt')} | {r.get('row') or r.get('label') or ''} -> {r.get('ticked') or r.get('text')}")
    print(json.dumps(landmarks, indent=1))
    print(json.dumps(sorted_out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
