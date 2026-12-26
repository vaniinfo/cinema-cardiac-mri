"""T16-T18 helpers (cinepipe.benchmark_relations). Synthetic data only."""

import numpy as np
import pandas as pd
import pytest

from cinepipe.benchmark_relations import (
    ed_es_decomposition, ed_es_summary, ef_vs_poor_local_crosstab, regional_cancellation, spearman,
)


def test_spearman_basic_and_degenerate():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40])[0] == pytest.approx(1.0)
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1])[0] == pytest.approx(-1.0)
    assert np.isnan(spearman([1, 2], [1, 2])[0])                       # n < 3
    assert np.isnan(spearman([1, 1, 1], [1, 2, 3])[0])                 # constant


def _ct(edv_r, esv_r, edv_p, esv_p, fam="ACDC", seed=0, case="p1"):
    ef = lambda d, s: 100 * (d - s) / d  # noqa: E731
    return {"model": f"acdc_sax_{seed}", "family": fam, "seed": seed, "case": case, "ventricle": "LV",
            "edv_err": edv_p - edv_r, "esv_err": esv_p - esv_r, "ef_err": ef(edv_p, esv_p) - ef(edv_r, esv_r),
            "edv_ref": edv_r, "esv_ref": esv_r, "ef_ref": ef(edv_r, esv_r)}


def test_proportional_volume_error_preserves_ef_and_identity_holds():
    d = ed_es_decomposition(pd.DataFrame([_ct(150, 60, 120, 48), _ct(150, 60, 150, 75, seed=1)]))
    p = d.iloc[0]
    assert p.ef_err == pytest.approx(0) and p.common_scale_pct == pytest.approx(-20) and p.differential_pct == pytest.approx(0)
    assert p.ed_es_cancel_ml == pytest.approx(30 + 12 - 18)            # same-sign errors cancel in stroke volume
    q = d.iloc[1]                                                       # ESV only: no cancellation, EF moves
    assert q.ed_es_cancel_ml == pytest.approx(0) and q.ef_err == pytest.approx(-10)
    assert d.ef_err_identity_residual.abs().max() < 1e-9
    s = ed_es_summary(d[d.seed == 0]).iloc[0]
    assert s.patients_proportional_ef_preserved == 1 and s.patients_large_rel_volume_error_ef_within_5 == 1


def test_regional_cancellation_decomposition_adds_up():
    seg = pd.DataFrame([{"model": "m", "family": "F", "seed": 0, "case": "p1", "structure": "lv_cavity", "phase": "ED",
                         "reference": "original", "cancel_total_ml": 1.0, "cancel_basal_ml": 6.0, "cancel_mid_ml": -3.0,
                         "cancel_apical_ml": -2.0, "cancel_abs_slice_sum_ml": 15.0}])
    r = regional_cancellation(seg).iloc[0]
    assert r.sum_abs_regions_ml == 11 and r.within_region_cancel_ml == 4 and r.between_region_cancel_ml == 10
    assert r.slice_cancel_ml == r.within_region_cancel_ml + r.between_region_cancel_ml == 14
    assert bool(r.regions_opposite_sign)


def test_crosstab_covers_every_expected_patient_including_missing_family():
    fl = pd.DataFrame([{"family": "ACDC", "seed": s, "case": "p1", "ventricle": "LV", "accurate_ef": True, "poor_local_60": False,
                        "poor_local_70": True, "poor_local_80": True} for s in range(3)])
    ct = ef_vs_poor_local_crosstab(fl, ["p1", "p2"], ["ACDC", "M&Ms"], ventricles=("LV",))
    tot = ct.groupby(["family", "poor_local_threshold"]).n_patients.sum()
    assert (tot == 2).all()                                             # each table sums to the expected patients
    a70 = ct[(ct.family == "ACDC") & (ct.poor_local_threshold == 0.7)].set_index(["ef_within_5pp", "poor_basal_contour"])
    assert a70.loc[("positive", "positive"), "n_patients"] == 1 and a70.loc[("indeterminate", "indeterminate"), "n_patients"] == 1
    m = ct[ct.family == "M&Ms"].set_index(["ef_within_5pp", "poor_basal_contour", "poor_local_threshold"])
    assert m.loc[("indeterminate", "indeterminate", 0.7), "n_patients"] == 2
