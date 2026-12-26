"""Corrected patient-level summaries for the public benchmark (protocol v0.2 draft, section 6; tasks T01, T02).

What changed from the v0.1 summariser (scripts/summarise_benchmark.py up to 2026-12-25):
- T01. The family absolute error per patient was |mean of the seeds' signed errors|. Opposite-signed seed errors cancel in that
  value, so it understates how far a single checkpoint is from the reference. The primary family absolute error per patient is
  now the mean over seeds of |error|. Reported separately: signed bias (mean over seeds of the signed error), absolute error of
  the mean prediction (|mean over seeds|, what a seed-averaged measurement would give), seed SD, and the cancellation across
  seeds (mean |error| - |mean error|, never negative).
- T02. Every expected patient x checkpoint pair is accounted for (observed, failed, missing, empty structure); denominators and
  missingness are reported per outcome. A patient-level flag is positive only with at least two observed positive seed votes
  out of three, negative only with at least two observed negative votes, and indeterminate otherwise (v0.1 took >= 2/3 of the
  observed votes, so one observed seed could decide a patient).
Pure pandas/numpy; no I/O. Patient is the unit of analysis.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from cinepipe.benchmark import ANALYSIS_DEFINITIONS as AD, bootstrap_ci

SEEDS = (0, 1, 2)
FAMILY_PAIRS = (("ACDC", "M&Ms-2"), ("ACDC", "M&Ms"), ("M&Ms", "M&Ms-2"))


def _finite(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x)) and np.isfinite(x)


# ---------- T01: seed aggregation within a patient ----------

def seed_aggregate(errors) -> dict:
    """Aggregate one patient's per-seed signed errors (None/NaN = missing or undefined)."""
    v = np.asarray([e for e in errors if _finite(e)], float)
    n = len(v)
    if n == 0:
        return {"n_seeds_observed": 0, "mean_abs_over_seeds": np.nan, "signed_mean": np.nan, "abs_of_mean": np.nan,
                "seed_sd": np.nan, "cancellation_across_seeds": np.nan}
    mean_abs, signed = float(np.abs(v).mean()), float(v.mean())
    return {"n_seeds_observed": n, "mean_abs_over_seeds": mean_abs, "signed_mean": signed, "abs_of_mean": abs(signed),
            "seed_sd": float(v.std(ddof=1)) if n > 1 else np.nan, "cancellation_across_seeds": mean_abs - abs(signed)}


def family_patient_table(long: pd.DataFrame, outcomes: list[str], seeds=SEEDS) -> pd.DataFrame:
    """One row per reference x family x patient x outcome from per-checkpoint rows (columns reference, family, seed, case).

    Seeds absent from `long` count as missing. `complete` = every expected seed observed for that outcome.
    """
    rows = []
    for (ref, fam, case), g in long.groupby(["reference", "family", "case"]):
        by_seed = g.set_index("seed")
        for c in outcomes:
            errs = [by_seed[c].get(s, np.nan) if s in by_seed.index else np.nan for s in seeds]
            agg = seed_aggregate(errs)
            rows.append({"reference": ref, "family": fam, "case": case, "outcome": c, "n_seeds_expected": len(seeds), **agg,
                         "complete": agg["n_seeds_observed"] == len(seeds)})
    return pd.DataFrame(rows)


def _desc(s: pd.Series, prefix: str) -> dict:
    s = s.dropna()
    return {f"{prefix}_mean": s.mean() if len(s) else np.nan, f"{prefix}_median": s.median() if len(s) else np.nan}


def family_summary(fpt: pd.DataFrame, n_patients_expected: int, complete_only: bool = True) -> pd.DataFrame:
    """Across-patient summary per reference x family x outcome. Primary: mean over patients of mean_abs_over_seeds."""
    rows = []
    for (ref, fam, out), g in fpt.groupby(["reference", "family", "outcome"]):
        used = g[g.complete] if complete_only else g[g.n_seeds_observed > 0]
        ci = bootstrap_ci(used["mean_abs_over_seeds"])
        rows.append({"reference": ref, "family": fam, "outcome": out, "n_patients_expected": n_patients_expected,
                     "n_patients_any_seed": int((g.n_seeds_observed > 0).sum()), "n_patients_all_seeds": int(g.complete.sum()),
                     "n_patients_used": len(used), "patients_excluded_incomplete": n_patients_expected - len(used),
                     **_desc(used["mean_abs_over_seeds"], "abs_error"),
                     "abs_error_ci95": None if ci is None else f"{ci[0]:.2f} to {ci[1]:.2f}",
                     **_desc(used["signed_mean"], "signed_bias"),
                     **_desc(used["abs_of_mean"], "abs_error_of_mean_prediction"),
                     "seed_sd_median": used["seed_sd"].median(), "seed_sd_mean": used["seed_sd"].mean(),
                     "cancellation_across_seeds_mean": used["cancellation_across_seeds"].mean()})
    return pd.DataFrame(rows)


