"""Ventricular volumes and ejection fraction from label maps on a physical grid.

Method (documented in docs/methodology.md): slice summation. Each labelled voxel
contributes in-plane pixel area x centre-to-centre slice spacing, so inter-slice
gaps are attributed to the neighbouring slices. No basal-slice correction and no
apical extrapolation is applied; coverage problems are flagged instead.
Research prototype - not clinically validated.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

RV, MYO, LV = 1, 2, 3
NAMES = {RV: "rv", MYO: "myo", LV: "lv"}


def ejection_fraction(edv: float, esv: float) -> float:
    """EF (%) = 100 x (EDV - ESV) / EDV."""
    if not np.isfinite(edv) or edv <= 0:
        raise ValueError(f"EDV must be positive, got {edv}")
    if esv < 0 or esv > edv:
        raise ValueError(f"ESV must be within [0, EDV], got ESV={esv}, EDV={edv}")
    return 100.0 * (edv - esv) / edv


def volumes_ml(labels_xyzt: np.ndarray, spacing_mm: tuple[float, float, float]) -> dict[str, np.ndarray]:
    """Per-phase volume (ml) of each structure; labels (x, y, z, t)."""
    voxel_ml = float(np.prod(spacing_mm)) / 1000.0
    return {name: (labels_xyzt == v).sum(axis=(0, 1, 2)) * voxel_ml for v, name in NAMES.items()}


def slice_areas_mm2(labels_xyzt: np.ndarray, spacing_mm: tuple[float, float, float], value: int) -> np.ndarray:
    """(z, t) in-plane area of one label."""
    return (labels_xyzt == value).sum(axis=(0, 1)) * spacing_mm[0] * spacing_mm[1]


def function_summary(vols: dict[str, np.ndarray]) -> dict:
    """EDV/ESV/SV/EF per ventricle. ED = phase of maximal, ES = phase of minimal cavity volume,
    chosen separately for LV and RV; RV values at the LV-defined phases are also given."""
    out: dict = {}
    for name in ("lv", "rv"):
        v = vols[name]
        ed, es = int(np.argmax(v)), int(np.argmin(v))
        edv, esv = float(v[ed]), float(v[es])
        out[name] = {
            "ed_phase": ed, "es_phase": es, "edv_ml": edv, "esv_ml": esv, "sv_ml": edv - esv,
            "ef_percent": ejection_fraction(edv, esv) if edv > 0 else None,
        }  # fmt: skip
    lv_ed, lv_es = out["lv"]["ed_phase"], out["lv"]["es_phase"]
    rv = vols["rv"]
    out["rv_at_lv_phases"] = {
        "ed_phase": lv_ed, "es_phase": lv_es, "edv_ml": float(rv[lv_ed]), "esv_ml": float(rv[lv_es]),
        "ef_percent": ejection_fraction(float(rv[lv_ed]), float(rv[lv_es])) if rv[lv_ed] >= rv[lv_es] > 0 else None,
    }  # fmt: skip
    out["myo_ml_at_lv_ed"] = float(vols["myo"][lv_ed])
    return out


def stack_flags(labels_xyzt: np.ndarray, spacing_mm: tuple[float, float, float], summary: dict) -> list[str]:
    """Coverage / consistency flags that make whole-ventricle values unreliable."""
    flags: list[str] = []
    nz, nt = labels_xyzt.shape[2:]
    for value, name in ((LV, "LV"), (RV, "RV")):
        present = (labels_xyzt == value).any(axis=(0, 1))  # (z, t)
        key = name.lower()
        for phase_name in ("ed_phase", "es_phase"):
            t = summary[key][phase_name]
            zs = np.flatnonzero(present[:, t])
            if len(zs) == 0:
                flags.append(f"{name}: no label at {phase_name} {t}")
                continue
            if zs[0] == 0 or zs[-1] == nz - 1:
                end = "first" if zs[0] == 0 else "last"
                flags.append(f"{name}: label reaches the {end} slice of the stack at {phase_name} {t} (coverage may be incomplete)")
            missing = sorted(set(range(zs[0], zs[-1] + 1)) - set(zs.tolist()))
            if missing:
                flags.append(f"{name}: unlabelled slice(s) {missing} inside the labelled range at {phase_name} {t}")
        # slices switching on/off through the cycle (through-plane motion or inconsistent segmentation)
        n_slices_t = present.sum(axis=0)
        if n_slices_t.max() - n_slices_t.min() >= 2:
            flags.append(f"{name}: number of labelled slices varies {int(n_slices_t.min())}-{int(n_slices_t.max())} across phases")
        vol = (labels_xyzt == value).sum(axis=(0, 1, 2)).astype(float)
        if vol.max() > 0:
            jump = np.abs(np.diff(np.concatenate([vol, vol[:1]]))).max() / vol.max()
            if jump > 0.15:
                flags.append(f"{name}: volume changes by {100 * jump:.0f}% of maximum between adjacent phases (discontinuous curve)")
    # LV cavity should be enclosed by myocardium in-plane
    lv = labels_xyzt == LV
    worst = 0.0
    for t in range(nt):
        for z in range(nz):
            if lv[:, :, z, t].any():
                ring = ndimage.binary_dilation(lv[:, :, z, t]) & ~lv[:, :, z, t]
                worst = max(worst, float((labels_xyzt[:, :, z, t][ring] == 0).mean()))
    if worst > 0.25:
        flags.append(f"LV cavity borders background on up to {100 * worst:.0f}% of its contour in a slice (open myocardial ring)")
    return flags


def dice(a: np.ndarray, b: np.ndarray) -> float | None:
    s = a.sum() + b.sum()
    return None if s == 0 else float(2.0 * (a & b).sum() / s)
