# Geometry pilot (task T10, 2026-12-26): how sensitive are CineMA's results to slice spacing, interpolation and crop position?

Research prototype; not clinically validated. Public data only. Aggregate results; per-patient tables stay in the local run folder.

## Plain-English summary

We asked whether the way an MRI stack is prepared for the model changes the measured heart volumes. The model always works on
1 mm x 1 mm x 10 mm slices, cropped to a 192 x 192 mm window around the heart. We changed one preparation step at a time and kept
everything else fixed.

- **Moving the crop window by 1 cm** hardly changes the average result (0.5-1.7 ml for left-ventricle volumes, 0.8-3.7 ml for the right).
  For single model-patient combinations, though, it sometimes changed the right-ventricle volume by up to 34 ml, or the EF by up
  to 13 percentage points. The model's answer depends on what surrounds the heart in the crop, not only on the heart itself.
- **Changing how the image is resampled** (nearest-neighbour instead of the official linear method) shifted volumes
  systematically, by up to about 9 ml on average for one model family's right ventricle. Preprocessing details are not neutral.
- **For the one stack with 5 mm slices:** keeping only the even slices or only the odd slices (both give 10 mm spacing) moved the
  volumes in opposite directions. This happened even to the expert reference: by up to 4% for the LV and RV volumes at
  end-diastole. Which slice positions are sampled matters as much as how far apart they are.
- **The official preparation drops the last 5 mm of that 5 mm stack.** The number of model slices is computed as round(85 mm / 10
  mm), and the rounding rule used rounds 8.5 down to 8. That slice held at most 1.1 ml of the expert's right ventricle in this case.
  *(Corrected 2026-12-26, T22.)* The rule is round half to even, so it does not always round down. With 15 or 19 slices it rounds
  up. Even then, on an axis-aligned grid, the extra model slice is centred exactly on the outer edge of the scan and is filled with
  zeros, so the last 5 mm still never reaches the model. On oblique grids, whether that slice is zero or a copy of the edge slice
  depends on floating-point rounding. Details: `docs/followup_results_T21_T27.md`.
- **Measuring on the model's grid or on the scan's grid** made little difference for 10 mm stacks (median about 0 ml). It mattered
  for the 5 mm stack, where up to 9 ml of reference RV volume changed when the expert mask was moved to the model grid.
- **Re-running the same model on the same input** did not always give bit-identical masks. At the measured frames the volume
  differed by at most 0.44 ml (0.27 EF points). Effects smaller than this cannot be told apart from run-to-run noise.

None of this says whether a contour is anatomically right. It shows how much of the measured value comes from preparation choices.

## Design (protocol v0.3 section 9; lead decision 2026-12-26, D-geometry-design for T10 only)

- Data: the ten public ACDC pilot test patients (previously examined; not the locked cohort), original expert masks only (the
  refined RV labels were not read). Inputs verified file by file against the official source archives before inference (T14).
- Models: the nine released CineMA SAX checkpoints (ACDC, M&Ms, M&Ms-2 families x seeds 0-2), pinned revision, sha256-verified.
  Inference only.
- Baseline: official preprocessing and two-pass window centring, exactly as the nine-checkpoint pilot; re-run in the same session.
- One factor at a time:

| Condition | What changed | Cases |
|---|---|---|
| interp_nearest | Image resampling nearest-neighbour instead of linear (both passes). For the 9 stacks with 10 mm slices the model slices coincide with the scan slices, so this is an in-plane change there; through-plane only for the 5 mm stack | 10 |
| shift_x+10, shift_x-10, shift_y+10, shift_y-10 | Final crop-window centre moved 10 mm along one in-plane axis | 10 |
| subsample_even, subsample_odd | 5 mm stack: keep every second slice (no interpolation); images and expert masks subsampled identically. Scored against the subsampled masks and against the common original 5 mm masks | 1 (case study) |
| interp_5to8_sim | 5 mm stack: images linearly interpolated to 8 mm, then official processing. **Simulation**, not a real 8 mm acquisition (no thicker-slice partial-volume effect). Scored against the native 5 mm masks | 1 (case study) |
| model grid vs scan grid | Baseline predictions measured on both grids; expert masks resampled to the model grid (nearest) vs measured natively | 10 |
| Phantoms | Ellipsoids of known volume at 5 / 8 / 10 mm, label-only (no model) | synthetic |

