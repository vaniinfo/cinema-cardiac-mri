# STATUS (public)

Last updated: 2026-12-27 (after tasks T51-T56). Research prototype; nothing here is clinically validated.

This is the public status of the repository. Independent clinical evaluation is a research objective; any clinical work is
recorded only outside this repository (for the project team: `private/STATUS_PRIVATE.md`, not part of this repository).
Contributors without that file can use everything below.

## Completed

### Phase 1: install and reproduce the public sample

- Upstream CineMA cloned to `third_party/CineMA` at commit `c10daa1d93f0ea28d8b9ad9206b0f673d25805c1` by
  `scripts/setup_env.sh`; isolated `.venv` (uv, Python 3.11); pinned dependencies (`configs/constraints.txt`,
  `docs/environment-freeze.txt`).
- Checkpoints from Hugging Face `mathpluscode/CineMA` at pinned revision `b1251ee50423bceeca84c080782fc3bc7756dea6`, verified
  by sha256 before use (`configs/seg_*_sax_*.yaml`). Labels: 0 background, 1 RV, 2 MYO, 3 LV.
- `acdc_sax_0` on the CineMA bundled ACDC sample: all 30 phases segmented. The sample is probably an ACDC *training* case, so
  this shows the pipeline runs, not that the model generalises. No accuracy metric was computed (no reference masks).

### Phase 2 and 3 tooling (clinical DICOM input; run locally only)

- Header-only DICOM inventory and series analysis (`scripts/inventory_dicom.py`, `scripts/analyse_inventory.py`): frames grouped
  by spatial and temporal metadata, never by file name; identifiers hashed, never printed.
- One short-axis stack end to end (`scripts/run_case.py`): conversion with verified geometry, segmentation of every phase,
  model-grid volumes, EDV/ESV/SV/EF for LV and RV separately, synchronized original and overlay cine videos.
- Spatial-mapping check (`scripts/check_spatial_mapping.py`): the model works on a 1 x 1 x 10 mm grid. Restoring labels to
  thinner scan slices is nearest-neighbour only (outlines up to 5 mm from where they were predicted; some slices are copies).
  Measurements are therefore made on the model grid. A probability-based restoration was tried and judged unsuccessful.
- Review and question-sheet tools for clinician feedback (`scripts/review_case.py`, `scripts/clinician_package.py`,
  `scripts/doctor_questions_docx.py`, `scripts/question_videos.py`, `scripts/record_doctor_response.py`).
- Report comparison tools (`scripts/report_comparison.py`, `scripts/report_comparison_all.py`, `scripts/clinical_eligibility.py`).
  Clinical details (case linkage, exclusions) come from a local-only configuration file; see `docs/data_schemas.md` and the
  synthetic examples in `examples/`.

### Guideline audit and ACDC technical pilot (2026-11-29)

- `docs/measurement_rules.md` maps published SCMR/AHA rules to our code. Phase selection, slice integration, SV, EF and mass
  density are implemented and tested. Contours, basal/apical inclusion and the RV are implemented but anatomically unvalidated.
  Sector, level, wall-thickness and diameter methods are exploratory or superseded.
- Ten ACDC test patients (two per diagnosis group, chosen by ID in advance; held out from all three families by the authors'
  split files), three seed-0 checkpoints, against expert masks at the dataset's ED/ES frames
  (`scripts/public_reference_pilot.py`). Median (range) LV EF error: acdc +0.1 (-1.7..+1.8), mnms -3.2 (-14.7..+0.2),
  mnms2 -1.4 (-15.6..+3.6) points. RV EF error: +2.6 (-2.5..+5.2), -1.4 (-13.6..+4.3), -1.8 (-21.6..+1.6). Errors sit at the
  basal and apical ends. Ten cases; ranges are descriptive. ACDC is in-domain for the acdc family.
- Details: `docs/public_reference_validation.md`.

### Literature verification and research planning (2026-12-25)

