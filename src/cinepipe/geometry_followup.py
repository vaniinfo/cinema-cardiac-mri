"""Follow-up analyses of the T10 geometry pilot on SAVED outputs (tasks T23-T26). Pure pandas/numpy; no I/O; no inference.

Change = condition value - baseline value for the same checkpoint and patient, both from the same T10 run, measured on the
model grid against the native original ACDC masks. Patient is the unit of analysis.

Aggregation (defined before looking at the T23 numbers; thresholds are exploratory):
  crop factor          four conditions (shift_x+10, shift_x-10, shift_y+10, shift_y-10). Per checkpoint x patient x outcome the
                       crop change is the WORST direction, max over the four of |change| (the direction is kept). Directions are
                       not averaged, because a 10 mm shift in any direction is an equally plausible crop.
  interpolation factor one condition (interp_nearest); per checkpoint |change|.
  seeds                per family x patient: primary value = mean over the observed seeds of the per-checkpoint |change| (T01
                       convention). Recurrence = number of seeds (of 3) in which the per-checkpoint |change| exceeds a threshold;
                       "2 of 3" needs two OBSERVED seeds above it (missing seeds never count).
  exceeding            strictly greater than the threshold. EF 5 and 10 points; volumes 10, 20 and 30 ml; LV mass 10, 20, 30 g.
  unique patients      a patient counts once whatever the number of directions or seeds above the threshold.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

SEEDS = (0, 1, 2)
OUTCOMES = {  # outcome -> (prediction column, reference column, ventricle, unit)
    "lv_edv": ("lv_edv_model_grid_ml", "lv_edv_ref_ml", "LV", "ml"),
    "lv_esv": ("lv_esv_model_grid_ml", "lv_esv_ref_ml", "LV", "ml"),
    "lv_ef": ("lv_ef_model_grid", "lv_ef_ref", "LV", "pp"),
    "rv_edv": ("rv_edv_model_grid_ml", "rv_edv_ref_ml", "RV", "ml"),
    "rv_esv": ("rv_esv_model_grid_ml", "rv_esv_ref_ml", "RV", "ml"),
    "rv_ef": ("rv_ef_model_grid", "rv_ef_ref", "RV", "pp"),
    "lv_mass": ("lv_mass_model_grid_g", "lv_mass_ref_g", "LV", "g"),
}
THRESHOLDS = {"pp": (5.0, 10.0), "ml": (10.0, 20.0, 30.0), "g": (10.0, 20.0, 30.0)}
FACTORS = {"crop": ("shift_x+10", "shift_x-10", "shift_y+10", "shift_y-10"), "interpolation": ("interp_nearest",)}
KEYS = ["model", "family", "seed", "case"]


def _f(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x)) and np.isfinite(x)


# ---------- T23 ----------

def condition_changes(fn: pd.DataFrame, outcomes=None) -> pd.DataFrame:
    """Long table: one row per checkpoint x patient x non-baseline condition x outcome (native reference only)."""
    outcomes = OUTCOMES if outcomes is None else outcomes
    fn = fn[fn.scored_against == "native_reference"] if "scored_against" in fn else fn
    base = fn[fn.condition == "baseline"].set_index(KEYS)
    rows = []
    for r in fn[fn.condition != "baseline"].to_dict("records"):
        k = tuple(r[c] for c in KEYS)
        if k not in base.index:
            continue
        b = base.loc[k]
        for out, (col, ref, ven, unit) in outcomes.items():
            v, bv, rv = r[col], b[col], r[ref]
            ch = v - bv if _f(v) and _f(bv) else np.nan
            rows.append({**{c: r[c] for c in KEYS}, "condition": r["condition"], "outcome": out, "ventricle": ven, "unit": unit,
                         "baseline": bv, "value": v, "reference": rv, "change": ch, "abs_change": abs(ch),
                         "abs_err_baseline": abs(bv - rv) if _f(bv) and _f(rv) else np.nan,
                         "abs_err_condition": abs(v - rv) if _f(v) and _f(rv) else np.nan})
    return pd.DataFrame(rows)


def checkpoint_factor_changes(ch: pd.DataFrame, factors=FACTORS) -> pd.DataFrame:
    """Per checkpoint x patient x factor x outcome: worst-direction |change| (crop) or |change| (interpolation)."""
    rows = []
    for fac, conds in factors.items():
        sub = ch[ch.condition.isin(conds)]
        for k, g in sub.groupby(KEYS + ["outcome", "ventricle", "unit"]):
            g = g.dropna(subset=["abs_change"])
            row = dict(zip(KEYS + ["outcome", "ventricle", "unit"], k))
            row.update({"factor": fac, "n_conditions_expected": len(conds), "n_conditions_observed": len(g)})
            if len(g):
                w = g.loc[g.abs_change.idxmax()]
                row.update({"worst_abs_change": float(w.abs_change), "worst_signed_change": float(w.change),
                            "worst_condition": w.condition, "mean_abs_change_over_conditions": float(g.abs_change.mean())})
            else:
                row.update({"worst_abs_change": np.nan, "worst_signed_change": np.nan, "worst_condition": None,
                            "mean_abs_change_over_conditions": np.nan})
            rows.append(row)
    return pd.DataFrame(rows)


def patient_factor_values(cf: pd.DataFrame, pids: list[str], families: list[str], seeds=SEEDS) -> pd.DataFrame:
    """Per family x patient x factor x outcome on the full expected grid: seed mean of |change| and per-threshold recurrence."""
    idx = {(r["family"], int(r["seed"]), r["case"], r["factor"], r["outcome"]): r for r in cf.to_dict("records")}
    meta = cf.drop_duplicates("outcome").set_index("outcome")[["ventricle", "unit"]]
    rows = []
    for fac in cf.factor.unique():
        for out in meta.index:
            ven, unit = meta.loc[out, "ventricle"], meta.loc[out, "unit"]
            for fam in families:
                for case in pids:
                    vals = [idx.get((fam, s, case, fac, out), {}).get("worst_abs_change", np.nan) for s in seeds]
                    obs = [v for v in vals if _f(v)]
                    sgn = [idx.get((fam, s, case, fac, out), {}).get("worst_signed_change", np.nan) for s in seeds]
                    row = {"family": fam, "case": case, "factor": fac, "outcome": out, "ventricle": ven, "unit": unit,
                           "n_seeds_observed": len(obs), "seed_mean_abs_change": float(np.mean(obs)) if obs else np.nan,
                           "max_over_seeds_abs_change": float(max(obs)) if obs else np.nan,
                           "seed_mean_signed_change": float(np.nanmean(sgn)) if any(_f(v) for v in sgn) else np.nan}
                    for t in THRESHOLDS[unit]:
                        row[f"seeds_gt_{t:g}"] = sum(v > t for v in obs)
                    rows.append(row)
    return pd.DataFrame(rows)


def change_distribution(pv: pd.DataFrame, n_seeds: int = len(SEEDS)) -> pd.DataFrame:
    """Across patients per family x ventricle x factor x outcome: median, IQR, maximum and patients above each threshold."""
    rows = []
    need = n_seeds // 2 + 1
    for (fac, out, fam), g in pv.groupby(["factor", "outcome", "family"], sort=False):
        unit, ven = g.unit.iloc[0], g.ventricle.iloc[0]
        x = g.seed_mean_abs_change.dropna()
        row = {"factor": fac, "outcome": out, "ventricle": ven, "unit": unit, "family": fam, "n_patients_expected": len(g),
               "n_patients_with_value": len(x), "patients_with_missing_seed": int((g.n_seeds_observed < n_seeds).sum()),
               "median": x.median(), "q1": x.quantile(0.25), "q3": x.quantile(0.75), "max_patient": x.max(),
               "max_single_checkpoint": g.max_over_seeds_abs_change.max(),
               "median_seed_mean_signed_change": g.seed_mean_signed_change.median()}
        for t in THRESHOLDS[unit]:
            c = f"seeds_gt_{t:g}"
            row[f"patients_seed_mean_gt_{t:g}"] = int((g.seed_mean_abs_change > t).sum())
            row[f"patients_any_seed_gt_{t:g}"] = int((g[c] >= 1).sum())
            row[f"patients_2of3_seeds_gt_{t:g}"] = int((g[c] >= need).sum())
            row[f"patients_3of3_seeds_gt_{t:g}"] = int((g[c] >= n_seeds).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def unique_patients_any_family(pv: pd.DataFrame, n_seeds: int = len(SEEDS)) -> pd.DataFrame:
    """Per factor x outcome x threshold: distinct patients above the threshold in ANY family (each patient counted once)."""
    need = n_seeds // 2 + 1
    rows = []
    for (fac, out), g in pv.groupby(["factor", "outcome"], sort=False):
        unit = g.unit.iloc[0]
        for t in THRESHOLDS[unit]:
            c = f"seeds_gt_{t:g}"
            rows.append({"factor": fac, "outcome": out, "unit": unit, "threshold": t, "n_patients_expected": g.case.nunique(),
                         "patients_seed_mean_gt": g[g.seed_mean_abs_change > t].case.nunique(),
                         "patients_any_seed_gt": g[g[c] >= 1].case.nunique(),
                         "patients_2of3_seeds_gt": g[g[c] >= need].case.nunique(),
                         "patients_3of3_seeds_gt": g[g[c] >= n_seeds].case.nunique(),
                         "families_with_2of3": int(g[g[c] >= need].family.nunique())})
    return pd.DataFrame(rows)


def per_condition_distribution(ch: pd.DataFrame) -> pd.DataFrame:
    """Secondary: each crop direction / interpolation separately (seed mean of |change| per patient, then across patients)."""
    pp = ch.groupby(["condition", "outcome", "ventricle", "unit", "family", "case"]).agg(
        seed_mean_abs_change=("abs_change", "mean"), seed_mean_signed_change=("change", "mean"),
        n_seeds=("abs_change", "count")).reset_index()
    return pp.groupby(["condition", "outcome", "ventricle", "unit", "family"]).agg(
        n_patients=("case", "size"), median=("seed_mean_abs_change", "median"),
        q1=("seed_mean_abs_change", lambda s: s.quantile(0.25)), q3=("seed_mean_abs_change", lambda s: s.quantile(0.75)),
        max_patient=("seed_mean_abs_change", "max"), median_signed=("seed_mean_signed_change", "median")).reset_index()


# ---------- T24 ----------

def largest_events(ch: pd.DataFrame, k: int = 10, conditions=None) -> pd.DataFrame:
    """The k largest checkpoint-level |changes| for volumes (ml, both ventricles) and for EF (points), crop + interpolation."""
    conditions = [c for f in FACTORS.values() for c in f] if conditions is None else conditions
    s = ch[ch.condition.isin(conditions)].dropna(subset=["abs_change"])
    vol = s[s.outcome.isin(["lv_edv", "lv_esv", "rv_edv", "rv_esv"])].nlargest(k, "abs_change").assign(event_set="volume_ml")
    ef = s[s.outcome.isin(["lv_ef", "rv_ef"])].nlargest(k, "abs_change").assign(event_set="ef_pp")
    out = pd.concat([vol, ef], ignore_index=True)
    out["agreement_with_reference"] = np.where(out.abs_err_condition < out.abs_err_baseline, "improves",
                                               np.where(out.abs_err_condition > out.abs_err_baseline, "worsens", "unchanged"))
    return out


def per_slice_change(base_xyz: np.ndarray, cond_xyz: np.ndarray, label: int, voxel_ml: float) -> dict:
    """Model-grid per-slice volume of one label at one frame, baseline vs condition (same slice positions through-plane)."""
    vb = (base_xyz == label).sum(axis=(0, 1)) * voxel_ml
    vc = (cond_xyz == label).sum(axis=(0, 1)) * voxel_ml
    d = vc - vb
    k = int(np.argmax(np.abs(d)))
    tot = float(np.abs(d).sum())
    lab_b = np.flatnonzero(vb > 0)
    lab_c = np.flatnonzero(vc > 0)
    return {"slice_largest_change": k, "largest_slice_change_ml": float(d[k]),
            "fraction_of_abs_change_in_largest_slice": float(abs(d[k]) / tot) if tot > 0 else np.nan,
            "slices_changed": int((np.abs(d) > 0).sum()), "baseline_labelled_slices": len(lab_b),
            "condition_labelled_slices": len(lab_c),
            "largest_change_at_end_slice": bool(len(lab_b) and k in (lab_b.min(), lab_b.max())) or bool(
                len(lab_c) and k in (lab_c.min(), lab_c.max())),
            "slices_added_or_removed": int(((vb > 0) != (vc > 0)).sum())}


def dominant_phase(edv_change: float, esv_change: float, edv: float, esv: float) -> str:
    """Phase with the larger RELATIVE volume change (EF depends on the ratio ESV / EDV)."""
    if not (_f(edv_change) and _f(esv_change) and edv and esv):
        return "undetermined"
    return "ED" if abs(edv_change / edv) >= abs(esv_change / esv) else "ES"


# ---------- T25 ----------

def spearman(x, y) -> tuple[float, int]:
    d = pd.DataFrame({"x": x, "y": y}).astype(float).dropna()
    n = len(d)
    if n < 3 or d.x.nunique() < 2 or d.y.nunique() < 2:
        return np.nan, n
    return float(d.x.rank().corr(d.y.rank())), n


def instability_relations(inst: pd.DataFrame, pred: pd.DataFrame, inst_cols: list[str], pred_cols: list[str]) -> pd.DataFrame:
    """Spearman rho per family x ventricle between patient-level instability and baseline predictors (descriptive)."""
    m = inst.merge(pred, on=["family", "ventricle", "case"], how="outer")
    rows = []
    for (fam, ven), g in m.groupby(["family", "ventricle"]):
        for ic in inst_cols:
            for pc in pred_cols:
                rho, n = spearman(g[ic], g[pc])
                rows.append({"family": fam, "ventricle": ven, "instability": ic, "predictor": pc, "n_patients": n,
                             "spearman_rho": rho, "instability_median": g[ic].median(), "predictor_median": g[pc].median()})
    return pd.DataFrame(rows)
