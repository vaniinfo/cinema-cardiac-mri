"""Regression tests for T12 (flag counts on the expected grid), T13 (one complete cohort for reference sensitivity) and T14
(input verification against source archives). Task T15. Synthetic data only."""

import zipfile

import pandas as pd
import pytest

from cinepipe.benchmark_summary import (
    account_pairs, complete_cohort, patient_flag_counts, patient_flag_votes, reference_sensitivity,
)
from cinepipe.input_verification import (
    InputVerificationError, archive_members, extract_fresh, prepare_inputs, sha256_file, verify_extracted,
)

FAMS = ["ACDC", "M&Ms", "M&Ms-2"]
PIDS = ["p1", "p2", "p3"]


# ---------- T12 ----------

def _flags(rows):
    return pd.DataFrame(rows, columns=["family", "seed", "case", "ventricle", "accurate_ef"])


def test_flag_counts_full_grid_three_passes_and_missing_family():
    # ACDC: p1 and p2 pass on all three seeds; p3 failed on every seed (no flag rows). M&Ms: entirely missing.
    # M&Ms-2: p1 has two observed matching votes and one missing seed -> positive; p2 one vote only -> indeterminate.
    rows = [("ACDC", s, p, "LV", True) for p in ("p1", "p2") for s in range(3)]
    rows += [("M&Ms-2", 0, "p1", "LV", True), ("M&Ms-2", 1, "p1", "LV", True), ("M&Ms-2", 0, "p2", "LV", True)]
    fl = _flags(rows)
    models = [f"{d}_sax_{s}" for d in ("acdc", "mnms", "mnms2") for s in range(3)]
    prefix = {"ACDC": "acdc", "M&Ms-2": "mnms2"}
    observed = {(f"{prefix[f]}_sax_{s}", p) for f, s, p, _, _ in rows}
    failures = pd.DataFrame([{"model": f"acdc_sax_{s}", "case": "p3", "failure": "no LV"} for s in range(3)])
    acct = account_pairs(PIDS, models, observed, failures, None)
    cnt = patient_flag_counts(fl, ["accurate_ef"], PIDS, FAMS, ventricles=("LV",), pair_status=acct).set_index("family")
    assert cnt.n_patients.tolist() == [3, 3, 3]                       # every expected patient in every family
    a = cnt.loc["ACDC"]
    assert (a.positive, a.negative, a.indeterminate) == (2, 0, 1)      # failed patient retained as indeterminate
    assert a.patients_with_failed_seed == 1 and a.patients_no_observed_seed == 1
    m = cnt.loc["M&Ms"]
    assert (m.positive, m.negative, m.indeterminate, m.patients_no_observed_seed) == (0, 0, 3, 3)
    m2 = cnt.loc["M&Ms-2"]
    assert (m2.positive, m2.indeterminate) == (1, 2) and m2.patients_with_missing_seed == 3


def test_flag_votes_need_two_observed_matching_votes():
    fl = _flags([("ACDC", 0, "p1", "LV", True), ("ACDC", 1, "p1", "LV", False), ("ACDC", 2, "p1", "LV", None),
                 ("ACDC", 0, "p2", "LV", False), ("ACDC", 1, "p2", "LV", False)])
    v = patient_flag_votes(fl, ["accurate_ef"], ["p1", "p2"], ["ACDC"], ("LV",)).set_index("case")
    assert v.loc["p1", "accurate_ef"] is None                          # 1 vs 1 with one undefined: indeterminate
    assert v.loc["p2", "accurate_ef"] is False                         # two observed negatives, one missing seed


def test_flag_counts_empty_flags_all_indeterminate():
    cnt = patient_flag_counts(_flags([]), ["accurate_ef"], PIDS, FAMS, ventricles=("LV", "RV"))
    assert len(cnt) == 6 and (cnt.indeterminate == 3).all() and (cnt.positive == 0).all()


# ---------- T13 ----------

def _fpt(vals):
    """vals: {(reference, family, case): value}; absent = missing."""
    return pd.DataFrame([{"reference": r, "family": f, "case": c, "outcome": "err_rv_ef_model_grid", "mean_abs_over_seeds": v,
                          "complete": True} for (r, f, c), v in vals.items()])


def test_reference_sensitivity_uses_one_complete_cohort_no_spurious_reversal():
    # A: family X original/refined 1/1 on p1, 9/missing on p2.  B: family Y 2/2 on p1 only.
    fpt = _fpt({("original", "X", "p1"): 1.0, ("refined_rv", "X", "p1"): 1.0, ("original", "X", "p2"): 9.0,
                ("original", "Y", "p1"): 2.0, ("refined_rv", "Y", "p1"): 2.0})
    r = reference_sensitivity(fpt, ["err_rv_ef_model_grid"], families=["X", "Y"], pids=["p1", "p2"])
    prim = r[r.analysis == "complete_cohort"].set_index("family")
    assert (prim.n_cohort == 1).all() and (prim.n_excluded == 1).all()
    assert prim.loc["X", "mean_change"] == 0 and prim.loc["Y", "mean_change"] == 0
    assert prim.loc["X", "rank_original"] == prim.loc["X", "rank_refined_rv"] == 1
    assert prim.loc["Y", "rank_original"] == prim.loc["Y", "rank_refined_rv"] == 2
    assert not prim.ranking_changed.any()
    # the available-case view (secondary) shows the artefact that the primary analysis removes
    sec = r[r.analysis == "available_case"].set_index("family")
    assert sec.loc["X", "abs_error_original"] == 5.0 and sec.loc["X", "abs_error_refined_rv"] == 1.0
    assert sec.loc["X", "rank_original"] == 2 and sec.loc["X", "rank_refined_rv"] == 1   # apparent reversal, secondary only
    assert sec.loc["X", "mean_change"] == 0                                                # paired change is still zero


