"""Regional description of the LV on short-axis label maps.

- Radial profile from the LV cavity centroid (cavity radius, wall thickness), in mm.
- RV insertion points = ends of the arc of LV wall that has RV cavity directly outside it.
- Anatomical orientation from DICOM patient coordinates of the two insertion points
  (anterior insertion = the more anterior-superior one); neutral labels if not established.
- Ventricular levels (basal / mid / apical) by position; six regions at basal and mid level,
  four at apical level; the apex is not assessed on short-axis slices.

All distances are physical (pixel spacing applied). Nothing here tracks tissue: radii and
thickness are measured from the cavity centroid of each phase separately. Not strain.
Research prototype - not clinically validated. No normal/abnormal thresholds.
"""

from __future__ import annotations

import numpy as np

from cinepipe.convert import Grid
from cinepipe.measure import LV, MYO, RV

ANT_SUP_LPS = np.array([0.0, -1.0, 1.0]) / np.sqrt(2.0)  # patient anterior + superior
RIGHT_ANT_LPS = np.array([-1.0, -1.0, 0.0]) / np.sqrt(2.0)  # patient right + anterior (RV side of the LV, normal situs)
RV_PROBE_MM = 4.0  # RV cavity within this distance outside the LV wall marks the septum
MIN_SEPTAL_ARC_DEG, MAX_SEPTAL_ARC_DEG = 40.0, 200.0
MIN_INSERTION_SEPARATION_MM = 8.0  # along the anterior-superior axis, to call one insertion "anterior"
RING_CLOSED_FRACTION = 0.95

SIX = ("anteroseptal", "inferoseptal", "inferior", "inferolateral", "anterolateral", "anterior")  # in order of u
FOUR = ("septal", "inferior", "lateral", "anterior")
CODES = {"anteroseptal": "AS", "inferoseptal": "IS", "inferior": "I", "inferolateral": "IL", "anterolateral": "AL",
         "anterior": "A", "septal": "S", "lateral": "L"}  # fmt: skip
AHA_NUMBER = {("basal", "anterior"): 1, ("basal", "anteroseptal"): 2, ("basal", "inferoseptal"): 3, ("basal", "inferior"): 4,
              ("basal", "inferolateral"): 5, ("basal", "anterolateral"): 6, ("mid", "anterior"): 7, ("mid", "anteroseptal"): 8,
              ("mid", "inferoseptal"): 9, ("mid", "inferior"): 10, ("mid", "inferolateral"): 11, ("mid", "anterolateral"): 12,
              ("apical", "anterior"): 13, ("apical", "septal"): 14, ("apical", "inferior"): 15, ("apical", "lateral"): 16}  # fmt: skip

LEVEL_BASAL, LEVEL_MID, LEVEL_APICAL = "basal", "mid", "apical"
LEVEL_OPEN_BASE = "basal end, wall ring not closed (no regional analysis)"
LEVEL_APEX = "apex (not assessed regionally)"
LEVEL_INCOMPLETE = "wall ring not closed (no regional analysis)"
LEVEL_NONE = "no LV cavity"
LEVEL_UNDETERMINED = "level undetermined (fewer than 3 slices with a closed wall ring)"


