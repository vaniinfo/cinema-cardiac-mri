"""Metrics for the public-data benchmark (Phases E, F, H; protocol docs/protocol_public_benchmark.md). Pure functions, no I/O.

Conventions: arrays are (x, y, z) label maps on one grid; spacing in mm; volumes in ml. Labels 1 RV cavity, 2 LV myocardium,
3 LV cavity. Patient is the unit of analysis; nothing here pools slices or phases as independent observations.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

RV, MYO, LV = 1, 2, 3
MYO_DENSITY_G_PER_ML = 1.05

# Analysis definitions fixed by the protocol (section 5; introduced in v0.2, current draft in docs/protocol_public_benchmark.md). Part of the benchmark lock (cinepipe.benchmark_lock).
ANALYSIS_DEFINITIONS = {
    "basal_apical_region_depth_mm": 20.0,
    "overlap_rule": "slices in both 20 mm slabs belong to the basal region",
    "accurate_ef_abs_pp": 5.0,
    "large_volume_error_fraction": 0.10,
    "poor_local_min_basal_slice_dice": 0.70,
    "poor_local_sensitivity_thresholds": [0.60, 0.80],
    "slice_dice_empty_rule": "both empty: undefined, not scored; one empty: 0",
    "high_dice_whole_volume": 0.90,
    "family_agreement_ef_range_pp": 3.0,
    "high_reference_error_pp": 5.0,
    "composite_flag_rule": ("accurate EF AND poor local contour in the SAME checkpoint (three-valued), then the patient flag "
                            "rule (primary, T21/T31); separate majorities then AND = sensitivity"),
    "patient_flag_rule": "positive with >= 2 observed positive seed votes of 3; negative with >= 2 observed negative; else indeterminate",
    "family_abs_error_per_patient": "mean over seeds of |error|",
    "bootstrap": {"resamples": 10000, "seed": 0, "interval": "percentile 95%",
                  # T53: one patient-indexed draw matrix over the expected patient list (sorted IDs) shared by every interval;
                  # eligibility applied inside each draw; interval withheld if < 5 eligible patients or > 1% undefined draws
                  "plan": "patient-indexed, shared draws, eligibility within draws (cinepipe.paired_bootstrap)",
                  "min_eligible_patients": 5, "max_undefined_draw_fraction": 0.01},
    "myocardial_density_g_per_ml": MYO_DENSITY_G_PER_ML,
}


def dice(a: np.ndarray, b: np.ndarray) -> float | None:
    s = int(a.sum()) + int(b.sum())
    return None if s == 0 else float(2.0 * (a & b).sum() / s)


def _surface(mask: np.ndarray) -> np.ndarray:
    return mask & ~ndimage.binary_erosion(mask)


def surface_errors_mm(a: np.ndarray, b: np.ndarray, spacing) -> tuple[float | None, float | None]:
    """Symmetric mean surface distance and 95th-percentile Hausdorff distance (3D, physical mm).

    Same definition as scripts/public_reference_pilot.py so results stay comparable. None if either mask is empty.
    """
    if not a.any() or not b.any():
        return None, None
    sa, sb = _surface(a), _surface(b)
    da = ndimage.distance_transform_edt(~sa, sampling=spacing)
    db = ndimage.distance_transform_edt(~sb, sampling=spacing)
    d_ab, d_ba = db[sa], da[sb]
    return (float((d_ab.sum() + d_ba.sum()) / (len(d_ab) + len(d_ba))),
            float(max(np.percentile(d_ab, 95), np.percentile(d_ba, 95))))


def volume_ml(mask: np.ndarray, spacing) -> float:
    return float(mask.sum() * np.prod(spacing) / 1000.0)


def ef(edv: float, esv: float) -> float | None:
    return None if edv <= 0 else 100.0 * (edv - esv) / edv


def base_is_low_index(ref_lv_ed: np.ndarray) -> bool:
    """Base end of the stack from the reference LV cavity at ED: the end slice with the larger area (pilot convention)."""
    a = ref_lv_ed.sum(axis=(0, 1))
    zs = np.flatnonzero(a)
    if len(zs) == 0:
        raise ValueError("reference LV cavity empty at ED")
    return bool(a[zs[0]] >= a[zs[-1]])


def basal_distance_mm(z: np.ndarray | int, base_low: bool, nz: int, dz: float) -> np.ndarray:
    """Distance of slice z from the basal end of the stack (0 at the basal-most stored slice), mm, increasing towards apex."""
    z = np.asarray(z, float)
    return (z if base_low else (nz - 1 - z)) * dz


def most_basal_slice(mask: np.ndarray, base_low: bool) -> int | None:
    zs = np.flatnonzero(mask.any(axis=(0, 1)))
    if len(zs) == 0:
        return None
    return int(zs[0] if base_low else zs[-1])


def basal_slab(refs: list[np.ndarray], pred: np.ndarray, base_low: bool, dz: float, depth_mm: float = 20.0) -> np.ndarray:
    """Slices of the pre-specified basal RV region (boolean over z).

    Region = every slice whose centre lies less than `depth_mm` towards the apex from the most basal slice holding RV in ANY
    reference (union of reference sets, so both references are scored on the same slices), plus every slice beyond that base
    holding predicted RV (extra basal prediction is counted, never ignored).
    """
    nz = pred.shape[2]
    union = np.zeros_like(pred, dtype=bool)
    for r in refs:
        union |= r
    b = most_basal_slice(union, base_low)
    sel = np.zeros(nz, bool)
    if b is None:
        return sel
    d = basal_distance_mm(np.arange(nz), base_low, nz, dz) - basal_distance_mm(b, base_low, nz, dz)
    sel |= (d >= 0) & (d < depth_mm)
    beyond = d < 0
    sel |= beyond & pred.any(axis=(0, 1))
    return sel


def slab_dice(a: np.ndarray, b: np.ndarray, sel_z: np.ndarray) -> float | None:
    return dice(a[:, :, sel_z], b[:, :, sel_z])


def per_slice_volumes_ml(mask: np.ndarray, spacing) -> np.ndarray:
    return mask.sum(axis=(0, 1)) * float(np.prod(spacing)) / 1000.0


def exclusive_regions(sel_basal: np.ndarray, sel_apical: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Make basal, apical and mid slice sets mutually exclusive (protocol v0.2, section 5).

    On short stacks the 20 mm basal and apical regions can share slices. Rule: the basal region keeps its slices (it is the
    pre-specified primary region); the apical region is the apical slab minus any basal slice; mid is every remaining slice.
    Returns (basal, apical, mid, number of slices that were in both slabs). The three sets partition the stack.
    """
    b = np.asarray(sel_basal, bool)
    a_raw = np.asarray(sel_apical, bool)
    if b.shape != a_raw.shape:
        raise ValueError("basal and apical selections differ in length")
    a = a_raw & ~b
    return b, a, ~(b | a), int((b & a_raw).sum())


