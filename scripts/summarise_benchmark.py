"""Summaries for a public_benchmark run, following docs/protocol_public_benchmark.md section 6. No model run.

Patient is the unit. Family value per patient = mean of its seeds' metrics (no prediction ensembling).

  "$PY" -I scripts/summarise_benchmark.py --run runs/<..._public_benchmark_pilot>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe.benchmark import bootstrap_ci  # noqa: E402

FAMS = ["ACDC", "M&Ms", "M&Ms-2"]


def describe(s: pd.Series) -> dict:
    s = s.dropna()
    return {"n_patients": len(s), "mean": s.mean(), "sd": s.std(ddof=1) if len(s) > 1 else np.nan, "median": s.median(),
            "q1": s.quantile(0.25), "q3": s.quantile(0.75), "mean_abs": s.abs().mean(), "median_abs": s.abs().median()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True)
    a = ap.parse_args()
    run = a.run.resolve()
    out = run / "summary"
    out.mkdir(exist_ok=True)
    seg = pd.read_csv(run / "segmentation_metrics.csv")
    fn = pd.read_csv(run / "function_metrics.csv")
    rvb = pd.read_csv(run / "rv_basal_convention.csv")

    # function errors per patient (model grid primary, native secondary)
    for v in ("lv", "rv"):
        for q in ("edv", "esv"):
            for g in ("model_grid", "native"):
                fn[f"err_{v}_{q}_{g}"] = fn[f"{v}_{q}_{g}_ml"] - fn[f"{v}_{q}_ref_ml"]
        for g in ("model_grid", "native"):
            fn[f"err_{v}_ef_{g}"] = fn[f"{v}_ef_{g}"] - fn[f"{v}_ef_ref"]
    fn["err_lv_mass_model_grid"] = fn["lv_mass_model_grid_g"] - fn["lv_mass_ref_g"]
    errs = [c for c in fn.columns if c.startswith("err_")]

    rows = []
    for (ref, model, fam, seed), g in fn.groupby(["reference", "model", "family", "seed"]):
        for c in errs:
            rows.append({"reference": ref, "model": model, "family": fam, "seed": seed, "outcome": c, **describe(g[c])})
    dseg = seg.groupby(["reference", "model", "family", "seed", "phase", "structure"])
    for (ref, model, fam, seed, ph, st), g in dseg:
        for c in ("dice", "hd95_mm", "assd_mm"):
            rows.append({"reference": ref, "model": model, "family": fam, "seed": seed, "outcome": f"{c}_{st}_{ph}", **describe(g[c])})
    pd.DataFrame(rows).round(3).to_csv(out / "per_seed_summary.csv", index=False)

    # family per patient = mean over seeds; variability
    fam_pp = fn.groupby(["reference", "family", "case"])[errs].mean().reset_index()
    seed_sd = fn.groupby(["reference", "family", "case"])[errs].std(ddof=1).reset_index()
    rows = []
    for (ref, fam), g in fam_pp.groupby(["reference", "family"]):
        for c in errs:
            r = {"reference": ref, "family": fam, "outcome": c, **describe(g[c])}
            ci = bootstrap_ci(g[c].abs())
            r["mean_abs_ci95"] = None if ci is None else f"{ci[0]:.2f} to {ci[1]:.2f}"
            r["within_family_seed_sd_median"] = seed_sd[(seed_sd.reference == ref) & (seed_sd.family == fam)][c].median()
            rows.append(r)
    between = fam_pp.groupby(["reference", "case"])[errs].std(ddof=1).reset_index()
    for ref, g in between.groupby("reference"):
        for c in errs:
            rows.append({"reference": ref, "family": "between families", "outcome": c, "n_patients": g[c].notna().sum(),
                         "between_family_sd_median": g[c].median()})
    pd.DataFrame(rows).round(3).to_csv(out / "per_family_summary.csv", index=False)

    # paired family comparisons (absolute error), bootstrap CI over patients
    rows = []
    for ref, g in fam_pp.groupby("reference"):
        w = {c: g.pivot(index="case", columns="family", values=c).abs() for c in errs}
        for c, tab in w.items():
            for f1, f2 in (("ACDC", "M&Ms-2"), ("ACDC", "M&Ms"), ("M&Ms", "M&Ms-2")):
                d = (tab[f1] - tab[f2]).dropna()
                ci = bootstrap_ci(d)
                rows.append({"reference": ref, "outcome": c, "comparison": f"|{f1}| - |{f2}|", "n_patients": len(d),
                             "mean_paired_difference": d.mean(), "ci95": None if ci is None else f"{ci[0]:.2f} to {ci[1]:.2f}",
                             "patients_favouring_second": int((d > 0).sum()), "patients_favouring_first": int((d < 0).sum())})
    pd.DataFrame(rows).round(3).to_csv(out / "paired_family_differences.csv", index=False)

    # Phase F: shift of RV error between references, per family (paired per patient), and ranking change
    rv = fn[["reference", "family", "seed", "case", "err_rv_edv_model_grid", "err_rv_esv_model_grid", "err_rv_ef_model_grid"]]
    piv = rv.pivot_table(index=["family", "seed", "case"], columns="reference").dropna()
    rows = []
    for c in ("err_rv_edv_model_grid", "err_rv_esv_model_grid", "err_rv_ef_model_grid"):
        shift = (piv[(c, "refined_rv")].abs() - piv[(c, "original")].abs()).groupby(level=["family", "case"]).mean()
        for fam in FAMS:
            d = shift.xs(fam, level="family")
            ci = bootstrap_ci(d)
            rows.append({"outcome": c, "family": fam, "n_patients": len(d), "mean_change_in_abs_error_refined_minus_original": d.mean(),
                         "ci95": None if ci is None else f"{ci[0]:.2f} to {ci[1]:.2f}", "patients_closer_to_original": int((d > 0).sum()),
                         "patients_closer_to_refined": int((d < 0).sum())})
    b = rvb.copy()
    for k in ("original", "refined"):
        b[f"basal_vol_err_{k}"] = b["basal_rv_vol_pred_ml"] - b[f"basal_rv_vol_{k}_ml"]
    bb = b.groupby(["family", "case", "phase"])[["basal_rv_dice_original", "basal_rv_dice_refined", "basal_vol_err_original",
                                                  "basal_vol_err_refined", "most_basal_rv_mm_from_stack_base_pred",
                                                  "most_basal_rv_mm_from_stack_base_original",
                                                  "most_basal_rv_mm_from_stack_base_refined"]].mean().reset_index()
    for (fam, ph), g in bb.groupby(["family", "phase"]):
        rows.append({"outcome": f"basal_rv_{ph}", "family": fam, "n_patients": g["case"].nunique(),
                     "basal_dice_original_mean": g["basal_rv_dice_original"].mean(), "basal_dice_refined_mean": g["basal_rv_dice_refined"].mean(),
                     "basal_vol_err_original_mean_ml": g["basal_vol_err_original"].mean(),
                     "basal_vol_err_refined_mean_ml": g["basal_vol_err_refined"].mean(),
                     "most_basal_pred_minus_original_mm_mean": (g["most_basal_rv_mm_from_stack_base_pred"] - g["most_basal_rv_mm_from_stack_base_original"]).mean(),
                     "most_basal_pred_minus_refined_mm_mean": (g["most_basal_rv_mm_from_stack_base_pred"] - g["most_basal_rv_mm_from_stack_base_refined"]).mean()})
    pd.DataFrame(rows).round(3).to_csv(out / "rv_convention_summary.csv", index=False)
    rank = (fam_pp.assign(abs_rvef=fam_pp["err_rv_ef_model_grid"].abs()).groupby(["reference", "family"])["abs_rvef"].mean()
            .unstack("reference").round(2))
    rank["rank_original"] = rank["original"].rank()
    rank["rank_refined"] = rank["refined_rv"].rank()
    rank.to_csv(out / "rv_ranking_by_reference.csv")

    # Phase H descriptive flags (definitions fixed in the protocol, section 5), original reference, per model x patient
    o = fn[fn.reference == "original"].copy()
    s_o = seg[seg.reference == "original"]
    rows = []
    for _, r in o.iterrows():
        sg = s_o[(s_o.model == r.model) & (s_o.case == r.case)]
        for v in ("lv", "rv"):
            st = "lv_cavity" if v == "lv" else "rv_cavity"
            ss = sg[sg.structure == st]
            big_vol = any(abs(r[f"err_{v}_{q}_model_grid"]) >= 0.10 * r[f"{v}_{q}_ref_ml"] for q in ("edv", "esv"))
            rows.append({"model": r.model, "family": r.family, "case": r.case, "ventricle": v.upper(),
                         "ef_error": r[f"err_{v}_ef_model_grid"], "accurate_ef": abs(r[f"err_{v}_ef_model_grid"]) <= 5,
                         "large_volume_error": big_vol, "min_dice": ss["dice"].min(), "max_hd95_mm": ss["hd95_mm"].max(),
                         "high_dice": bool((ss["dice"] >= 0.90).all()), "poor_local": bool((ss["hd95_mm"] >= 10).any()),
                         "basal_cancel_ED": ss[ss.phase == "ED"]["cancel_basal_ml"].iloc[0], "apical_cancel_ED": ss[ss.phase == "ED"]["cancel_apical_ml"].iloc[0],
                         "abs_slice_sum_minus_abs_total_ED": ss[ss.phase == "ED"]["cancel_abs_slice_sum_ml"].iloc[0] - abs(ss[ss.phase == "ED"]["cancel_total_ml"].iloc[0])})
    h = pd.DataFrame(rows)
    h["accurate_ef_but_large_volume_or_poor_local"] = h.accurate_ef & (h.large_volume_error | h.poor_local)
    h.round(3).to_csv(out / "phase_h_flags.csv", index=False)
    # patient-level counts (protocol: patient is the unit): a flag counts for a patient-family pair if true for >= 2 of 3 seeds
    flags = ["accurate_ef", "large_volume_error", "poor_local", "high_dice", "accurate_ef_but_large_volume_or_poor_local"]
    pp = h.groupby(["family", "ventricle", "case"])[flags].mean().ge(2 / 3)
    cnt = pp.groupby(["family", "ventricle"]).sum()
    cnt.insert(0, "n_patients", pp.groupby(["family", "ventricle"]).size())
    cnt.to_csv(out / "phase_h_patient_counts.csv")
    # NOTE (known defect, 2026-12-25): poor_local uses HD95 >= 10 mm only; the protocol v0.1 also names basal slice Dice < 0.70,
    # which the scoring does not yet output. HD95 >= 10 mm is degenerate for 10 mm slices. Fix with protocol v0.2 before locking.
    fam_ef = fam_pp[fam_pp.reference == "original"].pivot(index="case", columns="family", values="err_lv_ef_model_grid")
    agree = pd.DataFrame({"lv_ef_family_range": fam_ef.max(1) - fam_ef.min(1),
                          "all_families_same_direction_over_5pp": (fam_ef.gt(5).all(1) | fam_ef.lt(-5).all(1))})
    agree.round(2).to_csv(out / "phase_h_family_agreement_lv.csv")

    # outliers: beyond 1.5 IQR per family, original reference, key outcomes
    rows = []
    fo = fam_pp[fam_pp.reference == "original"]
    for fam, g in fo.groupby("family"):
        for c in ("err_lv_ef_model_grid", "err_rv_ef_model_grid", "err_lv_edv_model_grid", "err_rv_edv_model_grid"):
            q1, q3 = g[c].quantile(0.25), g[c].quantile(0.75)
            for _, r in g[(g[c] < q1 - 1.5 * (q3 - q1)) | (g[c] > q3 + 1.5 * (q3 - q1))].iterrows():
                rows.append({"family": fam, "outcome": c, "case": r.case, "value": round(r[c], 2)})
    pd.DataFrame(rows, columns=["family", "outcome", "case", "value"]).to_csv(out / "outliers.csv", index=False)
    fails = run / "failures.csv"
    print("failures:", len(pd.read_csv(fails)) if fails.exists() else 0, "| written:", out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
