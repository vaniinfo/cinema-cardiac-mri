# Follow-up analyses T21-T27 (2026-12-26): flag rules, coverage rounding, geometry sensitivity, LV mass and repeatability

Research prototype; not clinically validated. Public ACDC data only. Original expert labels only. All results are aggregate;
per-patient tables stay in the local run folders. Everything here is **exploratory**:
- ten previously examined pilot patients;
- three released checkpoints per model family;
- thresholds chosen for description, not for a decision.

Aggregate tables and figures: `docs/figures/T28/` (T28).

## Plain-English summary

- **T21: the rule for combining the three checkpoints matters a little.** We flag a patient when "EF is within 5 points of the
  expert" and "the top (basal) slice is poorly drawn". This was first counted by voting on each condition separately, then by
  requiring both conditions in the same checkpoint. Both ways gave the same answer in 14 of 18 tables. In 4 tables, one patient
  was counted by the separate vote only. The stricter joint rule is now the primary rule.
- **T22: we had described the slice-count rounding wrongly.** The rounding goes up for some stacks and down for others. Either
  way, the last 5 mm of a 5 mm stack with an odd slice count never reaches the model:
  - when the count rounds down, that slab lies outside the model grid;
  - when it rounds up, the extra model slice is centred exactly on the edge of the scan, and the resampler fills it with zeros
    or a copy of the last slice. Which one happens depends on floating-point rounding.

  For 8 mm stacks, the extra 2-4 mm beyond the scan is filled with a copy of the last slice, not with zeros as we wrote before.
- **T23: moving the crop or changing interpolation changes most patients only a little, but a few a lot.** The typical
  (median) patient changes by about 1-7 ml and 1-3 EF points. A few patients change by more than 10 ml or 5 EF points, almost always in
  the right ventricle. Moving the crop by 1 cm changed at least one checkpoint's right-ventricle EF by more than 5 points in 6 of
  10 patients. Only 2 patients reached this in at least two of a family's three checkpoints.
- **T24: the largest changes come from the top (basal) slices of the right ventricle, not from the crop edge.** None of the 20
  largest changes touched the edge of the crop window. In every one, the largest change sat in an end slice of a mask. Sometimes
  the change made the result closer to the expert, sometimes further away. So the instability is not a one-way bias.
- **T25: patients whose basal slices already disagree with the expert tend to be less stable.** This holds for EF under the
  crop shift (rank correlation -0.38 to -0.72 in all six family-ventricle groups). The pattern is weaker or mixed for volumes. Ten
  patients per group cannot establish a relationship.
- **T26: LV mass is less sensitive.** The typical change was 1-4 g, the largest patient value 8.4 g, and no patient changed by
  more than 10 g. Mass was defined for every patient and checkpoint.
- **T27: re-running the model gave identical masks, but the test missed the pairs that had varied before.** The three
  prespecified patients x three checkpoints gave bit-identical masks in all 5 repeats, with or without deterministic GPU settings.
  They were also identical to the two earlier runs. None of the pairs that had varied in T10 was in this subset, so the question
  of when and why re-runs differ is still open.

## T21: joint versus separate majority votes

Question: should a patient be flagged when "EF within 5 points" and "poor basal contour" hold in the same checkpoint, or when
each holds in most checkpoints, possibly different ones? A patient can satisfy the second rule without any single model doing
both. For example, checkpoint 1 has a good EF and a good contour, checkpoint 2 a bad EF and a bad contour, and checkpoint 3 a
good EF and a bad contour.

> **Correction (2026-12-27, T33).** The two sentences above are wrong as written; they are kept for the record. Two majorities
> of two among three checkpoints always share at least one checkpoint (2 + 2 > 3), and that shared checkpoint satisfies both
> conditions. So a patient positive by the separate rule always has at least one checkpoint doing both; the example shows this
> (checkpoint 3). The rules differ because the shared part can be a single checkpoint, and the joint rule needs two. With a
> missing or undefined vote the same holds: each majority still needs two observed positive votes. Checked exhaustively over
> every pattern of three seeds x two conditions x (true, false, missing) in `tests/test_t21_joint_votes.py`. The counts in
> this section are unaffected.

Method:
- **Joint rule (primary from now on).** Per checkpoint, apply (accurate EF) AND (minimum basal slice Dice < threshold) with
  three-valued logic: undefined stays undefined. Then take two of three observed votes.
- **Separate rule** (used in T16). Take the 2-of-3 vote on each condition, then AND them.
- Thresholds: 0.70 (primary), 0.60 and 0.80.
- Missing seeds are missing votes under both rules. Undefined values stay undefined.
- Source: the saved scores of the ten pilot patients x nine checkpoints. No inference was run.

