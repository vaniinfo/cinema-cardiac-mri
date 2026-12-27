"""T51: existing instability scores against matched simple baselines (docs/matched_baselines_spec_T51.md).

Saved outputs only (T42-T45 per-checkpoint scores; T10 function metrics for the outcome). No inference, no new scores.
The specification was committed and pushed (ac4b645) before this script first ran; the script checks it is unchanged.

  "$PY" -I scripts/matched_baselines.py --t42 runs/<..._qc_scores_T42_T45>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark_relations import spearman  # noqa: E402
from cinepipe.qc_scores import heldout_fold_table  # noqa: E402

SPEC = "docs/matched_baselines_spec_T51.md"
SPEC_COMMIT = "ac4b645"
CODE = ("scripts/matched_baselines.py", "src/cinepipe/qc_scores.py", SPEC)
SCORES = ["S1_crop_ef", "Q1_shift_range_ef", "Q2_shift_sd_ef", "Q3_shift_mpd_ef", "Q4_shift_mask", "S1_BF_crop_ef"]
BASELINES = ["B1_pred_edv", "B2_pred_ef"]


def _norm(b: bytes) -> str:
    return hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()


def outcome_per_checkpoint(fn: pd.DataFrame) -> pd.DataFrame:
    b = fn[(fn.condition == "baseline") & (fn.reference == "original")]
    rows = []
    for r in b.itertuples():
        for v in ("lv", "rv"):
            rows.append({"model": r.model, "case": r.case, "ventricle": v.upper(),
                         "abs_ef_error": abs(getattr(r, f"{v}_ef_model_grid") - getattr(r, f"{v}_ef_ref"))})
    return pd.DataFrame(rows)


def corr_block(g: pd.DataFrame, cols: list[str], extra: dict) -> list[dict]:
    rows = []
    rb = {b: spearman(g[b], g.abs_ef_error)[0] for b in BASELINES}
    for c in cols:
        if c not in g or g[c].isna().all():
            rows.append({**extra, "measure": c, "kind": "baseline" if c in BASELINES else "score", "n_patients": 0,
                         "n_missing_measure": len(g), "n_missing_outcome": int(g.abs_ef_error.isna().sum()),
                         "spearman_rho": np.nan, "minus_rho_B1": np.nan, "minus_rho_B2": np.nan, "note": "not defined"})
            continue
        rho, n = spearman(g[c], g.abs_ef_error)
        rows.append({**extra, "measure": c, "kind": "baseline" if c in BASELINES else "score", "n_patients": n,
                     "n_missing_measure": int(pd.to_numeric(g[c], errors="coerce").isna().sum()),
                     "n_missing_outcome": int(g.abs_ef_error.isna().sum()), "spearman_rho": rho,
                     "minus_rho_B1": rho - rb["B1_pred_edv"], "minus_rho_B2": rho - rb["B2_pred_ef"], "note": ""})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--t42", type=Path, required=True)
    a = ap.parse_args()
    t42 = a.t42.resolve()
    committed = subprocess.run(["git", "show", f"{SPEC_COMMIT}:{SPEC}"], cwd=ROOT, capture_output=True).stdout
    if not committed or _norm(committed) != _norm((ROOT / SPEC).read_bytes()):
        raise SystemExit("specification differs from the version committed before analysis; stopping")
    man42 = json.loads((t42 / "manifest.json").read_text(encoding="utf-8"))
    t10 = ROOT / man42["source_runs"]["T10"]
    ck = pd.read_csv(t42 / "LOCAL_t42_checkpoint_scores.csv")
    ck = ck.merge(outcome_per_checkpoint(pd.read_csv(t10 / "function_metrics.csv")), on=["model", "case", "ventricle"],
                  how="left", validate="one_to_one")
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_matched_baselines_T51"
    out.mkdir(parents=True)

    # Setting A: held-out seed, scores and baselines both from the two other seeds
    rowsA, tables = [], []
    for k in (0, 1, 2):
        t = heldout_fold_table(ck, SCORES + BASELINES, k)
        tables.append(t)
        for (fam, ven), g in t.groupby(["family", "ventricle"], sort=False):
            rowsA += corr_block(g.set_index("case"), SCORES + ["Q5_seedpair_ef"] + BASELINES,
                                {"setting": "A_heldout_matched", "family": fam, "ventricle": ven, "fold_heldout_seed": k})
    A = pd.DataFrame(rowsA)
    Asum = (A.groupby(["family", "ventricle", "measure", "kind"], sort=False)
            .agg(folds=("spearman_rho", "size"), folds_defined=("spearman_rho", "count"),
                 mean_rho=("spearman_rho", "mean"), min_rho=("spearman_rho", "min"), max_rho=("spearman_rho", "max"),
                 mean_minus_rho_B1=("minus_rho_B1", "mean"), mean_minus_rho_B2=("minus_rho_B2", "mean"),
                 folds_score_above_both_baselines=("minus_rho_B1", lambda s: int(((s > 0) &
                                                    (A.loc[s.index, "minus_rho_B2"] > 0)).sum())),
                 min_n_patients=("n_patients", "min")).reset_index())

    # Setting B: same checkpoint
    rowsB = []
    for (m, ven), g in ck.groupby(["model", "ventricle"], sort=True):
        g = g.set_index("case").assign(Q5_seedpair_ef=np.nan)
        rowsB += corr_block(g, SCORES + ["Q5_seedpair_ef"] + BASELINES,
                            {"setting": "B_same_checkpoint", "family": g.family.iloc[0], "seed": int(g.seed.iloc[0]),
                             "model": m, "ventricle": ven})
    B = pd.DataFrame(rowsB)
    Bsum = (B.groupby(["family", "ventricle", "measure", "kind"], sort=False)
            .agg(checkpoints=("spearman_rho", "size"), checkpoints_defined=("spearman_rho", "count"),
                 mean_rho=("spearman_rho", "mean"), min_rho=("spearman_rho", "min"), max_rho=("spearman_rho", "max"),
                 checkpoints_score_above_both_baselines=("minus_rho_B1", lambda s: int(((s > 0) &
                                                         (B.loc[s.index, "minus_rho_B2"] > 0)).sum())),
                 min_n_patients=("n_patients", "min")).reset_index())
    den = pd.DataFrame([{"setting": "A_heldout_matched", "folds": 3, "families": 3, "ventricles": 2,
                         "patient_rows": int(sum(len(t) for t in tables)),
                         "rows_missing_outcome": int(sum(t.abs_ef_error.isna().sum() for t in tables)),
                         "rows_missing_any_score_or_baseline": int(sum(t[SCORES + BASELINES].isna().any(axis=1).sum()
                                                                       for t in tables))},
                        {"setting": "B_same_checkpoint", "folds": None, "families": 3, "ventricles": 2,
                         "patient_rows": len(ck), "rows_missing_outcome": int(ck.abs_ef_error.isna().sum()),
                         "rows_missing_any_score_or_baseline": int(ck[SCORES + BASELINES].isna().any(axis=1).sum())}])
    res = {"t51_denominators": den, "t51_A_heldout_folds": A, "t51_A_heldout_summary": Asum,
           "t51_B_same_checkpoint": B, "t51_B_same_checkpoint_summary": Bsum,
           "LOCAL_t51_A_fold_tables": pd.concat(tables, ignore_index=True)}
    for k, d in res.items():
        d.round(5).to_csv(out / f"{k}.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T51",
        "command": "python scripts/matched_baselines.py " + " ".join(sys.argv[1:]), "inference": "none (saved outputs)",
        "source_runs": {"T42_T45": t42.relative_to(ROOT).as_posix(), "T10": man42["source_runs"]["T10"]},
        "specification": {"file": SPEC, "committed_before_analysis": SPEC_COMMIT,
                          "sha256": hashlib.sha256((ROOT / SPEC).read_bytes()).hexdigest()},
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE},
        "caveat": "setting B: S1, S1_BF and B2 share the baseline prediction with the outcome",
        "publication": "aggregate files only; LOCAL_* stay local; exploratory, development data, no thresholds"},
        indent=1), encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
