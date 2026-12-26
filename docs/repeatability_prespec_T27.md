# T27 repeatability study: prespecification (written before any T27 inference)

Status: fixed on 2026-12-26 before the first T27 inference. Committed to `research-initialization` before the run, so its Git
timestamp shows it came first. Any later change will be a new, dated section below. Earlier text will not be edited.

## Question

The models were run twice on the same data with the same settings. Did they give the same masks, and if not, how far did the
volumes and ejection fraction move? This matters because:

- in T10, 13 of 90 checkpoint-patient pairs were not bit-identical to the saved predictions from 2026-12-25;
- every geometry "change" in T10 and T23 includes this run-to-run noise.

The question is about this machine and software only. It is not a general tolerance for CineMA.

## Fixed in advance

- **Data.** The first three patients, by ascending patient ID, of the ten-patient public ACDC pilot selection
  (`data/raw/acdc/selection.json`). We chose them by ID, not by any T10 result. We name them only in the local run manifest.
  Inputs are verified against the source archives (T14) before inference. Original ACDC labels only.
- **Checkpoints.** `acdc_sax_0`, `mnms_sax_0`, `mnms2_sax_0`: one released checkpoint per family, seed 0. No other checkpoints.
- **Procedure.** The official two-pass preprocessing and inference of `scripts/public_benchmark.py`, reused through
  `two_pass` in `scripts/geometry_pilot.py` with linear interpolation and no shift. Every frame is segmented. bfloat16 autocast
  is used, as in the config.
- **Settings.** Each setting runs in its own Python process.
  - *official* (primary): the PyTorch defaults used by every earlier run (`cudnn.deterministic = False`,
    `cudnn.benchmark = False`, deterministic algorithms off).
  - *deterministic* (secondary): `torch.use_deterministic_algorithms(True)`, `cudnn.deterministic = True`,
    `cudnn.benchmark = False` and `CUBLAS_WORKSPACE_CONFIG=:4096:8`, all set before the first CUDA operation. If an operation has
    no deterministic implementation and raises an error:
    - record the error;
    - run the setting again as *deterministic_warn_only* (`warn_only=True`), labelled as such, with the warnings recorded.
- **Repeats.** 5 per setting: 3 patients x 3 checkpoints x 5 repeats x 2 settings = 90 two-pass inferences, about 10-15 minutes
  on the RTX 3090. Order: checkpoints outer, repeats, then patients.
- **Outcomes.** All are measured against repeat 1 of the same setting, unless stated.
  - Mask agreement: voxels differing (all frames); frames differing; whether the ED or ES reference frames differ; Dice per
    structure (LV cavity, myocardium, RV cavity) at the reference frames, on the native grid after restoration; pass-2 window
    centre movement (mm).
  - Measurement variation per checkpoint-patient pair across repeats: SD and range of LV and RV EDV, ESV and EF, and LV mass
    (model grid, ED myocardium x 1.05 g/ml).
  - Between settings: deterministic repeat 1 against official repeat 1. Both are also compared with the saved T10 baseline and
    the saved 2026-12-25 predictions for the same pairs.
  - Runtime per inference; failures.
- **Primary result.** Official setting: the number of pairs whose 5 repeats are all bit-identical, and the largest volume and EF
  range across repeats. The official baseline stays the primary pipeline. The deterministic setting is a comparison, not a
  replacement.

## Stopping rules

- Stop and report if input verification fails, a checkpoint hash fails, or any inference fails for a reason other than a
  deterministic-algorithm error.
- Do not extend the study, for example to more patients, checkpoints or repeats, without a new lead decision.

## What it cannot show

- Nine pairs on one GPU, driver and PyTorch build cannot set a tolerance for other machines, other data or the locked benchmark.
- Identical repeats show repeatability, not accuracy.
- If the deterministic setting gives identical repeats, that does not make its masks better.
