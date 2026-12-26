"""Model grid <-> source grid mapping on synthetic geometry with a shape that changes along z.

A cone (radius shrinking along the slice normal) makes through-plane mis-assignment visible:
a restored slice has the radius of the position it was really predicted at.
Covers different slice spacings, origins, orientations and slice-order flips.
"""

import numpy as np
import pytest

from cinepipe.convert import Grid
from cinepipe.measure import LV
from cinepipe.preprocess import (
    labels_model_to_native,
    model_grid,
    probabilities_model_to_native,
    native_to_model,
    restoration_provenance,
    slab_overhang_mm,
)
from test_series_analysis import COL, NORMAL, ROW

R0_MM, SLOPE = 34.0, 0.22  # cone radius (mm) = R0 - SLOPE * distance along the normal from slice 0


def make_grid(dz: float, origin, reverse_normal: bool, n_slices: int = 12) -> Grid:
    # swapping the in-plane axes reverses the normal (row x col), giving the opposite stacking direction
    x_dir, y_dir = (COL, ROW) if reverse_normal else (ROW, COL)
    normal = np.cross(x_dir, y_dir)
    assert np.allclose(normal, -NORMAL if reverse_normal else NORMAL)
    d = np.stack([x_dir, y_dir, normal], axis=1)
    return Grid(tuple(origin), (1.25, 1.25, dz), tuple(d.reshape(-1)), (200, 200, n_slices))


def cone(grid: Grid, centre_idx=(110.0, 92.0), z_range=(1, 11)) -> np.ndarray:
    x, y = np.meshgrid(np.arange(grid.size[0]), np.arange(grid.size[1]), indexing="ij")
    r = np.hypot((x - centre_idx[0]) * grid.spacing[0], (y - centre_idx[1]) * grid.spacing[1])
    lab = np.zeros(grid.size, np.uint8)
    for z in range(*z_range):
        lab[:, :, z] = (r <= R0_MM - SLOPE * z * grid.spacing[2]) * LV
    return lab


def area_mm2(mask_xy: np.ndarray, spacing) -> float:
    return float((mask_xy > 0).sum() * spacing[0] * spacing[1])


@pytest.mark.parametrize("dz", [6.0, 8.0, 10.0])
@pytest.mark.parametrize("origin", [(-100.0, -80.0, 120.0), (37.5, 12.25, -310.0)])
@pytest.mark.parametrize("reverse_normal", [False, True])
@pytest.mark.parametrize("flip_z", [False, True])
def test_restoration_uses_physical_position(dz, origin, reverse_normal, flip_z):
    native = make_grid(dz, origin, reverse_normal)
    lab = cone(native)
    centre_idx = (110.0, 92.0)
    target = model_grid(native, native.index_to_physical([*centre_idx, 0]))
    model_img = native_to_model((lab > 0).astype(np.float32)[..., None] * 100.0, native, target, flip_z)
    model_lab = (model_img > 127).astype(np.uint8) * LV  # stands in for the network output (model order)
    back = labels_model_to_native(model_lab, native, target, flip_z)[..., 0]
    model_unflipped = model_lab[:, :, ::-1, 0] if flip_z else model_lab[..., 0]  # in target-grid order

    prov = restoration_provenance(native, target)
    assert len(prov) == native.size[2]
    lo, hi = slab_overhang_mm(native, target)
    assert lo == pytest.approx(0.0, abs=1e-6)  # slab starts are aligned by construction
    assert hi == pytest.approx(target.size[2] * 10.0 - native.size[2] * dz, abs=1e-6)

    for p in prov:
        z, k = p["native_slice"], p["source_slice"]
        if k is None:
            assert not back[:, :, z].any()  # outside the model grid -> nothing restored, no stale labels
            continue
        assert abs(p["offset_mm"]) <= 5.0 + 1e-6  # never further than half a model slice
        # the restored slice is the source slice at that physical position (area equal up to in-plane rounding)
        a_back = area_mm2(back[:, :, z], native.spacing)
        assert a_back == pytest.approx(area_mm2(model_unflipped[:, :, k], target.spacing), rel=0.03, abs=30.0)
        # every voxel of the restored slice comes from that one source slice (no mixing of two slices)
        only_k = np.zeros_like(model_lab)
        (only_k[:, :, ::-1, 0] if flip_z else only_k[..., 0])[:, :, k] = model_unflipped[:, :, k]
        assert np.array_equal(labels_model_to_native(only_k, native, target, flip_z)[:, :, z, 0], back[:, :, z])
        if back[:, :, z].any() and lab[:, :, z].any():
            # in-plane position is preserved for any origin / orientation
            c_back = np.argwhere(back[:, :, z]).mean(axis=0)
            assert np.linalg.norm((c_back - np.array(centre_idx)) * 1.25) < 0.8

    # volume measured with each grid's own geometry. The hard-edged test object loses up to half a
    # model slice at each end when the blended image is thresholded, hence the loose tolerance.
    v_true = float(lab.sum() / LV * np.prod(native.spacing) / 1000.0)
    v_model = float(model_unflipped.sum() / LV * np.prod(target.spacing) / 1000.0)
    assert v_model == pytest.approx(v_true, rel=0.08)

    if dz == 10.0:  # same slice spacing: one-to-one, no through-plane loss
        assert all(abs(p["offset_mm"]) < 1e-6 and not p["copy_of_previous"] for p in prov)
        inter = ((back == LV) & (lab == LV)).sum()
        assert 2 * inter / ((back == LV).sum() + (lab == LV).sum()) > 0.97


