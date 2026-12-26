"""Annotated short-axis slice: model outlines with their measured areas, at ED and ES.

Reads a finished case run (native image + native masks); writes a NEW timestamped run folder.
Research prototype - not clinically validated.

    "$PY" -I scripts/annotate_slice.py --run runs/<case run folder> --model mnms_sax_0 --slice 5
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
from cinepipe.measure import LV, MYO, RV  # noqa: E402
from cinepipe.viz import LABEL_HEX  # noqa: E402

HALF_MM = 85.0  # half-width of the displayed window


def load_xyzt(path: Path) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(path))))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path)
    ap.add_argument("--model", required=True)
    ap.add_argument("--slice", required=True, type=int, help="native slice index (0-based)")
    args = ap.parse_args()
    src = args.run if args.run.is_absolute() else ROOT / args.run
    manifest = json.loads((src / "manifest.json").read_text())
    case, series, conv = manifest["case"], manifest["series"], manifest["conversion"]
    export = Path(conv["source"]).parts[2]
    sx, sy, _ = conv["native_grid"]["spacing"]
    image = load_xyzt(ROOT / "data" / "processed" / export / case / f"S{series}" / "sax_native.nii.gz")
    labels = load_xyzt(src / args.model / "mask_native.nii.gz")
    if image.shape != labels.shape:
        raise SystemExit(f"image {image.shape} and mask {labels.shape} differ; refusing to continue")
    fn = manifest["models"][args.model]["function"]["lv"]
    z = args.slice
    phases = (("Heart full (end-diastole)", fn["ed_phase"]), ("Heart emptied (end-systole)", fn["es_phase"]))
    lo, hi = np.percentile(image[:, :, z, :], [1.0, 99.5])

    centre = np.argwhere(np.isin(labels[:, :, z, fn["ed_phase"]], (LV, MYO))).mean(axis=0)  # index (x, y)
    hx, hy = HALF_MM / sx, HALF_MM / sy
    x0, x1, y0, y1 = centre[0] - hx, centre[0] + hx, centre[1] - hy, centre[1] + hy

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 7.4), facecolor="black")
    stroke = [pe.withStroke(linewidth=2.5, foreground="black")]
    records = []
    for ax, (title, t) in zip(axes, phases):
        lab = labels[:, :, z, t]
        ax.imshow(image[:, :, z, t].T, cmap="gray", vmin=lo, vmax=hi, interpolation="bilinear")
        cavity, epi, rv = lab == LV, np.isin(lab, (LV, MYO)), lab == RV
        px = sx * sy
        items = [  # (mask, colour, label, area)
            (epi, LABEL_HEX[MYO], "Outer wall outline (cavity + muscle)", epi.sum() * px),
            (cavity, LABEL_HEX[LV], "LV cavity (blood)", cavity.sum() * px),
            (rv, LABEL_HEX[RV], "RV cavity (blood)", rv.sum() * px),
        ]
        muscle_mm2 = (lab == MYO).sum() * px
        c_lv = np.argwhere(cavity).mean(axis=0) if cavity.any() else centre
        c_rv = np.argwhere(rv).mean(axis=0) if rv.any() else c_lv + np.array([-1.0, 0.0])
        to_rv = (c_rv - c_lv) / max(np.linalg.norm(c_rv - c_lv), 1e-6)
        perp = np.array([-to_rv[1], to_rv[0]])
        # label directions: RV label beyond the RV; the two LV labels on the far side, apart from each other
        dirs = [-to_rv * 0.75 + perp * 0.66, -to_rv * 0.75 - perp * 0.66, to_rv * 0.5 - perp * 0.87]
        for (mask, colour, name, area), d in zip(items, dirs):
            if not mask.any():
                continue
            ax.contour(mask.T.astype(float), levels=[0.5], colors=[colour], linewidths=1.6)
            pts = np.argwhere(mask).astype(float)
            c_m = pts.mean(axis=0)
            d = d / np.linalg.norm(d)
            anchor = pts[np.argmax((pts - c_m) @ d)]  # outermost point of this outline in direction d
            text_xy = np.array([np.clip(centre[0] + d[0] * hx * 0.80, x0 + 0.22 * hx, x1 - 0.22 * hx),
                                np.clip(centre[1] + d[1] * hy * 0.86, y0 + 0.07 * hy, y1 - 0.07 * hy)])  # fmt: skip
            ax.plot([anchor[0], text_xy[0]], [anchor[1], text_xy[1]], color=colour, linestyle=":", linewidth=1.3)
            ax.text(text_xy[0], text_xy[1], f"{name}\n{area:,.0f} mm²", color="white", fontsize=10.5, ha="center", va="center",
                    path_effects=stroke, bbox={"facecolor": "black", "edgecolor": colour, "linewidth": 1.4, "boxstyle": "round,pad=0.3", "alpha": 0.75})  # fmt: skip
        ax.set_xlim(x0, x1)
        ax.set_ylim(y1, y0)
        ax.axis("off")
        ax.set_title(f"{title} - time frame {t}", color="white", fontsize=12.5, pad=8)
        ax.text(0.5, -0.012, f"LV muscle area on this slice (outer outline minus cavity): {muscle_mm2:,.0f} mm²",
                transform=ax.transAxes, color="white", fontsize=10, ha="center", va="top")  # fmt: skip
        records.append({"phase": t, "label": title, "lv_cavity_mm2": float(items[1][3]), "epicardial_area_mm2": float(items[0][3]),
                        "lv_muscle_mm2": float(muscle_mm2), "rv_cavity_mm2": float(items[2][3])})  # fmt: skip
    fig.suptitle(f"{case}, series {series}, short-axis slice {z} (0 = tip of the heart) - outlines by model {args.model}",
                 color="white", fontsize=13.5, y=0.975)  # fmt: skip
    fig.text(0.5, 0.02, "Research estimate from unverified AI outlines - not clinically validated. Areas = outlined pixels x pixel size "
             f"({sx:.2f} x {sy:.2f} mm). Display orientation not verified.", color="#bbbbbb", fontsize=9, ha="center")  # fmt: skip
    fig.subplots_adjust(left=0.01, right=0.99, top=0.90, bottom=0.10, wspace=0.03)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = ROOT / "runs" / f"{stamp}_{case}_S{series}_annotated"
    out.mkdir(parents=True)
    png = out / f"annotated_slice{z}_{args.model}.png"
    fig.savefig(png, dpi=150, facecolor="black")
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"),
        "command": f"python scripts/annotate_slice.py --run {src.relative_to(ROOT).as_posix()} --model {args.model} --slice {z}",
        "case": case, "series": series, "source_run": src.relative_to(ROOT).as_posix(), "model": args.model,
        "checkpoint": manifest["models"][args.model]["checkpoint"], "native_slice": z,
        "pixel_spacing_mm": [sx, sy], "areas": records, "outputs": [png.name],
    }, indent=1))  # fmt: skip
    print(png.relative_to(ROOT).as_posix())
    print(json.dumps(records))


if __name__ == "__main__":
    main()