def radial_profile(labels_xy: np.ndarray, spacing_xy: tuple[float, float], n_rays: int = 360, step_mm: float = 0.25, max_radius_mm: float = 120.0) -> dict | None:
    """Rays from the LV cavity centroid, at absolute angle theta from image +x towards image +y (mm axes).

    endo_mm: distance to the cavity border (NaN if the cavity reaches the image border).
    thickness_mm: run of myocardium directly after the cavity (NaN if the cavity is not followed
    by myocardium, i.e. open ring, or the myocardium reaches the image border). Radial thickness
    overestimates true thickness where the wall is oblique to the ray.
    rv_adjacent: RV cavity within RV_PROBE_MM outside the myocardium on that ray.
    Returns None if there is no cavity or its centroid lies outside it.
    """
    idx = np.argwhere(labels_xy == LV)
    if len(idx) == 0:
        return None
    sx, sy = float(spacing_xy[0]), float(spacing_xy[1])
    centre = idx.mean(axis=0) * np.array([sx, sy])
    nx, ny = labels_xy.shape
    if labels_xy[int(round(centre[0] / sx)), int(round(centre[1] / sy))] != LV:
        return None
    theta = 360.0 * (np.arange(n_rays) + 0.5) / n_rays
    dirs = np.stack([np.cos(np.deg2rad(theta)), np.sin(np.deg2rad(theta))], axis=1)
    radii = np.arange(0.0, max_radius_mm, step_mm)
    ix = np.rint((centre[0] + radii[None, :] * dirs[:, :1]) / sx).astype(int)
    iy = np.rint((centre[1] + radii[None, :] * dirs[:, 1:]) / sy).astype(int)
    inside = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
    lab = np.full(ix.shape, -1, dtype=int)
    lab[inside] = labels_xy[ix[inside], iy[inside]]
    endo, thick, rv_adj = np.full(n_rays, np.nan), np.full(n_rays, np.nan), np.zeros(n_rays, bool)
    n_probe = max(1, int(round(RV_PROBE_MM / step_mm)))
    for k in range(n_rays):
        not_lv = np.flatnonzero(lab[k] != LV)
        if len(not_lv) == 0:
            continue
        i0 = not_lv[0]
        if lab[k, i0] != -1:
            endo[k] = i0 * step_mm
        if lab[k, i0] != MYO:
            continue
        not_myo = np.flatnonzero(lab[k, i0:] != MYO)
        if len(not_myo) == 0 or lab[k, i0 + not_myo[0]] == -1:
            continue
        thick[k] = not_myo[0] * step_mm
        i1 = i0 + not_myo[0]
        rv_adj[k] = bool((lab[k, i1 : i1 + n_probe] == RV).any())
    return {"theta_deg": theta, "endo_mm": endo, "thickness_mm": thick, "rv_adjacent": rv_adj, "dirs": dirs, "centre_mm": centre,
            "ring_valid_fraction": float(np.isfinite(thick).mean())}  # fmt: skip


def _circular_runs(mask: np.ndarray, value: bool) -> list[tuple[int, int]]:
    """(start index, length) of every circular run of `value`."""
    n = len(mask)
    if (mask == value).all():
        return [(0, n)]
    if not (mask == value).any():
        return []
    start = next(i for i in range(n) if mask[i] == value and mask[i - 1] != value)
    r = np.roll(mask, -start)
    runs, i = [], 0
    while i < n:
        if r[i] == value:
            j = i
            while j < n and r[j] == value:
                j += 1
            runs.append(((start + i) % n, j - i))
            i = j
        else:
            i += 1
    return runs


def rv_insertions(profile: dict, close_gap_deg: float = 12.0) -> dict | None:
    """Septal arc = longest run of rays with RV cavity outside the wall (small gaps closed).

    Returns ray indices of its two ends (k_start -> k_end in the direction of increasing theta)
    and its length, or None if no arc of plausible length exists.
    """
    adj = profile["rv_adjacent"].copy()
    n = len(adj)
    step = 360.0 / n
    for s, length in _circular_runs(adj, False):
        if length * step <= close_gap_deg and length < n:
            adj[(s + np.arange(length)) % n] = True
    runs = _circular_runs(adj, True)
    if not runs:
        return None
    s, length = max(runs, key=lambda r: r[1])
    arc = length * step
    if not (MIN_SEPTAL_ARC_DEG <= arc <= MAX_SEPTAL_ARC_DEG):
        return None
    return {"k_start": int(s), "k_end": int((s + length - 1) % n), "arc_deg": float(arc)}


def wall_point_index(profile: dict, k: int, spacing_xy: tuple[float, float]) -> np.ndarray:
    """Index coordinates (x, y) of the outer wall border on ray k (cavity border if the wall is missing)."""
    r = profile["endo_mm"][k] + (profile["thickness_mm"][k] if np.isfinite(profile["thickness_mm"][k]) else 0.0)
    return (profile["centre_mm"] + r * profile["dirs"][k]) / np.asarray(spacing_xy, float)


