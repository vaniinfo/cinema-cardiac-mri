"""T21: joint (same-checkpoint) versus separate majority votes. Synthetic data only."""

import pandas as pd

from cinepipe.benchmark_relations import joint_and_separate_votes, joint_vs_separate_summary, tri_and


def _flags(per_seed, case="p1", fam="ACDC", ven="LV"):
    """per_seed: list of (accurate_ef, poor_local_70) or None for a missing seed."""
    rows = []
    for s, v in enumerate(per_seed):
        if v is None:
            continue
        rows.append({"family": fam, "seed": s, "case": case, "ventricle": ven, "accurate_ef": v[0],
                     "poor_local_60": v[1], "poor_local_70": v[1], "poor_local_80": v[1]})
    return pd.DataFrame(rows)


def _one(per_seed):
    v = joint_and_separate_votes(_flags(per_seed), ["p1"], ["ACDC"], ventricles=("LV",), threshold_cols=["poor_local_70"])
    r = v.iloc[0]
    return r.joint, r.separate


def test_tri_and():
    assert tri_and(True, True) is True and tri_and(True, False) is False and tri_and(None, False) is False
    assert tri_and(True, None) is None and tri_and(None, None) is None


def test_split_majority_positive_by_separate_but_not_joint():
    # each condition holds in 2 of 3 checkpoints, but together in only one
    assert _one([(True, False), (False, True), (True, True)]) == ("negative", "positive")


def test_agreeing_cases():
    assert _one([(True, True), (True, True), (False, False)]) == ("positive", "positive")
    assert _one([(False, True), (False, True), (False, True)]) == ("negative", "negative")


def test_missing_seed_is_a_missing_vote_for_both_rules():
    assert _one([(True, True), (True, True), None]) == ("positive", "positive")
    assert _one([(True, True), (False, False), None]) == ("indeterminate", "indeterminate")
    # separate: EF 2/2 positive but basal 1-1 -> indeterminate; joint: 1 positive, 1 negative -> indeterminate
    assert _one([(True, True), (True, False), None]) == ("indeterminate", "indeterminate")
    assert _one([None, None, None]) == ("indeterminate", "indeterminate")


def test_undefined_values_stay_undefined():
    # basal Dice undefined in two checkpoints: joint votes are undefined unless EF already makes them negative
    assert _one([(True, None), (True, None), (True, True)]) == ("indeterminate", "indeterminate")
    assert _one([(False, None), (False, None), (True, True)]) == ("negative", "negative")


def test_summary_denominators_and_discrepancies():
    fl = pd.concat([_flags([(True, False), (False, True), (True, True)], case="p1"),
                    _flags([(True, True), (True, True), None], case="p2")])
    v = joint_and_separate_votes(fl, ["p1", "p2", "p3"], ["ACDC"], ventricles=("LV",), threshold_cols=["poor_local_70"])
    s = joint_vs_separate_summary(v).iloc[0]
    assert s.n_patients == 3 and s.patients_with_missing_seed == 2          # p2 one seed missing, p3 all missing
    assert s.joint_positive == 1 and s.separate_positive == 2 and s.discrepant_patients == 1
    assert s.joint_neg__separate_pos == 1 and s.joint_ind__separate_ind == 1
    assert s.joint_positive + s.joint_negative + s.joint_indeterminate == 3
