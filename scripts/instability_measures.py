"""T36: build reference-independent instability measures from SAVED T10 predictions (docs/instability_measures_spec_T36.md).

No inference. No expert reference enters any measure: primary measures use per-frame volumes of the predicted masks with ED/ES
chosen from the predicted LV volume curve; secondary measures (S1r, S6) use the dataset ED/ES frame numbers, labelled as such.
Output: a NEW folder runs/<timestamp>_instability_measures_T36/. LOCAL_* files hold per-patient values and stay local.

  "$PY" -I scripts/instability_measures.py --t10 runs/<..._geometry_pilot_T10> [--noise-floor-ef 0.27]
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
import SimpleITK as sitk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark_scoring import read_prediction  # noqa: E402
from cinepipe.input_verification import prepare_inputs  # noqa: E402
from cinepipe.instability import (  # noqa: E402
    INTERP, SHIFTS, auto_phase_function, checkpoint_measures, family_range, frame_volumes_ml, measure_inputs, seed_mean,
    seed_sd,
)

FAMS = ["ACDC", "M&Ms", "M&Ms-2"]
PILOT_SRC = ROOT / "data/processed/acdc_pilot/source"
PILOT_ZIPS = ROOT / "data/raw/acdc/testing_selected"
CONDITIONS = ("baseline", *SHIFTS, INTERP)
SPEC = "docs/instability_measures_spec_T36.md"
CODE = ("scripts/instability_measures.py", "src/cinepipe/instability.py", "src/cinepipe/benchmark_scoring.py", SPEC)
CK_MEASURES = ["S1_crop_ef", "S2_crop_edv", "S3_interp_ef"]


def family_seed(model: str) -> tuple[str, int]:
    prefix, seed = model.rsplit("_sax_", 1)
    return {"acdc": "ACDC", "mnms": "M&Ms", "mnms2": "M&Ms-2"}[prefix], int(seed)


def crop_mask_instability(agr: pd.DataFrame) -> pd.DataFrame:
    """S6 (secondary, dataset frames): 1 - min over the four shifts and ED/ES of model-vs-model Dice for the cavity.
    Uses only Dice between two predictions (saved T10 agreement file); undefined unless all four shifts are present."""
    cols = [c for c in agr.columns if c.startswith("dice_vs_baseline_")]
    assert all("vs_baseline" in c for c in cols)
    rows = []
    for (m, c), g in agr[agr.condition.isin(SHIFTS)].groupby(["model", "case"]):
        fam, seed = family_seed(m)
        for ven, st in (("LV", "lv_cavity"), ("RV", "rv_cavity")):
            vals = g[[f"dice_vs_baseline_{st}_ED", f"dice_vs_baseline_{st}_ES"]].to_numpy(float)
            ok = len(g) == len(SHIFTS) and np.isfinite(vals).all()
            rows.append({"model": m, "family": fam, "seed": seed, "case": c, "ventricle": ven,
                         "S6_crop_mask": float(1 - vals.min()) if ok else None})
    return pd.DataFrame(rows)


def distribution(pm: pd.DataFrame, cols: list[str], noise: dict) -> pd.DataFrame:
    rows = []
    for (fam, ven), g in pm.groupby(["family", "ventricle"], sort=False):
        for c in cols:
            s = pd.to_numeric(g[c], errors="coerce")
            d = s.dropna()
            rows.append({"family": fam, "ventricle": ven, "measure": c, "n_patients": len(s), "n_defined": len(d),
                         "median": d.median(), "q1": d.quantile(0.25), "q3": d.quantile(0.75), "max": d.max(),
                         "noise_floor": noise.get(c), "n_below_noise_floor": int((d < noise[c]).sum()) if c in noise else None})
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--t10", type=Path, required=True)
    ap.add_argument("--noise-floor-ef", type=float, default=0.27)
    a = ap.parse_args()
    t10 = a.t10.resolve()
    man10 = json.loads((t10 / "manifest.json").read_text(encoding="utf-8"))
    pids, models = man10["cases"], list(man10["checkpoints"])
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_instability_measures_T36"
    out.mkdir(parents=True)
    input_record = prepare_inputs(pids, PILOT_ZIPS, PILOT_SRC)

    # primary: automatic phases from the predicted masks
    rows, missing, h = [], [], hashlib.sha256()
    for cond in CONDITIONS:
        for m in models:
            fam, seed = family_seed(m)
            for p in pids:
                f = t10 / "predictions_model_space" / cond / m / f"{p}.nii.gz"
                if not f.exists():
                    missing.append({"condition": cond, "model": m, "case": p})
                    continue
                h.update(f.read_bytes())
                lab, spacing = read_prediction(f)
                lv, rv = frame_volumes_ml(lab, float(np.prod(spacing)) / 1000.0)
                rows.append({"model": m, "family": fam, "seed": seed, "case": p, "condition": cond, **auto_phase_function(lv, rv)})
    auto = measure_inputs(pd.DataFrame(rows))
    ck = checkpoint_measures(auto)

    # secondary S1r: dataset ED/ES frames, model-grid values saved by T10 (reference columns dropped before use)
    fn = pd.read_csv(t10 / "function_metrics.csv")
    fn = fn[fn.reference == "original"] if "reference" in fn else fn
    ds = fn.rename(columns={f"{v}_{q}_model_grid": f"{v}_{q}" for v in ("lv", "rv") for q in ("ef",)} |
                   {f"{v}_{q}_model_grid_ml": f"{v}_{q}" for v in ("lv", "rv") for q in ("edv", "esv")})
    ds = measure_inputs(ds[ds.condition.isin(CONDITIONS)])
    ck_r = checkpoint_measures(ds).rename(columns={"S1_crop_ef": "S1r_crop_ef_dataset_frames"})
    ck = ck.merge(ck_r[["model", "case", "ventricle", "S1r_crop_ef_dataset_frames"]], on=["model", "case", "ventricle"], how="left")
    s6 = crop_mask_instability(pd.read_csv(t10 / "agreement_with_baseline.csv"))
    ck = ck.merge(s6[["model", "case", "ventricle", "S6_crop_mask"]], on=["model", "case", "ventricle"], how="left")

    cols = CK_MEASURES + ["S6_crop_mask", "S1r_crop_ef_dataset_frames"]
    pm = seed_mean(ck, cols).merge(seed_sd(ck), on=["family", "case", "ventricle"], how="left")
    s5 = family_range(ck, FAMS)
    noise = {"S1_crop_ef": a.noise_floor_ef, "S3_interp_ef": a.noise_floor_ef, "S1r_crop_ef_dataset_frames": a.noise_floor_ef,
             "S4_seed_sd_ef": a.noise_floor_ef}
    dist = distribution(pm, cols + ["S4_seed_sd_ef"], noise)
    s5d = s5.assign(family="all families").pipe(distribution, ["S5_family_range_ef"], {"S5_family_range_ef": a.noise_floor_ef})
    phase = ck.groupby(["family", "ventricle"]).agg(pairs=("model", "size"),
                                                    pairs_with_any_phase_change=("shifts_with_phase_change", lambda s: int((s > 0).sum())),
                                                    shift_conditions_with_phase_change=("shifts_with_phase_change", "sum")).reset_index()
    res = {"t36_measure_distribution": pd.concat([dist, s5d], ignore_index=True), "t36_auto_phase_changes": phase,
           "LOCAL_t36_auto_phase_function": auto, "LOCAL_t36_checkpoint_measures": ck, "LOCAL_t36_patient_measures": pm,
           "LOCAL_t36_family_range": s5}
    for k, df in res.items():
        df.round(5).to_csv(out / f"{k}.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T36",
        "command": "python scripts/instability_measures.py " + " ".join(sys.argv[1:]), "inference": "none (saved T10 predictions)",
        "training": "none", "source_run": t10.relative_to(ROOT).as_posix(), "cases": pids, "checkpoints": models,
        "conditions": CONDITIONS, "prediction_files_read": len(rows), "prediction_files_missing": missing,
        "prediction_files_sha256_combined": h.hexdigest(), "input_verification": input_record,
        "expert_reference_used": "none in any measure; S1r and S6 use dataset ED/ES frame numbers (secondary)",
        "noise_floor_ef_points": a.noise_floor_ef, "specification": {"file": SPEC, "sha256": hashlib.sha256((ROOT / SPEC).read_bytes()).hexdigest()},
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE},
        "publication": "aggregate files only; LOCAL_* files hold per-patient values and stay local"}, indent=1, default=str),
        encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