- Verified sources in `docs/literature_evidence_inventory.md`. Key facts: CineMA's external test is LV only; its supplement
  shows the ACDC-trained variant doing worse externally than M&Ms-2; the SV-Cine preprint is withdrawn. The ACDC, M&Ms and
  M&Ms-2 papers state the same annotation SOP (verified in the M&Ms paper).
- Topics and novelty: `docs/research_topics.md`, `docs/novelty_matrix.md`. Overall protocol: `docs/protocol_proposal.md`.
  Physician review: design only (`docs/physician_review_design.md`).

### Public-data experiments, pilot stage (2026-12-25)

- All nine official segmentation checkpoints (3 families x seeds 0-2) downloaded and sha256-verified.
- Refined RV labels (Zhao 2024, RVOT-inclusive) obtained from the authors' repository; they change only the RV label. No licence
  file is published with them, so they are not redistributed here, and **results derived from them are withheld** until
  usage and publication permissions are clarified.
- **Nine-checkpoint pilot benchmark** on the same ten previously examined ACDC patients (`scripts/public_benchmark.py --set pilot`,
  `scripts/summarise_benchmark.py`). Seed 0 reproduces the 2026-11-29 pilot (28/30 identical masks; the two differences are in
  non-reference frames). Mean Dice against the original labels, LV / MYO / RV: ACDC family 0.945 / 0.888 / 0.912; M&Ms 0.917 /
  0.847 / 0.886; M&Ms-2 0.919 / 0.863 / 0.883. The comparison against the refined RV labels was
  also computed; its results are withheld (see above). Exploratory and hypothesis-generating; ten patients; seeds are not independent patients.
- **Geometry round trip, labels only** (`scripts/geometry_roundtrip.py`, no model): lossless for 10 mm ACDC stacks; for a 5 mm
  ACDC stack and synthetic 8 mm phantoms, copied slices, a lost end slice and 2-8% volume change.
- Protocol for the full benchmark: `docs/protocol_public_benchmark.md` v0.1, **draft, not locked**. The locked run is refused
  by the code until a lock file with the protocol's hash exists.

### Protocol v0.2 draft and corrected pilot summaries (2026-12-26; tasks T01-T09, approved by the research lead)

- **Summary method corrected (T01, T02).** A family's error per patient is now the mean over its three seeds of the absolute
  error. Before, it was the absolute value of the seeds' average signed error, which lets opposite seed errors cancel and
  understated single-checkpoint error. Signed bias, error of the seed-averaged prediction, seed SD and the cancellation across
  seeds are reported separately. Every expected patient x checkpoint pair is accounted for; patient-level flags need two observed
  votes of three, otherwise they are indeterminate.
- **Scoring (T03, T04).** Basal, mid and apical regions no longer overlap on short stacks, so they add up exactly to the total
  error. New outcome: minimum basal per-slice Dice with explicit empty-slice rules; "poor local contour" now uses it (< 0.70, with
  0.60/0.80 sensitivity); HD95 is continuous only.
- **Re-scoring of the saved pilot predictions (T09; no inference; original labels only).** All 90 patient x checkpoint pairs
  scored; every earlier metric reproduced (rounding-level differences only). Corrected family absolute errors are 0 to 0.9 units
  larger than before (largest change: RV EF, ACDC family 4.60 -> 5.13 pp); the order of the families did not change. Details and
  limits: `docs/public_reference_validation.md`.
- **RV question reframed (T05).** The three training datasets share one written annotation SOP, so the RV experiment now measures
  how much each family's RV errors and the family ranking depend on the reference (original vs refined), not learned conventions.
- **Geometry design revised (T06)** and **lock checks strengthened (T07)**: the lock now fixes protocol, cohort, code,
  checkpoints, references and analysis definitions. The real lock was not created.
- `docs/protocol_public_benchmark.md` is now **v0.2, a draft for review: not approved, not locked.**
- Data download retried (T08): the official ACDC server was still unreachable.

### Protocol v0.3 draft, descriptive relations and geometry pilot (2026-12-26; tasks T12-T20 and T10, approved by the research lead)

