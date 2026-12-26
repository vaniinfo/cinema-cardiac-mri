# Protocol: nine-checkpoint public benchmark, RV convention and geometry experiments (ACDC)

Version 0.1, 2026-12-25. **Status: DRAFT, not locked.** The locked evaluation (40 unseen cases) runs only after the user approves
this document and a lock file (`configs/public_benchmark_lock.json`, holding this file's sha256) is created. Any edit after locking
changes the hash and the script refuses to run; amendments get a new version number and a dated change log entry below.
Inference only. No training or fine-tuning. Research prototype; nothing here is clinical validation.

## 1. Questions
- E (benchmark): how accurately do the nine released CineMA SAX checkpoints (ACDC, M&Ms, M&Ms-2 x seeds 0, 1, 2), applied unchanged,
  segment and measure the LV, RV and myocardium on held-out ACDC test patients; how much do seeds and training datasets differ?
- F (RV convention): does the agreement of each checkpoint family with the RV reference depend on which expert convention defines
  the RV base (original ACDC masks vs Zhao 2024 refined masks), and do family rankings change with the reference?
- G3 (geometry, later; separate approval of the variations): how sensitive are predictions to input sampling.
- H (anatomy vs function): how often accurate EF coexists with large volume or local contour errors, and whether basal and apical
  errors cancel.

## 2. Data
- ACDC official test set, patients 101-150 (Bernard 2018; CC BY-NC-SA 4.0; non-commercial research). Held out from all three
  checkpoint families: the ACDC checkpoint trains on patients 001-100 only (upstream `cinema/segmentation/acdc/train.py`: two per
  diagnosis group as validation, testing folder never loaded); M&Ms and M&Ms-2 contain no ACDC (Dijon) data; UK Biobank
  pre-training contains no ACDC data. Subject overlap between M&Ms and M&Ms-2 is unconfirmed but irrelevant for ACDC testing.
- Pilot set (previously examined 2026-11-29): the first two patients by ID in each of the five diagnosis groups (10 patients). Used only for implementation
  verification. **Not part of the locked evaluation.**
- Locked set: the other 40 test patients (eight per diagnosis group: DCM, HCM, MINF, NOR, RV). Their images and masks have not
  been opened by the assistant or any model.
- References: (1) original ACDC expert masks at the dataset ED and ES frames; (2) Zhao 2024 refined labels (RV re-annotated at
  the base incl. RVOT, "under the guidance of an expert cardiologist"; LV and myocardium unchanged, checked voxel-wise for every
  case at load). Both have the same grid as the images (checked).

## 3. Model application
- Checkpoints at HF revision b1251ee5, sha256 verified at load. Two-pass inference identical to the 2026-11-29 pilot
  (`scripts/public_reference_pilot.py`): linear resampling to 1 x 1 x 10 mm, 192 x 192 window centred first on the field of
  view, then on the pass-1 LV + myocardium centroid; no reference mask used; stored slice order. All frames segmented.
- Outputs kept apart: model-space masks (`predictions_model_space/`) and nearest-neighbour native restorations
  (`predictions_native_nn/`). No ensembling, no post-processing.
- Before the locked run: seed-0 predictions on the pilot set must reproduce the 2026-11-29 pilot (identical model-grid masks, or
  differences confined to tie-sensitive voxels and reported).

## 4. Outcomes (per patient, per checkpoint, per reference set)
Primary (E): LV, RV and myocardial Dice at ED and ES; RV EF error (prediction - reference, percentage points) against each reference.
Primary (F): basal RV Dice and basal RV volume error against each reference; change in RV EDV, ESV and EF error between references.
Secondary: HD95 and symmetric mean surface distance (mm, 3D, scan grid); LV EDV, ESV, EF errors; RV EDV, ESV errors; myocardial
volume at ED and LV mass (x 1.05 g/ml; ACDC includes papillary muscles in the cavity, so mass excludes them in both reference and
prediction); most basal slice containing RV (mm from the stack's basal end) for prediction and both references; per-slice RV volume.
Volumes: model grid (primary, matching our clinical baseline) and scan grid after restoration (secondary); reference volumes from
the masks on their own grid. ED/ES = the dataset's frames (reference phases); automatic phase selection is reported separately.

## 5. Definitions fixed before seeing locked data
- Base end of the stack: end slice of the reference LV cavity at ED with the larger area.
- Basal RV region: slices whose centres lie less than 20 mm towards the apex from the most basal slice holding RV in either
  reference (union), plus any more basal slice where the model predicts RV. Same slices for both references. Apical region: mirror.
- Cancellation (H): signed slice-volume errors split into basal, apical and mid; abs_slice_sum - |total| measures cancellation.
- Descriptive flags (not clinical acceptability; chosen from published inter-observer ranges and the pilot, before the locked run):
  "accurate EF" = |EF error| <= 5 pp; "large volume error" = |EDV or ESV error| >= 10% of reference; "poor local contour" = slice
  Dice < 0.70 on any slice of the basal region or HD95 >= 10 mm; "high Dice" = whole-volume Dice >= 0.90; "family agreement" =
  range of the three family EFs <= 3 pp; "high reference error" = all three family EF errors > 5 pp in the same direction.
  Continuous measures are the primary analysis; flags are counts for description only.
- Failure: no LV/myocardium found in pass 1, or an empty predicted structure at ED or ES.

## 6. Analysis
- Unit: patient. Seeds are three measurements on the same patient; phases and slices are never counted as patients.
- Per seed: mean, SD, median and IQR of each outcome across patients; mean signed and mean absolute errors.
- Per family: the family value per patient is the mean of its three seeds' metrics (no prediction ensembling); then summarised
  across patients.
- Within-family seed variability: per patient SD across seeds; median across patients. Between-family: per patient SD of the
  three family means; median across patients.
- Paired family comparisons: per-patient differences of absolute error (e.g. |ACDC| - |M&Ms-2|), mean with 95% percentile
  bootstrap CI over patients (10,000 resamples, seed 0). No p-values as primary results; no multiple-comparison claims.
- F: for each family, paired per-patient difference of RV error under refined vs original reference; whether the family ranking by
  mean absolute RV EF error changes. The ACDC family being closer to the original masks would be *consistent with* convention
  inheritance but would not prove it (population, scanner and initialisation are alternative explanations; see 8).
- Outliers: patients beyond 1.5 IQR of the per-family error distribution, listed by name.
- Diagnosis group shown descriptively (8 per group: too few for subgroup inference).

## 7. What would contradict the hypotheses
- Convention inheritance (F): no difference between families in how their RV errors shift when the reference changes (paired
  differences with CIs overlapping zero and with each other), or the ACDC family no closer to the original masks than the others.
- Geometry dominates (G): round-trip and resampling effects smaller than 2 ml and 1 pp in all summaries.
- "EF hides anatomy" (H): no patient with accurate EF and a large volume error or poor basal contour.

## 8. Alternative explanations recorded for F
ACDC checkpoint trained on the same scanner population (Dijon, Siemens) as the test set (in-domain advantage on everything, not just
RV base); the M&Ms/M&Ms-2 annotation SOPs may differ from ACDC in other respects (their RV-base and outflow-tract rules are NOT yet
verified from the primary SOP documents; M&Ms-2 states it used the M&Ms SOP; the ACDC SOP excludes the infundibulum: see
`docs/literature_evidence_inventory.md` section C); refined labels were made by one group with one cardiologist; seeds differ only in initialisation/data
order. Compare with Gionanidis 2026 (original vs refined ACDC RV labels; nnU-Net, not CineMA; RVEF shift -3.01 pp): our increment is
three released foundation-model families trained under different conventions, scored on identical predictions against both labels.

## 9. Geometry experiments (G)
- Part 1-2 (done on pilot cases, label-only): `scripts/geometry_roundtrip.py`.
- Part 3 (needs approval of the variations before running): fixed checkpoints, pilot cases first, inputs varied one factor at a
  time: (a) official preprocessing (baseline); (b) simulated 8 mm centre spacing from the pilot set's one 5 mm stack by slice selection, no
  interpolation; (c) through-plane linear vs nearest; (d) window centre shifted +-10 mm. Field of view preserved. Simulated
  thicker spacing does not reproduce partial-volume effects of a physically thicker acquisition.

## 10. Runtime and storage (measured on the pilot: ~8 s per case per checkpoint, RTX 3090)
Locked run: 40 cases x 9 checkpoints x ~8 s = ~50 min inference + ~20 min scoring; predictions ~150 MB; nine checkpoints 4.6 GB
already downloaded; 40 ACDC zips ~1 GB (estimate).

## Open items to settle before locking (found in the pilot verification, 2026-12-25)
1. "Poor local contour" is scored as HD95 >= 10 mm only; the slice-Dice < 0.70 part is not yet output by the scoring, and with
   10 mm slices one missed slice already gives HD95 = 10 mm. Proposed v0.2: replace with minimum per-slice Dice < 0.70 within the
   basal region (scoring to output it), and report HD95 only as a continuous measure.
2. ACDC NIfTI are read with identity direction and zero origin (as in the pilot); metrics are unaffected (images and masks share
   the grid) but anatomical orientation is not established, so no regional (septal/free-wall) naming.
3. RVOT inclusion is not scored automatically; it is represented only by basal-slab volume and the most basal RV slice.

## Change log
- 0.1 (2026-12-25): first draft.
