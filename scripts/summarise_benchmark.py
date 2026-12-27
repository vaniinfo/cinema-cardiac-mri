"""Summaries for a public_benchmark run (protocol docs/protocol_public_benchmark.md, section 6). No model run.

Patient is the unit. Corrected on 2026-12-26 (T01, T02; see cinepipe.benchmark_summary): the family absolute error per patient
is the mean over seeds of |error| (v0.1 used |mean of signed errors|, which lets seed errors cancel); signed bias, absolute
error of the mean prediction, seed SD and the cancellation across seeds are reported separately; every expected patient x
checkpoint pair is accounted for; patient-level flags need two observed votes of three.

Output goes to a NEW folder <run>/summary_<timestamp>/; earlier summaries are never overwritten.

  "$PY" -I scripts/summarise_benchmark.py --run runs/<..._public_benchmark_pilot>
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe.benchmark import ANALYSIS_DEFINITIONS  # noqa: E402
from cinepipe.benchmark_relations import joint_and_separate_votes, joint_vs_separate_summary  # noqa: E402
from cinepipe.endpoints import ENDPOINTS  # noqa: E402
from cinepipe.paired_bootstrap import PatientBootstrap  # noqa: E402
from cinepipe.benchmark_summary import (  # noqa: E402
    account_pairs, checkpoint_flags, error_columns, family_patient_table, family_summary, outcome_missingness,
    paired_family_differences, patient_flag_counts, reference_sensitivity,
)

FAMS = ["ACDC", "M&Ms", "M&Ms-2"]


def describe(s: pd.Series) -> dict:
    s = s.dropna()
    return {"n_patients": len(s), "mean": s.mean(), "sd": s.std(ddof=1) if len(s) > 1 else np.nan, "median": s.median(),
            "q1": s.quantile(0.25), "q3": s.quantile(0.75), "mean_abs": s.abs().mean(), "median_abs": s.abs().median()}


def summarise(seg: pd.DataFrame, fn: pd.DataFrame, rvb: pd.DataFrame | None, failures: pd.DataFrame | None,
              pids: list[str], models: list[str], out: Path) -> dict[str, pd.DataFrame]:
    """Write all corrected summaries into `out` (must not exist yet) and return them."""
    out.mkdir(parents=True, exist_ok=False)
    fn = error_columns(fn)
    errs = [c for c in fn.columns if c.startswith("err_")]
    res: dict[str, pd.DataFrame] = {}

    # T02: accounting of every expected pair, and per-outcome missingness
    observed = set(zip(fn.model, fn.case))
    res["pair_accounting"] = account_pairs(pids, models, observed, failures, seg)
    n_exp = len(pids) * len(models)
    res["outcome_missingness"] = pd.concat(
        [outcome_missingness(fn[fn.reference == r], errs, n_exp) for r in sorted(fn.reference.unique())], ignore_index=True)

    # per checkpoint (seed) across patients: descriptive only
    rows = []
    for (ref, model, fam, seed), g in fn.groupby(["reference", "model", "family", "seed"]):
        for c in errs:
            rows.append({"reference": ref, "model": model, "family": fam, "seed": seed, "outcome": c, **describe(g[c])})
    for (ref, model, fam, seed, ph, st), g in seg.groupby(["reference", "model", "family", "seed", "phase", "structure"]):
        for c in ("dice", "hd95_mm", "assd_mm", "basal_min_slice_dice"):
            if c in g:
                rows.append({"reference": ref, "model": model, "family": fam, "seed": seed, "outcome": f"{c}_{st}_{ph}",
                             **describe(g[c].astype(float))})
    res["per_seed_summary"] = pd.DataFrame(rows)

    # T01: family per patient from seeds, then across patients; segmentation outcomes the same way
    seg_long = seg.assign(outcome_key=seg.structure + "_" + seg.phase)
    seg_wide = seg_long.pivot_table(index=["reference", "family", "seed", "model", "case"], columns="outcome_key",
                                    values=["dice", "basal_min_slice_dice", "hd95_mm"], aggfunc="first")
    seg_wide.columns = [f"{a}_{b}" for a, b in seg_wide.columns]
    seg_wide = seg_wide.reset_index()
    seg_outcomes = [c for c in seg_wide.columns if c.startswith(("dice_", "basal_min_slice_dice_", "hd95_mm_"))]
    fpt = family_patient_table(fn, errs)
    fpt_seg = family_patient_table(seg_wide, seg_outcomes)
    res["family_patient_values"] = pd.concat([fpt, fpt_seg], ignore_index=True)
    boot = PatientBootstrap(pids)   # T53: ONE patient-indexed draw matrix (10,000 draws, seed 0) for every interval below
    res["per_family_summary"] = family_summary(fpt, len(pids), boot=boot)
    # segmentation outcomes are scores, not errors: report the per-patient seed mean, not error-specific columns
    res["per_family_segmentation_summary"] = family_summary(fpt_seg, len(pids), boot=boot).drop(columns=[
        "abs_error_of_mean_prediction_mean", "abs_error_of_mean_prediction_median", "signed_bias_mean", "signed_bias_median",
        "cancellation_across_seeds_mean"]).rename(columns={"abs_error_mean": "value_mean", "abs_error_median": "value_median",
                                                            "abs_error_ci95": "value_ci95"})
    res["paired_family_differences"] = paired_family_differences(fpt, boot=boot)

    # descriptive flags (v0.2 definitions; original reference) and patient counts (2-of-3 observed votes)
    flags = checkpoint_flags(fn, seg, "original")
    res["checkpoint_flags"] = flags
    flag_cols = [c for c in flags.columns if c.startswith(("accurate_ef", "large_volume", "poor_local", "high_dice"))]
    res["patient_flag_counts"] = patient_flag_counts(flags, flag_cols, pids, FAMS, pair_status=res["pair_accounting"])  # T12: full grid
    # T31: composite "EF within 5 points AND poor basal contour": joint same-checkpoint vote is primary (protocol v0.4, sec. 5);
    # the separate-majority rule is kept beside it as a sensitivity analysis. Full expected grid; missing seeds = missing votes.
    votes = joint_and_separate_votes(flags, pids, FAMS)
    res["LOCAL_composite_flag_votes"] = votes
    res["composite_flag_counts"] = joint_vs_separate_summary(votes)

    # family agreement on LV EF (seed-averaged signed error per family; complete patients only)
    f = fpt[(fpt.reference == "original") & (fpt.outcome == "err_lv_ef_model_grid") & fpt.complete]
    piv = f.pivot(index="case", columns="family", values="signed_mean").dropna()
    ad = ANALYSIS_DEFINITIONS
    res["family_agreement_lv_ef"] = pd.DataFrame({
        "lv_ef_family_range_pp": piv.max(1) - piv.min(1),
        "families_agree": (piv.max(1) - piv.min(1)) <= ad["family_agreement_ef_range_pp"],
        "all_families_same_direction_beyond_threshold": piv.gt(ad["high_reference_error_pp"]).all(1)
        | piv.lt(-ad["high_reference_error_pp"]).all(1)}).reset_index()

    # cancellation (H): per patient mean over seeds, then across patients; regions are mutually exclusive (T03)
    cc = [c for c in seg.columns if c.startswith("cancel_")]
    if cc:
        cz = seg[seg.structure.isin(["lv_cavity", "rv_cavity"])].dropna(subset=["cancel_total_ml"])
        pp = cz.groupby(["reference", "family", "structure", "phase", "case"])[cc].mean().reset_index()
        agg = pp.groupby(["reference", "family", "structure", "phase"])[cc].mean()
        agg.insert(0, "n_patients", pp.groupby(["reference", "family", "structure", "phase"]).size())
        agg["max_abs_partition_residual_ml"] = (cz.assign(r=(cz.cancel_basal_ml + cz.cancel_mid_ml + cz.cancel_apical_ml
                                                              - cz.cancel_total_ml).abs())
                                                .groupby(["reference", "family", "structure", "phase"]).r.max())
        res["cancellation_summary"] = agg.reset_index()

    # outliers: beyond 1.5 IQR of the per-family seed-averaged signed error, original reference
    rows = []
    fo = fpt[(fpt.reference == "original") & fpt.complete]
    for (fam, oc), g in fo[fo.outcome.isin(["err_lv_ef_model_grid", "err_rv_ef_model_grid", "err_lv_edv_model_grid",
                                             "err_rv_edv_model_grid"])].groupby(["family", "outcome"]):
        q1, q3 = g.signed_mean.quantile(0.25), g.signed_mean.quantile(0.75)
        for _, r in g[(g.signed_mean < q1 - 1.5 * (q3 - q1)) | (g.signed_mean > q3 + 1.5 * (q3 - q1))].iterrows():
            rows.append({"family": fam, "outcome": oc, "case": r.case, "signed_mean": round(r.signed_mean, 2)})
    res["outliers"] = pd.DataFrame(rows, columns=["family", "outcome", "case", "signed_mean"])

    # F, reframed (T05): sensitivity of family errors and rankings to the reference; only if both references were scored
    if {"original", "refined_rv"} <= set(fn.reference):
        res["rv_reference_sensitivity"] = reference_sensitivity(
            fpt, ["err_rv_edv_model_grid", "err_rv_esv_model_grid", "err_rv_ef_model_grid"], families=FAMS, pids=pids, boot=boot)  # T13, T53
        if rvb is not None and not rvb.empty:
            b = rvb.copy()
            for k in ("original", "refined"):
                b[f"basal_vol_err_{k}"] = b["basal_rv_vol_pred_ml"] - b[f"basal_rv_vol_{k}_ml"]
                b[f"abs_basal_vol_err_{k}"] = b[f"basal_vol_err_{k}"].abs()
            cols = ["basal_rv_dice_original", "basal_rv_dice_refined", "basal_vol_err_original", "basal_vol_err_refined",
                    "abs_basal_vol_err_original", "abs_basal_vol_err_refined"]
            pp = b.groupby(["family", "case", "phase"])[cols].mean().reset_index()
            agg = pp.groupby(["family", "phase"])[cols].mean()
            agg.insert(0, "n_patients", pp.groupby(["family", "phase"]).size())
            res["rv_basal_by_reference"] = agg.reset_index()

    # T52: the endpoint hierarchy these summaries are read against (protocol section 4; statistical plan section 2)
    res["endpoint_hierarchy"] = pd.DataFrame([{"endpoint": k, **v} for k, v in ENDPOINTS.items()])
    for k, df in res.items():
        df.round(4).to_csv(out / f"{k}.csv", index=False)
    (out / "README.txt").write_text(
        "Corrected summaries (protocol section 6; T01/T02; T31). Research prototype - not clinically validated.\n"
        "Primary family absolute error per patient = mean over seeds of |error|. Patient-level flags: >= 2 observed votes of 3.\n"
        "Composite flag (T31): joint same-checkpoint vote = primary; separate majorities = sensitivity (composite_flag_counts).\n"
        "Per-patient files (family_patient_values, checkpoint_flags, outliers, LOCAL_*) stay local; publish aggregates only.\n"
        f"Analysis definitions: {json.dumps(ANALYSIS_DEFINITIONS)}\n", encoding="utf-8")
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True)
    a = ap.parse_args()
    run = a.run.resolve()
    man = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    seg = pd.read_csv(run / "segmentation_metrics.csv")
    fn = pd.read_csv(run / "function_metrics.csv")
    rvb_p, fail_p = run / "rv_basal_convention.csv", run / "failures.csv"
    rvb = pd.read_csv(rvb_p) if rvb_p.exists() else None
    fails = pd.read_csv(fail_p) if fail_p.exists() else None
    models = list(man.get("checkpoints", {})) or sorted(fn.model.unique())
    out = run / f"summary_{datetime.now():%Y%m%d_%H%M%S}"
    summarise(seg, fn, rvb, fails, man["cases"], models, out)
    print("written:", out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