Results:
- 90 of 90 pairs were observed. No seed was missing and no joint vote was undefined, so all 10 patients enter every table.
- The separate rule reproduces the T16 counts exactly.
- The joint rule agreed in 14 of 18 family x ventricle x threshold tables. In the other 4, it flags one patient fewer:

| Family, ventricle | Threshold | Separate rule | Joint rule |
|---|---|---|---|
| M&Ms, RV | 0.70 | 4 of 10 | 3 of 10 |
| M&Ms-2, LV | 0.60, 0.70, 0.80 | 1 of 10 | 0 of 10 |

- No discrepancy went the other way. A patient positive by the joint rule is always positive by the separate rule: two
  checkpoints with both conditions true also give majorities on each condition.

Limitations:
- With no missing seeds in the pilot, the missingness handling is exercised only by synthetic tests: split majorities, one
  missing seed, all seeds missing, undefined values.
- Ten patients.

## T22: coverage rounding, alignment, boundary fill and restored extent (synthetic)

Method:
- Synthetic axis-aligned stacks: 15, 17, 19 and 21 slices at 5 mm; 8-13 slices at 8 mm; 10 mm controls. The official
  `model_grid` was used unchanged.
- "Floor" and "ceil" slice counts were computed as hypothetical comparisons only.
- Four checks:
  - **alignment**: whether the first slab edges coincide;
  - **boundary fill**: the value the linear resampler puts in each model slice;
  - **restored extent**: native slices that get no prediction after nearest-neighbour restoration;
  - **volumes**: of a cylinder filling every native slice.
- The edge-fill test was repeated in 40 random oblique orientations.

| Native stack | Model slices (official) | Coverage change | Last model slice | Native data lost |
|---|---|---|---|---|
| 15 x 5 mm (75 mm) | 8 (rounded up) | +5 mm | centred on the scan edge: **zero-filled** (axis-aligned); zero in 25 of 40 oblique grids, else a copy | last 5 mm (restored from the empty slice) |
| 17 x 5 mm (85 mm) | 8 (rounded down) | -5 mm | inside the scan | last 5 mm (outside the model grid) |
| 19 x 5 mm (95 mm) | 10 (rounded up) | +5 mm | as for 15 slices; zero in 27 of 40 oblique grids | last 5 mm |
| 21 x 5 mm (105 mm) | 10 (rounded down) | -5 mm | inside the scan | last 5 mm |
| 11 x 8 mm (88 mm) | 9 | +2 mm | inside the last native slab: **copy of the last slice** (edge value held), not zero | none; model-grid volume +2.3% for the cylinder |
| 12 x 8 mm (96 mm) | 10 | +4 mm | copy of the last slice | none; model-grid volume +4.2% |
| 9 x 8 mm (72 mm) | 7 | -2 mm | inside the scan | none |
| 10 x 8 mm (80 mm) | 8 | 0 | inside the scan | none |
| 8 or 13 x 8 mm | 6 / 10 | -4 mm | inside the scan | one whole 8 mm native slice gets no prediction |
| 10 mm stacks | equal | 0 | - | none |

- First slab edges were aligned in every case.
- **Corrections.**
  - The readiness checklist (E4) said "an odd number of 5 mm slices loses one end slice". The rounding goes both ways, but the
    last 5 mm is lost in both directions, for different reasons.
  - The T10 report said the 8 mm overhang was "filled with zeros". It is a copy of the last slice.
  - Both documents are corrected and the corrections are dated.
- This matters for real 8 mm stacks: the model grid can count up to 4 mm of copied edge data, or drop a whole 8 mm slice, depending
  only on how many slices the stack has. It is a hypothesis for our 8 mm data. The pilot has no real 8 mm stack.
- Official preprocessing was not changed. Any change is a lead decision (D-geometry-findings (b)).

## T23: patient-level distributions of the crop and interpolation changes

Method:
- Change = condition minus baseline for the same checkpoint and patient, both from the T10 run, on the model grid.
- Crop: per checkpoint, the worst of the four 10 mm shifts. The directions are not averaged, because any direction is an equally
  plausible crop.
- Interpolation: nearest-neighbour versus linear image resampling.
- Per patient: the mean over a family's three seeds of the per-checkpoint |change|. Recurrence: the number of seeds above a
  threshold, with "2 of 3" needing two observed seeds.
- "Exceeding" means strictly greater than. A patient counts once.
- All 10 patients x 3 families x 3 seeds were observed for every condition.

Median (IQR) of the patient-level |change|, and the largest patient value:

