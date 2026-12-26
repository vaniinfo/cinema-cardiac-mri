"""Checkpoint preprocessing for SAX stacks, with recorded forward/inverse geometry.

Forward (native -> model grid), reproducing upstream CineMA preprocessing
(cinema/data/acdc/preprocess.py + the inference example):
  1. linear resampling to 1 x 1 x 10 mm,
  2. 192 x 192 in-plane window centred on a chosen physical point,
  3. per-frame clip to the 0.95/99.5 percentiles, normalise to [0, 1], cast to uint8,
  4. slices ordered base -> apex (as in the upstream ACDC sample),
  (5. per-frame min-max scaling + z padding happen in cinepipe.segment).
Steps 1-2 are one resampling onto an explicitly defined grid, so the transform
is fully described by (native grid, model grid, z flip) and is exactly invertible
for label maps by nearest-neighbour resampling back onto the native grid.

Unlike upstream's helper, the half-voxel origin shift is applied along the image
axes (upstream adds it to the origin without rotating, which is only right for
axis-aligned images).
"""

from __future__ import annotations

import numpy as np
import SimpleITK as sitk  # noqa: N813
from cinema.data.sitk import cast_to_uint8, clip_and_normalise_intensity_3d

from cinepipe.convert import Grid, from_sitk, to_sitk

# Typical base->apex direction of the LV long axis in LPS (left, anterior, inferior).
APEX_PRIOR_LPS = np.array([1.0, -1.0, -1.0]) / np.sqrt(3.0)


def base_to_apex_is_ascending(native: Grid) -> bool:
    """True if slice index increases from base to apex (anatomical prior, normal situs assumed)."""
    return float(native.matrix()[:, 2] @ APEX_PRIOR_LPS) > 0


def model_grid(
    native: Grid,
    centre_lps: np.ndarray,
    spacing: tuple[float, float, float] = (1.0, 1.0, 10.0),
    size_xy: tuple[int, int] = (192, 192),
    z_mode: str = "resample",
) -> Grid:
    """Grid the model sees. z_mode 'resample': through-plane resampling to spacing[2];
    'native': keep native slice positions (in-plane resampling only)."""
    m = native.matrix()
    if z_mode == "native":
        nz, dz = native.size[2], native.spacing[2]
    elif z_mode == "resample":
        dz = spacing[2]
        nz = int(np.round(native.size[2] * native.spacing[2] / dz))
    else:
        raise ValueError(z_mode)
    # in-plane: centre the window on the projection of centre_lps onto the first slice plane
    c_idx = native.physical_to_index(centre_lps)
    c_idx[2] = 0.0
    c0 = native.index_to_physical(c_idx)
    half = (np.array(size_xy) - 1) / 2.0
    origin = c0 - m[:, 0] * half[0] * spacing[0] - m[:, 1] * half[1] * spacing[1]
    # through-plane: align slab edges (voxel-centre origin shifts by half the spacing difference)
    origin = origin + m[:, 2] * 0.5 * (dz - native.spacing[2])
    return Grid(tuple(float(v) for v in origin), (spacing[0], spacing[1], float(dz)), native.direction, (*size_xy, nz))


def _resample(img: sitk.Image, grid: Grid, interpolator: int) -> sitk.Image:
    return sitk.Resample(
        img, grid.size, sitk.Transform(), interpolator, grid.origin, grid.spacing, grid.direction, 0, img.GetPixelID()
    )


def native_to_model(arr_xyzt: np.ndarray, native: Grid, target: Grid, flip_z: bool) -> np.ndarray:
    """Images native -> model grid, uint8 (x, y, z, t). flip_z reverses slice order for the model."""
    out = np.zeros((*target.size, arr_xyzt.shape[-1]), dtype=np.uint8)
    for t in range(arr_xyzt.shape[-1]):
        img = _resample(to_sitk(arr_xyzt[..., t].astype(np.float32), native), target, sitk.sitkLinear)
        img = cast_to_uint8(clip_and_normalise_intensity_3d(img, intensity_range=None))
        vol = from_sitk(img)
        out[..., t] = vol[:, :, ::-1] if flip_z else vol
    return out


