"""Re-score an existing public_benchmark run from its SAVED predictions (task T09). No inference, no model loaded.

Original ACDC labels only (the refined RV labels are not read). Writes a NEW run folder; the source run is not modified.
  1. Accounts for every expected patient x checkpoint pair (prediction files present / missing / unreadable).
  2. Re-scores with the current definitions (cinepipe.benchmark_scoring): mutually exclusive cancellation regions (T03) and the
     minimum basal per-slice Dice (T04).
  3. Checks reproduction: every metric that the source run already had is compared value by value; differences are listed.
  4. Writes corrected summaries (scripts/summarise_benchmark.summarise; T01, T02) and an old-vs-corrected comparison.

  "$PY" -I scripts/rescore_benchmark.py --run runs/<..._public_benchmark_pilot>
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark import ANALYSIS_DEFINITIONS  # noqa: E402
from cinepipe.benchmark_scoring import load_case, read_prediction, score  # noqa: E402
from cinepipe.input_verification import prepare_inputs  # noqa: E402
from cinepipe.benchmark_summary import error_columns, majority_vote  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
import SimpleITK as sitk  # noqa: E402

sitk.ProcessObject.SetGlobalWarningDisplay(False)

_spec = importlib.util.spec_from_file_location("summarise_benchmark", ROOT / "scripts" / "summarise_benchmark.py")
_sb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sb)

PILOT_SRC = ROOT / "data/processed/acdc_pilot/source"
PILOT_ZIPS = ROOT / "data/raw/acdc/testing_selected"
CODE = ("src/cinepipe/benchmark.py", "src/cinepipe/benchmark_scoring.py", "src/cinepipe/benchmark_summary.py",
        "scripts/summarise_benchmark.py", "scripts/rescore_benchmark.py")
KEYS_SEG = ["model", "case", "phase", "structure"]
KEYS_FN = ["model", "case"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def compare(old: pd.DataFrame, new: pd.DataFrame, keys: list[str], tol: float = 1e-9) -> pd.DataFrame:
    """Per shared column: rows compared, rows differing beyond tol, max abs difference (numeric) or mismatches (text)."""
    m = old.merge(new, on=keys, suffixes=("_old", "_new"), how="outer", indicator=True)
    rows = [{"column": "_rows", "compared": len(m), "differing": int((m["_merge"] != "both").sum()), "max_abs_diff": None}]
    m = m[m["_merge"] == "both"]
    for c in [c for c in old.columns if c in new.columns and c not in keys]:
        a, b = m[f"{c}_old"], m[f"{c}_new"]
        an, bn = pd.to_numeric(a, errors="coerce"), pd.to_numeric(b, errors="coerce")
        numeric = a.dtype != bool and b.dtype != bool and an.notna().sum() == a.notna().sum() and a.notna().any()
        if numeric:
            both_nan = an.isna() & bn.isna()
            d = (an - bn).abs()
            diff = (~both_nan) & ((d > tol) | (an.isna() != bn.isna()))
            rows.append({"column": c, "compared": len(m), "differing": int(diff.sum()), "max_abs_diff": float(d.max(skipna=True))})
        else:
            diff = a.astype(str).str.lower() != b.astype(str).str.lower()
            rows.append({"column": c, "compared": len(m), "differing": int(diff.sum()), "max_abs_diff": None})
    return pd.DataFrame(rows)


def old_method_family_abs(fn: pd.DataFrame, outcomes: list[str]) -> pd.DataFrame:
    """v0.1 summariser: per patient |mean over seeds of signed error|, then mean over patients."""
    pp = fn.groupby(["reference", "family", "case"])[outcomes].mean().abs()
    return pp.groupby(["reference", "family"]).mean().stack().rename("v01_mean_abs").reset_index().rename(
        columns={"level_2": "outcome"})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True, help="existing public_benchmark run with saved predictions")
    a = ap.parse_args()
    src = a.run.resolve()
    man = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    pids, models = man["cases"], list(man["checkpoints"])
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_public_benchmark_{man['set']}_rescore_original"
    out.mkdir(parents=True)

    (out / "input_verification.json").write_text(json.dumps(prepare_inputs(pids, PILOT_ZIPS, PILOT_SRC), indent=1), encoding="utf-8")  # T14
    cases = {p: load_case(p, PILOT_SRC, None) for p in pids}
    seg, fn, acct = [], [], []
    for name in models:
        for pid in pids:
            pm_p = src / "predictions_model_space" / name / f"{pid}.nii.gz"
            pn_p = src / "predictions_native_nn" / name / f"{pid}.nii.gz"
            if not (pm_p.exists() and pn_p.exists()):
                acct.append({"model": name, "case": pid, "status": "missing prediction file"})
                continue
            try:
                lab_m, sp_m = read_prediction(pm_p)
                lab_n, _ = read_prediction(pn_p)
            except Exception as e:  # noqa: BLE001
                acct.append({"model": name, "case": pid, "status": f"unreadable ({type(e).__name__})"})
                continue
            if lab_n.shape != cases[pid]["arr"].shape:
                acct.append({"model": name, "case": pid, "status": "native prediction shape mismatch"})
                continue
            g2 = Grid((0.0, 0.0, 0.0), sp_m, (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), tuple(int(v) for v in lab_m.shape[:3]))
            s, f, _ = score(name, cases[pid], lab_m, lab_n, g2, refsets=("original",))
            seg += s
            fn += f
            acct.append({"model": name, "case": pid, "status": "scored"})
    seg, fn, acct = pd.DataFrame(seg), pd.DataFrame(fn), pd.DataFrame(acct)
    seg.to_csv(out / "segmentation_metrics.csv", index=False)
    fn.to_csv(out / "function_metrics.csv", index=False)
    acct.to_csv(out / "prediction_file_accounting.csv", index=False)

    # reproduction against the source run (original reference rows only)
    old_seg = pd.read_csv(src / "segmentation_metrics.csv")
    old_fn = pd.read_csv(src / "function_metrics.csv")
    old_seg, old_fn = old_seg[old_seg.reference == "original"], old_fn[old_fn.reference == "original"]
    rep = pd.concat([compare(old_seg, seg, KEYS_SEG).assign(table="segmentation_metrics"),
                     compare(old_fn, fn, KEYS_FN).assign(table="function_metrics")], ignore_index=True)
    rep.to_csv(out / "reproduction_vs_source_run.csv", index=False)

    fails_p = src / "failures.csv"
    res = _sb.summarise(seg, fn, None, pd.read_csv(fails_p) if fails_p.exists() else None, pids, models, out / "summary")

    # old (v0.1) vs corrected family absolute error, same patients and outcomes
    fne = error_columns(fn)
    errs = [c for c in fne.columns if c.startswith("err_")]
    old = old_method_family_abs(fne, errs)
    new = res["per_family_summary"][["reference", "family", "outcome", "n_patients_used", "abs_error_mean",
                                      "abs_error_of_mean_prediction_mean", "signed_bias_mean", "seed_sd_median",
                                      "cancellation_across_seeds_mean"]]
    cmp_ = old.merge(new, on=["reference", "family", "outcome"])
    cmp_["corrected_minus_v01"] = cmp_["abs_error_mean"] - cmp_["v01_mean_abs"]
    cmp_.round(4).to_csv(out / "family_abs_error_v01_vs_corrected.csv", index=False)
    # check the v0.1 re-derivation against the source run's own v0.1 summary, where it exists
    v01_file = src / "summary" / "per_family_summary.csv"
    if v01_file.exists():
        v01 = pd.read_csv(v01_file)
        v01 = v01[(v01.reference == "original") & v01.family.isin(["ACDC", "M&Ms", "M&Ms-2"])][["family", "outcome", "mean_abs"]]
        chk = cmp_[cmp_.reference == "original"].merge(v01, on=["family", "outcome"])
        chk["v01_rederived_minus_source"] = chk["v01_mean_abs"] - chk["mean_abs"]
        chk[["family", "outcome", "v01_mean_abs", "mean_abs", "v01_rederived_minus_source"]].round(4).to_csv(
            out / "v01_rederivation_check.csv", index=False)

    # old (v0.1) vs corrected patient-flag rule on the same votes
    fl = res["checkpoint_flags"]
    rows = []
    for (fam, ven), g in fl.groupby(["family", "ventricle"]):
        for f in ("accurate_ef", "large_volume_error", "high_dice"):
            v01 = new_rule = 0
            for _, gc in g.groupby("case"):
                votes = gc[f].tolist()
                obs = [bool(x) for x in votes if x is not None and x == x]
                v01 += bool(obs) and (sum(obs) / len(obs)) >= 2 / 3
                new_rule += majority_vote(votes) is True
            rows.append({"family": fam, "ventricle": ven, "flag": f, "positive_v01_rule": v01, "positive_corrected_rule": new_rule})
    pd.DataFrame(rows).to_csv(out / "flag_rule_v01_vs_corrected.csv", index=False)

    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T09",
        "command": "python scripts/rescore_benchmark.py " + " ".join(sys.argv[1:]), "inference": "none (saved predictions)",
        "training": "none", "source_run": src.relative_to(ROOT).as_posix(), "cases": pids, "checkpoints": models,
        "references": {"original": "ACDC expert masks"}, "refined_labels": "not read",
        "pairs_expected": len(pids) * len(models), "pairs_scored": int((acct.status == "scored").sum()) if len(acct) else 0,
        "code_sha256": {c: sha(ROOT / c) for c in CODE}, "analysis_definitions": ANALYSIS_DEFINITIONS}, indent=1),
        encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())
    print(rep[rep.differing > 0].to_string(index=False) if (rep.differing > 0).any() else "reproduction: no differences")


if __name__ == "__main__":
    main()
