"""Exploratory measurements derived from existing label maps (no new model).

LV mass, cardiac output, peak ejection/filling rates, simple LV dimensions and
regional wall thickness / thickening. None of these has been compared with a
reference standard. Research prototype - not clinically validated.
"""

from __future__ import annotations

import numpy as np

from cinepipe.measure import LV, MYO, RV

MYOCARDIAL_DENSITY_G_PER_ML = 1.05  # conventional value used for CMR mass

# 60-degree sectors, counted from the direction LV centre -> RV centre and turning
# towards the anterior wall. This approximates the AHA circumferential segments; the
# true AHA definition uses the RV insertion points, which we do not detect.
SECTOR_NAMES = ("anteroseptal", "anterior", "anterolateral", "inferolateral", "inferior", "inferoseptal")
# Patient direction the anterior LV wall is assumed to face on a short-axis slice
# (anterior + superior in DICOM LPS). Normal situs assumed; naming is unverified.
ANTERIOR_PRIOR_LPS = np.array([0.0, -1.0, 1.0]) / np.sqrt(2.0)


def lv_mass_g(myo_ml: float) -> float:
    """LV myocardial mass (g) = myocardial volume (ml) x 1.05 g/ml."""
    if not np.isfinite(myo_ml) or myo_ml < 0:
        raise ValueError(f"myocardial volume must be >= 0, got {myo_ml}")
    return float(myo_ml) * MYOCARDIAL_DENSITY_G_PER_ML


def cardiac_output_l_min(sv_ml: float, heart_rate_bpm: float) -> float:
    """Cardiac output (l/min) = stroke volume (ml) x heart rate (1/min) / 1000."""
    if not (np.isfinite(sv_ml) and np.isfinite(heart_rate_bpm)) or sv_ml < 0 or heart_rate_bpm <= 0:
        raise ValueError(f"invalid stroke volume / heart rate: {sv_ml}, {heart_rate_bpm}")
    return float(sv_ml) * float(heart_rate_bpm) / 1000.0


def peak_rates_ml_s(vol_ml: np.ndarray, time_ms: np.ndarray) -> dict:
    """Peak ejection and peak filling rate from the volume curve (central differences).

    The curve is not treated as cyclic (the interval from the last phase back to the
    first is not recorded). Rates amplify frame-to-frame segmentation noise.
    """
    vol_ml, time_ms = np.asarray(vol_ml, float), np.asarray(time_ms, float)
    if vol_ml.shape != time_ms.shape or vol_ml.ndim != 1 or len(vol_ml) < 3:
        raise ValueError("need matching 1D volume and time arrays with >= 3 phases")
    if np.any(np.diff(time_ms) <= 0):
        raise ValueError("phase times must be strictly increasing")
    rate = np.gradient(vol_ml, time_ms / 1000.0)
    i_ej, i_fill = int(np.argmin(rate)), int(np.argmax(rate))
    return {
        "peak_ejection_rate_ml_s": float(-rate[i_ej]), "peak_ejection_phase": i_ej,
        "peak_filling_rate_ml_s": float(rate[i_fill]), "peak_filling_phase": i_fill,
    }  # fmt: skip


def lv_dimensions(labels_xyz: np.ndarray, spacing_mm: tuple[float, float, float]) -> dict:
    """Coarse LV cavity dimensions for one phase.

    Diameter = diameter of the circle with the same area as the largest cavity slice.
    Long-axis extent = labelled slices x slice spacing (resolution: one slice spacing).
    Sphericity = cavity volume / volume of a sphere whose diameter is that extent.
    """
    area = (labels_xyz == LV).sum(axis=(0, 1)) * spacing_mm[0] * spacing_mm[1]
    if not area.any():
        return {"max_equiv_diameter_mm": None, "max_diameter_slice": None, "long_axis_extent_mm": None, "sphericity_index": None}
    z = int(np.argmax(area))
    extent = float((area > 0).sum() * spacing_mm[2])
    vol_ml = float(area.sum() * spacing_mm[2] / 1000.0)
    return {
        "max_equiv_diameter_mm": float(2.0 * np.sqrt(area[z] / np.pi)),
        "max_diameter_slice": z,
        "long_axis_extent_mm": extent,
        "sphericity_index": vol_ml / (np.pi / 6.0 * (extent / 10.0) ** 3),
    }


def _centroid_mm(mask_xy: np.ndarray, spacing_xy: tuple[float, float]) -> np.ndarray | None:
    idx = np.argwhere(mask_xy)
    return None if len(idx) == 0 else idx.mean(axis=0) * np.asarray(spacing_xy, float)