def establish_orientation(profile: dict, insertions: dict, labels_xy: np.ndarray, grid: Grid, z: int) -> dict:
    """Decide which RV insertion point is anterior from DICOM patient coordinates.

    The two insertion points are converted to LPS mm with the slice geometry. The anterior
    insertion is the one further along the patient's anterior-superior direction; the decision
    is accepted only if the two points are at least MIN_INSERTION_SEPARATION_MM apart along that
    direction and the RV lies on the patient's right-anterior side of the LV (normal situs).
    Otherwise `verified` is False and neutral region labels must be used.
    u = ((theta - anterior_deg) * sigma) mod 360 runs from the anterior insertion through the
    septum to the inferior insertion and on around the free wall.
    """
    sxy = (grid.spacing[0], grid.spacing[1])
    ks, ke = insertions["k_start"], insertions["k_end"]
    p_s = grid.index_to_physical([*wall_point_index(profile, ks, sxy), float(z)])
    p_e = grid.index_to_physical([*wall_point_index(profile, ke, sxy), float(z)])
    sep = float((p_s - p_e) @ ANT_SUP_LPS)
    lv_c = grid.index_to_physical([*(profile["centre_mm"] / np.asarray(sxy)), float(z)])
    rv_idx = np.argwhere(labels_xy == RV)
    rv_side = float((grid.index_to_physical([*rv_idx.mean(axis=0), float(z)]) - lv_c) @ RIGHT_ANT_LPS) if len(rv_idx) else float("nan")
    verified = bool(abs(sep) >= MIN_INSERTION_SEPARATION_MM and rv_side > 0)
    anterior_is_start = sep >= 0
    k_ant, k_inf = (ks, ke) if anterior_is_start else (ke, ks)
    return {
        "verified": verified, "source": "this slice",
        "anterior_deg": float(profile["theta_deg"][k_ant]), "inferior_deg": float(profile["theta_deg"][k_inf]),
        "sigma": 1 if anterior_is_start else -1, "septal_arc_deg": insertions["arc_deg"],
        "insertion_separation_along_anterior_superior_mm": abs(sep), "rv_offset_towards_right_anterior_mm": rv_side,
        "anterior_point_index_xy": [float(v) for v in wall_point_index(profile, k_ant, sxy)],
        "inferior_point_index_xy": [float(v) for v in wall_point_index(profile, k_inf, sxy)],
    }  # fmt: skip


def region_layout(n_regions: int, orientation: dict | None) -> list[dict]:
    """Arcs (in u, degrees) and names of the regions of one slice.

    n_regions 6: septum (between the insertion points) split in two, free wall in four.
    n_regions 4: four 90-degree regions, the septal one centred on the middle of the septum.
    Without a verified orientation the regions are numbered, not named: anchored on the septal
    arc if insertion points were found, otherwise equal arcs starting at image +x.
    """
    if n_regions not in (4, 6):
        raise ValueError("n_regions must be 4 or 6")
    if orientation is None:
        w = 360.0 / n_regions
        return [{"name": f"Region {i + 1}", "code": f"R{i + 1}", "u_start": i * w, "u_end": (i + 1) * w, "anatomical": False} for i in range(n_regions)]
    s_arc = orientation["septal_arc_deg"]
    if n_regions == 6:
        f = (360.0 - s_arc) / 4.0
        edges = [0.0, s_arc / 2, s_arc, s_arc + f, s_arc + 2 * f, s_arc + 3 * f, 360.0]
        names = SIX
    else:
        m = s_arc / 2
        edges = [m - 45.0, m + 45.0, m + 135.0, m + 225.0, m + 315.0]
        names = FOUR
    out = []
    for i in range(n_regions):
        named = orientation["verified"]
        out.append({"name": names[i] if named else f"Region {i + 1}", "code": CODES[names[i]] if named else f"R{i + 1}",
                    "u_start": edges[i] % 360.0, "u_end": edges[i + 1] % 360.0 if edges[i + 1] % 360.0 != edges[i] % 360.0 else edges[i] % 360.0,
                    "width": edges[i + 1] - edges[i], "anatomical": named})  # fmt: skip
    return out


def ray_u(profile: dict, orientation: dict | None) -> np.ndarray:
    if orientation is None:
        return profile["theta_deg"] % 360.0
    return ((profile["theta_deg"] - orientation["anterior_deg"]) * orientation["sigma"]) % 360.0


def _mean_valid(values: np.ndarray, sel: np.ndarray, min_valid_fraction: float) -> tuple[float | None, float]:
    if not sel.any():
        return None, 0.0
    ok = np.isfinite(values[sel])
    frac = float(ok.mean())
    return (float(values[sel][ok].mean()) if frac >= min_valid_fraction else None), frac


