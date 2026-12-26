"""Geometry (native grid, model grid, inverse mapping) and measurement tests on synthetic data."""

import numpy as np
import pytest

from cinepipe.convert import Grid, stack_grid, to_sitk
from cinepipe.measure import LV, MYO, RV, ejection_fraction, function_summary, stack_flags, volumes_ml
from cinepipe.preprocess import (
    base_to_apex_is_ascending,
    label_centroid_lps,
    labels_model_to_native,
    model_grid,
    native_to_model,
)
from cinepipe.series_analysis import analyse_stack
from test_series_analysis import COL, NORMAL, ROW, make_stack


def oblique_grid(size=(240, 240, 12), spacing=(1.25, 1.25, 8.0)) -> Grid:
    d = np.stack([ROW, COL, NORMAL], axis=1)
    return Grid((-100.0, -80.0, 120.0), spacing, tuple(d.reshape(-1)), size)


def cylinder_labels(grid: Grid, centre_idx, radius_mm, z_range, value=LV) -> np.ndarray:
    x, y = np.meshgrid(np.arange(grid.size[0]), np.arange(grid.size[1]), indexing="ij")
    r = np.hypot((x - centre_idx[0]) * grid.spacing[0], (y - centre_idx[1]) * grid.spacing[1])
    lab = np.zeros(grid.size, np.uint8)
    lab[:, :, z_range[0] : z_range[1]] = ((r <= radius_mm) * value)[:, :, None]
    return lab


def test_native_grid_matches_dicom_geometry():
    recs = make_stack(n_slices=6, n_phases=12, spacing=8.0)
    rep = analyse_stack(recs)
    grid = stack_grid(recs, rep)
    assert grid.spacing == (1.25, 1.25, 8.0) and grid.size == (256, 256, 6)
    # DICOM: P(col i, row j) = IPP + i * dcol * rowdir + j * drow * coldir, for every slice
    for z, members in enumerate(rep["order"]):
        ipp = np.array(recs[members[0]]["ipp"])
        for i, j in ((0, 0), (10, 0), (0, 7), (33, 101)):
            expected = ipp + i * 1.25 * ROW + j * 1.25 * COL
            assert np.allclose(grid.index_to_physical([i, j, z]), expected, atol=1e-6)
    # SimpleITK agrees with our Grid, and index <-> physical round-trips
    img = to_sitk(np.zeros(grid.size, np.float32), grid)
    assert np.allclose(img.TransformIndexToPhysicalPoint((5, 9, 3)), grid.index_to_physical([5, 9, 3]))
    assert np.allclose(grid.physical_to_index(grid.index_to_physical([5, 9, 3])), [5, 9, 3])


def test_stack_with_missing_slice_is_not_converted():
    recs = [r for r in make_stack() if r["_slice"] != 3]
    with pytest.raises(ValueError, match="not convertible"):
        stack_grid(recs, analyse_stack(recs))


@pytest.mark.parametrize("z_mode", ["resample", "native"])
@pytest.mark.parametrize("flip_z", [False, True])
def test_forward_inverse_alignment(z_mode, flip_z):
    """A structure pushed native -> model grid and its mask pulled back lands where it started."""
    native = oblique_grid()
    centre_idx = (150.0, 95.0)
    lab = cylinder_labels(native, centre_idx, radius_mm=25.0, z_range=(2, 10))
    centre_lps = native.index_to_physical([*centre_idx, 0])
    target = model_grid(native, centre_lps, z_mode=z_mode)
    assert target.size[:2] == (192, 192) and target.size[2] == (10 if z_mode == "resample" else 12)

    # image with a bright cylinder -> model grid -> threshold = "segmentation" on the model grid
    image = (lab > 0).astype(np.float32)[..., None] * 100.0
    model_img = native_to_model(image, native, target, flip_z)
    assert model_img.shape == (192, 192, target.size[2], 1) and model_img.dtype == np.uint8
    model_lab = (model_img > 127).astype(np.uint8) * LV
    # the cylinder is centred in the model window
    unflipped = model_lab[:, :, ::-1, 0] if flip_z else model_lab[..., 0]
    c_model = target.physical_to_index(label_centroid_lps(unflipped, target, (LV,)))
    assert np.allclose(c_model[:2], [95.5, 95.5], atol=0.6)

    back = labels_model_to_native(model_lab, native, target, flip_z)[..., 0]
    c_native = np.argwhere(back == LV).mean(axis=0)
    c_true = np.argwhere(lab == LV).mean(axis=0)
    assert np.linalg.norm((c_native[:2] - c_true[:2]) * 1.25) < 0.7  # in-plane centroid error (mm)
    inter = ((back == LV) & (lab == LV)).sum()
    dice = 2 * inter / ((back == LV).sum() + (lab == LV).sum())
    assert dice > (0.97 if z_mode == "native" else 0.85)  # through-plane resampling blurs the ends
    if z_mode == "native":
        assert np.array_equal((back == LV).any(axis=(0, 1)), (lab == LV).any(axis=(0, 1)))  # same slices


