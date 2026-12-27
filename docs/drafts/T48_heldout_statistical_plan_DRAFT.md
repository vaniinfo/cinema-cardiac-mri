# DRAFT: statistical analysis plan for the 40 held-out ACDC patients (T48)

Status: **draft, unapproved, not executed.** Task T48 (approved by the research lead, 2026-12-27). Nothing here has been run.
Nothing here authorises a download, a lock or a run. The 40 patients (ACDC test patients not in the pilot) have not been
downloaded or examined by us (T08 paused, T11 blocked). This plan becomes binding only if the lead approves it as part of
the final protocol and creates the lock. Research prototype; not clinically validated.

## 1. Two analyses, kept apart

| | Development analyses (completed) | Held-out analyses (proposed) |
|---|---|---|
| Patients | 10 ACDC pilot patients (held out from training, NOT from us; T33) | 40 ACDC test patients, held out from training and from us |
| Role | Building and debugging methods; choosing definitions | Estimating prespecified quantities once |
| Status of results | Descriptive and exploratory; never pooled with held-out results for inference | Primary or secondary as labelled below |
| May change definitions? | Yes, until the lock | No. Any change after the lock is a reported deviation |

Any 50-patient summary is descriptive only (T11 wording). The pilot results do not set hypotheses about effect sizes or
thresholds for the held-out set.

## 2. Estimands

The patient is the unit throughout. For a checkpoint family f, a ventricle v and an outcome Y:

- **E1 (primary, accuracy).** The population mean, over ACDC-like patients, of the family's absolute EF error. The family's
  error per patient is the mean over its three seeds of |EF_pred - EF_ref|, model grid, dataset ED/ES frames, original
  ACDC labels.
  - Reported for the LV and the RV separately (6 estimands).
  - The RV EF error is the primary one (protocol section 4, outcome E).
- **E2 (primary, overlap).** The mean whole-volume Dice per structure at ED and ES (family seed mean).
- **E3 (secondary, paired family differences).** The mean of the per-patient difference in E1 between two families (3 pairs x
  2 ventricles), on patients complete in both.
- **E4 (secondary).** Signed bias; LV and RV EDV/ESV errors; LV mass error; minimum basal per-slice Dice; HD95 and mean surface
  distance (continuous only); within-family seed SD.
- **E5 (secondary, conditional on permission).** Reference-convention sensitivity (outcome F). It is reported only if the
  refined RV labels may be used and published (D-refined-labels-permission). Otherwise it is omitted, and that is stated.
- **E6 (exploratory, only if separately approved: D-instability-locked).** See section 7.

The population is "patients like the ACDC test set": one centre, 1.5/3 T, five diagnostic groups of 8. It does not stand for
clinical populations elsewhere. The released checkpoints are fixed; no training.

## 3. Outcome definitions

Definitions are those of protocol sections 4-5 at the time of the lock: phases, grids, basal region, flags and composite
rule. Automatic phase selection is reported separately from dataset-frame results. Volumes are on the model grid (primary)
and on the scan grid after restoration (secondary).

## 4. Uncertainty (patient-level, paired)

- For every estimand: point estimate and 95% percentile bootstrap interval, resampling **patients**. The seeds, ventricles
  and families of a patient stay together in each resample, so paired structure is kept.
  - 10,000 resamples, seed 0.
  - The same resample indices are used for all estimands, so intervals are mutually consistent.
- Paired family differences (E3): bootstrap of the per-patient difference.
- No p-values as primary results. The intervals are descriptive measures of precision.
- **Precision available.** With 40 patients, a Spearman correlation near 0 has an approximate 95% interval of +/- 0.32
  (Fisher z: SE = 1/sqrt(37)). A mean absolute error interval scales with SD/sqrt(40). No hypothesis test is powered; the
  analysis is estimation.
- Diagnosis groups (8 patients each) are shown descriptively. There is no subgroup inference.

## 5. Missingness and failures

- Every expected patient x checkpoint pair (40 x 9 = 360) is listed as observed, failed, missing or with an empty
  predicted structure (protocol section 6 accounting).
- Primary family summaries use patients with all three seeds observed. Patients with fewer seeds are counted and shown in a
  sensitivity summary (mean over the observed seeds, at least 2 of 3). No imputation.
- Undefined values (for example Dice of two empty masks, a minimum slice Dice with no scorable slice) are undefined: never
  0, never 1, never "false" for a flag.
- Paired comparisons use patients complete in both families. The number dropped is reported.
- A checkpoint failure counts as a failure in the results, not as missing at random. Failure counts per family are a
  reported outcome.
- If more than 10% of the 360 pairs fail or are missing, the primary summaries are reported, but labelled as possibly biased.
  The lead decides whether a protocol deviation is needed.

## 6. Multiplicity

- Primary: 6 E1 estimands (3 families x 2 ventricles) and the E2 Dice set. They are interpreted as a family of estimates,
  not tests. No claim of "better" or "equivalent" is made from them.
- Secondary and exploratory outcomes are labelled as such. Their intervals are unadjusted and are not used to declare
  differences.
- Every prespecified outcome is reported, including those that are unfavourable or inconclusive. Outcomes added after the
  lock are labelled post hoc.

## 7. Optional QC / instability analysis (only if separately approved)

This section applies only if the lead approves D-instability-locked AND enables the optional analysis in the lock
(`optional_analyses.instability`, T46). Otherwise none of it runs.

- **Frozen inputs.** `docs/instability_measures_spec_T36.md` and `docs/qc_scores_spec_T42_T45.md`, unchanged. Scores S1,
  S1_BF, Q1-Q4 and Q5; simple baselines B1 (predicted EDV) and B2 (predicted EF).
- **Primary setting for this optional analysis: held-out seed** (T44). The score comes from two seeds and the outcome is the
  third seed's |EF error|. Each seed is held out in turn. Report each fold and the mean of the three rhos. The seed-mean
  setting is secondary, because score and outcome share predictions there.
- **Estimand.** The Spearman correlation between a score and |EF error| per family and ventricle, and the difference between
  each score's rho and the best simple baseline's rho (bootstrap over patients, folds kept together).
- **What would count against the idea:** rho intervals that include 0 for most groups, or no score above the simple
  baselines.
- **Not allowed:** thresholds, AUC optimisation, a chosen "winning" score or any QC claim. A threshold could only be set in a
  later study on other data.
- **Cost.** It needs the shift conditions on 40 patients x 9 checkpoints x 4 shifts. That is new inference, which needs its
  own approval; about 1,440 inferences at about 8 s each, roughly 3.2 GPU hours on the reference machine.

## 8. Run-to-run variation

The locked run is performed once, with official settings, and all predictions are saved. The observed run-to-run range of
this machine (T34/T41; an observed maximum on selected pairs, not a tolerance) is reported beside the results. No result is
re-run to change it.

## 9. Deviations

Any departure from this plan after the lock (data problems, failures beyond section 5, code fixes) is recorded with its
date, reason and effect, and the unchanged analysis is reported beside it where possible.

## Open decisions this plan depends on

- D-protocol-v0.2: the final protocol.
- D-acdc-source: the data.
- D-refined-labels-permission: E5.
- D-instability-locked: section 7.
- D-geometry-findings: run-to-run reporting and coverage.
