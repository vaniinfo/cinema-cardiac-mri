"""Geometry conditions for the limited public geometry pilot (task T10; protocol v0.3 section 9). Pure numpy/SimpleITK; no model.

Each helper builds the INPUT of one condition; the model and the official two-pass procedure are unchanged. One factor changes
at a time:
  subsample_stack   5 -> 10 mm by keeping every second slice (offset 0 = even, 1 = odd); no interpolation; images and reference
                    masks subsampled identically. The new grid keeps the physical slice positions.
  resample_stack_z  images linearly interpolated through-plane to another slice spacing (5 -> 8 mm simulation), slab edges
                    aligned as cinepipe.preprocess.model_grid does; in-plane unchanged. Not a real thicker-slice acquisition.
  native_to_model_interp  the official image resampling with a chosen interpolator (linear = official; nearest = condition e).
  shifted_centre    the pass-2 window centre moved along a model-grid in-plane axis (condition f).
  window_checks / coverage  edge and coverage bookkeeping.
  phantom_*         label-only phantoms with an analytic volume (condition d).
"""

from __future__ import annotations

import math

import numpy as np
import SimpleITK as sitk  # noqa: N813
from cinema.data.sitk import cast_to_uint8, clip_and_normalise_intensity_3d

from cinepipe.convert import Grid, from_sitk, to_sitk
from cinepipe.preprocess import _resample, slab_overhang_mm

INTERPOLATORS = {"linear": sitk.sitkLinear, "nearest": sitk.sitkNearestNeighbor}


def subsample_stack(native: Grid, arr: np.ndarray, offset: int) -> tuple[Grid, np.ndarray, np.ndarray]:
    """Keep slices offset, offset+2, ... of a (x, y, z[, t]) array. Returns the new grid, the array and the kept native indices."""
    if offset not in (0, 1):
        raise ValueError("offset must be 0 (even) or 1 (odd)")
    keep = np.arange(offset, native.size[2], 2)
    if len(keep) == 0:
        raise ValueError("no slices left")
    origin = native.index_to_physical([0.0, 0.0, float(offset)])
    g = Grid(tuple(float(v) for v in origin), (native.spacing[0], native.spacing[1], 2 * native.spacing[2]), native.direction,
             (native.size[0], native.size[1], len(keep)))
    return g, arr[:, :, keep, ...], keep


def resample_grid_z(native: Grid, dz: float) -> Grid:
    """Same in-plane grid, through-plane spacing dz, n = round(coverage / dz), first slab edge aligned with the native one."""
    nz = int(np.round(native.size[2] * native.spacing[2] / dz))
    m = native.matrix()
    origin = np.asarray(native.origin) + m[:, 2] * 0.5 * (dz - native.spacing[2])
    return Grid(tuple(float(v) for v in origin), (native.spacing[0], native.spacing[1], float(dz)), native.direction,
                (native.size[0], native.size[1], nz))


def resample_stack_z(native: Grid, arr_xyzt: np.ndarray, dz: float) -> tuple[Grid, np.ndarray]:
    """Images (x, y, z, t) linearly interpolated through-plane onto resample_grid_z(native, dz). Outside the native extent = 0."""
    g = resample_grid_z(native, dz)
    out = np.zeros((*g.size, arr_xyzt.shape[-1]), np.float32)
    for t in range(arr_xyzt.shape[-1]):
        out[..., t] = from_sitk(_resample(to_sitk(arr_xyzt[..., t].astype(np.float32), native), g, sitk.sitkLinear))
    return g, out


def native_to_model_interp(arr_xyzt: np.ndarray, native: Grid, target: Grid, interpolation: str) -> np.ndarray:
    """cinepipe.preprocess.native_to_model (flip_z False) with a chosen image interpolator. 'linear' reproduces the official one."""
    interp = INTERPOLATORS[interpolation]
    out = np.zeros((*target.size, arr_xyzt.shape[-1]), dtype=np.uint8)
    for t in range(arr_xyzt.shape[-1]):
        img = _resample(to_sitk(arr_xyzt[..., t].astype(np.float32), native), target, interp)
        img = cast_to_uint8(clip_and_normalise_intensity_3d(img, intensity_range=None))
        out[..., t] = from_sitk(img)
    return out


