"""T32: trace what happens to the end slices of a stack through the OFFICIAL preprocessing and restoration. Synthetic only.

The official functions are used unchanged: `preprocess.model_grid` (slice count by numpy round, first slab edges aligned),
`preprocess._resample` with sitkLinear (the resampler inside `native_to_model`), `preprocess.native_to_model` (adds per-volume
min-max scaling and uint8) and `preprocess.labels_model_to_native` (nearest-neighbour restoration).

Tracers (every voxel of every plane is examined, not one centre voxel):
  slice code: native slice k holds the constant BASE + STEP * k over the whole plane, so a linearly resampled value v decodes
              to the native position (v - BASE) / STEP it was read from (fractional = interpolated between two slices);
  terminal marker: a separate image with 1.0 in a central patch of the LAST native slice only; its resampled value is the
              weight of last-slice content in each model voxel (1.0 = a copy of the last slice);
  restoration code: a model label map whose slice k holds k + 1 everywhere; restored to the native grid it shows which model
              slice each native voxel receives (0 = none).

Physical coverage (slab extents and overhangs) is computed from the grids alone and reported separately from what the
resampler put into the slices (fill, copy, interpolation) and from what restoration carries back.
"""

from __future__ import annotations

import numpy as np
import SimpleITK as sitk

from cinepipe.convert import Grid, from_sitk, to_sitk

BASE, STEP = 100.0, 10.0
TOL = 1e-3          # decoding tolerance in native slice units
EDGE_TOL = 1e-6     # "exactly on the slab edge" tolerance in native slice units


def native_grid(n_slices: int, dz: float, direction=(1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), origin=(0.0, 0.0, 0.0),
                in_plane_mm: float = 1.37, n_xy: int = 192) -> Grid:
    """Native stack whose in-plane field of view (n_xy * in_plane_mm) is wider than the 192 mm model plane, so every model
    voxel lies inside the native field in-plane and only the through-plane direction decides its value."""
    return Grid(tuple(float(v) for v in origin), (in_plane_mm, in_plane_mm, float(dz)), tuple(float(v) for v in direction),
                (n_xy, n_xy, n_slices))


def geometric_class(ci: float, n: int) -> str:
    """Where a model slice centre (in native slice index units) lies relative to the native stack."""
    if ci < -0.5 - EDGE_TOL or ci > n - 0.5 + EDGE_TOL:
        return "outside_slab"
    if abs(ci - (n - 0.5)) <= EDGE_TOL or abs(ci + 0.5) <= EDGE_TOL:
        return "on_slab_edge"
    if ci > n - 1 + EDGE_TOL or ci < -EDGE_TOL:
        return "between_last_centre_and_slab_edge"
    return "between_native_centres"


def observed_class(v: np.ndarray, n: int) -> dict:
    """Per-voxel classification of one model plane of the slice-code image."""
    dec = (v - BASE) / STEP
    zero = v == 0
    integer = np.isclose(dec, np.round(dec), atol=TOL) & ~zero
    last = integer & np.isclose(dec, n - 1, atol=TOL)
    first = integer & np.isclose(dec, 0, atol=TOL)
    interp = ~zero & ~integer & (dec > -TOL) & (dec < n - 1 + TOL)
    other = ~(zero | integer | interp)
    tot = v.size
    return {"frac_zero": zero.sum() / tot, "frac_exact_native_slice": integer.sum() / tot,
            "frac_exact_last_native_slice": last.sum() / tot, "frac_exact_first_native_slice": first.sum() / tot,
            "frac_interpolated": interp.sum() / tot, "frac_other": other.sum() / tot,
            "decoded_min": float(np.nanmin(np.where(zero, np.nan, dec))) if (~zero).any() else None,
            "decoded_max": float(np.nanmax(np.where(zero, np.nan, dec))) if (~zero).any() else None}