- **Code fixes (T12-T15).** Patient flag counts now cover every expected patient x family x ventricle (missing or failed results
  stay in the denominator as indeterminate). The RV reference comparison uses one patient set that is complete in every family
  under both references (available-case results secondary; no ranking on an empty set). Unpacked inputs are verified file by file
  against their source archives before any inference, or freshly unpacked into a new folder and verified (the ten pilot folders
  matched). 11 regression tests added, including the lead's specified cases. On the pilot, the corrected flag counts are unchanged
  (nothing was missing).
- **How contours, volume errors and seeds relate (T16-T18; saved scores, no inference; ten patients; descriptive).** Accurate EF
  can coexist with a poor basal contour in every family (EF within 5 points but minimum basal slice Dice < 0.70: LV 1 patient per
  family; RV 0, 4 and 2 patients in the ACDC, M&Ms and M&Ms-2 families). Every patient with an RV EF error above 5 points also had
  a poor basal RV contour. Slice errors cancel along the stack (median 13-46% of the summed slice error) and between ED and ES;
  proportional EDV/ESV errors leave EF unchanged. Seed spread was mostly well below the error against the reference. Details:
  `docs/public_reference_validation.md`.
- **ACDC access (T19).** The official server is the only route the protocol names; it and the challenge website were unreachable.
  A Kaggle re-upload has an inconsistent licence label and unverifiable provenance. CineMA's preprocessed Hugging Face copy is
  unsuitable: its crop uses the expert LV mask. No download was made. `docs/acdc_access.md`.
- **Protocol v0.3 and readiness checklist (T20)**: `docs/protocol_public_benchmark.md` is now **v0.3, a draft for review: not
  approved, not locked**; `docs/benchmark_readiness_checklist.md` lists what must be true before the locked run.
- **Geometry pilot (T10; ten public pilot cases; nine checkpoints; 567 inferences, 0 failures, 62.5 min GPU on an RTX 3090).**
  Moving the crop window by 10 mm changed average volumes little (LV 0.5-1.7 ml, RV 0.8-3.7 ml mean absolute) but single
  checkpoint-patient results by up to 34 ml (RV EDV) or 13 EF points. Nearest-neighbour instead of linear image resampling shifted
  volumes systematically (M&Ms family RV EDV -8.9 ml on average). On the one 5 mm stack, even vs odd slice subsampling moved volumes
  in opposite directions, including the expert reference itself (+-2% LV, +-3.7% RV EDV). The official preprocessing drops one end
  slice of that stack (round half to even). Re-running the same inference is not bit-identical (at most 0.44 ml / 0.27 EF points at
  the reference frames). Details and limits: `docs/geometry_pilot_results.md`.

### Follow-up analyses T21-T30, repeatability and protocol v0.4 draft (2026-12-26; approved by the research lead)

Public ACDC pilot data only (the ten previously examined patients), original labels only. Exploratory. Details:
`docs/followup_results_T21_T27.md`; aggregate tables and figures in `docs/figures/T28/`.

- **Counting rule for "good EF but poor basal contour" (T21; saved scores).** Requiring both conditions in the same checkpoint,
  then two of three votes, agreed with the earlier per-condition vote in 14 of 18 tables. In the other 4 it counted one patient
  fewer. It is now the primary rule.
- **Slice-count rounding, corrected (T22; synthetic stacks).**
  - The official rounding goes up for some 5 mm stacks and down for others. In both directions the last 5 mm of an odd-count
    5 mm stack never reaches the model.
  - Whether the edge slice is empty or a copy depends on floating-point rounding (empty in 25-27 of 40 oblique test grids).
  - For 8 mm stacks the extra model slab is a copy of the last slice, not zeros as written before. The earlier statements are
    corrected and dated.