- Patient is the unit: per patient, the mean over a family's three seeds; then mean (and median) over patients. Ten patients;
  descriptive only; no significance testing.

## Results

**Run-to-run noise floor (baseline re-run vs the saved 2026-12-25 predictions; 90 pairs).** 77 pairs bit-identical; 88 identical at
both reference frames (ED, ES). Most differences were in one non-reference frame. In 2 pairs every frame differed: a change in
any frame can move the pass-2 window centre, which is computed from all frames. Largest change at the reference frames: model-grid
volume 0.44 ml, EF 0.27 pp (RV); LV 0.06 ml, 0.02 pp. cuDNN was not set to deterministic mode (the official configuration).

**Crop-window shift (+-10 mm; mean over patients of the per-patient mean absolute change from baseline).**

| Outcome | ACDC family | M&Ms | M&Ms-2 | Largest single checkpoint x patient change |
|---|---|---|---|---|
| LV EDV (ml) | 0.5-0.7 | 0.5-0.7 | 0.5-0.6 | 4.4 |
| LV ESV (ml) | 0.9-1.4 | 0.8-0.9 | 0.7-1.7 | 17.3 |
| LV EF (pp) | 0.5-0.9 | 0.5-0.6 | 0.5-0.9 | 7.6 |
| RV EDV (ml) | 1.7-2.5 | 2.0-2.3 | 1.0-1.6 | 34.5 |
| RV ESV (ml) | 1.3-3.7 | 0.8-1.4 | 1.0-1.4 | 31.9 |
| RV EF (pp) | 1.2-2.6 | 1.1-1.5 | 0.9-1.5 | 12.8 |

- Ranges are over the four shift directions. Mean signed changes were near zero (within about +-2.4 ml), so the shift adds
  scatter, not a consistent bias. Mean absolute error against the expert masks stayed within about +-2.4 ml / +-1.8 pp of
  baseline for every family.
- Agreement of shifted with baseline predictions (median Dice over patients): LV cavity 0.97-0.99, myocardium 0.94-0.97, RV cavity
  0.95-0.99; the lowest single patient 0.88 (RV, ES).
- Edges: only shift_x+10 pushed predictions to the window edge (in some frame for 5 of 9 checkpoints on one or more patients; at a
  reference frame in 3 checkpoint-phase pairs), and cut off a tiny part of one expert RV mask (0.07% of its voxels at ED). The largest
  changes occurred without any edge contact, so they are not explained by cropping off the heart.

**Image interpolation (nearest vs linear).** Mean signed change from baseline, ACDC / M&Ms / M&Ms-2: LV EDV -1.5 / -3.0 / -0.7 ml;
RV EDV +0.1 / -8.9 / -3.0 ml; RV ESV -1.3 / -6.3 / -4.3 ml; LV EF +1.1 / +0.8 / -0.3 pp; RV EF +0.9 / +1.5 / +1.9 pp. Mean
absolute error against the expert masks rose for the M&Ms family (LV EDV 8.0 -> 11.0 ml, RV EDV 14.4 -> 20.8 ml) and changed
little or fell for the others (e.g. M&Ms-2 LV EDV 6.0 -> 5.0 ml). Largest single change: 36 ml (RV EDV).

**Model grid vs scan grid (g).** Baseline predictions, scan-grid (nearest-neighbour restored) minus model-grid volume: mean within
+-0.04 ml, mean absolute 0.2-0.3 ml, max 1.1 ml (90 pairs). Expert masks moved to the model grid minus native: median within
+-0.05 ml; mean absolute 0.3-1.1 ml; max 9.2 ml (RV, ED), from the 5 mm stack.