def test_reference_sensitivity_empty_intersection_gives_no_ranking():
    fpt = _fpt({("original", "X", "p1"): 1.0, ("refined_rv", "X", "p1"): 1.0,
                ("original", "Y", "p2"): 2.0, ("refined_rv", "Y", "p2"): 3.0})
    r = reference_sensitivity(fpt, ["err_rv_ef_model_grid"], families=["X", "Y"], pids=["p1", "p2"])
    prim = r[r.analysis == "complete_cohort"]
    assert (prim.n_cohort == 0).all() and prim.rank_original.isna().all() and prim.ranking_changed.isna().all()
    assert prim.note.str.contains("empty").all()
    assert complete_cohort(fpt, "err_rv_ef_model_grid", ["X", "Y"], ("original", "refined_rv"), ["p1", "p2"]) == []


def test_reference_sensitivity_incomplete_seed_or_missing_family_excludes_patient():
    fpt = _fpt({(r, f, c): 1.0 for r in ("original", "refined_rv") for f in ("X", "Y") for c in ("p1", "p2")})
    fpt.loc[(fpt.family == "Y") & (fpt.case == "p2") & (fpt.reference == "refined_rv"), "complete"] = False
    r = reference_sensitivity(fpt, ["err_rv_ef_model_grid"], families=["X", "Y", "Z"], pids=["p1", "p2"])
    assert (r[r.analysis == "complete_cohort"].n_cohort == 0).all()          # family Z absent -> nobody complete everywhere
    r = reference_sensitivity(fpt, ["err_rv_ef_model_grid"], families=["X", "Y"], pids=["p1", "p2"])
    assert (r[r.analysis == "complete_cohort"].n_cohort == 1).all()          # p2 incomplete in Y/refined -> excluded


# ---------- T14 ----------

def _zip(path, pid, files, extra=None):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(f"{pid}/{name}", data)
        z.writestr(f"{pid}/MANDATORY_CITATION.md", "cite")      # not kept
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return path


FILES = {"Info.cfg": "ED: 1\nES: 9\n", "p9_4d.nii.gz": b"\x00img" * 50, "p9_frame01_gt.nii.gz": b"\x01gt" * 20}


@pytest.fixture
def arch(tmp_path):
    return _zip(tmp_path / "p9.zip", "p9", FILES)


def test_clean_fresh_extraction_verifies(arch, tmp_path):
    d = extract_fresh(arch, "p9", tmp_path / "src" / "p9", sha256_file(arch))
    assert sorted(p.name for p in d.iterdir()) == sorted(FILES)
    assert verify_extracted(d, arch, "p9", sha256_file(arch)) == []
    with pytest.raises(InputVerificationError):                # never extracts over an existing folder
        extract_fresh(arch, "p9", d)


def test_altered_partial_and_stale_inputs_are_detected(arch, tmp_path):
    d = extract_fresh(arch, "p9", tmp_path / "p9")
    (d / "p9_4d.nii.gz").write_bytes(b"edited")                                        # altered
    (d / "p9_frame01_gt.nii.gz").unlink()                                              # partial
    (d / "p9_frame09_gt.nii.gz").write_bytes(b"left over")                             # stale extra file
    probs = verify_extracted(d, arch, "p9")
    assert any("p9_4d.nii.gz differs" in p for p in probs)
    assert any("missing p9_frame01_gt.nii.gz" in p for p in probs)
    assert any("extra file p9_frame09_gt.nii.gz" in p for p in probs)


def test_stale_folder_from_older_archive_and_changed_locked_archive(tmp_path):
    (tmp_path / "old").mkdir()
    old = _zip(tmp_path / "old" / "p9.zip", "p9", FILES)
    d = extract_fresh(old, "p9", tmp_path / "p9")
    new = _zip(tmp_path / "p9.zip", "p9", {**FILES, "Info.cfg": "ED: 1\nES: 8\n"})
    assert any("Info.cfg differs" in p for p in verify_extracted(d, new, "p9"))       # folder unpacked from another version
    assert any("locked archive" in p for p in verify_extracted(d, old, "p9", sha256_file(new)))


def test_unsafe_or_foreign_members_refused(tmp_path):
    bad = _zip(tmp_path / "p9.zip", "p9", FILES, extra={"../evil.nii.gz": b"x"})
    with pytest.raises(InputVerificationError):
        archive_members(bad, "p9")
    other = _zip(tmp_path / "q.zip", "p8", FILES)
    with pytest.raises(InputVerificationError):
        extract_fresh(other, "p9", tmp_path / "x")
    assert not (tmp_path / "x").exists()                                               # nothing written before validation


def test_prepare_inputs_verifies_existing_extracts_missing_and_refuses_problems(tmp_path):
    zips, src = tmp_path / "zips", tmp_path / "src"
    zips.mkdir()
    for pid in ("p9", "p8"):
        _zip(zips / f"{pid}.zip", pid, {k.replace("p9", pid): v for k, v in FILES.items()})
    extract_fresh(zips / "p9.zip", "p9", src / "p9")
    rec = prepare_inputs(["p9", "p8"], zips, src)
    assert rec["patients"] == {"p9": "verified existing", "p8": "freshly extracted"}
    assert set(rec["source_zip_sha256"]) == {"p9", "p8"}
    (src / "p8" / "Info.cfg").write_text("tampered")
    with pytest.raises(InputVerificationError, match="p8: Info.cfg differs"):
        prepare_inputs(["p9", "p8"], zips, src)
    with pytest.raises(InputVerificationError, match="locked archive"):
        prepare_inputs(["p9"], zips, src, {"p9": "0" * 64})
    with pytest.raises(InputVerificationError, match="not found"):
        prepare_inputs(["p7"], zips, src)
