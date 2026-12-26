"""Eligibility rules on synthetic report values (no clinical data)."""

from cinepipe.eligibility import eligibility, endpoint_report_flags, exam_category


def base(**kw):
    v = dict(bsa_m2=2.0, lv_edv_ml=150.0, lv_esv_ml=60.0, lv_sv_ml=90.0, lv_ef_percent=60.0, lv_edvi_ml_m2=75.0,
             lv_esvi_ml_m2=30.0, lv_mass_g=120.0, lv_massi_g_m2=60.0)
    v.update(kw)
    return v


def test_consistent_report_has_no_flags():
    assert endpoint_report_flags(base(), "LV", "ESV") == []
    assert endpoint_report_flags(base(), "LV", "EF") == []


def test_index_flag_on_esv_only():
    v = base(lv_esvi_ml_m2=45.0)   # synthetic: index inconsistent, volume consistent
    f = endpoint_report_flags(v, "LV", "ESV")
    assert len(f) == 1 and "index printed 45" in f[0] and "consistent with SV and EF: yes" in f[0]
    assert endpoint_report_flags(v, "LV", "EDV") == []


def test_mass_flag():
    v = base(lv_mass_g=100.0, lv_massi_g_m2=95.0)   # synthetic: mass and index disagree
    f = endpoint_report_flags(v, "LV", "Mass (exploratory)")
    assert f and "190 g" in f[0]


def test_categories():
    assert exam_category(False, False) == "C"
    assert exam_category(True, False) == "A"
    assert exam_category(True, True) == "B"


def test_eligibility_rules():
    assert eligibility("A", 100.0, [], [], 110.0, "") == (True, True, "eligible")
    p, s, r = eligibility("C", 100.0, [], [], 110.0, "")
    assert (p, s) == (False, False) and "unconfirmed" in r
    p, s, r = eligibility("B", 100.0, ["x"], [], 110.0, "")
    assert (p, s) == (False, True)
    p, s, r = eligibility("A", 100.0, [], [], 110.0, "coverage flag")
    assert (p, s) == (False, True)
    p, s, _ = eligibility("A", None, [], [], 110.0, "")
    assert (p, s) == (False, False)