- **How much results move under a 1 cm crop shift or a different interpolator (T23-T26; saved outputs, no inference).**
  - The typical patient moves about 1-7 ml and 1-3 EF points.
  - The crop shift changed RV EF by more than 5 points in at least one checkpoint for 6 of 10 patients, and in two of three
    checkpoints of a family for 2 of 10.
  - The 20 largest changes were all in the right ventricle and sat in one end slice, mostly the basal one. None touched the crop
    edge. They moved the result towards the expert about as often as away from it.
  - Patients whose basal contour disagreed more with the expert were less stable under the crop shift (descriptive, 10 patients).
  - LV mass moved by at most about 10 g.
- **Repeatability (T27; prespecified and committed before the run; 90 inferences, 0 failures, about 10 min GPU).**
  - Three patients x three checkpoints x five repeats gave bit-identical masks with official and with deterministic GPU settings.
  - They were also identical to both earlier runs.
  - None of the 13 pairs that varied between earlier runs was in this subset, so the source of that variation is still open.
- **Drafts (T29), not sent:** a request to the ACDC owners about the server outage, and a permission request for the refined RV
  labels.
- **Protocol v0.4 draft (T30):** unapproved and unlocked. Research topics, novelty matrix and readiness checklist were revised.

### Follow-ups T31-T40, targeted repeatability and protocol v0.5 draft (2026-12-27; approved by the research lead)

Public ACDC pilot data (the ten previously examined patients, original labels) and synthetic stacks only. New inference only in
T34. Details: `docs/followup_results_T31_T37.md`; figures in `docs/figures/T39/`. The ten pilot patients are a development set:
held out from the models' training, but used by us to develop every analysis, so their results are not an independent
evaluation (T33).

- **Lock and summaries (T31).** The lock now hashes every analysis module reached by import, plus the software version pins;
  the old hand-written lists had missed some modules. The standard summaries report the "same checkpoint" counting rule and
  reproduce T21 exactly.
- **End slices, traced voxel by voxel (T32; synthetic).** For 15- or 19-slice stacks of 5 mm slices, the extra model slice at
  the edge is usually part blank and part a copy of the last slice (13-14 of 21 test geometries), and the last real slice is
  given the prediction made on it. For 8 mm stacks, 37.5% to 100% of the last slice's image reaches the model, depending on
  the slice count.
- **Counting-rule explanation corrected (T33).** Two "two of three" majorities always share at least one checkpoint; the rules
  differ only when exactly one checkpoint satisfies both conditions. Counts were unaffected. Protocol v0.4 is archived verbatim.
- **Targeted repeatability (T34; prespecified and pushed before the run; 130 inferences, 0 failures, about 17 min GPU).**
  - 10 of the 13 pairs that had varied before also varied within one session, with PyTorch's standard AND deterministic
    settings.
  - The differences were small: at most 0.27 EF points, 0.44 ml and 0.4 g (observed maxima, not tolerances).
  - Corrected by T41: they DO reach the ED/ES frames used for measurement whenever the model window moved slightly (4 of
    13 pairs, every such comparison); with an unchanged window they did not.
  - Both earlier masks reappeared among the repeats, so the earlier difference was ordinary run-to-run variation.
  - Deterministic settings are not enough to make re-runs identical on this machine. Selection bias: these pairs were chosen
    because they had varied.
- **Literature (T35; non-systematic, abstracts only).** Shift sensitivity of CNNs, test-time augmentation as uncertainty and
  automated cardiac QC are published; no novelty claim is made.
- **Instability vs error (T36-T37; specification pushed before evaluation; saved outputs only).** Without using expert
  contours, we measured how much each patient's result moved under a 1 cm crop shift. More movement went with larger error
  against the expert in all six family-ventricle groups (rank correlation 0.22 to 0.90), with very wide uncertainty on ten
  patients. Hypothesis-generating only: these patients shaped the idea; testing it needs the 40 untouched patients and a
  separate decision.
- **Drafts (T38-T40).** Manuscript outline and Methods draft (`docs/drafts/`); study design diagram and aggregate figures;
  protocol **v0.5 draft, unapproved and unlocked**; readiness checklist updated.