def region_values(profile: dict, layout: list[dict], orientation: dict | None, min_valid_fraction: float = 0.8) -> list[dict]:
    """Mean wall thickness and mean cavity radius per region; None (not zero) where too few rays are valid."""
    u = ray_u(profile, orientation)
    rows = []
    for reg in layout:
        width = reg.get("width", (reg["u_end"] - reg["u_start"]) % 360.0 or 360.0)
        sel = ((u - reg["u_start"]) % 360.0) < width
        t, frac_t = _mean_valid(profile["thickness_mm"], sel, min_valid_fraction)
        r, _ = _mean_valid(profile["endo_mm"], sel, min_valid_fraction)
        rows.append({"name": reg["name"], "code": reg["code"], "anatomical": reg["anatomical"], "thickness_mm": t, "cavity_radius_mm": r,
                     "valid_fraction": frac_t, "u_mid": (reg["u_start"] + width / 2) % 360.0, "u_start": reg["u_start"], "width": width})  # fmt: skip
    return rows


def theta_of_u(u: float, orientation: dict | None) -> float:
    """Absolute ray angle for a given u."""
    if orientation is None:
        return u % 360.0
    return (orientation["anterior_deg"] + orientation["sigma"] * u) % 360.0


def cavity_diameters(profile: dict, orientation: dict | None, half_window_deg: float = 5.0) -> dict:
    """Two perpendicular cavity diameters through the cavity centroid (mm).

    With an orientation: along the axis through the middle of the septum, and perpendicular to
    it. Each diameter is the sum of the mean cavity radius within +/- half_window_deg of the two
    opposite directions. Without insertion points no axis is defined and both are None.
    """
    if orientation is None:
        return {"axis_through_mid_septum_mm": None, "perpendicular_axis_mm": None}
    th = profile["theta_deg"]
    mid = theta_of_u(orientation["septal_arc_deg"] / 2, orientation)

    def radius(angle):
        sel = np.abs(((th - angle + 180.0) % 360.0) - 180.0) <= half_window_deg
        return _mean_valid(profile["endo_mm"], sel, 0.8)[0]

    a, b, c, d = radius(mid), radius(mid + 180.0), radius(mid + 90.0), radius(mid + 270.0)
    return {"axis_through_mid_septum_mm": None if a is None or b is None else a + b,
            "perpendicular_axis_mm": None if c is None or d is None else c + d, "mid_septum_theta_deg": float(mid)}  # fmt: skip


def assign_levels(ring_closed: list[bool], has_cavity: list[bool], slice0_is_apex: bool) -> list[str]:
    """Level of every slice, decided before any regional layout is applied.

    Slices with a closed wall ring (decided by the caller at the reference end-diastolic phase)
    span the part of the ventricle that can be divided into regions. Ordered base -> apex they
    are split by position into thirds: basal, mid, apical. Slices with cavity but an open ring
    towards the base are the outflow-tract level; slices with cavity beyond the apical-most
    closed ring are the apex. Neither gets a regional layout.
    """
    n = len(ring_closed)
    order = list(range(n - 1, -1, -1)) if slice0_is_apex else list(range(n))  # base -> apex
    ring = [z for z in order if ring_closed[z]]
    levels = [LEVEL_NONE] * n
    if len(ring) < 3:
        for z in range(n):
            if has_cavity[z]:
                levels[z] = LEVEL_UNDETERMINED
        return levels
    for i, z in enumerate(ring):
        f = (i + 0.5) / len(ring)
        levels[z] = LEVEL_BASAL if f < 1 / 3 else (LEVEL_MID if f < 2 / 3 else LEVEL_APICAL)
    rank = {z: i for i, z in enumerate(order)}
    for z in range(n):
        if levels[z] != LEVEL_NONE or not has_cavity[z]:
            continue
        if rank[z] < rank[ring[0]]:
            levels[z] = LEVEL_OPEN_BASE
        elif rank[z] > rank[ring[-1]]:
            levels[z] = LEVEL_APEX
        else:
            levels[z] = LEVEL_INCOMPLETE
    return levels


def regions_for_level(level: str) -> int | None:
    return 6 if level in (LEVEL_BASAL, LEVEL_MID) else (4 if level == LEVEL_APICAL else None)


# ------------------------------------------------------------------ reference sectors (one definition per slice)
REGIONAL_CHANGE_WITHHELD = "Not reported: regional correspondence not established."
COORDINATE_CONVENTION = (
    "Angles theta are measured in the image plane of the model grid, in physical mm (pixel spacing applied), from the image +x axis "
    "towards the image +y axis; image +x and +y are given as unit vectors in DICOM patient coordinates (LPS: x to patient left, "
    "y to patient posterior, z to patient superior). Landmarks are given both as image index (x, y, slice) and as LPS mm. "
    "Sector angle u runs from the anterior landmark through the septum to the inferior landmark and on around the free wall."
)  # fmt: skip