def paired_family_differences(fpt: pd.DataFrame, pairs=FAMILY_PAIRS) -> pd.DataFrame:
    """Per-patient differences of the primary absolute error between two families, on the same patients for both.

    Only patients complete in both families enter (consistent pairing); the number dropped is reported.
    """
    rows = []
    for (ref, out), g in fpt.groupby(["reference", "outcome"]):
        val = g.pivot(index="case", columns="family", values="mean_abs_over_seeds")
        comp = g.pivot(index="case", columns="family", values="complete")
        for f1, f2 in pairs:
            if f1 not in val or f2 not in val:
                continue
            ok = comp[f1].fillna(False).astype(bool) & comp[f2].fillna(False).astype(bool)
            d = (val[f1] - val[f2])[ok]
            ci = bootstrap_ci(d)
            rows.append({"reference": ref, "outcome": out, "comparison": f"abs({f1}) - abs({f2})", "n_patients_paired": int(ok.sum()),
                         "patients_dropped_incomplete": int((~ok).sum()), "mean_paired_difference": d.mean(),
                         "median_paired_difference": d.median(), "ci95": None if ci is None else f"{ci[0]:.2f} to {ci[1]:.2f}",
                         "patients_favouring_first": int((d < 0).sum()), "patients_favouring_second": int((d > 0).sum()),
                         "patients_tied": int((d == 0).sum())})
    return pd.DataFrame(rows)


# ---------- T02: accounting and majority votes ----------

def account_pairs(pids: list[str], models: list[str], observed: set[tuple[str, str]], failures: pd.DataFrame | None,
                  seg: pd.DataFrame | None) -> pd.DataFrame:
    """Status of every expected model x patient pair: observed / failed / missing, plus empty predicted structures."""
    fail = {} if failures is None or failures.empty else {(r.model, r.case): r.failure for r in failures.itertuples()}
    empty = {}
    if seg is not None and not seg.empty and "empty_prediction" in seg:
        e = seg[seg.empty_prediction.astype(str).str.lower() == "true"]
        for (m, c), g in e.groupby(["model", "case"]):
            empty[(m, c)] = ";".join(sorted(set(g.structure + "@" + g.phase)))
    rows = []
    for m in models:
        for p in pids:
            if (m, p) in observed:
                st = "observed"
            elif (m, p) in fail:
                st = "failed"
            else:
                st = "missing"
            rows.append({"model": m, "case": p, "status": st, "failure": fail.get((m, p), ""),
                         "empty_structures": empty.get((m, p), ""), "counts_as_failure_by_protocol": st != "observed" or (m, p) in empty})
    return pd.DataFrame(rows)


def outcome_missingness(fn: pd.DataFrame, outcomes: list[str], n_expected: int) -> pd.DataFrame:
    """Per reference x outcome: expected pairs, observed rows, undefined values (e.g. EF with EDV 0), missing rows."""
    rows = []
    for ref, g in fn.groupby("reference"):
        for c in outcomes:
            defined = int(g[c].notna().sum())
            rows.append({"reference": ref, "outcome": c, "pairs_expected": n_expected, "rows_observed": len(g),
                         "values_defined": defined, "values_undefined": len(g) - defined, "pairs_missing": n_expected - len(g)})
    return pd.DataFrame(rows)


def majority_vote(votes, n_expected: int = 3) -> bool | None:
    """Patient-level flag from seed votes (True/False; None or NaN = missing or undefined).

    Positive only with a strict majority of *observed* positive votes out of the expected seeds (2 of 3); negative only with a
    strict majority of observed negatives; otherwise None (indeterminate). Missing seeds never count as either.
    """
    if len(votes) > n_expected:
        raise ValueError("more votes than expected seeds")
    need = n_expected // 2 + 1
    obs = [bool(v) for v in votes if v is not None and not (isinstance(v, float) and math.isnan(v))]
    k = sum(obs)
    m = len(obs) - k
    if k >= need:
        return True
    if m >= need:
        return False
    return None


def _tri_and_or(acc, big, poor):
    """accurate EF AND (large volume error OR poor local contour), with None = undefined (three-valued logic)."""
    either = True if (big is True or poor is True) else (False if (big is False and poor is False) else None)
    if acc is False or either is False:
        return False
    if acc is True and either is True:
        return True
    return None


