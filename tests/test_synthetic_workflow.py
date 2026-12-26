"""End-to-end check of the clinical-comparison workflow on the synthetic examples (no clinical data, no private/ folder)."""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from cinepipe.local_config import exam_blockers, load_clinical_config, report_exclusions
from cinepipe.reports import consistency_issues, parse_report, split_cases

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"


def test_example_config_loads_and_fills_defaults():
    cfg = load_clinical_config(EX / "clinical_config.example.json")
    assert set(cfg["confirmed_linkage"]) == {"Case91", "Case92"}
    assert exam_blockers(cfg) == {("CASE_094", "1004"): ["two candidate SAX stacks (synthetic example)"]}
    assert ("Case92", "LV", "esv_ml") in report_exclusions(cfg)
    assert cfg["shared_report_exams"] == []


def test_missing_config_is_explicit(tmp_path, monkeypatch):
    monkeypatch.setenv("CINEPIPE_CLINICAL_CONFIG", str(tmp_path / "absent.json"))
    with pytest.raises(SystemExit, match="clinical configuration not found"):
        load_clinical_config()
    assert load_clinical_config(required=False)["confirmed_linkage"] == {}


def test_synthetic_reports_match_example_values():
    parsed = {k: parse_report(v) for k, v in split_cases((EX / "synthetic_reports.txt").read_text(encoding="utf-8")).items()}
    rows = {r["report_case"]: r for r in csv.DictReader(open(EX / "report_values.example.csv", newline=""))}
    assert sorted(rows) == ["Case91", "Case92", "Case93", "Case94"]
    for k, v in parsed.items():
        r = rows[f"Case{k:02d}"]
        assert float(r["lv_edv_ml"]) == v["lv_edv_ml"] and float(r["rv_ef_percent"]) == v["rv_ef_percent"]
        assert int(r["n_arithmetic_issues"]) == len(consistency_issues(v))
    assert [k for k, v in parsed.items() if consistency_issues(v)] == [92]


def test_eligibility_script_on_synthetic_examples(tmp_path):
    out = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "clinical_eligibility.py"),
                          "--clinical-config", str(EX / "clinical_config.example.json"),
                          "--comparison", str(EX / "comparison_example"), "--out-root", str(tmp_path)],
                         capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 0, out.stderr
    run = next(tmp_path.iterdir())
    rows = list(csv.DictReader(open(run / "measurement_eligibility.csv", newline="")))
    cat = {r["case"]: r["category"] for r in rows}
    assert cat == {"CASE_091": "A", "CASE_092": "B", "CASE_093": "C", "CASE_094": "C"}
    prim = {r["case"] for r in rows if r["eligible_primary"] == "True"}
    assert prim <= {"CASE_091", "CASE_092"} and "CASE_091" in prim
    man = json.loads((run / "manifest.json").read_text())
    assert man["model_run"] is False and man["clinical_config"]["path"].endswith("clinical_config.example.json")