| Outcome | Crop: ACDC | Crop: M&Ms | Crop: M&Ms-2 | Interp: ACDC | Interp: M&Ms | Interp: M&Ms-2 |
|---|---|---|---|---|---|---|
| LV EDV (ml) | 0.9 (0.7-1.3); 2.7 | 0.9 (0.7-1.0); 2.1 | 0.8 (0.7-1.0); 2.1 | 1.0 (0.5-1.3); 8.3 | 1.9 (1.3-3.3); 11.2 | 1.0 (0.6-1.8); 5.1 |
| LV ESV (ml) | 1.2 (0.9-1.7); 7.8 | 1.0 (0.8-2.2); 3.3 | 1.2 (1.0-1.7); 8.6 | 1.7 (1.2-2.8); 8.8 | 2.6 (1.5-3.5); 11.4 | 1.6 (1.0-2.8); 6.4 |
| LV EF (points) | 0.7 (0.4-1.1); 5.0 | 0.8 (0.6-1.3); 2.4 | 1.0 (0.5-1.2); 3.4 | 0.9 (0.6-1.6); 2.4 | 0.9 (0.5-1.5); 3.8 | 0.7 (0.4-1.4); 4.5 |
| RV EDV (ml) | 1.7 (1.3-4.4); 18.9 | 4.7 (2.6-5.5); 6.5 | 1.4 (1.0-1.8); 9.3 | 1.7 (0.8-2.9); 10.2 | 7.0 (6.0-7.9); 23.1 | 3.4 (1.0-5.3); 10.6 |
| RV ESV (ml) | 3.2 (1.5-3.9); 18.2 | 1.7 (1.4-2.4); 4.3 | 1.6 (1.1-1.9); 8.6 | 2.3 (1.0-3.6); 11.4 | 4.4 (2.8-9.4); 13.9 | 2.7 (1.2-7.2); 11.4 |
| RV EF (points) | 2.9 (1.5-5.3); 8.4 | 2.3 (1.7-2.6); 4.6 | 1.4 (1.0-2.8); 8.2 | 2.5 (0.8-3.4); 4.2 | 1.5 (1.3-3.2); 9.9 | 1.7 (1.0-2.8); 5.7 |

Unique patients, any family, above exploratory thresholds: seed mean / any seed / at least 2 of 3 seeds of one family.

| Factor | Outcome | > 5 EF points | > 10 EF points | > 10 ml | > 20 ml | > 30 ml |
|---|---|---|---|---|---|---|
| Crop | LV EF | 1 / 2 / 1 | 0 / 0 / 0 | | | |
| Crop | RV EF | 3 / 6 / 2 | 0 / 3 / 0 | | | |
| Crop | RV EDV | | | 1 / 3 / 2 | 0 / 1 / 0 | 0 / 1 / 0 |
| Crop | RV ESV | | | 2 / 3 / 2 | 0 / 1 / 0 | 0 / 1 / 0 |
| Crop | LV EDV / LV ESV | | | 0 / 0 / 0 ; 0 / 2 / 1 | 0 | 0 |
| Interp | RV EF | 2 / 6 / 2 | 0 / 2 / 0 | | | |
| Interp | RV EDV | | | 3 / 7 / 2 | 2 / 3 / 1 | 0 / 1 / 0 |
| Interp | RV ESV | | | 2 / 5 / 3 | 0 / 1 / 0 | 0 |
| Interp | LV EF | 0 / 2 / 1 | 0 | | | |
| Interp | LV EDV / LV ESV | | | 1 / 1 / 1 ; 1 / 2 / 1 | 0 | 0 |

- The interpolation change has a direction. The median signed change for the M&Ms family's RV EDV was -7.0 ml, and the patient
  IQR of the absolute change (6.0-7.9 ml) shows this applies to most patients, not a few.
- Crop changes had no consistent sign: the median signed change was within about ±1.1 ml or EF point.
- No crop direction dominated. Each of the four directions was the worst one in 13-30 of the 90 checkpoint-patient pairs per
  outcome.
- These changes include run-to-run noise, at most 0.44 ml and 0.27 EF points at the measured frames (T10).

## T24: the largest changes, examined in the saved masks

Method:
- The ten largest checkpoint-level volume changes (ml) and the ten largest EF changes (points), crop and interpolation together.
- For each change, we checked:
  - edge contact at the relevant phase;
  - the phase: ED/ES for volumes, and for EF the phase with the larger relative volume change;
  - the region (basal, mid, apical) of the scan-grid volume change;
  - the model-grid slice with the largest change in the saved predictions, and where it lies relative to the expert mask;
  - whether the error against the expert mask and the Dice score improved or worsened.

