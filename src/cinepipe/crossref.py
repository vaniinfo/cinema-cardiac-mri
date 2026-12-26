"""Cross-reference between two image planes of one study (e.g. a short-axis slice drawn on a long-axis view).

Positions come from DICOM geometry only (image position, orientation, pixel spacing). Two series acquired in
different breath-holds share the scanner's coordinate system but not necessarily the heart's position, so a
projected slice is an APPROXIMATE reference location. `profile_offset` gives an image-based estimate of how
well the two images agree along their line of intersection; it is a consistency check, not a registration.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

from cinepipe.convert import Grid


def stack_index_on_plane(plane: Grid, stack: Grid, z_plane: float = 0.0) -> np.ndarray:
    """Continuous (x, y, z) index in `stack` of every pixel of slice `z_plane` of `plane`. Shape (nx, ny, 3)."""
    ii, jj = np.meshgrid(np.arange(plane.size[0]), np.arange(plane.size[1]), indexing="ij")
    phys = plane.index_to_physical(np.stack([ii, jj, np.full_like(ii, z_plane, dtype=float)], axis=-1).reshape(-1, 3).astype(float))
    return stack.physical_to_index(phys).reshape(*ii.shape, 3)


def intersection_line(a: Grid, za: float, b: Grid, zb: float, near: np.ndarray) -> dict:
    """Line where slice za of `a` meets slice zb of `b`: a point on it closest to `near`, its direction, and the
    in-plane directions of `a` and of `b` that are perpendicular to the line."""
    na, nb = a.matrix()[:, 2], b.matrix()[:, 2]
    u = np.cross(na, nb)
    if np.linalg.norm(u) < 1e-6:
        raise ValueError("planes are parallel")
    u = u / np.linalg.norm(u)
    pa, pb = a.index_to_physical([0.0, 0.0, za]), b.index_to_physical([0.0, 0.0, zb])
    p0 = np.linalg.solve(np.stack([na, nb, u]), np.array([na @ pa, nb @ pb, u @ np.asarray(near, float)]))
    return {"point": p0, "along": u, "perp_in_a": np.cross(na, u), "perp_in_b": np.cross(nb, u), "angle_between_planes_deg": float(np.degrees(np.arccos(np.clip(abs(na @ nb), 0, 1))))}


def sample_slice(img_xy: np.ndarray, grid: Grid, points: np.ndarray) -> np.ndarray:
    """Bilinear samples of one 2D slice image (indexed [x, y]) at physical points lying in that slice; NaN outside."""
    idx = grid.physical_to_index(points)
    return ndimage.map_coordinates(img_xy.astype(np.float64), [idx[:, 0], idx[:, 1]], order=1, mode="constant", cval=np.nan)


def _ncc(p: np.ndarray, q: np.ndarray, min_valid: float = 0.6) -> float:
    ok = np.isfinite(p) & np.isfinite(q)
    if ok.mean() < min_valid:
        return float("nan")
    p, q = p[ok] - p[ok].mean(), q[ok] - q[ok].mean()
    d = np.sqrt((p @ p) * (q @ q))
    return float(p @ q / d) if d > 0 else float("nan")


def profile_offset(img_a: np.ndarray, a: Grid, za: float, img_b: np.ndarray, b: Grid, zb: float, near: np.ndarray,
                   half_mm: float = 60.0, step_mm: float = 1.0, max_shift_mm: float = 12.0) -> dict:  # fmt: skip
    """Compare the two images along their line of intersection.

    The intensity profile of slice `a` on the line is compared (normalised cross-correlation, 1.0 = same shape) with the
    profile of image `b` on the same line, and on lines shifted within plane `b`: along the line and perpendicular to it.
    Returns the correlation with no shift and the shift of `b` that agrees best. A best shift near zero supports the
    geometric cross-reference; a non-zero one suggests the anatomy sits elsewhere in `b` (e.g. another breath-hold
    position). One line, thick slices: an estimate with unknown error, not a measurement of registration error.
    """
    ln = intersection_line(a, za, b, zb, near)
    s = np.arange(-half_mm, half_mm + step_mm / 2, step_mm)
    a_idx = a.physical_to_index(ln["point"] + s[:, None] * ln["along"])
    a_idx[:, 2] = 0.0  # img_a is the single 2D slice za
    pa = ndimage.map_coordinates(img_a.astype(np.float64), [a_idx[:, 0], a_idx[:, 1]], order=1, mode="constant", cval=np.nan)
    shifts = np.arange(-max_shift_mm, max_shift_mm + step_mm / 2, step_mm)
    score = np.full((len(shifts), len(shifts)), np.nan)
    for i, al in enumerate(shifts):
        for j, pe in enumerate(shifts):
            pts = ln["point"] + (s + al)[:, None] * ln["along"] + pe * ln["perp_in_b"]
            score[i, j] = _ncc(pa, sample_slice(img_b, b, pts))
    zero = score[len(shifts) // 2, len(shifts) // 2]
    if not np.isfinite(score).any():
        return {"ncc_no_shift": float("nan"), "ncc_best": float("nan"), "best_shift_along_line_mm": None, "best_shift_across_line_mm": None, "angle_between_planes_deg": ln["angle_between_planes_deg"]}
    i, j = np.unravel_index(np.nanargmax(score), score.shape)
    return {"ncc_no_shift": float(zero), "ncc_best": float(score[i, j]), "best_shift_along_line_mm": float(shifts[i]), "best_shift_across_line_mm": float(shifts[j]),
            "best_at_search_edge": bool(i in (0, len(shifts) - 1) or j in (0, len(shifts) - 1)), "angle_between_planes_deg": ln["angle_between_planes_deg"]}  # fmt: skip
