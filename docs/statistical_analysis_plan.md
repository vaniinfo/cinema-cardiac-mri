# Statistical analysis plan: held-out ACDC benchmark (draft 1.0)

**Status: draft, 2026-12-27 (T52, T53, T56). Unapproved, unlocked, not executed.** This document supersedes
`docs/drafts/T48_heldout_statistical_plan_DRAFT.md`, which is kept unchanged as the earlier draft.

The lock (protocol section 0) records this file's sha256, so any edit after locking refuses the run. Where this plan and the
protocol differ, the protocol applies, and the difference is a defect to be fixed before locking. Research prototype; not
clinically validated.

## 1. Development and held-out analyses are kept apart

| | Development (completed) | Held-out (proposed) |
|---|---|---|
| Patients | 10 ACDC pilot patients. Held out from training, not from us. | 40 ACDC test patients. Held out from training and from us; not yet downloaded. |
| Purpose | Building and debugging methods; fixing definitions | Estimating the prespecified endpoints once |
| Results | Descriptive development results; never pooled with held-out results for inference | Primary, key secondary, secondary or exploratory, as labelled below |

Any 50-patient summary is descriptive only.

## 2. Endpoint hierarchy (T52; machine-readable: `cinepipe.endpoints.ENDPOINTS`)

All endpoints are per checkpoint family (ACDC, M&Ms, M&Ms-2). A family's value per patient is the mean over its three seeds.

Unless stated otherwise:
- errors are measured on the model grid, at the dataset ED/ES frames, against the original ACDC labels;
- Dice is whole-volume Dice on the scan grid.

| Tier | Endpoint | Patient value | Summary |
|---|---|---|---|
| Primary | RV EF MAE | mean over seeds of \|RV EF error\| | mean over patients, percentage points |
| Primary | RV Dice at ED | mean over seeds | mean over patients |
| Primary | RV Dice at ES | mean over seeds | mean over patients |
| Key secondary | LV EF MAE | mean over seeds of \|LV EF error\| | mean over patients; signed bias beside it |
| Key secondary | LV cavity Dice at ED and ES; myocardial Dice at ED and ES | mean over seeds | mean over patients |
| Secondary | LV/RV EDV and ESV errors; LV mass error; basal disagreement; joint composite flags; error cancellation; HD95 and mean surface distance | protocol sections 4-6 | protocol section 6 |
| Conditional secondary | RV reference sensitivity (original vs refined RV labels) | protocol section 6 (one complete cohort) | paired change and ranking |
| Exploratory | Preprocessing sensitivity; reference-free instability / QC scores | frozen specifications | descriptive |

Conditions:
- **Conditional secondary.** Reported only if usage and publication permission for the refined labels is granted
  (D-refined-labels-permission). Otherwise it is omitted, and the omission is stated.
- **Exploratory.** Run only if separately approved. Both analyses need new inference, which is not authorised now.
  Exploratory results never support a primary claim.

The population is patients like the ACDC test set: one centre, five diagnostic groups of eight. It is not a clinical
population elsewhere.

## 3. Estimation and uncertainty (T53; `cinepipe.paired_bootstrap`)

- **Point estimates.** The summaries above, computed on the observed patients.
- **Intervals.** One patient-indexed bootstrap:
  - 10,000 draws, seed 0, with replacement, over the **expected** patient list sorted by ID.
  - The same draw matrix is used for every interval: all endpoints, all families, paired family differences and the
    conditional reference comparison. Pairing across outcomes and families is therefore kept.
  - A patient drawn twice counts twice everywhere.
  - Values are looked up by patient ID, so the order of input rows cannot change a result.
- **Eligibility inside each draw.** A drawn patient contributes only where its value is defined. For a paired difference, it
  must be defined for both members. Ineligible patients are never removed before drawing.
- **Interval rule.** The 2.5th and 97.5th percentiles over defined draws. The interval is withheld, with the reason stated,
  when:
  - fewer than 5 patients are eligible in the observed data; or
  - more than 1% of draws are undefined.
- **What every result reports.**
  - the estimate and the eligible n;
  - the effective sample size: the number of eligible patients in each bootstrap draw, repeats counted (its minimum and
    median over draws);
  - the number of undefined draws.
- **Fold-based statistics.** For example, the optional held-out-seed analysis: statistics are computed inside each draw on
  the drawn patients (`PatientBootstrap.generic`), and folds are never treated as independent replicates.
- **No p-values as primary results.** The intervals describe precision. With 40 patients, a Spearman correlation near 0 has
  an approximate 95% interval of +/- 0.32.

## 4. Missingness, failures and accounting

- Every expected patient x checkpoint pair (40 x 9 = 360) is listed as observed, failed, missing, or with an empty predicted
  structure.
- Primary family summaries use patients with all three seeds observed. In the bootstrap, incomplete patients stay in the
  draws and are ineligible. Patients with fewer seeds are counted, and shown in a sensitivity summary (at least 2 of 3
  seeds).
- No imputation. Undefined values stay undefined: never 0, never 1, never "false".
- A checkpoint failure is a result (failure counts per family), not missing at random.
- If more than 10% of pairs fail or are missing, results are labelled as possibly biased, and the lead decides whether a
  deviation is needed.

## 5. Multiplicity

- Primary: three endpoints x three families. They are interpreted together, as estimates. No claim of "better" or
  "equivalent" is made.
- Key secondary and secondary endpoints are labelled as such. Their intervals are unadjusted and are not used to declare
  differences.
- Every prespecified endpoint is reported. Anything added after the lock is labelled post hoc.

## 6. Optional analyses (only if separately approved; not authorised)

- **Instability / QC.** Uses the frozen specifications `docs/instability_measures_spec_T36.md`,
  `docs/qc_scores_spec_T42_T45.md` and `docs/matched_baselines_spec_T51.md`.
  - Primary setting: held-out seed, with scores and matched baselines both taken from the two other seeds.
  - The lock must enable the analysis by name (T46).
  - No thresholds and no winner.
  - It would need about 1,440 new inferences (about 3.2 GPU hours).
- **Preprocessing sensitivity.** Protocol section 6. It needs new inference and its own approval.

## 7. Run-to-run variation and deviations

- The locked run is done once, with the official settings, and every prediction is saved.
- The observed run-to-run range of this machine is reported beside the results. It is an observed maximum on selected
  pairs, not a tolerance.
- No result is re-run to change it.
- Every deviation after the lock is recorded with its date, reason and effect.

## Open decisions this plan depends on

- D-protocol-v0.2: the protocol and this plan.
- D-acdc-source: the data.
- D-refined-labels-permission: the conditional secondary endpoint.
- D-instability-locked: the optional analysis.
- D-geometry-findings: run-to-run reporting and coverage.
