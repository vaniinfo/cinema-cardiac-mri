"""Report parsing and arithmetic checks on synthetic text (no clinical data)."""

import pytest

from cinepipe.reports import consistency_issues, identical_reports, parse_report, split_cases

REPORT = """
3.Case21
TECHNIQUE: ... The indexed values were calculated based on a height of 180 cm and a weight of 80 kg for a BSA of 2.00 m2.
LV EDV = 150 ml
LV EDVi = 75 ml/m2
LV ESV = 60 ml
LV ESVi = 30 ml/m2
LV SV = 90 ml
LV EF = 60 %
LV Mass = 120 g
LV Massi = 60 g/m2
RV EDV = 160 ml
RV ESV = 70 ml
RV SV = 90 ml
RV EF = 56 %
------
Case030
The indexed values were calculated based on a height of 165 cm and a weight of 150 lbsfor a BSA of 1.77 m2.
Multi-planar cardiac MR was performed without intravenous contrast.
LV EDV = 130 ml
LV ESV = 50 ml
LV ESVi = 40 ml/m2
LV SV = 80 ml
LV EF = 62 %
LV mass = 100 gm
LV mass indexed = 56 gm/m2
"""


def test_split_and_parse():
    cases = split_cases(REPORT)
    assert sorted(cases) == [21, 30]
    a = parse_report(cases[21])
    assert a["lv_edv_ml"] == 150 and a["lv_ef_percent"] == 60 and a["rv_esv_ml"] == 70 and a["lv_massi_g_m2"] == 60
    assert a["bsa_m2"] == 2.00 and a["weight_kg"] == 80 and a["contrast_given"] is True
    b = parse_report(cases[30])
    assert b["weight_unit_printed"] == "lb" and b["weight_kg"] == pytest.approx(68.04, abs=0.01)
    assert b["lv_mass_g"] == 100 and b["lv_massi_g_m2"] == 56 and b["contrast_given"] is False


def test_consistency_flags_only_real_errors():
    cases = split_cases(REPORT)
    assert consistency_issues(parse_report(cases[21])) == []
    issues = consistency_issues(parse_report(cases[30]))
    assert any("ESVI printed 40" in i for i in issues)
    assert not any("EF" in i.split()[1] for i in issues)  # 62% is consistent with 130/50


def test_duplicates_and_repeated_case():
    assert identical_reports({1: "a  b", 2: "a b", 3: "c"}) == [(1, 2)]
    with pytest.raises(ValueError):
        split_cases("Case21\nx\nCase021\ny")
