"""Nine-checkpoint public benchmark + RV annotation-convention scoring (Phases E, F, H). Inference only; no training.

Protocol: docs/protocol_public_benchmark.md. Two case sets:
  pilot   the 10 ACDC test patients examined on 2026-11-29 (data/raw/acdc/selection.json): implementation verification only
  locked  the remaining 40 ACDC test patients: refused unless configs/public_benchmark_lock.json exists, is approved by the
          research lead, and matches the current protocol, cohort, code, checkpoints, references and analysis definitions
          (cinepipe.benchmark_lock; the lead creates the lock after approving the protocol)
Every prediction is scored against BOTH the original ACDC masks and the Zhao 2024 refined RV masks (identical predictions).
Model-space predictions (model grid) and native-space restorations (nearest neighbour, scan grid) are written to separate
folders. Patient is the unit: seeds, phases and slices are never counted as patients.

  "$PY" -I scripts/public_benchmark.py --set pilot --reproduce runs/20261129_080830_ACDC_public_reference_pilot
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import SimpleITK as sitk  # noqa: E402
import torch  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark import LV, MYO  # noqa: E402
from cinepipe.benchmark_lock import current_record, verify_lock, verify_optional  # noqa: E402
from cinepipe.benchmark_scoring import FAMILY, load_case as _load_case, score  # noqa: E402
from cinepipe.checkpoint import load_model_config, load_segmentation_model  # noqa: E402
from cinepipe.convert import Grid, write_4d  # noqa: E402,F401
from cinepipe.input_verification import InputVerificationError, prepare_inputs  # noqa: E402
from cinepipe.preprocess import label_centroid_lps, labels_model_to_native, model_grid, native_to_model  # noqa: E402
from cinepipe.segment import segment_cine  # noqa: E402

sitk.ProcessObject.SetGlobalWarningDisplay(False)
MODELS = [f"{d}_sax_{s}" for d in ("acdc", "mnms", "mnms2") for s in (0, 1, 2)]
PILOT_SRC = ROOT / "data/processed/acdc_pilot/source"
LOCKED_ZIPS = ROOT / "data/raw/acdc/testing_remaining"
PILOT_ZIPS = ROOT / "data/raw/acdc/testing_selected"
LOCKED_SRC = ROOT / "data/processed/acdc_locked/source"
REFINED = ROOT / "data/processed/acdc_refined_rv/labelsTs"
PROTOCOL = ROOT / "docs/protocol_public_benchmark.md"
LOCK = ROOT / "configs/public_benchmark_lock.json"
REFINED_SOURCE = "Zhao 2024 refined RV labels, gitlab.tudelft.nl/yidongzhao/rvot_seg @24ab91d5"
log = logging.getLogger("bench")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def case_list(which: str) -> tuple[list[str], Path, dict]:
    """Patients, source folder and input-verification record. Inputs are verified against the source archives (T14)."""
    sel = json.loads((ROOT / "data/raw/acdc/selection.json").read_text())["selected"]
    if which == "pilot":
        try:
            return sel, PILOT_SRC, prepare_inputs(sel, PILOT_ZIPS, PILOT_SRC)
        except InputVerificationError as e:
            raise SystemExit(f"pilot set refused: {e}")
    if not LOCK.exists():
        raise SystemExit("locked set refused: no configs/public_benchmark_lock.json (protocol not yet approved and locked)")
    lock = json.loads(LOCK.read_text())
    pids = [f"patient{i}" for i in range(101, 151) if f"patient{i}" not in sel]
    missing = [p for p in pids if not (LOCKED_ZIPS / f"{p}.zip").exists()]
    if missing:
        raise SystemExit(f"locked set refused: {len(missing)} of {len(pids)} cohort source files not downloaded")
    current = current_record(ROOT, pids, sel, LOCKED_ZIPS, MODELS, REFINED, REFINED_SOURCE)
    problems = verify_lock(lock, current) + verify_optional(lock, ROOT)   # T46: optional analyses only if enabled
    if problems:
        raise SystemExit("locked set refused (lock drift):\n  " + "\n  ".join(problems))
    # never trust an existing folder alone: verify it against the locked archive, or unpack afresh into a new folder
    try:
        rec = prepare_inputs(pids, LOCKED_ZIPS, LOCKED_SRC, lock["cohort"]["source_zip_sha256"])
    except InputVerificationError as e:
        raise SystemExit(f"locked set refused: {e}")
    return pids, LOCKED_SRC, rec


def infer(model, cfg, c, device) -> tuple[np.ndarray, np.ndarray, Grid]:
    """Exactly the pilot's two-pass procedure (scripts/public_reference_pilot.py)."""
    amp = getattr(torch, cfg["inference"]["amp_dtype"])
    spacing = tuple(float(v) for v in cfg["input"]["spacing_mm"])
    patch = tuple(int(v) for v in cfg["input"]["patch_size"])
    native, arr = c["native"], c["arr"]
    fov = native.index_to_physical([(native.size[0] - 1) / 2, (native.size[1] - 1) / 2, 0])
    g1 = model_grid(native, fov, spacing=spacing, size_xy=patch[:2], z_mode="resample")
    l1, _ = segment_cine(model, native_to_model(arr, native, g1, False), cfg["view"], patch, device, amp)
    centre = label_centroid_lps(np.isin(l1, (LV, MYO)).any(axis=-1).astype(np.uint8) * LV, g1, (LV,))
    if centre is None:
        return None, None, None
    g2 = model_grid(native, centre, spacing=spacing, size_xy=patch[:2], z_mode="resample")
    lab_m, _ = segment_cine(model, native_to_model(arr, native, g2, False), cfg["view"], patch, device, amp)
    return lab_m, labels_model_to_native(lab_m, native, g2, False), g2


