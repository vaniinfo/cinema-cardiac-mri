# Protocol: nine-checkpoint public benchmark, RV reference sensitivity and geometry experiments (ACDC)

Version 0.7, 2026-12-27. **Status: DRAFT FOR REVIEW, not approved, not locked.** v0.7 revises v0.6 under tasks T51-T56
(approved by the research lead on 2026-12-27; evidence in `docs/followup_results_T51_T55.md`; statistical analysis plan
`docs/statistical_analysis_plan.md` (draft 1.0, hashed by the lock); readiness report `docs/readiness_report_v0.7.md`; v0.6 is
archived verbatim in `docs/protocol_versions/protocol_public_benchmark_v0.6.md`). v0.6 revised v0.5 under tasks T41-T50
(approved by the research lead on 2026-12-27; evidence in `docs/followup_results_T41_T46.md`; readiness report
`docs/readiness_report_v0.6.md`; draft statistical plan `docs/drafts/T48_heldout_statistical_plan_DRAFT.md`; v0.5 is archived
verbatim in `docs/protocol_versions/protocol_public_benchmark_v0.5.md`). v0.5 revised v0.4 under tasks T31-T40
(evidence in `docs/followup_results_T31_T37.md`; v0.4 is archived verbatim in
`docs/protocol_versions/protocol_public_benchmark_v0.4.md`). v0.4 revised v0.3 under tasks T21-T30 (evidence in
`docs/followup_results_T21_T27.md`); v0.3 revised v0.2 under T12-T20,
v0.2 revised v0.1 under T01-T07; see `NEXT_STEPS.md`. Readiness checklist for the locked
run: `docs/benchmark_readiness_checklist.md`. The locked evaluation (40 unseen cases) runs only after the
research lead approves this document and creates the lock file (`configs/public_benchmark_lock.json`; contents in section 0).
Any edit after locking changes a hash and the code refuses to run; amendments get a new version number and a change-log entry.
Inference only. No training or fine-tuning. Research prototype; nothing here is clinical validation.

## 0. Lock (v0.2, T07; inputs added in v0.3, T14; code closure and environment added in v0.5, T31)
The lock fixes everything that could change a result without changing this text. It records: this file's sha256; the locked
cohort (patient list and the sha256 of each unchanged source zip); the pilot patient list (the locked cohort must not overlap
it); the sha256 of the scoring and summary code and of the preprocessing/inference code; for each of the nine checkpoints its
Hugging Face revision, weights sha256 and config-file sha256; the reference label versions (original masks via the cohort zips;
refined labels by source and per-file sha256); the analysis definitions of section 5 (`cinepipe.benchmark.ANALYSIS_DEFINITIONS`);
and who approved it and when. Before the locked run every field is recomputed and compared; any drift, a missing field, an
unapproved lock or a v0.1 (protocol-hash-only) lock refuses the run (`cinepipe.benchmark_lock`). The research lead creates the
lock; the analysis code never does.
- **Analysis-code closure and environment (v0.5, T31; lock schema 3):** the two hand-written file lists of v0.2 missed modules
  that change results (e.g. `benchmark_relations.py`, which now computes the composite flags, and `series_analysis.py`). The lock
  therefore also records the sha256 of every project file reachable by import from the benchmark entry points
  (`public_benchmark.py`, `rescore_benchmark.py`, `summarise_benchmark.py`; static reading of imports plus scripts loaded by
  file path) and of the environment pins (`configs/constraints.txt`, `configs/requirements-extra.txt`, `scripts/setup_env.sh`
  with the pinned upstream CineMA commit, `pyproject.toml`). A new or changed analysis dependency, or a changed pin, refuses
  the run; schema-2 locks are refused. Third-party packages are fixed by the pins, not hashed file by file.
- **Statistical plan in the lock (v0.7, T54; lock schema 4):** the lock also records the sha256 of
  `docs/statistical_analysis_plan.md`; an edited plan refuses the run, and schema-3 locks are refused. The endpoint hierarchy
  (`cinepipe.endpoints`) is part of the hashed analysis-code closure. The full chain (lock, scoring, failures, missingness,
  optional-analysis gates, summaries) was rehearsed with synthetic patients, mock predictions and temporary synthetic locks
  only (T54; `scripts/rehearse_benchmark.py`); gaps are listed in `docs/followup_results_T51_T55.md`.
- **Runtime and optional analyses (v0.6, T46; tested on synthetic fixtures only):** the run is also refused if any installed
  package differs from an exact pin in the environment files (hashing the pin files alone cannot detect a drifted
  environment). Optional analyses (the instability measures of section 6) are disabled unless the lock enables them by name
  and records the sha256 of their specification files and of the import closure of their scripts; drift in either refuses the
  run, and an absent or disabled analysis is never run. Enabling one is a separate lead decision (D-instability-locked).