def labels_model_to_native(labels_xyzt: np.ndarray, native: Grid, source: Grid, flip_z: bool) -> np.ndarray:
    """Label maps model grid -> native grid by nearest neighbour in physical coordinates.

    Inverse of the native_to_model geometry. Discrete labels cannot be interpolated, so every
    native slice receives the labels of the source slice nearest to it along the slice normal
    (see restoration_provenance); through-plane detail between source slices is lost.

    When the two grids have parallel axes (always the case for grids made by model_grid) the
    source slice is chosen once per native slice and only the in-plane resampling is left to
    the resampler. A plain 3D nearest-neighbour resampling decides the slice per voxel, and for
    a native slice midway between two source slices floating-point rounding can then mix voxels
    of both slices into one outline.
    """
    out = np.zeros((*native.size, labels_xyzt.shape[-1]), dtype=np.uint8)
    parallel = np.allclose(native.matrix(), source.matrix(), atol=1e-6)
    if parallel:
        # With parallel axes the mapping separates per axis. Each native index is mapped once to
        # its nearest source index (physical coordinates, round half up), identically for every
        # slice and phase, so no voxel-level rounding differences can arise.
        prov = restoration_provenance(native, source)
        o_idx = source.physical_to_index(native.index_to_physical([0.0, 0.0, 0.0]))
        kx = np.floor(o_idx[0] + np.arange(native.size[0]) * native.spacing[0] / source.spacing[0] + 0.5).astype(int)
        ky = np.floor(o_idx[1] + np.arange(native.size[1]) * native.spacing[1] / source.spacing[1] + 0.5).astype(int)
        ok_x, ok_y = (kx >= 0) & (kx < source.size[0]), (ky >= 0) & (ky < source.size[1])
    for t in range(labels_xyzt.shape[-1]):
        vol = labels_xyzt[..., t]
        vol = (vol[:, :, ::-1] if flip_z else vol).astype(np.uint8)
        if not parallel:
            out[..., t] = from_sitk(_resample(to_sitk(vol, source), native, sitk.sitkNearestNeighbor))
            continue
        for p in prov:
            z, k = p["native_slice"], p["source_slice"]
            if k is None:
                continue
            block = out[:, :, z, t]
            block[np.ix_(ok_x, ok_y)] = vol[:, :, k][np.ix_(kx[ok_x], ky[ok_y])]
    return out


def probabilities_model_to_native(
    probs_cxyz: np.ndarray, native: Grid, source: Grid, background_index: int = 0, tol: float = 5e-3
) -> tuple[np.ndarray, dict]:
    """Class probabilities on the source (model) grid -> native grid, for ONE frame.

    probs_cxyz is in source-grid order (not flipped for the model), shape (class, x, y, z).
    Each class map is resampled with trilinear interpolation in physical coordinates. Linear
    interpolation gives every class the same weights, so a set of probabilities that sums to 1
    still sums to 1 afterwards. Native points outside the source grid's extent (outside its
    in-plane window or beyond its first/last slice by more than half a slice) are out of
    field: they are set explicitly to background = 1, all other classes = 0. Within half a
    voxel of the grid border the resampler holds the border value (no data beyond it).

    The result is an interpolated prediction from the coarser model grid. It does not contain
    anatomical detail finer than the model's slice spacing.
    Returns (probabilities (class, x, y, z) float32, validity report). Raises if the restored
    probabilities are not valid (negative, > 1, or not summing to 1 within tol).
    """
    n_class = probs_cxyz.shape[0]
    out = np.zeros((n_class, *native.size), dtype=np.float32)
    for c in range(n_class):
        img = to_sitk(probs_cxyz[c].astype(np.float32), source)
        default = 1.0 if c == background_index else 0.0
        out[c] = from_sitk(sitk.Resample(img, native.size, sitk.Transform(), sitk.sitkLinear, native.origin, native.spacing,
                                         native.direction, default, sitk.sitkFloat32))  # fmt: skip
    inside = from_sitk(sitk.Resample(to_sitk(np.ones(source.size, np.uint8), source), native.size, sitk.Transform(),
                                     sitk.sitkNearestNeighbor, native.origin, native.spacing, native.direction, 0, sitk.sitkUInt8)) > 0  # fmt: skip
    total = out.sum(axis=0)
    report = {
        "min": float(out.min()), "max": float(out.max()),
        "max_abs_sum_minus_one": float(np.abs(total - 1.0).max()),
        "out_of_field_fraction": float(1.0 - inside.mean()),
        "out_of_field_all_background": bool((out[background_index][~inside] == 1.0).all()) if (~inside).any() else True,
    }  # fmt: skip
    if report["min"] < -tol or report["max"] > 1 + tol or report["max_abs_sum_minus_one"] > tol or not report["out_of_field_all_background"]:
        raise ValueError(f"restored probabilities are not valid: {report}")
    return out, report


