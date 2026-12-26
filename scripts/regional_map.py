"""Exploratory regional wall map (16 AHA-like segments) for one finished case run.

Uses the outlines on the model grid (1 x 1 x 10 mm, the slices the model actually saw), so no
slice is a copy of its neighbour. Writes a NEW timestamped run folder; the source run is not
modified. Research prototype - not clinically validated; not a wall-motion assessment.

    "$PY" -I scripts/regional_map.py --run runs/<case run folder>
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import SimpleITK as sitk  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.derived import AHA16, aha16_wall_thickening  # noqa: E402

# Bullseye geometry: standard display (anterior top, septal left, inferior bottom, lateral right).
CENTRE_DEG = {1: 90, 2: 150, 3: 210, 4: 270, 5: 330, 6: 30, 7: 90, 8: 150, 9: 210, 10: 270, 11: 330, 12: 30,
              13: 90, 14: 180, 15: 270, 16: 0}  # fmt: skip
RING = {"basal": (2.0, 1.0), "mid": (1.0, 1.0), "apical": (0.0, 1.0)}  # (bottom, height)
SEQ = LinearSegmentedColormap.from_list("seq", ["#efedf5", "#bcbddc", "#807dba", "#54278f"])  # one hue, light -> dark
DIV = LinearSegmentedColormap.from_list("div", ["#b5532f", "#e9b9a3", "#dcdcdc", "#a6c4ea", "#2a78d6"])  # neutral midpoint
INK, MUTED = "#222222", "#666666"


def bullseye(ax, values: dict[int, float | None], cmap, norm, fmt: str) -> None:
    ax.set_theta_zero_location("E")
    ax.set_ylim(0, 3)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines["polar"].set_visible(False)
    for number, level, _name, _s, _e in AHA16:
        bottom, height = RING[level]
        width = np.deg2rad(90 if level == "apical" else 60)
        v = values.get(number)
        colour = "#ffffff" if v is None else cmap(norm(v))
        ax.bar(np.deg2rad(CENTRE_DEG[number]), height, width=width, bottom=bottom, color=colour,
               edgecolor="#ffffff", linewidth=2, hatch=None if v is not None else "///")  # fmt: skip
        if v is None:
            label, text_colour = "n/a", MUTED
        else:
            r_, g_, b_, _ = colour
            text_colour = "#ffffff" if 0.299 * r_ + 0.587 * g_ + 0.114 * b_ < 0.5 else INK
            label = fmt.format(v)
        ax.text(np.deg2rad(CENTRE_DEG[number]), bottom + height * (0.55 if level != "apical" else 0.6), label,
                ha="center", va="center", fontsize=8, color=text_colour)  # fmt: skip
    for ang, name in ((90, "Anterior"), (180, "Septal"), (270, "Inferior"), (0, "Lateral")):
        ax.text(np.deg2rad(ang), 3.38, name, ha="center", va="center", fontsize=8, color=MUTED,
                rotation=90 if ang == 180 else (-90 if ang == 0 else 0))  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path)
    args = ap.parse_args()
    src = args.run if args.run.is_absolute() else ROOT / args.run
    manifest = json.loads((src / "manifest.json").read_text())
    case, series, conv = manifest["case"], manifest["series"], manifest["conversion"]
    slice0_is_apex = conv["slice_order_native"].startswith("apex")
    models = list(manifest["models"])

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = ROOT / "runs" / f"{stamp}_{case}_S{series}_regional"
    out.mkdir(parents=True)
    logging.basicConfig(filename=out / "run.log", level=logging.INFO, format="%(asctime)s %(message)s")
    log = logging.getLogger("regional")
    log.info("%s", DISCLAIMER)

    results: dict[str, dict] = {}
    for m in models:
        summary = json.loads((src / m / "summary.json").read_text())
        grid = summary["preprocessing"]["model_grid"]
        labels = np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(src / m / "mask_model_grid.nii.gz"))))
        if labels.shape[:3] != tuple(grid["size"]):
            raise SystemExit(f"{m}: model-grid mask shape {labels.shape} does not match {grid['size']}")
        ed, es = summary["function"]["lv"]["ed_phase"], summary["function"]["lv"]["es_phase"]
        rows, info = aha16_wall_thickening(labels, tuple(grid["spacing"]), tuple(grid["direction"]), ed, es, slice0_is_apex)
        results[m] = {"rows": rows, "info": info, "ed": ed, "es": es}
        log.info("%s: usable slices base->apex %s, levels %s", m, info["usable_slices_base_to_apex"], info["levels"])

    with (out / "segments.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "segment", "level", "name", "model_grid_slices", "ed_thickness_mm", "es_thickness_mm", "thickening_percent"])
        for m in models:
            for x in results[m]["rows"]:
                w.writerow([m, x["segment"], x["level"], x["name"], " ".join(map(str, x["slices"])),
                            *["" if v is None else round(v, 1) for v in (x["ed_thickness_mm"], x["es_thickness_mm"], x["thickening_percent"])]])  # fmt: skip

    # between-model spread per segment
    spread = []
    for number, level, name, _s, _e in AHA16:
        vals = [next((x["thickening_percent"] for x in results[m]["rows"] if x["segment"] == number), None) for m in models]
        ok = [v for v in vals if v is not None]
        spread.append({"segment": number, "level": level, "name": name,
                       **{m: (None if v is None else round(v, 1)) for m, v in zip(models, vals)},
                       "range_points": round(max(ok) - min(ok), 1) if len(ok) == len(models) else None})  # fmt: skip
    with (out / "thickening_between_models.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(spread[0]))
        w.writeheader()
        w.writerows(spread)

    all_thick = [v for m in models for x in results[m]["rows"] for v in (x["ed_thickness_mm"], x["es_thickness_mm"]) if v is not None]
    all_pct = [x["thickening_percent"] for m in models for x in results[m]["rows"] if x["thickening_percent"] is not None]
    if all_thick:
        thick_norm = Normalize(vmin=np.floor(min(all_thick)), vmax=np.ceil(max(all_thick)))
        lim = max(abs(min(all_pct)), abs(max(all_pct)), 1.0)
        pct_norm = TwoSlopeNorm(vmin=-lim, vcenter=0.0, vmax=lim)
        fig, axes = plt.subplots(len(models), 3, figsize=(11.5, 3.9 * len(models) + 1.3), subplot_kw={"projection": "polar"})
        axes = np.atleast_2d(axes)
        titles = ("Wall thickness, heart full (mm)", "Wall thickness, heart emptied (mm)", "Thickening (%)")
        for i, m in enumerate(models):
            rows = results[m]["rows"]
            for j, (key, cmap, norm, fmt) in enumerate((("ed_thickness_mm", SEQ, thick_norm, "{:.1f}"),
                                                         ("es_thickness_mm", SEQ, thick_norm, "{:.1f}"),
                                                         ("thickening_percent", DIV, pct_norm, "{:.0f}"))):  # fmt: skip
                bullseye(axes[i, j], {x["segment"]: x[key] for x in rows}, cmap, norm, fmt)
                if i == 0:
                    axes[i, j].set_title(titles[j], fontsize=11, color=INK, pad=26)
            lv = results[m]["info"]["levels"]
            axes[i, 0].text(-0.22, 0.5, f"{m}\nslices used: {sum(len(v) for v in lv.values())}", transform=axes[i, 0].transAxes,
                            rotation=90, ha="center", va="center", fontsize=10, color=INK)  # fmt: skip
        fig.subplots_adjust(left=0.09, right=0.98, top=0.90, bottom=0.14, wspace=0.25, hspace=0.32)
        for x0, cmap, norm, label in ((0.16, SEQ, thick_norm, "Wall thickness (mm) - same scale for full and emptied"),
                                      (0.70, DIV, pct_norm, "Thickening (%): grey = no change")):  # fmt: skip
            cax = fig.add_axes([x0, 0.085, 0.24, 0.012])
            cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
            cb.set_label(label, fontsize=9, color=INK)
            cb.ax.tick_params(labelsize=8, colors=MUTED)
            cb.outline.set_visible(False)
        fig.suptitle(f"{case}, series {series}: left ventricle wall by region - three models, same heart", fontsize=13, color=INK, y=0.975)
        fig.text(0.5, 0.025, "Research estimate from unverified AI outlines - not clinically validated, not a wall-motion assessment.\n"
                 "Outer ring = near the valves (basal), middle ring = mid, centre = near the tip (apical). Region names and "
                 "ring assignment are approximate and unverified.", ha="center", fontsize=8.5, color=MUTED)  # fmt: skip
        fig.savefig(out / "regional_map_three_models.png", dpi=150, facecolor="white")
        plt.close(fig)

    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"),
        "command": "python scripts/regional_map.py --run " + src.relative_to(ROOT).as_posix(),
        "case": case, "series": series, "source_run": src.relative_to(ROOT).as_posix(),
        "source_models": {m: manifest["models"][m]["checkpoint"] for m in models},
        "input": "mask_model_grid.nii.gz per model (1 x 1 x 10 mm model grid; slice 0 = " + ("apex" if slice0_is_apex else "base") + ")",
        "method": "cinepipe.derived.aha16_wall_thickening (exploratory; synthetic-geometry tests only)",
        "per_model": {m: {"ed_phase": results[m]["ed"], "es_phase": results[m]["es"], **results[m]["info"]} for m in models},
        "outputs": ["segments.csv", "thickening_between_models.csv", "regional_map_three_models.png"],
    }, indent=1))  # fmt: skip
    print(out.relative_to(ROOT).as_posix())
    for m in models:
        print(m, results[m]["info"])
    for s_ in spread:
        print(s_)


if __name__ == "__main__":
    main()
