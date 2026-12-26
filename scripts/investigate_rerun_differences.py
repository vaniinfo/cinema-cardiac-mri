"""Investigate voxels where the probability rerun differs from the previously cached model-grid masks.

Repeats inference on the affected frames (same checkpoint, same input) several times, with and
without mixed precision, and characterises the differing voxels. Inference only.

    "$PY" -I scripts/investigate_rerun_differences.py --v2 runs/<v2 folder>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import SimpleITK as sitk  # noqa: E402
import torch  # noqa: E402
from scipy import ndimage  # noqa: E402

from cinepipe.checkpoint import load_model_config, load_segmentation_model  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
from cinepipe.preprocess import native_to_model  # noqa: E402
from cinepipe.segment import segment_cine  # noqa: E402


def read_xyzt(path: Path) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(path))))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v2", required=True, type=Path)
    ap.add_argument("--repeats", type=int, default=5)
    args = ap.parse_args()
    v2 = args.v2 if args.v2.is_absolute() else ROOT / args.v2
    man = json.loads((v2 / "manifest.json").read_text())
    src = ROOT / man["source_run"]
    conv = man["conversion"]
    export = Path(conv["source"]).parts[2]
    native = Grid(tuple(conv["native_grid"]["origin"]), tuple(conv["native_grid"]["spacing"]), tuple(conv["native_grid"]["direction"]), tuple(conv["native_grid"]["size"]))
    arr = read_xyzt(ROOT / "data/processed" / export / man["case"] / f"S{man['series']}" / "sax_native.nii.gz").astype(np.float32)
    device = torch.device("cuda")
    report = {}
    for name, rec in man["models"].items():
        phases = rec["reproduces_previous_model_grid_mask"]["phases_with_differences"]
        if not phases:
            report[name] = {"differences": "none: the rerun reproduces the previous model-grid mask exactly"}
            continue
        cfg = load_model_config(ROOT / f"configs/seg_{name}.yaml")
        model = load_segmentation_model(cfg).model.to(device)
        amp = getattr(torch, cfg["inference"]["amp_dtype"])
        patch = tuple(int(v) for v in cfg["input"]["patch_size"])
        grid = Grid(tuple(rec["model_grid"]["origin"]), tuple(rec["model_grid"]["spacing"]), tuple(rec["model_grid"]["direction"]), tuple(rec["model_grid"]["size"]))
        flip = rec["z_flip_for_model"]
        old = read_xyzt(src / name / "mask_model_grid.nii.gz").astype(np.uint8)
        new = read_xyzt(v2 / name / "mask_model_grid.nii.gz").astype(np.uint8)
        probs = np.load(v2 / name / "probabilities_model_grid.npz")["probabilities"].astype(np.float32)
        report[name] = {}
        for t in phases:
            images = native_to_model(arr[..., [t]], native, grid, flip)
            runs_amp, runs_f32 = [], []
            for _ in range(args.repeats):
                lab, _ = segment_cine(model, images, cfg["view"], patch, device, amp)
                runs_amp.append((lab[:, :, ::-1, 0] if flip else lab[..., 0]).copy())
            # full precision reference: disable autocast by asking for float32
            for _ in range(2):
                lab, _ = segment_cine(model, images, cfg["view"], patch, torch.device("cuda"), torch.float32)
                runs_f32.append((lab[:, :, ::-1, 0] if flip else lab[..., 0]).copy())
            o, n = old[..., t], new[..., t]
            d = o != n
            # is every differing voxel on a label boundary of the previous mask?
            boundary = np.zeros(o.shape, bool)
            for z in range(o.shape[2]):
                boundary[:, :, z] = ndimage.maximum_filter(o[:, :, z], size=3) != ndimage.minimum_filter(o[:, :, z], size=3)
            top2 = np.sort(probs[..., t], axis=0)[-2:]
            margin = top2[1] - top2[0]
            vox_ml = float(np.prod(grid.spacing)) / 1000.0
            report[name][f"phase_{t}"] = {
                "voxels_differing_new_vs_previous": int(d.sum()),
                "slices_with_differences": [int(z) for z in np.flatnonzero(d.any(axis=(0, 1)))],
                "differing_voxels_on_a_label_boundary_of_previous_mask": int((d & boundary).sum()),
                "label_changes_previous_to_new": {f"{a}->{b}": int(((o == a) & (n == b)).sum()) for a in range(4) for b in range(4) if a != b and ((o == a) & (n == b)).any()},
                "volume_change_ml": {lab_name: round(float(((n == v).sum() - (o == v).sum()) * vox_ml), 3) for v, lab_name in ((1, "rv"), (2, "myo"), (3, "lv"))},
                "probability_margin_at_differing_voxels": {"median": float(np.median(margin[d])), "max": float(margin[d].max())},
                "probability_margin_all_labelled_voxels_median": float(np.median(margin[n > 0])),
                "repeat_runs_mixed_precision": {
                    "n": args.repeats,
                    "voxels_differing_vs_previous_mask": [int((r != o).sum()) for r in runs_amp],
                    "voxels_differing_vs_this_rerun": [int((r != n).sum()) for r in runs_amp],
                    "all_repeats_identical_to_each_other": bool(all(np.array_equal(runs_amp[0], r) for r in runs_amp[1:])),
                },
                "float32_reference": {
                    "voxels_differing_vs_previous_mask": [int((r != o).sum()) for r in runs_f32],
                    "voxels_differing_vs_this_rerun": [int((r != n).sum()) for r in runs_f32],
                },
            }
        del model
        torch.cuda.empty_cache()
    (v2 / "rerun_difference_investigation.json").write_text(json.dumps(report, indent=1, default=float))
    print(json.dumps(report, indent=1, default=float))


if __name__ == "__main__":
    main()