def test_documented_loss_for_8mm_stack_on_10mm_grid():
    """12 x 8 mm slices -> 10 x 10 mm model slices: offsets up to 5 mm and two copied slices."""
    native = make_grid(8.0, (-100.0, -80.0, 120.0), False)
    target = model_grid(native, native.index_to_physical([110.0, 92.0, 0]))
    prov = restoration_provenance(native, target)
    assert target.size[2] == 10
    assert [round(p["source_index_continuous"], 3) for p in prov[:4]] == [-0.1, 0.7, 1.5, 2.3]
    assert max(abs(p["offset_mm"]) for p in prov) == pytest.approx(5.0, abs=1e-6)
    assert sum(p["near_tie"] for p in prov) == 2 and sum(p["copy_of_previous"] for p in prov) == 2
    assert slab_overhang_mm(native, target)[1] == pytest.approx(4.0, abs=1e-6)
    # the restored cone shows it: a copied slice has the same area as its neighbour although the true radius differs
    lab = cone(native)
    model_lab = (native_to_model((lab > 0).astype(np.float32)[..., None] * 100.0, native, target, False) > 127).astype(np.uint8) * LV
    back = labels_model_to_native(model_lab, native, target, False)[..., 0]
    copies = [p["native_slice"] for p in prov if p["copy_of_previous"]]
    found = [z for z in range(1, native.size[2]) if back[:, :, z].any() and np.array_equal(back[:, :, z], back[:, :, z - 1])]
    assert found == copies and len(copies) == 2
    for z in found:
        assert lab[:, :, z].sum() < lab[:, :, z - 1].sum()  # the true shape does change between these slices


def test_non_parallel_grids_fall_back_to_3d_resampling():
    native = make_grid(8.0, (-100.0, -80.0, 120.0), False)
    # axes swapped (normal reversed); origin moved to the far end so that the two stacks overlap
    other = make_grid(8.0, tuple(native.index_to_physical([0.0, 0.0, 11.0])), True)
    lab = cone(native)[..., None]
    back = labels_model_to_native(lab, other, native, False)[..., 0]
    assert back.shape == other.size and back.any()