def septal_direction(labels_xy: np.ndarray, spacing_xy: tuple[float, float]) -> np.ndarray | None:
    """In-plane unit vector from the LV cavity centroid to the RV cavity centroid (mm axes)."""
    c_lv, c_rv = _centroid_mm(labels_xy == LV, spacing_xy), _centroid_mm(labels_xy == RV, spacing_xy)
    if c_lv is None or c_rv is None or np.linalg.norm(c_rv - c_lv) < 1e-6:
        return None
    return (c_rv - c_lv) / np.linalg.norm(c_rv - c_lv)


def ray_profile_mm(
    labels_xy: np.ndarray,
    spacing_xy: tuple[float, float],
    septal_dir_xy: np.ndarray,
    anterior_dir_xy: np.ndarray,
    n_rays: int = 360,
    step_mm: float = 0.25,
) -> dict | None:
    """Radial profile along rays from the LV cavity centroid.

    Returns a dict with: theta_deg (angle from the septal direction LV centre -> RV centre,
    increasing towards the anterior wall), endo_mm (distance from the centroid to the cavity
    border), thickness_mm (run of myocardium directly after the cavity), dirs (unit ray
    directions on the in-plane mm axes) and centre_mm. thickness is NaN where the cavity is
    not directly followed by myocardium (open ring) or the myocardium reaches the image
    border; endo is NaN where the cavity reaches the image border. Returns None if the slice
    has no cavity or its centroid lies outside it.
    Radial thickness overestimates true thickness where the wall is oblique to the ray.
    """
    centre = _centroid_mm(labels_xy == LV, spacing_xy)
    if centre is None:
        return None
    sx, sy = float(spacing_xy[0]), float(spacing_xy[1])
    nx, ny = labels_xy.shape
    if labels_xy[int(round(centre[0] / sx)), int(round(centre[1] / sy))] != LV:
        return None  # centroid outside the cavity: shape not suitable for radial sampling
    s = np.asarray(septal_dir_xy, float) / np.linalg.norm(septal_dir_xy)
    a = np.asarray(anterior_dir_xy, float)
    orient = np.sign(s[0] * a[1] - s[1] * a[0])
    if orient == 0:
        raise ValueError("anterior direction is parallel to the septal direction; sectors cannot be named")
    radii = np.arange(0.0, np.hypot(nx * sx, ny * sy), step_mm)
    theta = 360.0 * (np.arange(n_rays) + 0.5) / n_rays
    thick = np.full(n_rays, np.nan)
    endo = np.full(n_rays, np.nan)
    dirs = np.zeros((n_rays, 2))
    for k in range(n_rays):
        phi = np.deg2rad(theta[k]) * orient
        d = np.array([s[0] * np.cos(phi) - s[1] * np.sin(phi), s[0] * np.sin(phi) + s[1] * np.cos(phi)])
        dirs[k] = d
        ix = np.rint((centre[0] + radii * d[0]) / sx).astype(int)
        iy = np.rint((centre[1] + radii * d[1]) / sy).astype(int)
        inside = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
        lab = np.full(len(radii), -1, dtype=int)
        lab[inside] = labels_xy[ix[inside], iy[inside]]
        not_lv = np.flatnonzero(lab != LV)
        if len(not_lv) and lab[not_lv[0]] != -1:
            endo[k] = not_lv[0] * step_mm
        if len(not_lv) == 0 or lab[not_lv[0]] != MYO:
            continue
        i0 = not_lv[0]
        not_myo = np.flatnonzero(lab[i0:] != MYO)
        if len(not_myo) == 0 or lab[i0 + not_myo[0]] == -1:
            continue
        thick[k] = not_myo[0] * step_mm
    return {"theta_deg": theta, "endo_mm": endo, "thickness_mm": thick, "dirs": dirs, "centre_mm": centre}


def ray_wall_thickness_mm(
    labels_xy: np.ndarray,
    spacing_xy: tuple[float, float],
    septal_dir_xy: np.ndarray,
    anterior_dir_xy: np.ndarray,
    n_rays: int = 360,
    step_mm: float = 0.25,
) -> tuple[np.ndarray, np.ndarray] | None:
    """(theta_deg, thickness_mm) of ray_profile_mm; None if the slice cannot be sampled."""
    prof = ray_profile_mm(labels_xy, spacing_xy, septal_dir_xy, anterior_dir_xy, n_rays, step_mm)
    return None if prof is None else (prof["theta_deg"], prof["thickness_mm"])


def arc_mean(theta_deg: np.ndarray, values: np.ndarray, start: float, end: float, min_valid_fraction: float = 0.8) -> float | None:
    """Mean of the finite values on rays with start <= theta < end (wrapping); None if too few are valid."""
    return _arc_mean(theta_deg, values, start, end, min_valid_fraction)[0]


