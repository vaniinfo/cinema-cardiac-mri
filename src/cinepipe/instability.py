"""T36: reference-independent instability measures (docs/instability_measures_spec_T36.md). Pure functions, no I/O.

Measures are built ONLY from predicted label maps and the volumes computed from them. `assert_reference_free` refuses any
input column that carries reference (expert) information, and the tests check that changing reference values cannot change a
measure. Seeds are aggregated to the patient (mean over seeds, defined with at least two of three seeds).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

LV_LABEL, RV_LABEL = 3, 1
SHIFTS = ("shift_x+10", "shift_x-10", "shift_y+10", "shift_y-10")
INTERP = "interp_nearest"
SEEDS = (0, 1, 2)
FORBIDDEN_SUBSTRINGS = ("_ref", "ref_", "reference", "dice", "error", "err_", "group")


def assert_reference_free(df: pd.DataFrame) -> None:
    bad = [c for c in df.columns if any(s in c.lower() for s in FORBIDDEN_SUBSTRINGS)]
    if bad:
        raise ValueError(f"reference information not allowed in instability inputs: {bad}")


PREDICTION_COLUMNS = ("model", "family", "seed", "case", "condition", "ed_frame", "es_frame",
                      "lv_edv", "lv_esv", "lv_ef", "rv_edv", "rv_esv", "rv_ef")


def measure_inputs(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only prediction-derived columns (explicit allow-list); everything else, including any reference column, is
    dropped before a measure is built."""
    out = df[[c for c in PREDICTION_COLUMNS if c in df.columns]].copy()
    assert_reference_free(out)
    return out


def frame_volumes_ml(lab_xyzt: np.ndarray, voxel_ml: float) -> tuple[np.ndarray, np.ndarray]:
    """Per-frame LV and RV cavity volumes (ml) of a predicted label map on its own grid."""
    flat = lab_xyzt.reshape(-1, lab_xyzt.shape[-1])
    return (flat == LV_LABEL).sum(0) * voxel_ml, (flat == RV_LABEL).sum(0) * voxel_ml


def _ef(edv: float, esv: float) -> float | None:
    return None if not edv or edv <= 0 else 100.0 * (edv - esv) / edv


def auto_phase_function(lv: np.ndarray, rv: np.ndarray) -> dict:
    """ED = frame of largest predicted LV cavity volume, ES = frame of smallest (first occurrence); RV at the same frames.
    Undefined (None) when no frame has an LV cavity."""
    lv, rv = np.asarray(lv, float), np.asarray(rv, float)
    if lv.size == 0 or lv.max() <= 0:
        return {"ed_frame": None, "es_frame": None, "lv_edv": None, "lv_esv": None, "lv_ef": None,
                "rv_edv": None, "rv_esv": None, "rv_ef": None}
    ed, es = int(np.argmax(lv)), int(np.argmin(lv))
    return {"ed_frame": ed, "es_frame": es, "lv_edv": lv[ed], "lv_esv": lv[es], "lv_ef": _ef(lv[ed], lv[es]),
            "rv_edv": rv[ed], "rv_esv": rv[es], "rv_ef": _ef(rv[ed], rv[es])}


