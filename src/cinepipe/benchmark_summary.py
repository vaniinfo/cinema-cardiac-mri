"""Corrected patient-level summaries for the public benchmark (protocol section 6, introduced in v0.2; tasks T01, T02).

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

from cinepipe.benchmark import ANALYSIS_DEFINITIONS as AD
from cinepipe.paired_bootstrap import PatientBootstrap, ci_text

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


def _boot(fpt: pd.DataFrame, boot: PatientBootstrap | None) -> PatientBootstrap:
    """The shared patient-indexed bootstrap (T53). Callers should pass one built from the EXPECTED patient list so every
    summary uses the same draws; the fallback uses every patient present in the table."""
    return boot if boot is not None else PatientBootstrap(fpt.case.unique())


def _boot_cols(r: dict, prefix: str) -> dict:
    return {f"{prefix}_ci95": ci_text(r), f"{prefix}_eff_n_min": r["eff_n_min"], f"{prefix}_eff_n_median": r["eff_n_median"],
            f"{prefix}_undefined_draws": r["undefined_draws"], f"{prefix}_interval_note": r["interval_note"]}


def family_summary(fpt: pd.DataFrame, n_patients_expected: int, complete_only: bool = True,
                   boot: PatientBootstrap | None = None) -> pd.DataFrame:
    """Across-patient summary per reference x family x outcome. Primary: mean over patients of mean_abs_over_seeds.
    Interval: shared patient-indexed bootstrap (T53); ineligible patients stay in the draws and are skipped inside each."""
    bs = _boot(fpt, boot)
    rows = []
    for (ref, fam, out), g in fpt.groupby(["reference", "family", "outcome"]):
        used = g[g.complete] if complete_only else g[g.n_seeds_observed > 0]
        r = bs.mean(used.set_index("case")["mean_abs_over_seeds"])
        rows.append({"reference": ref, "family": fam, "outcome": out, "n_patients_expected": n_patients_expected,
                     "n_patients_any_seed": int((g.n_seeds_observed > 0).sum()), "n_patients_all_seeds": int(g.complete.sum()),
                     "n_patients_used": len(used), "patients_excluded_incomplete": n_patients_expected - len(used),
                     **_desc(used["mean_abs_over_seeds"], "abs_error"),
                     **_boot_cols(r, "abs_error"),
                     **_desc(used["signed_mean"], "signed_bias"),
                     **_desc(used["abs_of_mean"], "abs_error_of_mean_prediction"),
                     "seed_sd_median": used["seed_sd"].median(), "seed_sd_mean": used["seed_sd"].mean(),
                     "cancellation_across_seeds_mean": used["cancellation_across_seeds"].mean()})
    return pd.DataFrame(rows)


def paired_family_differences(fpt: pd.DataFrame, pairs=FAMILY_PAIRS, boot: PatientBootstrap | None = None) -> pd.DataFrame:
    """Per-patient differences of the primary absolute error between two families, on the same patients for both.

    Only patients complete in both families enter (consistent pairing); the number dropped is reported.
    """
    bs = _boot(fpt, boot)
    rows = []
    for (ref, out), g in fpt.groupby(["reference", "outcome"]):
        val = g.pivot(index="case", columns="family", values="mean_abs_over_seeds")
        comp = g.pivot(index="case", columns="family", values="complete")
        for f1, f2 in pairs:
            if f1 not in val or f2 not in val:
                continue
            ok = comp[f1].fillna(False).astype(bool) & comp[f2].fillna(False).astype(bool)
            d = (val[f1] - val[f2])[ok]
            r = bs.paired_mean_difference(val[f1].where(ok), val[f2].where(ok))
            rows.append({"reference": ref, "outcome": out, "comparison": f"abs({f1}) - abs({f2})", "n_patients_paired": int(ok.sum()),
                         "patients_dropped_incomplete": int((~ok).sum()), "mean_paired_difference": d.mean(),
                         "median_paired_difference": d.median(), "ci95": ci_text(r), "ci_eff_n_min": r["eff_n_min"],
                         "ci_eff_n_median": r["eff_n_median"], "ci_undefined_draws": r["undefined_draws"],
                         "ci_note": r["interval_note"],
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


def model_family_seed(model: str) -> tuple[str, int]:
    """'mnms2_sax_1' -> ('M&Ms-2', 1)."""
    prefix, seed = model.rsplit("_sax_", 1)
    return {"acdc": "ACDC", "mnms": "M&Ms", "mnms2": "M&Ms-2"}[prefix], int(seed)


def patient_flag_votes(flags: pd.DataFrame, flag_cols: list[str], pids: list[str], families: list[str],
                       ventricles=("LV", "RV"), seeds=SEEDS, pair_status: pd.DataFrame | None = None) -> pd.DataFrame:
    """Patient-level flag (2-of-3 observed votes) on the full expected patient x family x ventricle grid (T12).

    v0.2 as first written grouped the observed flag rows, so a patient whose three checkpoints all failed, or a family with no
    rows at all, silently dropped out of the denominator. Now every expected cell is present: missing or failed seeds are
    missing votes (never positive or negative), and a cell with no observed seed is indeterminate. `pair_status` (from
    `account_pairs`) adds how many of the cell's seeds failed or are missing.
    """
    status = {}
    if pair_status is not None and not pair_status.empty:
        for r in pair_status.itertuples():
            status[(*model_family_seed(r.model), r.case)] = r.status
    idx = {}
    if not flags.empty:
        for r in flags.to_dict("records"):
            idx[(r["family"], int(r["seed"]), r["case"], r["ventricle"])] = r
    rows = []
    for fam in families:
        for ven in ventricles:
            for case in pids:
                cell = [idx.get((fam, s, case, ven)) for s in seeds]
                st = [status.get((fam, s, case), "observed" if cell[i] is not None else "missing") for i, s in enumerate(seeds)]
                row = {"family": fam, "ventricle": ven, "case": case,
                       "n_seeds_observed": sum(c is not None for c in cell),
                       "n_seeds_failed": st.count("failed"), "n_seeds_missing": st.count("missing")}
                for f in flag_cols:
                    row[f] = majority_vote([None if c is None else c.get(f) for c in cell], len(seeds))
                rows.append(row)
    return pd.DataFrame(rows)


def patient_flag_counts(flags: pd.DataFrame, flag_cols: list[str], pids: list[str] | None = None,
                        families: list[str] | None = None, ventricles=("LV", "RV"), seeds=SEEDS,
                        pair_status: pd.DataFrame | None = None) -> pd.DataFrame:
    """Per family x ventricle: patients positive / negative / indeterminate for each flag, over ALL expected patients (T12).

    pids / families default to those present in `flags` (only for backward compatibility; callers should pass the expected
    cohort and families so that absent ones count as indeterminate).
    """
    pids = sorted(flags.case.unique()) if pids is None else list(pids)
    families = sorted(flags.family.unique()) if families is None else list(families)
    votes = patient_flag_votes(flags, flag_cols, pids, families, ventricles, seeds, pair_status)
    rows = []
    for (fam, ven), g in votes.groupby(["family", "ventricle"], sort=False):
        for f in flag_cols:
            res = g[f].tolist()
            rows.append({"family": fam, "ventricle": ven, "flag": f, "n_patients": len(res),
                         "positive": sum(r is True for r in res), "negative": sum(r is False for r in res),
                         "indeterminate": sum(r is None for r in res),
                         "patients_no_observed_seed": int((g.n_seeds_observed == 0).sum()),
                         "patients_with_failed_seed": int((g.n_seeds_failed > 0).sum()),
                         "patients_with_missing_seed": int((g.n_seeds_missing > 0).sum())})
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


def _usable(fpt: pd.DataFrame) -> pd.DataFrame:
    return fpt[fpt.complete & fpt.mean_abs_over_seeds.apply(_finite)]


def complete_cohort(fpt: pd.DataFrame, outcome: str, families: list[str], refs: tuple[str, ...], pids: list[str]) -> list[str]:
    """Patients with a complete (all seeds) finite value for `outcome` in EVERY family under EVERY reference."""
    g = _usable(fpt[fpt.outcome == outcome])
    have = set(zip(g.reference, g.family, g.case))
    return [p for p in pids if all((r, f, p) in have for r in refs for f in families)]


def reference_sensitivity(fpt: pd.DataFrame, outcomes: list[str], a: str = "original", b: str = "refined_rv",
                          families: list[str] | None = None, pids: list[str] | None = None,
                          boot: PatientBootstrap | None = None) -> pd.DataFrame:
    """How much each family's primary absolute error, and the family ranking, change between two references (T05, T13).

    Primary analysis (`analysis` = complete_cohort): ONE patient set per outcome, complete in every family under both
    references, used for every mean, change and ranking, so no family or reference is compared on different patients. n and
    the number excluded are reported. No ranking is formed on an empty cohort (ranks and ranking_changed left empty).
    Secondary (`analysis` = available_case): each family x reference mean over its own complete patients; change over the
    patients that family has under both references. Shown only to make the effect of unequal patient sets visible.
    """
    families = sorted(fpt.family.unique()) if families is None else list(families)
    pids = sorted(fpt.case.unique()) if pids is None else list(pids)
    bs = boot if boot is not None else PatientBootstrap(pids)
    rows = []
    for out in outcomes:
        g = _usable(fpt[(fpt.outcome == out) & fpt.reference.isin([a, b])])
        piv = g.pivot_table(index=["family", "case"], columns="reference", values="mean_abs_over_seeds")
        for ref in (a, b):
            if ref not in piv:
                piv[ref] = np.nan
        # primary: one complete cohort
        coh = complete_cohort(fpt, out, families, (a, b), pids)
        base = {"outcome": out, "n_patients_expected": len(pids), "n_cohort": len(coh), "n_excluded": len(pids) - len(coh)}
        if coh:
            sub = piv[piv.index.get_level_values("case").isin(coh)]
            means = sub.groupby(level="family")[[a, b]].mean().reindex(families)
            ra, rb = means[a].rank(method="min"), means[b].rank(method="min")
            changed = bool((ra != rb).any())
        for fam in families:
            row = {"analysis": "complete_cohort", **base, "family": fam}
            if coh:
                dd = (sub.loc[fam][b] - sub.loc[fam][a]) if fam in sub.index.get_level_values("family") else pd.Series(dtype=float)
                r = bs.mean(dd)
                row.update({f"abs_error_{a}": means.loc[fam, a], f"abs_error_{b}": means.loc[fam, b],
                            "n_paired": len(dd), "mean_change": dd.mean(), "ci95": ci_text(r), "ci_eff_n_min": r["eff_n_min"],
                            "ci_undefined_draws": r["undefined_draws"], "ci_note": r["interval_note"],
                            f"rank_{a}": ra[fam], f"rank_{b}": rb[fam], "ranking_changed": changed})
            else:
                row.update({f"abs_error_{a}": np.nan, f"abs_error_{b}": np.nan, "n_paired": 0, "mean_change": np.nan,
                            "ci95": None, f"rank_{a}": None, f"rank_{b}": None, "ranking_changed": None,
                            "note": "no ranking: empty complete cohort"})
            rows.append(row)
        # secondary: available cases (unequal patient sets; never the basis of a ranking claim)
        means_av = piv.groupby(level="family")[[a, b]].mean().reindex(families)
        ra_av, rb_av = means_av[a].rank(method="min"), means_av[b].rank(method="min")
        for fam in families:
            fp = piv.loc[fam] if fam in piv.index.get_level_values("family") else pd.DataFrame(columns=[a, b])
            dd = (fp[b] - fp[a]).dropna()
            rows.append({"analysis": "available_case", "outcome": out, "n_patients_expected": len(pids), "family": fam,
                         f"n_{a}": int(fp[a].notna().sum()), f"n_{b}": int(fp[b].notna().sum()), "n_paired": len(dd),
                         f"abs_error_{a}": means_av.loc[fam, a], f"abs_error_{b}": means_av.loc[fam, b],
                         "mean_change": dd.mean() if len(dd) else np.nan,
                         f"rank_{a}": None if pd.isna(ra_av[fam]) else ra_av[fam], f"rank_{b}": None if pd.isna(rb_av[fam]) else rb_av[fam],
                         "note": "secondary; patient sets differ between families and references"})
    return pd.DataFrame(rows)
