"""RV insertion points, orientation from patient coordinates, levels and regional layout on synthetic slices."""

import numpy as np
import pytest

from cinepipe.convert import Grid
from cinepipe.measure import LV, MYO, RV
from cinepipe.regions import (
    LEVEL_APEX,
    LEVEL_APICAL,
    LEVEL_BASAL,
    LEVEL_MID,
    LEVEL_NONE,
    LEVEL_OPEN_BASE,
    LEVEL_UNDETERMINED,
    assign_levels,
    cavity_diameters,
    establish_orientation,
    radial_profile,
    region_layout,
    region_values,
    regions_for_level,
    rv_insertions,
)

N, C = 200, 100.0  # image size (px) and centre (mm) at 1 mm pixels


def make_slice(rv_arc=(150.0, 270.0), spacing=(1.0, 1.0), inner=20.0, outer=30.0, thick=None, gap=None, rv=True) -> np.ndarray:
    """LV disc, wall ring and an RV crescent outside the wall over rv_arc (degrees from +x towards +y)."""
    nx, ny = int(N / spacing[0]), int(N / spacing[1])
    x, y = np.meshgrid(np.arange(nx) * spacing[0], np.arange(ny) * spacing[1], indexing="ij")
    r = np.hypot(x - C, y - C)
    ang = np.degrees(np.arctan2(y - C, x - C)) % 360.0
    in_arc = lambda a0, a1: ((ang - a0) % 360.0) < ((a1 - a0) % 360.0)  # noqa: E731
    out_r = np.full(r.shape, outer)
    if thick:
        out_r[in_arc(thick[0], thick[1])] = thick[2]
    lab = np.zeros(r.shape, np.uint8)
    lab[r <= out_r] = MYO
    lab[r <= inner] = LV
    if gap:
        lab[(lab == MYO) & in_arc(*gap)] = 0
    if rv:
        lab[(lab == 0) & (r <= outer + 22.0) & (r > outer) & in_arc(*rv_arc)] = RV
    return lab


def grid(y_is_posterior=True, spacing=(1.0, 1.0)) -> Grid:
    """x -> patient left, y -> posterior (or anterior), z -> superior (or inferior, to stay right-handed)."""
    d = np.array([[1.0, 0, 0], [0, 1.0 if y_is_posterior else -1.0, 0], [0, 0, 1.0 if y_is_posterior else -1.0]])
    return Grid((0.0, 0.0, 0.0), (spacing[0], spacing[1], 8.0), tuple(d.reshape(-1)), (int(N / spacing[0]), int(N / spacing[1]), 1))


@pytest.mark.parametrize("spacing", [(1.0, 1.0), (1.25, 1.25), (0.5, 1.0)])
def test_profile_in_physical_units(spacing):
    prof = radial_profile(make_slice(spacing=spacing), spacing)
    assert np.allclose(prof["centre_mm"], [C, C], atol=0.8)
    assert np.nanmean(prof["endo_mm"]) == pytest.approx(20.0, abs=0.8)
    assert np.nanmean(prof["thickness_mm"]) == pytest.approx(10.0, abs=0.8)
    assert prof["ring_valid_fraction"] == 1.0
    d = cavity_diameters(prof, {"anterior_deg": 270.0, "sigma": -1, "septal_arc_deg": 120.0, "verified": True})
    assert d["axis_through_mid_septum_mm"] == pytest.approx(40.0, abs=1.5) and d["perpendicular_axis_mm"] == pytest.approx(40.0, abs=1.5)


def test_insertion_points_and_orientation_from_patient_coordinates():
    lab = make_slice(rv_arc=(150.0, 270.0))
    prof = radial_profile(lab, (1.0, 1.0))
    ins = rv_insertions(prof)
    assert ins["arc_deg"] == pytest.approx(120.0, abs=4.0)
    assert prof["theta_deg"][ins["k_start"]] == pytest.approx(150.0, abs=2.5) and prof["theta_deg"][ins["k_end"]] == pytest.approx(270.0, abs=2.5)
    # y = posterior: the insertion at 270 deg (pointing to -y = anterior) is the anterior one
    o = establish_orientation(prof, ins, lab, grid(True), 0)
    assert o["verified"] and o["anterior_deg"] == pytest.approx(270.0, abs=2.5) and o["sigma"] == -1
    assert o["insertion_separation_along_anterior_superior_mm"] > 8.0 and o["rv_offset_towards_right_anterior_mm"] > 0
    # same pixels, image y = patient anterior: now the other insertion is the anterior one, and the
    # direction from the anterior insertion through the septum reverses
    o2 = establish_orientation(prof, ins, lab, grid(False), 0)
    assert o2["verified"] and o2["anterior_deg"] == pytest.approx(150.0, abs=2.5) and o2["sigma"] == 1
    # image x = patient right: the RV would lie on the patient's left of the LV, which contradicts
    # normal situs -> not verified, neutral labels
    g = grid(True)
    flipped = Grid(g.origin, g.spacing, (-1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), g.size)
    o3 = establish_orientation(prof, ins, lab, flipped, 0)
    assert not o3["verified"] and o3["rv_offset_towards_right_anterior_mm"] < 0
    assert all(r["name"].startswith("Region") for r in region_layout(6, o3))


