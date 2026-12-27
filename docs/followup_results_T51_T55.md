# Follow-up results T51-T55 (2026-12-27)

All tasks were approved by the research lead on 2026-12-27.

Scope:
- Saved outputs of the ten public ACDC pilot patients (a development set, original labels), plus synthetic fixtures and
  mock predictions.
- No new inference and no new scores.
- Aggregates only. Per-patient tables (`LOCAL_*`) stay local. Research prototype; nothing is clinically validated.

## T51: existing instability scores against matched simple baselines

The specification was pushed before computing: `docs/matched_baselines_spec_T51.md`, commit ac4b645.
Run `runs/20261227_104544_matched_baselines_T51`; script `scripts/matched_baselines.py`.

Completeness:
- 180 patient rows per setting (10 patients x 3 families x 2 ventricles x 3 folds or checkpoints).
- 0 missing outcomes, scores or baselines.
- Q5 (the EF difference between two other seeds) is undefined in the same-checkpoint setting, and is reported as such.

**Why T51 was needed.** In T45, the simple baselines were taken from the held-out checkpoint itself:
- B1 = predicted EDV;
- B2 = predicted EF.

The instability scores came from the other two seeds, so the comparison was uneven. T51 builds the baselines from the
same two seeds as the scores.

**Setting A: held-out seed, matched.** Spearman rho with the held-out seed's |EF error|. The table gives the mean of the
3 folds, with the range across folds in brackets; n = 10 patients per fold.

| | ACDC LV | ACDC RV | M&Ms LV | M&Ms RV | M&Ms-2 LV | M&Ms-2 RV |
|---|---|---|---|---|---|---|
| S1 crop EF change | 0.14 (0.13-0.15) | 0.37 (0.02-0.60) | 0.49 (0.32-0.61) | 0.60 (0.45-0.73) | 0.32 (0.12-0.62) | 0.35 (-0.04-0.59) |
| Q4 mask disagreement | -0.35 (-0.48 to -0.26) | 0.42 (0.36-0.54) | 0.81 (0.76-0.85) | 0.41 (0.31-0.48) | 0.80 (0.79-0.81) | 0.14 (-0.15-0.48) |
| B1 predicted EDV (matched) | 0.15 | -0.20 | -0.32 | -0.05 | -0.76 | -0.24 |
| B2 predicted EF (matched) | -0.32 | -0.07 | 0.42 | 0.22 | 0.76 | 0.14 |

**Folds in which a score's rho exceeded both matched baselines' rho** (out of 3):

| Score | ACDC LV / RV | M&Ms LV / RV | M&Ms-2 LV / RV |
|---|---|---|---|
| S1 | 1 / 2 | 2 / 3 | 0 / 2 |
| Q4 | 0 / 3 | 3 / 3 | 3 / 1 |

Q1-Q3 and S1_BF exceeded both baselines in 0-3 of 3 folds per group (full table in the run folder). For M&Ms-2 LV,
none of them did in any fold.

**Setting B: same checkpoint** (score, baseline and outcome all from one checkpoint; mean over the 3 checkpoints):
- S1: 0.09 (ACDC LV), 0.61 (ACDC RV), 0.47 (M&Ms LV), 0.62 (M&Ms RV), 0.40 (M&Ms-2 LV), 0.08 (M&Ms-2 RV).
- B2: -0.32, 0.11, 0.43, 0.18, 0.75, -0.07, in the same order.
- Caveat: S1, S1_BF and B2 contain the same baseline prediction as the outcome.

**Reading.**
- Building the baselines from the same two seeds as the scores barely changed them compared with T45. Their predictions
  vary little between seeds.
- No score was consistently better than the matched baselines. The instability scores led in some groups (for example
  M&Ms RV; Q4 for M&Ms LV). They did not lead for M&Ms-2 LV, where predicted EF and EDV alone were as strongly related to
  error.

**Limitation of the prespecified comparison.** The comparison uses raw rho. B1 relates to error negatively in most groups
(larger predicted ventricles had smaller errors). A direction-free comparison would therefore favour the baselines more
than the counts above suggest. This is stated, not re-analysed: changing the comparison after seeing results would be post
hoc.

**Tests.** `tests/test_t51_seed_separation.py`:
- changing any held-out-seed input (to a very large value, a very negative value, NaN or None) leaves every score and
  baseline unchanged;
- scores are means of the two other seeds;
- the outcome is seed k alone;
- a missing other seed gives a missing score, never a single-seed value.

## T52: one endpoint hierarchy

Lead decision, now in force across the protocol (section 4), the statistical plan (`docs/statistical_analysis_plan.md`
section 2), the manuscript structure and the code (`cinepipe.endpoints.ENDPOINTS`; the summaries write it as
`endpoint_hierarchy.csv`):