| | 10 largest volume changes (18.3-36.0 ml) | 10 largest EF changes (9.8-12.8 points) |
|---|---|---|
| Ventricle | all RV (8 EDV, 2 ESV) | all RV |
| Unique patients / checkpoints | 3 / 6 | 4 / 6 |
| Condition | 6 interpolation, 4 crop | 3 interpolation, 7 crop |
| Edge contact (condition / baseline) | 0 / 0 | 0 / 0 |
| Region of the largest change | 6 basal, 1 mid, 3 apical | 10 basal |
| Largest slice change at an end slice of a mask | 10 | 10 |
| Share of the absolute change in one slice (median) | 78% | 89% |
| Slices added or removed | 6 | 3 |
| Error vs expert improves / worsens | 4 / 6 | 7 / 3 |
| Dice vs expert improves / worsens | 4 / 6 | 5 / 5 |

- Cutting off part of the heart at the crop edge does not explain the large changes.
- They come from one end slice, usually the most basal right-ventricle slice. The model there changes its mind about how much
  ventricle to draw, or whether to draw any.
- In 2 of 10 EF events, the EF moved closer to the expert while the contour overlap (Dice) got worse. EF agreement and contour
  agreement can disagree, as in T16.
- Limitation: 20 events from 3-4 patients. The "region" uses the protocol's 20 mm basal and apical slabs, and the slice position
  uses the expert mask's extent. The two classifications differed for one event.

## T25: instability against basal disagreement, regional and ED-ES cancellation (descriptive)

Method:
- Per family x ventricle (n = 10 patients each), Spearman rank correlation between the T23 patient-level instability (crop and
  interpolation; EF, EDV, ESV) and baseline properties. All baseline properties come from the same T10 run, seed means:
  - minimum basal slice Dice;
  - number of basal slices labelled by only one of model and expert;
  - slice and between-region cancellation;
  - ED-ES cancellation;
  - mean Dice.

Results:
- **Crop EF instability vs minimum basal slice Dice:** negative in all six groups (rho -0.38 to -0.72). The less the basal
  contour agreed with the expert, the more EF moved when the crop moved.
- **Crop EF instability vs one-sided basal slices:** positive in five of six groups (+0.41 to +0.73; ACDC RV -0.40).
- **Interpolation EF instability vs minimum basal Dice:** negative for the LV (-0.42 to -0.84); near zero for the RV (-0.33 to
  +0.17).
- **Volume instability:** relations were weak or inconsistent in sign across families.
- **Regional and ED-ES cancellation:** no consistent relation with instability. The largest values were for RV interpolation
  instability vs ED-ES cancellation (M&Ms: +0.75 for EF, +0.88 for ESV; M&Ms-2: +0.81 for EF).
- **By the T21 joint flag (0.70):** groups with fewer than 3 positive patients are suppressed in the public table. M&Ms RV: the
  three flagged patients had a median crop EF change of 3.1 points, vs 1.8 for the seven unflagged.
- 216 correlations (6 instability measures x 6 properties x 6 groups) on 10 patients each, without correction. Some of these will be large by chance. These are descriptions
  that suggest where to look, not evidence of a relationship.

## T26: LV mass

Method:
- LV mass = ED myocardium volume x 1.05 g/ml, at the dataset ED frame.
- The prediction is measured on the model grid and the reference on the native grid.
- Mass was defined in 90 of 90 pairs for every condition.

Results:
- **Crop:** median patient change 1.2-1.8 g; largest patient 8.0 g (M&Ms-2); largest single checkpoint 9.3 g.
- **Interpolation:** median 1.6-4.0 g; largest patient 8.4 g; largest single checkpoint 9.8 g. M&Ms-2 lost mass consistently
  (median signed change -4.0 g).
- No patient changed by more than 10 g, in any seed or family.
- **Error against the expert** (mean absolute, baseline): ACDC 8.2 g, M&Ms 13.8 g, M&Ms-2 8.8 g. The M&Ms family over-estimates
  (median signed +12.1 g).
  - Crop shifts changed these means by at most about 0.7 g.
  - Nearest interpolation raised the M&Ms-2 mean to 11.8 g.
- **Grid effects:**
  - prediction mass on the scan grid minus the model grid: mean 0.05 g, largest 1.8 g;
  - expert mass on the model grid minus native: median 0.0 g, largest 3.4 g.
- **5 mm case study (one patient):**
  - the even and odd slice subsets moved the expert's own mass by +3.2% and -3.2%;
  - the models' mass changed by -6.2 to +3.8 g across conditions and checkpoints.