def cancellation(per_slice_pred: np.ndarray, per_slice_ref: np.ndarray, sel_basal: np.ndarray, sel_apical: np.ndarray) -> dict:
    """Signed volume error split into mutually exclusive basal, apical and mid slices, plus the sum of absolute slice errors.

    total = basal + mid + apical exactly (regions from `exclusive_regions`); abs_slice_sum >= |total|; their gap measures how
    much slice errors cancel. `overlap_slices` counts slices that both slabs claimed (assigned to basal).
    """
    e = np.asarray(per_slice_pred, float) - np.asarray(per_slice_ref, float)
    b, a, mid, overlap = exclusive_regions(sel_basal, sel_apical)
    return {"total_ml": float(e.sum()), "basal_ml": float(e[b].sum()), "apical_ml": float(e[a].sum()),
            "mid_ml": float(e[mid].sum()), "abs_slice_sum_ml": float(np.abs(e).sum()),
            "n_basal_slices": int(b.sum()), "n_apical_slices": int(a.sum()), "n_mid_slices": int(mid.sum()),
            "overlap_slices": overlap}


def slice_dice_profile(a: np.ndarray, b: np.ndarray, sel_z: np.ndarray) -> list[float | None]:
    """Per-slice Dice on the selected slices (protocol v0.2 empty-mask rules).

    Both empty on a slice -> None (undefined; the slice is not scored). Exactly one empty -> 0.0 (a missed or extra slice is
    the worst local error). Otherwise the usual Dice.
    """
    out = []
    for z in np.flatnonzero(np.asarray(sel_z, bool)):
        out.append(dice(a[:, :, z], b[:, :, z]))
    return out


def min_slice_dice(a: np.ndarray, b: np.ndarray, sel_z: np.ndarray) -> dict:
    """Minimum per-slice Dice within a slice region, with counts so undefined results are explicit.

    `min` is None (undefined outcome) when the region is empty or every slice in it is empty in both masks.
    """
    sel = np.asarray(sel_z, bool)
    zs = np.flatnonzero(sel)
    pa, pb = a[:, :, zs].any(axis=(0, 1)), b[:, :, zs].any(axis=(0, 1))
    vals = slice_dice_profile(a, b, sel)
    defined = [v for v in vals if v is not None]
    return {"min": min(defined) if defined else None, "n_slices": len(zs), "n_defined": len(defined),
            "n_both_empty": int((~pa & ~pb).sum()), "n_pred_only": int((pa & ~pb).sum()), "n_ref_only": int((~pa & pb).sum())}


def apical_slab(refs: list[np.ndarray], pred: np.ndarray, base_low: bool, dz: float, depth_mm: float = 20.0) -> np.ndarray:
    """Mirror of basal_slab at the apical end (union of references; extra apical prediction counted)."""
    return basal_slab([r[:, :, ::-1] for r in refs], pred[:, :, ::-1], base_low, dz, depth_mm)[::-1]


def bootstrap_ci(values, n_boot: int = 10000, seed: int = 0, stat=np.mean) -> tuple[float, float] | None:
    """Percentile bootstrap CI over patients (values: one number per patient). None if fewer than 5 patients."""
    v = np.asarray([x for x in values if x is not None and np.isfinite(x)], float)
    if len(v) < 5:
        return None
    rng = np.random.default_rng(seed)
    bs = stat(rng.choice(v, size=(n_boot, len(v)), replace=True), axis=1)
    return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