| Tier | Endpoints |
|---|---|
| Primary (per family) | RV EF MAE; RV whole-volume Dice at ED; RV whole-volume Dice at ES |
| Key secondary | LV EF error; LV cavity and myocardial Dice at ED and ES |
| Secondary | Volumes; LV mass; basal disagreement; joint flags; error cancellation; surface distances |
| Conditional secondary | RV reference sensitivity: reported only if permission for the refined labels is granted |
| Exploratory | Preprocessing sensitivity; instability / QC scores: only if separately approved; both need new inference |

Earlier drafts treated all Dice values and the RV EF error as co-primary, and F as primary. Those drafts are archived
unchanged. `tests/test_t52_t54.py` checks that each document lists every primary and key secondary endpoint.

## T53: one patient-indexed paired bootstrap

`cinepipe.paired_bootstrap.PatientBootstrap`:
- 10,000 draws, seed 0, over the expected patient list sorted by ID;
- one draw matrix shared by every interval in the summaries: family summaries, segmentation summaries, paired family
  differences and the conditional reference comparison;
- values are looked up by patient ID, and eligibility is applied inside each draw;
- each interval reports its effective sample size (minimum and median eligible patients per draw) and the number of
  undefined draws;
- an interval is withheld, with the reason stated, when fewer than 5 patients are eligible or more than 1% of draws are
  undefined.

`scripts/summarise_benchmark.py` now uses it. The old `bootstrap_ci` resampled each outcome separately, after removing
ineligible patients. It is kept unchanged, but unused, so earlier summaries can still be reproduced. New summaries will
give slightly different interval limits from earlier summary folders. Those folders are not edited.

**Check on saved pilot data (no inference).** I re-summarised the saved pilot re-score run (new folder
`summary_20261227_152920`). Compared with the previous summary:
- all 39 family-summary rows have identical point estimates and patient counts;
- all 39 intervals are identical too.

The intervals match because every pilot patient is eligible, and with full eligibility the shared draws reduce to the
earlier resampling. Intervals change only when some patients are ineligible, which is the case T53 addresses.

Tests (`tests/test_t53_paired_bootstrap.py`):
- reproducibility;
- independence from row order;
- one value per patient required;
- pairing kept across outcomes;
- eligibility within draws, with effective n;
- unequal missingness in pairs;
- both interval-withholding rules;
- a generic statistic;
- summaries using shared draws.

## T54: statistical plan in the lock, and a synthetic end-to-end rehearsal

- **Lock schema 4.** The lock records the sha256 of `docs/statistical_analysis_plan.md`. A changed plan refuses the run,
  and schema-3 locks are refused. Tested on synthetic roots.
- **Rehearsal.** `scripts/rehearse_benchmark.py`; run `runs/20261227_152642_benchmark_rehearsal_T54`.
  - Inputs: 8 synthetic "patients" (ellipsoid LV, myocardium and RV; not ACDC data), mock predictions (shifted and eroded
    reference labels; no model) and the real scoring and summary code.
  - Built-in problems: a recorded failure, three pairs missing without a record, an empty predicted RV at ES, and one
    patient missing two seeds of one family.
  - Lock: a temporary synthetic lock written only inside the run folder.
  - **21 of 21 checks passed:**
    - unchanged lock accepted;
    - refused on: statistical-plan drift, protocol drift, analysis-definition drift, runtime differing from pins, schema 3,
      an unapproved lock, and pilot overlap;
    - optional analysis: absent and disabled are never allowed; enabled and unchanged is allowed; spec drift is refused;
    - the real lock file stays absent;
    - all 72 expected pairs are accounted for (68 observed, 3 missing, 1 failed);
    - the empty predicted structure counts as a failure by protocol;
    - the primary RV EF MAE is reported per family with shared-bootstrap columns;
    - incomplete patients are excluded from the primary family summary (7 of 8 used);
    - the endpoint hierarchy is written.
  - The rehearsal found one defect, in my mock rather than the pipeline: it used an `error` column where the real benchmark
    writes `failure`. Fixed in the mock. That crashed first attempt was deleted, because it wrote no results. A later
    folder (152625) is marked SUPERSEDED: the final run only added the empty-structure check.
- **Gaps (not exercised):**
  - model inference (mock predictions only);
  - real archive extraction and input verification (covered separately by the T15 tests on synthetic zips);
  - the primary endpoints are spread across two summary tables (RV EF MAE in `per_family_summary`; RV Dice in
    `per_family_segmentation_summary`). A single primary-endpoint table is not produced yet;
  - the conditional secondary and the optional analyses were checked at the gate only, not run end to end.

## T55: literature

See `docs/literature_competing_T55.md`.

- Iyer & Stough (preprint, full text): spread-based flags for wrong-side EF calls are near chance on echo (AUROC 0.47-0.535).
- The 0.47 is the direct-regression **video** network's TTA spread, not a segmentation network's.
- EF errors of segmentation architectures correlate at 0.93-0.96 on echo (four architectures), and at 0.715 on ACDC MRI
  (two architectures).
- The T47 notes were corrected, with dated notes.
- No peer-reviewed cine-MRI study relating perturbation spread to per-patient EF error was found in this check.