- **Input verification (v0.3, T14):** after the lock check and before any inference, every unpacked patient folder is compared
  file by file (sha256) with the kept members of its locked source zip (images, masks, Info.cfg); a missing (partial), altered or
  extra (stale) file refuses the run. A patient without a folder is unpacked afresh into a new folder and verified. An existing
  folder is never trusted on its own (`cinepipe.input_verification`; the module is part of the locked preprocessing code). The
  verification record (per patient: verified or freshly extracted; zip sha256) goes into the run manifest.

## 1. Questions
- E (benchmark): how accurately do the nine released CineMA SAX checkpoints (ACDC, M&Ms, M&Ms-2 x seeds 0, 1, 2), applied unchanged,
  segment and measure the LV, RV and myocardium on the 40 ACDC test patients that we have not yet examined (the locked set,
  section 2); how much do seeds and training datasets differ? All 50 test patients are held out from training by the authors'
  split; only the 40 are also untouched by our own method development.
- F (RV reference sensitivity; reframed in v0.2, T05): how much do each family's RV error estimates, and the ranking of the three
  families, change when the RV reference is the original ACDC masks rather than the RVOT-inclusive refined masks (Zhao 2024)?
  All three training datasets state the same written annotation SOP (section 8), so F does **not** test whether the families
  learned different conventions. It measures how much a benchmark conclusion depends on the choice of expert reference.
- G (geometry, later; separate approval of the design in section 9 before any model run): how sensitive are predictions and
  volumes to slice spacing, interpolation, window position and the grid on which volumes are measured.
- H (anatomy vs function): how often accurate EF coexists with large volume or local basal contour errors, and whether basal,
  mid and apical slice errors cancel.

## 2. Data
- ACDC official test set, patients 101-150 (Bernard 2018; CC BY-NC-SA 4.0; non-commercial research). Held out from all three
  checkpoint families: the ACDC checkpoint trains on patients 001-100 only (upstream `cinema/segmentation/acdc/train.py`: two per
  diagnosis group as validation, testing folder never loaded); M&Ms and M&Ms-2 contain no ACDC (Dijon) data; UK Biobank
  pre-training contains no ACDC data. Subject overlap between M&Ms and M&Ms-2 is unconfirmed but irrelevant for ACDC testing.
