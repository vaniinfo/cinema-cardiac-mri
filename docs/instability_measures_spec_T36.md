# T36: reference-independent instability measures: specification (written before any T37 evaluation)

Status: fixed on 2026-12-27 under the research lead's approval of T36 (2026-12-27), before T37 compared any measure with an
expert-reference error. Committed before the T37 evaluation runs; later changes go into a dated section at the end. Research
prototype; nothing here is a quality-control tool or a clinical threshold.

## Question and why it matters

If the model's answer for one patient changes a lot when the crop window moves by 1 cm, or when the image is resampled
differently, is that patient's answer also more likely to be wrong? If so, instability could warn a reader without any
expert contour. This is the idea behind test-time-augmentation and perturbation-based quality control (see T35,
`docs/literature_stability_T35.md`). T25 found that crop instability of EF was larger where the basal contour already
disagreed with the expert (overlap scores). It did not compare instability with errors in volumes or EF. T37 does that,
descriptively, on the ten public pilot patients.

## Data (saved outputs only, no new inference)

- T10 geometry pilot run `runs/20261226_123933_geometry_pilot_T10`: ten public ACDC pilot patients x nine released checkpoints
  (three families x seeds 0, 1, 2); conditions `baseline`, `shift_x+10`, `shift_x-10`, `shift_y+10`, `shift_y-10` (pass-2
  window centre moved by 10 mm in-plane) and `interp_nearest` (nearest-neighbour instead of linear image resampling). All
  frames were segmented. The saved model-grid masks (`predictions_model_space/<condition>/<checkpoint>/<patient>.nii.gz`) are
  the input. Inputs are verified against the source archives before use (T14).
- The 5 mm subsampling and 5-to-8 mm conditions are not used (too few patients).

## What the measures may and may not use

- **May use:** the predicted label maps and their grids; volumes computed from them on the model grid (voxel count x voxel
  volume; LV cavity label 3, RV cavity label 1).
- **May not use:** expert masks, reference volumes or EF, reference-derived quantities (Dice against the expert, basal slices
  defined from the reference), or the diagnosis group. The code that builds the measures never receives these columns; a test
  checks that changing every reference value leaves every measure unchanged.
- **Cardiac phases.** Primary measures use end-diastole and end-systole chosen from the prediction itself: ED = frame of
  largest predicted LV cavity volume, ES = frame of smallest, for each checkpoint, condition and patient separately (the SCMR
  rule; RV at the same frames). The dataset's own ED/ES frame numbers are expert annotations of timing, so they are used only
  in secondary measures and labelled as such.

## Measures (per checkpoint x patient x ventricle, LV and RV separately)

All changes are condition minus baseline for the same checkpoint and patient, both from the T10 run, model grid.

| ID | Measure | Definition | Phases |
|---|---|---|---|
| S1 | Crop EF instability | max over the four 10 mm shifts of abs(EF change), EF points | automatic (primary) |
| S2 | Crop EDV instability | max over the four shifts of abs(EDV change), ml | automatic (primary) |
| S3 | Interpolation EF instability | abs(EF change) for nearest vs linear resampling, EF points | automatic (primary) |
| S4 | Seed disagreement | SD of baseline EF across the family's three seeds, EF points (family-level, not per checkpoint) | automatic (primary) |
| S5 | Family disagreement | range of the three family means of baseline EF, EF points (patient-level, across families) | automatic (primary) |
| S6 | Crop mask instability | 1 - min over the four shifts and over ED and ES of Dice(shifted, baseline) for the ventricle's cavity, native grid after restoration (saved T10 `agreement_with_baseline.csv`) | dataset frames (secondary) |
| S1r | Crop EF instability at dataset frames | as S1 | dataset frames (secondary; equals the T23 measure) |

Phase consistency: with automatic phases, a shift can change which frame is chosen as ED or ES. That is part of the
instability, not an error; the number of checkpoint-patient pairs where the automatic ED or ES frame changes is reported.

## Aggregation, missingness and unit

- **Unit: the patient.** Seeds are three measurements of the same patient; they are never counted as patients.
- **Seed aggregation (S1, S2, S3, S6, S1r):** per family x patient x ventricle, the mean over seeds of the per-checkpoint
  measure. Defined only if at least two of the three seeds are defined; otherwise undefined.
- **Undefined values:** a checkpoint-condition with no predicted LV cavity in any frame, or EDV = 0, gives an undefined EF and
  therefore undefined EF-based measures for that checkpoint. A missing condition file is a missing value. Neither is ever
  set to zero. S1, S2, S6 and S1r need all four shifts defined: a maximum over fewer shifts would understate instability. Counts of undefined and missing values are reported per measure.
- **Noise floor:** the largest repeat-to-repeat EF change observed on this machine (T10 vs 2026-12-25: 0.27 EF points at the
  reference frames; updated by T34 if larger) is reported beside every distribution. Patient values below it cannot be told
  apart from re-run noise and are counted.

## Evaluation plan for T37 (descriptive only)

- **Outcome:** baseline absolute error against the original ACDC expert reference, at the dataset ED/ES frames, model grid,
  per family x patient x ventricle = mean over seeds of abs(error) (the protocol's family absolute error): EF error for S1, S1r,
  S3, S4 and S6; EDV error for S2. For S5, the outcome is the mean over all nine checkpoints of abs(EF error).
- **Statistic:** Spearman rank correlation per family x ventricle (n = 10 patients), with the number of patients used. A
  positive value means more instability goes with more error. Also: of the three patients with the largest measure, how many
  are among the three with the largest error (chance expectation 0.9). No p-values, thresholds, sensitivity or AUC.
- **Comparisons:** 5 checkpoint-level measures (S1-S3, S6, S1r) x 3 families x 2 ventricles = 30, plus S4 (6) and S5 (2):
  38 correlations, uncorrected. They are not independent: the same ten patients appear in every one.
- **What would count against the idea (stated in advance):** correlations near zero or negative in most family x ventricle
  groups for S1-S3, or top-3 overlap at or below chance in most groups.
- **What a positive pattern could not show:** that instability predicts error in new patients. These ten patients were
  examined repeatedly while the idea was formed (T25), so any pattern here is hypothesis-generating only. A test would need the
  40 untouched locked patients, this specification frozen, and a separate decision by the research lead.

## Public reporting

Aggregate results only (per family x ventricle correlations, counts, distributions). Per-patient values stay in `LOCAL_*`
files in the run folder. Groups with fewer than 3 patients are suppressed in public tables.
