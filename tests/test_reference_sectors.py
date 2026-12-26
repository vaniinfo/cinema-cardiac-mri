"""One fixed sector definition per slice (reference landmarks), consensus labels and basal coverage selection."""

import numpy as np
import pytest

from cinepipe.measure import LV, MYO, RV
from cinepipe.regions import (
    apply_reference_sectors,
    basal_coverage_slices,
    consensus_labels,
    plane_axes_lps,
    radial_profile,
    reference_sectors,
)
from test_regions import grid, make_slice


def test_consensus_is_strict_majority():
    a = np.array([[LV, MYO, RV, 0]], np.uint8)
    b = np.array([[LV, LV, RV, MYO]], np.uint8)
    c = np.array([[MYO, RV, 0, LV]], np.uint8)
    assert consensus_labels([a, b, c]).tolist() == [[LV, 0, RV, 0]]


def test_reference_sectors_record_landmarks_and_convention():
    lab = make_slice(rv_arc=(150.0, 270.0))
    ref = reference_sectors(lab, grid(True), 0, 6, "test")
    assert ref["orientation"]["verified"] and ref["names_status"].startswith("provisional")
    assert [s["name"] for s in ref["sectors"]][0] == "anteroseptal"
    assert sum(s["width_deg"] for s in ref["sectors"]) == pytest.approx(360.0)
    ant = ref["landmarks"]["anterior_landmark"]
    # image y = patient posterior here, so the anterior landmark lies towards -y of the centre (y < 100 mm)
    assert ant["lps_mm"][1] < 100.0 and ant["index_xyz"][2] == 0.0
    assert ref["plane"]["patient_anterior_theta_deg"] == pytest.approx(270.0)
    assert "LPS" in ref["coordinate_convention"]


def test_same_sectors_applied_to_another_phase_even_if_its_rv_outline_shrinks():
    """ES with a much smaller RV contact arc: the reference sectors must not move."""
    ed = make_slice(rv_arc=(150.0, 270.0))
    es = make_slice(rv_arc=(200.0, 250.0), inner=14.0, outer=26.0)
    ref = reference_sectors(ed, grid(True), 0, 6, "ED reference")
    own_es = reference_sectors(es, grid(True), 0, 6, "ES own")
    starts_ref = [s["theta_start_deg"] for s in ref["sectors"]]
    starts_own = [s["theta_start_deg"] for s in own_es["sectors"]]
    assert max(abs(((a - b + 180) % 360) - 180) for a, b in zip(starts_ref, starts_own)) > 20  # own-phase sectors would move
    v_ed = apply_reference_sectors(radial_profile(ed, (1.0, 1.0)), ref)
    v_es = apply_reference_sectors(radial_profile(es, (1.0, 1.0)), ref)
    assert [r["u_start"] for r in v_ed] == [r["u_start"] for r in v_es]  # identical sector borders for both phases
    assert all(r["cavity_radius_mm"] == pytest.approx(14.0, abs=1.0) for r in v_es)


def test_no_reference_without_rv_insertions():
    assert reference_sectors(make_slice(rv=False), grid(True), 0, 6, "x") is None


def test_plane_axes_follow_dicom_direction():
    assert plane_axes_lps(grid(False))["patient_anterior_theta_deg"] == pytest.approx(90.0)


def test_basal_coverage_keeps_unlabelled_end_slices():
    lv = [True] * 10 + [False, False]  # 12 slices, apex first; the last two have no label from any model
    assert basal_coverage_slices(lv, True) == [8, 9, 10, 11]
    assert basal_coverage_slices(lv[::-1], False) == [3, 2, 1, 0]
    assert basal_coverage_slices([False] * 3, True) == [0, 1, 2]


def test_aha_equal_sectors_and_expert_landmarks():
    from cinepipe.regions import orientation_from_landmarks, region_layout, region_layout_equal

    # expert landmarks at 270 deg (anterior, towards -y = patient anterior) and 150 deg, cavity centre at (100, 100)
    c = (100.0, 100.0)
    ant = (100.0, 70.0)
    inf = (100.0 + 30.0 * np.cos(np.deg2rad(150.0)), 100.0 + 30.0 * np.sin(np.deg2rad(150.0)))
    o = orientation_from_landmarks(grid(True), 0, c, ant, inf, "landmarks marked by a reader (test)")
    assert o["verified"] and o["geometry_consistent"] and o["source"].startswith("landmarks marked")
    assert o["anterior_deg"] == pytest.approx(270.0) and o["inferior_deg"] == pytest.approx(150.0)
    assert o["sigma"] == -1 and o["septal_arc_deg"] == pytest.approx(120.0)
    # with a 120 degree septal arc the two readings of the AHA text coincide
    eq, arc = region_layout_equal(6, o), region_layout(6, o)
    assert [r["name"] for r in eq] == [r["name"] for r in arc]
    assert all(a["u_start"] == pytest.approx(b["u_start"]) and a["width"] == pytest.approx(b["width"]) for a, b in zip(eq, arc))
    # with an 80 degree septal arc they differ: equal sectors stay 60 degrees, landmark-arc sectors do not
    o80 = {**o, "septal_arc_deg": 80.0}
    eq80, arc80 = region_layout_equal(6, o80), region_layout(6, o80)
    assert all(r["width"] == 60.0 for r in eq80) and sum(r["width"] for r in eq80) == 360.0
    assert arc80[0]["width"] == pytest.approx(40.0) and arc80[2]["width"] == pytest.approx(70.0)
    assert eq80[0]["u_start"] == pytest.approx(340.0)  # anteroseptal starts 60 deg before the mid-septum (u = 40)
    assert region_layout_equal(6, o80, anchor="anterior_insertion")[0]["u_start"] == 0.0
    ap = region_layout_equal(4, o80)
    assert [r["name"] for r in ap] == ["septal", "inferior", "lateral", "anterior"] and ap[0]["u_start"] == pytest.approx(355.0)
    # a reader's labels that contradict patient coordinates are reported, not silently fixed
    swapped = orientation_from_landmarks(grid(True), 0, c, inf, ant, "test")
    assert swapped["verified"] and not swapped["geometry_consistent"]
    with pytest.raises(ValueError):
        region_layout_equal(6, None)
    with pytest.raises(ValueError):
        region_layout_equal(4, o, anchor="anterior_insertion")
