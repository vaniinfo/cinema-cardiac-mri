"""T36: reference-independent instability measures. Synthetic data only."""

import numpy as np
import pandas as pd
import pytest

from cinepipe.instability import (
    SHIFTS, assert_reference_free, auto_phase_function, checkpoint_measures, family_range, frame_volumes_ml, measure_inputs,
    seed_mean, seed_sd, top_k_overlap,
)


def _row(model, fam, seed, case, cond, lv_ef, lv_edv, rv_ef=50.0, rv_edv=150.0, **kw):
    return {"model": model, "family": fam, "seed": seed, "case": case, "condition": cond, "lv_ef": lv_ef, "lv_edv": lv_edv,
            "lv_esv": lv_edv * (1 - lv_ef / 100), "rv_ef": rv_ef, "rv_edv": rv_edv, "rv_esv": rv_edv / 2, **kw}


def _table(case="p1", shifts=(1.0, -3.0, 0.5, 2.0), interp=0.4, seeds=(0, 1, 2), fam="ACDC", base=60.0):
    rows = []
    for s in seeds:
        m = f"acdc_sax_{s}"
        rows.append(_row(m, fam, s, case, "baseline", base + s, 150.0))
        for cond, d in zip(SHIFTS, shifts):
            rows.append(_row(m, fam, s, case, cond, base + s + d, 150.0 + 10 * d))
        rows.append(_row(m, fam, s, case, "interp_nearest", base + s + interp, 150.0))
    return pd.DataFrame(rows)


def test_crop_and_interp_measures():
    ck = checkpoint_measures(_table())
    lv = ck[ck.ventricle == "LV"].iloc[0]
    assert lv.S1_crop_ef == pytest.approx(3.0) and lv.S2_crop_edv == pytest.approx(30.0) and lv.S3_interp_ef == pytest.approx(0.4)


def test_reference_columns_refused_and_dropped():
    t = _table()
    with pytest.raises(ValueError):
        checkpoint_measures(t.assign(lv_ef_ref=55.0))
    with pytest.raises(ValueError):
        assert_reference_free(t.assign(group="DCM"))
    a = checkpoint_measures(measure_inputs(t.assign(lv_ef_ref=55.0, err_lv_ef=1.0, dice=0.9)))
    b = checkpoint_measures(measure_inputs(t.assign(lv_ef_ref=10.0, err_lv_ef=-40.0, dice=0.1)))
    pd.testing.assert_frame_equal(a, b)


def test_missing_shift_makes_crop_measure_undefined_not_zero():
    t = _table()
    t = t[~((t.model == "acdc_sax_0") & (t.condition == SHIFTS[1]))]
    ck = checkpoint_measures(t)
    r = ck[(ck.model == "acdc_sax_0") & (ck.ventricle == "LV")].iloc[0]
    assert r.S1_crop_ef is None or np.isnan(r.S1_crop_ef)
    pm = seed_mean(ck, ["S1_crop_ef"])
    assert pm[pm.ventricle == "LV"].S1_crop_ef.iloc[0] == pytest.approx(3.0)        # 2 of 3 seeds still defined
    pm1 = seed_mean(ck[ck.model != "acdc_sax_1"], ["S1_crop_ef"])                    # only one defined seed left
    assert pm1[pm1.ventricle == "LV"].S1_crop_ef.iloc[0] is None


def test_seed_sd_and_family_range():
    t = pd.concat([_table(fam="ACDC", base=60.0),
                   _table(fam="M&Ms", base=50.0).assign(model=lambda d: d.model.str.replace("acdc", "mnms")),
                   _table(fam="M&Ms-2", base=55.0).assign(model=lambda d: d.model.str.replace("acdc", "mnms2"))])
    ck = checkpoint_measures(t)
    sd = seed_sd(ck)
    assert sd[(sd.family == "ACDC") & (sd.ventricle == "LV")].S4_seed_sd_ef.iloc[0] == pytest.approx(1.0)
    fr = family_range(ck)
    assert fr[fr.ventricle == "LV"].S5_family_range_ef.iloc[0] == pytest.approx(10.0)
    fr2 = family_range(ck[ck.family != "M&Ms"])
    assert fr2[fr2.ventricle == "LV"].S5_family_range_ef.iloc[0] is None


def test_auto_phase_and_frame_volumes():
    lab = np.zeros((4, 4, 2, 3), np.uint8)
    lab[:2, :2, :, 0] = 3      # 8 voxels
    lab[:1, :2, :, 1] = 3      # 4 voxels
    lab[:2, :2, :, 2] = 3
    lab[2:, 2:, :, :] = 1
    lv, rv = frame_volumes_ml(lab, 0.01)
    assert list(lv) == pytest.approx([0.08, 0.04, 0.08])
    f = auto_phase_function(lv, rv)
    assert f["ed_frame"] == 0 and f["es_frame"] == 1 and f["lv_ef"] == pytest.approx(50.0)
    assert auto_phase_function(np.zeros(3), np.zeros(3))["lv_ef"] is None


def test_top_k_overlap():
    m = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10.0])
    assert top_k_overlap(m, m) == 3 and top_k_overlap(m, -m) == 0
    assert top_k_overlap(m.iloc[:5], m.iloc[:5]) is None