- Limitations:
  - ED only. Neither ES mass nor the average of ED and ES is computed.
  - The 1.05 g/ml density is a convention, not a measurement.
  - Papillary muscles follow the ACDC labelling convention (part of the cavity).

## T27: limited repeatability study

Prespecified in `docs/repeatability_prespec_T27.md` (commit b0dd7cd, pushed before the run).

Run: `runs/20261226_153110_repeatability_T27` (local). Setup:
- 3 public pilot patients (first three by ID) x 3 checkpoints (seed 0 of each family) x 5 repeats x 2 settings = 90 two-pass
  inferences, 0 failures.
- RTX 3090, PyTorch 2.11.0+cu128, CUDA 12.8, cuDNN 9.19.
- Inference time: 287.6 s (official) and 298.8 s (deterministic). The median per inference was 6.32 s vs 6.62 s, so
  deterministic mode was about 5% slower. Wall time was about 11 minutes for both settings.

| | Official setting (primary) | Deterministic setting |
|---|---|---|
| Pairs whose 5 repeats are all bit-identical | 9 of 9 | 9 of 9 |
| Repeat comparisons identical (vs repeat 1) | 36 of 36 | 36 of 36 |
| Window centre moved between repeats | 0 | 0 |
| Largest range across repeats: LV/RV EDV, ESV, EF, LV mass | 0 (all) | 0 (all) |
| Repeat 1 identical to the T10 baseline / to the 2026-12-25 predictions | 9 / 9 | 9 / 9 |
| Deterministic repeat 1 vs official repeat 1 | 9 of 9 bit-identical | |
| Errors or determinism warnings | none | none (no warn-only fallback was needed) |

What this shows and does not show:
- **For these nine pairs, inference was fully repeatable** on this machine: across 12 runs over two days, in both settings,
  the masks were identical to the last voxel. The deterministic setting produced exactly the same masks as the official one.
  On these pairs, therefore, it neither changed the results nor removed any variation, because there was none to remove.
- **The subset did not contain any pair that was non-identical in T10.** The 13 pairs that differed between the 2026-12-25 run
  and T10 involve 4 other pilot patients. All three seed-0 checkpoints used here varied on some of those patients (4 of the 13 pairs).
  The subset was chosen by patient ID before the run, as prespecified, so this is chance, not selection. As a result, T27
  cannot say whether the T10 differences recur, or whether deterministic settings remove them.
  - The 13 pairs differed in 1-2 non-reference frames, except 2 pairs where every frame differed, because a change moved the
    pass-2 window.
  - The prespecification forbids extending the study without a new lead decision. A targeted repeat on the 13 pairs is listed
    as a proposal.
- **A setting detail found during the run.** `CUBLAS_WORKSPACE_CONFIG=:4096:8` was set in the official setting as well. MONAI,
  imported by CineMA, sets it at import time (`monai/utils/misc.py`), so every earlier run also had it. The two settings
  therefore differed only in `torch.use_deterministic_algorithms(True)` and `cudnn.deterministic = True`. The
  prespecification described the official setting as "PyTorch defaults", which is incomplete on this point. It is not edited;
  this note records the correction.
- **No universal tolerance follows.** This is nine pairs on one GPU, driver and software build. The run-to-run differences seen
  in T10 remain the only measured non-determinism: at most 0.44 ml and 0.27 EF points at the reference frames.

## T29: draft requests (not sent)

- `docs/drafts/T29_request_acdc_access_DRAFT.md`: to the ACDC organisers, about the server outage and an official route to the
  unchanged test archives.
- `docs/drafts/T29_request_refined_rv_labels_permission_DRAFT.md`: to the authors of the refined RV labels, asking for use and
  publication permission.

Neither has been sent. Both need the lead's approval (D-acdc-source, D-refined-labels-permission) and the sender's details.

## Reproduce

- **T21:** `"$PY" -I scripts/flag_rule_comparison.py --run runs/<rescore run>`. Source:
  `runs/20261226_091818_public_benchmark_pilot_rescore_original`; output `runs/20261226_152234_..._flag_rules_T21`.
- **T22:** `"$PY" -I scripts/coverage_rounding_check.py`. Synthetic data; output `runs/20261226_152434_coverage_rounding_T22`.
- **T23-T26:** `"$PY" -I scripts/geometry_followup.py --run runs/<T10 run> --t21 runs/<T21 run>`. Output
  `runs/20261226_152832_geometry_followup_T23_T26`. Two earlier runs of the same script are marked superseded. They have the same
  numbers; the final run adds a table and suppresses small groups.
- **T27:** `"$PY" -I scripts/repeatability_pilot.py`.
- **T28:** `"$PY" -I scripts/aggregate_figures.py ... --publish`.