def shifted_centre(centre_lps: np.ndarray, native: Grid, axis: int, mm: float) -> np.ndarray:
    """Centre moved by `mm` along in-plane grid axis 0 (x) or 1 (y); model grids share the native direction."""
    if axis not in (0, 1):
        raise ValueError("axis must be 0 or 1")
    return np.asarray(centre_lps, float) + native.matrix()[:, axis] * float(mm)


def ref_outside_window(ref_xyz: np.ndarray, native: Grid, model: Grid, value: int) -> dict:
    """Reference voxels of one label whose centres fall outside the model window in-plane (cut by the crop)."""
    idx = np.argwhere(ref_xyz == value)
    if len(idx) == 0:
        return {"n_ref_voxels": 0, "n_outside": 0, "fraction_outside": np.nan}
    mi = model.physical_to_index(native.index_to_physical(idx.astype(float)))
    out = (mi[:, 0] < -0.5) | (mi[:, 0] > model.size[0] - 0.5) | (mi[:, 1] < -0.5) | (mi[:, 1] > model.size[1] - 0.5)
    return {"n_ref_voxels": int(len(idx)), "n_outside": int(out.sum()), "fraction_outside": float(out.mean())}


def prediction_touches_edge(lab_xyz: np.ndarray) -> bool:
    """Any non-background label in the outermost in-plane row/column of the model window."""
    return bool(lab_xyz[0].any() or lab_xyz[-1].any() or lab_xyz[:, 0].any() or lab_xyz[:, -1].any())


def coverage(native: Grid, model: Grid, max_slices: int = 16) -> dict:
    """Physical through-plane coverage (slab thickness = spacing assumed), overhang and the 16-slice input limit."""
    lo, hi = slab_overhang_mm(native, model)
    return {"native_slices": native.size[2], "native_spacing_mm": native.spacing[2],
            "native_coverage_mm": native.size[2] * native.spacing[2], "model_slices": model.size[2],
            "model_coverage_mm": model.size[2] * model.spacing[2],
            "coverage_difference_mm": model.size[2] * model.spacing[2] - native.size[2] * native.spacing[2],
            "model_overhang_first_mm": lo, "model_overhang_last_mm": hi, "exceeds_16_slices": model.size[2] > max_slices}


# ---------- T22: coverage rounding on synthetic stacks (official preprocessing unchanged) ----------

ROUNDING_RULES = ("official", "floor", "ceil")


def model_grid_with_rule(native: Grid, centre_lps: np.ndarray, rule: str = "official", dz: float = 10.0) -> Grid:
    """cinepipe.preprocess.model_grid (z_mode 'resample'); 'floor' / 'ceil' are HYPOTHETICAL slice counts for comparison only.

    'official' calls model_grid itself (numpy round, half to even). The alternatives keep its origin and alignment and change
    only the number of slices; they are never used for inference.
    """
    from cinepipe.preprocess import model_grid
    g = model_grid(native, centre_lps, spacing=(1.0, 1.0, dz), size_xy=(32, 32), z_mode="resample")
    if rule == "official":
        return g
    ratio = native.size[2] * native.spacing[2] / dz
    nz = int(math.floor(ratio + 1e-9)) if rule == "floor" else int(math.ceil(ratio - 1e-9))
    return Grid(g.origin, g.spacing, g.direction, (g.size[0], g.size[1], nz))


