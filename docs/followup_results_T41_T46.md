# Follow-up results T41-T46 (2026-12-27)

All tasks were approved by the research lead on 2026-12-27.

Scope and limits:
- Only saved outputs of the ten public ACDC pilot patients were used, with the original labels, plus synthetic fixtures.
- **No new inference.**
- These ten patients are a development set: held out from training, but not from us (T33).
- Everything here is exploratory. Nothing is clinically validated.
- Only aggregate values are published. Per-patient tables (`LOCAL_*`) stay local.

## T41: native-grid comparison of the T34 repeats, and corrections

Run `runs/20261227_101743_t34_native_comparison_T41`; script `scripts/t34_native_comparison.py`.

**Method.**
- Every saved T34 repeat was restored to the scan grid, using the pipeline's own nearest-neighbour restoration.
- All 10 pairs of the 5 repeats were compared. This covers every one of the 13 checkpoint-patient pairs, in both settings.
- Each comparison used the dataset ED and ES frames. Only the frame numbers were used; the reference masks were not.
- Completeness: 130 of 130 expected comparisons per setting were made. No repeat files were missing and no Dice value was
  undefined.

| Stratum (official and deterministic gave identical counts) | Comparisons (pairs) | Differ at ED or ES | Max voxels differing at ED or ES | Lowest Dice at ED/ES | Identical over all frames |
|---|---|---|---|---|---|
| Model window unchanged | 108 (13) | 0 | 0 | 1.000 | 69 official / 76 deterministic |
| Model window moved (by at most 0.003 mm) | 22 (4) | 22 (at both ED and ES) | 69 | 0.996 | 0 |

**Measurement ranges, grouped by whether any repeat's window moved.**
- 9 pairs where the window never moved: the range was 0 for every volume, EF and mass value.
- 4 pairs where the window moved at least once:
  - LV EF range up to 0.16 points; RV EF up to 0.27 points.
  - LV EDV up to 0.40 ml, RV EDV up to 0.43 ml, RV ESV up to 0.44 ml.
  - LV mass up to 0.40 g.

**Plain-English reading.**
- When the model's crop window stays exactly where it was, re-runs differ only in frames that are not measured.
- When an earlier, tiny difference moves the window by a few thousandths of a millimetre, the whole input is resampled
  slightly differently. The ED and ES outlines then change a little, and so do the volumes and EF.
- These are observed maxima on 4 selected pairs on one machine. **They are not tolerances.**

**Corrections made.**
- The T34 summary said the differences were "never in an ED/ES reference frame". That was wrong. For moved-window
  comparisons, the T34 code left this value undefined and then counted it as "not differing".
- Corrected in these files, with dated notes:
  - `docs/followup_results_T31_T37.md`;
  - protocol section 3;
  - `STATUS.md`, `HANDOFF.md` and `NEXT_STEPS.md` (the T34 row and D-geometry-findings);
  - readiness item A9.
- The proposed wording "differences below 0.3 EF points / 0.5 ml are within run-to-run range" treated an observed maximum as
  a tolerance. It was replaced: "report the observed range beside results; never re-run to change a result".
- The T38 manuscript draft is revised in T49.
- The T36 specification is frozen and was not edited. Its "noise floor" means the largest observed run-to-run EF change, not
  a tolerance.

## T42-T45: specification first

The specification was committed and pushed before any computation: `docs/qc_scores_spec_T42_T45.md`, commit 05871ff.

Run `runs/20261227_102120_qc_scores_T42_T45`; script `scripts/qc_scores.py`. Checks:
- the script checks that the specification is unchanged since that commit;
- S1, recomputed here, matches the saved T36 values (largest difference 1e-5, from rounding);
- no prediction file was missing, and no checkpoint score was missing.

### T42: shift-only scores (baseline and expert inputs excluded)

