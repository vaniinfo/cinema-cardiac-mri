# Setup notes and Phase 1 methodology

Research prototype; outputs are not clinically validated.

## Machine (inspected 2026-11-18)

| Item | Value |
|---|---|
| OS | Windows 11 Pro 10.0.26300 |
| GPU | NVIDIA GeForce RTX 3090, 24 GB, driver 610.88 (not changed) |
| RAM | 125.6 GB |
| Python | 3.11.8 and 3.12 installed system-wide; project uses its own `.venv` (3.11.8) |
| Tools | uv 0.13.7, git 2.44; no Conda; no system ffmpeg |
| Disk | D: 6.6 TB free (project lives here); C: 45 GB free, so caches are kept off C: |

## Why these versions

- Upstream `pyproject.toml` pins its dependencies exactly and targets Python 3.11.
- PyTorch is not pinned in `pyproject.toml`; upstream `uv.lock` resolves torch 2.11.0 /
  torchvision 0.26.0, so those versions were installed as CUDA 12.8 wheels from
  `https://download.pytorch.org/whl/cu128` (CUDA runtime is bundled in the wheel).
- `huggingface-hub`, `omegaconf`, `imageio`, `pillow`, `tqdm` are imported by upstream code
  but not declared; installed at the `uv.lock` versions (`configs/requirements-extra.txt`).
- `envs/requirements.txt` upstream is older than `pyproject.toml` (monai 1.4.0 vs 1.5.2);
  `pyproject.toml` / `uv.lock` were followed.

## Differences between upstream README and repository

- README commands use `examples/inference/...`; the files are under `cinema/examples/inference/`.
- `cinema/examples/inference/segmentation_sax.py` loops over 3 datasets x 3 seeds, segments
  every 5th frame (`t_step = 5`), and computes volume as `voxels * 10 / 1000` (assumes
  1 x 1 x 10 mm) with EF from max/min of that curve. None of this is used for measurements here.

## What Phase 1 runs

`scripts/run_phase1_sample.py`:

1. GPU check (small matmul on CUDA).
2. Reads the sample NIfTI as (x, y, z, t); aborts unless header spacing equals the
   checkpoint's 1 x 1 x 10 mm.
3. Downloads the checkpoint at the pinned HF revision, verifies sha256, cross-checks spacing,
   patch size, channel count and label names against the config shipped with the weights and
   against `cinema.LABEL_TO_NAME`. Any mismatch aborts.
4. For every phase: min-max scale the 3D frame to [0, 1], zero-pad at the end to
   192 x 192 x 16, forward pass under bfloat16 autocast, argmax, crop back to the input size.
5. Saves the 4D mask with the input header, a side-by-side MP4, a contact sheet, a per-phase
   plausibility CSV, `manifest.json` and `run.log`.

The "prelim" volumes in the CSV/manifest use the header spacing of an already-preprocessed
sample and exist only to judge plausibility.