def restoration_provenance(native: Grid, source: Grid) -> list[dict]:
    """Which source-grid slice each native slice receives under nearest-neighbour label restoration.

    Positions are compared in physical (LPS) coordinates along the slice normal; nothing is
    matched by array index. Per native slice:
      source_index_continuous: native slice centre expressed as a (fractional) source slice index;
      source_slice: the slice nearest-neighbour resampling reads (None if outside the source grid);
      offset_mm: source slice centre minus native slice centre along the native +z axis, i.e. how
                 far from this slice the labels were actually predicted;
      near_tie: the native slice lies (almost) midway between two source slices, so the choice
                between them is decided by rounding, not by anatomy;
      copy_of_previous: same source slice as the previous native slice (identical labels).
    """
    out: list[dict] = []
    prev = None
    for z in range(native.size[2]):
        ci = float(source.physical_to_index(native.index_to_physical([0.0, 0.0, float(z)]))[2])
        k = int(np.floor(ci + 0.5))  # ITK nearest neighbour: round half up
        inside = -0.5 <= ci < source.size[2] - 0.5
        frac = ci - np.floor(ci)
        out.append({
            "native_slice": z,
            "source_index_continuous": ci,
            "source_slice": k if inside else None,
            "offset_mm": float((k - ci) * source.spacing[2]) if inside else None,
            "near_tie": bool(abs(frac - 0.5) * source.spacing[2] < 0.1),
            "copy_of_previous": bool(inside and prev is not None and k == prev),
        })  # fmt: skip
        prev = k if inside else None
    return out


def slab_overhang_mm(native: Grid, source: Grid) -> tuple[float, float]:
    """How far the source grid's slab extends beyond the native slab at the low-z and high-z end (mm).

    Slab = slice centres +/- half the slice spacing. Positive = the source grid covers space in
    which no native data exist (values there are extrapolated by the resampler).
    """
    lo_native, hi_native = -0.5, native.size[2] - 0.5
    lo = float(native.physical_to_index(source.index_to_physical([0.0, 0.0, -0.5]))[2])
    hi = float(native.physical_to_index(source.index_to_physical([0.0, 0.0, source.size[2] - 0.5]))[2])
    return (lo_native - lo) * native.spacing[2], (hi - hi_native) * native.spacing[2]


def label_centroid_lps(labels_xyz: np.ndarray, grid: Grid, values: tuple[int, ...]) -> np.ndarray | None:
    """Physical centroid of the given labels on a grid (array in grid order, not flipped)."""
    idx = np.argwhere(np.isin(labels_xyz, values))
    if len(idx) == 0:
        return None
    return grid.index_to_physical(idx.mean(axis=0))
