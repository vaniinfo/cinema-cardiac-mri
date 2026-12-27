# Specification: instability scores against matched simple baselines (T51)

Status: fixed 2026-12-27 **before** the T51 comparison was computed. Committed and pushed before the analysis script runs;
the script stops if this file has changed since that commit. Exploratory; development data only (ten public ACDC pilot
patients, held out from training but not from us); no thresholds; no clinical claim.

The lead's decision of 2026-12-27 forbids new score development. Only scores that already exist are compared:
- S1 (T36);
- Q1-Q4, S1_BF and Q5 (T42-T45; `docs/qc_scores_spec_T42_T45.md`).

## Why

In T45, the simple baselines in the held-out-seed setting came from the held-out checkpoint itself:
- B1 = predicted EDV;
- B2 = predicted EF.

The instability scores came from the other two seeds. The baselines therefore shared a prediction with the outcome and the
scores did not, so the two were not on equal terms. T51 puts them on equal terms.

## Inputs (saved; no inference)

- Per-checkpoint scores: `LOCAL_t42_checkpoint_scores.csv` of run `runs/20261227_102120_qc_scores_T42_T45`. Columns used:
  S1_crop_ef, Q1-Q4, S1_BF_crop_ef, B1_pred_edv, B2_pred_ef.
- Outcome: per-checkpoint baseline |EF error|, computed in the same way as T37/T45:
  - model grid;
  - dataset ED/ES frames;
  - original ACDC labels;
  - T10 condition `baseline`.

## Setting A: held-out seed with matched baselines (primary for T51)

For each family, ventricle and held-out seed k (3 folds):
- Every score AND every baseline is the mean of the two other seeds' checkpoint values. Both seeds are required; otherwise
  the value is missing.
- Q5 = |B2 of seed a - B2 of seed b|, using the two other seeds (unchanged).
- Outcome: |EF error| of seed k alone.
- No value from seed k enters any score or baseline. A test checks this by changing every seed-k input and showing that the
  scores and baselines do not change.

Per fold, report:
- the Spearman rho of each score and each baseline with the outcome;
- n patients, and the patients missing a score, baseline or outcome;
- for each score: rho(score) minus rho(B1) and rho(score) minus rho(B2).

Across folds: all three folds are reported, together with their mean and range. They share patients and images, so they are
never pooled into one correlation and never treated as replicates.

## Setting B: same checkpoint (secondary)

For each checkpoint (9) and ventricle:
- the score and the baseline come from that checkpoint;
- the outcome is that checkpoint's |EF error|;
- n = 10 patients.

Q5 is undefined in this setting, because it needs two other seeds. It is reported as not defined. Per family, report the
three checkpoints' rhos and their mean.

Caveat, stated with every result: in setting B, S1, S1_BF and B2 contain the same baseline prediction as the outcome
(arithmetic coupling). Q1-Q4 use the same checkpoint and images but not the baseline prediction.

## Reporting rules

- Report every score, baseline, family, ventricle, fold and checkpoint.
- Spearman rho per group: n is at most 10 patients, the correlations are uncorrected and not independent, and there are no
  p-values, AUC, thresholds or a "winner".
- What would count against the instability scores: in setting A, rho(score) at or below the matched baselines' rho in most
  groups.
- Per-patient tables are named LOCAL_* and stay local. Public files hold aggregates only.
