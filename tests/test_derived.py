"""Exploratory derived measurements on synthetic geometry with known answers."""

import numpy as np
import pytest

from cinepipe.derived import (
    AHA16,
    SECTOR_NAMES,
    aha16_wall_thickening,
    cardiac_output_l_min,
    lv_dimensions,
    lv_mass_g,
    peak_rates_ml_s,
    ray_profile_mm,
    arc_mean,
    regional_wall_thickening,
    sector_wall_thickness_mm,
    septal_direction,
)
from cinepipe.measure import LV, MYO, RV


def ring_slice(inner=20.0, outer=30.0, n=160, spacing=(1.0, 1.0), thick_sector=None, gap_sector=None) -> np.ndarray:
    """LV disc + myocardial ring centred at (80, 80) mm, RV blob towards +x.

    thick_sector / gap_sector: (start_deg, end_deg, ...) measured from +x towards +y.
    """
    x, y = np.meshgrid(np.arange(int(n / spacing[0])) * spacing[0], np.arange(int(n / spacing[1])) * spacing[1], indexing="ij")
    r = np.hypot(x - 80.0, y - 80.0)
    ang = np.degrees(np.arctan2(y - 80.0, x - 80.0)) % 360.0
    out_r = np.full(r.shape, outer)
    if thick_sector:
        out_r[(ang >= thick_sector[0]) & (ang < thick_sector[1])] = thick_sector[2]
    lab = np.zeros(r.shape, np.uint8)
    lab[r <= out_r] = MYO
    lab[r <= inner] = LV
    if gap_sector:
        lab[(lab == MYO) & (ang >= gap_sector[0]) & (ang < gap_sector[1])] = 0
    lab[(np.hypot(x - 130.0, y - 80.0) <= 12.0) & (lab == 0)] = RV
    return lab


def test_mass_and_cardiac_output():
    assert lv_mass_g(100.0) == pytest.approx(105.0)
    assert cardiac_output_l_min(70.0, 80.0) == pytest.approx(5.6)
    for bad in ((-1.0, 80.0), (70.0, 0.0), (float("nan"), 80.0)):
        with pytest.raises(ValueError):
            cardiac_output_l_min(*bad)
    with pytest.raises(ValueError):
        lv_mass_g(-5.0)


def test_peak_rates_on_known_curve():
    t = np.arange(0, 800, 25.0)  # ms
    vol = 100.0 + 40.0 * np.cos(2 * np.pi * t / 800.0)  # max |dV/dt| = 40 * 2 pi / 0.8 s = 314 ml/s
    r = peak_rates_ml_s(vol, t)
    assert r["peak_ejection_rate_ml_s"] == pytest.approx(314.2, rel=0.02)
    assert r["peak_filling_rate_ml_s"] == pytest.approx(314.2, rel=0.02)
    assert r["peak_ejection_phase"] == 8 and r["peak_filling_phase"] == 24
    with pytest.raises(ValueError):
        peak_rates_ml_s(vol, t[::-1])


def test_lv_dimensions_of_cylinder():
    lab = np.zeros((160, 160, 10), np.uint8)
    lab[:, :, 2:8] = (ring_slice() == LV)[:, :, None] * LV
    d = lv_dimensions(lab, (1.0, 1.0, 8.0))
    assert d["max_equiv_diameter_mm"] == pytest.approx(40.0, abs=0.5)
    assert d["long_axis_extent_mm"] == pytest.approx(48.0)
    assert d["sphericity_index"] == pytest.approx((np.pi * 2.0**2 * 4.8) / (np.pi / 6 * 4.8**3), rel=0.02)
    assert lv_dimensions(np.zeros((8, 8, 3), np.uint8), (1, 1, 8))["max_equiv_diameter_mm"] is None


@pytest.mark.parametrize("spacing", [(1.0, 1.0), (1.25, 1.25), (0.5, 1.0)])
def test_uniform_ring_thickness(spacing):
    lab = ring_slice(spacing=spacing)
    s = septal_direction(lab, spacing)
    assert np.allclose(s, [1.0, 0.0], atol=0.02)
    res = sector_wall_thickness_mm(lab, spacing, s, np.array([0.0, 1.0]))
    for name in SECTOR_NAMES:
        assert res[name]["valid_fraction"] == 1.0
        assert res[name]["thickness_mm"] == pytest.approx(10.0, abs=1.0)


