"""T53: patient-indexed paired bootstrap (synthetic data only)."""

import numpy as np
import pandas as pd
import pytest

from cinepipe.benchmark_summary import family_summary, paired_family_differences
from cinepipe.paired_bootstrap import PatientBootstrap

PIDS = [f"p{i:02d}" for i in range(12)]


def _vals(seed=1):
    rng = np.random.default_rng(seed)
    return pd.Series(rng.uniform(0, 10, len(PIDS)), index=PIDS)


def test_reproducible_and_independent_of_input_order():
    v = _vals()
    a = PatientBootstrap(PIDS).mean(v)
    b = PatientBootstrap(list(reversed(PIDS))).mean(v.sample(frac=1, random_state=3))
    assert a == b
    assert a["interval_reported"] and a["ci_lo"] < a["estimate"] < a["ci_hi"]


def test_one_value_per_patient_and_known_patients_required():
    bs = PatientBootstrap(PIDS, n_draws=50)
    with pytest.raises(ValueError):
        bs.mean(pd.Series([1.0, 2.0], index=["p00", "p00"]))
    with pytest.raises(ValueError):
        bs.mean(pd.Series([1.0], index=["unknown"]))


def test_draws_are_shared_across_outcomes_so_pairing_is_kept():
    bs = PatientBootstrap(PIDS, n_draws=500)
    a, b = _vals(1), _vals(2)
    d = bs.paired_mean_difference(a, b)
    # the paired difference of means equals the mean of paired differences draw by draw (same patients in both)
    w = bs.counts
    ma = (w * bs.vector(a)).sum(1) / w.sum(1)
    mb = (w * bs.vector(b)).sum(1) / w.sum(1)
    lo, hi = np.percentile(ma - mb, [2.5, 97.5])
    assert d["ci_lo"] == pytest.approx(lo) and d["ci_hi"] == pytest.approx(hi)


def test_eligibility_applied_within_draws_with_effective_n():
    bs = PatientBootstrap(PIDS, n_draws=2000)
    v = _vals()
    v.iloc[:4] = np.nan                       # 4 ineligible patients stay in the draws
    r = bs.mean(v)
    assert r["n_eligible"] == 8 and r["estimate"] == pytest.approx(v.dropna().mean())
    assert r["eff_n_min"] < len(PIDS) and r["eff_n_median"] < len(PIDS)
    assert r["undefined_draws"] == 0 and r["interval_reported"]


def test_unequal_missingness_in_pairs_uses_only_patients_defined_in_both():
    bs = PatientBootstrap(PIDS, n_draws=500)
    a, b = _vals(1), _vals(2)
    a.iloc[0] = np.nan
    b.iloc[1] = np.nan
    r = bs.paired_mean_difference(a, b)
    both = a.notna() & b.notna()
    assert r["n_eligible"] == int(both.sum())
    assert r["estimate"] == pytest.approx((a - b)[both].mean())


def test_interval_rules_few_patients_and_undefined_draws():
    bs = PatientBootstrap(PIDS, n_draws=1000)
    v = pd.Series(np.nan, index=PIDS)
    v.iloc[:3] = [1.0, 2.0, 3.0]
    r = bs.mean(v)
    assert not r["interval_reported"] and "fewer than 5" in r["interval_note"]
    v2 = pd.Series(np.nan, index=PIDS)
    v2.iloc[:5] = [1.0, 2.0, 3.0, 4.0, 5.0]
    r2 = bs.mean(v2, min_n_draw=4)            # many draws contain fewer than 4 eligible patients
    assert r2["undefined_draws"] > 10 and not r2["interval_reported"] and "undefined draws" in r2["interval_note"]


def test_generic_statistic_on_drawn_patients():
    bs = PatientBootstrap(PIDS, n_draws=200)
    v = _vals()
    r = bs.generic(lambda ids: float(np.median([v[i] for i in ids])))
    assert r["estimate"] == pytest.approx(v.median()) and r["interval_reported"]


def _fpt():
    rows = []
    rng = np.random.default_rng(5)
    for fam in ("A", "B"):
        for p in PIDS:
            x = float(rng.uniform(0, 5))
            rows.append({"reference": "original", "family": fam, "outcome": "err", "case": p, "complete": p != "p03" or fam == "A",
                         "n_seeds_observed": 3, "mean_abs_over_seeds": x, "signed_mean": x, "abs_of_mean": x, "seed_sd": 0.1,
                         "cancellation_across_seeds": 0.0})
    return pd.DataFrame(rows)


def test_summaries_use_shared_draws_and_report_effective_n():
    f = _fpt()
    bs = PatientBootstrap(PIDS, n_draws=300)
    s1 = family_summary(f, len(PIDS), boot=bs)
    s2 = family_summary(f.sample(frac=1, random_state=1), len(PIDS), boot=PatientBootstrap(PIDS, n_draws=300))
    pd.testing.assert_frame_equal(s1.sort_values("family").reset_index(drop=True),
                                  s2.sort_values("family").reset_index(drop=True))
    assert {"abs_error_eff_n_min", "abs_error_undefined_draws", "abs_error_interval_note"} <= set(s1.columns)
    d = paired_family_differences(f, pairs=[("A", "B")], boot=bs)
    assert d.n_patients_paired.iloc[0] == 11 and d.ci95.iloc[0] is not None
