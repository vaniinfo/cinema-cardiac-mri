"""Descriptive relations in the public benchmark (tasks T16-T18). Pure pandas/numpy; no I/O; no inference.

Patient is the unit. For every family, a patient's value is the mean over the three seeds (T01 convention) unless stated.
These are descriptive analyses on small samples; no test of significance is made and none should be read into them.

T16  overlap scores (whole-volume Dice, minimum basal slice Dice, HD95) against absolute EF / EDV / ESV errors, and the
     cross-tabulation of "EF within 5 points" against "poor basal contour" (minimum basal slice Dice < 0.70, and 0.60 / 0.80),
     both per patient by the two-of-three observed-vote rule, indeterminate outcomes included.
T17  (a) cancellation of signed slice volume errors within and between the basal, mid and apical regions at ED and ES;
     (b) cancellation between ED and ES in stroke volume, and proportional EDV/ESV errors that leave EF unchanged:
         EF_pred - EF_ref = (100 - EF_ref) * (1 - r_ES / r_ED), r = predicted / reference volume, so only the ratio r_ES / r_ED
         moves EF; the common scale sqrt(r_ED * r_ES) changes both volumes but not EF.
T18  within-family seed variability (SD of the three seeds' signed errors) against the absolute error.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from cinepipe.benchmark import ANALYSIS_DEFINITIONS as AD
from cinepipe.benchmark_summary import majority_vote

SEEDS = (0, 1, 2)
VENTRICLES = (("LV", "lv", "lv_cavity"), ("RV", "rv", "rv_cavity"))


def _f(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x)) and np.isfinite(x)


def spearman(x, y) -> tuple[float, int]:
    """Spearman rank correlation on pairs where both are finite (average ranks for ties). (nan, n) if n < 3 or constant."""
    d = pd.DataFrame({"x": x, "y": y}).astype(float).dropna()
    n = len(d)
    if n < 3 or d.x.nunique() < 2 or d.y.nunique() < 2:
        return np.nan, n
    return float(d.x.rank().corr(d.y.rank())), n


# ---------- per checkpoint x patient x ventricle table ----------

def checkpoint_table(fn: pd.DataFrame, seg: pd.DataFrame, reference: str = "original") -> pd.DataFrame:
    """Overlap metrics and model-grid volume / EF errors per checkpoint x patient x ventricle (one reference)."""
    fn = fn[fn.reference == reference]
    seg = seg[seg.reference == reference]
    rows = []
    for r in fn.to_dict("records"):
        sg = seg[(seg.model == r["model"]) & (seg.case == r["case"])]
        for V, v, st in VENTRICLES:
            s = sg[sg.structure == st].set_index("phase")
            row = {"model": r["model"], "family": r["family"], "seed": int(r["seed"]), "case": r["case"], "ventricle": V}
            for ph in ("ED", "ES"):
                for m in ("dice", "basal_min_slice_dice", "hd95_mm"):
                    row[f"{m}_{ph}"] = float(s.loc[ph, m]) if ph in s.index and _f(s.loc[ph, m]) else np.nan
            row["dice_mean"] = np.nanmean([row["dice_ED"], row["dice_ES"]]) if any(_f(row[f"dice_{p}"]) for p in ("ED", "ES")) else np.nan
            bm = [row[f"basal_min_slice_dice_{p}"] for p in ("ED", "ES") if _f(row[f"basal_min_slice_dice_{p}"])]
            row["basal_min_slice_dice_min"] = min(bm) if bm else np.nan
            hd = [row[f"hd95_mm_{p}"] for p in ("ED", "ES") if _f(row[f"hd95_mm_{p}"])]
            row["hd95_mm_max"] = max(hd) if hd else np.nan
            edv_r, esv_r, edv_p, esv_p = (r[f"{v}_edv_ref_ml"], r[f"{v}_esv_ref_ml"], r[f"{v}_edv_model_grid_ml"],
                                          r[f"{v}_esv_model_grid_ml"])
            ef_p, ef_r = r[f"{v}_ef_model_grid"], r[f"{v}_ef_ref"]
            row.update({"edv_err": edv_p - edv_r, "esv_err": esv_p - esv_r,
                        "ef_err": ef_p - ef_r if _f(ef_p) and _f(ef_r) else np.nan, "edv_ref": edv_r, "esv_ref": esv_r,
                        "ef_ref": ef_r})
            row["abs_edv_err"], row["abs_esv_err"], row["abs_ef_err"] = abs(row["edv_err"]), abs(row["esv_err"]), abs(row["ef_err"])
            rows.append(row)
    return pd.DataFrame(rows)


def patient_means(ct: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Mean over observed seeds per family x ventricle x patient (n_seeds reported)."""
    g = ct.groupby(["family", "ventricle", "case"])
    out = g[cols].mean()
    out.insert(0, "n_seeds", g.size())
    return out.reset_index()


