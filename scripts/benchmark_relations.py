"""T16-T18: descriptive relations on SAVED public-benchmark scores (original ACDC labels only). No inference, no training.

Input: a rescore run from scripts/rescore_benchmark.py (segmentation_metrics.csv, function_metrics.csv, manifest.json), i.e.
the ten public ACDC pilot patients x nine checkpoints (90 pairs) scored against the original labels. Output: a NEW folder
runs/<timestamp>_public_benchmark_<set>_relations_T16_T18/ with manifest.json. Patient is the unit; aggregate files may be
published, per-patient files stay local (marked LOCAL_ in their names).

  "$PY" -I scripts/benchmark_relations.py --run runs/<..._public_benchmark_pilot_rescore_original>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark import ANALYSIS_DEFINITIONS  # noqa: E402
from cinepipe.benchmark_relations import (  # noqa: E402
    checkpoint_table, ed_es_decomposition, ed_es_summary, ef_vs_poor_local_crosstab, metric_error_relations, patient_means,
    regional_cancellation, regional_cancellation_summary, seed_variability_vs_error,
)
from cinepipe.benchmark_summary import (  # noqa: E402
    account_pairs, checkpoint_flags, error_columns, family_patient_table, patient_flag_counts,
)

FAMS = ["ACDC", "M&Ms", "M&Ms-2"]
CODE = ("src/cinepipe/benchmark_relations.py", "src/cinepipe/benchmark_summary.py", "src/cinepipe/benchmark.py",
        "scripts/benchmark_relations.py")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True)
    a = ap.parse_args()
    src = a.run.resolve()
    man = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    seg = pd.read_csv(src / "segmentation_metrics.csv")
    fn = pd.read_csv(src / "function_metrics.csv")
    seg, fn = seg[seg.reference == "original"], fn[fn.reference == "original"]
    pids, models = man["cases"], list(man["checkpoints"])
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_public_benchmark_{man.get('set', 'pilot')}_relations_T16_T18"
    out.mkdir(parents=True)
    res: dict[str, pd.DataFrame] = {}

    acct = account_pairs(pids, models, set(zip(fn.model, fn.case)), None, seg)
    res["pair_accounting"] = acct
    flags = checkpoint_flags(fn, seg, "original")
    flag_cols = [c for c in flags.columns if c.startswith(("accurate_ef", "large_volume", "poor_local", "high_dice"))]
    res["patient_flag_counts_T12"] = patient_flag_counts(flags, flag_cols, pids, FAMS, pair_status=acct)
    old = src / "summary" / "patient_flag_counts.csv"
    if old.exists():  # T12 check: does the full-grid count change the earlier (observed-rows) counts on this run?
        o = pd.read_csv(old).set_index(["family", "ventricle", "flag"])[["n_patients", "positive", "negative", "indeterminate"]]
        n = res["patient_flag_counts_T12"].set_index(["family", "ventricle", "flag"])[o.columns]
        res["patient_flag_counts_T12_vs_previous"] = (n - o.reindex(n.index)).reset_index().rename(
            columns={c: f"change_{c}" for c in o.columns})

    # T16
    ct = checkpoint_table(fn, seg)
    mcols = [c for c in ct.columns if c.startswith(("dice_", "basal_min_slice_dice_", "hd95_mm_"))] + [
        "abs_ef_err", "abs_edv_err", "abs_esv_err"]
    pm = patient_means(ct, mcols)
    res["LOCAL_patient_metrics_errors"] = pm
    res["t16_metric_error_spearman"] = metric_error_relations(pm)
    res["t16_ef_vs_poor_basal_crosstab"] = ef_vs_poor_local_crosstab(flags, pids, FAMS)

    # T17
    rc = regional_cancellation(seg)
    res["t17_regional_cancellation_summary"] = regional_cancellation_summary(rc)
    dec = ed_es_decomposition(ct)
    res["LOCAL_ed_es_decomposition"] = dec
    res["t17_ed_es_summary"] = ed_es_summary(dec)

    # T18
    fe = error_columns(fn)
    fpt = family_patient_table(fe, [c for c in fe.columns if c.startswith("err_") and "model_grid" in c])
    res["LOCAL_family_patient_values"] = fpt
    res["t18_seed_variability_vs_error"] = seed_variability_vs_error(fpt)

    for k, df in res.items():
        df.round(4).to_csv(out / f"{k}.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "tasks": ["T12 check", "T16", "T17", "T18"],
        "command": "python scripts/benchmark_relations.py " + " ".join(sys.argv[1:]), "inference": "none (saved scores)",
        "training": "none", "source_run": src.relative_to(ROOT).as_posix(), "reference": "original ACDC labels only",
        "cases": pids, "checkpoints": models, "pairs_expected": len(pids) * len(models), "pairs_observed": int((acct.status == "observed").sum()),
        "analysis_definitions": ANALYSIS_DEFINITIONS, "unit": "patient (seed mean, or 2-of-3 observed votes for flags)",
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE},
        "publication": "aggregate files only; LOCAL_* files hold per-patient values and stay local"}, indent=1, default=str),
        encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