### Follow-ups T41-T50, corrections and protocol v0.6 draft (2026-12-27; approved by the research lead; no inference)

Results: `docs/followup_results_T41_T46.md`. Only saved outputs of the ten pilot patients (a development set) and synthetic
fixtures were used.

- **Repeatability statement corrected (T41).** The saved T34 repeats were compared again, this time on the scan grid: all 10
  pairs of the 5 repeats, for every pair and both settings (130 of 130 comparisons per setting; none missing).
  - When the model's crop window did not move (108 comparisons), the measured ED/ES frames never differed.
  - When the window moved by a few thousandths of a millimetre (22 comparisons, 4 of 13 pairs), they always differed:
    up to 69 voxels, lowest Dice 0.996.
  - All volume and EF variation came from those 4 pairs.
  - T34 had said differences were "never in the ED/ES frames". That was wrong; it is now corrected everywhere it appeared.
  - Observed maxima are no longer worded as tolerances.
- **New candidate warning scores, specified before computing (T42-T45; spec 05871ff pushed first).**
  - Built from the four crop-shifted predictions only: EF range, SD, mean pairwise difference, mask disagreement.
  - Measured under three phase rules. The automatically chosen ED/ES frame switched in 53-66 of 120 shift conditions per
    family, usually by one frame.
  - Each seed was held out in turn. When the score and the error come from different checkpoints, the link with EF error
    shrinks (e.g. ACDC RV: rho 0.82 -> mean 0.37).
  - Simple scores (the predicted EDV or EF itself) were as strongly related to error as any instability score in some
    groups.
  - No threshold and no winner. No QC claim follows.
- **Lock (T46).** The locked run is also refused if installed package versions differ from the pins. Optional analyses
  (instability) run only if the lock enables them with matching specification and code hashes. Tested on synthetic
  fixtures; no real lock exists.
- **Literature (T47).** Full texts were read where open (access level recorded per paper). Cardiac QC against Dice is well
  established. Instability against EF error in cine MRI was not found in peer-reviewed work. A December 2026 preprint
  (mainly echo) reports that segmentation models share their EF errors and that test-time augmentation barely changes them.
  The failure-detection topic is lowered further.
- **Drafts (T48-T50).**
  - Held-out statistical plan (draft): `docs/drafts/T48_heldout_statistical_plan_DRAFT.md`.
  - Revised Introduction and Methods, with pending results left blank: `docs/drafts/T49_manuscript_intro_methods_DRAFT.md`.
  - Protocol **v0.6 draft, unapproved and unlocked** (v0.5 archived): `docs/protocol_public_benchmark.md`.
  - Readiness report: `docs/readiness_report_v0.6.md`.

### Preparation cycle T51-T56: endpoints, statistics, lock rehearsal and protocol v0.7 draft (2026-12-27; approved by the research lead; no inference)

Results: `docs/followup_results_T51_T55.md`.

- **Fairer comparison with simple scores (T51; specification ac4b645, pushed first).** The predicted EDV and EF baselines
  now come from the same two seeds as the instability scores, and are compared with the third seed's EF error.
  - No instability score was consistently better.
  - For M&Ms-2 LV, none beat both simple baselines in any fold.
  - Tests confirm that the held-out seed never enters a score or baseline.
- **One endpoint hierarchy (T52)**, the same in the protocol, the statistical plan, the manuscript structure and the code.
  - Primary, per family: RV EF mean absolute error, and RV Dice at ED and ES.
  - Key secondary: LV EF error, LV and myocardial Dice.
  - RV reference sensitivity only if permission is granted.
  - Preprocessing and QC exploratory only.
- **One bootstrap for every interval (T53).** Patients are resampled by ID with the same draws for every outcome and family.
  Eligibility is applied inside each draw, and effective sample sizes are reported. On the saved pilot, the summaries are
  unchanged, because every pilot patient is eligible.
