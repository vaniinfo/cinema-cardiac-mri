"""T23-T26 helpers (cinepipe.geometry_followup). Synthetic data only."""

import numpy as np
import pandas as pd
import pytest

from cinepipe.geometry_followup import (
    change_distribution, checkpoint_factor_changes, condition_changes, dominant_phase, largest_events,
    patient_factor_values, per_slice_change, unique_patients_any_family,
)

OUT = {"rv_edv": ("rv_edv_model_grid_ml", "rv_edv_ref_ml", "RV", "ml")}


def _fn(rows):
    """rows: (model, family, seed, case, condition, value); reference 100 ml."""
    return pd.DataFrame([{"model": m, "family": f, "seed": s, "case": c, "condition": cond, "scored_against": "native_reference",
                          "rv_edv_model_grid_ml": v, "rv_edv_ref_ml": 100.0} for m, f, s, c, cond, v in rows])


def _grid(case, base, shifts, interp, seeds=(0, 1, 2), fam="ACDC"):
    rows = []
    for s in seeds:
        m = f"acdc_sax_{s}"
        rows.append((m, fam, s, case, "baseline", base))
        for cond, v in zip(("shift_x+10", "shift_x-10", "shift_y+10", "shift_y-10"), shifts[s]):
            rows.append((m, fam, s, case, cond, v))
        rows.append((m, fam, s, case, "interp_nearest", interp[s]))
    return rows


def test_worst_direction_seed_mean_and_recurrence():
    rows = _grid("p1", 100.0, {0: (101, 88, 100, 100), 1: (125, 100, 100, 100), 2: (100, 100, 100, 103)}, {0: 100, 1: 100, 2: 100})
    ch = condition_changes(_fn(rows), OUT)
    cf = checkpoint_factor_changes(ch)
    crop = cf[cf.factor == "crop"].set_index("seed")
    assert list(crop.worst_abs_change) == [12, 25, 3] and crop.loc[0, "worst_signed_change"] == -12
    assert crop.loc[1, "worst_condition"] == "shift_x+10"
    pv = patient_factor_values(cf, ["p1", "p2"], ["ACDC"])
    p1 = pv[(pv.case == "p1") & (pv.factor == "crop")].iloc[0]
    assert p1.seed_mean_abs_change == pytest.approx(40 / 3) and p1["seeds_gt_10"] == 2 and p1["seeds_gt_20"] == 1
    p2 = pv[(pv.case == "p2") & (pv.factor == "crop")].iloc[0]                  # expected patient with no data stays in
    assert p2.n_seeds_observed == 0 and np.isnan(p2.seed_mean_abs_change)
    d = change_distribution(pv).set_index("factor").loc["crop"]
    assert d.n_patients_expected == 2 and d.n_patients_with_value == 1 and d.patients_with_missing_seed == 1
    assert d.patients_any_seed_gt_10 == 1 and d.patients_2of3_seeds_gt_10 == 1 and d.patients_2of3_seeds_gt_20 == 0
    assert d.patients_seed_mean_gt_10 == 1 and d.patients_seed_mean_gt_20 == 0


def test_threshold_is_strict_and_missing_seed_never_counts():
    rows = _grid("p1", 100.0, {0: (110, 100, 100, 100), 1: (111, 100, 100, 100)}, {0: 100, 1: 100}, seeds=(0, 1))
    pv = patient_factor_values(checkpoint_factor_changes(condition_changes(_fn(rows), OUT)), ["p1"], ["ACDC"])
    r = pv[pv.factor == "crop"].iloc[0]
    assert r.n_seeds_observed == 2 and r["seeds_gt_10"] == 1                    # exactly 10 is not "exceeding"
    d = change_distribution(pv).set_index("factor").loc["crop"]
    assert d.patients_2of3_seeds_gt_10 == 0                                      # 1 of 2 observed, seed 2 missing


def test_unique_patients_counted_once_across_families():
    rows = _grid("p1", 100.0, {s: (130, 100, 100, 100) for s in range(3)}, {s: 100 for s in range(3)})
    rows += [(m.replace("acdc", "mnms"), "M&Ms", s, c, cond, v) for m, f, s, c, cond, v in rows]
    pv = patient_factor_values(checkpoint_factor_changes(condition_changes(_fn(rows), OUT)), ["p1"], ["ACDC", "M&Ms"])
    u = unique_patients_any_family(pv).set_index(["factor", "threshold"])
    assert u.loc[("crop", 20.0), "patients_2of3_seeds_gt"] == 1 and u.loc[("crop", 20.0), "families_with_2of3"] == 2


def test_largest_events_and_reference_agreement():
    rows = _grid("p1", 110.0, {s: (100, 100, 100, 100) for s in range(3)}, {0: 140, 1: 110, 2: 110})
    ev = largest_events(condition_changes(_fn(rows), OUT), k=2)
    assert ev.iloc[0].condition == "interp_nearest" and ev.iloc[0].change == 30
    assert ev.iloc[0].agreement_with_reference == "worsens" and ev.iloc[1].agreement_with_reference == "improves"


def test_per_slice_change_and_dominant_phase():
    b = np.zeros((4, 4, 5), np.uint8)
    b[:2, :2, 1:4] = 1
    c = b.copy()
    c[:2, :2, 4] = 1                                                             # slice added beyond the end
    c[0, 0, 2] = 0
    r = per_slice_change(b, c, 1, 1.0)
    assert r["slice_largest_change"] == 4 and r["largest_slice_change_ml"] == 4 and r["slices_added_or_removed"] == 1
    assert r["fraction_of_abs_change_in_largest_slice"] == pytest.approx(0.8) and r["largest_change_at_end_slice"]
    assert dominant_phase(10, 10, 200, 50) == "ES" and dominant_phase(20, 1, 100, 50) == "ED"
    assert dominant_phase(np.nan, 1, 100, 50) == "undetermined"