# ---------- T16 ----------

T16_PAIRS = (  # (metric, error, phase-matching label)
    ("dice_mean", "abs_ef_err", "ED+ES"), ("basal_min_slice_dice_min", "abs_ef_err", "ED+ES"), ("hd95_mm_max", "abs_ef_err", "ED+ES"),
    ("dice_ED", "abs_edv_err", "ED"), ("basal_min_slice_dice_ED", "abs_edv_err", "ED"), ("hd95_mm_ED", "abs_edv_err", "ED"),
    ("dice_ES", "abs_esv_err", "ES"), ("basal_min_slice_dice_ES", "abs_esv_err", "ES"), ("hd95_mm_ES", "abs_esv_err", "ES"),
)


def metric_error_relations(pm: pd.DataFrame) -> pd.DataFrame:
    """Spearman rho between patient-level overlap metrics and absolute errors, per family x ventricle (descriptive)."""
    rows = []
    for (fam, ven), g in pm.groupby(["family", "ventricle"]):
        for m, e, ph in T16_PAIRS:
            rho, n = spearman(g[m], g[e])
            rows.append({"family": fam, "ventricle": ven, "metric": m, "error": e, "phases": ph, "n_patients": n,
                         "spearman_rho": rho, "metric_median": g[m].median(), "error_median": g[e].median()})
    return pd.DataFrame(rows)


def _state(v) -> str:
    return "positive" if v is True else "negative" if v is False else "indeterminate"


def ef_vs_poor_local_crosstab(flags: pd.DataFrame, pids: list[str], families: list[str], ventricles=("LV", "RV"),
                              seeds=SEEDS) -> pd.DataFrame:
    """Patients by EF-within-5-points state x poor-basal-contour state (each by 2-of-3 observed votes), every threshold.

    Every expected patient appears in every family x ventricle x threshold table (missing families -> indeterminate).
    """
    th_cols = [c for c in flags.columns if c.startswith("poor_local_")] if not flags.empty else [
        f"poor_local_{int(round(t * 100))}" for t in sorted([AD["poor_local_min_basal_slice_dice"], *AD["poor_local_sensitivity_thresholds"]])]
    idx = {(r["family"], int(r["seed"]), r["case"], r["ventricle"]): r for r in flags.to_dict("records")}
    rows = []
    for fam in families:
        for ven in ventricles:
            for th in th_cols:
                tab = {}
                for case in pids:
                    cell = [idx.get((fam, s, case, ven)) for s in seeds]
                    acc = majority_vote([None if c is None else c.get("accurate_ef") for c in cell], len(seeds))
                    poor = majority_vote([None if c is None else c.get(th) for c in cell], len(seeds))
                    k = (_state(acc), _state(poor))
                    tab[k] = tab.get(k, 0) + 1
                for a in ("positive", "negative", "indeterminate"):
                    for p in ("positive", "negative", "indeterminate"):
                        rows.append({"family": fam, "ventricle": ven, "poor_local_threshold": int(th.rsplit("_", 1)[1]) / 100,
                                     "ef_within_5pp": a, "poor_basal_contour": p, "n_patients": tab.get((a, p), 0)})
    return pd.DataFrame(rows)


# ---------- T21: joint versus separate majority votes ----------

def tri_and(a, b):
    """Three-valued AND (True / False / None = undefined): False if either is False; True if both True; else None."""
    if a is False or b is False:
        return False
    if a is True and b is True:
        return True
    return None