Each score uses only the four shifted predictions (crop window moved 10 mm in each in-plane direction):
- **Q1:** range of the four EF values.
- **Q2:** standard deviation of the four EF values.
- **Q3:** mean of the six absolute pairwise differences.
- **Q4:** mean disagreement between the four masks (1 - Dice, on the scan grid, pooled over the cycle).

Medians over patients, by family (seed means):

| | ACDC LV | ACDC RV | M&Ms LV | M&Ms RV | M&Ms-2 LV | M&Ms-2 RV |
|---|---|---|---|---|---|---|
| Q1 range (EF points) | 0.81 | 4.77 | 0.66 | 2.41 | 0.70 | 2.27 |
| Q3 mean pairwise (EF points) | 0.45 | 2.62 | 0.36 | 1.32 | 0.39 | 1.28 |
| Q4 mask disagreement | 0.021 | 0.034 | 0.019 | 0.040 | 0.015 | 0.022 |
| S1 (T36, uses baseline) | 0.60 | 4.38 | 0.63 | 2.83 | 0.77 | 2.38 |

Q1-Q3 are spreads of the same four numbers. They rank patients almost identically, so they do not count as three separate
pieces of evidence.

### T43: crop effects under three phase regimes

The crop effect is |EF change from baseline| per shift (120 shift conditions per family). It was measured three ways:
- **DF:** at the dataset frames. This is a **reference-dependent control**: the frame numbers come from the experts.
- **BF:** at the baseline prediction's automatic frames, held fixed.
- **IF:** at frames chosen independently on each shifted prediction (the T36 primary rule).

| Family | Shift conditions where automatic ED / ES / either frame switched | Largest switch (frames; share of cycle) | Median switch when switched |
|---|---|---|---|
| ACDC | 42 / 43 / 66 of 120 | 3 / 3 (0.10) | 1 frame |
| M&Ms | 33 / 40 / 63 of 120 | 3 / 4 (0.13) | 1 frame |
| M&Ms-2 | 30 / 29 / 53 of 120 | 3 / 4 (0.13) | 1 frame |

Median crop effect per shift condition (EF points):

| | DF control | IF | BF |
|---|---|---|---|
| ACDC LV / RV | 0.31 / 0.84 | 0.32 / 0.94 | 0.30 / 0.73 |
| M&Ms LV / RV | 0.38 / 0.87 | 0.31 / 1.53 | 0.29 / 1.26 |
| M&Ms-2 LV / RV | 0.28 / 0.58 | 0.29 / 0.84 | 0.31 / 0.61 |

Reading:
- Automatic phase switching happens in roughly half of the shift conditions, usually by one frame.
- For the RV it adds to the apparent crop effect: the IF medians are above the BF medians.
- For the LV the three regimes are similar.
- The largest single effects (3-21 EF points, depending on family, ventricle and regime) occur in all three regimes, so they
  are not caused only by phase switching.

### T44: held-out seed rotation

Within each family, the score was built from two seeds and compared with the third seed's baseline |EF error|. Each seed
was held out in turn (3 folds; n = 10 patients per fold; 0 patients missing). This removes the shared prediction between
score and outcome. The three folds share patients and images, so the table gives the mean of the 3 fold correlations and
their range, not a pooled estimate.

| Spearman rho with error | ACDC LV | ACDC RV | M&Ms LV | M&Ms RV | M&Ms-2 LV | M&Ms-2 RV |
|---|---|---|---|---|---|---|
| S1, seed-mean setting (T37/T45) | 0.22 | 0.82 | 0.56 | 0.90 | 0.32 | 0.52 |
| S1, held-out seed (mean of folds; range) | 0.14 (0.13-0.15) | 0.37 (0.02-0.60) | 0.49 (0.32-0.61) | 0.60 (0.45-0.73) | 0.32 (0.12-0.62) | 0.35 (-0.04-0.59) |
| Q1 held-out | 0.18 | 0.34 | 0.43 | 0.78 | 0.31 | 0.18 |
| Q4 held-out | -0.35 | 0.42 | 0.81 | 0.41 | 0.80 | 0.14 |
| Q5 seed-pair EF difference, held-out | 0.12 | 0.31 | 0.39 | 0.54 | 0.66 | -0.25 |

