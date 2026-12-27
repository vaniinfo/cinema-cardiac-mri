# T34 targeted repeatability study: prespecification (written before any T34 inference)

Status: fixed on 2026-12-27 before the first T34 inference, under the research lead's approval of T34 (2026-12-27). Committed
and pushed to `research-initialization` before the run, so its Git timestamp shows it came first. Any later change will be a
new, dated section at the end. Earlier text will not be edited.

## Question

In T10, 13 of 90 checkpoint-patient pairs gave masks that were not bit-identical to the saved predictions from 2026-12-25.
T27 repeated nine other pairs and found every repeat identical, so it could not say whether those 13 differences recur.

T34 repeats exactly those 13 pairs. It asks:

1. Under the official settings, are five repeats in one session bit-identical?
2. Does each repeat reproduce the T10 mask, the 2026-12-25 mask, or neither?
3. Do the deterministic settings change either answer?
4. If masks vary, how far do volumes, EF and LV mass move, and are the ED or ES reference frames affected?

This matters because every geometry "change" in T10 and T23 includes whatever run-to-run noise exists. It also decides
whether the locked benchmark needs deterministic settings or a stated tolerance (open decision D-geometry-findings (a)).
The answer applies to this machine and software only. It is not a general tolerance for CineMA.

## Fixed in advance

- **Pairs.** Every row of `runs/20261226_123933_geometry_pilot_T10/baseline_reproduction.csv` with `voxels_differing > 0`.
  That is 13 checkpoint-patient pairs: 8 checkpoints and 4 of the 10 public ACDC pilot patients. The script reads the list from
  that file; no pair is added or removed. Patient IDs appear only in the local run manifest and local files.
- **Data.** Public ACDC pilot images, verified against the source archives (T14) before inference. Original labels only.
- **Procedure.** Identical to T27: the official two-pass preprocessing and inference, through `two_pass` in
  `scripts/geometry_pilot.py`, with linear interpolation and no shift. Every frame is segmented. bfloat16 autocast is used, as
  in the config. Checkpoints are verified by sha256 at load.
- **Settings.** Each setting runs in its own Python process.
  - *official* (primary): `cudnn.deterministic = False`, `cudnn.benchmark = False`, deterministic algorithms off.
    `CUBLAS_WORKSPACE_CONFIG` is whatever the libraries set; MONAI sets `:4096:8` on import (found in T27). It is recorded, not
    changed.
  - *deterministic* (secondary): `torch.use_deterministic_algorithms(True)`, `cudnn.deterministic = True`,
    `cudnn.benchmark = False`, `CUBLAS_WORKSPACE_CONFIG=:4096:8`, all set before the first CUDA operation. If an operation has
    no deterministic implementation and raises an error, the error is recorded and the setting is run again as
    *deterministic_warn_only*, labelled as such, with the warnings recorded. This is the same fallback as in T27.
- **Repeats.** 5 per setting: 13 pairs x 5 repeats x 2 settings = 130 two-pass inferences. Estimate: about 15-20 minutes on the
  RTX 3090 (T27: 6.3-6.6 s per inference). Order: checkpoints in a fixed order (outer loop), then repeats, then that
  checkpoint's patients.
- **Outcomes.** All are measured against repeat 1 of the same setting, unless stated otherwise.
  - Full-mask agreement: voxels differing (all frames, model grid), frames differing, whether the ED or ES reference frames
    differ, and Dice per structure (LV cavity, myocardium, RV cavity) at the reference frames on the native grid after
    restoration. Pass-2 window centre movement (mm).
  - Measurements: SD and range across repeats of LV and RV EDV, ESV and EF, and of LV mass (model grid, ED myocardium x
    1.05 g/ml).
  - Earlier runs: for every repeat (not only repeat 1), whether it is bit-identical to the T10 baseline mask and to the
    2026-12-25 mask for the same pair, with the number of voxels differing from each.
  - Between settings: deterministic repeat 1 against official repeat 1.
  - Runtime per inference; failures; warnings.
- **Primary result.** Official setting: the number of the 13 pairs whose five repeats are all bit-identical; for each pair,
  which earlier mask (T10, 2026-12-25, neither) the repeats reproduce; the largest volume and EF range across repeats. The
  official settings stay the primary pipeline. The deterministic setting is a comparison, not a replacement.

## How the results will be read (fixed before the run)

| Observation (official setting) | Reading |
|---|---|
| All repeats identical and equal to T10 | Within one session these pairs are repeatable. The T10 vs 2026-12-25 difference came from something that differed between the two sessions, not from run-to-run noise inside a session. T34 cannot say what: candidates are GPU or library state, preceding workload and memory layout, or an unrecorded software change (the 2026-12-25 manifest did not record torch, CUDA or cuDNN versions). |
| All repeats identical and equal to 2026-12-25, not T10 | As above, with the roles reversed; T10 would then be the odd run. |
| Repeats differ from each other | Within-session non-determinism exists on this machine for these pairs. Its size is reported by the measurement ranges. |
| Deterministic repeats identical where official repeats differ | Deterministic settings remove the observed within-session variation for these pairs. This does not make the masks more accurate. |
| Deterministic repeats also differ | Deterministic settings do not remove it. |

A result in any row does not show whether the same happens for other pairs, patients, machines or the locked cohort.

## Selection bias (stated before the run)

The 13 pairs were chosen because they differed once. They are the pairs most likely to show variation, so:

- the proportion of varying pairs here says nothing about the proportion in general (T10: 13 of 90; T27: 0 of 9);
- if they do not vary now, that is weak evidence that variation is rare within a session, not that it never happens;
- the 77 pairs that did not differ in T10 are not repeated, so a pair that varies only occasionally could have been missed.

## Stopping rules

- Stop and report if input verification fails, a checkpoint hash fails, the pair list does not have exactly 13 rows, or any
  inference fails for a reason other than a deterministic-algorithm error.
- Do not extend the study, for example to more pairs, patients, checkpoints, repeats or settings, without a new lead decision.

## What it cannot show

- Thirteen selected pairs on one GPU, driver and PyTorch build cannot set a tolerance for other machines, data or the locked
  benchmark.
- Identical repeats show repeatability, not accuracy.
- It cannot identify the cause of the T10 vs 2026-12-25 difference if that difference does not recur within a session.