def consensus_labels(label_maps: list[np.ndarray]) -> np.ndarray:
    """Voxel-wise strict-majority label of several label maps on the same grid; no majority -> background (0)."""
    stack = np.stack([np.asarray(m) for m in label_maps])
    need = len(label_maps) // 2 + 1
    out = np.zeros(stack.shape[1:], np.uint8)
    for v in (RV, MYO, LV):
        out[(stack == v).sum(axis=0) >= need] = v
    return out


def plane_axes_lps(grid: Grid) -> dict:
    """Image +x / +y axes in LPS, and the in-plane angle (theta) of the patient-anterior direction."""
    d = grid.matrix()
    ex, ey = d[:, 0], d[:, 1]
    ant = np.array([0.0, -1.0, 0.0])
    a = np.array([ant @ ex, ant @ ey])
    return {"image_x_lps": [float(v) for v in ex], "image_y_lps": [float(v) for v in ey], "slice_normal_lps": [float(v) for v in d[:, 2]],
            "patient_anterior_theta_deg": float(np.degrees(np.arctan2(a[1], a[0])) % 360.0),
            "patient_anterior_in_plane_fraction": float(np.hypot(*a))}  # fmt: skip


def reference_sectors(labels_xy: np.ndarray, grid: Grid, z: int, n_regions: int, source: str) -> dict | None:
    """One fixed sector definition for a slice, from the RV insertion points of one reference label map.

    The caller chooses the reference (here: the models' consensus at the reference end-diastolic frame). The result is a set of
    absolute in-plane angles; applying it to any model or phase uses these same angles (rays from that mask's own cavity
    centroid), so sectors are never redefined from another model's or phase's RV contour. This gives consistent geometric
    sectors only: it does not follow tissue and is not strain. Region names are provisional until confirmed by a clinician.
    Returns None if the reference has no LV cavity or no RV insertion points.
    """
    sxy = (grid.spacing[0], grid.spacing[1])
    prof = radial_profile(labels_xy, sxy)
    if prof is None:
        return None
    ins = rv_insertions(prof)
    if ins is None:
        return None
    o = establish_orientation(prof, ins, labels_xy, grid, z)
    layout = region_layout(n_regions, o)
    sectors = [{"name": r["name"], "code": r["code"], "theta_start_deg": theta_of_u(r["u_start"], o), "width_deg": float(r["width"]),
                "theta_mid_deg": theta_of_u(r["u_start"] + r["width"] / 2, o), "anatomical_name": bool(r["anatomical"])} for r in layout]  # fmt: skip
    lm = {}
    for key in ("anterior_point_index_xy", "inferior_point_index_xy"):
        ix = [*o[key], float(z)]
        lm[key.replace("_point_index_xy", "_landmark")] = {"index_xyz": [round(float(v), 2) for v in ix], "lps_mm": [round(float(v), 2) for v in grid.index_to_physical(ix)]}
    return {"source": source, "slice_index": int(z), "n_regions": n_regions, "orientation": {k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in o.items()},
            "landmarks": lm, "reference_centroid_index_xy": [float(v) for v in prof["centre_mm"] / np.asarray(sxy)],
            "sectors": sectors, "names_status": "provisional, pending clinician confirmation" if o["verified"] else "neutral labels (anatomical orientation not established)",
            "plane": plane_axes_lps(grid), "coordinate_convention": COORDINATE_CONVENTION}  # fmt: skip


def apply_reference_sectors(profile: dict, ref: dict, min_valid_fraction: float = 0.8) -> list[dict]:
    """Per-sector mean wall thickness / cavity radius of one mask using the slice's fixed reference sectors."""
    return region_values(profile, region_layout(ref["n_regions"], ref["orientation"]), ref["orientation"], min_valid_fraction)


def basal_coverage_slices(lv_labelled: list[bool], slice0_is_apex: bool, n_before: int = 1) -> list[int]:
    """Slices for basal coverage review: from n_before slices apical of the last LV-labelled slice to the basal END of the stack.

    Slices beyond the last labelled one are always included, so a slice cannot drop out of coverage review because every
    model predicted background there. Returned in apex -> base order.
    """
    n = len(lv_labelled)
    lab = [z for z in range(n) if lv_labelled[z]]
    if not lab:
        return list(range(n)) if slice0_is_apex else list(range(n - 1, -1, -1))
    if slice0_is_apex:
        return list(range(max(0, max(lab) - n_before), n))
    return list(range(min(n - 1, min(lab) + n_before), -1, -1))