def checkpoint_flags(fn: pd.DataFrame, seg: pd.DataFrame, reference: str = "original",
                     thresholds=None) -> pd.DataFrame:
    """Descriptive v0.2 flags per checkpoint x patient x ventricle (None where the inputs are undefined)."""
    if thresholds is None:
        thresholds = sorted([AD["poor_local_min_basal_slice_dice"], *AD["poor_local_sensitivity_thresholds"]])
    o = fn[fn.reference == reference]
    s = seg[seg.reference == reference]
    rows = []
    for _, r in o.iterrows():
        sg = s[(s.model == r.model) & (s.case == r.case)]
        for v in ("lv", "rv"):
            ss = sg[sg.structure == ("lv_cavity" if v == "lv" else "rv_cavity")]
            efe = r[f"{v}_ef_model_grid"] - r[f"{v}_ef_ref"] if _finite(r[f"{v}_ef_model_grid"]) and _finite(r[f"{v}_ef_ref"]) else None
            efe = None if efe is None else float(efe)
            acc = None if efe is None else bool(abs(efe) <= AD["accurate_ef_abs_pp"])
            big = None
            ve = [bool(abs(r[f"{v}_{q}_model_grid_ml"] - r[f"{v}_{q}_ref_ml"]) >= AD["large_volume_error_fraction"] * r[f"{v}_{q}_ref_ml"])
                  for q in ("edv", "esv") if _finite(r[f"{v}_{q}_ref_ml"]) and r[f"{v}_{q}_ref_ml"] > 0]
            if ve:
                big = any(ve) if any(ve) or len(ve) == 2 else None
            mins = [x for x in ss["basal_min_slice_dice"].tolist() if _finite(x)] if "basal_min_slice_dice" in ss else []
            n_ph = len(ss)
            row = {"model": r.model, "family": r.family, "seed": r.seed, "case": r.case, "ventricle": v.upper(),
                   "ef_error": efe, "accurate_ef": acc, "large_volume_error": big,
                   "basal_min_slice_dice": float(min(mins)) if mins else None,
                   "phases_with_defined_basal_dice": len(mins), "max_hd95_mm": ss["hd95_mm"].max(),
                   "high_dice": None if ss["dice"].isna().any() or n_ph == 0 else bool((ss["dice"] >= AD["high_dice_whole_volume"]).all())}
            for th in thresholds:
                k = f"poor_local_{int(round(th * 100))}"
                if mins and min(mins) < th:
                    row[k] = True
                elif len(mins) == n_ph and n_ph > 0:
                    row[k] = False
                else:
                    row[k] = None
            row["accurate_ef_but_large_volume_or_poor_local"] = _tri_and_or(
                acc, big, row[f"poor_local_{int(round(AD['poor_local_min_basal_slice_dice'] * 100))}"])
            rows.append(row)
    return pd.DataFrame(rows)


def patient_flag_counts(flags: pd.DataFrame, flag_cols: list[str], seeds=SEEDS) -> pd.DataFrame:
    """Per family x ventricle: patients positive / negative / indeterminate for each flag (2-of-3 observed-vote rule)."""
    rows = []
    for (fam, ven), g in flags.groupby(["family", "ventricle"]):
        for f in flag_cols:
            res = []
            for case, gc in g.groupby("case"):
                by = dict(zip(gc.seed, gc[f]))
                res.append(majority_vote([by.get(s) for s in seeds], len(seeds)))
            rows.append({"family": fam, "ventricle": ven, "flag": f, "n_patients": len(res),
                         "positive": sum(r is True for r in res), "negative": sum(r is False for r in res),
                         "indeterminate": sum(r is None for r in res)})
    return pd.DataFrame(rows)


def error_columns(fn: pd.DataFrame) -> pd.DataFrame:
    """Add signed error columns (prediction - reference) used by every summary."""
    fn = fn.copy()
    for v in ("lv", "rv"):
        for q in ("edv", "esv"):
            for g in ("model_grid", "native"):
                fn[f"err_{v}_{q}_{g}"] = fn[f"{v}_{q}_{g}_ml"] - fn[f"{v}_{q}_ref_ml"]
        for g in ("model_grid", "native"):
            fn[f"err_{v}_ef_{g}"] = fn[f"{v}_ef_{g}"] - fn[f"{v}_ef_ref"]
    fn["err_lv_mass_model_grid"] = fn["lv_mass_model_grid_g"] - fn["lv_mass_ref_g"]
    return fn


def reference_sensitivity(fpt: pd.DataFrame, outcomes: list[str], a: str = "original", b: str = "refined_rv") -> pd.DataFrame:
    """T05 framing: how much each family's primary absolute error and the family ranking change between two references."""
    rows = []
    for out in outcomes:
        g = fpt[(fpt.outcome == out) & fpt.complete]
        piv = g.pivot_table(index=["family", "case"], columns="reference", values="mean_abs_over_seeds")
        if a not in piv or b not in piv:
            continue
        d = (piv[b] - piv[a]).dropna()
        means = piv.groupby(level="family")[[a, b]].mean()
        ra, rb = means[a].rank(), means[b].rank()
        for fam, dd in d.groupby(level="family"):
            ci = bootstrap_ci(dd)
            rows.append({"outcome": out, "family": fam, "n_patients": len(dd), f"abs_error_{a}": means.loc[fam, a],
                         f"abs_error_{b}": means.loc[fam, b], "mean_change": dd.mean(),
                         "ci95": None if ci is None else f"{ci[0]:.2f} to {ci[1]:.2f}", f"rank_{a}": ra[fam], f"rank_{b}": rb[fam],
                         "ranking_changed": bool((ra != rb).any())})
    return pd.DataFrame(rows)
