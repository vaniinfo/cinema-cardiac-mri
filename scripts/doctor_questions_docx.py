"""Short, picture-by-picture question sheet for a clinician (Word document). No model is run.

One question per page, each with its own cropped picture drawn from the cached predictions of a
v2 folder (model-grid outlines on the resampled model-input image, next to the nearby original scan
slice). The question pictures carry the area inside each outline and the volume that slice adds
(user request). Whole-heart volumes and EF stay in a short OPTIONAL appendix at the end, to be
looked at after answering.
Research prototype - not clinically validated.

    "$PY" -I scripts/doctor_questions_docx.py --v2 runs/<v2 folder>
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Inches, Pt, RGBColor  # noqa: E402

import review_case as rc  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
from cinepipe.local_config import load_clinical_config  # noqa: E402
from cinepipe.measure import LV, MYO, RV  # noqa: E402
from cinepipe.preprocess import native_to_model  # noqa: E402
from cinepipe.viz import LABEL_HEX  # noqa: E402

BOX = "☐"  # empty tick box
CANNOT = "Cannot assess from these images"
DISPLAY = {"acdc_sax_0": "ACDC model", "mnms_sax_0": "M&Ms model", "mnms2_sax_0": "M&Ms-2 model"}
STROKE = [pe.withStroke(linewidth=2.5, foreground="black")]


def export_pdf(docx_path: Path) -> Path | None:
    """PDF copy through the locally installed Microsoft Word (nothing leaves this machine). None if Word is not available."""
    pdf = docx_path.with_suffix('.pdf')
    ps = ("$w = New-Object -ComObject Word.Application; $w.Visible = $false; try { $d = $w.Documents.Open('%s', $false, $true); "
          "$d.ExportAsFixedFormat('%s', 17, $false, 0); $d.Close($false) } finally { $w.Quit() }" % (docx_path, pdf))
    try:
        subprocess.run(['powershell', '-NoProfile', '-Command', ps], check=True, capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return None
    return pdf if pdf.exists() else None


def make_fillable(pdf: Path) -> tuple[int, int]:
    """Turn every printed tick box into a clickable check box and every answer line into a text field (in place)."""
    import pymupdf

    doc = pymupdf.open(pdf)
    n_box = n_text = 0
    for page in doc:
        boxes = page.search_for(BOX)
        lines = [pymupdf.Rect(w[:4]) for w in page.get_text('words') if len(w[4]) >= 6 and set(w[4]) == {'_'}]
        for r in boxes:  # hide the printed box, then put a real check box in its place
            page.draw_rect(r + (-0.5, -0.5, 0.5, 0.5), color=(1, 1, 1), fill=(1, 1, 1), width=0)
        for r in boxes:
            w = pymupdf.Widget()
            side = min(r.width, r.height) * 0.78
            cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2 + 0.6
            w.rect = pymupdf.Rect(cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2)
            w.field_type = pymupdf.PDF_WIDGET_TYPE_CHECKBOX
            w.field_name = f'p{page.number + 1}_box{n_box}'
            w.field_value = False
            w.border_color, w.border_width, w.fill_color = (0, 0, 0), 0.8, (1, 1, 1)
            page.add_widget(w)
            n_box += 1
        for r in lines:
            w = pymupdf.Widget()
            w.rect = pymupdf.Rect(r.x0, r.y0 - 1, r.x1, r.y1 - 1)
            w.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
            w.field_name = f'p{page.number + 1}_text{n_text}'
            w.text_fontsize = 10
            page.add_widget(w)
            n_text += 1
    tmp = pdf.with_suffix('.tmp.pdf')
    doc.save(tmp, garbage=3, deflate=True)
    doc.close()
    tmp.replace(pdf)
    return n_box, n_text


def join_names(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v2", required=True, type=Path)
    ap.add_argument("--note", default=None, help="red note under the title (default: sheet_note in the local clinical config)")
    ap.add_argument("--clinical-config", type=Path, default=None, help="local-only clinical config (see docs/data_schemas.md)")
    args = ap.parse_args()
    ccfg = load_clinical_config(args.clinical_config, required=False)
    if args.note is None:
        args.note = ccfg["sheet_note"]
    v2 = args.v2 if args.v2.is_absolute() else ROOT / args.v2
    man = json.loads((v2 / "manifest.json").read_text())
    conv, case, series = man["conversion"], man["case"], man["series"]
    export = Path(conv["source"]).parts[2]
    native = Grid(tuple(conv["native_grid"]["origin"]), tuple(conv["native_grid"]["spacing"]), tuple(conv["native_grid"]["direction"]), tuple(conv["native_grid"]["size"]))
    image = rc.read_xyzt(ROOT / "data/processed" / export / case / f"S{series}" / "sax_native.nii.gz").astype(np.float32)
    ph = json.loads((v2 / "review" / "phase_selection.json").read_text())
    ed, es = ph["reference_ed_phase"], ph["reference_es_phase"]
    models = list(man["models"])
    name = {n: DISPLAY.get(n, n) for n in models}
    A, G, MI = {}, {}, {}
    for n in models:
        rec = man["models"][n]
        G[n] = Grid(tuple(rec["model_grid"]["origin"]), tuple(rec["model_grid"]["spacing"]), tuple(rec["model_grid"]["direction"]), tuple(rec["model_grid"]["size"]))
        A[n] = rc.read_xyzt(v2 / n / "mask_model_grid.nii.gz").astype(np.uint8)
        MI[n] = native_to_model(image[..., [ed, es]], native, G[n], False)  # frames 0 = ED, 1 = ES
    ti = {ed: 0, es: 1}
    prov = man["models"][models[0]]["restoration"]["provenance_nearest_model_slice"]
    ci0 = prov[0]["source_index_continuous"]
    dz, dzm = native.spacing[2], G[models[0]].spacing[2]
    nz, nk = native.size[2], G[models[0]].size[2]
    scan_of = lambda k: int(np.clip(round((k - ci0) * dzm / dz), 0, nz - 1))  # noqa: E731  nearest original scan slice
    if not conv["slice_order_native"].startswith("apex"):
        raise SystemExit("this script assumes slice 0 is at the apical end")

    # slices used by the questions, chosen from the predictions (no anatomy is assumed)
    lv_any = [any((A[n][:, :, k, t] == LV).any() for n in models for t in (ed, es)) for k in range(nk)]
    rv_any_ed = [any((A[n][:, :, k, ed] == RV).any() for n in models) for k in range(nk)]
    k_last_lv = max(k for k in range(nk) if lv_any[k])    # most basal model slice with an LV outline
    k_rv_top = max(k for k in range(nk) if rv_any_ed[k])  # most basal model slice with an RV outline at ED
    k_apex = min(k for k in range(nk) if lv_any[k])
    full = [k for k in range(nk) if all((A[n][:, :, k, t] == LV).any() for n in models for t in (ed, es))]
    k_mid = full[len(full) // 2]

    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_{case}_S{series}_v11_doctor_questions"
    (out / "figures").mkdir(parents=True)
    centre_m = {n: np.argwhere(np.isin(A[n][..., ed], (LV, MYO)))[:, :2].mean(axis=0) for n in models}
    centre_s = np.argwhere(np.isin(rc.read_xyzt(v2 / models[0] / "mask_scan_grid_prob_restored.nii.gz")[..., ed], (LV, MYO)))[:, :2].mean(axis=0)
    win_s = lambda z: np.percentile(image[:, :, z, :], [1.0, 99.5])  # noqa: E731
    win_m = lambda n, k: np.percentile(MI[n][:, :, k, :], [1.0, 99.5])  # noqa: E731
    LEGEND = ("What the AI labelled:  green = left ventricle (LV) blood,  yellow = outer edge of the LV wall,  blue = right ventricle (RV) blood.\n"
              "Numbers = area inside that outline, and the blood volume this one slice adds. Computer estimates, not checked by an expert.")

    def annotate(ax, lab, n, half_mm, fontsize, with_ml):
        """Write the area inside each outline on the image, with a dotted leader line to the outline."""
        sx, sy = G[n].spacing[0], G[n].spacing[1]
        c = centre_m[n]
        items = [("LV blood", lab == LV, LABEL_HEX[LV], (0.82, 0.09), True), ("LV wall (muscle)", lab == MYO, LABEL_HEX[MYO], (0.80, 0.91), False), ("RV blood", lab == RV, LABEL_HEX[RV], (0.17, 0.91), True)]
        corners = [(0.82, 0.09), (0.80, 0.91), (0.17, 0.91), (0.17, 0.09)]
        every = np.argwhere(lab > 0).astype(float)
        to_px = lambda f: (c[0] + (f[0] - 0.5) * 2 * half_mm / sx, c[1] + (f[1] - 0.5) * 2 * half_mm / sy)  # noqa: E731
        clear_mm = lambda f: float(np.hypot((every[:, 0] - to_px(f)[0]) * sx, (every[:, 1] - to_px(f)[1]) * sy).min())  # noqa: E731
        used = []
        for text, mask, colour, pref, cavity in items:
            if not mask.any():
                continue
            # keep the usual corner unless the box would sit on an outline; then use the clearest free corner
            free = [f for f in corners if f not in used]
            spot = pref if pref in free and clear_mm(pref) >= 0.3 * half_mm else max(free, key=clear_mm)
            used.append(spot)
            area = float(mask.sum() * sx * sy)
            pts = np.argwhere(mask).astype(float)
            tx, ty = to_px(spot)
            anchor = pts[np.argmin(np.hypot(pts[:, 0] - tx, pts[:, 1] - ty))]
            ax.plot([anchor[0], tx], [anchor[1], ty], color=colour, ls=":", lw=1.4)
            label = f"{text}\n{area:,.0f} mm²" + (f"\nadds {area * dzm / 1000:.1f} ml" if with_ml and cavity else "")
            ax.text(tx, ty, label, color="white", fontsize=fontsize, ha="center", va="center", path_effects=STROKE,
                    bbox={"facecolor": "black", "edgecolor": colour, "linewidth": 1.4, "boxstyle": "round,pad=0.3", "alpha": 0.78})  # fmt: skip

    def four_panel(fname, k, t, tag, zoom_mm=None):
        """Nearby original scan slice (no lines) + the three models' outlines, with areas, on the resampled model slice."""
        z = scan_of(k)
        fig, axes = plt.subplots(2, 2, figsize=(11, 11.15), facecolor="white")
        axes = axes.ravel()
        rc.draw_model_panel(axes[0], image[:, :, z, t], None, None, native.spacing, win_s(z), centre_s)
        axes[0].set_title(f"Nearby original scan slice (no lines)\nscan slice {z} of 0-{nz - 1}, frame {t}", fontsize=12, fontweight="bold")
        for j, n in enumerate(models):
            rc.draw_model_panel(axes[j + 1], MI[n][:, :, k, ti[t]].astype(np.float32), A[n][:, :, k, t], None, G[n].spacing, win_m(n, k), centre_m[n])
            axes[j + 1].set_title(f"Resampled image with AI outline: {name[n]}\nmodel slice {k} of 0-{nk - 1}, frame {t}", fontsize=12, fontweight="bold")
        if zoom_mm:
            for ax, c, sp in [(axes[0], centre_s, native.spacing)] + [(axes[j + 1], centre_m[n], G[n].spacing) for j, n in enumerate(models)]:
                ax.set_xlim(c[0] - zoom_mm / sp[0], c[0] + zoom_mm / sp[0])
                ax.set_ylim(c[1] + zoom_mm / sp[1], c[1] - zoom_mm / sp[1])
        for j, n in enumerate(models):
            annotate(axes[j + 1], A[n][:, :, k, t], n, zoom_mm or rc.HALF_MM, 14, True)
        fig.text(0.5, 0.008, LEGEND, ha="center", fontsize=10.5, color="#444444", linespacing=1.4)
        fig.subplots_adjust(left=0.005, right=0.995, top=0.95, bottom=0.063, wspace=0.02, hspace=0.135)  # no figure title: the Word heading above the picture says what it is (tag kept for callers)
        path = out / "figures" / f"{fname}.png"
        fig.savefig(path, dpi=300, facecolor="white")
        plt.close(fig)
        return path, z

    def which(k, t, value):
        return [name[n] for n in models if (A[n][:, :, k, t] == value).any()]

    figs = {}
    figs["q1"], z_mid = four_panel("q1_mid_end_diastole", k_mid, ed, "Middle of the heart - heart at its fullest (end-diastole)")
    figs["q2"], _ = four_panel("q2_mid_end_systole", k_mid, es, "Middle of the heart - heart at its most squeezed (end-systole)")
    figs["q3"], z_b = four_panel("q3_base_end_diastole", k_last_lv, ed, "Near the valves (base) - heart at its fullest (end-diastole)")
    figs["q4"], z_r = four_panel("q4_above_base_end_diastole", k_rv_top, ed, "One slice higher, towards the valves - heart at its fullest (end-diastole)")
    figs["q5"], _ = four_panel("q5_base_end_systole", k_last_lv, es, "Near the valves (base), same slice as question 3 - heart at its most squeezed (end-systole)")
    figs["q6"], z_a = four_panel("q6_apex_end_diastole", k_apex, ed, "Tip of the heart (apex) - heart at its fullest (end-diastole)", zoom_mm=45.0)
    fig, ax = plt.subplots(figsize=(7.2, 7.3), facecolor="white")
    rc.draw_model_panel(ax, image[:, :, z_mid, ed], None, None, native.spacing, win_s(z_mid), centre_s)
    ax.set_title(f"Original scan slice {z_mid} of 0-{nz - 1}, frame {ed} (middle of the heart, end-diastole)\nPlease mark two X's where the RV wall joins the LV wall", fontsize=11.5, fontweight="bold")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.01)
    figs["q7"] = out / "figures" / "q7_mark_rv_attachment_points.png"
    fig.savefig(figs["q7"], dpi=300, facecolor="white")
    plt.close(fig)
    n0 = models[0]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.8), facecolor="white")
    for ax, lab, title in ((axes[0], None, "Resampled image, no lines"), (axes[1], np.where(A[n0][:, :, k_mid, ed] == LV, LV, 0).astype(np.uint8), f"Resampled image with AI outline: {name[n0]}")):
        rc.draw_model_panel(ax, MI[n0][:, :, k_mid, 0].astype(np.float32), lab, None, G[n0].spacing, win_m(n0, k_mid), centre_m[n0])
        ax.set_xlim(centre_m[n0][0] - 38, centre_m[n0][0] + 38)
        ax.set_ylim(centre_m[n0][1] + 38, centre_m[n0][1] - 38)
        ax.set_title(f"{title}\nmodel slice {k_mid} of 0-{nk - 1}, frame {ed}", fontsize=11.5, fontweight="bold")
    fig.suptitle("Close-up of the LV blood pool, middle of the heart, end-diastole", fontsize=13, y=0.995)
    fig.text(0.5, 0.01, "The dark spots inside the bright blood pool are the papillary muscles. The green line goes around them, so they are counted as blood.", ha="center", fontsize=10, color="#444444")
    fig.subplots_adjust(left=0.005, right=0.995, top=0.85, bottom=0.06, wspace=0.02)
    figs["q8"] = out / "figures" / "q8_papillary_muscles.png"
    fig.savefig(figs["q8"], dpi=300, facecolor="white")
    plt.close(fig)

    # ------------------------------------------------------------------ appendix data and figures (whole-heart measurements)
    wv = list(csv.DictReader((v2 / "review" / "whole_ventricle_summary.csv").open()))
    lv_rows = {r["model"]: r for r in wv if r["grid"].startswith("model") and r["ventricle"] == "LV" and r["phase_basis"].startswith("common")}
    rv_rows = {r["model"]: r for r in wv if r["grid"].startswith("model") and r["ventricle"] == "RV"}
    px = lambda n: G[n].spacing[0] * G[n].spacing[1]  # noqa: E731
    slice_ml = {n: {t: (A[n][..., t] == LV).sum(axis=(0, 1)) * px(n) * dzm / 1000.0 for t in (ed, es)} for n in models}
    for n in models:  # the table must equal the sum of the slices shown
        if abs(slice_ml[n][ed].sum() - float(lv_rows[n]["edv_ml"])) > 0.06 or abs(slice_ml[n][es].sum() - float(lv_rows[n]["esv_ml"])) > 0.06:
            raise SystemExit(f"{n}: per-slice volumes do not add up to the stored whole-ventricle values")

    # A2: annotated middle slice, three models, ED and ES, areas written inside the image
    fig, axes = plt.subplots(2, 3, figsize=(15, 10.4), facecolor="black")
    for i, (tag, t) in enumerate((("End-diastole", ed), ("End-systole", es))):
        for j, n in enumerate(models):
            ax = axes[i, j]
            lab = A[n][:, :, k_mid, t]
            rc.draw_model_panel(ax, MI[n][:, :, k_mid, ti[t]].astype(np.float32), lab, None, G[n].spacing, win_m(n, k_mid), centre_m[n])
            annotate(ax, lab, n, rc.HALF_MM, 10.5, True)
            ax.set_title(f"{name[n]} - {tag} (frame {t})\nresampled image, model slice {k_mid}", color="white", fontsize=11.5)
    fig.suptitle("Areas measured on one middle slice (computer outlines, not validated)", color="white", fontsize=14, y=0.985)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.91, bottom=0.01, wspace=0.03, hspace=0.12)
    figs["a2"] = out / "figures" / "a2_annotated_middle_slice.png"
    fig.savefig(figs["a2"], dpi=300, facecolor="black")
    plt.close(fig)

    # A3: how the whole-heart LV volume is added up (illustrated with one model; not a preference)
    fig, axes = plt.subplots(4, 5, figsize=(15, 12.6), facecolor="black")
    for r0, (tag, t) in enumerate((("End-diastole", ed), ("End-systole", es))):
        for k in range(nk):
            ax = axes[2 * r0 + k // 5, k % 5]
            lab = np.where(A[n0][:, :, k, t] == LV, LV, 0).astype(np.uint8)
            rc.draw_model_panel(ax, MI[n0][:, :, k, ti[t]].astype(np.float32), lab, None, G[n0].spacing, win_m(n0, k), centre_m[n0])
            area = float((lab == LV).sum() * px(n0))
            text = f"slice {k}: no LV outline\n0 ml" if area == 0 else f"slice {k}: {area:,.0f} mm² x {dzm:.0f} mm\n= {area * dzm / 1000:.1f} ml"
            ax.text(0.5, 0.04, text, transform=ax.transAxes, color="white", fontsize=10.5, ha="center", va="bottom", path_effects=STROKE,
                    bbox={"facecolor": "black", "edgecolor": LABEL_HEX[LV], "linewidth": 1.2, "boxstyle": "round,pad=0.25", "alpha": 0.78})  # fmt: skip
            if k == 0:
                ax.set_title(f"{tag} (frame {t}): sum of the 10 slices = {slice_ml[n0][t].sum():.1f} ml", color="white", fontsize=12.5, loc="left")
    fig.suptitle(f"How the whole-heart LV volume is added up - shown for the {name[n0]} only as an illustration (slice 0 = tip, slice {nk - 1} = towards the valves)", color="white", fontsize=13, y=0.99)
    fig.subplots_adjust(left=0.005, right=0.995, top=0.935, bottom=0.005, wspace=0.02, hspace=0.1)
    figs["a3"] = out / "figures" / "a3_volume_slice_by_slice.png"
    fig.savefig(figs["a3"], dpi=300, facecolor="black")
    plt.close(fig)

    # ------------------------------------------------------------------ Word document
    doc = Document()
    for sec in doc.sections:
        sec.left_margin = sec.right_margin = Inches(0.7)
        sec.top_margin = sec.bottom_margin = Inches(0.6)
    style = doc.styles["Normal"]
    style.font.name, style.font.size = "Calibri", Pt(11.5)

    def para(text, bold=False, size=None, colour=None, italic=False, space_after=6):
        p = doc.add_paragraph()
        r = p.add_run(text)
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        if colour:
            r.font.color.rgb = RGBColor(*colour)
        p.paragraph_format.space_after = Pt(space_after)
        return p

    def ticks(options):
        para("     ".join(f"{BOX} {o}" for o in options), size=12, space_after=4)

    def table(header, rows, widths, font=10.5):
        t = doc.add_table(rows=1 + len(rows), cols=len(header))
        t.style = "Table Grid"
        for r_i, cells in enumerate([header] + rows):
            for c_i, text in enumerate(cells):
                cell = t.cell(r_i, c_i)
                cell.text = str(text)
                cell.width = Inches(widths[c_i])
                for p_ in cell.paragraphs:
                    for run in p_.runs:
                        run.font.size = Pt(font)
                        run.bold = r_i == 0
        doc.add_paragraph()

    def per_model(question_text, options):
        para(question_text, bold=True, size=12.5)
        t = doc.add_table(rows=len(models), cols=2)
        t.style = "Table Grid"
        for i, n in enumerate(models):
            t.cell(i, 0).text = name[n]
            t.cell(i, 1).text = "    ".join(f"{BOX} {o}" for o in options)
            t.cell(i, 0).width, t.cell(i, 1).width = Inches(1.3), Inches(5.8)
        doc.add_paragraph()

    def closing():
        para("Comment (optional): ______________________________________________________________", size=11, colour=(90, 90, 90), space_after=2)
        para("Please tell us if you need the full cine or other views to answer this.", italic=True, size=10.5, colour=(90, 90, 90))

    pending_break = [False]

    def new_page():
        pending_break[0] = True  # the next heading starts a new page (no empty break paragraph, which could spill onto a blank page)

    def heading(text, level):
        h = doc.add_heading(text, level=level)
        h.paragraph_format.page_break_before, pending_break[0] = pending_break[0], False
        return h

    def question(num, title, fig, width=5.5):
        heading(f"Question {num}. {title}", 1)
        doc.add_picture(str(fig), width=Inches(width))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    RATING = ("Good", "Small error", "Wrong", CANNOT)
    doc.add_heading(f"{case}: 8 short questions about computer-drawn outlines of the heart", level=0)
    para(args.note, bold=True, colour=(200, 0, 0))
    para("What this is", bold=True, size=13)
    para("Three versions of an AI model called CineMA (https://github.com/mathpluscode/CineMA) drew outlines on one patient's short-axis cine MRI. Each version learned from a different public dataset, "
         f"so we call them the {join_names([name[n] for n in models])}. We would like a doctor's eye on where they are right and where they are wrong. "
         "Each page has one picture and one question with tick boxes.")
    para("Please answer whichever questions you have time for. Questions 3-6, about the base and tip of the heart, are our main priority.", bold=True)
    para(f"Every question has a \"{CANNOT}\" box. Please use it freely, and tell us if you need the full cine or other views. "
         "Your answers are expert feedback on one case. They will not, by themselves, validate the model.")
    para("How to read the pictures", bold=True, size=13)
    for line in ("Green line = blood inside the left ventricle (LV).", "Yellow line = outer edge of the LV wall.", "Blue line = blood inside the right ventricle (RV).",
                 "\"Nearby original scan slice\" = the scan as acquired, with no lines.",
                 "\"Resampled image with AI outline\" = the image the model worked on, with its lines. The model uses thicker slices made by blending two neighbouring scan slices, "
                 "so these look slightly softer and do not match the original slice exactly.",
                 "Slice and frame numbers are printed above each picture. Slice 0 is at the tip of the heart.",
                 "If no line is drawn in a picture, that model found nothing there.",
                 f"The boxes on each picture give the area inside that outline. For blood, \"adds ... ml\" is that area times the {dzm:.0f} mm slice thickness: the volume this one slice adds to the total. "
                 "These are computer estimates, not clinical measurements. If an outline is wrong, its numbers are wrong too.",
                 f"End-diastole = the heart at its fullest (frame {ed}). End-systole = the heart at its most squeezed (frame {es})."):
        doc.add_paragraph(line, style="List Bullet")
    new_page()

    question(1, "Middle of the heart, at its fullest: are the outlines in the right place?", figs["q1"])
    per_model("Green line (inner edge of the LV wall):", RATING)
    per_model("Yellow line (outer edge of the LV wall):", RATING)
    closing()
    new_page()

    question(2, "Middle of the heart, most squeezed: are the outlines in the right place?", figs["q2"])
    per_model("Green line (inner edge of the LV wall):", RATING)
    per_model("Yellow line (outer edge of the LV wall):", RATING)
    closing()
    new_page()

    lv_b = which(k_last_lv, ed, LV)
    question(3, "Near the valves, heart at its fullest: is this still left ventricle?", figs["q3"])
    para(f"The {join_names(lv_b)} drew a green line here. This is the highest slice where any model found LV blood.", size=12)
    para("Is the area inside the green line LV blood that should be included (counting the outflow tract below the aortic valve)?", bold=True, size=12.5)
    ticks(("Yes, include it", "Only part of it", "No, this is not LV", CANNOT))
    para("If only part: which model's green line is closest to correct?", bold=True, size=12.5)
    ticks([name[n] for n in models] + ["None", CANNOT])
    closing()
    new_page()

    rv_t = which(k_rv_top, ed, RV)
    none_t = [name[n] for n in models if name[n] not in rv_t]
    question(4, "One slice higher, heart at its fullest: is the blue area right ventricle?", figs["q4"])
    para(f"Here the models disagree. The {join_names(rv_t)} drew a blue line (RV blood)." + (f" The {join_names(none_t)} drew nothing." if none_t else ""), size=12)
    para("What is the area inside the blue line?", bold=True, size=12.5)
    ticks(("Right ventricle", "Right atrium", "RV outflow tract", "Pulmonary artery"))
    ticks(("A mix of these", "Something else", CANNOT))
    para("Should it be included as RV blood at end-diastole?", bold=True, size=12.5)
    ticks(("Yes", "Partly", "No", CANNOT))
    para("Is there any LV blood on this slice that the models missed?", bold=True, size=12.5)
    ticks(("Yes", "No", CANNOT))
    closing()
    new_page()

    lv_bs, rv_bs = which(k_last_lv, es, LV), which(k_last_lv, es, RV)
    question(5, "Near the valves, heart most squeezed: is there ventricle on this slice?", figs["q5"])
    para("This is the same slice as Question 3, later in the heartbeat.", size=12)
    para(("No model drew a green (LV) line here." if not lv_bs else f"The {join_names(lv_bs)} drew a green (LV) line here.")
         + " " + ("No model drew a blue (RV) line." if not rv_bs else f"The {join_names(rv_bs)} drew a small blue (RV) line."), size=12)
    para("Is there LV cavity in this picture that should be included at end-systole?", bold=True, size=12.5)
    ticks(("Yes, LV cavity that should be included", "No LV cavity that should be included", CANNOT))
    para("Is there RV cavity in this picture that should be included at end-systole?", bold=True, size=12.5)
    ticks(("Yes", "No", CANNOT))
    para("Optional: what structures do you see on this slice? ______________________________________", size=12)
    closing()
    new_page()

    lv_a = which(k_apex, ed, LV)
    question(6, "Tip of the heart, at its fullest: should this small area be included?", figs["q6"])
    para(f"This is the lowest slice. The {join_names(lv_a)} drew a very small green area."
         + (f" The {join_names([name[n] for n in models if name[n] not in lv_a])} drew none." if len(lv_a) < len(models) else "") + " At end-systole no model draws LV blood here.", size=12)
    para("Should the small green area be included as LV blood at end-diastole?", bold=True, size=12.5)
    ticks(("Yes", "No", CANNOT))
    para("Is LV blood at the tip being missed by the models?", bold=True, size=12.5)
    ticks(("Yes", "No", CANNOT))
    closing()
    new_page()

    question(7, "Please mark where the RV wall joins the LV wall", figs["q7"], width=5.5)
    para("We divide the LV wall into regions (anterior, septal, inferior, lateral). To do that we need the two points where the right ventricle wall attaches to the left ventricle. "
         "We do not want the computer to decide this.", size=12)
    para("Please mark the two points on the picture with X's, and label them A (anterior) and I (inferior). A pen mark on a printout or a drawing on the screen is fine.", bold=True, size=12.5)
    ticks(("Marked", CANNOT))
    para("Is the picture shown the way you normally view a short-axis image?", bold=True, size=12.5)
    ticks(("Yes", "No, flipped left-right", "No, rotated", CANNOT))
    closing()
    new_page()

    question(8, "How does your lab count things? (no right or wrong answer)", figs["q8"], width=6.2)
    para("a) Papillary muscles. In your lab's reported volumes and mass, the papillary muscles are counted as:", bold=True, size=12.5)
    ticks(("Blood (inside the cavity)", "Muscle (part of the wall)", "It varies", "Not sure"))
    para("b) The highest (most basal) slice. How does your lab decide whether it counts as ventricle? Select all that apply.", bold=True, size=12.5)
    ticks(("Wall must thicken in systole", "At least half the blood is surrounded by muscle", "Checked on long-axis views"))
    ticks(("Reader's judgment", "Other: ______________", "Not sure"))
    para("c) Which software does your lab use to measure volumes? ______________________________", size=12)
    closing()
    para("Thank you. Please return this file, a scan of the marked pages, or just a photo of them.", bold=True, size=12)
    new_page()

    # ------------------------------------------------------------------ optional appendix
    heading("Optional appendix: whole-heart measurements", 0)
    para("Please answer the questions first. These numbers come from the computer outlines you have just judged. They are unvalidated research estimates, "
         "not clinical measurements, and are not compared with any normal range.", bold=True, colour=(170, 0, 0))
    para("How they are calculated", bold=True, size=13)
    for line in (f"Each model's outline area on a slice is multiplied by the slice thickness ({dzm:.0f} mm) and the {nk} slices are added up.",
                 f"End-diastole is frame {ed} and end-systole is frame {es}: the frames with the largest and smallest LV volume, the same frame for every slice.",
                 "Stroke volume = EDV - ESV. Ejection fraction = stroke volume / EDV.",
                 "Papillary muscles are counted as blood. No rule is applied at the base or the tip: a slice counts wherever the model drew an outline. "
                 "So your answers to Questions 3 to 6 would change these numbers.",
                 "Values are not adjusted for body size (height and weight were not available)."):
        doc.add_paragraph(line, style="List Bullet")
    para("Table A1. Left ventricle, whole heart", bold=True, size=12.5)
    table(["Model", "EDV (ml)", "ESV (ml)", "Stroke volume (ml)", "Ejection fraction (%)"],
          [[name[n], f"{float(lv_rows[n]['edv_ml']):.1f}", f"{float(lv_rows[n]['esv_ml']):.1f}", f"{float(lv_rows[n]['sv_ml']):.1f}", f"{float(lv_rows[n]['ef_percent']):.1f}"] for n in models],
          [1.6, 1.2, 1.2, 1.6, 1.6])
    para("Table A2. Right ventricle, whole heart - provisional", bold=True, size=12.5)
    para("The models disagree about the right ventricle near the valves (Question 4), so these values are less reliable than the LV values. "
         "Each model's own frames of largest and smallest RV volume are used.", size=11)
    table(["Model", "EDV (ml)", "ESV (ml)", "Ejection fraction (%)", "Frames used (ED / ES)"],
          [[name[n], f"{float(rv_rows[n]['edv_ml']):.1f}", f"{float(rv_rows[n]['esv_ml']):.1f}", f"{float(rv_rows[n]['ef_percent']):.1f}", f"{rv_rows[n]['ed_phase']} / {rv_rows[n]['es_phase']}"] for n in models],
          [1.6, 1.2, 1.2, 1.6, 1.6])
    para("The three models share one design and starting point. When they agree, that does not show they are right.", italic=True, size=11)
    new_page()

    heading("Figure A1. Areas on one middle slice, written on the image", 1)
    doc.add_picture(str(figs["a2"]), width=Inches(7.1))
    para(f"Same slice as Questions 1 and 2 (model slice {k_mid}), end-diastole above and end-systole below. Each label gives the area inside that outline. LV wall is the area between the green and yellow lines.", size=11)
    new_page()

    heading("Figure A2. How the LV volume is added up, slice by slice", 1)
    doc.add_picture(str(figs["a3"]), width=Inches(6.3))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    para(f"Shown for the {name[n0]} only, as an illustration; this is not a preference for that model. Table A3 gives all three.", size=11)
    para("Table A3. LV blood volume contributed by each slice (ml)", bold=True, size=12.5)
    header = ["Model slice"] + [f"{name[n].replace(' model', '')} {p}" for n in models for p in ("ED", "ES")]
    rows = [[f"{k}" + (" (tip)" if k == 0 else "")] + [f"{slice_ml[n][t][k]:.1f}" for n in models for t in (ed, es)] for k in range(nk)]
    rows.append(["Total"] + [f"{slice_ml[n][t].sum():.1f}" for n in models for t in (ed, es)])
    table(header, rows, [1.1] + [1.0] * 6, font=10)
    para(f"For example, the slice in Question 3 (model slice {k_last_lv}) adds {min(slice_ml[n][ed][k_last_lv] for n in models):.1f} to "
         f"{max(slice_ml[n][ed][k_last_lv] for n in models):.1f} ml to the end-diastolic volume. Whether it should be included is exactly what Question 3 asks.", size=11)

    docx_path = out / f"{case}_doctor_questions.docx"
    doc.save(docx_path)
    pdf_path = export_pdf(docx_path)
    if pdf_path is not None:
        print('fillable PDF: %d check boxes, %d text fields' % make_fillable(pdf_path))
    if pdf_path is None:
        print('WARNING: PDF copy not made (Microsoft Word not available); the .docx is complete')
    if ccfg["reader_cover_email"]:  # cover-email text is local only (clinical config)
        (out / "message_to_doctor.txt").write_text(ccfg["reader_cover_email"], encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps({
        "created": datetime.now().isoformat(timespec="seconds"), "version": "v11 doctor question sheet (Word + fillable PDF with clickable tick boxes, 300 dpi pictures; question pictures carry per-slice areas and volumes of the outlines shown; whole-heart volumes and EF only in the optional appendix; no model run)",
        "command": "python scripts/doctor_questions_docx.py --v2 " + v2.relative_to(ROOT).as_posix(), "case": case, "series": series, "source_v2_run": v2.relative_to(ROOT).as_posix(),
        "model_names_in_document": name, "frames": {"end_diastole": ed, "end_systole": es},
        "slices": {"q1_q2_q7_q8_mid": {"model_slice": k_mid, "original_scan_slice": z_mid}, "q3_q5_base": {"model_slice": k_last_lv, "original_scan_slice": z_b},
                   "q4_above_base": {"model_slice": k_rv_top, "original_scan_slice": z_r}, "q6_apex": {"model_slice": k_apex, "original_scan_slice": z_a}},
        "labels_present": {"q3_lv_ed": lv_b, "q4_rv_ed": rv_t, "q5_lv_es": lv_bs, "q5_rv_es": rv_bs, "q6_lv_ed": lv_a},
        "appendix": {"source": "model-grid whole-ventricle values from the v2 review (provisional computational baseline); per-slice volumes checked to add up to them",
                     "lv": {n: {k_: lv_rows[n][k_] for k_ in ("edv_ml", "esv_ml", "sv_ml", "ef_percent")} for n in models},
                     "rv_provisional": {n: {k_: rv_rows[n][k_] for k_ in ("edv_ml", "esv_ml", "ef_percent", "ed_phase", "es_phase")} for n in models}},
        "response_status": "expert feedback on one case; does not by itself validate the model",
        "note": "Research prototype - not clinically validated.",
        "files": [docx_path.name] + ([pdf_path.name] if pdf_path else []) + ["message_to_doctor.txt"] + sorted(p.name for p in (out / "figures").iterdir()),
    }, indent=1))
    print(docx_path.relative_to(ROOT).as_posix())
    if pdf_path:
        print(pdf_path.relative_to(ROOT).as_posix())
    print({k_: v for k_, v in json.loads((out / "manifest.json").read_text())["appendix"].items() if k_ != "source"})


if __name__ == "__main__":
    main()
