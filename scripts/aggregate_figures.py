"""T28: reproducible AGGREGATE tables and figures from the T21-T27 runs. No inference; reads saved summary files only.

Every table states its patient denominator, missingness and units, and is labelled exploratory. No per-patient values, no
patient IDs and no images: figures show medians, interquartile ranges and maxima per model family, never individual points.
Output: a NEW folder runs/<timestamp>_aggregate_T28/ (tables.md, CSVs, PNGs); with --publish the PNGs and tables.md are also
copied to docs/figures/T28/ (public).

  "$PY" -I scripts/aggregate_figures.py --t21 runs/<..._flag_rules_T21> --t22 runs/<..._coverage_rounding_T22> \
      --t23 runs/<..._geometry_followup_T23_T26> --t27 runs/<..._repeatability_T27> [--publish]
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402

FAMS = ["ACDC", "M&Ms", "M&Ms-2"]
COL = {"ACDC": "#257de0", "M&Ms": "#f47230", "M&Ms-2": "#00b894"}       # validated categorical slots 1-3 (light surface)
MARK = {"ACDC": "o", "M&Ms": "s", "M&Ms-2": "D"}                         # secondary encoding: identity never colour-alone
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
LABEL = "EXPLORATORY - 10 public ACDC pilot patients per family - not clinically validated"


def _style(ax):
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(INK2)
    ax.tick_params(colors=INK2, labelcolor=INK)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def range_panel(ax, d: pd.DataFrame, outcomes: list[tuple[str, str]], unit: str, title: str):
    """Median (marker), IQR (thick line) and maximum (open marker) of the patient-level |change| per family."""
    x0 = np.arange(len(outcomes))
    for i, fam in enumerate(FAMS):
        off = (i - 1) * 0.22
        for j, (out, _) in enumerate(outcomes):
            r = d[(d.outcome == out) & (d.family == fam)]
            if r.empty:
                continue
            r = r.iloc[0]
            x = x0[j] + off
            ax.plot([x, x], [r.q1, r.q3], color=COL[fam], linewidth=2, solid_capstyle="round")
            ax.plot(x, r["median"], MARK[fam], color=COL[fam], markersize=8, markeredgecolor="white", markeredgewidth=2,
                    label=fam if j == 0 else None)
            ax.plot(x, r.max_patient, MARK[fam], markerfacecolor="white", markeredgecolor=COL[fam], markersize=8,
                    markeredgewidth=1.5)
    ax.set_xticks(x0, [lab for _, lab in outcomes])
    ax.set_ylabel(f"patient-level |change| ({unit})", color=INK)
    ax.set_title(title, color=INK, fontsize=10, loc="left")
    ax.set_ylim(bottom=0)
    _style(ax)


def md_table(df: pd.DataFrame, floatfmt: int = 2) -> str:
    d = df.copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{v:.{floatfmt}f}")
    head = "| " + " | ".join(map(str, d.columns)) + " |\n|" + "---|" * len(d.columns) + "\n"
    return head + "".join("| " + " | ".join(map(str, r)) + " |\n" for r in d.itertuples(index=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("t21", "t22", "t23", "t27"):
        ap.add_argument(f"--{k}", type=Path, required=k != "t27")
    ap.add_argument("--publish", action="store_true")
    a = ap.parse_args()
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_aggregate_T28"
    out.mkdir(parents=True)
    md = [f"# T28 aggregate tables ({datetime.now():%Y-%m-%d})", "", DISCLAIMER, "",
          f"**{LABEL}.** Patients are the unit; each family = three released checkpoints (seeds). Original ACDC labels only.",
          "Thresholds are exploratory and were not pre-registered for the locked benchmark.", ""]
    figs = []

    # T21
    s21 = pd.read_csv(a.t21 / "t21_joint_vs_separate_summary.csv")
    t = s21[["family", "ventricle", "poor_local_threshold", "n_patients", "patients_with_missing_seed", "joint_positive",
             "joint_negative", "joint_indeterminate", "separate_positive", "discrepant_patients"]]
    md += ["## T21: EF within 5 points AND poor basal contour (min basal slice Dice < threshold)", "",
           "Joint = both conditions in the same checkpoint, then 2 of 3 observed votes (primary). Separate = 2-of-3 vote on each "
           "condition, then AND (T16 rule). Denominator: all 10 patients per family; no seed was missing.", "", md_table(t), ""]
    t.to_csv(out / "table_t21.csv", index=False)

    # T22
    c22 = pd.read_csv(a.t22 / "coverage_rounding.csv")
    c22 = c22[(c22.rule == "official")][["native_slices", "native_spacing_mm", "native_coverage_mm", "model_slices",
                                         "coverage_difference_mm", "overhang_last_mm", "last_model_slice_constant_value",
                                         "native_mm_without_prediction", "cylinder_native_ml", "cylinder_model_grid_ml",
                                         "cylinder_restored_ml"]]
    o22 = pd.read_csv(a.t22 / "oblique_edge_fill.csv")
    md += ["## T22: coverage rounding on synthetic stacks (official preprocessing; axis-aligned)", "",
           "`last_model_slice_constant_value`: value in the last model slice when every native slice is 100 (0 = zero-filled). "
           "Volumes are of a synthetic cylinder filling every native slice (ml).", "", md_table(c22), "",
           "Oblique grids (40 random orientations each): last model slice zero-filled vs edge-held.", "", md_table(o22), ""]
    c22.to_csv(out / "table_t22.csv", index=False)

    # T23 / T26
    d = pd.read_csv(a.t23 / "t23_change_distribution.csv")
    m26 = pd.read_csv(a.t23 / "t26_lv_mass_change_distribution.csv")
    u = pd.read_csv(a.t23 / "t23_unique_patients_any_family.csv")
    keep = ["factor", "outcome", "unit", "family", "n_patients_with_value", "patients_with_missing_seed", "median", "q1", "q3",
            "max_patient", "max_single_checkpoint"]
    md += ["## T23: patient-level change from baseline (crop: worst of four 10 mm shifts; interpolation: nearest vs linear)", "",
           "Per patient: mean over the three seeds of the per-checkpoint |change|; median, IQR (q1-q3) and maximum over patients. "
           "`max_single_checkpoint` is the largest single checkpoint-patient change. Run-to-run noise at the reference frames "
           "was up to 0.44 ml / 0.27 EF points (T10).", "", md_table(d[keep]), "",
           "Unique patients (any family) above each exploratory threshold (strictly greater), and how many of those exceed it "
           "in at least 2 of 3 seeds of one family.", "",
           md_table(u[["factor", "outcome", "unit", "threshold", "n_patients_expected", "patients_seed_mean_gt",
                       "patients_any_seed_gt", "patients_2of3_seeds_gt", "patients_3of3_seeds_gt"]], 0), ""]
    d[keep].to_csv(out / "table_t23.csv", index=False)
    e24 = pd.read_csv(a.t23 / "t24_event_summary.csv")
    md += ["## T24: the ten largest volume changes and the ten largest EF changes", "",
           md_table(e24.set_index("event_set").T.reset_index().rename(columns={"index": "measure"})), ""]
    r25 = pd.read_csv(a.t23 / "t25_instability_relations.csv")
    p25 = r25.pivot_table(index=["instability", "predictor"], columns=["ventricle", "family"], values="spearman_rho").round(2)
    p25.columns = [f"{v} {f}" for v, f in p25.columns]
    md += ["## T25: Spearman rho, instability vs baseline properties (n = 10 patients per cell; descriptive)", "",
           md_table(p25.reset_index()), ""]
    md += ["## T26: LV mass (ED myocardium x 1.05 g/ml, model grid; reference on the native grid)", "",
           md_table(m26[keep]), "", "Mass defined in all 90 pairs for every condition.", "",
           md_table(pd.read_csv(a.t23 / "t26_lv_mass_error_vs_reference.csv")), "",
           md_table(pd.read_csv(a.t23 / "t26_lv_mass_grid_effects.csv")), ""]

    for fac, ttl in (("crop", "Crop window moved 10 mm (worst of four directions)"),
                     ("interpolation", "Nearest-neighbour instead of linear image resampling")):
        fig, axs = plt.subplots(1, 3, figsize=(12, 4.2), gridspec_kw={"width_ratios": [2, 4, 1]})
        dd = d[d.factor == fac]
        range_panel(axs[0], dd, [("lv_ef", "LV EF"), ("rv_ef", "RV EF")], "EF points", "Ejection fraction")
        range_panel(axs[1], dd, [("lv_edv", "LV EDV"), ("lv_esv", "LV ESV"), ("rv_edv", "RV EDV"), ("rv_esv", "RV ESV")], "ml",
                    "Volumes")
        range_panel(axs[2], m26[m26.factor == fac], [("lv_mass", "LV mass")], "g", "LV mass")
        axs[0].legend(frameon=False, loc="upper left", labelcolor=INK)
        fig.suptitle(f"{ttl}: change from the official baseline\nfilled marker = median, line = IQR, open marker = largest "
                     f"patient; {LABEL}", color=INK, fontsize=9, x=0.01, ha="left")
        fig.tight_layout()
        p = out / f"fig_t23_{fac}_change.png"
        fig.savefig(p, dpi=150, facecolor="white")
        plt.close(fig)
        figs.append(p)

    # T27
    if a.t27 and (a.t27 / "t27_summary.csv").exists():
        s27 = pd.read_csv(a.t27 / "t27_summary.csv")
        md += ["## T27: repeatability (3 pilot patients x 3 checkpoints x 5 repeats per setting; prespecified)", "",
               md_table(s27.set_index("setting").T.reset_index().rename(columns={"index": "measure"}), 3), ""]
        b = a.t27 / "t27_between_settings.csv"
        if b.exists() and b.stat().st_size > 5:
            md += [md_table(pd.read_csv(b).drop(columns=["case"]).groupby(["settings"]).agg(
                pairs=("model", "size"), pairs_identical=("voxels_differing", lambda x: int((x == 0).sum())),
                max_voxels_differing=("voxels_differing", "max")).reset_index(), 0), ""]
        s27.to_csv(out / "table_t27.csv", index=False)

    (out / "tables.md").write_text("\n".join(md), encoding="utf-8")
    src = {k: str(getattr(a, k).resolve().relative_to(ROOT).as_posix()) if getattr(a, k) else None for k in ("t21", "t22", "t23", "t27")}
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T28",
        "command": "python scripts/aggregate_figures.py " + " ".join(sys.argv[1:]), "inference": "none", "sources": src,
        "content": "aggregate only: no patient IDs, per-patient values or images", "figures": [p.name for p in figs],
        "code_sha256": {"scripts/aggregate_figures.py": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}}, indent=1),
        encoding="utf-8")
    if a.publish:
        pub = ROOT / "docs/figures/T28"
        pub.mkdir(parents=True, exist_ok=True)
        for p in [*figs, out / "tables.md"]:
            shutil.copy2(p, pub / p.name)
        (pub / "SOURCE.md").write_text(f"Generated by scripts/aggregate_figures.py from {json.dumps(src)}; run folder "
                                       f"{out.relative_to(ROOT).as_posix()} (local). Aggregate only. {DISCLAIMER}\n", encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
