"""T22: coverage rounding, alignment, boundary fill and restored extent (synthetic axis-aligned stacks)."""

import numpy as np
import pytest

from cinepipe.convert import Grid
from cinepipe.geometry_pilot import coverage_rounding_case, model_grid_with_rule
from cinepipe.preprocess import model_grid


@pytest.mark.parametrize("n,expected", [(15, 8), (17, 8), (19, 10), (21, 10)])
def test_official_rounding_is_half_to_even(n, expected):
    r = coverage_rounding_case(n, 5.0)
    assert r["model_slices"] == expected
    assert r["first_slab_edges_aligned"] and r["overhang_first_mm"] == pytest.approx(0)
    assert r["coverage_difference_mm"] == pytest.approx(5.0 if expected * 10 > n * 5 else -5.0)


def test_round_down_leaves_last_native_slice_without_prediction():
    r = coverage_rounding_case(17, 5.0)
    assert r["native_slices_without_prediction_after_restoration"] == 1 and r["native_mm_without_prediction"] == 5.0
    assert r["last_model_slice_constant_value"] == 100                  # last model slice has image data


def test_round_up_edge_slice_is_zero_filled_on_axis_aligned_grid():
    r = coverage_rounding_case(15, 5.0)
    assert r["last_model_slice_centre_native_index"] == pytest.approx(14.5)   # centred on the outer slab edge
    assert r["model_slices_zero_filled"] == 1 and r["last_model_slice_constant_value"] == 0
    assert r["native_slices_without_prediction_after_restoration"] == 0
    # the last native slab is restored from the empty model slice, so a full cylinder loses it
    assert r["cylinder_restored_ml"] == pytest.approx(r["cylinder_native_ml"] * 14 / 15)


def test_8mm_overhang_holds_the_edge_value_not_zero():
    r = coverage_rounding_case(11, 8.0)                                 # 88 mm -> 9 model slices (90 mm)
    assert r["model_slices"] == 9 and r["overhang_last_mm"] == pytest.approx(2.0)
    assert r["last_model_slice_constant_value"] == 100 and r["last_model_slice_ramp_value"] == pytest.approx(11.0)
    assert r["cylinder_model_grid_ml"] > r["cylinder_native_ml"]          # model grid counts the 2 mm overhang
    assert r["cylinder_restored_ml"] == pytest.approx(r["cylinder_native_ml"])


def test_10mm_control_is_exact():
    r = coverage_rounding_case(10, 10.0)
    assert r["coverage_difference_mm"] == 0 and r["cylinder_model_grid_ml"] == pytest.approx(r["cylinder_native_ml"])


def test_official_rule_is_unchanged_model_grid():
    nat = Grid((0.0, 0.0, 0.0), (1.0, 1.0, 5.0), (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), (32, 32, 17))
    c = np.array([15.5, 15.5, 0.0])
    a = model_grid_with_rule(nat, c, "official")
    b = model_grid(nat, c, (1.0, 1.0, 10.0), (32, 32), "resample")
    assert a == b
    assert model_grid_with_rule(nat, c, "ceil").size[2] == 9 and model_grid_with_rule(nat, c, "floor").size[2] == 8
