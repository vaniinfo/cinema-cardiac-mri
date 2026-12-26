import numpy as np
import pytest

from cinepipe.benchmark import (
    apical_slab, base_is_low_index, basal_slab, bootstrap_ci, cancellation, dice, ef, most_basal_slice,
    per_slice_volumes_ml, surface_errors_mm, volume_ml,
)


def cyl(nz, zs, r=5, n=32):
    m = np.zeros((n, n, nz), bool)
    yy, xx = np.mgrid[:n, :n]
    disk = (xx - n // 2) ** 2 + (yy - n // 2) ** 2 <= r * r
    for z in zs:
        m[:, :, z] = disk
    return m


def test_volume_and_ef():
    m = np.ones((10, 10, 2), bool)
    assert volume_ml(m, (2.0, 2.0, 5.0)) == pytest.approx(4.0)
    assert ef(100, 40) == pytest.approx(60.0)
    assert ef(0, 0) is None


def test_dice_and_surface_identical():
    a = cyl(6, range(1, 5))
    assert dice(a, a) == 1.0
    assd, hd = surface_errors_mm(a, a, (1, 1, 10))
    assert assd == 0 and hd == 0
    assert surface_errors_mm(a, np.zeros_like(a), (1, 1, 10)) == (None, None)


def test_surface_shift_one_slice_is_slice_spacing():
    a, b = cyl(8, range(1, 5)), cyl(8, range(2, 6))
    _, hd = surface_errors_mm(a, b, (1, 1, 10))
    assert hd == pytest.approx(10.0)


def test_base_side_and_most_basal():
    lv = np.zeros((8, 8, 5), bool)
    lv[:, :, 1] = True          # large basal
    lv[2:4, 2:4, 3] = True      # small apical
    assert base_is_low_index(lv) is True
    assert base_is_low_index(lv[:, :, ::-1]) is False
    assert most_basal_slice(lv, True) == 1
    assert most_basal_slice(lv[:, :, ::-1], False) == 3


def test_basal_slab_union_depth_and_extra_prediction():
    nz = 8
    ref_a, ref_b = cyl(nz, range(2, 7)), cyl(nz, range(1, 7))     # refined adds basal slice 1
    pred = cyl(nz, range(0, 7))                                    # model adds slice 0 beyond both
    sel = basal_slab([ref_a, ref_b], pred, base_low=True, dz=10.0, depth_mm=20.0)
    assert np.flatnonzero(sel).tolist() == [0, 1, 2]
    sel2 = basal_slab([ref_a, ref_b], cyl(nz, range(1, 7)), base_low=True, dz=10.0, depth_mm=20.0)
    assert np.flatnonzero(sel2).tolist() == [1, 2]
    # physical depth: 5 mm slices -> four slices in 20 mm
    sel5 = basal_slab([ref_b], cyl(nz, range(1, 7)), base_low=True, dz=5.0, depth_mm=20.0)
    assert np.flatnonzero(sel5).tolist() == [1, 2, 3, 4]
    # base at the high-index end
    selr = basal_slab([ref_a[:, :, ::-1]], ref_a[:, :, ::-1], base_low=False, dz=10.0)
    assert np.flatnonzero(selr).tolist() == [4, 5]


def test_apical_slab_mirror():
    nz = 8
    ref = cyl(nz, range(2, 7))
    sel = apical_slab([ref], ref, base_low=True, dz=10.0)
    assert np.flatnonzero(sel).tolist() == [5, 6]


def test_cancellation_decomposition():
    ref = np.array([10.0, 10, 10, 10])
    pred = np.array([15.0, 10, 10, 5])   # +5 basal, -5 apical -> total 0
    c = cancellation(pred, ref, np.array([1, 0, 0, 0], bool), np.array([0, 0, 0, 1], bool))
    assert c["total_ml"] == 0 and c["basal_ml"] == 5 and c["apical_ml"] == -5 and c["abs_slice_sum_ml"] == 10


def test_per_slice_volume_sums_to_total():
    m = cyl(5, range(5))
    assert per_slice_volumes_ml(m, (1.5, 1.5, 10)).sum() == pytest.approx(volume_ml(m, (1.5, 1.5, 10)))


def test_bootstrap_ci_needs_five_patients():
    assert bootstrap_ci([1, 2, 3, 4]) is None
    lo, hi = bootstrap_ci([1, 2, 3, 4, 5, 6])
    assert lo <= 3.5 <= hi