# ------------------------------------------------------------------ AHA equal sectors and expert landmarks (added after the guideline audit)
def region_layout_equal(n_regions: int, orientation: dict, anchor: str = "mid_septum") -> list[dict]:
    """Equal sectors as written in the AHA statement (Cerqueira 2002, "Nomenclature and Location"): basal and
    mid-cavity slices "divided into 6 segments of 60 degrees each"; apical slice in 4 segments.

    The statement says the RV attachment identifies the septum but does not say where the 60-degree grid is
    anchored when the septal arc is not 120 degrees. Two anchors are offered and the choice is NOT settled here:
      "mid_septum": the anteroseptal / inferoseptal border lies on the bisector of the two RV insertion points;
      "anterior_insertion": the anterior / anteroseptal border lies on the anterior RV insertion point (6 regions only).
    region_layout() (septal arc split in two, free wall in four) is the other reading: it honours both insertion
    points but its sectors are not 60 degrees unless the septal arc is 120 degrees.
    """
    if n_regions not in (4, 6):
        raise ValueError("n_regions must be 4 or 6")
    if orientation is None:
        raise ValueError("equal anatomical sectors need landmarks; use region_layout(n, None) for neutral sectors")
    m = orientation["septal_arc_deg"] / 2.0
    if n_regions == 6:
        if anchor == "mid_septum":
            start = m - 60.0
        elif anchor == "anterior_insertion":
            start = 0.0
        else:
            raise ValueError("anchor must be 'mid_septum' or 'anterior_insertion'")
        names, width = SIX, 60.0
    else:
        if anchor != "mid_septum":
            raise ValueError("four apical sectors are centred on the mid-septum; no other anchor is defined")
        start, names, width = m - 45.0, FOUR, 90.0
    named = bool(orientation["verified"])
    return [{"name": names[i] if named else f"Region {i + 1}", "code": CODES[names[i]] if named else f"R{i + 1}",
             "u_start": (start + i * width) % 360.0, "u_end": (start + (i + 1) * width) % 360.0, "width": width, "anatomical": named} for i in range(n_regions)]  # fmt: skip


def orientation_from_landmarks(grid: Grid, z: int, centroid_index_xy, anterior_index_xy, inferior_index_xy, source: str) -> dict:
    """Orientation record from landmarks supplied by a person (e.g. RV insertion points marked by a clinician).

    This is the anatomical reference the AHA statement asks for ("anatomic landmarks ... the attachment of the right
    ventricular wall to the left ventricle"). A model outline, or agreement between models, is not such a reference.
    The septal arc is taken as the shorter arc between the two landmarks. `geometry_consistent` reports whether the
    landmark called anterior is also the more anterior-superior one in DICOM patient coordinates (a cross-check of
    the labelling, not a replacement for it); `verified` is True because the landmarks come from the named source.
    """
    sxy = np.array([grid.spacing[0], grid.spacing[1]], float)
    c, a, i_ = (np.asarray(v, float) * sxy for v in (centroid_index_xy, anterior_index_xy, inferior_index_xy))
    th_a = float(np.degrees(np.arctan2(*(a - c)[::-1])) % 360.0)
    th_i = float(np.degrees(np.arctan2(*(i_ - c)[::-1])) % 360.0)
    d = (th_i - th_a) % 360.0
    sigma, arc = (1, d) if d <= 180.0 else (-1, 360.0 - d)
    p_a = grid.index_to_physical([*np.asarray(anterior_index_xy, float), float(z)])
    p_i = grid.index_to_physical([*np.asarray(inferior_index_xy, float), float(z)])
    sep = float((p_a - p_i) @ ANT_SUP_LPS)
    return {"verified": True, "source": source, "anterior_deg": th_a, "inferior_deg": th_i, "sigma": sigma, "septal_arc_deg": float(arc),
            "insertion_separation_along_anterior_superior_mm": sep, "geometry_consistent": bool(sep >= MIN_INSERTION_SEPARATION_MM),
            "rv_offset_towards_right_anterior_mm": float("nan"),
            "anterior_point_index_xy": [float(v) for v in anterior_index_xy], "inferior_point_index_xy": [float(v) for v in inferior_index_xy]}  # fmt: skip
