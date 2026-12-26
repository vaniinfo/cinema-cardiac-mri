"""Regenerate the synthetic example inputs in examples/ (no clinical data; every value is invented).

    "$PY" -I examples/make_synthetic_examples.py

Writes, next to this file:
  synthetic_reports.txt                         four invented report texts in the format src/cinepipe/reports.py parses
  report_values.example.csv                     the values parsed from them (same columns as scripts/report_comparison.py)
  comparison_example/comparison_per_case.csv    invented model-vs-report rows (same columns as scripts/report_comparison_all.py)
  comparison_example/summary_primary_cases.csv  invented summary (copied unchanged by scripts/clinical_eligibility.py)
The configuration that goes with them is clinical_config.example.json (hand-written). Report cases Case91-Case94 map to the
invented exam keys CASE_091-CASE_094; they do not correspond to any real examination.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from cinepipe.reports import consistency_issues, parse_report, split_cases  # noqa: E402

# (case, height cm, weight kg, BSA, LV EDV, EDVi, ESV, ESVi, SV, EF, mass, massi, RV EDV, ESV, SV, EF)
REPORTS = [
    (91, 180, 80, 2.00, 150, 75, 60, 30, 90, 60, 120, 60, 160, 70, 90, 56),   # consistent
    (92, 170, 70, 1.82, 140, 77, 56, 45, 84, 60, 110, 60, 150, 66, 84, 56),   # LV ESVi inconsistent (56/1.82 = 30.8)
    (93, 160, 60, 1.63, 120, 74, 50, 31, 70, 58, 90, 55, 130, 60, 70, 54),    # consistent, linkage unconfirmed
    (94, 175, 90, 2.08, 200, 96, 120, 58, 80, 40, 160, 77, 210, 140, 70, 33), # consistent, linkage unconfirmed
]
# invented model values per report case: {family: (LV EDV, LV ESV, LV EF, RV EDV, RV ESV, RV EF, LV mass)}
MODEL = {
    91: {"ACDC": (158, 58, 63.3, 150, 68, 54.7, 115), "M&Ms": (148, 62, 58.1, 155, 72, 53.5, 125), "M&Ms-2": (151, 61, 59.6, 158, 71, 55.1, 121)},
    92: {"ACDC": (150, 52, 65.3, 140, 60, 57.1, 104), "M&Ms": (138, 57, 58.7, 146, 66, 54.8, 113), "M&Ms-2": (141, 56, 60.3, 149, 65, 56.4, 111)},
    93: {"ACDC": (130, 47, 63.8, 122, 57, 53.3, 86), "M&Ms": (118, 52, 55.9, 127, 61, 52.0, 93), "M&Ms-2": (121, 51, 57.9, 129, 60, 53.5, 91)},
    94: {"ACDC": (214, 117, 45.3, 196, 133, 32.1, 152), "M&Ms": (197, 123, 37.6, 205, 142, 30.7, 165), "M&Ms-2": (202, 121, 40.1, 209, 139, 33.5, 162)},
}
MEASURES = [("LV", "EDV", "ml", "lv_edv_ml", 0), ("LV", "ESV", "ml", "lv_esv_ml", 1), ("LV", "EF", "%", "lv_ef_percent", 2),
            ("RV", "EDV", "ml", "rv_edv_ml", 3), ("RV", "ESV", "ml", "rv_esv_ml", 4), ("RV", "EF", "%", "rv_ef_percent", 5),
            ("LV", "Mass (exploratory)", "g", "lv_mass_g", 6)]
SERIES = {91: "1001", 92: "1002", 93: "1003", 94: "1004"}


def report_text() -> str:
    out = []
    for c, h, w, bsa, edv, edvi, esv, esvi, sv, ef, m, mi, redv, resv, rsv, ref in REPORTS:
        out += [f"Case{c:02d}", "SYNTHETIC REPORT - invented values for software testing only.",
                f"The indexed values were calculated based on a height of {h} cm and a weight of {w} kg for a BSA of {bsa:.2f} m2.",
                f"LV EDV = {edv} ml", f"LV EDVi = {edvi} ml/m2", f"LV ESV = {esv} ml", f"LV ESVi = {esvi} ml/m2", f"LV SV = {sv} ml",
                f"LV EF = {ef} %", f"LV Mass = {m} g", f"LV Massi = {mi} g/m2", f"RV EDV = {redv} ml", f"RV ESV = {resv} ml",
                f"RV SV = {rsv} ml", f"RV EF = {ref} %", "------"]
    return "\n".join(out) + "\n"


def main() -> None:
    text = report_text()
    (HERE / "synthetic_reports.txt").write_text(text, encoding="utf-8")
    parsed = {k: parse_report(v) for k, v in sorted(split_cases(text).items())}
    fields = ["report_case", "height_cm", "weight_kg", "weight_unit_printed", "bsa_m2", "contrast_given"] + \
             [f"{s}_{k}" for s in ("lv", "rv") for k in ("edv_ml", "edvi_ml_m2", "esv_ml", "esvi_ml_m2", "sv_ml", "ef_percent")] + \
             ["lv_mass_g", "lv_massi_g_m2", "n_arithmetic_issues"]
    with open(HERE / "report_values.example.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for k, v in parsed.items():
            w.writerow({"report_case": f"Case{k:02d}", **{f: v.get(f) for f in fields[1:-1]}, "n_arithmetic_issues": len(consistency_issues(v))})

    comp_dir = HERE / "comparison_example"
    comp_dir.mkdir(exist_ok=True)
    cols = ["case", "series", "report_case", "case_set", "model", "ventricle", "measure", "unit", "report", "model_value", "difference",
            "difference_pct_of_report", "status", "ed_frame", "es_frame", "flags"]
    with open(comp_dir / "comparison_per_case.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for c, fams in MODEL.items():
            rep = parsed[c]
            for fam, vals in fams.items():
                for ven, mea, unit, col, i in MEASURES:
                    r, mv = rep.get(col), vals[i]
                    d = None if r is None else round(mv - r, 1)
                    w.writerow({"case": f"CASE_{c:03d}", "series": SERIES[c], "report_case": f"Case{c:02d}",
                                "case_set": "primary" if c in (91, 92) else "secondary", "model": fam, "ventricle": ven, "measure": mea,
                                "unit": unit, "report": r, "model_value": mv, "difference": d,
                                "difference_pct_of_report": None if d is None or unit == "%" else round(100 * d / r, 1),
                                "status": "included", "ed_frame": 0, "es_frame": 9, "flags": ""})
    with open(comp_dir / "summary_primary_cases.csv", "w", newline="") as fh:
        fh.write("model,ventricle,measure,n_primary_cases,note\nACDC,LV,EF,2,synthetic placeholder\n")
    print("synthetic examples written to", HERE.as_posix())


if __name__ == "__main__":
    main()
