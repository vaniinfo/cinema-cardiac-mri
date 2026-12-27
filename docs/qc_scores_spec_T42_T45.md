# Specification: shift-only scores, phase regimes, held-out-seed rotation and comparison (T42-T45)

Status: fixed 2026-12-27 **before** any of these scores was computed or compared with error. Committed and pushed before the
analysis scripts run; the scripts record this file's sha256 and stop if it changed. Research prototype; exploratory only; no
clinical claim; no thresholds.

## Data (saved outputs only; no inference)

- T10 geometry pilot run `runs/20261226_123933_geometry_pilot_T10`: saved model-grid predictions for the ten public ACDC
  pilot patients (a development set, T33) and nine released checkpoints (three families x seeds 0-2), conditions `baseline`
  and the four crop-window shifts `shift_x+10`, `shift_x-10`, `shift_y+10`, `shift_y-10`.
- T36 run `runs/20261227_090730_instability_measures_T36`: per-condition automatic-phase function values and S1.
- Error outcome (unchanged from T37): baseline |EF error| per checkpoint, at the dataset ED/ES frames, model grid, original
  ACDC labels (`function_metrics.csv`, condition `baseline`, reference `original`).

## T42: shift-only scores (reference-free, baseline excluded)

Per checkpoint x patient x ventricle (LV, RV), using ONLY the four shifted predictions. The baseline prediction (the one whose
error is the outcome) and every expert input (reference masks, reference volumes, dataset ED/ES frame numbers) are excluded.
EF of each shifted prediction uses automatic phases chosen independently on that prediction (ED = largest predicted LV cavity
volume, ES = smallest, RV at the same frames; T36 rule).

| Score | Definition |
|---|---|
| Q1_shift_range_ef | max - min of the four shifted EF values |
| Q2_shift_sd_ef | sample SD (ddof = 1) of the four shifted EF values |
| Q3_shift_mpd_ef | mean of the six absolute pairwise differences of the four shifted EF values |
| Q4_shift_mask | mean over the six pairs of shifted predictions of (1 - Dice) for the ventricle's cavity label, each prediction restored to the native grid (common grid) with the pipeline's nearest-neighbour restoration, Dice pooled over all frames of the cycle |

Q1-Q3 are arithmetically related (all are spreads of the same four numbers); they are reported together, not as independent
evidence. Missingness: a checkpoint value requires all four shifted predictions with defined EF (Q1-Q3) or all six pair Dice
values defined (Q4; Dice of two empty masks is undefined, never 0 or 1). Patient value per family = mean over seeds, defined
with at least two of three seeds (T36 rule). No imputation.

## T43: crop effects under three phase regimes

Per checkpoint x patient x ventricle x shift, |EF_shift - EF_baseline| with:

- **DF, dataset frames** (reference-dependent CONTROL: frame numbers come from the expert annotation; never a QC score):
  T10 model-grid EF at the dataset ED/ES frames.
- **BF, fixed baseline automatic frames** (reference-free): the shifted prediction's volumes read at the frames chosen
  automatically on the baseline prediction.
- **IF, independently selected automatic frames** (reference-free; T36 primary): each prediction's own automatic frames.

Per regime: S1-type value = max over the four shifts (all four required). Frame switching (IF vs baseline automatic frames):
per shift condition, whether ED and whether ES differ, and the cyclic frame distance min(|a - b|, T - |a - b|) in frames and as
a fraction of the cycle length T. Summaries per family and ventricle: counts over the 120 shift conditions per family
(10 patients x 3 seeds x 4 shifts) and the distribution over patients of the seed-mean values. IF - BF is the part of the crop
effect carried by phase switching. Descriptive only; T43 itself is not compared with error.

## T44: held-out-seed rotation within family

For each family and each held-out seed k (three folds): instability scores are built from the other two seeds only (patient
value = mean over the two seeds, both required) and compared with the held-out seed's own baseline |EF error| (one checkpoint;
no shared predictions between score and outcome). Scores: S1 (T36), Q1-Q4 (T42), S1_BF (T43 BF max) and
Q5_seedpair_ef = |baseline EF of seed a - baseline EF of seed b| for the two non-held-out seeds. Spearman rho per fold (n <= 10
patients), patients excluded per fold reported. The three folds share patients and images, so they are not independent: report
each fold and the mean of the three rhos; never pool the 30 rows into one correlation or treat folds as replicates for an
interval.

## T45: comparison with S1 and simple baselines

Candidates: Q1-Q4, S1_BF, Q5. Comparators: S1 (T36 primary) and two simple reference-free baselines from the baseline
prediction: B1 predicted EDV of the ventricle, B2 predicted EF of the ventricle (automatic phases). Two settings:
(a) seed-mean (as T37: patient score = mean over seeds, outcome = mean over seeds of |error|), (b) held-out seed (T44).
Reported for every candidate x family x ventricle: Spearman rho with the outcome, top-3 overlap (chance 0.9), and the
Spearman rho between the candidate and S1 (redundancy). A coupling table states for each score whether it shares the baseline
prediction with the outcome (arithmetic coupling: the outcome is |EF_baseline - EF_reference|), the same images, the same
checkpoint, and whether its phases can differ from the outcome's dataset frames.

Rules: all results reported; no winner is selected; no thresholds, AUC, p-values or tuning; n = 10 patients per group,
many uncorrected and non-independent correlations; development data only. What would count against the idea: rho near zero
or negative in most groups, or no candidate exceeding the simple baselines. Whether any score is applied to the 40 locked
patients is a separate lead decision (D-instability-locked); this specification does not authorise it.
