"""Metrics for the public-data benchmark (Phases E, F, H; protocol docs/protocol_public_benchmark.md). Pure functions, no I/O.

Conventions: arrays are (x, y, z) label maps on one grid; spacing in mm; volumes in ml. Labels 1 RV cavity, 2 LV myocardium,
3 LV cavity. Patient is the unit of analysis; nothing here pools slices or phases as independent observations.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

RV, MYO, LV = 1, 2, 3
MYO_DENSITY_G_PER_ML = 1.05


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


def cancellation(per_slice_pred: np.ndarray, per_slice_ref: np.ndarray, sel_basal: np.ndarray, sel_apical: np.ndarray) -> dict:
    """Signed volume error split into basal, apical and remaining (mid) slices, plus the sum of absolute slice errors.

    total = basal + mid + apical; abs_slice_sum >= |total|; their gap measures how much slice errors cancel.
    """
    e = per_slice_pred - per_slice_ref
    mid = ~(sel_basal | sel_apical)
    return {"total_ml": float(e.sum()), "basal_ml": float(e[sel_basal].sum()), "apical_ml": float(e[sel_apical].sum()),
            "mid_ml": float(e[mid].sum()), "abs_slice_sum_ml": float(np.abs(e).sum())}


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
