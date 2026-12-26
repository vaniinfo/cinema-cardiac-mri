"""Rerun inference for a finished case run and cache per-class probabilities (no training).

Uses the same checkpoints (sha256 verified), the same preprocessing functions and the model
grids RECORDED by the original run, so the only new thing is that softmax probabilities are
kept. Then restores them to the scan grid by interpolation in physical space.
Writes a NEW versioned run folder; the original run is only read.
Research prototype - not clinically validated.

    "$PY" -I scripts/rerun_with_probabilities.py --run runs/<case run folder>
"""

from __future__ import annotations

import argparse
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
from cinepipe.checkpoint import load_model_config, load_segmentation_model  # noqa: E402
from cinepipe.convert import Grid, write_4d  # noqa: E402
from cinepipe.measure import NAMES, dice  # noqa: E402
from cinepipe.preprocess import (  # noqa: E402
    labels_model_to_native,
    native_to_model,
    probabilities_model_to_native,
    restoration_provenance,
    slab_overhang_mm,
)
from cinepipe.segment import segment_cine  # noqa: E402

log = logging.getLogger("rerun_probs")
CLASS_NAMES = ["background", "rv_cavity", "lv_myocardium", "lv_cavity"]


def read_xyzt(path: Path) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(path))))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path)
    args = ap.parse_args()
    src = args.run if args.run.is_absolute() else ROOT / args.run
    manifest = json.loads((src / "manifest.json").read_text())
    case, series, conv = manifest["case"], manifest["series"], manifest["conversion"]
    export = Path(conv["source"]).parts[2]
    native = Grid(tuple(conv["native_grid"]["origin"]), tuple(conv["native_grid"]["spacing"]), tuple(conv["native_grid"]["direction"]), tuple(conv["native_grid"]["size"]))
    dt_ms = float(manifest["timing"]["median_dt_ms"])
    arr = read_xyzt(ROOT / "data/processed" / export / case / f"S{series}" / "sax_native.nii.gz").astype(np.float32)
    if arr.shape[:3] != tuple(native.size):
        raise SystemExit("native image does not match the recorded native grid")

    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_{case}_S{series}_v2_prob_restore"
    out.mkdir(parents=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(out / "run.log", encoding="utf-8"), logging.StreamHandler()])  # fmt: skip
    logging.getLogger("httpx").setLevel(logging.WARNING)
    log.info(DISCLAIMER)
    log.info("inference only (no training); source run %s", src.relative_to(ROOT).as_posix())
    device = torch.device("cuda")
    results = {}
    for name, rec in manifest["models"].items():
        cfg = load_model_config(ROOT / f"configs/seg_{name}.yaml")
        if cfg["checkpoint"]["sha256"] != rec["checkpoint"]["sha256"] or cfg["checkpoint"]["revision"] != rec["checkpoint"]["revision"]:
            raise SystemExit(f"{name}: config checkpoint differs from the one recorded by the original run; refusing to continue")
        loaded = load_segmentation_model(cfg)  # aborts on sha256 mismatch
        model = loaded.model.to(device)
        amp = getattr(torch, cfg["inference"]["amp_dtype"])
        patch = tuple(int(v) for v in cfg["input"]["patch_size"])
        summary = json.loads((src / name / "summary.json").read_text())
        mg = summary["preprocessing"]["model_grid"]
        flip_z = bool(summary["preprocessing"]["z_flip_for_model"])
        grid = Grid(tuple(mg["origin"]), tuple(mg["spacing"]), tuple(mg["direction"]), tuple(mg["size"]))

        t0 = time.perf_counter()
        images = native_to_model(arr, native, grid, flip_z)  # same function and grid as the original run
        labels_mo, stats, probs_mo = segment_cine(model, images, cfg["view"], patch, device, amp, return_probabilities=True)
        labels = labels_mo[:, :, ::-1] if flip_z else labels_mo  # model order -> grid order
        probs = np.ascontiguousarray(probs_mo[:, :, :, ::-1] if flip_z else probs_mo)
        if probs.shape[0] != len(CLASS_NAMES):
            raise SystemExit(f"{name}: {probs.shape[0]} classes, expected {len(CLASS_NAMES)}")

        # ---- probabilities valid on the model grid? argmax equal to the logits' argmax? ------
        p32 = probs.astype(np.float32)
        sum_dev = float(np.abs(p32.sum(axis=0) - 1.0).max())
        argmax_p = p32.argmax(axis=0).astype(np.uint8)
        n_vox = int(labels.size)
        diff_cache_vs_logits = int((argmax_p != labels).sum())

        # ---- does the rerun reproduce the previously cached model-grid masks? -----------------
        old = read_xyzt(src / name / "mask_model_grid.nii.gz").astype(np.uint8)
        differs = old != labels
        n_diff = int(differs.sum())
        repro = {"voxels_total": n_vox, "voxels_differing": n_diff, "fraction_differing": n_diff / n_vox,
                 "phases_with_differences": [int(t) for t in np.flatnonzero(differs.any(axis=(0, 1, 2)))],
                 "dice_new_vs_previous": {NAMES[v]: dice(labels == v, old == v) for v in NAMES}}  # fmt: skip
        if n_diff:
            top2 = np.sort(p32, axis=0)[-2:]
            margin = (top2[1] - top2[0])[differs]
            repro["probability_margin_at_differing_voxels"] = {"median": float(np.median(margin)), "max": float(margin.max()),
                                                               "fraction_below_0.05": float((margin < 0.05).mean())}  # fmt: skip
            repro["differing_voxels_on_label_boundaries"] = None
        log.info("[%s] rerun vs previous model-grid mask: %d of %d voxels differ", name, n_diff, n_vox)

        # ---- restore to the scan grid ---------------------------------------------------------
        restored = np.zeros((*native.size, probs.shape[-1]), np.uint8)
        max_prob = np.zeros((*native.size, probs.shape[-1]), np.float16)
        valid = {"min": 0.0, "max": 0.0, "max_abs_sum_minus_one": 0.0, "out_of_field_fraction": None, "out_of_field_all_background": True, "argmax_ties": 0}
        for t in range(probs.shape[-1]):
            pr, rep = probabilities_model_to_native(probs[..., t], native, grid)
            valid["min"], valid["max"] = min(valid["min"], rep["min"]) if t else rep["min"], max(valid["max"], rep["max"])
            valid["max_abs_sum_minus_one"] = max(valid["max_abs_sum_minus_one"], rep["max_abs_sum_minus_one"])
            valid["out_of_field_fraction"] = rep["out_of_field_fraction"]
            valid["out_of_field_all_background"] &= rep["out_of_field_all_background"]
            srt = np.sort(pr, axis=0)
            valid["argmax_ties"] += int((srt[-1] == srt[-2]).sum())
            restored[..., t] = pr.argmax(axis=0)  # ties (if any) go to the lower class index
            max_prob[..., t] = srt[-1]
        nn = labels_model_to_native(labels_mo, native, grid, flip_z)
        nn_prev = read_xyzt(src / name / "mask_native.nii.gz").astype(np.uint8)

        mdir = out / name
        mdir.mkdir()
        np.savez_compressed(mdir / "probabilities_model_grid.npz", probabilities=probs, class_names=np.array(CLASS_NAMES))
        write_4d(labels, grid, mdir / "mask_model_grid.nii.gz", dt_ms)
        write_4d(restored, native, mdir / "mask_scan_grid_prob_restored.nii.gz", dt_ms)
        write_4d(nn, native, mdir / "mask_scan_grid_nn_restored.nii.gz", dt_ms)
        write_4d(max_prob.astype(np.float32), native, mdir / "max_probability_scan_grid.nii.gz", dt_ms)
        lo, hi = slab_overhang_mm(native, grid)
        results[name] = {
            "checkpoint": {**cfg["checkpoint"], "sha256_verified_at_load": loaded.weights_sha256},
            "output_activation": "softmax over the class axis of the network logits (4 classes incl. background); logits computed under "
                                 f"torch.autocast({cfg['inference']['amp_dtype']}), softmax in float32, cached as float16",
            "labels_rule": "argmax of the logits on the model grid (as in the original run)",
            "class_order": CLASS_NAMES,
            "model_grid": mg, "z_flip_for_model": flip_z, "native_grid": conv["native_grid"],
            "forward_transform": summary["preprocessing"]["steps"][:3],
            "probabilities_file": {"name": "probabilities_model_grid.npz", "array": "probabilities", "shape_class_x_y_z_t": list(probs.shape),
                                   "dtype": "float16", "slice_order": "model-grid order (ascending along the scan normal), not flipped"},
            "model_grid_probabilities": {"max_abs_sum_minus_one": sum_dev, "argmax_of_cached_probabilities_differs_from_logit_argmax_voxels": diff_cache_vs_logits},
            "reproduces_previous_model_grid_mask": repro,
            "restoration": {
                "method": "per class: trilinear interpolation in physical (LPS) coordinates from the model grid to the scan grid; "
                          "out-of-field points set to background = 1; labels = argmax on the scan grid",
                "validity": valid,
                "slab_overhang_low_high_mm": [round(lo, 3), round(hi, 3)],
                "provenance_nearest_model_slice": restoration_provenance(native, grid),
                "nn_restored_equals_previous_mask_native": bool(np.array_equal(nn, nn_prev)),
            },
            "performance": {**stats, "total_s_including_preprocessing": time.perf_counter() - t0},
        }  # fmt: skip
        log.info("[%s] probabilities sum-to-one max deviation %.2e (model grid), %.2e (scan grid); ties %d",
                 name, sum_dev, valid["max_abs_sum_minus_one"], valid["argmax_ties"])  # fmt: skip
        del model
        torch.cuda.empty_cache()

    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "version": "v2 (probability restoration)",
        "command": "python scripts/rerun_with_probabilities.py --run " + src.relative_to(ROOT).as_posix(),
        "case": case, "series": series, "source_run": src.relative_to(ROOT).as_posix(), "training": "none (inference only)",
        "conversion": conv, "timing": manifest["timing"], "models": results,
        "environment": {"torch": torch.__version__, "gpu": torch.cuda.get_device_name(0)},
        "note": "Scan-grid masks are interpolated predictions from a 10 mm model grid. They do not recover anatomy at the scan's "
                "slice resolution and have not been validated against expert contours.",
    }, indent=1, default=float))  # fmt: skip
    print(out.relative_to(ROOT).as_posix())
    for name, r in results.items():
        print(name, json.dumps({"repro": r["reproduces_previous_model_grid_mask"], "model_grid_probs": r["model_grid_probabilities"],
                                "validity": r["restoration"]["validity"], "nn_equal_prev": r["restoration"]["nn_restored_equals_previous_mask_native"]}, default=float))  # fmt: skip


if __name__ == "__main__":
    main()
