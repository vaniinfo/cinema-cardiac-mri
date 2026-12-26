"""Compare existing CineMA volume estimates with clinical-report values for one case (no model run).

  "$PY" -I scripts/report_comparison.py --reports data/raw/<export>/clinical_reports/<reports>.txt \
      --report-case N --case CASE_00N --series <series> --v2 runs/<v2 folder> [--clinical-config <json>]

Writes a new run folder and, if absent, the parsed report values + errata to data/processed/<export>/clinical_reports/.
The report is a numerical reference (report measurements), not contours: agreement is numerical agreement, not contour accuracy.
Report text is never copied into outputs beyond the parsed numbers (no ages, dates or history).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe.local_config import load_clinical_config  # noqa: E402
from cinepipe.reports import consistency_issues, identical_reports, parse_report, split_cases  # noqa: E402

MODELS = ["acdc_sax_0", "mnms_sax_0", "mnms2_sax_0"]
MYO_DENSITY = 1.05  # g/ml (SCMR 2020)
# observations from reading the report text (not arithmetic) are clinical details: "report_reading_notes" in the local
# clinical config (docs/data_schemas.md); kept apart from computed checks
READ_NOTES: dict[int, list[str]] = {}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports", type=Path, required=True)
    ap.add_argument("--report-case", type=int, required=True, help="case number as printed in the report file")
    ap.add_argument("--case", required=True)
    ap.add_argument("--series", required=True)
    ap.add_argument("--v2", type=Path, required=True)
    ap.add_argument("--export", default=None, help="export folder name (default: 'export' in the local clinical config)")
    ap.add_argument("--clinical-config", type=Path, default=None, help="local-only clinical config (see docs/data_schemas.md)")
    a = ap.parse_args()
    ccfg = load_clinical_config(a.clinical_config)
    a.export = a.export or ccfg["export"]
    if not a.export:
        raise SystemExit("no export name: pass --export or set 'export' in the clinical config")
    READ_NOTES.update({int(k): list(v) for k, v in ccfg.get("report_reading_notes", {}).items()})

    text = a.reports.read_text(encoding="utf-8")
    cases = split_cases(text)
    parsed = {k: parse_report(v) for k, v in sorted(cases.items())}
    dups = identical_reports(cases)
    errata = {f"Case{k:02d}": {"arithmetic_checks": consistency_issues(v), "noted_on_reading": READ_NOTES.get(k, [])} for k, v in parsed.items()}
    for x, y in dups:
        for k, o in ((x, y), (y, x)):
            errata[f"Case{k:02d}"]["noted_on_reading"].append(f"Report text identical to Case{o:02d} (duplicate paste or the same study).")

    run = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_{a.case}_S{a.series}_report_comparison"
    run.mkdir(parents=True)
    fields = ["report_case", "height_cm", "weight_kg", "weight_unit_printed", "bsa_m2", "contrast_given"] + \
             [f"{s}_{k}" for s in ("lv", "rv") for k in ("edv_ml", "edvi_ml_m2", "esv_ml", "esvi_ml_m2", "sv_ml", "ef_percent")] + \
             ["lv_mass_g", "lv_massi_g_m2", "n_arithmetic_issues"]
    rows = [{"report_case": f"Case{k:02d}", **{f: v.get(f) for f in fields[1:-1]}, "n_arithmetic_issues": len(errata[f"Case{k:02d}"]["arithmetic_checks"])}
            for k, v in parsed.items()]

    def write_values(path: Path) -> None:
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    write_values(run / "report_values_all_cases.csv")
    (run / "report_errata.json").write_text(json.dumps(errata, indent=1))
    proc = ROOT / "data/processed" / a.export / "clinical_reports"
    if not proc.exists():
        proc.mkdir(parents=True)
        write_values(proc / "report_values.csv")
        (proc / "report_errata.json").write_text(json.dumps(errata, indent=1))

    if a.report_case not in parsed:
        raise SystemExit(f"report case {a.report_case} not found")
    rep = parsed[a.report_case]
    if errata[f"Case{a.report_case:02d}"]["arithmetic_checks"]:
        print("WARNING: the report for this case has arithmetic issues:", errata[f"Case{a.report_case:02d}"]["arithmetic_checks"])
    bsa = rep["bsa_m2"]

    # model values (existing outputs only)
    est = []
    with open(a.v2 / "review/whole_ventricle_summary.csv") as fh:
        for r in csv.DictReader(fh):
            if r["grid"] == "model grid (prediction)" and (r["ventricle"] == "RV" or r["phase_basis"] == "common reference phases"):
                est.append({"model": r["model"], "output": "A model grid (BASELINE)", "ventricle": r["ventricle"], "ed_frame": int(r["ed_phase"]),
                            "es_frame": int(r["es_phase"]), "edv_ml": float(r["edv_ml"]), "esv_ml": float(r["esv_ml"]),
                            "sv_ml": float(r["sv_ml"]), "ef_percent": float(r["ef_percent"]), "phase_rule": "own largest/smallest volume (LV common to all models)"})
    with open(a.v2 / "restoration_comparison/volumes_three_outputs.csv") as fh:
        for r in csv.DictReader(fh):
            if r["output"].startswith(("B_", "C_")):
                est.append({"model": r["model"], "output": "B nearest neighbour (scan grid)" if r["output"].startswith("B_") else "C probability restored (scan grid)",
                            "ventricle": "RV" if r["ventricle"].startswith("RV") else "LV", "ed_frame": int(r["ed_phase"]), "es_frame": int(r["es_phase"]),
                            "edv_ml": float(r["edv_ml"]), "esv_ml": float(r["esv_ml"]), "sv_ml": float(r["sv_ml"]), "ef_percent": float(r["ef_percent"]),
                            "phase_rule": "frames common to outputs A/B/C (RV ES may differ from the output's own minimum)"})
    curve = list(csv.DictReader(open(a.v2 / "review/volume_phase_curve.csv")))
    mass = []
    for m in MODELS:
        ed = next(e["ed_frame"] for e in est if e["model"] == m and e["ventricle"] == "LV" and e["output"].startswith("A"))
        for grid, tag in (("model_grid", "A model grid (BASELINE)"), ("scan_grid", "C probability restored (scan grid)")):
            mass.append({"model": m, "output": tag, "frame": ed, "lv_mass_g": round(float(curve[ed][f"{m}|{grid}|myo_ml"]) * MYO_DENSITY, 1)})

    comp = []
    for e in est:
        s = e["ventricle"].lower()
        for meas, unit in (("edv_ml", "ml"), ("esv_ml", "ml"), ("sv_ml", "ml"), ("ef_percent", "%")):
            rv_ = rep.get(f"{s}_{meas}")
            d = round(e[meas] - rv_, 1)
            comp.append({"model": e["model"], "output": e["output"], "ventricle": e["ventricle"], "measure": meas.split("_")[0].upper(), "unit": unit,
                         "report": rv_, "model_value": e[meas], "difference_model_minus_report": d,
                         "difference_percent_of_report": None if meas == "ef_percent" else round(100 * d / rv_, 1),
                         "ed_frame": e["ed_frame"], "es_frame": e["es_frame"], "phase_rule": e["phase_rule"]})
        for meas in ("edv", "esv"):
            val = round(e[f"{meas}_ml"] / bsa, 1)
            rv_ = rep.get(f"{s}_{meas}i_ml_m2")
            comp.append({"model": e["model"], "output": e["output"], "ventricle": e["ventricle"], "measure": meas.upper() + "i", "unit": "ml/m2",
                         "report": rv_, "model_value": val, "difference_model_minus_report": round(val - rv_, 1),
                         "difference_percent_of_report": round(100 * (val - rv_) / rv_, 1), "ed_frame": e["ed_frame"], "es_frame": e["es_frame"],
                         "phase_rule": f"model volume / report BSA {bsa} m2"})
    for x in mass:
        d = round(x["lv_mass_g"] - rep["lv_mass_g"], 1)
        comp.append({"model": x["model"], "output": x["output"], "ventricle": "LV", "measure": "MASS (exploratory)", "unit": "g", "report": rep["lv_mass_g"],
                     "model_value": x["lv_mass_g"], "difference_model_minus_report": d, "difference_percent_of_report": round(100 * d / rep["lv_mass_g"], 1),
                     "ed_frame": x["frame"], "es_frame": None, "phase_rule": "myocardial volume at LV ED frame x 1.05 g/ml"})
    with open(run / f"comparison_{a.case}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(comp[0]))
        w.writeheader()
        w.writerows(comp)

    manifest = {
        "what": f"{a.case} series {a.series}: existing CineMA estimates vs clinical-report values (numerical agreement only; no model run)",
        "created": datetime.now().isoformat(timespec="seconds"),
        "command": " ".join(["python -I scripts/report_comparison.py"] + sys.argv[1:]),
        "report_file": {"path": str(a.reports).replace("\\", "/"), "sha256": sha(a.reports), "cases_found": [f"Case{k:02d}" for k in parsed],
                        "identical_report_pairs": [[f"Case{x:02d}", f"Case{y:02d}"] for x, y in dups]},
        "case_mapping": f"report Case{a.report_case:02d} = export {a.case}: {ccfg['confirmed_linkage'].get(f'Case{a.report_case:02d}', 'NOT confirmed')}. Other report/export mappings unconfirmed.",
        "clinical_config_sha256": sha(ccfg["_path"]),
        "report_is": "clinical report measurements (reporting software, analysed series and contour conventions unknown); not contours",
        "model_sources": {p: sha(a.v2 / p) for p in ("review/whole_ventricle_summary.csv", "restoration_comparison/volumes_three_outputs.csv",
                                                       "review/volume_phase_curve.csv")},
        "baseline": "A model grid (user decision 2026-11-29); B and C are comparisons only",
        "not_done": "no model run, no contour change, no corrected or what-if volume, no other case compared",
        "restricted": "contains clinical measurements and height/weight; local only",
    }
    (run / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(run.relative_to(ROOT))


if __name__ == "__main__":
    main()
