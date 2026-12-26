"""Detailed annotated short-axis slice: outlines, cavity diameters, wall thickness by region,
and a table of slice measurements at ED and ES.

Reads a finished case run; writes a NEW timestamped run folder. Exploratory.
Research prototype - not clinically validated; not a wall-motion assessment.

    "$PY" -I scripts/annotate_slice_detail.py --run runs/<case run folder> --model mnms_sax_0 --slice 5
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import SimpleITK as sitk  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.derived import ANTERIOR_PRIOR_LPS, SECTOR_NAMES, arc_mean, ray_profile_mm, septal_direction  # noqa: E402
from cinepipe.measure import LV, MYO, RV  # noqa: E402
from cinepipe.viz import LABEL_HEX  # noqa: E402

HALF_MM = 62.0
CODES = {"anteroseptal": "AS", "anterior": "A", "anterolateral": "AL", "inferolateral": "IL", "inferior": "I", "inferoseptal": "IS"}
STROKE = [pe.withStroke(linewidth=2.6, foreground="black")]


def load_xyzt(path: Path) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(path))))


def measure_phase(lab: np.ndarray, spacing: tuple[float, float, float], anterior_xy: np.ndarray) -> dict:
    sx, sy, sz = spacing
    px = sx * sy
    out = {
        "lv_cavity_mm2": float((lab == LV).sum() * px), "epicardial_area_mm2": float(np.isin(lab, (LV, MYO)).sum() * px),
        "lv_muscle_mm2": float((lab == MYO).sum() * px), "rv_cavity_mm2": float((lab == RV).sum() * px),
        "lv_cavity_slice_volume_ml": float((lab == LV).sum() * px * sz / 1000.0), "profile": None, "sectors": {},
    }  # fmt: skip
    s = septal_direction(lab, (sx, sy))
    prof = None if s is None else ray_profile_mm(lab, (sx, sy), s, anterior_xy)
    if prof is None:
        return out
    th, endo, thick = prof["theta_deg"], prof["endo_mm"], prof["thickness_mm"]
    out["profile"] = prof
    r0, r180, r90, r270 = (arc_mean(th, endo, a - 5, a + 5) for a in (0, 180, 90, 270))
    out["diameter_septal_lateral_mm"] = None if r0 is None or r180 is None else r0 + r180
    out["diameter_anterior_inferior_mm"] = None if r90 is None or r270 is None else r90 + r270
    out["mean_wall_thickness_mm"] = float(np.nanmean(thick)) if np.isfinite(thick).mean() >= 0.8 else None
    for i, name in enumerate(SECTOR_NAMES):
        out["sectors"][name] = {"thickness_mm": arc_mean(th, thick, 60 * i, 60 * (i + 1)), "endo_radius_mm": arc_mean(th, endo, 60 * i, 60 * (i + 1))}
    return out


def draw_phase(ax, image, lab, m: dict, spacing, window, title: str) -> None:
    sx, sy, _ = spacing
    ax.imshow(image.T, cmap="gray", vmin=window[0], vmax=window[1], interpolation="bilinear")
    for mask, colour in ((np.isin(lab, (LV, MYO)), LABEL_HEX[MYO]), (lab == LV, LABEL_HEX[LV]), (lab == RV, LABEL_HEX[RV])):
        if mask.any():
            ax.contour(mask.T.astype(float), levels=[0.5], colors=[colour], linewidths=1.5)
    prof = m["profile"]
    if prof is not None:
        c, th, dirs = prof["centre_mm"], prof["theta_deg"], prof["dirs"]

        def pt(k: int, r: float) -> np.ndarray:  # index coordinates of a point on ray k at radius r (mm)
            return (c + r * dirs[k]) / np.array([sx, sy])

        k_of = lambda a: int(np.argmin(np.abs(((th - a + 180) % 360) - 180)))  # noqa: E731
        # sector boundaries across the wall
        for a in range(0, 360, 60):
            k = k_of(a)
            if np.isfinite(prof["endo_mm"][k]) and np.isfinite(prof["thickness_mm"][k]):
                p0, p1 = pt(k, prof["endo_mm"][k]), pt(k, prof["endo_mm"][k] + prof["thickness_mm"][k] + 1.5)
                ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color="#d0d0d0", linewidth=0.9, linestyle=":")
        # wall thickness label per sector, just outside the wall
        for i, name in enumerate(SECTOR_NAMES):
            t = m["sectors"][name]["thickness_mm"]
            k = k_of(60 * i + 30)
            r_out = np.nanmax([prof["endo_mm"][k] + (prof["thickness_mm"][k] if np.isfinite(prof["thickness_mm"][k]) else 8.0), 10.0]) + 7.5
            p = pt(k, r_out)
            ax.text(p[0], p[1], f"{CODES[name]}\n{'n/a' if t is None else f'{t:.1f}'}", color="white", fontsize=10, ha="center", va="center",
                    fontweight="bold", path_effects=STROKE)  # fmt: skip
        # cavity diameters
        for (a, b), key, style in (((0, 180), "diameter_septal_lateral_mm", "-"), ((90, 270), "diameter_anterior_inferior_mm", "--")):
            if m.get(key) is None:
                continue
            ka, kb = k_of(a), k_of(b)
            pa, pb = pt(ka, prof["endo_mm"][ka]), pt(kb, prof["endo_mm"][kb])
            ax.plot([pa[0], pb[0]], [pa[1], pb[1]], color="#ff9ecf", linewidth=1.4, linestyle=style, marker="o", markersize=4.5)
            mid = pa * (0.72 if style == "-" else 0.28) + pb * (0.28 if style == "-" else 0.72)
            ax.text(mid[0], mid[1], f"{m[key]:.0f} mm", color="white", fontsize=9.5, ha="center", va="center", path_effects=STROKE)
    ax.axis("off")
    ax.set_title(title, color="white", fontsize=12.5, pad=8)


def fmt(v, nd=0, unit=""):
    return "n/a" if v is None else f"{v:,.{nd}f}{unit}"


def dark_table(ax, rows, col_labels, col_widths, title):
    ax.axis("off")
    ax.set_title(title, color="white", fontsize=11, loc="left", pad=4)
    tab = ax.table(cellText=rows, colLabels=col_labels, colWidths=col_widths, loc="upper left", cellLoc="center")
    tab.auto_set_font_size(False)
    tab.set_fontsize(9.5)
    tab.scale(1, 1.45)
    for (r_, c_), cell in tab.get_celld().items():
        cell.set_facecolor("#1c1c1c" if r_ else "#333333")
        cell.set_edgecolor("#555555")
        cell.get_text().set_color("white")
        if c_ == 0:
            cell.get_text().set_ha("left")
            cell._loc = "left"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path)
    ap.add_argument("--model", required=True)
    ap.add_argument("--slice", required=True, type=int)
    args = ap.parse_args()
    src = args.run if args.run.is_absolute() else ROOT / args.run
    manifest = json.loads((src / "manifest.json").read_text())
    case, series, conv = manifest["case"], manifest["series"], manifest["conversion"]
    export = Path(conv["source"]).parts[2]
    spacing = tuple(conv["native_grid"]["spacing"])
    d = np.asarray(conv["native_grid"]["direction"], float).reshape(3, 3)
    anterior_xy = np.array([ANTERIOR_PRIOR_LPS @ d[:, 0], ANTERIOR_PRIOR_LPS @ d[:, 1]])
    image = load_xyzt(ROOT / "data" / "processed" / export / case / f"S{series}" / "sax_native.nii.gz")
    labels = load_xyzt(src / args.model / "mask_native.nii.gz")
    if image.shape != labels.shape:
        raise SystemExit("image and mask shapes differ; refusing to continue")
    fn = manifest["models"][args.model]["function"]["lv"]
    z, ed, es = args.slice, fn["ed_phase"], fn["es_phase"]
    m_ed = measure_phase(labels[:, :, z, ed], spacing, anterior_xy)
    m_es = measure_phase(labels[:, :, z, es], spacing, anterior_xy)
    window = np.percentile(image[:, :, z, :], [1.0, 99.5])

    fig = plt.figure(figsize=(15, 11.6), facecolor="black")
    gs = fig.add_gridspec(2, 2, height_ratios=[3.0, 1.35], left=0.02, right=0.98, top=0.92, bottom=0.07, wspace=0.03, hspace=0.10)
    centre = np.argwhere(np.isin(labels[:, :, z, ed], (LV, MYO))).mean(axis=0)
    for j, (m, t, title) in enumerate(((m_ed, ed, "Heart full (end-diastole)"), (m_es, es, "Heart emptied (end-systole)"))):
        ax = fig.add_subplot(gs[0, j])
        draw_phase(ax, image[:, :, z, t], labels[:, :, z, t], m, spacing, window, f"{title} - time frame {t}")
        ax.set_xlim(centre[0] - HALF_MM / spacing[0], centre[0] + HALF_MM / spacing[0])
        ax.set_ylim(centre[1] + HALF_MM / spacing[1], centre[1] - HALF_MM / spacing[1])

    def change(key, nd=0):
        a, b = m_ed.get(key), m_es.get(key)
        return "n/a" if a is None or b is None or a <= 0 else f"{100 * (b - a) / a:+.0f}%"

    slice_rows = [
        ["LV cavity area (mm²)", fmt(m_ed["lv_cavity_mm2"]), fmt(m_es["lv_cavity_mm2"]), change("lv_cavity_mm2")],
        ["LV muscle area (mm²)", fmt(m_ed["lv_muscle_mm2"]), fmt(m_es["lv_muscle_mm2"]), change("lv_muscle_mm2")],
        ["Area inside outer wall (mm²)", fmt(m_ed["epicardial_area_mm2"]), fmt(m_es["epicardial_area_mm2"]), change("epicardial_area_mm2")],
        ["RV cavity area (mm²)", fmt(m_ed["rv_cavity_mm2"]), fmt(m_es["rv_cavity_mm2"]), change("rv_cavity_mm2")],
        ["Cavity diameter, septum to lateral (mm)", fmt(m_ed.get("diameter_septal_lateral_mm")), fmt(m_es.get("diameter_septal_lateral_mm")), change("diameter_septal_lateral_mm")],
        ["Cavity diameter, anterior to inferior (mm)", fmt(m_ed.get("diameter_anterior_inferior_mm")), fmt(m_es.get("diameter_anterior_inferior_mm")), change("diameter_anterior_inferior_mm")],
        ["Mean wall thickness (mm)", fmt(m_ed.get("mean_wall_thickness_mm"), 1), fmt(m_es.get("mean_wall_thickness_mm"), 1), change("mean_wall_thickness_mm")],
        ["This slice's share of LV volume (ml)", fmt(m_ed["lv_cavity_slice_volume_ml"], 1), fmt(m_es["lv_cavity_slice_volume_ml"], 1), change("lv_cavity_slice_volume_ml")],
    ]  # fmt: skip
    dark_table(fig.add_subplot(gs[1, 0]), slice_rows, ["Whole slice", "Full", "Emptied", "Change"], [0.50, 0.15, 0.15, 0.15], "Slice measurements")

    sector_rows, sector_records = [], []
    for name in SECTOR_NAMES:
        a, b = m_ed["sectors"].get(name, {}), m_es["sectors"].get(name, {})
        t0, t1, r0, r1 = a.get("thickness_mm"), b.get("thickness_mm"), a.get("endo_radius_mm"), b.get("endo_radius_mm")
        thickening = None if t0 is None or t1 is None or t0 <= 0 else 100 * (t1 - t0) / t0
        inward = None if r0 is None or r1 is None else r0 - r1
        inward_pct = None if inward is None or r0 <= 0 else 100 * inward / r0
        sector_rows.append([f"{CODES[name]}  {name}", fmt(t0, 1), fmt(t1, 1), fmt(thickening, 0, "%"), fmt(inward, 1), fmt(inward_pct, 0, "%")])
        sector_records.append({"sector": name, "ed_thickness_mm": t0, "es_thickness_mm": t1, "thickening_percent": thickening,
                               "inward_movement_mm": inward, "inward_movement_percent": inward_pct})  # fmt: skip
    dark_table(fig.add_subplot(gs[1, 1]), sector_rows,
               ["Wall region", "Wall full\n(mm)", "Wall emptied\n(mm)", "Thickening", "Inner edge moved\ninward (mm)", "Inward\n(% of radius)"],
               [0.30, 0.13, 0.15, 0.13, 0.17, 0.13], "By wall region (numbers on the images = wall thickness in mm)")  # fmt: skip

    fig.suptitle(f"{case}, series {series}, short-axis slice {z} (0 = tip of the heart) - outlines by model {args.model}", color="white", fontsize=14, y=0.975)
    fig.text(0.5, 0.018, "Research estimate from unverified AI outlines - not clinically validated, not a wall-motion assessment. Green: LV cavity. Yellow: outer wall. "
             "Blue: RV cavity. Pink lines: cavity diameters (dots mark the ends). Dotted grey: region borders.\nRegion names assume a standard patient orientation and are unverified. "
             "Inward movement is measured from the cavity centre at each moment, so sideways motion of the whole heart is not counted.",
             color="#bbbbbb", fontsize=8.8, ha="center")  # fmt: skip

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = ROOT / "runs" / f"{stamp}_{case}_S{series}_annotated_detail"
    out.mkdir(parents=True)
    png = out / f"annotated_detail_slice{z}_{args.model}.png"
    fig.savefig(png, dpi=150, facecolor="black")
    strip = lambda m: {k: v for k, v in m.items() if k != "profile"}  # noqa: E731
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"),
        "command": f"python scripts/annotate_slice_detail.py --run {src.relative_to(ROOT).as_posix()} --model {args.model} --slice {z}",
        "case": case, "series": series, "source_run": src.relative_to(ROOT).as_posix(), "model": args.model,
        "checkpoint": manifest["models"][args.model]["checkpoint"], "native_slice": z, "ed_phase": ed, "es_phase": es,
        "ed": strip(m_ed), "es": strip(m_es), "sectors": sector_records, "outputs": [png.name],
    }, indent=1))  # fmt: skip
    print(png.relative_to(ROOT).as_posix())
    for row in slice_rows + sector_rows:
        print(row)


if __name__ == "__main__":
    main()
