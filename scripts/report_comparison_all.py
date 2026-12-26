"""Compare CineMA volume estimates with clinical-report values for every case with a finished case run (no model run).

  "$PY" -I scripts/report_comparison_all.py --reports data/raw/<export>/clinical_reports/<reports>.txt \
      --runs runs/<case run 1> runs/<case run 2> ... [--clinical-config <json>]

Baseline only (A = model grid, user decision 2026-11-29): volumes measured on the model-grid masks saved by scripts/run_case.py,
ED / ES = each model's own largest / smallest cavity volume, separately for LV and RV. For the confirmed case these equal the values
used in scripts/report_comparison.py (checked 2026-12-25). LV mass is exploratory: model-grid myocardial volume at the LV ED frame x 1.05 g/ml.

The report is a numerical reference (report measurements), not contours: agreement is numerical agreement, not contour accuracy.
Report case N is matched to export CASE_00N by number; confirmed matches are listed in the local clinical config.
Writes a new run folder; existing runs are only read. No patient images are read or written.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import SimpleITK as sitk  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.local_config import load_clinical_config, report_exclusions  # noqa: E402
from cinepipe.measure import LV, MYO, RV  # noqa: E402
from cinepipe.reports import consistency_issues, identical_reports, parse_report, split_cases  # noqa: E402

MODELS = ["acdc_sax_0", "mnms_sax_0", "mnms2_sax_0"]
SHORT = {"acdc_sax_0": "ACDC", "mnms_sax_0": "M&Ms", "mnms2_sax_0": "M&Ms-2"}
MYO_DENSITY = 1.05  # g/ml (SCMR 2020)
MEASURES = [("LV", "edv_ml"), ("LV", "esv_ml"), ("LV", "ef_percent"), ("RV", "edv_ml"), ("RV", "esv_ml"), ("RV", "ef_percent"), ("LV", "mass_g")]
# Why a case is outside the primary set (decided before looking at any comparison number, from the inventory and the report
# text) and which report values are excluded: clinical details, read from the local clinical config (docs/data_schemas.md).
SECONDARY: dict[str, str] = {}
REPORT_EXCLUDE: dict[tuple[str, str, str], str] = {}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_xyzt(path: Path) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(path))))


def measure_run(run: Path) -> dict:
    """Model-grid values and coverage flags per model for one run_case.py output folder."""
    man = json.loads((run / "manifest.json").read_text())
    conv = man["conversion"]
    apex_first = conv["slice_order_native"].startswith("apex")
    out = {"case": man["case"], "series": int(man["series"]), "run": run.relative_to(ROOT).as_posix(), "stack_flags": conv.get("flags") or [],
           "n_slices": conv["n_slices"], "slice_spacing_mm": conv["native_grid"]["spacing"][2], "slice_thickness_mm": conv["slice_thickness_mm"],
           "scanner": conv["scanner"], "models": {}}  # fmt: skip
    for m in MODELS:
        rec = man["models"].get(m, {})
        if "error" in rec or not rec:
            out["models"][m] = {"error": rec.get("error", "model missing from run")}
            continue
        lab = read_xyzt(run / m / "mask_model_grid.nii.gz").astype(np.uint8)
        sp = rec["preprocessing"]["model_grid"]["spacing"]
        vox_ml = float(np.prod(sp)) / 1000.0
        nz = lab.shape[2]
        base_z, apex_z = (nz - 1, 0) if apex_first else (0, nz - 1)
        vals, flags = {}, {"LV": [], "RV": []}
        for vent, value in (("LV", LV), ("RV", RV)):
            v = (lab == value).sum(axis=(0, 1, 2)) * vox_ml
            ed, es = int(np.argmax(v)), int(np.argmin(v))
            edv, esv = float(v[ed]), float(v[es])
            vals[vent] = {"ed_frame": ed, "es_frame": es, "edv_ml": edv, "esv_ml": esv, "sv_ml": edv - esv,
                          "ef_percent": 100.0 * (edv - esv) / edv if edv > 0 else None}  # fmt: skip
            blocked = False
            for tag, t in (("ED", ed), ("ES", es)):
                zs = np.flatnonzero((lab[..., t] == value).any(axis=(0, 1)))
                if len(zs) == 0:
                    flags[vent].append(f"no label at {tag}")
                    blocked = True
                    continue
                if base_z in zs:
                    flags[vent].append(f"label reaches the basal end of the model grid at {tag} (basal coverage may be incomplete)")
                    blocked = True
                if apex_z in zs:
                    flags[vent].append(f"label reaches the apical end of the model grid at {tag}")
                gaps = sorted(set(range(int(zs[0]), int(zs[-1]) + 1)) - {int(z) for z in zs})
                if gaps:
                    flags[vent].append(f"unlabelled model slice(s) {gaps} inside the labelled range at {tag}")
            jump = np.abs(np.diff(np.concatenate([v, v[:1]]))).max() / max(v.max(), 1e-9)
            if jump > 0.15:
                flags[vent].append(f"volume changes by {100 * jump:.0f}% of its maximum between adjacent frames")
            n_sl = (lab == value).any(axis=(0, 1)).sum(axis=0)
            if n_sl.max() - n_sl.min() >= 2:
                flags[vent].append(f"number of labelled model slices varies {int(n_sl.min())}-{int(n_sl.max())} over the cycle")
            vals[vent]["blocked"] = blocked or bool(out["stack_flags"])
        vals["LV"]["mass_g"] = float((lab[..., vals["LV"]["ed_frame"]] == MYO).sum()) * vox_ml * MYO_DENSITY
        cross = rec["function_on_model_grid_crosscheck"]
        for vent in ("LV", "RV"):  # recomputation must equal what run_case.py stored
            for k in ("edv_ml", "esv_ml"):
                if abs(cross[vent.lower()][k] - vals[vent][k]) > 0.05:
                    raise SystemExit(f"{run.name} {m} {vent} {k}: recomputed {vals[vent][k]:.2f} vs stored {cross[vent.lower()][k]:.2f}")
        out["models"][m] = {"values": vals, "flags": flags}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports", type=Path, required=True)
    ap.add_argument("--runs", type=Path, nargs="+", required=True, help="run_case.py output folders")
    ap.add_argument("--clinical-config", type=Path, default=None, help="local-only clinical config (see docs/data_schemas.md)")
    a = ap.parse_args()
    ccfg = load_clinical_config(a.clinical_config)
    SECONDARY.update(ccfg["secondary_cases"])
    REPORT_EXCLUDE.update(report_exclusions(ccfg))

    cases = split_cases(a.reports.read_text(encoding="utf-8"))
    parsed = {k: parse_report(v) for k, v in cases.items()}
    dups = identical_reports(cases)
    arith = {k: consistency_issues(v) for k, v in parsed.items()}

    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_all_cases_report_comparison"
    out.mkdir(parents=True)
    runs = [measure_run(r if r.is_absolute() else ROOT / r) for r in a.runs]

    rows = []
    for r in runs:
        num = int(r["case"].split("_")[1])
        rep_key = f"Case{num:02d}"
        rep = parsed.get(num)
        if rep is None:
            continue
        cset = "secondary" if r["case"] in SECONDARY else "primary"
        for m in MODELS:
            mm = r["models"][m]
            for vent, meas in MEASURES:
                rv_ = rep.get(f"{vent.lower()}_{meas}")
                base = {"case": r["case"], "series": r["series"], "report_case": rep_key, "case_set": cset, "model": SHORT[m], "ventricle": vent,
                        "measure": {"edv_ml": "EDV", "esv_ml": "ESV", "ef_percent": "EF", "mass_g": "Mass (exploratory)"}[meas],
                        "unit": "%" if meas == "ef_percent" else ("g" if meas == "mass_g" else "ml"), "report": rv_}  # fmt: skip
                if "error" in mm:
                    rows.append({**base, "model_value": None, "difference": None, "difference_pct_of_report": None, "status": "model failed: " + mm["error"],
                                 "ed_frame": None, "es_frame": None, "flags": ""})  # fmt: skip
                    continue
                v = mm["values"][vent]
                val = v[meas]
                status = "included"
                if r["stack_flags"]:
                    status = "excluded: stack flagged (" + "; ".join(r["stack_flags"]) + ")"
                elif v["blocked"] and meas != "mass_g":
                    status = "excluded: coverage flag (" + "; ".join(f for f in mm["flags"][vent] if "basal end" in f or "no label" in f) + ")"
                elif v["blocked"] and meas == "mass_g":
                    status = "excluded: LV coverage flag"
                if (rep_key, vent, meas) in REPORT_EXCLUDE:
                    status = "excluded: " + REPORT_EXCLUDE[(rep_key, vent, meas)]
                if rv_ is None:
                    status = "excluded: not recorded in report"
                d = None if (val is None or rv_ is None) else val - rv_
                rows.append({**base, "model_value": None if val is None else round(val, 1), "difference": None if d is None else round(d, 1),
                             "difference_pct_of_report": None if (d is None or meas == "ef_percent") else round(100 * d / rv_, 1), "status": status,
                             "ed_frame": v["ed_frame"], "es_frame": None if meas == "mass_g" else v["es_frame"], "flags": "; ".join(mm["flags"][vent])})  # fmt: skip
    with open(out / "comparison_per_case.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    summ = []
    for m in MODELS:
        for vent, meas in MEASURES:
            name = {"edv_ml": "EDV", "esv_ml": "ESV", "ef_percent": "EF", "mass_g": "Mass (exploratory)"}[meas]
            sel = [x for x in rows if x["model"] == SHORT[m] and x["ventricle"] == vent and x["measure"] == name and x["case_set"] == "primary"]
            d = np.array([x["difference"] for x in sel if x["status"] == "included"], float)
            pct = np.array([x["difference_pct_of_report"] for x in sel if x["status"] == "included" and x["difference_pct_of_report"] is not None], float)
            summ.append({"model": SHORT[m], "ventricle": vent, "measure": name, "n_primary_cases": len(sel), "n_included": len(d),
                         "n_excluded": len(sel) - len(d), "mean_signed_difference": round(float(d.mean()), 1) if len(d) else None,
                         "sd_difference": round(float(d.std(ddof=1)), 1) if len(d) > 1 else None,
                         "mean_absolute_difference": round(float(np.abs(d).mean()), 1) if len(d) else None,
                         "median_absolute_difference": round(float(np.median(np.abs(d))), 1) if len(d) else None,
                         "min_difference": round(float(d.min()), 1) if len(d) else None, "max_difference": round(float(d.max()), 1) if len(d) else None,
                         "n_model_above_report": int((d > 0).sum()), "n_model_below_report": int((d < 0).sum()),
                         "mean_signed_difference_pct": round(float(pct.mean()), 1) if len(pct) else None})  # fmt: skip
    with open(out / "summary_primary_cases.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summ[0]))
        w.writeheader()
        w.writerows(summ)

    # figure: signed difference per case, per measure (numbers only; no images)
    fig, axes = plt.subplots(1, len(MEASURES), figsize=(3.0 * len(MEASURES), 5.2), facecolor="white", sharey=False)
    colours = {"ACDC": "#7a4fd1", "M&Ms": "#d6492a", "M&Ms-2": "#3a3a3a"}
    case_order = sorted({x["case"] + "/" + str(x["series"]) for x in rows})
    for ax, (vent, meas) in zip(axes, MEASURES):
        name = {"edv_ml": "EDV", "esv_ml": "ESV", "ef_percent": "EF", "mass_g": "Mass (exploratory)"}[meas]
        for j, mname in enumerate(colours):
            for x in rows:
                if x["model"] != mname or x["ventricle"] != vent or x["measure"] != name or x["difference"] is None:
                    continue
                yi = case_order.index(x["case"] + "/" + str(x["series"]))
                inc = x["status"] == "included" and x["case_set"] == "primary"
                ax.scatter(x["difference"], yi + (j - 1) * 0.22, color=colours[mname], s=26, marker="o" if inc else "x", alpha=1 if inc else 0.6)
        ax.axvline(0, color="#9a9a9a", lw=0.8)
        ax.set_yticks(range(len(case_order)))
        ax.set_yticklabels(case_order if ax is axes[0] else [], fontsize=8)
        ax.invert_yaxis()
        ax.set_title(f"{vent} {name}\nmodel - report ({'points' if meas == 'ef_percent' else 'g' if meas == 'mass_g' else 'ml'})", fontsize=9, loc="left")
        ax.tick_params(labelsize=8)
        ax.grid(axis="x", color="#e6e6e6")
    handles = [plt.Line2D([], [], color=c, marker="o", ls="", label=n) for n, c in colours.items()]
    handles.append(plt.Line2D([], [], color="#777", marker="x", ls="", label="secondary case or excluded value"))
    fig.legend(handles=handles, loc="lower center", ncols=4, fontsize=8, frameon=False)
    fig.suptitle("CineMA (model grid, baseline) minus clinical-report value, per case. Numerical agreement only, not contour accuracy.", fontsize=10, x=0.01, ha="left")
    fig.text(0.01, 0.005, DISCLAIMER, fontsize=7, color="#777")
    fig.tight_layout(rect=(0, 0.07, 1, 0.95))
    fig.savefig(out / "differences_per_case.png", dpi=140)
    plt.close(fig)

    manifest = {
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"),
        "command": " ".join(["python -I scripts/report_comparison_all.py"] + [str(x).replace("\\", "/") for x in sys.argv[1:]]),
        "what": "CineMA model-grid estimates (baseline A) vs clinical-report values, all cases with a run; numerical agreement only; no model run",
        "report_file": {"path": str(a.reports).replace("\\", "/"), "sha256": sha(a.reports)},
        "identical_report_pairs": [[f"Case{x:02d}", f"Case{y:02d}"] for x, y in dups],
        "report_arithmetic_issues": {f"Case{k:02d}": v for k, v in arith.items() if v},
        "case_mapping": ccfg["case_mapping_note"],
        "primary_set_rule": "one candidate short-axis stack by geometry and a report not duplicated; fixed before any comparison was computed",
        "secondary_cases": SECONDARY,
        "clinical_config_sha256": sha(ccfg["_path"]),
        "exclusion_rules": ["any conversion flag on the stack", "LV or RV label reaches the basal end of the model grid at ED or ES, or no label",
                            ccfg["report_exclusion_rule_note"]],
        "phase_rule": "per model and ventricle, ED / ES = frame of largest / smallest cavity volume on the model grid",
        "runs": [{k: r[k] for k in ("case", "series", "run", "scanner", "n_slices", "slice_spacing_mm", "slice_thickness_mm", "stack_flags")}
                 | {"run_manifest_sha256": sha(ROOT / r["run"] / "manifest.json")} for r in runs],
        "not_done": "no model run here, no contour change, no corrected or what-if volume, no visual review of any new case",
        "restricted": "contains clinical measurements; local only",
    }  # fmt: skip
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