def write_csv(path: Path, rows: list[dict]) -> None:
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=("pilot", "locked"), default="pilot")
    ap.add_argument("--models", nargs="+", default=MODELS)
    ap.add_argument("--reproduce", type=Path, help="earlier pilot run to compare seed-0 model-grid masks against")
    args = ap.parse_args()
    pids, src, input_record = case_list(args.set)
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_public_benchmark_{args.set}"
    out.mkdir(parents=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(out / "run.log", encoding="utf-8"), logging.StreamHandler()])
    logging.getLogger("httpx").setLevel(logging.WARNING)
    log.info(DISCLAIMER)
    log.info("set=%s cases=%s models=%s", args.set, pids, args.models)
    cases = {p: _load_case(p, src, REFINED) for p in pids}
    device = torch.device("cuda")
    seg, fn, rvb, fails, repro, ckpts, timing = [], [], [], [], [], {}, {}
    for name in args.models:
        cfg = load_model_config(ROOT / f"configs/seg_{name}.yaml")
        loaded = load_segmentation_model(cfg)
        model = loaded.model.to(device)
        ckpts[name] = {**cfg["checkpoint"], "sha256_verified_at_load": loaded.weights_sha256}
        for pid, c in cases.items():
            t0 = time.perf_counter()
            lab_m, lab_n, g2 = infer(model, cfg, c, device)
            if lab_m is None:
                fails.append({"model": name, "case": pid, "failure": "no LV/myocardium in pass 1"})
                log.error("[%s] %s failed", name, pid)
                continue
            for sub, arr, grid in (("predictions_model_space", lab_m, g2), ("predictions_native_nn", lab_n, c["native"])):
                (out / sub / name).mkdir(parents=True, exist_ok=True)
                write_4d(arr, grid, out / sub / name / f"{pid}.nii.gz", 1.0)
            s, f, r = score(name, c, lab_m, lab_n, g2)
            seg += s
            fn += f
            rvb += r
            timing[f"{name}|{pid}"] = round(time.perf_counter() - t0, 2)
            if args.reproduce and name.endswith("_0"):
                old_p = args.reproduce / "predictions" / name / f"{pid}_mask_model_grid.nii.gz"
                old = np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(old_p))))  # (x, y, z, t), as written by write_4d
                same_shape = old.shape == lab_m.shape
                repro.append({"model": name, "case": pid, "same_shape": same_shape,
                              "voxels_differing": int((old != lab_m).sum()) if same_shape else None,
                              "voxels_total": int(lab_m.size), "frames_differing": int(((old != lab_m).reshape(-1, lab_m.shape[-1]).any(0)).sum()) if same_shape else None})
            log.info("[%s] %s %.1f s", name, pid, time.perf_counter() - t0)
        del model
        torch.cuda.empty_cache()
    for fname, rows in (("segmentation_metrics.csv", seg), ("function_metrics.csv", fn), ("rv_basal_convention.csv", rvb),
                        ("failures.csv", fails), ("reproduction_seed0.csv", repro)):
        if rows:
            write_csv(out / fname, rows)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "set": args.set, "cases": pids, "input_verification": input_record,
        "command": "python scripts/public_benchmark.py " + " ".join(sys.argv[1:]), "training": "none (inference only)",
        "protocol": {"path": PROTOCOL.relative_to(ROOT).as_posix(), "sha256": sha(PROTOCOL) if PROTOCOL.exists() else None},
        "checkpoints": ckpts, "references": {"original": "ACDC expert masks (Bernard 2018, CC BY-NC-SA 4.0)",
                                             "refined_rv": "Zhao 2024 refined RV labels, gitlab.tudelft.nl/yidongzhao/rvot_seg @24ab91d5"},
        "pipeline": "two-pass inference identical to scripts/public_reference_pilot.py; volumes on the model grid (primary) and on the "
                    "scan grid after nearest-neighbour restoration (secondary); Dice/ASSD/HD95 on the scan grid",
        "timing_s": timing}, indent=1), encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
