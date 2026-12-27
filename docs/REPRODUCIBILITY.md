# Reproducing this work

For external researchers. Research prototype; nothing here is clinically validated. Everything below uses public data,
official model weights, or your own data on your own machine. No clinical data from this project are available.

## 1. Requirements

- Git, Git Bash (Windows) or bash (Linux/macOS), and [`uv`](https://docs.astral.sh/uv/) (tested with uv 0.13.7).
- A Python 3.11 interpreter that `uv` can find or download (tested with CPython 3.11.8).
- Internet access to GitHub (CineMA code), the PyTorch wheel index, PyPI and Hugging Face (weights).
- For inference: an NVIDIA GPU with a CUDA 12.8-capable driver (tested on an RTX 3090, 24 GB). The tests do not need a GPU.
- Disk: about 5 GB for the environment, about 0.5 GB per checkpoint, plus datasets.

## 2. Install

```bash
git clone https://github.com/vaniinfo/cinema-cardiac-mri.git
cd cinema-cardiac-mri
bash scripts/setup_env.sh      # clones CineMA at the pinned commit, creates .venv, installs pinned dependencies
source scripts/env.sh          # sets PY and keeps caches (uv, Hugging Face) inside the project folder
"$PY" -m pytest -q             # synthetic-data tests; no datasets, weights or private files needed
git config core.hooksPath .githooks   # optional: privacy check before each commit
```

Verified on 2026-12-26 in a fresh clone with a new, empty virtual environment and empty caches (Windows 11, Git Bash): the
setup completed without errors in about 10 minutes and the full test suite passed. See section 7 for what that check did
not cover.

**Pinned:** PyTorch 2.11.0 + CUDA 12.8 wheels, CineMA's own dependencies (exact pins from its `pyproject.toml`), and the
packages listed with versions in `configs/requirements-extra.txt`. **Not pinned:** some helper packages (for example `pyyaml`,
`imageio-ffmpeg`) and transitive dependencies such as `certifi`, `httpx` or `pydantic`; a fresh install may get newer
versions of these. The scientific packages (torch, numpy, monai, SimpleITK, pydicom, scipy, pandas) resolved to the same
versions as the environment that produced our results (`docs/environment-freeze.txt`).

`scripts/setup_env.sh` installs CUDA wheels. On a machine without an NVIDIA GPU, install the CPU build of the same PyTorch
version instead (edit `TORCH_INDEX` in the script); inference will be slow, tests are unaffected. This variant is untested.

## 3. Official model weights

Weights are not in this repository. They are downloaded on first use from Hugging Face `mathpluscode/CineMA` at the revision
pinned in `configs/seg_*_sax_*.yaml`, into `models/hf_cache`, and their SHA-256 is checked before use; a mismatch stops the
run. Nine short-axis segmentation checkpoints are configured: `acdc_sax_{0,1,2}`, `mnms_sax_{0,1,2}`, `mnms2_sax_{0,1,2}`.

## 4. Public datasets

| Dataset | How to obtain | Where it goes |
|---|---|---|
| ACDC test set (patients 101-150) | `"$PY" -I scripts/fetch_acdc_testing.py` downloads from the official Human Heart Project database (no login) and records SHA-256 checksums. Accept the dataset's terms (CC BY-NC-SA 4.0, non-commercial research) | `data/raw/acdc/` (untracked) |
| Refined ACDC RV labels (Zhao et al., 2024) | Download `RefinedLabelsACDC.zip` from the authors' repository (gitlab.tudelft.nl/yidongzhao/rvot_seg); no licence file is published, so do not redistribute | `data/raw/acdc_refined_rv_zhao2024/` (untracked) |

The scripts expect the folder layouts written in their docstrings. Never commit downloaded data (`.gitignore` excludes `data/`).

**Known gap (manual steps for the 10-patient pilot).** The pilot set was prepared by hand on 2026-11-29 and that step is not
yet scripted. To reproduce it, create:

- `data/raw/acdc/selection.json` with `"rule"` ("first two patients by ID in each of the five diagnosis groups of the official
  ACDC testing set") and `"selected"`: the patient IDs that rule gives, read from each patient's `Info.cfg` group field (10 IDs);
- `data/processed/acdc_pilot/source/<patient>/` holding each patient's unpacked `Info.cfg`, `<patient>_4d.nii.gz` and the ED/ES
  frame images and masks, exactly as distributed by ACDC;
- the refined labels unpacked to `data/processed/acdc_refined_rv/labelsTs/`.

The locked 50-patient run unpacks its own files from `data/raw/acdc/testing_remaining/` (written by
`scripts/fetch_acdc_testing.py`) into `data/processed/acdc_locked/source/`.

## 5. Reproducing the supported experiments

| Experiment | Status | Command |
|---|---|---|
| Phase 1: one checkpoint on CineMA's bundled sample | Completed | `"$PY" scripts/run_phase1_sample.py` |
| ACDC technical pilot (10 patients, 3 seed-0 checkpoints) | Completed | `"$PY" -I scripts/public_reference_pilot.py` |
| Nine-checkpoint pilot benchmark (original labels; refined-label results withheld, see `THIRD_PARTY_NOTICES.md`) | Completed (exploratory) | `"$PY" -I scripts/public_benchmark.py --set pilot --reproduce runs/<pilot run>` then `"$PY" -I scripts/summarise_benchmark.py --run runs/<benchmark run>` |
| Geometry round trip, labels only (no model) | Completed | `"$PY" -I scripts/geometry_roundtrip.py --pilot-run runs/<pilot run>` |
| Corrected pilot summaries (protocol v0.2 draft: seed averaging, accounting, exclusive regions, minimum basal slice Dice; original labels only) | Completed 2026-12-26 (no inference) | `"$PY" -I scripts/rescore_benchmark.py --run runs/<nine-checkpoint pilot run>` |
| Overlap vs error, cancellation, ED-ES decomposition, seed variability (T16-T18; original labels; descriptive) | Completed 2026-12-26 (no inference) | `"$PY" -I scripts/benchmark_relations.py --run runs/<rescore run>` |
| Geometry pilot (T10; 10 public pilot cases, 9 checkpoints, one factor at a time; inputs verified against archives) | Completed 2026-12-26 (inference only) | `"$PY" -I scripts/geometry_pilot.py` |
| Joint vs separate flag votes (T21; saved scores) | Completed 2026-12-26 (no inference) | `"$PY" -I scripts/flag_rule_comparison.py --run runs/<rescore run>` |
| Coverage rounding (T22; synthetic stacks) | Completed 2026-12-26 (no model) | `"$PY" -I scripts/coverage_rounding_check.py` |
| Geometry follow-up (T23-T26; saved T10 outputs and original masks) | Completed 2026-12-26 (no inference) | `"$PY" -I scripts/geometry_followup.py --run runs/<T10 run> --t21 runs/<T21 run>` |
| Repeatability (T27; prespecified in `docs/repeatability_prespec_T27.md`) | Completed 2026-12-26 (inference only) | `"$PY" -I scripts/repeatability_pilot.py` |
| Aggregate tables and figures (T28) | Completed 2026-12-26 (no inference) | `"$PY" -I scripts/aggregate_figures.py ... --publish` |
| Standard summaries with composite flag (T31) | Completed 2026-12-27 (no inference) | `"$PY" -I scripts/summarise_benchmark.py --run runs/<rescore run>` |
| End-slice tracing (T32; synthetic) | Completed 2026-12-27 (no model) | `"$PY" -I scripts/slice_trace_check.py` |
| Targeted repeatability (T34; prespecified in `docs/repeatability_prespec_T34.md`) | Completed 2026-12-27 (inference only, 130 runs) | `"$PY" -I scripts/repeatability_targeted.py` |
| Instability measures (T36) and evaluation (T37) | Completed 2026-12-27 (no inference) | `"$PY" -I scripts/instability_measures.py --t10 runs/<T10 run>`; `"$PY" -I scripts/instability_vs_error.py --t36 runs/<T36 run>` |
| Study design diagram and figures (T39) | Completed 2026-12-27 (no inference) | `"$PY" -I scripts/study_figures.py --t32 .. --t37 .. --publish` |
| Native-grid repeat comparison (T41) | Completed 2026-12-27 (no inference) | `"$PY" -I scripts/t34_native_comparison.py --t34 runs/<T34 run>` |
| Shift-only scores, phase regimes, held-out seeds (T42-T45; spec 05871ff) | Completed 2026-12-27 (no inference) | `"$PY" -I scripts/qc_scores.py --t10 runs/<T10 run> --t36 runs/<T36 run>` |
| Matched-baseline comparison (T51; spec ac4b645) | Completed 2026-12-27 (no inference) | `"$PY" -I scripts/matched_baselines.py --t42 runs/<T42-T45 run>` |
| Synthetic end-to-end rehearsal (T54) | Completed 2026-12-27 (synthetic, mock predictions) | `"$PY" -I scripts/rehearse_benchmark.py` |
| Full 50-patient ACDC benchmark | Planned; refused by the code until the current protocol draft is approved and the research lead creates `configs/public_benchmark_lock.json` (protocol, cohort, code, checkpoint, reference and analysis-definition hashes) | `"$PY" -I scripts/public_benchmark.py --set locked` |
| Controlled geometry experiments with the model | Planned | Protocol section 9 |
| Blinded physician review | Design only | `docs/physician_review_design.md` |

Every run writes a new folder under `runs/` with a `manifest.json` (code inputs, checkpoint revision and hash, parameters,
outputs). Compare your numbers with those reported in `STATUS.md` and `docs/public_reference_validation.md`; small differences
can arise from GPU non-determinism (we saw 2 of 30 masks differ in non-reference frames between two runs).

## 6. Using your own data

Your data stay on your machine; do not upload patient images to hosted demos or external services.

1. **Short-axis cine DICOM:** run the header-only inventory, then one stack end to end:
   ```bash
   "$PY" -I scripts/inventory_dicom.py "data/raw/<your export>/<dicom dir>" --out data/processed/<your export>/inventory
   "$PY" -I scripts/analyse_inventory.py data/processed/<your export>/inventory
   "$PY" -I scripts/run_case.py --export <your export> --case <case key> --series <series> --models acdc_sax_0 mnms_sax_0 mnms2_sax_0
   ```
   Frames are grouped by geometry and timing, never by file name; identifiers are hashed and never printed. Incomplete or
   inconsistent stacks are flagged rather than measured.
2. **Clinical report values (optional):** put your report text and a clinical configuration in an untracked folder, following
   `docs/data_schemas.md`. Start from `examples/clinical_config.example.json` and `examples/synthetic_reports.txt`, and point the
   scripts to your file with `--clinical-config` or the `CINEPIPE_CLINICAL_CONFIG` environment variable.
3. **Privacy:** add your own names, institutions and case keys to a local deny list (`examples/privacy_denylist.example.txt`
   shows the format) and keep the pre-commit hook enabled.

Results on your data are research outputs, not clinical measurements.

## 7. Known installation issues and limits of the check

- `cinepipe` (this project's library) is used from `src/` and is not pip-installed: the scripts and pytest add `src/` to the
  import path. To import it elsewhere, add `src/` to `PYTHONPATH`.
- The fresh-install check reused the machine's base Python 3.11 interpreter and the system `uv`; it did not test Linux/macOS,
  a CPU-only machine or a different CUDA driver. `scripts/env.sh` and `scripts/setup_env.sh` handle the Linux/macOS virtual
  environment layout, but that path has not been run.
- `scripts/setup_env.sh` needs network access to GitHub, the PyTorch index and PyPI; behind a proxy, configure `uv` first.
- The ACDC server was unreachable on 2026-12-25/26; `scripts/fetch_acdc_testing.py` retries, but cannot help if the server stays
  down. Do not substitute unofficial copies.
- `pymupdf` (used only for fillable PDF question sheets) is AGPL-3.0 licensed; see `THIRD_PARTY_NOTICES.md`.