def test_sector_naming_follows_septal_and_anterior_directions():
    lab = ring_slice(thick_sector=(60.0, 120.0, 36.0))  # thick wall 60-120 deg from +x towards +y
    s = septal_direction(lab, (1.0, 1.0))
    res = sector_wall_thickness_mm(lab, (1.0, 1.0), s, np.array([0.0, 1.0]))
    assert res["anterior"]["thickness_mm"] == pytest.approx(16.0, abs=1.0)
    assert res["inferior"]["thickness_mm"] == pytest.approx(10.0, abs=1.0)
    # anterior on the other side -> the same tissue is now called inferior
    res = sector_wall_thickness_mm(lab, (1.0, 1.0), s, np.array([0.0, -1.0]))
    assert res["inferior"]["thickness_mm"] == pytest.approx(16.0, abs=1.0)
    assert res["anterior"]["thickness_mm"] == pytest.approx(10.0, abs=1.0)
    with pytest.raises(ValueError):
        sector_wall_thickness_mm(lab, (1.0, 1.0), s, np.array([1.0, 0.0]))


def test_open_ring_sector_is_not_reported():
    lab = ring_slice(gap_sector=(130.0, 170.0))  # gap inside the anterolateral sector (120-180)
    s = septal_direction(lab, (1.0, 1.0))
    res = sector_wall_thickness_mm(lab, (1.0, 1.0), s, np.array([0.0, 1.0]))
    assert res["anterolateral"]["thickness_mm"] is None and res["anterolateral"]["valid_fraction"] < 0.8
    assert res["anterior"]["thickness_mm"] == pytest.approx(10.0, abs=1.0)


def test_regional_thickening_known_value():
    lab = np.zeros((160, 160, 5, 2), np.uint8)
    for z in (1, 2, 3):
        lab[:, :, z, 0] = ring_slice(inner=20.0, outer=30.0)  # ED: 10 mm wall
        lab[:, :, z, 1] = ring_slice(inner=14.0, outer=28.0)  # ES: 14 mm wall
    lab[:, :, 3, 1][lab[:, :, 3, 1] == RV] = 0  # no RV on slice 3 at ES -> direction from other slices
    # direction: x -> L, y -> A(-P)... choose axes so anterior+superior projects onto +y
    direction = (1.0, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, -1.0)
    rows, notes = regional_wall_thickening(lab, (1.0, 1.0, 8.0), direction, ed_phase=0, es_phase=1)
    assert notes == []
    assert len(rows) == 3 * len(SECTOR_NAMES) and {r["slice"] for r in rows} == {1, 2, 3}
    for r in rows:
        assert r["ed_thickness_mm"] == pytest.approx(10.0, abs=1.0)
        assert r["thickening_percent"] == pytest.approx(40.0, abs=12.0)
        assert r["septal_dir_from_other_slices"] == (r["slice"] == 3)