Reading:
- The correlations shrink when score and outcome come from different checkpoints. ACDC RV S1 falls from 0.82 to a mean of
  0.37; M&Ms RV from 0.90 to 0.60.
- So part of the T37 association reflects predictions that the score and the error shared, not only a property of the patient.

### T45: candidates against S1 and simple baselines (seed-mean setting; held-out results in T44)

The simple baselines need no perturbation. Both come from the baseline prediction:
- **B1:** the ventricle's predicted end-diastolic volume.
- **B2:** the ventricle's predicted EF.

| Spearman rho with error (seed mean) | ACDC LV | ACDC RV | M&Ms LV | M&Ms RV | M&Ms-2 LV | M&Ms-2 RV |
|---|---|---|---|---|---|---|
| S1 | 0.22 | 0.82 | 0.56 | 0.90 | 0.32 | 0.52 |
| Q1 range | 0.12 | 0.84 | 0.43 | 0.90 | 0.30 | 0.26 |
| Q4 mask | -0.26 | 0.48 | 0.73 | 0.61 | 0.82 | 0.08 |
| S1_BF (fixed baseline frames) | 0.28 | 0.76 | 0.58 | 0.70 | 0.47 | 0.49 |
| B1 predicted EDV | 0.08 | -0.14 | -0.32 | -0.20 | -0.76 | -0.35 |
| B2 predicted EF | -0.20 | -0.20 | 0.48 | 0.22 | 0.81 | -0.15 |

Reading:
- No candidate is consistently better than S1.
- Q1-Q3 and S1_BF are strongly correlated with S1 itself (rho 0.73-0.95): they are largely the same signal.
- Q4 (mask-based) behaves differently: it is high for M&Ms LV and M&Ms-2 LV, and negative for ACDC LV.
- For M&Ms-2 LV, the simple baselines are as strongly related to error as any instability score (B2 0.81, B1 -0.76).
  Low-EF / large-ventricle patients have larger errors there.
- Top-3 overlap (chance 0.9) ranged from 0 to 3 for every score.
- Shared inputs:
  - S1, S1_BF and B2 contain the baseline prediction, which is also inside the outcome (|EF_baseline - EF_reference|).
  - Q1-Q4 exclude it, but use the same images and checkpoint.
  - Only the held-out setting removes the shared checkpoint.
  - The coupling table is in the run (`t45_coupling.csv`).

**What the evidence supports.** On ten development patients, perturbation instability is related to EF error in several
groups. It does not clearly beat simple baselines, and part of the relation disappears when the shared checkpoint is
removed. This is many uncorrected, non-independent correlations on n = 10. No threshold, no winner and no QC claim follows.

## T46: optional lock checks (synthetic fixtures only)

Two additions to `cinepipe.benchmark_lock`:
- **Runtime versus pins.** Every installed package whose version differs from an exact pin in
  `configs/constraints.txt` / `configs/requirements-extra.txt` refuses the locked run. Today: 0 mismatches.
- **Optional analyses** (the T36/T42 instability measures).
  - Disabled unless the lock enables them and records the sha256 of their specification files and of the import closure of
    their scripts.
  - Spec or code drift refuses the run.
  - A disabled or absent analysis is never allowed to run.

`scripts/public_benchmark.py` checks both before a locked run. New tests: `tests/test_t41_t46.py`. One old fixture was updated:
it now pins the installed pytest version, because pins are now compared with the running environment.

**No real lock was created.** Enabling an optional analysis for the locked set is the open decision D-instability-locked.

## T47

See `docs/literature_fulltext_T47.md` and the novelty-matrix revision.