def test_base_to_apex_prior():
    apex_dir = np.array([0.8, -0.45, -0.39])
    apex_dir /= np.linalg.norm(apex_dir)
    x = np.cross(apex_dir, [0, 0, 1.0])
    x /= np.linalg.norm(x)
    y = np.cross(apex_dir, x)
    asc = Grid((0, 0, 0), (1, 1, 8), tuple(np.stack([x, y, apex_dir], 1).reshape(-1)), (8, 8, 4))
    desc = Grid((0, 0, 0), (1, 1, 8), tuple(np.stack([y, x, -apex_dir], 1).reshape(-1)), (8, 8, 4))
    assert base_to_apex_is_ascending(asc) and not base_to_apex_is_ascending(desc)


def test_volume_of_known_cylinder():
    """Cylinder r = 30 mm over 8 slices of 8 mm spacing: V = pi r^2 h = 180.96 ml."""
    grid = oblique_grid(spacing=(0.5, 0.5, 8.0), size=(400, 400, 12))
    lab = cylinder_labels(grid, (200.0, 200.0), 30.0, (2, 10))[..., None]
    v = volumes_ml(lab, grid.spacing)["lv"][0]
    assert v == pytest.approx(np.pi * 30**2 * 64 / 1000.0, rel=0.005)
    # anisotropic in-plane spacing and a slice gap are handled by the same formula
    grid2 = oblique_grid(spacing=(0.5, 1.0, 10.0), size=(400, 200, 12))
    lab2 = cylinder_labels(grid2, (200.0, 100.0), 30.0, (2, 10))[..., None]
    assert volumes_ml(lab2, grid2.spacing)["lv"][0] == pytest.approx(np.pi * 30**2 * 80 / 1000.0, rel=0.01)


def test_ef_formula_and_validation():
    assert ejection_fraction(150.0, 60.0) == pytest.approx(60.0)
    assert ejection_fraction(100.0, 100.0) == 0.0
    for edv, esv in ((0.0, 0.0), (100.0, 120.0), (100.0, -1.0), (float("nan"), 10.0)):
        with pytest.raises(ValueError):
            ejection_fraction(edv, esv)


def test_function_summary_and_coverage_flags():
    grid = oblique_grid(spacing=(1.0, 1.0, 8.0), size=(120, 120, 10))
    radii = [30, 29, 27.5, 26, 24.5, 23, 24.5, 26, 27.5, 29]  # LV radius per phase; ED = 0, ES = 5
    lab = np.zeros((*grid.size, len(radii)), np.uint8)
    for t, r in enumerate(radii):
        lab[..., t] = cylinder_labels(grid, (60, 60), r + 8, (2, 8), MYO)
        lab[..., t][cylinder_labels(grid, (60, 60), r, (2, 8), LV) == LV] = LV
        lab[10:30, 50:70, 2:8, t] = RV
    vols = volumes_ml(lab, grid.spacing)
    s = function_summary(vols)
    assert (s["lv"]["ed_phase"], s["lv"]["es_phase"]) == (0, 5)
    assert s["lv"]["ef_percent"] == pytest.approx(100 * (1 - (23 / 30) ** 2), abs=1.0)
    assert s["lv"]["sv_ml"] == pytest.approx(s["lv"]["edv_ml"] - s["lv"]["esv_ml"])
    assert stack_flags(lab, grid.spacing, s) == []

    # label on the first slice of the stack -> incomplete-coverage flag
    lab_edge = lab.copy()
    lab_edge[:, :, 0:2, :] = lab[:, :, 2:4, :]
    flags = " ".join(stack_flags(lab_edge, grid.spacing, function_summary(volumes_ml(lab_edge, grid.spacing))))
    assert "first slice" in flags
    # a hole in the labelled range -> flagged
    lab_hole = lab.copy()
    lab_hole[:, :, 4, :][lab_hole[:, :, 4, :] == LV] = 0
    flags = " ".join(stack_flags(lab_hole, grid.spacing, function_summary(volumes_ml(lab_hole, grid.spacing))))
    assert "unlabelled slice(s) [4]" in flags