def soft_cone_probs(native: Grid, target: Grid) -> np.ndarray:
    """Two-class probabilities on the model grid for the cone: P(object) = blended image / 255."""
    lab = cone(native)
    img = native_to_model((lab > 0).astype(np.float32)[..., None] * 100.0, native, target, False)[..., 0].astype(np.float32) / 255.0
    return np.stack([1.0 - img, img]).astype(np.float16)


@pytest.mark.parametrize("dz", [6.0, 8.0, 10.0])
@pytest.mark.parametrize("origin", [(-100.0, -80.0, 120.0), (37.5, 12.25, -310.0)])
@pytest.mark.parametrize("reverse_normal", [False, True])
def test_probability_restoration_is_valid_and_positioned(dz, origin, reverse_normal):
    native = make_grid(dz, origin, reverse_normal)
    lab = cone(native)
    centre_idx = (110.0, 92.0)
    target = model_grid(native, native.index_to_physical([*centre_idx, 0]))
    probs = soft_cone_probs(native, target)
    restored, rep = probabilities_model_to_native(probs, native, target)
    assert restored.shape == (2, *native.size)
    assert rep["min"] >= -1e-3 and rep["max"] <= 1 + 1e-3 and rep["max_abs_sum_minus_one"] < 5e-3
    # out of field (outside the 192 mm window): background exactly 1
    assert rep["out_of_field_fraction"] > 0 and rep["out_of_field_all_background"]
    assert restored[0, 0, 0, 5] == 1.0 and restored[1, 0, 0, 5] == 0.0
    labels = restored.argmax(axis=0)
    for z in range(native.size[2]):
        if labels[:, :, z].any() and lab[:, :, z].any():
            c_back = np.argwhere(labels[:, :, z]).mean(axis=0)
            assert np.linalg.norm((c_back - np.array(centre_idx)) * 1.25) < 0.8  # in-plane position kept
    # interior slices: restored area tracks the true (changing) cone area at each native position
    for z in range(3, native.size[2] - 3):
        assert area_mm2(labels[:, :, z], native.spacing) == pytest.approx(area_mm2(lab[:, :, z], native.spacing), rel=0.06)
    if dz == 10.0:
        inter = ((labels > 0) & (lab > 0)).sum()
        assert 2 * inter / ((labels > 0).sum() + (lab > 0).sum()) > 0.97


def test_probability_restoration_removes_copies_but_not_coarseness():
    """8 mm stack, 10 mm model grid: slices that were copies under nearest neighbour now differ, and a
    slice midway between two model slices is their average. Detail finer than 10 mm is not recovered."""
    native = make_grid(8.0, (-100.0, -80.0, 120.0), False)
    target = model_grid(native, native.index_to_physical([110.0, 92.0, 0]))
    probs = soft_cone_probs(native, target)
    restored, _ = probabilities_model_to_native(probs, native, target)
    labels = restored.argmax(axis=0)
    prov = restoration_provenance(native, target)
    for z in [p["native_slice"] for p in prov if p["copy_of_previous"]]:
        assert not np.array_equal(labels[:, :, z], labels[:, :, z - 1])
    # midway slice (native 2 sits at model index 1.5): probability = mean of model slices 1 and 2, sampled in-plane
    z = next(p["native_slice"] for p in prov if p["near_tie"])
    k = int(np.floor(prov[z]["source_index_continuous"] + 1e-6))
    mid = 0.5 * (probs[1, :, :, k].astype(np.float32) + probs[1, :, :, k + 1].astype(np.float32))
    one = np.zeros_like(probs)
    one[1, :, :, k] = one[1, :, :, k + 1] = mid
    one[0] = 1.0 - one[1]
    expected, _ = probabilities_model_to_native(one, native, target)
    assert np.allclose(restored[1, :, :, z], expected[1, :, :, z], atol=2e-3)
    # an invalid input (does not sum to 1) is rejected, not silently renormalised
    bad = probs.copy()
    bad[1] *= 0.5
    with pytest.raises(ValueError, match="not valid"):
        probabilities_model_to_native(bad, native, target)
