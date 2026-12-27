"""T37: descriptive comparison of the T36 instability measures with baseline expert-reference error (saved outputs only).

Follows docs/instability_measures_spec_T36.md (committed before this evaluation). Outcome per family x patient x ventricle =
mean over seeds of |error| at the dataset ED/ES frames, model grid, original ACDC labels, T10 baseline condition. Spearman
rank correlation (n = 10 patients per group) and top-3 overlap (chance 0.9). No p-values, thresholds or AUC. Exploratory.

  "$PY" -I scripts/instability_vs_error.py --t36 runs/<..._instability_measures_T36>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark_relations import spearman  # noqa: E402
from cinepipe.instability import top_k_overlap  # noqa: E402

SPEC = "docs/instability_measures_spec_T36.md"
CODE = ("scripts/instability_vs_error.py", "src/cinepipe/instability.py", "src/cinepipe/benchmark_relations.py", SPEC)
PAIRS = [("S1_crop_ef", "abs_ef_error"), ("S1r_crop_ef_dataset_frames", "abs_ef_error"), ("S2_crop_edv", "abs_edv_error"),
         ("S3_interp_ef", "abs_ef_error"), ("S6_crop_mask", "abs_ef_error"), ("S4_seed_sd_ef", "abs_ef_error")]


def baseline_errors(fn: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    b = fn[(fn.condition == "baseline") & (fn.reference == "original")]
    rows = []
    for r in b.itertuples():
        for v in ("lv", "rv"):
            rows.append({"model": r.model, "family": r.family, "seed": r.seed, "case": r.case, "ventricle": v.upper(),
                         "abs_ef_error": abs(getattr(r, f"{v}_ef_model_grid") - getattr(r, f"{v}_ef_ref")),
                         "abs_edv_error": abs(getattr(r, f"{v}_edv_model_grid_ml") - getattr(r, f"{v}_edv_ref_ml"))})
    ck = pd.DataFrame(rows)
    fam = ck.groupby(["family", "case", "ventricle"]).agg(abs_ef_error=("abs_ef_error", "mean"),
                                                          abs_edv_error=("abs_edv_error", "mean"),
                                                          n_seeds=("seed", "size")).reset_index()
    allck = ck.groupby(["case", "ventricle"]).agg(abs_ef_error_all9=("abs_ef_error", "mean"), n_ckpt=("model", "size")).reset_index()
    return fam, allck


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--t36", type=Path, required=True)
    a = ap.parse_args()
    t36 = a.t36.resolve()
    man36 = json.loads((t36 / "manifest.json").read_text(encoding="utf-8"))
    spec_now = hashlib.sha256((ROOT / SPEC).read_bytes()).hexdigest()
    if spec_now != man36["specification"]["sha256"]:
        raise SystemExit("specification changed since the T36 measures were built; stopping")
    t10 = ROOT / man36["source_run"]
    fn = pd.read_csv(t10 / "function_metrics.csv")
    fam_err, all_err = baseline_errors(fn)
    pm = pd.read_csv(t36 / "LOCAL_t36_patient_measures.csv")
    s5 = pd.read_csv(t36 / "LOCAL_t36_family_range.csv")
    j = pm.merge(fam_err, on=["family", "case", "ventricle"], how="outer", validate="one_to_one")
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_instability_vs_error_T37"
    out.mkdir(parents=True)
    rows = []
    for (fam, ven), g in j.groupby(["family", "ventricle"], sort=False):
        g = g.set_index("case")
        for m, e in PAIRS:
            rho, n = spearman(g[m], g[e])
            rows.append({"family": fam, "ventricle": ven, "measure": m, "outcome": e, "n_patients": n,
                         "spearman_rho": rho, "top3_overlap": top_k_overlap(g[m], g[e]), "top3_chance": 0.9,
                         "measure_median": g[m].median(), "outcome_median": g[e].median()})
    k = s5.merge(all_err, on=["case", "ventricle"], how="outer")
    for ven, g in k.groupby("ventricle"):
        g = g.set_index("case")
        rho, n = spearman(g["S5_family_range_ef"], g["abs_ef_error_all9"])
        rows.append({"family": "all families", "ventricle": ven, "measure": "S5_family_range_ef",
                     "outcome": "abs_ef_error_all9", "n_patients": n, "spearman_rho": rho,
                     "top3_overlap": top_k_overlap(g["S5_family_range_ef"], g["abs_ef_error_all9"]), "top3_chance": 0.9,
                     "measure_median": g["S5_family_range_ef"].median(), "outcome_median": g["abs_ef_error_all9"].median()})
    res = pd.DataFrame(rows)
    # direction summary per measure: groups with rho > 0, < 0, top-3 overlap above chance
    summ = res.groupby("measure").agg(groups=("spearman_rho", "size"), rho_positive=("spearman_rho", lambda s: int((s > 0).sum())),
                                      rho_negative=("spearman_rho", lambda s: int((s < 0).sum())),
                                      rho_min=("spearman_rho", "min"), rho_max=("spearman_rho", "max"),
                                      top3_overlap_ge2=("top3_overlap", lambda s: int((s >= 2).sum())),
                                      top3_overlap_0=("top3_overlap", lambda s: int((s == 0).sum()))).reset_index()
    res.round(4).to_csv(out / "t37_correlations.csv", index=False)
    summ.round(4).to_csv(out / "t37_direction_summary.csv", index=False)
    j.round(5).to_csv(out / "LOCAL_t37_patient_table.csv", index=False)
    k.round(5).to_csv(out / "LOCAL_t37_family_range_table.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T37",
        "command": "python scripts/instability_vs_error.py " + " ".join(sys.argv[1:]), "inference": "none", "training": "none",
        "t36_run": t36.relative_to(ROOT).as_posix(), "t10_run": man36["source_run"], "reference": "original ACDC labels only",
        "specification": {"file": SPEC, "sha256": spec_now,
                          "commit_before_evaluation": "dbc342e (pushed before this run)"},
        "correlations": len(res), "multiplicity": "uncorrected; the same 10 patients in every correlation",
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE},
        "publication": "aggregate files only; LOCAL_* files hold per-patient values"}, indent=1, default=str), encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())
    print(summ.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