def joint_and_separate_votes(flags: pd.DataFrame, pids: list[str], families: list[str], ventricles=("LV", "RV"),
                             seeds=SEEDS, threshold_cols: list[str] | None = None) -> pd.DataFrame:
    """Per family x ventricle x threshold x patient: the "EF within 5 points AND poor basal contour" flag by two rules.

    joint (T21 primary):  per checkpoint, accurate_ef AND poor_local (three-valued), then 2-of-3 observed votes; the two
                          conditions must hold IN THE SAME CHECKPOINT.
    separate (T16 rule):  2-of-3 vote on accurate_ef, 2-of-3 vote on poor_local, then AND of the two patient-level results.
                          Two majorities of two among three checkpoints always share at least one checkpoint, but possibly
                          only one; the joint rule needs two, so it can be negative where this rule is positive, never the
                          reverse (T33 correction; exhaustive test in tests/test_t21_joint_votes.py).
    Missing seeds are missing votes for both rules (never positive or negative); undefined per-checkpoint values stay None.
    """
    if threshold_cols is None:
        threshold_cols = [f"poor_local_{int(round(t * 100))}" for t in
                          sorted([AD["poor_local_min_basal_slice_dice"], *AD["poor_local_sensitivity_thresholds"]])]
    idx = {(r["family"], int(r["seed"]), r["case"], r["ventricle"]): r for r in flags.to_dict("records")}
    rows = []
    for fam in families:
        for ven in ventricles:
            for th in threshold_cols:
                for case in pids:
                    cell = [idx.get((fam, s, case, ven)) for s in seeds]
                    acc = [None if c is None else c.get("accurate_ef") for c in cell]
                    poor = [None if c is None else c.get(th) for c in cell]
                    acc = [None if (isinstance(v, float) and math.isnan(v)) else v for v in acc]
                    poor = [None if (isinstance(v, float) and math.isnan(v)) else v for v in poor]
                    acc = [None if v is None else bool(v) for v in acc]
                    poor = [None if v is None else bool(v) for v in poor]
                    joint_ck = [tri_and(a, p) for a, p in zip(acc, poor)]
                    joint = majority_vote(joint_ck, len(seeds))
                    sep = tri_and(majority_vote(acc, len(seeds)), majority_vote(poor, len(seeds)))
                    rows.append({"family": fam, "ventricle": ven, "poor_local_threshold": int(th.rsplit("_", 1)[1]) / 100,
                                 "case": case, "n_seeds_observed": sum(c is not None for c in cell),
                                 "n_joint_votes_defined": sum(v is not None for v in joint_ck),
                                 "joint_positive_votes": sum(v is True for v in joint_ck),
                                 "joint_negative_votes": sum(v is False for v in joint_ck),
                                 "joint": _state(joint), "separate": _state(sep), "agree": _state(joint) == _state(sep)})
    return pd.DataFrame(rows)


def joint_vs_separate_summary(v: pd.DataFrame) -> pd.DataFrame:
    """Counts per family x ventricle x threshold: each rule's positive / negative / indeterminate patients, the 3 x 3
    cross-tabulation and the discrepancies. Denominator = every expected patient."""
    rows = []
    states = ("positive", "negative", "indeterminate")
    for (fam, ven, th), g in v.groupby(["family", "ventricle", "poor_local_threshold"], sort=False):
        row = {"family": fam, "ventricle": ven, "poor_local_threshold": th, "n_patients": len(g),
               "patients_with_missing_seed": int((g.n_seeds_observed < len(SEEDS)).sum()),
               "patients_with_undefined_joint_vote": int((g.n_joint_votes_defined < g.n_seeds_observed).sum())}
        for rule in ("joint", "separate"):
            for s in states:
                row[f"{rule}_{s}"] = int((g[rule] == s).sum())
        for a in states:
            for b in states:
                row[f"joint_{a[:3]}__separate_{b[:3]}"] = int(((g.joint == a) & (g.separate == b)).sum())
        row["discrepant_patients"] = int((~g.agree).sum())
        rows.append(row)
    return pd.DataFrame(rows)


# ---------- T17 ----------