**Physical coverage and edges.** The 9 stacks with 10 mm slices: model coverage equals native coverage, no overhang, no stack over
16 slices. The 5 mm stack (17 slices, 85 mm): the model grid covers 80 mm. One end slice of 5 mm is outside the model grid, so it
gets no prediction after restoration. It held up to 1.1 ml of expert RV (0 ml LV, 0 ml myocardium). Cause: the slice count is
`np.round(85 / 10)`, which rounds half to even (8.5 -> 8). For the 5 -> 8 mm simulation, the 8 mm stack is 88 mm and the model
grid 90 mm, with a 2 mm overhang at the far end. ~~filled with zeros~~ *Corrected 2026-12-26 (T22):* the overhang is not zero. The
last model slice is centred inside the last native slab, so the linear resampler holds the edge value. That model slice is a copy of
the last native slice, and the model grid counts it over 10 mm instead of 8 mm. The synthetic checks are in
`docs/followup_results_T21_T27.md` (section T22).

**5 mm stack case study (one patient; three checkpoints per family; change from baseline, scored against the common 5 mm masks).**

| Condition | LV EDV (ml) | LV ESV (ml) | RV EDV (ml) | RV ESV (ml) | LV EF (pp) | RV EF (pp) |
|---|---|---|---|---|---|---|
| Even slices (5 -> 10 mm) | +1.6 to +4.2 | +3.0 to +4.3 | -6.8 to +12.8 (one checkpoint -29) | -6.3 to +7.9 | -1.6 to -2.6 | -5.8 to +5.5 |
| Odd slices (5 -> 10 mm) | -2.6 to -5.5 | -1.6 to -3.6 | -4.7 to -11.7 | -2.3 to -7.9 | +0.5 to +1.6 | -0.2 to +1.6 |
| Interpolated to 8 mm (simulation) | -1.1 to -3.2 | +0.4 to +2.2 | -0.4 to +6.6 | -3.8 to +2.5 | -1.2 to -2.1 | -0.3 to +1.7 |
| Nearest interpolation | -1.2 to -6.7 | -2.7 to -3.6 | -3.1 to -23.1 | -2.2 to -9.7 | +0.6 to +1.8 | -1.0 to +1.8 |

Ranges are over the three family means. The expert reference itself, subsampled the same way, differs from the full 5 mm
reference: LV EDV +2.0% (even) / -2.0% (odd), RV EDV +3.7% / -3.7%; LV EF -2.0 / +2.1 pp. So part of the even/odd difference is in
the reference, not the model, and a comparison against a subsampled reference would partly hide it.

**Phantoms (label-only).** Volumes on the native grid within 1% of the true value at 5, 8 and 10 mm. Moving the 8 mm phantoms to the
10 mm model grid added 1.9-5.8% (and +1.9-4.7% after restoration); at 5 and 10 mm the change stayed within 1%. Odd-slice
subsampling of the 5 mm phantoms matched the model-grid result. Even-slice subsampling differed by up to 1%, depending on where
the shape sat relative to the slices.

## What this supports and what it does not

- Supports: preprocessing choices that look harmless can change individual results by more than typical inter-family differences,
  mainly for the RV. Averages over patients hide this. A locked evaluation should report the spread, not just the mean, and keep
  the preprocessing exactly fixed (it is part of the lock).
- Supports: for stacks whose spacing is not 10 mm, the slice positions the model samples (offset) and the coverage rounding matter.
  This is relevant to our clinical 8 mm stacks, but only as a hypothesis: this pilot had one 5 mm stack and simulated 8 mm data.
- Does not support: any statement about anatomical accuracy, about which condition is "better", or about unseen patients. Ten
  previously examined patients; one 5 mm case; ACDC is in-domain for the ACDC family.
- Run-to-run non-determinism (at most 0.44 ml / 0.27 pp at the measured frames here) sets a floor below which differences between
  conditions, seeds or checkpoints should not be interpreted.

## Reproduce

`"$PY" -I scripts/geometry_pilot.py` (about 68 min on an RTX 3090: 567 inferences, median 6.5 s each; 62.5 min pure inference), then
`"$PY" -I scripts/geometry_pilot.py --summarise runs/<geometry_pilot run>` for summaries only. The run manifest records the
checkpoints, input verification, GPU, software versions, code hashes and per-inference timing.