def test_six_region_layout_and_values():
    lab = make_slice(rv_arc=(150.0, 270.0), thick=(100.0, 140.0, 38.0))  # thick wall inside 90-150 deg
    prof = radial_profile(lab, (1.0, 1.0))
    o = establish_orientation(prof, rv_insertions(prof), lab, grid(True), 0)
    layout = region_layout(6, o)
    assert [r["name"] for r in layout] == ["anteroseptal", "inferoseptal", "inferior", "inferolateral", "anterolateral", "anterior"]
    assert sum(r["width"] for r in layout) == pytest.approx(360.0)
    assert layout[0]["width"] == pytest.approx(60.0, abs=2.0) and layout[2]["width"] == pytest.approx(60.0, abs=1.0)
    vals = {r["name"]: r for r in region_values(prof, layout, o)}
    # going from the anterior insertion (270) through the septum (to 150), the next region (150 -> 90) is inferior
    assert vals["inferior"]["thickness_mm"] > 14.0
    for name in ("anteroseptal", "inferoseptal", "inferolateral", "anterolateral", "anterior"):
        assert vals[name]["thickness_mm"] == pytest.approx(10.0, abs=1.0)
        assert vals[name]["cavity_radius_mm"] == pytest.approx(20.0, abs=1.0)


def test_four_region_layout_centres_septal_region_on_mid_septum():
    lab = make_slice(rv_arc=(150.0, 270.0))
    prof = radial_profile(lab, (1.0, 1.0))
    o = establish_orientation(prof, rv_insertions(prof), lab, grid(True), 0)
    layout = region_layout(4, o)
    assert [r["name"] for r in layout] == ["septal", "inferior", "lateral", "anterior"]
    assert all(r["width"] == pytest.approx(90.0) for r in layout)
    vals = region_values(prof, layout, o)
    assert vals[0]["u_mid"] == pytest.approx(o["septal_arc_deg"] / 2, abs=1e-6)


def test_orientation_not_established_gives_neutral_labels():
    # RV arc symmetric about the anterior direction: both insertions equally anterior -> cannot tell them apart
    lab = make_slice(rv_arc=(210.0, 330.0))
    prof = radial_profile(lab, (1.0, 1.0))
    o = establish_orientation(prof, rv_insertions(prof), lab, grid(True), 0)
    assert not o["verified"] and o["insertion_separation_along_anterior_superior_mm"] < 8.0
    layout = region_layout(6, o)
    assert [r["name"] for r in layout] == [f"Region {i}" for i in range(1, 7)] and not any(r["anatomical"] for r in layout)
    # no RV at all: no insertion points; equal numbered regions
    lab = make_slice(rv=False)
    prof = radial_profile(lab, (1.0, 1.0))
    assert rv_insertions(prof) is None
    layout = region_layout(4, None)
    assert [r["name"] for r in layout] == ["Region 1", "Region 2", "Region 3", "Region 4"]
    assert cavity_diameters(prof, None) == {"axis_through_mid_septum_mm": None, "perpendicular_axis_mm": None}


def test_missing_or_open_contours_are_flagged_not_zero():
    assert radial_profile(np.zeros((50, 50), np.uint8), (1.0, 1.0)) is None  # no cavity
    lab = make_slice(gap=(20.0, 80.0))
    prof = radial_profile(lab, (1.0, 1.0))
    assert prof["ring_valid_fraction"] < 0.95
    o = establish_orientation(prof, rv_insertions(prof), lab, grid(True), 0)
    vals = {r["name"]: r for r in region_values(prof, region_layout(6, o), o)}
    assert vals["inferolateral"]["thickness_mm"] is None  # region 90 -> 30 deg contains the gap
    assert vals["inferolateral"]["cavity_radius_mm"] == pytest.approx(20.0, abs=1.0)  # the cavity border is still there
    assert vals["anterior"]["thickness_mm"] == pytest.approx(10.0, abs=1.0)


def test_levels_before_regions():
    #          z: 0      1     2     3     4     5     6     7     8      9
    ring = [False, True, True, True, True, True, True, False, False, False]
    cavity = [True, True, True, True, True, True, True, True, False, False]
    lv = assign_levels(ring, cavity, slice0_is_apex=True)
    assert lv[0] == LEVEL_APEX and lv[7] == LEVEL_OPEN_BASE and lv[8] == LEVEL_NONE
    assert [lv[z] for z in (6, 5)] == [LEVEL_BASAL, LEVEL_BASAL] and [lv[z] for z in (4, 3)] == [LEVEL_MID, LEVEL_MID]
    assert [lv[z] for z in (2, 1)] == [LEVEL_APICAL, LEVEL_APICAL]
    assert regions_for_level(LEVEL_BASAL) == 6 and regions_for_level(LEVEL_MID) == 6 and regions_for_level(LEVEL_APICAL) == 4
    assert regions_for_level(LEVEL_APEX) is None and regions_for_level(LEVEL_OPEN_BASE) is None
    # opposite stacking direction
    lv2 = assign_levels(ring[::-1], cavity[::-1], slice0_is_apex=False)
    assert lv2 == lv[::-1]
    # too few closed-ring slices
    assert assign_levels([False, True, True, False], [True, True, True, True], True) == [LEVEL_UNDETERMINED] * 4
    with pytest.raises(ValueError):
        region_layout(5, None)
