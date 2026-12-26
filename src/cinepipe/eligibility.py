"""Measurement-level eligibility of clinical-report comparisons (Phase B audit, 2026-12-25).

Pure rules, no I/O. Report values are never changed: a questionable value keeps its printed number and gets a flag.

Reference categories (per examination = one report linked to one image stack):
  A  confirmed scan-report match, all compared report measurements internally consistent
  B  confirmed scan-report match, one or more questionable report measurements
  C  unconfirmed scan-report match
"""

from __future__ import annotations

ENDPOINTS = [  # (ventricle, measure label in the comparison CSV, report column)
    ("LV", "EDV", "lv_edv_ml"), ("LV", "ESV", "lv_esv_ml"), ("LV", "EF", "lv_ef_percent"),
    ("RV", "EDV", "rv_edv_ml"), ("RV", "ESV", "rv_esv_ml"), ("RV", "EF", "rv_ef_percent"),
    ("LV", "Mass (exploratory)", "lv_mass_g"),
]


def endpoint_report_flags(v: dict, ventricle: str, measure: str, tol_ml: float = 1.0, tol_ef: float = 1.0,
                          tol_index: float = 1.5) -> list[str]:
    """Arithmetic flags that concern one endpoint's printed report value (same tolerances as reports.consistency_issues)."""
    s = ventricle.lower()
    bsa = v.get("bsa_m2")
    flags: list[str] = []
    if measure.startswith("Mass"):
        m, mi = v.get("lv_mass_g"), v.get("lv_massi_g_m2")
        if bsa and m is not None and mi is not None and abs(m / bsa - mi) > tol_index:
            flags.append(f"mass {m:g} g / BSA {bsa:g} = {m / bsa:.1f} g/m2 vs printed index {mi:g} (index x BSA = {mi * bsa:.0f} g)")
        return flags
    edv, esv, sv, ef = (v.get(f"{s}_{k}") for k in ("edv_ml", "esv_ml", "sv_ml", "ef_percent"))
    if None in (edv, esv):
        return flags
    if sv is not None and abs(edv - esv - sv) > tol_ml:
        flags.append(f"SV {sv:g} vs EDV-ESV {edv - esv:g}")
    if ef is not None and abs(100 * (edv - esv) / edv - ef) > tol_ef:
        flags.append(f"EF {ef:g} vs 100(EDV-ESV)/EDV {100 * (edv - esv) / edv:.1f}")
    if measure in ("EDV", "ESV") and bsa:
        raw, idx = (f"{s}_edv_ml", f"{s}_edvi_ml_m2") if measure == "EDV" else (f"{s}_esv_ml", f"{s}_esvi_ml_m2")
        if v.get(idx) is not None and abs(v[raw] / bsa - v[idx]) > tol_index:
            flags.append(f"{measure} index printed {v[idx]:g} vs {v[raw] / bsa:.1f} from volume/BSA "
                         f"(volume consistent with SV and EF: {'no' if flags else 'yes'})")
    return flags


def exam_category(linkage_confirmed: bool, any_questionable: bool) -> str:
    if not linkage_confirmed:
        return "C"
    return "B" if any_questionable else "A"


def eligibility(category: str, report_value, report_flags: list[str], exam_blockers: list[str], model_value,
                model_exclusion: str) -> tuple[bool, bool, str]:
    """Return (primary, sensitivity, reason).

    Primary: confirmed linkage, report value present and consistent, no exam-level blocker, model value present and not
    excluded by a pre-set model-side rule. Sensitivity: confirmed linkage and both values present; questionable report
    values (printed number) and model-flagged values are included there, labelled. Unconfirmed linkage: neither (listed as
    provisional only).
    """
    reasons = []
    if category == "C":
        reasons.append("scan-report match unconfirmed")
    if report_value is None:
        reasons.append("not recorded in report")
    if model_value is None:
        reasons.append("no model value")
    if exam_blockers:
        reasons.extend(exam_blockers)
    hard = bool(reasons)
    soft = []
    if report_flags:
        soft.append("report value questionable: " + "; ".join(report_flags))
    if model_exclusion:
        soft.append("model-side flag: " + model_exclusion)
    primary = not hard and not soft
    sensitivity = not hard
    return primary, sensitivity, "; ".join(reasons + soft) or "eligible"
