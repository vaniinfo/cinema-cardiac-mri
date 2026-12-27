"""T39: reproducible study design diagram and aggregate figures (T32 end-slice tracing, T37 instability vs error).

Aggregates only: no individual patient values and no images are drawn. Inputs are the local run folders; outputs go to a NEW
runs/<timestamp>_study_figures_T39/ folder and, with --publish, are copied to docs/figures/T39/ with SOURCE.md.

  "$PY" -I scripts/study_figures.py --t32 runs/<..._slice_trace_T32> --t37 runs/<..._instability_vs_error_T37> [--publish]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark_relations import spearman  # noqa: E402

FAMS = ["ACDC", "M&Ms", "M&Ms-2"]
COL = {"ACDC": "#257de0", "M&Ms": "#f47230", "M&Ms-2": "#00b894"}   # same validated slots as T28
MARK = {"ACDC": "o", "M&Ms": "s", "M&Ms-2": "D"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SEQ = ["#eaf2fc", "#c3dbf6", "#8fbcee", "#5a9be5", "#257de0", "#1a5aa3"]  # one hue, light -> dark (counts)
MEASURES = [("S1_crop_ef", "S1 crop shift, EF (auto phases)"), ("S1r_crop_ef_dataset_frames", "S1r crop shift, EF (dataset frames)"),
            ("S2_crop_edv", "S2 crop shift, EDV"), ("S6_crop_mask", "S6 crop shift, mask (1 - Dice)"),
            ("S3_interp_ef", "S3 interpolation, EF"), ("S4_seed_sd_ef", "S4 seed SD, EF *")]


def _style(ax, grid_axis="x"):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(INK2)
    ax.tick_params(colors=INK2, labelcolor=INK)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def design_diagram(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 5.6))
    ax.set_xlim(0, 100), ax.set_ylim(0, 60), ax.axis("off")

    def box(x, y, w, h, text, edge=INK2, fill="white", bold=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fill, ec=edge, lw=1.4))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=8.6, color=INK, weight="bold" if bold else None,
                wrap=True)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.2))

    box(2, 46, 30, 10, "ACDC official test set\n50 patients (101-150)\nheld out from training\nof all 9 checkpoints", bold=True)
    box(9, 25, 23, 14, "Pilot: 10 patients\n(2 per diagnosis group,\nchosen by ID); examined\nrepeatedly since 2026-11-29\n= DEVELOPMENT set",
        edge=COL["M&Ms"])
    box(2, 4, 30, 14, "Locked set: 40 patients\nnot opened by us or any model\ndownload paused (T08);\nrun needs protocol approval + lock",
        edge=COL["ACDC"])
    arrow(20.5, 46, 20.5, 39.6), arrow(4.5, 46, 4.5, 18.6)
    box(38, 34, 27, 22, "Inference only, released CineMA\nSAX checkpoints: 3 families x 3 seeds\n(no training, no fine-tuning)\n\n"
        "Reference: original ACDC expert masks\n(refined RV labels: results withheld)")
    box(71, 41, 27, 15, "Pilot analyses (exploratory)\nbenchmark re-scoring (T01-T18)\ngeometry pilot (T10, T23-T26)\n"
        "repeatability (T27, T34)\ninstability vs error (T36-T37)")
    box(71, 21, 27, 14, "Synthetic checks (no patients)\ncoverage rounding (T22)\nend-slice tracing (T32)\nlock and voting tests (T31, T33)")
    box(38, 4, 27, 22, "Planned frozen evaluation\n(not run)\nprotocol draft v0.5: unapproved,\nunlocked; lock fixes protocol, cohort,\n"
        "code closure, environment,\ncheckpoints, references, definitions", edge=COL["ACDC"])
    box(71, 4, 27, 11, "Separate approval needed for\ninstability measures on the\nlocked set (spec T36 frozen)", edge=INK2)
    arrow(32, 32, 38, 42), arrow(65, 46, 71, 48), arrow(32, 11, 38, 14), arrow(65, 14, 71, 10)
    ax.text(50, 59, "Study design (public ACDC data only)", ha="center", fontsize=12, weight="bold", color=INK)
    ax.text(50, 0.3, "Research prototype - not clinically validated. Pilot results are development results, not an independent "
            "evaluation.", ha="center", fontsize=7.8, color=INK2)
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def end_slice_figure(t32: Path, path: Path) -> pd.DataFrame:
    c = pd.read_csv(t32 / "t32_cases.csv")
    order = ["interpolated", "exact_native_slice", "copy_of_end_slice", "mixed_zero_and_end_copy", "zero_filled", "mixed"]
    names = ["interpolated", "exact native", "copy of last slice", "part zero,\npart copy", "all zero", "other mixed"]
    c["stack_label"] = c.native_slices.astype(str) + " x " + c.native_spacing_mm.map(lambda v: f"{v:g}") + " mm"
    c = c.sort_values(["native_spacing_mm", "native_slices"])
    stacks = list(dict.fromkeys(c.stack_label))
    tab = pd.crosstab(c.stack_label, c.last_model_slice_observed).reindex(index=stacks, columns=order, fill_value=0)
    lost = c.groupby("stack_label", sort=False).native_slices_receiving_nothing.max().reindex(stacks)
    n_cfg = c.groupby("stack_label").size().max()
    fig, ax = plt.subplots(figsize=(9.6, 6.2))
    for i, s in enumerate(stacks):
        for j, col in enumerate(order):
            v = int(tab.loc[s, col])
            shade = SEQ[0] if v == 0 else SEQ[min(5, 1 + int(4 * v / n_cfg))]
            ax.add_patch(plt.Rectangle((j, i), 0.96, 0.92, fc=shade, ec="white", lw=2))
            ax.text(j + 0.48, i + 0.46, str(v) if v else "-", ha="center", va="center", fontsize=9,
                    color="white" if v > n_cfg * 0.6 else INK)
        ax.text(len(order) + 0.55, i + 0.46, f"{int(lost[s])}", ha="center", va="center", fontsize=9, color=INK)
    ax.set_xlim(0, len(order) + 1.3), ax.set_ylim(len(stacks), 0)
    ax.set_xticks(list(np.arange(len(order)) + 0.48) + [len(order) + 0.55],
                  names + ["native slices\nwith no\nprediction"], fontsize=8.5)
    ax.set_yticks(np.arange(len(stacks)) + 0.46, stacks, fontsize=9)
    ax.tick_params(length=0, labelcolor=INK)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(f"What the last model slice contains (count of {n_cfg} geometries per stack: 1 axis-aligned + "
                 f"{n_cfg - 1} random)", fontsize=10.5, color=INK, loc="left", pad=10)
    fig.text(0.01, -0.03, "Synthetic stacks only, official preprocessing unchanged (T32). Every voxel of the plane classified; "
             "'part zero, part copy' = rounding decides voxel by voxel.", fontsize=7.6, color=INK2)
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    out = tab.copy()
    out["native_slices_receiving_no_prediction"] = lost
    out["geometries"] = n_cfg
    return out.reset_index()


def boot_ci(x, y, n_boot=2000, seed=0):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"x": x, "y": y}).astype(float).dropna().to_numpy()
    vals = []
    for _ in range(n_boot):
        s = d[rng.integers(0, len(d), len(d))]
        r, _ = spearman(s[:, 0], s[:, 1])
        if np.isfinite(r):
            vals.append(r)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if vals else (np.nan, np.nan)


def instability_figure(t37: Path, path: Path) -> pd.DataFrame:
    corr = pd.read_csv(t37 / "t37_correlations.csv")
    pt = pd.read_csv(t37 / "LOCAL_t37_patient_table.csv")
    rows = []
    for m, _ in MEASURES:
        outcome = "abs_edv_error" if m == "S2_crop_edv" else "abs_ef_error"
        for fam in FAMS:
            for ven in ("LV", "RV"):
                g = pt[(pt.family == fam) & (pt.ventricle == ven)]
                lo, hi = boot_ci(g[m], g[outcome])
                r = corr[(corr.family == fam) & (corr.ventricle == ven) & (corr.measure == m)].iloc[0]
                rows.append({"measure": m, "family": fam, "ventricle": ven, "n_patients": int(r.n_patients),
                             "spearman_rho": r.spearman_rho, "boot_ci95_lo": lo, "boot_ci95_hi": hi})
    res = pd.DataFrame(rows)
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5.4), sharey=True)
    for ax, ven in zip(axes, ("LV", "RV")):
        for i, (m, lab) in enumerate(MEASURES):
            for k, fam in enumerate(FAMS):
                r = res[(res.measure == m) & (res.family == fam) & (res.ventricle == ven)].iloc[0]
                y = i + (k - 1) * 0.22
                ax.plot([r.boot_ci95_lo, r.boot_ci95_hi], [y, y], color=COL[fam], lw=1.6, alpha=0.75)
                ax.plot(r.spearman_rho, y, MARK[fam], color=COL[fam], ms=7, mec="white", mew=1.2,
                        label=fam if (i == 0 and ven == "LV") else None)
        ax.axvline(0, color=INK2, lw=1)
        ax.set_xlim(-1.05, 1.05)
        ax.set_title(f"{'Left' if ven == 'LV' else 'Right'} ventricle", fontsize=10.5, color=INK, loc="left")
        ax.set_xlabel("Spearman rank correlation with |error| vs expert\n(dot; line = 95% bootstrap interval over patients)",
                      fontsize=8.6, color=INK)
        _style(ax)
    axes[0].set_yticks(range(len(MEASURES)), [lab for _, lab in MEASURES], fontsize=8.6)
    axes[0].invert_yaxis()
    axes[0].legend(loc="lower left", fontsize=8, frameon=False, title="Checkpoint family", title_fontsize=8)
    fig.suptitle("Is a less stable prediction also a less accurate one? (T37, descriptive)", x=0.01, ha="left", fontsize=11.5,
                 color=INK)
    fig.text(0.01, -0.06, "EXPLORATORY - n = 10 public ACDC pilot patients per dot (seed-averaged), the same patients in every dot; "
             "development set, not independent.\n* S4 is mathematically tied to error (spread bounds mean absolute error); "
             "intervals are a display added in T39, not prespecified. Not clinically validated.", fontsize=7.6, color=INK2)
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--t32", type=Path, required=True)
    ap.add_argument("--t37", type=Path, required=True)
    ap.add_argument("--publish", action="store_true")
    a = ap.parse_args()
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_study_figures_T39"
    out.mkdir(parents=True)
    design_diagram(out / "fig_study_design.png")
    es = end_slice_figure(a.t32.resolve(), out / "fig_t32_end_slice.png")
    inst = instability_figure(a.t37.resolve(), out / "fig_t37_instability_vs_error.png")
    es.to_csv(out / "t32_end_slice_counts.csv", index=False)
    inst.round(3).to_csv(out / "t37_correlations_with_intervals.csv", index=False)
    srcs = {"t32": a.t32.resolve().relative_to(ROOT).as_posix(), "t37": a.t37.resolve().relative_to(ROOT).as_posix()}
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T39",
        "command": "python scripts/study_figures.py " + " ".join(sys.argv[1:]), "sources": srcs,
        "bootstrap": {"resamples": 2000, "seed": 0, "unit": "patient", "note": "display only, not prespecified in T36"},
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=1), encoding="utf-8")
    if a.publish:
        pub = ROOT / "docs/figures/T39"
        pub.mkdir(parents=True, exist_ok=True)
        for f in ("fig_study_design.png", "fig_t32_end_slice.png", "fig_t37_instability_vs_error.png",
                  "t32_end_slice_counts.csv", "t37_correlations_with_intervals.csv"):
            shutil.copy2(out / f, pub / f)
        (pub / "SOURCE.md").write_text(
            "# T39 figures (aggregate only)\n\nGenerated by `scripts/study_figures.py` (2026-12-27) from local runs "
            f"`{srcs['t32']}` (synthetic) and `{srcs['t37']}` (ten public ACDC pilot patients, original labels). No patient-level "
            "values or images. Exploratory; not clinically validated. Bootstrap intervals (2000 resamples over patients, seed 0) "
            "are a display added in T39, not part of the T36 specification.\n", encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
