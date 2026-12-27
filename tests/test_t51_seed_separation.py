"""T51: held-out-seed fold tables never use the held-out seed in a score or baseline (synthetic data only)."""

import numpy as np
import pandas as pd
import pytest

from cinepipe.qc_scores import heldout_fold_table

COLS = ["S1_crop_ef", "Q4_shift_mask", "B1_pred_edv", "B2_pred_ef"]


def _ck(seed_k_value=None, k=None):
    rng = np.random.default_rng(0)
    rows = []
    for fam in ("A", "B"):
        for case in ("c1", "c2", "c3"):
            for ven in ("LV", "RV"):
                for s in (0, 1, 2):
                    r = {"family": fam, "case": case, "ventricle": ven, "seed": s,
                         "abs_ef_error": float(rng.uniform(0, 5))}
                    for c in COLS:
                        r[c] = float(rng.uniform(1, 9))
                    if k is not None and s == k:
                        for c in COLS:
                            r[c] = seed_k_value
                    rows.append(r)
    return pd.DataFrame(rows)


@pytest.mark.parametrize("k", [0, 1, 2])
def test_changing_heldout_seed_inputs_does_not_change_scores_or_baselines(k):
    base = heldout_fold_table(_ck(), COLS, k)
    for v in (1e9, -1e9, np.nan, None):
        alt = heldout_fold_table(_ck(v, k), COLS, k)
        pd.testing.assert_frame_equal(base[COLS + ["Q5_seedpair_ef"]], alt[COLS + ["Q5_seedpair_ef"]])
        pd.testing.assert_series_equal(base.abs_ef_error, alt.abs_ef_error)   # outcome is seed k's own error


def test_scores_are_means_of_the_two_other_seeds_and_outcome_is_seed_k():
    ck = _ck()
    t = heldout_fold_table(ck, COLS, 1)
    g = ck[(ck.family == "A") & (ck.case == "c2") & (ck.ventricle == "RV")].set_index("seed")
    row = t[(t.family == "A") & (t.case == "c2") & (t.ventricle == "RV")].iloc[0]
    assert row.S1_crop_ef == pytest.approx((g.S1_crop_ef[0] + g.S1_crop_ef[2]) / 2)
    assert row.B2_pred_ef == pytest.approx((g.B2_pred_ef[0] + g.B2_pred_ef[2]) / 2)
    assert row.Q5_seedpair_ef == pytest.approx(abs(g.B2_pred_ef[0] - g.B2_pred_ef[2]))
    assert row.abs_ef_error == pytest.approx(g.abs_ef_error[1])


def test_missing_other_seed_gives_missing_not_single_seed_value():
    ck = _ck()
    ck = ck[~((ck.family == "A") & (ck.case == "c1") & (ck.ventricle == "LV") & (ck.seed == 2))]
    t = heldout_fold_table(ck, COLS, 0)
    row = t[(t.family == "A") & (t.case == "c1") & (t.ventricle == "LV")].iloc[0]
    assert all(row[c] is None or pd.isna(row[c]) for c in COLS + ["Q5_seedpair_ef"])
    t2 = heldout_fold_table(ck, COLS, 2)                       # seed 2 missing -> outcome missing, scores defined
    row2 = t2[(t2.family == "A") & (t2.case == "c1") & (t2.ventricle == "LV")].iloc[0]
    assert pd.isna(row2.abs_ef_error) and not pd.isna(row2.S1_crop_ef)