- Pilot set (previously examined 2026-11-29): the first two patients by ID in each of the five diagnosis groups (10 patients). Used
  only for implementation verification. **Not part of the locked evaluation**; any combined 50-patient summary is descriptive only.
  "Held out" has two meanings here, kept apart in every document (v0.5, T33): the pilot patients are held out from *training*
  (authors' split) but are not held out from *us*: every analysis, flag definition and threshold since 2026-11-29 was developed
  or checked on them, so pilot results are development results, not an independent evaluation. Only the 40 locked patients
  are held out in both senses.
- Locked set: the other 40 test patients (eight per diagnosis group). Their images and masks have not been opened by the
  assistant or any model. Source: the official ACDC server only (`scripts/fetch_acdc_testing.py`); integrity by sha256. The
  server has been unreachable since 2026-12-25; access options, provenance requirements and open permissions are in
  `docs/acdc_access.md` (T19). An unofficial or preprocessed copy is not acceptable without a recorded decision (D-acdc-source);
  CineMA's preprocessed ACDC copy is excluded because its crop uses the expert LV mask.
- References: (1) original ACDC expert masks at the dataset ED and ES frames; (2) Zhao 2024 refined labels (RV re-annotated at
  the base incl. RVOT, "under the guidance of an expert cardiologist"; LV and myocardium unchanged, checked voxel-wise for every
  case at load). Both have the same grid as the images (checked). Results against (2) are not published until usage and
  publication permissions are clarified (decision D-refined-labels-permission).

## 3. Model application
- Checkpoints at HF revision b1251ee5, sha256 verified at load. Two-pass inference identical to the 2026-11-29 pilot
  (`scripts/public_reference_pilot.py`): linear resampling to 1 x 1 x 10 mm, 192 x 192 window centred first on the field of
  view, then on the pass-1 LV + myocardium centroid; no reference mask used; stored slice order. All frames segmented.
- Outputs kept apart: model-space masks (`predictions_model_space/`) and nearest-neighbour native restorations
  (`predictions_native_nn/`). No ensembling, no post-processing.
- Before the locked run: seed-0 predictions on the pilot set must reproduce the 2026-11-29 pilot (done 2026-12-25: 28/30 identical
  masks, the two differences in non-reference frames), and re-scoring saved pilot predictions with the v0.2 code must reproduce
  every v0.1 metric (done 2026-12-26, T09: all 90 pairs, differences only at floating-point rounding).
- **Repeatability (v0.4, T27; pilot evidence, not a tolerance):** official settings (PyTorch defaults plus
  `CUBLAS_WORKSPACE_CONFIG=:4096:8`, which MONAI sets on import) remain primary. In a prespecified study of 9 pairs x 5 repeats,
  official and deterministic settings both gave bit-identical masks; T10 showed 13 of 90 pairs differing between runs on other
  patients. Whether the locked run uses deterministic settings, and what tolerance applies, is a lead decision
  (D-geometry-findings (a)); the setting used is recorded in the run manifest.
- **Targeted repeatability (v0.5, T34; prespecified, 13 selected pairs x 5 repeats x 2 settings):** the pairs that had varied
  vary within one session too (10 of 13 not fully repeatable), and PyTorch's deterministic settings did not remove it. Size:
  at most 0.27 EF points, 0.44 ml and 0.4 g (observed maxima, not tolerances). Corrected by T41 (native-grid comparison of
  all repeat pairs): differences reach the ED/ES reference frames in every comparison whose pass-2 window moved (by
  <= 0.003 mm; 22 of 130 comparisons, 4 of 13 pairs, both settings), and all volume/EF variation came from those 4 pairs;
  with an unchanged window no reference frame differed (108 comparisons). Because deterministic settings do not give bit-identical results on this machine, the
  locked run cannot rely on bit-identical re-runs. Proposed for the lead (not adopted): keep the official settings, run once,
  save all predictions, report the observed run-to-run range of this machine beside results (an observed maximum on selected
  pairs, not a validated tolerance), and never re-run to change a result.

## 4. Outcomes and endpoint hierarchy (per patient, per checkpoint family; hierarchy reconciled in v0.7, T52)
One hierarchy is used in this protocol, the statistical analysis plan (`docs/statistical_analysis_plan.md`) and the manuscript;
its machine-readable form is `cinepipe.endpoints.ENDPOINTS`. Family value per patient = mean over its three seeds (section 6).
Errors on the model grid at the dataset ED/ES frames against the original ACDC labels; Dice = whole-volume Dice on the scan grid.

| Tier | Endpoints (per family) |
|---|---|
| Primary | RV EF mean absolute error (MAE, percentage points); RV whole-volume Dice at ED; RV whole-volume Dice at ES |
| Key secondary | LV EF error (MAE; signed bias reported beside it); LV cavity Dice at ED and ES; myocardial Dice at ED and ES |
| Secondary | LV and RV EDV and ESV errors (signed and absolute, ml); LV mass error (1.05 g/ml; ACDC includes papillary muscles in the cavity, so mass excludes them in both reference and prediction); basal disagreement (minimum basal per-slice Dice, section 5; basal, mid and apical signed volume errors; most basal slice containing RV); joint composite flags (section 5); error cancellation (slice, regional, ED-ES and cross-seed; section 6); HD95 and symmetric mean surface distance (mm, 3D, scan grid; continuous only) |
| Conditional secondary | RV reference sensitivity (F): change between the original and refined RV references in each family's RV EDV, ESV and EF error, basal RV Dice and volume error, and the family ranking. Reported only if usage and publication permission for the refined labels is granted (D-refined-labels-permission); otherwise omitted, and the omission is stated |
| Exploratory | Preprocessing sensitivity (G, section 9) and reference-free instability / QC scores (section 6). Only if separately approved; both need new inference on the locked cohort; never used to support a primary claim |

v0.6 and earlier listed all Dice values and RV EF error as co-primary and F as primary; v0.7 narrows the primary set to the RV
(the structure with the largest and least consistent errors in the pilot and in the literature) and makes F conditional.
Volumes: model grid (primary for every volume-based endpoint, matching our clinical baseline) and scan grid after restoration
(secondary). Reference volumes from the masks on their own grid. Automatic phase selection is reported separately.

## 5. Definitions fixed before seeing locked data
- Base end of the stack: end slice of the reference LV cavity at ED with the larger area.
- Basal region (per structure, per reference, for H and the minimum slice Dice): slices whose centres lie less than 20 mm towards
  the apex from the most basal slice holding that structure in the reference being scored, plus any more basal slice where the
  model predicts it. Apical region: mirror image at the apical end.
- Basal RV region for F: as above but from the union of both references, so both references are scored on the same slices.
- **Mutually exclusive regions (v0.2, T03):** on short stacks the basal and apical 20 mm regions can share slices. Shared slices
  belong to the basal region; the apical region is the rest of its slab; mid is every remaining slice. The three regions
  partition the stack, so basal + mid + apical = total signed volume error exactly; the number of shared slices is reported. (In
  the ten pilot patients no stack was short enough for this to occur.)
- Cancellation (H): signed slice-volume errors split into basal, mid and apical; abs_slice_sum - |total| measures cancellation.
- **Minimum basal per-slice Dice (v0.2, T04):** Dice on each slice of the structure's basal region; a slice empty in both masks is
  undefined and not scored; a slice empty in exactly one mask scores 0 (a missed or extra slice); the outcome is the minimum over
  scored slices, and is undefined if no slice can be scored. Counts of scored, prediction-only and reference-only slices are kept.
  The continuous value is the primary analysis.
- Descriptive flags (not clinical acceptability; chosen from published inter-observer ranges and the pilot, before the locked run):
  "accurate EF" = |EF error| <= 5 pp; "large volume error" = |EDV or ESV error| >= 10% of reference; "poor local contour" =
  minimum basal per-slice Dice < 0.70 at ED or ES (v0.2; v0.1 also used HD95 >= 10 mm, which one missed 10 mm slice already
  triggers), with sensitivity checks at 0.60 and 0.80; "high Dice" = whole-volume Dice >= 0.90 at ED and ES; "family agreement" =
  range of the three family EF errors <= 3 pp; "high reference error" = all three family EF errors > 5 pp in the same direction.
  A flag whose inputs are undefined is undefined, never false. HD95 is reported only as a continuous measure.
- **Composite flags (v0.4, T21):** a flag that combines conditions (e.g. "accurate EF AND poor basal contour") is evaluated per
  checkpoint first (three-valued AND), and only then put to the two-of-three vote (joint rule, primary). Voting on each condition
  separately and combining the patient-level results (separate rule, used in T16) is reported as a secondary analysis with the
  discrepancies counted. Two majorities of two among three checkpoints always share at least one checkpoint, so every patient
  positive by the separate rule has at least one checkpoint satisfying both conditions; the rules differ when only one
  checkpoint does (the joint rule needs two). v0.4 stated wrongly that the separate rule could flag a patient in whom no
  single checkpoint satisfies both (corrected in v0.5, T33).
- The standard summaries (`scripts/summarise_benchmark.py`) report the composite flags by the joint rule (primary) and the
  separate rule (secondary) on the full expected grid (`composite_flag_counts`; v0.5, T31).
- Failure: no LV/myocardium found in pass 1, or an empty predicted structure at ED or ES.

## 6. Analysis
- Unit: patient. Seeds are three measurements on the same patient; phases and slices are never counted as patients.
- **Accounting (v0.2, T02):** every expected patient x checkpoint pair (pilot 90, locked 360) is listed as observed, failed,
  missing or with an empty predicted structure; per outcome, the numbers of defined, undefined and missing values are reported
  as denominators.
- Per seed: mean, SD, median and IQR of each outcome across patients; mean signed and mean absolute errors (descriptive).
- **Per family (v0.2, T01):** for each patient, the family's absolute error is the mean over its seeds of |error| (primary).
  Reported separately: signed bias (mean over seeds of the signed error), absolute error of the mean prediction (|mean over
  seeds|, what a seed-averaged measurement would give), seed SD, and the cancellation across seeds (mean |error| - |mean error|).
  These are then summarised across patients. v0.1 used |mean over seeds| as the family absolute error; opposite-signed seed
  errors cancel in it, so it understated single-checkpoint error. Primary summaries use patients with all three seeds observed;
  patients with missing seeds are counted and reported, not imputed.
- Within-family seed variability: per patient SD across seeds; median across patients. Between-family: per patient SD of the
  three family values; median across patients.
- Paired family comparisons: per-patient differences of the primary absolute error (e.g. abs(ACDC) - abs(M&Ms-2)) on the patients
  complete in both families (the number dropped is reported); mean with a 95% percentile interval from the shared
  patient-indexed bootstrap (v0.7, T53; statistical plan section 3: one draw matrix of 10,000 draws, seed 0, over the expected
  patient list for every interval; eligibility inside each draw; effective sample size and undefined draws reported;
  interval withheld with < 5 eligible patients or > 1% undefined draws). No p-values as primary results; no
  multiple-comparison claims.
- **Patient-level flag counts (v0.2, T02; v0.3, T12):** a flag is positive for a patient and family only with at least two
  observed positive votes of three seeds, negative only with at least two observed negative votes, and indeterminate otherwise
  (missing seeds and undefined votes never count either way). Counts are formed on the full expected patient x family x
  ventricle grid: a patient whose checkpoints failed, or a family with no results, stays in the denominator as indeterminate
  (v0.2 as first coded counted only patients with observed rows). Patients with failed or missing seeds are counted separately.
- F (v0.3, T13): for each outcome, ONE patient cohort is used: patients complete (all seeds, defined value) in every family
  under both references. Every family mean, paired change (refined minus original, bootstrap CI) and ranking under each
  reference is computed on that cohort; n and the number excluded are reported. No ranking is formed on an empty cohort.
  Available-case results (each family and reference on its own patients) are secondary and shown only to expose the effect of
  unequal patient sets, never as the basis of a ranking claim. Differences between families are described, not attributed
  (section 8).
- **Descriptive relations (v0.3, T16-T18; exploratory, no inference):** (a) Spearman correlation, per family and ventricle,
  between patient-level overlap scores (whole-volume Dice, minimum basal slice Dice, HD95; seed means) and absolute EF, EDV and
  ESV errors, with phase matching (ED scores with EDV, ES with ESV, both with EF); (b) cross-tabulation of "EF within 5 pp"
  against "poor basal contour" at 0.60 / 0.70 / 0.80, each by the two-of-three rule, indeterminate cells included; (c) slice
  cancellation split into within-region and between-region parts at ED and ES; ED-ES cancellation in stroke volume
  (|EDV error| + |ESV error| - |SV error|); EDV/ESV errors split into a common scale sqrt(rED x rES) that leaves EF unchanged and a
  differential part rES / rED that alone moves EF (EF error = (100 - EF_ref)(1 - rES/rED), checked numerically); (d) within-
  family seed SD against absolute error per patient and outcome, LV and RV separately. No significance testing.
- **Preprocessing sensitivity (v0.4, T23-T26; descriptive, only if separately approved for the locked cohort):** per family and
  ventricle, the patient-level distribution (median, IQR, maximum) of the change from baseline, with the crop factor taken as the
  worst of the four 10 mm shifts per checkpoint and seeds aggregated as the mean of |change|; recurrence = seeds above a
  threshold (two of three observed); thresholds (5 / 10 EF points; 10 / 20 / 30 ml; 10 / 20 / 30 g) are exploratory. Spread is
  reported, never only the mean. LV mass is included (ED, 1.05 g/ml, model grid).
- **Statistical plan (v0.7, T52-T53; draft 1.0):** `docs/statistical_analysis_plan.md` holds the endpoint hierarchy (section
  4), the shared patient-indexed bootstrap, missingness, multiplicity and the separation of development and held-out
  analyses. It supersedes the T48 draft (kept in `docs/drafts/`). It is hashed by the lock and becomes binding only with the
  lead's approval of this protocol; a conflict between the two is a defect to fix before locking.
- **Matched baselines (v0.7, T51; development results only):** with scores AND simple baselines both taken from the two
  non-held-out seeds (`docs/matched_baselines_spec_T51.md`, committed before computation), instability scores exceeded
  both matched baselines in some folds and groups (e.g. M&Ms RV) but in no fold for M&Ms-2 LV; no score was consistently
  better; if the optional analysis is ever approved, this matched held-out setting
  is its primary setting.
- **Shift-only scores, phase regimes and held-out-seed setting (v0.6, T42-T45; development results only):** the specification
  `docs/qc_scores_spec_T42_T45.md` (committed before computation) adds shift-only scores that exclude the baseline (Q1-Q4),
  crop effects at fixed baseline automatic frames (S1_BF), the seed-pair EF difference (Q5) and simple reference-free
  baselines (predicted EDV, predicted EF). On the pilot, correlations with error shrank when score and outcome came from
  different checkpoints, and the simple baselines matched the candidates in some groups (T44-T45). If the optional analysis is
  ever approved for the held-out cohort, the held-out-seed setting is proposed as its primary setting and the simple
  baselines as mandatory comparators; no thresholds.
- **Reference-independent instability (v0.5, T36; exploratory; only if separately approved for the locked cohort):** the
  measures, phases, seed aggregation, missingness and evaluation are fixed in `docs/instability_measures_spec_T36.md` (committed
  before any evaluation). No expert mask or reference value enters a measure. On the pilot they are development results only
  (T37); on the locked cohort they would be run unchanged, with that file frozen by the lock.
- Outliers: patients beyond 1.5 IQR of the per-family seed-averaged signed error, listed by name in the local outputs only.
- Diagnosis group shown descriptively (8 per group: too few for subgroup inference).
- Public reporting: aggregate results only; per-patient tables stay in the local run folders.

## 7. What would contradict the hypotheses
- Reference sensitivity (F): every family's paired change in absolute RV error has a CI including zero and the ranking is the
  same under both references. That would mean the benchmark conclusions do not depend on which RV reference is used.
- Geometry dominates (G): spacing, interpolation, window and grid effects smaller than 2 ml and 1 pp in all summaries.
- "EF hides anatomy" (H): no patient with accurate EF and a large volume error or poor basal contour.

## 8. Shared annotation SOP and alternative explanations for F (reconciled in v0.2, T05)
- Verified: the M&Ms paper states "we chose to apply the SOP that was already used by the ACDC challenge" (RV excludes the
  pulmonary artery); M&Ms-2 states it followed the M&Ms SOP, adding long-axis guidance for the basal RV slice. So all three
  training datasets share one written SOP. Not verified: the full SOP documents themselves (only a quoted snippet of the ACDC SOP
  has been read). See `docs/literature_evidence_inventory.md` (section C and the 2026-12-25 additions).
- Therefore family differences under either reference must not be described as different learned conventions. Possible
  explanations, none testable here: how the shared SOP was applied by different annotators and centres (including M&Ms-2's
  long-axis guidance); population and scanner differences (the ACDC checkpoint is in-domain for this test set: same centre and
  scanner population, an advantage on every outcome, not just the RV base); random initialisation and data order (seeds).
- The refined labels were made by one group with one cardiologist and follow a different, RVOT-inclusive convention; the real
  convention contrast is the shared SOP (no infundibulum, no pulmonary artery) vs RVOT inclusion (and vs SCMR 2020, RV up to the
  pulmonary valve).
- Related work: Gionanidis 2026 compared original vs refined ACDC RV labels with nnU-Net (not CineMA; RVEF shift -3.01 pp). Our
  increment is the released CineMA checkpoints scored on identical predictions against both references.

## 9. Geometry experiments (G): design v0.2 (T06); pilot approved 2026-12-26 for T10 only (v0.3 details below)
- Done: parts 1-2, label-only round trip on pilot cases and synthetic phantoms (`scripts/geometry_roundtrip.py`, no model).
- **v0.3 (lead decision 2026-12-26, D-geometry-design resolved for T10 only):** the limited pilot runs on the same ten public
  pilot cases with fixed released checkpoints and original labels only. Implementation details fixed before running:
  all nine checkpoints; the official baseline is re-run in the same session and compared with the saved 2026-12-25 predictions
  (run-to-run noise floor); 9 of the 10 pilot stacks are 10 mm, so b and c apply only to the single 5 mm stack and are reported as
  a case study; b is scored against both the common original 5 mm masks (prediction restored to the 5 mm grid; reference volume
  from the full 5 mm masks) and the correspondingly subsampled reference; c is labelled a simulation and scored against the
  native 5 mm masks only; e applies the interpolator to both passes (for 10 mm stacks the model slices coincide with the native
  slices, so e is effectively an in-plane interpolation contrast there; through-plane only on the 5 mm stack); f shifts the
  pass-2 window centre by +-10 mm along each in-plane grid axis and reports reference voxels outside the window and predictions
  touching its edge; g uses the baseline predictions plus the reference masks resampled to the model grid (nearest neighbour);
  d is label-only (phantoms with known volume). Every condition reports physical coverage (native and model, mm), model slices
  outside the native extent, and the 16-slice limit. Results are descriptive pilot evidence, not a locked result.
- Before v0.3 the model-sensitivity experiments (task T10) waited for separate approval of this design. Fixed checkpoints, pilot cases first,
  one factor changed at a time against the baseline, each factor reported separately:
  a. **Baseline:** official preprocessing (linear through-plane resampling to 10 mm; two-pass window centring).
  b. **Subsampling 5 -> 10 mm, no interpolation:** from a 5 mm stack keep every second slice, both offsets (even and odd slices)
     reported separately. Images and reference masks are subsampled identically. Isolates slice spacing from interpolation.
  c. **Interpolated resampling 5 -> 8 mm:** images linearly interpolated through-plane to 8 mm centre spacing, then processed as
     usual. The reference is never interpolated: reference volumes stay on the original 5 mm masks; predictions are compared
     there after nearest-neighbour restoration (Dice) and on the model grid (volumes). Not equivalent to a real 8 mm acquisition
     (no partial-volume effect of thicker slices).
  d. **Synthetic phantoms:** analytic LV/RV-like shapes with known volume rendered at 5, 8 and 10 mm with partial-volume
     sampling; label-only first, model runs only if approved. Separates geometry from anatomy and model behaviour.
  e. **Interpolation method:** through-plane linear (baseline) vs nearest-neighbour for the image input; the window unchanged.
  f. **Crop/window shift:** final window centre shifted by +-10 mm along x and along y separately (four conditions); the field of
     view is preserved; any structure cut by the window edge is reported.
  g. **Native vs model-grid volumetry:** the same prediction measured on the model grid vs after nearest-neighbour restoration to
     the native grid; and reference masks measured natively vs after resampling to the model grid (reference-only effect).
- **Physical coverage (corrected in v0.4, T22):** the stack covers from the outer edge of the first slab to the outer edge of the
  last (number of slices x slice spacing; ACDC gives no gap information, so slab thickness = spacing is assumed and stated). The
  model grid aligns its first slab edge with the native first slab edge and uses np.round(native coverage / 10 mm) slices. numpy
  rounds half to even, so a 5 mm stack of 15 or 19 slices is rounded UP (+5 mm) and one of 17 or 21 slices DOWN (-5 mm); an
  8 mm stack can differ by up to +-4 mm. Each condition reports native and model coverage in mm and the difference.
- **Boundary handling (corrected in v0.4, T22; v0.3 wording "samples outside the native extent are zero" was incomplete):** the
  linear image resampler (a) holds the edge value for model samples between the outermost native slice centre and the outer slab
  edge, so a model slice centred there is a COPY of the last native slice (8 mm stacks: 2-4 mm of copied data counted on the
  model grid); (b) returns zero at and beyond the outer slab edge. A model slice centred exactly on the slab edge (5 mm stacks
  rounded up) is zero-filled or edge-held depending on floating-point rounding (synthetic oblique grids: zero in 25-27 of 40).
  Consequently the last 5 mm of an odd-count 5 mm stack never reaches the model in either rounding direction.
  **Full-plane tracing (v0.5, T32; synthetic, 21 geometries per stack):** the edge-centred model slice is not decided once per
  plane: in 14 of 21 (15 slices) and 13 of 21 (19 slices) geometries it was part zero and part copy, voxel by voxel (zero share
  1-99.9%); in the rest wholly zero. Nearest-neighbour restoration then gives the last native slice the prediction made on that
  zero or partly zero plane, so it is not "empty" but carries whatever the model predicts there. For 17 or 21 slices and for 8 mm
  stacks of 8 or 13 slices the last native slice receives no prediction; for 8 mm stacks the share of last-slice image content
  reaching the model is 37.5% (8 or 13 slices), 62.5% (9), 87.5% (10) or 100% as a copy (11, 12). Every non-edge plane matched
  its geometric expectation. Details: `docs/followup_results_T31_T37.md`. Native slices
  receiving no prediction after restoration, and the reference volume in them, are reported per condition. The 16-slice model input
  limit (160 mm) is checked and any truncation reported; zero-padded slices are excluded from volumes; for subsampling with an
  odd number of slices the two offsets cover different extents, reported per offset. Volumes are slice area x slice spacing on
  the grid where the mask lives, identical for every condition. Official preprocessing is unchanged; any change is a lead
  decision (D-geometry-findings (b)).

## 10. Runtime and storage (measured on the pilot: ~8 s per case per checkpoint, RTX 3090)
Locked run: 40 cases x 9 checkpoints x ~8 s = ~50 min inference + ~20 min scoring; predictions ~150 MB; nine checkpoints 4.6 GB
already downloaded; 40 ACDC zips ~1 GB (estimate).

## Remaining notes
1. ACDC NIfTI are read with identity direction and zero origin (as in the pilot); metrics are unaffected (images and masks share
   the grid) but anatomical orientation is not established, so no regional (septal/free-wall) naming.
2. RVOT inclusion is not scored automatically; it is represented only by basal-region volume and the most basal RV slice.
3. Limits of the pilot evidence behind v0.4 and v0.5 (T10, T21-T37): the ten pilot patients were used to develop every
   analysis and are not an independent evaluation (v0.5, T33); ten previously examined patients (ACDC in-domain for one family);
   one 5 mm stack and no real 8 mm stack (8 mm results are synthetic or simulated); repeatability on nine pairs that happened not
   to include any pair that varied in T10; all thresholds exploratory; about 200 descriptive correlations without correction.
4. Proposed defaults kept in v0.6: the official preprocessing and inference (section 3) are unchanged and remain the proposed
   defaults for the locked run; no preprocessing change is proposed from the geometry, repeatability or instability findings.
   Optional QC/instability analysis on the held-out patients stays pending a separate approval (D-instability-locked) and
   would need new inference (shift conditions), which also needs approval.

## Change log
- 0.1 (2026-12-25): first draft.
- 0.2 (2026-12-26, draft for review): lock covers cohort, code, checkpoints, references and analysis definitions (T07); per-family
  absolute error = mean over seeds of |error|, with bias, error of the mean prediction, seed SD and cross-seed cancellation
  reported separately (T01); accounting of every pair and 2-of-3 observed-vote rule (T02); mutually exclusive basal/mid/apical
  regions (T03); "poor local contour" = minimum basal per-slice Dice < 0.70 with explicit empty-slice rules and 0.60/0.80
  sensitivity, HD95 continuous only (T04); F reframed as reference sensitivity, SOP evidence reconciled (T05); geometry design
  revised (T06). Not locked.
- 0.3 (2026-12-26, draft for review): input verification against source archives (T14, section 0); flag counts on the full
  expected grid (T12); one complete cohort for reference sensitivity, available-case secondary (T13); descriptive relations
  T16-T18 added to section 6; ACDC access and provenance (T19, section 2); geometry pilot details fixed for T10 (section 9);
  readiness checklist added (T20). Not approved, not locked.
- 0.4 (2026-12-26, draft for review): composite flags evaluated per checkpoint before the two-of-three vote, separate rule
  secondary (T21, section 5); coverage and boundary handling corrected (round half to even both ways; edge-held copy vs zero fill;
  T22, section 9); preprocessing-sensitivity reporting as patient-level spread incl. LV mass (T23-T26, section 6); repeatability
  evidence and the open settings decision (T27, section 3). Unresolved: D-geometry-findings (a) settings/tolerance, (b) coverage;
  D-acdc-source; D-refined-labels-permission. Not approved, not locked.
- 0.5 (2026-12-27, draft for review): lock schema 3 adds the analysis-code import closure and environment pins (T31, section 0);
  composite flags in the standard summaries (T31, section 5); voting explanation corrected and pilot vs locked cohort
  distinguished ("held out" from training vs from us; T33, sections 1, 2, 5); full-plane end-slice tracing (part-zero edge
  planes; last native slice restored from them; T32, section 9); targeted repeatability, deterministic settings insufficient
  (T34, section 3); reference-independent instability measures specified for optional, separately approved use (T36, section
  6). v0.4 archived verbatim in `docs/protocol_versions/`. Unresolved: D-geometry-findings (a) tolerance / settings, (b)
  coverage; D-acdc-source; D-refined-labels-permission; D-instability-locked. Not approved, not locked.
- 0.6 (2026-12-27, draft for review): T34 repeatability statement corrected after a native-grid comparison of all repeat pairs:
  differences reach the ED/ES frames whenever the pass-2 window moves; observed maxima are not tolerances (T41, section 3);
  runtime-versus-pin check and optional-analysis gating in the lock (T46, section 0); shift-only scores, phase regimes,
  held-out-seed setting and simple baselines specified and evaluated on the pilot as development results (T42-T45, section 6);
  draft held-out statistical plan referenced (T48); official preprocessing and inference kept as proposed defaults (notes).
  v0.5 archived verbatim in `docs/protocol_versions/`. Unresolved: D-protocol-v0.2 (final approval), D-geometry-findings (a)
  run-to-run reporting / settings, (b) coverage; D-acdc-source; D-refined-labels-permission; D-instability-locked. Not
  approved, not locked.
- 0.7 (2026-12-27, draft for review): one endpoint hierarchy (primary per family: RV EF MAE and RV Dice at ED and ES; key
  secondary: LV EF error, LV and myocardial Dice; secondary: volumes, LV mass, basal disagreement, joint flags, cancellation;
  conditional secondary: RV reference sensitivity pending permission; exploratory: preprocessing and QC) across protocol,
  statistical plan and manuscript (T52, section 4); one shared patient-indexed bootstrap for every interval (T53, section 6);
  statistical plan hashed by the lock, schema 4, and a synthetic end-to-end rehearsal (T54, section 0); matched-baseline
  held-out comparison (T51, section 6); literature corrections (T55). v0.6 archived verbatim in `docs/protocol_versions/`.
  Unresolved: D-protocol-v0.2 (final approval of protocol and statistical plan), D-geometry-findings, D-acdc-source,
  D-refined-labels-permission, D-instability-locked, D-license. Not approved, not locked.