def test_aha16_segments_levels_and_naming():
    """6 usable slices, apex at slice 0. Thick basal anterior wall and non-thickening apical lateral
    wall are found in the right segments; slices with an open ring or no ES cavity are left out."""
    lab = np.zeros((160, 160, 9, 2), np.uint8)
    for z in range(1, 7):
        lab[:, :, z, 0] = ring_slice(inner=20.0, outer=30.0)  # ED 10 mm
        lab[:, :, z, 1] = ring_slice(inner=14.0, outer=28.0)  # ES 14 mm
    for z in (5, 6):  # basal slices: anterior wall (60-120 deg) 16 mm at ED and ES
        lab[:, :, z, 0] = ring_slice(inner=20.0, outer=30.0, thick_sector=(60.0, 120.0, 36.0))
        lab[:, :, z, 1] = ring_slice(inner=14.0, outer=28.0, thick_sector=(60.0, 120.0, 30.0))
    for z in (1, 2):  # apical slices: lateral wall (135-225 deg) stays 10 mm at ES
        lab[:, :, z, 1] = ring_slice(inner=14.0, outer=28.0, thick_sector=(135.0, 225.0, 24.0))
    lab[:, :, 7, 0] = ring_slice(gap_sector=(100.0, 200.0))  # open ring at ED -> not usable
    lab[:, :, 7, 1] = ring_slice(inner=14.0, outer=28.0)
    lab[:, :, 0, 0] = ring_slice(inner=8.0, outer=16.0)  # apical tip: no cavity at ES -> not usable
    direction = (1.0, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, -1.0)
    rows, info = aha16_wall_thickening(lab, (1.0, 1.0, 8.0), direction, 0, 1, slice0_is_apex=True)
    assert info["usable_slices_base_to_apex"] == [6, 5, 4, 3, 2, 1]
    assert info["levels"] == {"basal": [6, 5], "mid": [4, 3], "apical": [2, 1]}
    assert [r["segment"] for r in rows] == list(range(1, 17)) and len(AHA16) == 16
    by = {r["segment"]: r for r in rows}
    assert by[1]["ed_thickness_mm"] == pytest.approx(16.0, abs=1.0)  # basal anterior
    assert by[4]["ed_thickness_mm"] == pytest.approx(10.0, abs=1.0)  # basal inferior
    assert by[7]["thickening_percent"] == pytest.approx(40.0, abs=12.0)  # mid anterior
    assert by[16]["thickening_percent"] == pytest.approx(0.0, abs=12.0)  # apical lateral
    assert by[14]["thickening_percent"] == pytest.approx(40.0, abs=12.0)  # apical septal (wraps 315-45)
    # the opposite slice-order convention gives the mirrored level assignment
    _, info2 = aha16_wall_thickening(lab, (1.0, 1.0, 8.0), direction, 0, 1, slice0_is_apex=False)
    assert info2["levels"]["basal"] == [1, 2]
    # too few usable slices
    rows3, info3 = aha16_wall_thickening(lab[:, :, 5:8], (1.0, 1.0, 8.0), direction, 0, 1, slice0_is_apex=True)
    assert rows3 == [] and "error" in info3


def test_ray_profile_radius_directions_and_arc_mean():
    lab = ring_slice(inner=20.0, outer=30.0)
    s = septal_direction(lab, (1.0, 1.0))
    prof = ray_profile_mm(lab, (1.0, 1.0), s, np.array([0.0, 1.0]))
    assert np.allclose(prof["centre_mm"], [80.0, 80.0], atol=0.6)
    assert np.nanmean(prof["endo_mm"]) == pytest.approx(20.0, abs=0.8)
    assert np.allclose(np.linalg.norm(prof["dirs"], axis=1), 1.0)
    # theta = 0 points to the RV (+x), theta = 90 to the anterior side (+y)
    k0, k90 = np.argmin(np.abs(prof["theta_deg"] - 0.5)), np.argmin(np.abs(prof["theta_deg"] - 90.5))
    assert prof["dirs"][k0] @ np.array([1.0, 0.0]) > 0.99 and prof["dirs"][k90] @ np.array([0.0, 1.0]) > 0.99
    # septal-lateral cavity diameter from opposite arcs
    d = arc_mean(prof["theta_deg"], prof["endo_mm"], 355, 5) + arc_mean(prof["theta_deg"], prof["endo_mm"], 175, 185)
    assert d == pytest.approx(40.0, abs=1.5)
    # open ring: thickness missing there, cavity radius still measured
    gap = ring_slice(gap_sector=(130.0, 170.0))
    prof = ray_profile_mm(gap, (1.0, 1.0), septal_direction(gap, (1.0, 1.0)), np.array([0.0, 1.0]))
    assert arc_mean(prof["theta_deg"], prof["thickness_mm"], 130, 170) is None
    assert arc_mean(prof["theta_deg"], prof["endo_mm"], 130, 170) == pytest.approx(20.0, abs=1.0)