- **Lock and rehearsal (T54).**
  - The lock now also hashes the statistical plan (schema 4).
  - A full rehearsal with 8 synthetic patients and mock predictions passed 21 of 21 checks.
  - Gap found: the primary endpoints are spread across two summary tables.
- **Literature (T55).**
  - The closest preprint (Iyer & Stough) was read in full.
  - Spread-based flags are near chance on echo.
  - EF errors of segmentation architectures correlate at 0.93-0.96 on echo and 0.715 on ACDC MRI.
  - The 0.47 AUROC belongs to a video network, not a segmentation network.
  - The earlier notes are corrected.
- **Drafts (T56).**
  - Protocol **v0.7 draft, unapproved and unlocked** (v0.6 archived).
  - Statistical analysis plan, draft 1.0.
  - Manuscript structure draft.
  - Readiness report: `docs/readiness_report_v0.7.md`.

### Repository preparation for public release (2026-12-26)

- Clinical details are read from a local-only configuration file, never from tracked code. Synthetic examples, data schemas and
  an automated privacy check (`scripts/privacy_check.py`, run by `.githooks/pre-commit`) were added. Refactored calculations
  were checked to give byte-identical outputs to the earlier code.
- Machine-readable status for research-automation tools: `automation/project_status.json`; checkpoint template:
  `automation/checkpoint_template.md`.
- First public release pushed on 2026-12-26: `main` (default, verified release) and `research-initialization` (working branch).
- Permanent session workflow added to `CLAUDE.md`; task tracker `NEXT_STEPS.md` created (proposed / approved / in progress /
  completed / deferred tasks and open decisions). No experiments were run for this update.

## Blockers

- The official ACDC data server (humanheart-project.creatis.insa-lyon.fr) was unreachable for all 18 download attempts between
  2026-12-25 21:55 and 2026-12-26 00:51, and again for all 6 attempts on 2026-12-26 between 09:09 and 09:36 (T08). T08 is now
  paused by the lead's decision; the 40 remaining test patients are not downloaded. Options: `docs/acdc_access.md`. No
  alternative source will be used without approval.

## Decisions pending (research lead)

Listed with their IDs in `NEXT_STEPS.md` ("Open decisions"):
1. D-protocol-v0.2: review protocol v0.7 (draft), the statistical analysis plan (draft 1.0), the readiness report and the pilot evidence. Approval, lock creation and the
   locked run (T11) are separate decisions.
2. D-geometry-findings:
   - how to report run-to-run differences (T34/T41: deterministic settings do not remove them; they reach the measured
     frames through tiny window moves; the observed maxima are not tolerances); P-nondeterminism-source is deferred;
   - whether the coverage findings (T22, T32) need protocol or preprocessing action.
3. D-acdc-source: what to do while the ACDC server stays down (including whether to send the T29 draft).
4. D-instability-locked: whether to apply the frozen instability measures (T36, T42) to the 40 locked patients (optional,
   exploratory; needs new shift inference; held-out-seed setting proposed as primary).
5. D-refined-labels-permission and D-license.

## Limitations

- No result here is a clinical measurement. Model EF/volumes are not compared with normal ranges.
- Agreement between CineMA checkpoints is not accuracy; they share an architecture and pre-training.
- Public-data results come from ten ACDC patients and are exploratory; these patients are a development set (T33).
- Re-runs on this GPU are not always bit-identical, even with deterministic settings (T34; at most 0.27 EF points observed on
  selected pairs; T41: reaches the measured frames when the crop window moves). Observed maxima, not tolerances.
- Instability-error relations are many uncorrected correlations on 10 development patients; part of them reflects predictions
  shared by score and outcome (T44).

## Next step

See `NEXT_STEPS.md`. Stopped for independent review after T51-T56 (2026-12-27). Held-out QC execution is not authorised. The locked run needs the data (T08 paused),
an approved final protocol and a lead-created lock. No training, clinical work, downloads, lock creation, external
correspondence, new inference or access to the 40 locked cases happened in this step; T08 stays paused, T11 blocked and
P-nondeterminism-source deferred.