def regional_cancellation(seg: pd.DataFrame, reference: str = "original") -> pd.DataFrame:
    """Per checkpoint x patient x cavity x phase: slice, within-region and between-region cancellation (scan grid, ml).

    abs_slice_sum - |total| = within_region + between_region, both >= 0:
      within_region  = sum|slice errors| - (|basal| + |mid| + |apical|)  (slices inside a region offsetting each other)
      between_region = (|basal| + |mid| + |apical|) - |total|            (whole regions offsetting each other)
    """
    s = seg[(seg.reference == reference) & seg.structure.isin(["lv_cavity", "rv_cavity"])].dropna(subset=["cancel_total_ml"])
    out = s[["model", "family", "seed", "case", "structure", "phase", "cancel_total_ml", "cancel_basal_ml", "cancel_mid_ml",
             "cancel_apical_ml", "cancel_abs_slice_sum_ml"]].copy()
    reg = out.cancel_basal_ml.abs() + out.cancel_mid_ml.abs() + out.cancel_apical_ml.abs()
    out["sum_abs_regions_ml"] = reg
    out["within_region_cancel_ml"] = out.cancel_abs_slice_sum_ml - reg
    out["between_region_cancel_ml"] = reg - out.cancel_total_ml.abs()
    out["slice_cancel_ml"] = out.cancel_abs_slice_sum_ml - out.cancel_total_ml.abs()
    out["slice_cancel_fraction"] = np.where(out.cancel_abs_slice_sum_ml > 0, out.slice_cancel_ml / out.cancel_abs_slice_sum_ml, np.nan)
    sgn = np.sign(out[["cancel_basal_ml", "cancel_mid_ml", "cancel_apical_ml"]])
    out["regions_opposite_sign"] = (sgn.max(axis=1) > 0) & (sgn.min(axis=1) < 0)
    return out


