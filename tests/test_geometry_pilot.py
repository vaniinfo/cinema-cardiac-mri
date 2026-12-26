"""T10 geometry-condition helpers (cinepipe.geometry_pilot). Synthetic data only."""

import numpy as np
import pytest

from cinepipe.convert import Grid
from cinepipe.geometry_pilot import (
    coverage, ellipsoid_volume_ml, mask_volume_ml, native_to_model_interp, phantom_mask, prediction_touches_edge,
    ref_outside_window, resample_grid_z, resample_stack_z, shifted_centre, subsample_stack,
)
from cinepipe.preprocess import model_grid, native_to_model

ID = (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0)


def g(nz=17, dz=5.0, n=40, sp=1.5):
    return Grid((0.0, 0.0, 0.0), (sp, sp, dz), ID, (n, n, nz))


def test_subsample_keeps_physical_slice_positions_and_offsets():
    nat = g()
    arr = np.arange(17)[None, None, :, None] * np.ones((40, 40, 17, 2))
    for off, n in ((0, 9), (1, 8)):
        gs, a, keep = subsample_stack(nat, arr, off)
        assert gs.size[2] == n and gs.spacing[2] == 10.0 and list(keep) == list(range(off, 17, 2))
        for k, z in enumerate(keep):
            assert np.allclose(gs.index_to_physical([0, 0, k]), nat.index_to_physical([0, 0, z]))
            assert (a[:, :, k] == z).all()
    with pytest.raises(ValueError):
        subsample_stack(nat, arr, 2)


def test_resample_grid_z_aligns_first_slab_edge_and_coverage():
    nat = g()
    g8 = resample_grid_z(nat, 8.0)
    assert g8.size[2] == 11                                   # round(85 / 8)
    first_edge_nat = nat.index_to_physical([0, 0, -0.5])[2]
    first_edge_8 = g8.index_to_physical([0, 0, -0.5])[2]
    assert first_edge_8 == pytest.approx(first_edge_nat)
    c = coverage(nat, g8)
    assert c["native_coverage_mm"] == 85 and c["model_coverage_mm"] == 88 and c["coverage_difference_mm"] == 3


def test_resample_stack_z_linear_constant_image_stays_constant_inside():
    nat = g(nz=8)
    arr = np.full((40, 40, 8, 1), 7.0, np.float32)
    g8, a8 = resample_stack_z(nat, arr, 8.0)
    assert g8.size[2] == 5 and np.allclose(a8[:, :, 1:-1], 7.0)


def test_local_linear_resampling_equals_official():
    rng = np.random.default_rng(0)
    nat = g(nz=6, dz=10.0, n=30)
    arr = rng.random((30, 30, 6, 2)).astype(np.float32) * 100
    tgt = model_grid(nat, nat.index_to_physical([15, 15, 0]), size_xy=(32, 32))
    assert np.array_equal(native_to_model(arr, nat, tgt, False), native_to_model_interp(arr, nat, tgt, "linear"))
    assert not np.array_equal(native_to_model(arr, nat, tgt, False), native_to_model_interp(arr, nat, tgt, "nearest"))


def test_shift_and_window_edge_checks():
    nat = g(nz=4, dz=10.0, n=60, sp=1.0)
    c = np.array([30.0, 30.0, 0.0])
    assert np.allclose(shifted_centre(c, nat, 0, 10.0), [40, 30, 0]) and np.allclose(shifted_centre(c, nat, 1, -10.0), [30, 20, 0])
    ref = np.zeros(nat.size, np.uint8)
    ref[5:15, 25:35, :] = 3
    small = model_grid(nat, np.array([30.0, 30.0, 0.0]), size_xy=(40, 40))      # window x from 10.5 to 49.5 mm
    w = ref_outside_window(ref, nat, small, 3)
    assert w["n_outside"] == 5 * 10 * 4 and w["fraction_outside"] == pytest.approx(0.5)
    lab = np.zeros((40, 40, 4), np.uint8)
    assert not prediction_touches_edge(lab)
    lab[0, 5, 1] = 1
    assert prediction_touches_edge(lab)


def test_phantom_volume_close_to_truth_and_partial_volume_rule():
    radii = (20.0, 20.0, 30.0)
    truth = ellipsoid_volume_ml(*radii)
    nat = Grid((0.0, 0.0, 0.0), (1.0, 1.0, 2.0), ID, (60, 60, 40))
    m = phantom_mask(nat, np.array([30.0, 30.0, 39.0]), radii)
    assert mask_volume_ml(m, nat) == pytest.approx(truth, rel=0.02)