def _arc_mean(theta: np.ndarray, thick: np.ndarray, start: float, end: float, min_valid_fraction: float) -> tuple[float | None, float]:
    """Mean thickness of rays with start <= theta < end (degrees, wrapping at 360)."""
    sel = ((theta - start) % 360.0) < ((end - start) % 360.0 or 360.0)
    valid = np.isfinite(thick[sel])
    frac = float(valid.mean()) if sel.any() else 0.0
    return (float(thick[sel][valid].mean()) if frac >= min_valid_fraction else None), frac


def sector_wall_thickness_mm(
    labels_xy: np.ndarray,
    spacing_xy: tuple[float, float],
    septal_dir_xy: np.ndarray,
    anterior_dir_xy: np.ndarray,
    n_rays: int = 360,
    step_mm: float = 0.25,
    min_valid_fraction: float = 0.8,
) -> dict[str, dict]:
    """Mean radial wall thickness in six 60-degree sectors of one short-axis slice.

    A sector is reported only if >= min_valid_fraction of its rays are valid
    (see ray_wall_thickness_mm).
    """
    out = {name: {"thickness_mm": None, "valid_fraction": 0.0} for name in SECTOR_NAMES}
    rays = ray_wall_thickness_mm(labels_xy, spacing_xy, septal_dir_xy, anterior_dir_xy, n_rays, step_mm)
    if rays is None:
        return out
    for i, name in enumerate(SECTOR_NAMES):
        t, frac = _arc_mean(*rays, 60.0 * i, 60.0 * (i + 1), min_valid_fraction)
        out[name] = {"thickness_mm": t, "valid_fraction": frac}
    return out


# AHA 16-segment layout (17-segment model without the apical cap, which short-axis slices
# do not show). (number, level, name, start_deg, end_deg); angles as in ray_wall_thickness_mm.
AHA16 = (
    (1, "basal", "anterior", 60, 120), (2, "basal", "anteroseptal", 0, 60), (3, "basal", "inferoseptal", 300, 360),
    (4, "basal", "inferior", 240, 300), (5, "basal", "inferolateral", 180, 240), (6, "basal", "anterolateral", 120, 180),
    (7, "mid", "anterior", 60, 120), (8, "mid", "anteroseptal", 0, 60), (9, "mid", "inferoseptal", 300, 360),
    (10, "mid", "inferior", 240, 300), (11, "mid", "inferolateral", 180, 240), (12, "mid", "anterolateral", 120, 180),
    (13, "apical", "anterior", 45, 135), (14, "apical", "septal", 315, 45), (15, "apical", "inferior", 225, 315),
    (16, "apical", "lateral", 135, 225),
)  # fmt: skip


def aha16_wall_thickening(
    labels_xyzt: np.ndarray,
    spacing_mm: tuple[float, float, float],
    direction: tuple[float, ...],
    ed_phase: int,
    es_phase: int,
    slice0_is_apex: bool,
    min_valid_fraction: float = 0.8,
) -> tuple[list[dict], dict]:
    """Wall thickness at ED and ES and thickening per AHA-like segment (16 segments).

    Slice selection: slices whose myocardial ring is closed (>= 95% of rays valid) at both ED
    and ES. These are ordered base -> apex and split into three groups of near-equal size
    (basal, mid, apical; extra slices go to the basal, then the mid group). Needs >= 3 slices.
    Per segment, ray thickness is averaged over the rays of its arc in every slice of its
    group, separately at ED and ES. Approximations: the septum is located from the RV cavity
    centroid, not the RV insertion points; the same slice positions are used at ED and ES;
    levels are thirds of the usable slices, not of the measured long axis.
    Returns (rows, info).
    """
    d = np.asarray(direction, float).reshape(3, 3)
    anterior_xy = np.array([ANTERIOR_PRIOR_LPS @ d[:, 0], ANTERIOR_PRIOR_LPS @ d[:, 1]])
    spacing_xy = (spacing_mm[0], spacing_mm[1])
    nz = labels_xyzt.shape[2]
    rays: dict[int, dict[int, tuple[np.ndarray, np.ndarray]]] = {ed_phase: {}, es_phase: {}}
    for t in (ed_phase, es_phase):
        dirs = {z: septal_direction(labels_xyzt[:, :, z, t], spacing_xy) for z in range(nz)}
        known = [v for v in dirs.values() if v is not None]
        fallback = np.mean(known, axis=0) / np.linalg.norm(np.mean(known, axis=0)) if known else None
        for z in range(nz):
            s = dirs[z] if dirs[z] is not None else fallback
            if s is None:
                continue
            res = ray_wall_thickness_mm(labels_xyzt[:, :, z, t], spacing_xy, s, anterior_xy)
            if res is not None:
                rays[t][z] = res
    usable = [z for z in range(nz) if all(z in rays[t] and np.isfinite(rays[t][z][1]).mean() >= 0.95 for t in (ed_phase, es_phase))]
    base_to_apex = sorted(usable, reverse=slice0_is_apex)
    info = {"usable_slices_base_to_apex": base_to_apex, "levels": {}}
    if len(base_to_apex) < 3:
        info["error"] = "fewer than 3 slices with a closed myocardial ring at both ED and ES"
        return [], info
    groups = np.array_split(np.array(base_to_apex), 3)
    levels = {name: [int(z) for z in g] for name, g in zip(("basal", "mid", "apical"), groups)}
    info["levels"] = levels
    rows = []
    for number, level, name, start, end in AHA16:
        vals = {}
        for key, t in (("ed", ed_phase), ("es", es_phase)):
            theta = np.concatenate([rays[t][z][0] for z in levels[level]])
            thick = np.concatenate([rays[t][z][1] for z in levels[level]])
            vals[key], _ = _arc_mean(theta, thick, start, end, min_valid_fraction)
        ed, es = vals["ed"], vals["es"]
        rows.append({
            "segment": number, "level": level, "name": name, "slices": levels[level],
            "ed_thickness_mm": ed, "es_thickness_mm": es,
            "thickening_percent": None if ed is None or es is None or ed <= 0 else 100.0 * (es - ed) / ed,
        })  # fmt: skip
    return rows, info


