"""Phase 1: run ONE fine-tuned CineMA SAX segmentation model on ONE public sample.

Usage (from the project root, Git Bash):
    source scripts/env.sh
    "$PY" scripts/run_phase1_sample.py

Outputs go to runs/<timestamp>_phase1_<model>/ . Research prototype; outputs are
not clinically validated, and a successful run is not evidence of accuracy.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import SimpleITK as sitk  # noqa: E402, N813
import torch  # noqa: E402
from scipy import ndimage  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.checkpoint import load_model_config, load_segmentation_model, sha256_file  # noqa: E402
from cinepipe.segment import segment_cine  # noqa: E402
from cinepipe.viz import write_contact_sheet, write_side_by_side_mp4  # noqa: E402

DEFAULT_SAMPLE = ROOT / "third_party/CineMA/cinema/examples/data/acdc/sax_t.nii.gz"


def git_commit(path: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()


def qc_frame(lab: np.ndarray) -> dict:
    """Simple plausibility indicators for one (x, y, z) label volume. Not an accuracy metric."""
    out: dict = {}
    for value, name in ((1, "rv"), (2, "myo"), (3, "lv")):
        mask = lab == value
        out[f"{name}_voxels"] = int(mask.sum())
        # connected components per slice (in-plane), summed over slices: ideally 1 per slice with label
        n_extra = 0
        for z in range(lab.shape[2]):
            n = ndimage.label(mask[:, :, z])[1]
            n_extra += max(n - 1, 0)
        out[f"{name}_extra_components"] = n_extra
        out[f"{name}_slices"] = [int(z) for z in range(lab.shape[2]) if mask[:, :, z].any()]
    # Fraction of pixels bordering the LV cavity (in-plane) that are background:
    # anatomically the LV blood pool is enclosed by myocardium, except at the base.
    lv = lab == 3
    ring = np.zeros_like(lv)
    for z in range(lab.shape[2]):
        ring[:, :, z] = ndimage.binary_dilation(lv[:, :, z]) & ~lv[:, :, z]
    n_ring = int(ring.sum())
    out["lv_border_background_fraction"] = float((lab[ring] == 0).sum() / n_ring) if n_ring else None
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/seg_acdc_sax_0.yaml")
    parser.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE)
    parser.add_argument("--fps", type=float, default=15.0, help="Illustrative playback rate (no timing in sample).")
    args = parser.parse_args()

    cfg = load_model_config(args.config)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = ROOT / "runs" / f"{stamp}_phase1_{cfg['name']}"
    run_dir.mkdir(parents=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(run_dir / "run.log", encoding="utf-8"), logging.StreamHandler()],
    )
    log = logging.getLogger("phase1")
    log.info(DISCLAIMER)
    log.info("Run directory: %s", run_dir.relative_to(ROOT))

    # ---- environment -------------------------------------------------------
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA not available; Phase 1 is meant to run on the GPU.")
    device = torch.device("cuda")
    a = torch.arange(6, dtype=torch.float32, device=device).reshape(2, 3)
    cuda_check = float((a @ a.T).sum().item())  # [[5,14],[14,50]] -> 83
    if cuda_check != 83.0:
        raise RuntimeError(f"CUDA tensor check failed: {cuda_check}")
    amp_name = cfg["inference"]["amp_dtype"]
    amp_dtype = getattr(torch, amp_name)
    if amp_dtype == torch.bfloat16 and not torch.cuda.is_bf16_supported():
        raise RuntimeError("bfloat16 autocast not supported on this GPU; change config explicitly.")
    env = {
        "os": platform.platform(),
        "python": platform.python_version(),
        "torch": torch.__version__,
        "torch_cuda": torch.version.cuda,
        "cudnn": torch.backends.cudnn.version(),
        "gpu": torch.cuda.get_device_name(0),
        "gpu_total_mib": torch.cuda.get_device_properties(0).total_memory / 2**20,
        "cuda_tensor_check": "passed (matmul on GPU == 83)",
        "cinema_commit": git_commit(ROOT / "third_party/CineMA"),
    }
    for k, v in env.items():
        log.info("env %s: %s", k, v)

    # ---- sample ------------------------------------------------------------
    sample = args.sample.resolve()
    image = sitk.ReadImage(str(sample))
    images = np.transpose(sitk.GetArrayFromImage(image))  # (x, y, z, t), as in upstream example
    spacing = image.GetSpacing()
    sample_info = {
        "path": str(sample.relative_to(ROOT)) if sample.is_relative_to(ROOT) else sample.name,
        "sha256": sha256_file(sample),
        "shape_xyzt": list(images.shape),
        "header_spacing": list(spacing),
        "dtype": str(images.dtype),
        "intensity_min_max": [float(images.min()), float(images.max())],
    }
    for k, v in sample_info.items():
        log.info("sample %s: %s", k, v)
    expected_spacing = [float(v) for v in cfg["input"]["spacing_mm"]]
    spacing_ok = bool(np.allclose(spacing[:3], expected_spacing, atol=1e-3))
    if not spacing_ok:
        raise RuntimeError(
            f"Sample spacing {spacing[:3]} != checkpoint spacing {expected_spacing}; resample first (Phase 2)."
        )

    # ---- model -------------------------------------------------------------
    t0 = time.perf_counter()
    loaded = load_segmentation_model(cfg)
    model = loaded.model.to(device)
    load_s = time.perf_counter() - t0
    n_params = sum(p.numel() for p in model.parameters())
    log.info("checkpoint file: %s", cfg["checkpoint"]["model_filename"])
    log.info("checkpoint revision: %s", cfg["checkpoint"]["revision"])
    log.info("checkpoint sha256 verified: %s", loaded.weights_sha256)
    log.info("labels (verified against upstream): %s", loaded.labels)
    log.info("model parameters: %.1f M; load time (incl. any download): %.1f s", n_params / 1e6, load_s)

    # ---- inference on every phase -------------------------------------------
    patch_size = tuple(int(v) for v in cfg["input"]["patch_size"])
    labels, stats = segment_cine(model, images, cfg["view"], patch_size, device, amp_dtype)
    stats["model_load_s"] = load_s
    stats["amp_dtype"] = amp_name
    for k, v in stats.items():
        log.info("perf %s: %s", k, v)

    # ---- save masks (same geometry header as the input) ----------------------
    mask_img = sitk.GetImageFromArray(np.transpose(labels), isVector=False)
    mask_img.CopyInformation(image)
    mask_path = run_dir / "sax_t_mask.nii.gz"
    sitk.WriteImage(mask_img, str(mask_path), useCompression=True)

    # ---- plausibility indicators -------------------------------------------
    # Preliminary volumes from the NIfTI header spacing only. The header geometry
    # of this pre-processed sample is not independently verified, so these are for
    # plausibility inspection, NOT research measurements (those are Phase 3).
    voxel_ml = float(np.prod(spacing[:3])) / 1000.0
    rows = []
    for t in range(labels.shape[-1]):
        q = qc_frame(labels[..., t])
        rows.append(
            {
                "phase_index": t,
                "rv_voxels": q["rv_voxels"],
                "myo_voxels": q["myo_voxels"],
                "lv_voxels": q["lv_voxels"],
                "rv_ml_prelim": q["rv_voxels"] * voxel_ml,
                "myo_ml_prelim": q["myo_voxels"] * voxel_ml,
                "lv_ml_prelim": q["lv_voxels"] * voxel_ml,
                "rv_extra_components": q["rv_extra_components"],
                "myo_extra_components": q["myo_extra_components"],
                "lv_extra_components": q["lv_extra_components"],
                "lv_border_background_fraction": q["lv_border_background_fraction"],
                "lv_slices": " ".join(map(str, q["lv_slices"])),
                "rv_slices": " ".join(map(str, q["rv_slices"])),
            }
        )
    with (run_dir / "per_phase_qc_prelim.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    lv = np.array([r["lv_ml_prelim"] for r in rows])
    rv = np.array([r["rv_ml_prelim"] for r in rows])
    prelim = {
        "note": "Plausibility indicators only; header spacing unverified; not research measurements.",
        "voxel_volume_ml_from_header": voxel_ml,
        "lv_max_phase": int(lv.argmax()),
        "lv_min_phase": int(lv.argmin()),
        "lv_max_ml": float(lv.max()),
        "lv_min_ml": float(lv.min()),
        "rv_max_phase": int(rv.argmax()),
        "rv_min_phase": int(rv.argmin()),
        "rv_max_ml": float(rv.max()),
        "rv_min_ml": float(rv.min()),
        "frames_with_empty_lv": [r["phase_index"] for r in rows if r["lv_voxels"] == 0],
        "frames_with_extra_components": [
            r["phase_index"]
            for r in rows
            if r["rv_extra_components"] + r["myo_extra_components"] + r["lv_extra_components"] > 0
        ],
        "max_lv_border_background_fraction": max(
            (r["lv_border_background_fraction"] or 0.0) for r in rows
        ),
        "top_slice_has_label_in_any_phase": bool((labels[:, :, -1] > 0).any()),
        "bottom_slice_has_label_in_any_phase": bool((labels[:, :, 0] > 0).any()),
    }
    for k, v in prelim.items():
        log.info("qc %s: %s", k, v)

    # ---- visual outputs ----------------------------------------------------
    video_path = run_dir / "sax_original_vs_overlay.mp4"
    write_side_by_side_mp4(images, labels, video_path, fps=args.fps)
    sheet_path = run_dir / "qc_contact_sheet_lvmax_lvmin.png"
    write_contact_sheet(images, labels, [prelim["lv_max_phase"], prelim["lv_min_phase"]], sheet_path)
    log.info("video: %s (playback %.1f fps is ILLUSTRATIVE; sample has no acquisition timing)", video_path.name, args.fps)

    manifest = {
        "disclaimer": DISCLAIMER,
        "created": datetime.now().isoformat(timespec="seconds"),
        "command": " ".join(["python", *sys.argv]),
        "environment": env,
        "model_config": cfg,
        "checkpoint_sha256_verified": loaded.weights_sha256,
        "upstream_checkpoint_config": loaded.upstream_config,
        "labels": loaded.labels,
        "sample": sample_info,
        "preprocessing": [
            "per-frame min-max intensity scaling to [0,1]",
            f"zero-pad at end of each axis to {list(patch_size)}; prediction cropped back to input size",
            "all cardiac phases segmented (upstream demo uses every 5th)",
        ],
        "performance": stats,
        "plausibility_prelim": prelim,
        "video": {"fps": args.fps, "timing": "illustrative", "layout": "left original, right overlay; tiles = slices in z order"},
        "outputs": sorted(p.name for p in run_dir.iterdir()) + ["manifest.json"],
    }
    with (run_dir / "manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    log.info("Done. Outputs in %s", run_dir.relative_to(ROOT))


if __name__ == "__main__":
    main()