def _num(x) -> float | None:
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def checkpoint_measures(fn: pd.DataFrame, ef_col: str = "{v}_ef", edv_col: str = "{v}_edv") -> pd.DataFrame:
    """S1 / S2 / S3 per checkpoint x patient x ventricle from per-condition predicted function values.

    fn: one row per model x case x condition with columns model, family, seed, case, condition, lv_ef, lv_edv, rv_ef, rv_edv
    (and optionally ed_frame, es_frame). Missing conditions or undefined values give undefined measures, never zero."""
    assert_reference_free(fn)
    idx = {(r["model"], r["case"], r["condition"]): r for r in fn.to_dict("records")}
    rows = []
    for (model, case), g in fn.groupby(["model", "case"], sort=True):
        fam, seed = g.family.iloc[0], int(g.seed.iloc[0])
        base = idx.get((model, case, "baseline"))
        for v in ("lv", "rv"):
            ec, vc = ef_col.format(v=v), edv_col.format(v=v)
            row = {"model": model, "family": fam, "seed": seed, "case": case, "ventricle": v.upper()}
            b_ef = _num(base.get(ec)) if base else None
            b_edv = _num(base.get(vc)) if base else None
            d_ef, d_edv, n_shift_def, phase_changed = [], [], 0, 0
            for s in SHIFTS:
                r = idx.get((model, case, s))
                ef_s = _num(r.get(ec)) if r else None
                edv_s = _num(r.get(vc)) if r else None
                if ef_s is not None and b_ef is not None:
                    d_ef.append(abs(ef_s - b_ef))
                    n_shift_def += 1
                if edv_s is not None and b_edv is not None:
                    d_edv.append(abs(edv_s - b_edv))
                if r and base and "ed_frame" in r and (r.get("ed_frame") != base.get("ed_frame")
                                                       or r.get("es_frame") != base.get("es_frame")):
                    phase_changed += 1
            # all four shifts must be defined; a partial maximum would understate instability
            row["S1_crop_ef"] = max(d_ef) if len(d_ef) == len(SHIFTS) else None
            row["S2_crop_edv"] = max(d_edv) if len(d_edv) == len(SHIFTS) else None
            r = idx.get((model, case, INTERP))
            ef_i = _num(r.get(ec)) if r else None
            row["S3_interp_ef"] = abs(ef_i - b_ef) if (ef_i is not None and b_ef is not None) else None
            row["baseline_ef"] = b_ef
            row["shifts_defined"] = n_shift_def
            row["shifts_with_phase_change"] = phase_changed
            rows.append(row)
    return pd.DataFrame(rows)


def seed_mean(ck: pd.DataFrame, cols: list[str], min_seeds: int = 2) -> pd.DataFrame:
    """Per family x case x ventricle: mean over seeds of each column, defined only with >= min_seeds defined seeds."""
    rows = []
    for (fam, case, ven), g in ck.groupby(["family", "case", "ventricle"], sort=True):
        row = {"family": fam, "case": case, "ventricle": ven, "n_seeds_observed": len(g)}
        for c in cols:
            vals = [x for x in g[c].tolist() if x is not None and not (isinstance(x, float) and math.isnan(x))]
            row[c] = float(np.mean(vals)) if len(vals) >= min_seeds else None
            row[f"{c}_n_defined"] = len(vals)
        rows.append(row)
    return pd.DataFrame(rows)


def seed_sd(ck: pd.DataFrame, min_seeds: int = 2) -> pd.DataFrame:
    """S4: SD (ddof=1) of baseline EF across a family's seeds, per family x case x ventricle."""
    rows = []
    for (fam, case, ven), g in ck.groupby(["family", "case", "ventricle"], sort=True):
        vals = [x for x in g["baseline_ef"].tolist() if x is not None and not (isinstance(x, float) and math.isnan(x))]
        rows.append({"family": fam, "case": case, "ventricle": ven,
                     "S4_seed_sd_ef": float(np.std(vals, ddof=1)) if len(vals) >= min_seeds else None})
    return pd.DataFrame(rows)


def family_range(ck: pd.DataFrame, families=("ACDC", "M&Ms", "M&Ms-2"), min_seeds: int = 2) -> pd.DataFrame:
    """S5: range of the three family means of baseline EF per case x ventricle; undefined unless every family is defined."""
    fm = seed_mean(ck, ["baseline_ef"], min_seeds)
    rows = []
    for (case, ven), g in fm.groupby(["case", "ventricle"], sort=True):
        vals = {r.family: r.baseline_ef for r in g.itertuples()}
        ok = all(vals.get(f) is not None and not (isinstance(vals.get(f), float) and math.isnan(vals.get(f))) for f in families)
        rows.append({"case": case, "ventricle": ven,
                     "S5_family_range_ef": float(max(vals[f] for f in families) - min(vals[f] for f in families)) if ok else None})
    return pd.DataFrame(rows)


def top_k_overlap(measure: pd.Series, error: pd.Series, k: int = 3) -> int | None:
    """How many of the k patients with the largest measure are among the k with the largest error (ties: stable order)."""
    d = pd.DataFrame({"m": measure, "e": error}).dropna()
    if len(d) < 2 * k:
        return None
    top_m = set(d.sort_values("m", ascending=False, kind="mergesort").index[:k])
    top_e = set(d.sort_values("e", ascending=False, kind="mergesort").index[:k])
    return len(top_m & top_e)