def regional_wall_thickening(
    labels_xyzt: np.ndarray,
    spacing_mm: tuple[float, float, float],
    direction: tuple[float, ...],
    ed_phase: int,
    es_phase: int,
) -> tuple[list[dict], list[str]]:
    """Per slice and sector: wall thickness at ED and ES and thickening = 100 x (ES - ED) / ED.

    The same slice position is compared at ED and ES. Because the base moves towards the
    apex in systole, the tissue in a fixed slice is not exactly the same at both times.
    Returns (rows, notes).
    """
    d = np.asarray(direction, float).reshape(3, 3)
    anterior_xy = np.array([ANTERIOR_PRIOR_LPS @ d[:, 0], ANTERIOR_PRIOR_LPS @ d[:, 1]])
    spacing_xy = (spacing_mm[0], spacing_mm[1])
    notes: list[str] = []
    rows: list[dict] = []
    nz = labels_xyzt.shape[2]
    per_phase: dict[int, dict[int, dict]] = {}
    for t in (ed_phase, es_phase):
        dirs = {z: septal_direction(labels_xyzt[:, :, z, t], spacing_xy) for z in range(nz)}
        known = [v for v in dirs.values() if v is not None]
        fallback = None
        if known:
            fallback = np.mean(known, axis=0)
            fallback = fallback / np.linalg.norm(fallback)
        per_phase[t] = {}
        for z in range(nz):
            lab = labels_xyzt[:, :, z, t]
            if not (lab == LV).any():
                continue
            s, used_fallback = dirs[z], False
            if s is None:
                s, used_fallback = fallback, True
            if s is None:
                continue
            sin_angle = abs(s[0] * anterior_xy[1] - s[1] * anterior_xy[0]) / max(np.linalg.norm(anterior_xy), 1e-9)
            if sin_angle < 0.3:
                notes.append(f"phase {t} slice {z}: septal and anterior directions nearly parallel; sector names unreliable")
            per_phase[t][z] = {
                "sectors": sector_wall_thickness_mm(lab, spacing_xy, s, anterior_xy),
                "septal_dir_from_other_slices": used_fallback,
            }
    for z in range(nz):
        ed, es = per_phase[ed_phase].get(z), per_phase[es_phase].get(z)
        if ed is None and es is None:
            continue
        for name in SECTOR_NAMES:
            t_ed = ed["sectors"][name]["thickness_mm"] if ed else None
            t_es = es["sectors"][name]["thickness_mm"] if es else None
            rows.append({
                "slice": z, "sector": name, "ed_thickness_mm": t_ed, "es_thickness_mm": t_es,
                "thickening_percent": None if t_ed is None or t_es is None or t_ed <= 0 else 100.0 * (t_es - t_ed) / t_ed,
                "ed_valid_fraction": ed["sectors"][name]["valid_fraction"] if ed else None,
                "es_valid_fraction": es["sectors"][name]["valid_fraction"] if es else None,
                "septal_dir_from_other_slices": bool((ed or {}).get("septal_dir_from_other_slices") or (es or {}).get("septal_dir_from_other_slices")),
            })  # fmt: skip
    return rows, notes