def summarise_plane(cls: dict, geom: str | None = None) -> str:
    """One label for the whole plane: uniform classes only; anything mixed is reported as mixed. An exact end-slice value
    in a plane whose centre lies beyond the last (or before the first) native slice centre is a copy of that end slice."""
    if geom in ("between_last_centre_and_slab_edge", "on_slab_edge") and (
            cls["frac_exact_last_native_slice"] == 1.0 or cls["frac_exact_first_native_slice"] == 1.0):
        return "copy_of_end_slice"
    if cls["frac_zero"] == 1.0:
        return "zero_filled"
    if cls["frac_exact_native_slice"] == 1.0:
        return "exact_native_slice"
    if cls["frac_interpolated"] == 1.0:
        return "interpolated"
    end = max(cls["frac_exact_last_native_slice"], cls["frac_exact_first_native_slice"])
    if geom == "on_slab_edge" and cls["frac_zero"] > 0 and end > 0 and abs(cls["frac_zero"] + end - 1.0) < 1e-12:
        return "mixed_zero_and_end_copy"   # floating-point rounding decides per voxel (T32)
    return "mixed"


def trace_case(n_slices: int, dz: float, direction=(1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), origin=(0.0, 0.0, 0.0),
               centre_offset_mm=(0.0, 0.0), dz_model: float = 10.0, size_xy=(192, 192)) -> tuple[dict, list[dict], list[dict]]:
    """Trace one synthetic stack through the official pipeline. Returns (case summary, per-model-slice rows,
    per-native-slice restoration rows)."""
    from cinepipe.preprocess import _resample, base_to_apex_is_ascending, labels_model_to_native, model_grid, \
        native_to_model, restoration_provenance, slab_overhang_mm
    nat = native_grid(n_slices, dz, direction, origin)
    m = nat.matrix()
    centre = nat.index_to_physical([(nat.size[0] - 1) / 2, (nat.size[1] - 1) / 2, (n_slices - 1) / 2]) \
        + m[:, 0] * centre_offset_mm[0] + m[:, 1] * centre_offset_mm[1]
    g = model_grid(nat, centre, (1.0, 1.0, dz_model), size_xy, "resample")
    nz = g.size[2]
    code = np.broadcast_to((BASE + STEP * np.arange(n_slices, dtype=np.float32)), nat.size).copy()
    marker = np.zeros(nat.size, np.float32)
    cx, cy = nat.size[0] // 2, nat.size[1] // 2
    marker[cx - 20:cx + 20, cy - 20:cy + 20, -1] = 1.0
    code_m = from_sitk(_resample(to_sitk(code, nat), g, sitk.sitkLinear))
    mark_m = from_sitk(_resample(to_sitk(marker, nat), g, sitk.sitkLinear))
    flip = bool(base_to_apex_is_ascending(nat))
    official_u8 = native_to_model(code[..., None], nat, g, flip)[..., 0]
    official_u8 = official_u8[:, :, ::-1] if flip else official_u8          # back to grid order for comparison
    lo, hi = slab_overhang_mm(nat, g)

    slices = []
    for k in range(nz):
        ci = float(nat.physical_to_index(g.index_to_physical([0.0, 0.0, float(k)]))[2])
        cls = observed_class(code_m[:, :, k], n_slices)
        mk = mark_m[:, :, k]
        geom = geometric_class(ci, n_slices)
        slices.append({"model_slice": k, "centre_native_index": ci, "geometric_class": geom,
                       "observed_plane": summarise_plane(cls, geom), **cls,
                       "terminal_marker_max_weight": float(mk.max()),
                       "terminal_marker_voxels": int((mk > 0).sum()),
                       "official_uint8_plane_all_zero": bool((official_u8[:, :, k] == 0).all())})

    lab = np.broadcast_to(np.arange(1, nz + 1, dtype=np.uint8), g.size).copy()[..., None]
    lab_in = lab[:, :, ::-1] if flip else lab                                 # labels as the model would emit them
    back = labels_model_to_native(lab_in, nat, g, flip)[..., 0]
    prov = restoration_provenance(nat, g)
    plane_of = {s["model_slice"]: s["observed_plane"] for s in slices}
    natrows = []
    for z in range(n_slices):
        vals = back[:, :, z]
        nzv = vals[vals > 0]
        src = sorted(set(int(v) - 1 for v in np.unique(nzv)))
        p = prov[z]
        natrows.append({"native_slice": z, "source_model_slices": ";".join(map(str, src)) if src else "",
                        "n_distinct_sources": len(src), "receives_nothing": len(src) == 0,
                        "provenance_source_slice": p["source_slice"], "offset_mm": p["offset_mm"],
                        "copy_of_previous": p["copy_of_previous"], "near_tie": p["near_tie"],
                        "source_plane_content": plane_of.get(src[0], "") if len(src) == 1 else ("" if not src else "multiple"),
                        "restored_footprint_voxels": int((vals > 0).sum())})

    by_plane = lambda name: sum(s["observed_plane"] == name for s in slices)  # noqa: E731
    last = slices[-1]
    case = {
        "native_slices": n_slices, "native_spacing_mm": dz, "model_slices": nz, "flip_z": flip,
        "physical_native_slab_mm": n_slices * dz, "physical_model_slab_mm": nz * dz_model,
        "physical_overhang_first_mm": lo, "physical_overhang_last_mm": hi,
        "physical_native_mm_outside_model_slab": max(0.0, -hi) + max(0.0, -lo),
        "model_slices_interpolated": by_plane("interpolated"), "model_slices_exact_native": by_plane("exact_native_slice"),
        "model_slices_copy_of_end_slice": by_plane("copy_of_end_slice"), "model_slices_zero_filled": by_plane("zero_filled"),
        "model_slices_mixed_zero_and_end_copy": by_plane("mixed_zero_and_end_copy"),
        "model_slices_mixed": by_plane("mixed"),
        "last_model_slice_frac_zero": last["frac_zero"],
        "last_model_slice_geometric_class": last["geometric_class"], "last_model_slice_observed": last["observed_plane"],
        "last_model_slice_centre_native_index": last["centre_native_index"],
        "last_model_slice_terminal_marker_weight": last["terminal_marker_max_weight"],
        "last_model_slice_official_uint8_all_zero": last["official_uint8_plane_all_zero"],
        "max_terminal_marker_weight_any_slice": max(s["terminal_marker_max_weight"] for s in slices),
        "native_slices_receiving_nothing": sum(r["receives_nothing"] for r in natrows),
        "native_slices_with_mixed_sources": sum(r["n_distinct_sources"] > 1 for r in natrows),
        "native_slices_restored_from_zero_filled": sum(r["source_plane_content"] == "zero_filled" for r in natrows),
        "native_slices_restored_from_end_copy": sum(r["source_plane_content"] == "copy_of_end_slice" for r in natrows),
        "native_slices_restored_from_mixed_edge": sum(r["source_plane_content"] == "mixed_zero_and_end_copy" for r in natrows),
        "native_slices_restored_as_copy_of_previous": sum(r["copy_of_previous"] for r in natrows),
        "last_native_slice_source": natrows[-1]["source_model_slices"],
        "last_native_slice_source_content": natrows[-1]["source_plane_content"],
        "geometry_vs_observed_mismatch": sum(
            not _consistent(s["geometric_class"], s["observed_plane"]) for s in slices),
    }
    return case, slices, natrows


def _consistent(geom: str, obs: str) -> bool:
    """Expected observed content for each geometric position; on the slab edge either zero or copy is possible."""
    allowed = {"between_native_centres": {"interpolated", "exact_native_slice"},
               "between_last_centre_and_slab_edge": {"copy_of_end_slice"},
               "on_slab_edge": {"zero_filled", "copy_of_end_slice", "mixed_zero_and_end_copy"},
               "outside_slab": {"zero_filled"}}
    return obs in allowed[geom]