def coverage_rounding_case(n_slices: int, dz_native: float, rule: str = "official") -> dict:
    """Synthetic axis-aligned stack: slice count, alignment, boundary fill and restored extent on the model grid.

    Boundary fill: a constant image (100 in every native slice) and a slice-number ramp (k + 1 in slice k) are resampled
    linearly to the model grid exactly as images are (sitkLinear, default 0); the value in each model slice shows whether a
    model slice outside the native slab is zero, partly filled or a copy of the edge slice.
    Restored extent: a mask filling every model slice is restored to the native grid (nearest neighbour, as for predictions);
    native slices that receive nothing are outside the model extent. Volumes: a cylinder filling every native slice.
    """
    from cinepipe.preprocess import _resample, labels_model_to_native, restoration_provenance
    native = Grid((0.0, 0.0, 0.0), (1.0, 1.0, float(dz_native)), (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), (32, 32, n_slices))
    g = model_grid_with_rule(native, np.array([15.5, 15.5, 0.0]), rule)
    lo, hi = slab_overhang_mm(native, g)
    const = np.full(native.size, 100.0, np.float32)
    ramp = np.broadcast_to(np.arange(1, n_slices + 1, dtype=np.float32), native.size).copy()
    c_m = from_sitk(_resample(to_sitk(const, native), g, sitk.sitkLinear))[16, 16, :]
    r_m = from_sitk(_resample(to_sitk(ramp, native), g, sitk.sitkLinear))[16, 16, :]
    # native slab edges and model slice centres in native index units
    centres_native_idx = [float(native.physical_to_index(g.index_to_physical([0.0, 0.0, float(k)]))[2]) for k in range(g.size[2])]
    full = np.ones((*g.size, 1), np.uint8)
    back = labels_model_to_native(full, native, g, False)[..., 0]
    covered = back.any(axis=(0, 1))
    prov = restoration_provenance(native, g)
    yy, xx = np.meshgrid(np.arange(32), np.arange(32), indexing="ij")
    disc = ((xx - 15.5) ** 2 + (yy - 15.5) ** 2) <= 10.0 ** 2
    cyl = np.repeat(disc[:, :, None], n_slices, axis=2)
    cyl_m = from_sitk(_resample(to_sitk(cyl.astype(np.uint8), native), g, sitk.sitkNearestNeighbor)) > 0
    cyl_back = labels_model_to_native(cyl_m[..., None].astype(np.uint8), native, g, False)[..., 0] > 0
    v_native = float(cyl.sum()) * native.voxel_volume_ml()
    return {
        "native_slices": n_slices, "native_spacing_mm": dz_native, "rule": rule,
        "native_coverage_mm": n_slices * dz_native, "ratio_coverage_over_10mm": n_slices * dz_native / 10.0,
        "model_slices": g.size[2], "model_coverage_mm": g.size[2] * g.spacing[2],
        "coverage_difference_mm": g.size[2] * g.spacing[2] - n_slices * dz_native,
        "first_slab_edges_aligned": bool(abs(lo) < 1e-6), "overhang_first_mm": lo, "overhang_last_mm": hi,
        "last_model_slice_centre_native_index": centres_native_idx[-1],
        "last_model_slice_constant_value": float(c_m[-1]), "last_model_slice_ramp_value": float(r_m[-1]),
        "last_native_slice_ramp_value": float(n_slices),
        "model_slices_zero_filled": int((c_m == 0).sum()),
        "model_slices_partially_filled": int(((c_m > 0) & (c_m < 100 - 1e-3)).sum()),
        "native_slices_without_prediction_after_restoration": int((~covered).sum()),
        "native_mm_without_prediction": float((~covered).sum() * dz_native),
        "native_slices_outside_model_extent_by_provenance": sum(p["source_slice"] is None for p in prov),
        "cylinder_native_ml": v_native, "cylinder_model_grid_ml": float(cyl_m.sum()) * g.voxel_volume_ml(),
        "cylinder_restored_ml": float(cyl_back.sum()) * native.voxel_volume_ml(),
    }


# ---------- label-only phantoms (condition d) ----------

def ellipsoid_volume_ml(a: float, b: float, c: float) -> float:
    return 4.0 / 3.0 * math.pi * a * b * c / 1000.0


def phantom_mask(grid: Grid, centre: np.ndarray, radii: tuple[float, float, float], supersample: int = 5) -> np.ndarray:
    """Axis-aligned ellipsoid sampled with partial volume through the slab: a voxel is inside if >= 50 % of `supersample`
    sub-positions across its slab thickness (and its in-plane centre) lie inside. Grid must be axis-aligned (identity)."""
    nx, ny, nz = grid.size
    ix, iy = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
    out = np.zeros(grid.size, bool)
    sub = (np.arange(supersample) + 0.5) / supersample - 0.5
    for z in range(nz):
        frac = np.zeros((nx, ny))
        for s in sub:
            p = grid.index_to_physical(np.stack([ix, iy, np.full_like(ix, z, dtype=float) + s], -1).reshape(-1, 3).astype(float))
            r = (((p - centre) / np.asarray(radii)) ** 2).sum(1).reshape(nx, ny)
            frac += r <= 1.0
        out[:, :, z] = frac / supersample >= 0.5
    return out


def mask_volume_ml(mask: np.ndarray, grid: Grid) -> float:
    return float(mask.sum()) * grid.voxel_volume_ml()
