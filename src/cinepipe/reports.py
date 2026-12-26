"""Read volumetric values from clinical cardiac MRI text reports and check their internal arithmetic.

Report measurements are a numerical reference, not contours. Values are read exactly as printed; nothing is corrected.
Only measurement lines and the body-size line are parsed; clinical history, dates and free text are never extracted.
"""

from __future__ import annotations

import math
import re

_CASE = re.compile(r"^\s*(?:\d+\.\s*)?Case0*(\d+)\s*$", re.IGNORECASE)
_MEAS = re.compile(r"^\s*(LV|RV)\s+(EDVi|EDV|ESVi|ESV|SV|EF|Massi|Mass indexed|Mass)\s*=\s*([\d.]+)", re.IGNORECASE)
_BSA = re.compile(r"height of\s+([\d.]+)\s*(?:cm|centimeter)s?\s+and a weight of\s+([\d.]+)\s*(kg|kilograms?|lbs?)\s*for a BSA of\s+([\d.]+)",
                  re.IGNORECASE | re.DOTALL)
_KEY = {"edv": "edv_ml", "edvi": "edvi_ml_m2", "esv": "esv_ml", "esvi": "esvi_ml_m2", "sv": "sv_ml", "ef": "ef_percent",
        "mass": "mass_g", "massi": "massi_g_m2", "mass indexed": "massi_g_m2"}
LB_TO_KG = 0.45359237


def split_cases(text: str) -> dict[int, str]:
    """Split a multi-report text into {case number: report text}. Raises on a repeated case number."""
    out: dict[int, list[str]] = {}
    cur = None
    for line in text.splitlines():
        m = _CASE.match(line)
        if m:
            cur = int(m.group(1))
            if cur in out:
                raise ValueError(f"case {cur} appears twice")
            out[cur] = []
            continue
        if cur is not None:
            out[cur].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


def parse_report(body: str) -> dict:
    """Return the printed values of one report (None where absent)."""
    vals: dict = {}
    for line in body.splitlines():
        m = _MEAS.match(line)
        if m:
            key = f"{m.group(1).lower()}_{_KEY[m.group(2).lower()]}"
            if key in vals:
                raise ValueError(f"{key} printed twice")
            vals[key] = float(m.group(3))
    b = _BSA.search(" ".join(body.split()))
    if b:
        w = float(b.group(2))
        vals["height_cm"] = float(b.group(1))
        vals["weight_kg"] = round(w * LB_TO_KG, 2) if b.group(3).lower().startswith("lb") else w
        vals["weight_unit_printed"] = "lb" if b.group(3).lower().startswith("lb") else "kg"
        vals["bsa_m2"] = float(b.group(4))
    vals["contrast_given"] = not bool(re.search(r"performed without intravenous contrast", body, re.IGNORECASE))
    return vals


def consistency_issues(v: dict, tol_ml: float = 1.0, tol_ef: float = 1.0, tol_index: float = 1.5, tol_bsa: float = 0.03) -> list[str]:
    """Arithmetic checks on printed values. Tolerances allow for rounding of printed integers."""
    issues = []
    bsa = v.get("bsa_m2")
    if bsa and v.get("height_cm") and v.get("weight_kg"):
        h, w = v["height_cm"], v["weight_kg"]
        mo, du = math.sqrt(h * w / 3600), 0.007184 * h**0.725 * w**0.425
        if abs(mo - bsa) > tol_bsa and abs(du - bsa) > tol_bsa:
            issues.append(f"BSA {bsa} differs from Mosteller {mo:.2f} and DuBois {du:.2f}")
    for s in ("lv", "rv"):
        edv, esv, sv, ef = (v.get(f"{s}_{k}") for k in ("edv_ml", "esv_ml", "sv_ml", "ef_percent"))
        if None in (edv, esv):
            continue
        if sv is not None and abs(edv - esv - sv) > tol_ml:
            issues.append(f"{s.upper()} SV {sv} vs EDV-ESV {edv - esv:g}")
        if ef is not None and abs(100 * (edv - esv) / edv - ef) > tol_ef:
            issues.append(f"{s.upper()} EF {ef} vs 100(EDV-ESV)/EDV {100 * (edv - esv) / edv:.1f}")
        if bsa:
            for raw, idx in (("edv_ml", "edvi_ml_m2"), ("esv_ml", "esvi_ml_m2")):
                if v.get(f"{s}_{idx}") is not None and abs(v[f"{s}_{raw}"] / bsa - v[f"{s}_{idx}"]) > tol_index:
                    issues.append(f"{s.upper()} {idx.split('_')[0].upper()} printed {v[f'{s}_{idx}']:g} vs {v[f'{s}_{raw}'] / bsa:.1f} from volume/BSA")
    if bsa and v.get("lv_mass_g") is not None and v.get("lv_massi_g_m2") is not None:
        if abs(v["lv_mass_g"] / bsa - v["lv_massi_g_m2"]) > tol_index:
            issues.append(f"LV mass {v['lv_mass_g']:g} g / BSA = {v['lv_mass_g'] / bsa:.1f} g/m2 vs printed {v['lv_massi_g_m2']:g} "
                          f"(printed index x BSA = {v['lv_massi_g_m2'] * bsa:.0f} g)")
    return issues


def identical_reports(cases: dict[int, str]) -> list[tuple[int, int]]:
    """Pairs of cases whose report text is identical after whitespace normalisation."""
    norm = {k: " ".join(t.split()) for k, t in cases.items()}
    ks = sorted(norm)
    return [(a, b) for i, a in enumerate(ks) for b in ks[i + 1:] if norm[a] == norm[b]]
