"""Phase B audit: measurement-level eligibility of the existing clinical-report comparisons (no model run).

Reads the existing all-case comparison (`report_comparison_all.py` output) and the parsed report values; never changes a
report value or an earlier run. Writes a new run folder with:
  exam_endpoint_eligibility.csv   one row per examination x endpoint (report side, model availability per model)
  measurement_eligibility.csv     one row per examination x endpoint x model (primary / sensitivity eligibility)
  summary_1_all_provisional.csv   every available comparison, exploratory; distribution only (no accuracy statistics)
  summary_2_confirmed_eligible.csv
  summary_3_confirmed_with_flagged.csv
  summary_4_previous_exclusion_approach.csv  (copy of the earlier summary, unchanged)
  README.md, manifest.json

Usage:
  "$PY" -I scripts/clinical_eligibility.py --comparison runs/<all-case comparison folder> [--clinical-config <json>]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe.eligibility import ENDPOINTS, endpoint_report_flags, eligibility, exam_category  # noqa: E402

from cinepipe.local_config import exam_blockers, load_clinical_config, resolve  # noqa: E402

# Case linkage, exam-level blockers and the report-values location are clinical details: they are read from the local-only
# clinical config (private/local_config/clinical_config.json; synthetic example in examples/). See docs/data_schemas.md.
REPORT_VALUES: Path
CONFIRMED: dict[str, str]
EXAM_BLOCKERS: dict[tuple[str, str], list[str]]  # reasons a value cannot be primary even if linkage were confirmed
MULTI_STACK_PATIENTS: set[str]  # one patient, two stacks: never counted twice
SHARED_REPORT: set[str]  # one report for two exams: excluded from aggregates


def set_config(cfg: dict) -> None:
    global REPORT_VALUES, CONFIRMED, EXAM_BLOCKERS, MULTI_STACK_PATIENTS, SHARED_REPORT
    REPORT_VALUES = resolve(cfg["report_values_csv"])
    CONFIRMED = dict(cfg["confirmed_linkage"])
    EXAM_BLOCKERS = exam_blockers(cfg)
    MULTI_STACK_PATIENTS = set(cfg["multi_stack_patients"])
    SHARED_REPORT = set(cfg["shared_report_exams"])


def exam_key(report_case: str) -> str:
    return f"CASE_{int(report_case[4:]):03d}"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rel(p: Path) -> str:
    p = Path(p).resolve()
    return p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p.as_posix()


def none_if_nan(x):
    return None if pd.isna(x) else float(x)


def dist(df: pd.DataFrame) -> pd.DataFrame:
    """Distribution of signed differences: n patients, median, min, max. Deliberately no mean, MAE, CI or test."""
    rows = []
    for (model, ventricle, endpoint), g in df.groupby(["model", "ventricle", "endpoint"], sort=False):
        d = g["difference"].dropna()
        rows.append({"model": model, "ventricle": ventricle, "endpoint": endpoint, "n_patients": int(g["case"].nunique()),
                     "median_signed_difference": round(float(d.median()), 1) if len(d) else None,
                     "min": round(float(d.min()), 1) if len(d) else None, "max": round(float(d.max()), 1) if len(d) else None,
                     "cases": " ".join(sorted(g["case"].str.replace("CASE_0", "")))})
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--comparison", type=Path, required=True)
    ap.add_argument("--clinical-config", type=Path, default=None, help="local-only clinical config (see docs/data_schemas.md)")
    ap.add_argument("--out-root", type=Path, default=ROOT / "runs", help="parent folder of the new run folder")
    args = ap.parse_args()
    ccfg = load_clinical_config(args.clinical_config)
    set_config(ccfg)
    args.comparison = args.comparison.resolve()
    comp_csv = args.comparison / "comparison_per_case.csv"
    comp = pd.read_csv(comp_csv, dtype={"series": str})
    rep = pd.read_csv(REPORT_VALUES).set_index("report_case")

    out = args.out_root.resolve() / f"{datetime.now():%Y%m%d_%H%M%S}_clinical_eligibility_audit"
    out.mkdir(parents=True)

    exam_rows, meas_rows = [], []
    for (case, series, report_case), g in comp.groupby(["case", "series", "report_case"], sort=True):
        v = {k: none_if_nan(x) if isinstance(x, (int, float)) else x for k, x in rep.loc[report_case].to_dict().items()}
        confirmed = report_case in CONFIRMED
        flags = {(ven, mea): endpoint_report_flags(v, ven, mea) for ven, mea, _ in ENDPOINTS}
        cat = exam_category(confirmed, any(flags.values()))
        blockers = EXAM_BLOCKERS.get((case, series), [])
        for ven, mea, col in ENDPOINTS:
            rv = v.get(col)
            er = {"case": case, "series": series, "report_case": report_case, "category": cat,
                  "linkage": "confirmed" if confirmed else "unconfirmed",
                  "linkage_basis": CONFIRMED.get(report_case, "assumed by case number only"),
                  "ventricle": ven, "endpoint": mea, "report_value_as_printed": rv,
                  "report_available": rv is not None,
                  "report_arithmetic": "consistent" if not flags[(ven, mea)] else "; ".join(flags[(ven, mea)]),
                  "exam_level_issues": "; ".join(blockers)}
            for model in ("ACDC", "M&Ms", "M&Ms-2"):
                m = g[(g["model"] == model) & (g["ventricle"] == ven) & (g["measure"] == mea)]
                mv = none_if_nan(m["model_value"].iloc[0]) if len(m) else None
                status = m["status"].iloc[0] if len(m) else "no row"
                mflags = m["flags"].iloc[0] if len(m) and isinstance(m["flags"].iloc[0], str) else ""
                model_excl = status.replace("excluded: ", "") if status.startswith("excluded") and "report" not in status else ""
                prim, sens, reason = eligibility(cat, rv, flags[(ven, mea)], blockers, mv, model_excl)
                er[f"model_{model}"] = "available" if mv is not None else "missing"
                er[f"model_{model}_previous_status"] = status
                meas_rows.append({**{k: er[k] for k in ("case", "series", "report_case", "category", "linkage", "ventricle",
                                                         "endpoint", "report_value_as_printed")},
                                  "model": model, "model_value": mv,
                                  "difference": None if mv is None or rv is None else round(mv - rv, 1),
                                  "eligible_primary": prim, "eligible_sensitivity": sens, "reason": reason,
                                  "previous_status": status, "model_flags": mflags})
            prim_any = [r["eligible_primary"] for r in meas_rows[-3:]]
            sens_any = [r["eligible_sensitivity"] for r in meas_rows[-3:]]
            er["eligible_primary_models"] = sum(prim_any)
            er["eligible_sensitivity_models"] = sum(sens_any)
            er["reason"] = meas_rows[-1]["reason"] if not all(prim_any) else "eligible"
            exam_rows.append(er)

    exam = pd.DataFrame(exam_rows)
    meas = pd.DataFrame(meas_rows)
    exam.to_csv(out / "exam_endpoint_eligibility.csv", index=False)
    meas.to_csv(out / "measurement_eligibility.csv", index=False)

    # Summary 1: all provisional comparisons. One value per patient: patients with two candidate stacks and the two exams
    # sharing one report are listed in measurement_eligibility.csv but left out of the distribution.
    s1src = meas[~meas["case"].isin(MULTI_STACK_PATIENTS | SHARED_REPORT) & meas["difference"].notna()]
    s1 = dist(s1src)
    s1.insert(0, "label", "PROVISIONAL, exploratory: mostly unconfirmed scan-report matches; not an accuracy estimate")
    s1.to_csv(out / "summary_1_all_provisional.csv", index=False)
    s2 = meas[meas["eligible_primary"]]
    s2.to_csv(out / "summary_2_confirmed_eligible.csv", index=False)
    s3 = meas[meas["eligible_sensitivity"]]
    s3.to_csv(out / "summary_3_confirmed_with_flagged.csv", index=False)
    shutil.copyfile(args.comparison / "summary_primary_cases.csv", out / "summary_4_previous_exclusion_approach.csv")

    n_conf = exam.loc[exam["linkage"] == "confirmed", "case"].nunique()
    cats = exam.drop_duplicates(["case", "series"])[["case", "series", "report_case", "category", "linkage_basis",
                                                      "exam_level_issues"]]
    qflags = exam[exam["report_arithmetic"] != "consistent"][["report_case", "ventricle", "endpoint", "report_value_as_printed",
                                                              "report_arithmetic"]].drop_duplicates()
    readme = [
        "# Clinical reference eligibility audit (Phase B), " + f"{datetime.now():%Y-%m-%d}",
        "",
        "Research prototype, not clinically validated. Restricted: clinical measurements, local only. No model was run; inputs are the",
        f"existing comparison `{rel(args.comparison)}` and the parsed report values. Report values are as printed; none corrected.",
        "",
        "## Reference categories",
        "A = confirmed scan-report match, internally consistent report; B = confirmed, one or more questionable report values;",
        "C = scan-report match unconfirmed.",
        "",
        cats.to_markdown(index=False),
        "",
        f"**Confirmed linkage: {n_conf} examination(s).** "
        + ("A meaningful clinical cohort summary is currently unavailable: only one examination has a confirmed scan-report match. "
           "Summaries 2 and 3 are therefore one patient's values, not a cohort result." if n_conf <= 1 else ""),
        "",
        "## Questionable report values (kept as printed)",
        "",
        qflags.to_markdown(index=False) if len(qflags) else "None.",
        "",
        "## Summaries",
        f"1. `summary_1_all_provisional.csv`: every available comparison except patients with two candidate stacks ({', '.join(sorted(MULTI_STACK_PATIENTS))})",
        f"   and the two exams sharing one report ({', '.join(sorted(SHARED_REPORT))}); one value per patient; distribution only (n, median, range).",
        f"   Exploratory: linkage unconfirmed for all but {', '.join(exam_key(c) for c in sorted(CONFIRMED))}. Not an accuracy estimate; no mean error, CI or test computed.",
        "2. `summary_2_confirmed_eligible.csv`: confirmed linkage, consistent report value, no model-side flag.",
        "3. `summary_3_confirmed_with_flagged.csv`: confirmed linkage, flagged values included and labelled.",
        "4. `summary_4_previous_exclusion_approach.csv`: the 2026-12-25 summary, unchanged (pooled unconfirmed matches; superseded",
        "   as a primary analysis by this audit).",
        "",
        "Rules: patient is the unit; checkpoints are three measurements of the same patient, not three patients. Values excluded by",
        "earlier rules are still listed with their previous status.",
    ]
    (out / "README.md").write_text("\n".join(readme) + "\n", encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps({
        "script": "scripts/clinical_eligibility.py", "created": datetime.now().isoformat(timespec="seconds"),
        "model_run": False, "inputs": {rel(comp_csv): sha(comp_csv), rel(REPORT_VALUES): sha(REPORT_VALUES)},
        "clinical_config": {"path": rel(ccfg["_path"]), "sha256": sha(ccfg["_path"])},
        "confirmed_linkage": CONFIRMED, "exam_blockers": {f"{k[0]}/{k[1]}": v for k, v in EXAM_BLOCKERS.items()},
        "outputs": sorted(p.name for p in out.iterdir())}, indent=1), encoding="utf-8")
    print(rel(out))


if __name__ == "__main__":
    main()