def regional_cancellation_summary(rc: pd.DataFrame) -> pd.DataFrame:
    cols = ["cancel_total_ml", "cancel_basal_ml", "cancel_mid_ml", "cancel_apical_ml", "cancel_abs_slice_sum_ml",
            "within_region_cancel_ml", "between_region_cancel_ml", "slice_cancel_ml", "slice_cancel_fraction"]
    pp = rc.groupby(["family", "structure", "phase", "case"]).agg(
        **{c: (c, "mean") for c in cols}, opposite_votes=("regions_opposite_sign", "sum"),
        n_seeds=("regions_opposite_sign", "size")).reset_index()
    rows = []
    for (fam, st, ph), g in pp.groupby(["family", "structure", "phase"]):
        row = {"family": fam, "structure": st, "phase": ph, "n_patients": len(g)}
        for c in cols:
            row[f"{c}_mean"], row[f"{c}_median"] = g[c].mean(), g[c].median()
        row["patients_regions_opposite_sign_2of3"] = int((g.opposite_votes >= 2).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def ed_es_decomposition(ct: pd.DataFrame) -> pd.DataFrame:
    """Per checkpoint x patient x ventricle (model grid): stroke-volume error, ED-ES cancellation, common and differential scale.

    sv_err = edv_err - esv_err; ed_es_cancel = |edv_err| + |esv_err| - |sv_err| (>0 only when both errors share a sign).
    common_scale_pct = 100 (sqrt(r_ED r_ES) - 1); differential_pct = 100 (r_ES / r_ED - 1);
    ef_err_from_ratio = -(100 - EF_ref) * differential_pct / 100 must equal ef_err (identity check, residual reported).
    """
    d = ct[["model", "family", "seed", "case", "ventricle", "edv_err", "esv_err", "ef_err", "edv_ref", "esv_ref", "ef_ref"]].copy()
    d["sv_err"] = d.edv_err - d.esv_err
    d["ed_es_cancel_ml"] = d.edv_err.abs() + d.esv_err.abs() - d.sv_err.abs()
    ok = (d.edv_ref > 0) & (d.esv_ref > 0) & ((d.edv_ref + d.edv_err) > 0) & ((d.esv_ref + d.esv_err) > 0)
    r_ed = np.where(ok, (d.edv_ref + d.edv_err) / d.edv_ref, np.nan)
    r_es = np.where(ok, (d.esv_ref + d.esv_err) / d.esv_ref, np.nan)
    d["rel_edv_err_pct"] = 100 * (r_ed - 1)
    d["rel_esv_err_pct"] = 100 * (r_es - 1)
    d["common_scale_pct"] = 100 * (np.sqrt(r_ed * r_es) - 1)
    d["differential_pct"] = 100 * (r_es / r_ed - 1)
    d["ef_err_identity_residual"] = d.ef_err - (-(100 - d.ef_ref) * d.differential_pct / 100)
    return d


def ed_es_summary(dec: pd.DataFrame) -> pd.DataFrame:
    """Per family x ventricle, on per-patient seed means. 'Proportional, EF preserved' = |common scale| >= 10 % (the
    large-volume-error fraction) while |EF error| <= 5 points."""
    cols = ["edv_err", "esv_err", "sv_err", "ef_err", "ed_es_cancel_ml", "rel_edv_err_pct", "rel_esv_err_pct", "common_scale_pct",
            "differential_pct"]
    pp = dec.groupby(["family", "ventricle", "case"])[cols].mean().reset_index()
    big, acc = 100 * AD["large_volume_error_fraction"], AD["accurate_ef_abs_pp"]
    rows = []
    for (fam, ven), g in pp.groupby(["family", "ventricle"]):
        row = {"family": fam, "ventricle": ven, "n_patients": len(g)}
        for c in cols:
            row[f"{c}_median"] = g[c].median()
            row[f"abs_{c}_median"] = g[c].abs().median()
        row["patients_same_sign_edv_esv_err"] = int((np.sign(g.edv_err) == np.sign(g.esv_err)).sum())
        row["patients_abs_sv_err_lt_abs_edv_err"] = int((g.sv_err.abs() < g.edv_err.abs()).sum())
        row["patients_common_scale_ge_10pct"] = int((g.common_scale_pct.abs() >= big).sum())
        row["patients_proportional_ef_preserved"] = int(((g.common_scale_pct.abs() >= big) & (g.ef_err.abs() <= acc)).sum())
        row["patients_large_rel_volume_error_ef_within_5"] = int(
            (((g.rel_edv_err_pct.abs() >= big) | (g.rel_esv_err_pct.abs() >= big)) & (g.ef_err.abs() <= acc)).sum())
        row["max_abs_identity_residual"] = dec[(dec.family == fam) & (dec.ventricle == ven)].ef_err_identity_residual.abs().max()
        rows.append(row)
    return pd.DataFrame(rows)


# ---------- T18 ----------

T18_OUTCOMES = {"LV": ["err_lv_edv_model_grid", "err_lv_esv_model_grid", "err_lv_ef_model_grid", "err_lv_mass_model_grid"],
                "RV": ["err_rv_edv_model_grid", "err_rv_esv_model_grid", "err_rv_ef_model_grid"]}


def seed_variability_vs_error(fpt: pd.DataFrame, reference: str = "original") -> pd.DataFrame:
    """Per family x ventricle x outcome (complete patients): seed SD against absolute error (descriptive)."""
    rows = []
    for ven, outs in T18_OUTCOMES.items():
        for out in outs:
            for fam, g in fpt[(fpt.reference == reference) & (fpt.outcome == out) & fpt.complete].groupby("family"):
                rho, n = spearman(g.seed_sd, g.mean_abs_over_seeds)
                rows.append({"family": fam, "ventricle": ven, "outcome": out, "n_patients": len(g),
                             "seed_sd_median": g.seed_sd.median(), "abs_error_median": g.mean_abs_over_seeds.median(),
                             "abs_error_of_mean_prediction_median": g.abs_of_mean.median(),
                             "ratio_median_sd_to_median_abs_error": g.seed_sd.median() / g.mean_abs_over_seeds.median()
                             if g.mean_abs_over_seeds.median() > 0 else np.nan,
                             "spearman_sd_vs_abs_error": rho, "n_spearman": n,
                             "patients_sd_gt_abs_error_of_mean": int((g.seed_sd > g.abs_of_mean).sum()),
                             "patients_sd_ge_half_abs_error": int((g.seed_sd >= 0.5 * g.mean_abs_over_seeds).sum())})
    return pd.DataFrame(rows)
