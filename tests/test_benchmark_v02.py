"""Protocol v0.2 draft changes (T01-T04, T07). Synthetic data only."""

import json

import numpy as np
import pandas as pd
import pytest

from cinepipe.benchmark import (
    ANALYSIS_DEFINITIONS, apical_slab, basal_slab, cancellation, exclusive_regions, min_slice_dice, per_slice_volumes_ml,
    slice_dice_profile,
)
from cinepipe.benchmark_lock import (ENTRY_POINTS, LOCK_SCHEMA, PREPROCESSING_FILES, PROTOCOL_FILE, SCORING_FILES,
                                     STATISTICAL_PLAN_FILE,
                                     current_record, verify_lock)
from cinepipe.benchmark_summary import (
    account_pairs, checkpoint_flags, family_patient_table, family_summary, majority_vote, paired_family_differences,
    patient_flag_counts, seed_aggregate,
)


def cyl(nz, zs, r=5, n=32):
    m = np.zeros((n, n, nz), bool)
    yy, xx = np.mgrid[:n, :n]
    disk = (xx - n // 2) ** 2 + (yy - n // 2) ** 2 <= r * r
    for z in zs:
        m[:, :, z] = disk
    return m


# ---------- T03: mutually exclusive regions ----------

def test_short_stack_regions_partition_and_sum_to_total():
    ref = cyl(3, range(3))                      # three 10 mm slices: both 20 mm slabs claim the middle slice
    pred = cyl(3, range(3), r=6)
    sb = basal_slab([ref], pred, True, 10.0)
    sa = apical_slab([ref], pred, True, 10.0)
    assert (sb & sa).any()                       # the raw slabs overlap
    b, a, mid, overlap = exclusive_regions(sb, sa)
    assert overlap == 1 and not (b & a).any() and not (b & mid).any() and not (a & mid).any()
    assert (b | a | mid).all()
    c = cancellation(per_slice_volumes_ml(pred, (1, 1, 10)), per_slice_volumes_ml(ref, (1, 1, 10)), sb, sa)
    assert c["basal_ml"] + c["mid_ml"] + c["apical_ml"] == pytest.approx(c["total_ml"])
    assert c["overlap_slices"] == 1 and c["n_basal_slices"] == 2 and c["n_apical_slices"] == 1 and c["n_mid_slices"] == 0


@pytest.mark.parametrize("nz,zs", [(1, [0]), (2, [0, 1]), (4, [1, 2]), (10, range(1, 9))])
def test_regional_sums_equal_total_any_length_and_order(nz, zs):
    rng = np.random.default_rng(nz)
    ref = cyl(nz, zs)
    pred = cyl(nz, [z for z in zs if rng.random() > 0.3], r=4)
    for base_low, flip in ((True, False), (False, True)):
        r_, p_ = (ref[:, :, ::-1], pred[:, :, ::-1]) if flip else (ref, pred)
        sb, sa = basal_slab([r_], p_, base_low, 10.0), apical_slab([r_], p_, base_low, 10.0)
        c = cancellation(per_slice_volumes_ml(p_, (1, 1, 10)), per_slice_volumes_ml(r_, (1, 1, 10)), sb, sa)
        assert c["basal_ml"] + c["mid_ml"] + c["apical_ml"] == pytest.approx(c["total_ml"])
        assert c["abs_slice_sum_ml"] >= abs(c["total_ml"]) - 1e-12
        assert c["n_basal_slices"] + c["n_apical_slices"] + c["n_mid_slices"] == nz


def test_reversed_stack_gives_mirrored_regions():
    ref = cyl(8, range(1, 7))
    sb = basal_slab([ref], ref, True, 10.0)
    sb_r = basal_slab([ref[:, :, ::-1]], ref[:, :, ::-1], False, 10.0)
    assert np.array_equal(sb, sb_r[::-1])
    sa = apical_slab([ref], ref, True, 10.0)
    sa_r = apical_slab([ref[:, :, ::-1]], ref[:, :, ::-1], False, 10.0)
    assert np.array_equal(sa, sa_r[::-1])


# ---------- T04: minimum basal per-slice Dice ----------

def test_slice_dice_empty_rules():
    ref = cyl(4, [1, 2])
    pred = cyl(4, [0, 1])                       # extra slice 0, missed slice 2, slice 3 empty in both
    sel = np.ones(4, bool)
    prof = slice_dice_profile(pred, ref, sel)
    assert prof[0] == 0.0 and prof[1] == 1.0 and prof[2] == 0.0 and prof[3] is None
    m = min_slice_dice(pred, ref, sel)
    assert m == {"min": 0.0, "n_slices": 4, "n_defined": 3, "n_both_empty": 1, "n_pred_only": 1, "n_ref_only": 1}


def test_min_slice_dice_undefined_when_nothing_to_score():
    e = np.zeros((8, 8, 3), bool)
    assert min_slice_dice(e, e, np.ones(3, bool))["min"] is None
    assert min_slice_dice(cyl(3, [0]), cyl(3, [0]), np.zeros(3, bool))["min"] is None


def test_min_slice_dice_partial_overlap_value():
    ref = cyl(2, [0, 1])
    pred = ref.copy()
    pred[:, :16, 1] = False                     # remove half of slice 1
    m = min_slice_dice(pred, ref, np.ones(2, bool))["min"]
    assert 0.5 < m < 0.8


# ---------- T01: seeds within a patient ----------

def test_seed_aggregate_shows_cancellation_across_seeds():
    a = seed_aggregate([5.0, -5.0, 5.0])
    assert a["mean_abs_over_seeds"] == pytest.approx(5.0)
    assert a["abs_of_mean"] == pytest.approx(5 / 3)
    assert a["cancellation_across_seeds"] == pytest.approx(5 - 5 / 3)
    assert a["seed_sd"] == pytest.approx(np.std([5, -5, 5], ddof=1))
    b = seed_aggregate([2.0, 2.0, 2.0])
    assert b["cancellation_across_seeds"] == 0 and b["seed_sd"] == 0


def test_seed_aggregate_missing_values():
    a = seed_aggregate([3.0, None, np.nan])
    assert a["n_seeds_observed"] == 1 and np.isnan(a["seed_sd"])
    assert seed_aggregate([None, None])["n_seeds_observed"] == 0


def _long(values):
    """values: {(family, case): [e0, e1, e2]} -> per-checkpoint rows."""
    rows = []
    for (fam, case), errs in values.items():
        for s, e in enumerate(errs):
            if e is not None:
                rows.append({"reference": "original", "family": fam, "seed": s, "case": case, "err_x": e})
    return pd.DataFrame(rows)


def test_family_summary_primary_is_mean_abs_over_seeds_and_reports_incomplete():
    long = _long({("A", "p1"): [4, -4, 4], ("A", "p2"): [1, 1, 1], ("A", "p3"): [2, None, 2],
                  ("B", "p1"): [1, 1, 1], ("B", "p2"): [1, 1, 1], ("B", "p3"): [1, 1, 1]})
    fpt = family_patient_table(long, ["err_x"])
    p3 = fpt[(fpt.family == "A") & (fpt.case == "p3")].iloc[0]
    assert not p3.complete and p3.n_seeds_observed == 2
    s = family_summary(fpt, 3).set_index("family")
    assert s.loc["A", "n_patients_used"] == 2 and s.loc["A", "patients_excluded_incomplete"] == 1
    assert s.loc["A", "abs_error_mean"] == pytest.approx((4 + 1) / 2)
    assert s.loc["A", "abs_error_of_mean_prediction_mean"] == pytest.approx((4 / 3 + 1) / 2)
    d = paired_family_differences(fpt, (("A", "B"),)).iloc[0]
    assert d.n_patients_paired == 2 and d.patients_dropped_incomplete == 1
    assert d.mean_paired_difference == pytest.approx(((4 - 1) + (1 - 1)) / 2)


# ---------- T02: accounting and votes ----------

@pytest.mark.parametrize("votes,expected", [
    ([True, True, False], True), ([True, True, None], True), ([False, False, None], False), ([True, False, None], None),
    ([True, None, None], None), ([None, None, None], None), ([True, False, False], False), ([True, True], True),
    ([True], None), ([True, np.nan, True], True),
])
def test_majority_vote(votes, expected):
    assert majority_vote(votes, 3) is expected


def test_majority_vote_rejects_extra_votes():
    with pytest.raises(ValueError):
        majority_vote([True] * 4, 3)


def test_account_pairs_every_expected_pair():
    fails = pd.DataFrame([{"model": "m2", "case": "p1", "failure": "no LV/myocardium in pass 1"}])
    seg = pd.DataFrame([{"model": "m1", "case": "p2", "structure": "rv_cavity", "phase": "ES", "empty_prediction": True},
                        {"model": "m1", "case": "p1", "structure": "rv_cavity", "phase": "ES", "empty_prediction": False}])
    acc = account_pairs(["p1", "p2"], ["m1", "m2"], {("m1", "p1"), ("m1", "p2")}, fails, seg).set_index(["model", "case"])
    assert len(acc) == 4
    assert acc.loc[("m2", "p1"), "status"] == "failed" and acc.loc[("m2", "p2"), "status"] == "missing"
    assert acc.loc[("m1", "p2"), "empty_structures"] == "rv_cavity@ES"
    assert acc.loc[("m1", "p2"), "counts_as_failure_by_protocol"] and not acc.loc[("m1", "p1"), "counts_as_failure_by_protocol"]


def _fn_seg(seed, case, lv_ef_pred, basal_min):
    fn = {"reference": "original", "model": f"acdc_sax_{seed}", "family": "ACDC", "seed": seed, "case": case,
          "lv_ef_model_grid": lv_ef_pred, "lv_ef_ref": 60.0, "rv_ef_model_grid": 50.0, "rv_ef_ref": 50.0,
          "lv_edv_model_grid_ml": 100.0, "lv_edv_ref_ml": 100.0, "lv_esv_model_grid_ml": 40.0, "lv_esv_ref_ml": 40.0,
          "rv_edv_model_grid_ml": 100.0, "rv_edv_ref_ml": 100.0, "rv_esv_model_grid_ml": 50.0, "rv_esv_ref_ml": 50.0}
    seg = [{"reference": "original", "model": f"acdc_sax_{seed}", "case": case, "structure": st, "phase": ph, "dice": 0.95,
            "hd95_mm": 3.0, "basal_min_slice_dice": basal_min if st == "lv_cavity" else 0.9}
           for st in ("lv_cavity", "rv_cavity") for ph in ("ED", "ES")]
    return fn, seg


def test_checkpoint_flags_thresholds_and_patient_counts():
    fns, segs = [], []
    for seed, (ef_pred, bm) in enumerate([(62.0, 0.65), (61.0, 0.75), (70.0, None)]):
        f, s = _fn_seg(seed, "p1", ef_pred, bm)
        fns.append(f)
        segs += s
    fl = checkpoint_flags(pd.DataFrame(fns), pd.DataFrame(segs))
    lv = fl[fl.ventricle == "LV"].set_index("seed")
    assert lv.loc[0, "poor_local_70"] is True and lv.loc[0, "poor_local_60"] is False and lv.loc[0, "poor_local_80"] is True
    assert lv.loc[1, "poor_local_70"] is False
    assert lv.loc[2, "accurate_ef"] == False  # noqa: E712 (pandas returns numpy bool)
    assert lv.loc[0, "accurate_ef_but_large_volume_or_poor_local"] == True  # noqa: E712
    assert lv.loc[1, "accurate_ef_but_large_volume_or_poor_local"] == False  # noqa: E712
    assert lv.loc[2, "accurate_ef_but_large_volume_or_poor_local"] == False  # noqa: E712;  # EF not accurate decides it
    cnt = patient_flag_counts(fl, ["accurate_ef", "poor_local_70"]).set_index(["ventricle", "flag"])
    assert cnt.loc[("LV", "accurate_ef"), "positive"] == 1
    # poor_local_70 votes: True, False, undefined (seed 2 has no defined basal slice) -> indeterminate, not positive
    assert lv.loc[2, "poor_local_70"] is None
    assert cnt.loc[("LV", "poor_local_70"), "positive"] == 0 and cnt.loc[("LV", "poor_local_70"), "indeterminate"] == 1


# ---------- T07: lock ----------

def _fake_root(tmp_path):
    root = tmp_path / "repo"
    for rel in (*SCORING_FILES, *PREPROCESSING_FILES, *ENTRY_POINTS, PROTOCOL_FILE, STATISTICAL_PLAN_FILE):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"# content of {rel}\n")
    (root / "configs").mkdir(exist_ok=True)
    for m in ("acdc_sax_0", "mnms_sax_0"):
        (root / "configs" / f"seg_{m}.yaml").write_text(
            f"name: {m}\ncheckpoint:\n  revision: abc\n  sha256: {m}hash\n")
    zips = root / "zips"
    zips.mkdir()
    for p in ("patient201", "patient202"):
        (zips / f"{p}.zip").write_bytes(p.encode())
    refined = root / "refined"
    refined.mkdir()
    (refined / "patient201_frame01.nii.gz").write_bytes(b"r1")
    return root, zips, refined


