# STATUS (public)

Last updated: 2026-12-26. Research prototype; nothing here is clinically validated.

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

- The ACDC data server (humanheart-project.creatis.insa-lyon.fr) was unreachable for all 18 download attempts between
  2026-12-25 21:55 and 2026-12-26 00:51. The 40 remaining test patients are not downloaded. `scripts/fetch_acdc_testing.py` can
  be rerun; no alternative source will be used without approval.

## Decisions pending (research lead)

1. Protocol v0.2: replace the degenerate "poor local agreement" flag (HD95 only) with a minimum basal-slice Dice below 0.70,
   then lock the protocol.
2. Accept the reframed RV-convention experiment (shared SOP; original vs refined labels).
3. What to do if the ACDC server stays down.
4. Geometry experiment part 3 variations.

## Limitations

- No result here is a clinical measurement. Model EF/volumes are not compared with normal ranges.
- Agreement between CineMA checkpoints is not accuracy; they share an architecture and pre-training.
- Public-data results come from ten ACDC patients and are exploratory.

## Next step

See `NEXT_STEPS.md` for every task by status.

Stopped at a review checkpoint. Do not run the locked 40-case benchmark until the protocol is approved and locked and the data
are available. No training or fine-tuning without an explicit decision.
