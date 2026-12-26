"""Slice/phase ordering and missing/inconsistent input detection on synthetic DICOM-like records."""

import random

import numpy as np

from cinepipe.series_analysis import (
    analyse_stack,
    angle_between_planes_deg,
    slice_normal,
    split_stacks,
)

# Oblique orientation (not axis-aligned) so ordering cannot rely on any single IPP component.
ROW = np.array([0.6, 0.8, 0.0])
COL = np.array([0.0, 0.0, -1.0])
IOP = tuple(ROW) + tuple(COL)
NORMAL = np.cross(ROW, COL)


def make_stack(n_slices=8, n_phases=20, spacing=8.0, thickness=8.0, dt=30.0, shuffle_seed=0):
    recs = []
    origin = np.array([-100.0, -80.0, 120.0])
    for s in range(n_slices):
        for p in range(n_phases):
            recs.append(
                {
                    "rows": 256, "cols": 256, "pixel_spacing": (1.25, 1.25), "iop": IOP,
                    "ipp": tuple(origin + s * spacing * NORMAL), "image_type": "ORIGINAL\\PRIMARY\\M_FFE\\M\\FFE",
                    "slice_thickness": thickness, "spacing_between_slices": spacing,
                    "trigger_time": p * dt, "philips_phase": p + 1, "instance_number": s * n_phases + p + 1,
                    "temporal_pos": None, "nominal_interval": None, "heart_rate": 60.0,
                    "_slice": s, "_phase": p,
                }
            )  # fmt: skip
    random.Random(shuffle_seed).shuffle(recs)  # file order must not matter
    return recs


def test_slice_and_phase_ordering_from_metadata_only():
    recs = make_stack()
    rep = analyse_stack(recs)
    assert rep["flags"] == []
    assert rep["n_slices"] == 8 and rep["n_phases"] == 20 and rep["is_cine"]
    assert abs(rep["slice_spacing_mm"] - 8.0) < 1e-6 and abs(rep["slice_gap_mm"]) < 1e-6
    assert abs(rep["temporal_resolution_ms"] - 30.0) < 1e-6
    for s, members in enumerate(rep["order"]):
        assert [recs[i]["_slice"] for i in members] == [s] * 20
        assert [recs[i]["_phase"] for i in members] == list(range(20))


def test_missing_slice_detected():
    recs = [r for r in make_stack() if r["_slice"] != 3]
    flags = " ".join(analyse_stack(recs)["flags"])
    assert "MISSING SLICE" in flags


def test_inconsistent_spacing_detected():
    recs = make_stack()
    for r in recs:
        if r["_slice"] >= 5:
            r["ipp"] = tuple(np.array(r["ipp"]) + 3.0 * NORMAL)
    flags = " ".join(analyse_stack(recs)["flags"])
    assert "INCONSISTENT SLICE SPACING" in flags


def test_missing_phase_detected():
    recs = [r for r in make_stack() if not (r["_slice"] == 2 and r["_phase"] == 7)]
    flags = " ".join(analyse_stack(recs)["flags"])
    assert "MISSING/UNEQUAL PHASES" in flags
    assert "irregular phase spacing" in flags


def test_duplicates_detected():
    recs = make_stack()
    recs.append(dict(recs[0]))
    assert "DUPLICATES: 1" in " ".join(analyse_stack(recs)["flags"])


def test_header_spacing_mismatch_detected():
    recs = make_stack(spacing=8.0)
    for r in recs:
        r["spacing_between_slices"] = 10.0
    assert "header SpacingBetweenSlices" in " ".join(analyse_stack(recs)["flags"])


def test_missing_geometry_is_unsupported():
    recs = make_stack(n_slices=1)
    recs[0]["ipp"] = None
    assert any(f.startswith("UNSUPPORTED") for f in analyse_stack(recs)["flags"])


def test_incompatible_stacks_are_not_merged():
    a = make_stack(n_slices=2)
    b = make_stack(n_slices=2)
    for r in b:
        r["iop"] = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)  # different orientation in the same series
    c = make_stack(n_slices=1)
    for r in c:
        r["image_type"] = "ORIGINAL\\PRIMARY\\PHASE CONTRAST M\\P\\PCA"
    stacks = split_stacks(a + b + c)
    assert sorted(len(s) for s in stacks) == [20, 40, 40]


def test_plane_angles():
    sax = slice_normal(IOP)
    lax = slice_normal(tuple(ROW) + tuple(NORMAL))  # plane containing the SAX normal
    assert abs(angle_between_planes_deg(sax, lax) - 90) < 1e-6
    assert angle_between_planes_deg(sax, -sax) < 1e-6