def _lock(root, zips, refined, pilot=("patient101",)):
    cur = current_record(root, ["patient201", "patient202"], list(pilot), zips, ["acdc_sax_0", "mnms_sax_0"], refined, "src@1")
    return {**cur, "approved_by_user": "2026-12-31"}, cur


def test_lock_matches_unchanged_state(tmp_path):
    root, zips, refined = _fake_root(tmp_path)
    lock, cur = _lock(root, zips, refined)
    assert verify_lock(lock, cur) == []
    assert cur["analysis_definitions"] == json.loads(json.dumps(ANALYSIS_DEFINITIONS))


@pytest.mark.parametrize("mutate,expect", [
    (lambda r, z, f: (r / PROTOCOL_FILE).write_text("edited"), "protocol_sha256"),
    (lambda r, z, f: (r / STATISTICAL_PLAN_FILE).write_text("edited"), "statistical_plan_sha256"),   # T54
    (lambda r, z, f: (z / "patient202.zip").write_bytes(b"other"), "cohort.source_zip_sha256.patient202"),
    (lambda r, z, f: (r / "src/cinepipe/benchmark_summary.py").write_text("x"), "scoring_sha256"),
    (lambda r, z, f: (r / "src/cinepipe/preprocess.py").write_text("x"), "preprocessing_sha256"),
    (lambda r, z, f: (r / "configs/seg_mnms_sax_0.yaml").write_text("checkpoint:\n  revision: abc\n  sha256: other\n"),
     "models.mnms_sax_0"),
    (lambda r, z, f: (f / "patient201_frame01.nii.gz").write_bytes(b"changed"), "references.refined_rv"),
])
def test_lock_detects_drift(tmp_path, mutate, expect):
    root, zips, refined = _fake_root(tmp_path)
    lock, _ = _lock(root, zips, refined)
    mutate(root, zips, refined)
    _, cur = _lock(root, zips, refined)
    problems = verify_lock(lock, cur)
    assert any(p.startswith(expect) for p in problems), problems


def test_lock_rejects_pilot_overlap_unapproved_and_old_schema(tmp_path):
    root, zips, refined = _fake_root(tmp_path)
    lock, cur = _lock(root, zips, refined, pilot=("patient202",))
    assert any("overlaps the pilot" in p for p in verify_lock(lock, cur))
    lock, cur = _lock(root, zips, refined)
    assert any("not approved" in p for p in verify_lock({**lock, "approved_by_user": ""}, cur))
    old = {"protocol_sha256": cur["protocol_sha256"], "approved_by_user": "2026-12-31"}
    probs = verify_lock(old, cur)
    assert any("schema" in p for p in probs) and any("missing field: cohort" in p for p in probs)
    assert LOCK_SCHEMA == 4


def test_lock_changed_analysis_definition(tmp_path):
    root, zips, refined = _fake_root(tmp_path)
    lock, cur = _lock(root, zips, refined)
    lock["analysis_definitions"] = {**lock["analysis_definitions"], "accurate_ef_abs_pp": 4.0}
    assert any(p.startswith("analysis_definitions.accurate_ef_abs_pp") for p in verify_lock(lock, cur))
