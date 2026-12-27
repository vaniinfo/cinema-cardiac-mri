# Next steps (public task tracker)

Last updated: 2026-12-27 (T31–T40 approved). Working branch: `research-initialization`. Research prototype; nothing here is clinically validated.

This file tracks every public research and development task by status. It is updated at the end of every substantial task
(see "Session workflow" in `CLAUDE.md`), together with `STATUS.md`, `HANDOFF.md` and `automation/project_status.json`.
Clinical work is tracked only in the project team's local private documents and is not listed here.

**Status meanings**

- **Proposed**: a suggestion. Not approved. Must not be run until the research lead approves it.
- **Approved**: the research lead has approved it (date recorded). Not yet started, or waiting on a blocker.
- **In progress**: started and not finished.
- **Completed**: done. Findings are in `STATUS.md` and the linked document, or are withheld with the reason stated.
- **Deferred**: deliberately postponed, with the reason.

Approval comes only from the research lead. An external reviewer's recommendation is a proposal until the lead approves it.

**Lead decision, 2026-12-27, following review of 496f5b5.** Execute T31–T40 in dependency order. Use only synthetic fixtures and the existing ten public ACDC pilot cases with original labels. Only T34 permits new inference. T08 remains paused and T11 blocked. No training, dataset downloads, remaining 40 cases, clinical work or patient-image access outside the public pilot, restricted result release, external correspondence, real protocol lock or main changes. Record missing artifacts as blockers and continue independent work. Update tracking documents, run full tests and privacy checks, verify noreply author and committer, commit and push sanitized changes on `research-initialization` only. Stop for review.

**Historical decision, 2026-12-26, superseded after T30.** Execute T21–T30 in dependency order on the existing ten public ACDC pilot cases with original labels only. Only T27 permits new inference. If saved outputs are missing, record the blocker and continue independent tasks. Keep T08 paused and T11 blocked. No new downloads, training, clinical work, restricted results, remaining 40 cases, protocol lock or external correspondence. Update tracking documents, run the full suite and privacy checks, verify noreply author and committer, commit and push sanitized changes only on `research-initialization`. Stop for review.

**Historical scope, superseded after T10.** Execute T12–T20 in dependency order, then T10 only if its conditions pass. Keep T08 paused and T11 blocked. No training, clinical work, restricted result release, real lock creation or access to the remaining 40 cases. Keep changes on `research-initialization`. Update tracker, status, handoff and automation records, run tests and privacy checks, commit and push sanitized changes to this branch only. Stop for review.

**T16–T18 scope.** Reuse saved predictions for the ten public ACDC pilot patients and nine checkpoints (90 pairs), original labels only. No inference. Patients are the analysis units. Publish aggregate descriptive results only.

**D-geometry-design resolved for T10 only.** Follow protocol v0.2 section 9 on the same ten public pilot cases with fixed released checkpoints and original labels. Use the official baseline and change one factor at a time. Compare both even and odd 5→10 mm offsets against common original 5 mm masks and corresponding subsampled references. Report the single 5 mm stack as a case study. Compare interpolated 5→8 mm against native 5 mm references and label this as simulation. Compare linear and nearest image interpolation, ±10 mm crop shifts along each in-plane axis, and native versus model-grid volumes. Track physical coverage and edge effects. Use phantoms for label-only checks.

## Approved

| ID | Task | Approved | State | Waiting on |
|---|---|---|---|---|
| T31 | Integrate joint same-checkpoint voting into standard benchmark summaries. Include all result-affecting scoring and analysis dependencies in lock checks. Test synthetic end-to-end results, missing votes and rejection after analysis code drift. Use synthetic locks only. | 2026-12-27 | Pending | None |
| T32 | Trace final-slice information with unique slice intensities and terminal markers across full planes, origins and orientations at 5, 8 and 10 mm. Quantify fill, copying, interpolation and restored masks separately from physical coverage. Preserve official preprocessing. | 2026-12-27 | Pending | None |
| T33 | Correct the voting explanation. Two majorities of two among three share at least one checkpoint, possibly only one. Reconcile current protocol references and distinguish ten pilot from 40 held-out cases. Preserve historical versions. | 2026-12-27 | Pending | T31–T32 |
| T34 | Targeted follow-up to T27 (P-repeat-varying-pairs). Prespecify repeat count, settings and metrics before running. Repeat only the 13 previously varying pilot checkpoint–patient pairs under official and deterministic settings. Verify inputs, record runtime and failures, compare full masks, ED/ES and measurements. Report selection bias. No expansion. | 2026-12-27 | Pending | Prespecification, verified inputs and passing relevant tests |
| T35 | Review segmentation robustness, preprocessing perturbations, resampling boundaries, uncertainty and automated cardiac QC (P-stability-literature). Record searches, verified identifiers, publication type, full-text vs abstract access and limits on novelty claims. | 2026-12-27 | Pending | None |
| T36 | Specify reference-independent instability measures from saved pilot predictions. Define shifts, seed aggregation, missingness and patient unit before evaluation. Keep expert labels out of score construction. | 2026-12-27 | Pending | T35 and saved predictions |
| T37 | Evaluate candidate measures descriptively against original expert-reference errors using saved outputs only. Account for all ten patients and repeated checkpoints. No clinical thresholds or validation claims. | 2026-12-27 | Pending | T36 |
| T38 | Draft manuscript outline and Methods with placeholders for pending work. Distinguish exploratory pilot analyses from planned frozen evaluation. | 2026-12-27 | Pending | Available methods and findings |
| T39 | Prepare reproducible study design diagram and aggregate figures with denominators, units, uncertainty and exploratory labels. Exclude individual results and patient images. | 2026-12-27 | Pending | Available aggregate results |
| T40 | Draft protocol v0.5 and readiness assessment. Reconcile current references, unresolved permissions, reproducibility decisions and blockers. Leave protocol unapproved and unlocked. | 2026-12-27 | Pending | T31–T39 findings and blockers |
| T08 | Retry the official ACDC download for the remaining 40 only using scripts/fetch_acdc_testing.py. Verify integrity. No alternate source or scoring. If unavailable, log the blocker and continue independent work. | 2026-12-26 | **Paused** (lead decision 2026-12-26). Last retried 09:09-09:36, server unreachable on all 6 attempts; 0 files downloaded. Not retried since; access options documented in `docs/acdc_access.md` (T19) | A new lead decision; the official ACDC server; no alternative source without approval (D-acdc-source). |
| T11 | Locked benchmark on 40 previously unexamined patients with nine checkpoints. Keep the ten pilot cases separate. Any combined 50-patient summary is descriptive only. | 2026-12-25 (conditional) | **Blocked** | Verified data, applicable reference permissions, separate lead approval of the final protocol and explicit run approval, and a lead-created lock verified by the code. |
| T-rv-convention | RV reference sensitivity (reframed by T05): how each family's RV errors and the family ranking change between the original ACDC masks and the RVOT-inclusive refined labels (Zhao 2024) | 2026-12-25 (plan) | Pilot run on 10 patients done; **results withheld** | Usage and publication permission for the refined labels (D-refined-labels-permission); the locked protocol. |
| T-physician-review-design | Method for a blinded physician review (`docs/physician_review_design.md`) | 2026-12-25 (plan) | Design only | No materials are generated or sent until separately approved. |

## In progress

None. T31–T40 approved and awaiting execution.

## Proposed (not approved)

| ID | Proposal | Source |
|---|---|---|
| P-research-topics | Further research topics and their novelty assessment | `docs/research_topics.md`, `docs/novelty_matrix.md`, `docs/protocol_proposal.md`. None of these run until approved. |

## Completed

| ID | Task | Date | Where documented |
|---|---|---|---|
| M1 | Pinned environment; one checkpoint on CineMA's bundled public sample (probably an ACDC training case: shows the pipeline runs, not accuracy) | 2026-11-18 | `STATUS.md`, `docs/REPRODUCIBILITY.md` |
| M2 | DICOM inventory, conversion with verified geometry, segmentation, model-grid volumes/EF, cine videos; geometry tests | 2026-11-29 | `docs/methodology.md` |
| M3 | Guideline audit: measurement code mapped to SCMR/AHA rules | 2026-11-29 | `docs/measurement_rules.md` |
| M4 | ACDC technical pilot: 10 held-out test patients, three seed-0 checkpoints, against expert masks | 2026-11-29 | `docs/public_reference_validation.md` |
| M5 | Literature verification against primary sources; shared ACDC/M&Ms/M&Ms-2 annotation SOP confirmed | 2026-12-25 | `docs/literature_evidence_inventory.md` |
| M6 | Nine-checkpoint pilot benchmark on the same 10 ACDC patients (original labels reported; refined-RV-label results withheld) | 2026-12-25 | `STATUS.md`, `docs/public_reference_validation.md` |
| M7 | Geometry round trip, labels only (no model) | 2026-12-25 | `STATUS.md` |
| M8 | Public-release preparation: private layer, synthetic examples, privacy check, fresh-install verification | 2026-12-26 | `docs/REPRODUCIBILITY.md` |
| M9 | First public release pushed (`main` and `research-initialization`) | 2026-12-26 | `HANDOFF.md` |
| M10 | Permanent session workflow and this tracker added | 2026-12-26 | `CLAUDE.md` |
| T01 | Corrected family accuracy estimates: per patient mean over seeds of absolute error; signed bias, absolute error of the mean prediction, seed SD and cross-seed cancellation reported separately; consistent paired comparisons | 2026-12-26 | `cinepipe/benchmark_summary.py`, protocol v0.2 section 6; tests `tests/test_benchmark_v02.py` |
| T02 | Accounting of every expected pair; denominators and missingness; 2-of-3 observed-vote rule with indeterminate results; missing-seed tests | 2026-12-26 | same |
| T03 | Mutually exclusive basal/mid/apical regions (shared slices go to basal); short-stack, reversed-order and sum tests | 2026-12-26 | `cinepipe/benchmark.py`, protocol v0.2 section 5 |
| T04 | Minimum basal per-slice Dice with explicit empty-slice rules; poor-local flag < 0.70 with 0.60/0.80 sensitivity; HD95 continuous only; scoring updated and tested; protocol v0.2 **drafted for review** (not approved, not locked) | 2026-12-26 | `cinepipe/benchmark_scoring.py`, `docs/protocol_public_benchmark.md` |
| T05 | RV question reframed as reference sensitivity; shared-SOP evidence reconciled across documents (documentation only) | 2026-12-26 | protocol v0.2 sections 1, 7, 8; `docs/research_topics.md`, `docs/novelty_matrix.md`, `docs/protocol_proposal.md`, `docs/literature_evidence_inventory.md` |
| T06 | Geometry design revised (design only): subsampling vs interpolated resampling, phantoms, interpolation, window shifts, native vs model-grid volumetry, physical coverage and boundary handling | 2026-12-26 | protocol v0.2 section 9 |
| T07 | Lock checks for protocol, cohort, code, checkpoints, preprocessing, references and analysis definitions; drift and pilot-overlap tests on synthetic fixtures; the real lock was **not** created | 2026-12-26 | `cinepipe/benchmark_lock.py`, protocol v0.2 section 0 |
| T09 | Corrected summaries from the saved ten-patient pilot predictions, original labels only, no inference; all 90 pairs scored and reproduced; differences explained | 2026-12-26 | `docs/public_reference_validation.md` ("Corrected nine-checkpoint pilot summaries"); local run folder |
| T12 | Patient flag counts on the full expected patient x family x ventricle grid; failed seeds retained; absent families indeterminate; two observed matching votes of three. Pilot counts unchanged (no missing pairs) | 2026-12-26 | `cinepipe/benchmark_summary.py`; protocol v0.3 section 6 |
| T13 | Reference sensitivity on one complete cohort per outcome (n and exclusions reported; no ranking on an empty cohort); available-case results secondary. Tested on synthetic references only | 2026-12-26 | same; protocol v0.3 section 6 |
| T14 | Unpacked inputs verified file by file against the source archives before inference, or freshly extracted into a new folder and verified; wired into the pilot, locked and re-scoring paths. The ten pilot folders verified identical | 2026-12-26 | `cinepipe/input_verification.py`; protocol v0.3 section 0 |
| T15 | Regression tests for T12-T14 (11 tests; the lead's cases A/B, empty intersection, clean / stale / altered / partial inputs); targeted and full suites pass | 2026-12-26 | `tests/test_benchmark_t12_t15.py` |
| T16 | Overlap scores vs EF / EDV / ESV errors; EF within 5 pp vs poor basal contour (0.60 / 0.70 / 0.80), two-of-three rule; saved scores, no inference | 2026-12-26 | `docs/public_reference_validation.md` (T16-T18 section); `scripts/benchmark_relations.py` |
| T17 | Slice cancellation (within and between basal / mid / apical regions) at ED and ES; ED-ES cancellation in stroke volume vs proportional EDV/ESV errors that preserve EF | 2026-12-26 | same |
| T18 | Within-family seed SD vs absolute error, by outcome, LV and RV separately (descriptive) | 2026-12-26 | same |
| T19 | ACDC access options, provenance and outstanding permissions documented; no downloads, no retries | 2026-12-26 | `docs/acdc_access.md` |
| T20 | Protocol v0.3 drafted (**unapproved, unlocked**) and readiness checklist for the locked run | 2026-12-26 | `docs/protocol_public_benchmark.md`, `docs/benchmark_readiness_checklist.md` |
| T10 | Limited public geometry pilot: ten pilot cases, nine checkpoints, original labels; baseline re-run; nearest interpolation; +-10 mm crop shifts; 5 mm case study (even/odd subsampling, 5->8 mm simulation); native vs model-grid volumes; coverage and edges; label-only phantoms. 567 inferences, 0 failures, 62.5 min GPU inference | 2026-12-26 | `docs/geometry_pilot_results.md` |
| T21 | Joint (same-checkpoint) vs separate majority votes for EF within 5 pp AND min basal Dice < 0.70 (0.60/0.80): separate rule reproduces T16; joint rule removes one patient in 4 of 18 tables, never adds; no missing seeds in the pilot (missingness tested synthetically). Joint rule made primary in protocol v0.4. Saved scores, no inference | 2026-12-26 | `docs/followup_results_T21_T27.md`; `scripts/flag_rule_comparison.py`; tests `tests/test_t21_joint_votes.py` |
| T22 | Coverage description corrected: half-to-even rounds 15/19 slices up and 17/21 down; last 5 mm lost in both directions (outside grid, or edge model slice zero-filled/edge-held depending on floating-point rounding: zero in 25-27 of 40 oblique grids); 8 mm overhang is an edge copy, not zero. Synthetic only; official preprocessing unchanged; T10 doc and checklist corrected (dated) | 2026-12-26 | `docs/followup_results_T21_T27.md`; `scripts/coverage_rounding_check.py`; tests `tests/test_t22_coverage_rounding.py` |
| T23 | Patient-level crop (worst of four directions) and interpolation change distributions by family and ventricle: medians ~1-7 ml and 1-3 EF points; RV dominates; crop changed RV EF > 5 points in at least one seed for 6 of 10 patients, 2 of 10 in >= 2 of 3 seeds. Aggregation rules defined in code before reading results; thresholds exploratory. No inference | 2026-12-26 | `docs/followup_results_T21_T27.md`; `scripts/geometry_followup.py`; tests `tests/test_geometry_followup.py` |
| T24 | Ten largest volume and ten largest EF changes: all RV, 3-4 patients, no edge contact, change concentrated in one end slice (mostly basal); agreement with the expert improved about as often as it worsened. Saved predictions and original masks | 2026-12-26 | same |
| T25 | Instability vs basal disagreement, regional and ED-ES cancellation (Spearman, n = 10 per group, descriptive): crop EF instability larger where min basal Dice lower in all six groups (-0.38 to -0.72); others weak or inconsistent; groups < 3 patients suppressed in public tables | 2026-12-26 | same |
| T26 | LV mass sensitivity (ED, 1.05 g/ml, model grid): crop median 1.2-1.8 g, interpolation 1.6-4.0 g, no patient > 10 g; mass defined in 90/90 pairs per condition; grid effects <= 3.4 g | 2026-12-26 | same |
| T27 | Prespecified repeatability (prespec commit b0dd7cd before the run): 3 patients x 3 seed-0 checkpoints x 5 repeats x official/deterministic = 90 inferences, 0 failures, ~10 min GPU. All repeats bit-identical in both settings, and identical to T10 and 2026-12-25 predictions; deterministic ~5% slower. None of the 13 pairs that varied in T10 was in the subset, so their cause is unresolved. MONAI sets CUBLAS_WORKSPACE_CONFIG in every run | 2026-12-26 | `docs/repeatability_prespec_T27.md`, `docs/followup_results_T21_T27.md`; `scripts/repeatability_pilot.py` |
| T28 | Aggregate tables and figures (denominators, missingness, units, exploratory labels; no IDs or per-patient values; groups < 3 suppressed) | 2026-12-26 | `docs/figures/T28/`; `scripts/aggregate_figures.py` |
| T29 | Draft requests for official ACDC access and refined RV label permission. **Not sent**; recipients' addresses not verified; sender details left as placeholders | 2026-12-26 | `docs/drafts/` |
| T30 | Research topics (topic 11 added; 4 and 9 updated), novelty matrix revision, protocol **v0.4 draft (unapproved, unlocked)**, readiness checklist (A9, A10, E4-E6), limitations and unresolved decisions | 2026-12-26 | `docs/research_topics.md`, `docs/novelty_matrix.md`, `docs/protocol_public_benchmark.md`, `docs/benchmark_readiness_checklist.md` |

## Deferred

| ID | Task | Reason |
|---|---|---|
| D-license-task | Add a licence for this repository's own code and documentation | Waiting for ownership and dependency licensing to be resolved (decision D-license). See `THIRD_PARTY_NOTICES.md`. |
| D-regional | Regional ED-to-ES measures (thickening, cavity-radius change) | Withheld until a clinician reviews proposed reference landmarks and sectors. These measures are geometric only, not strain or tissue tracking. |
| D-training | Any model training or fine-tuning | Not part of the current work. Each training task needs a separate explicit approval. |

## Open decisions (research lead)

| ID | Question |
|---|---|
| D-protocol-v0.2 | Review the v0.4 draft (supersedes v0.3) (`docs/protocol_public_benchmark.md`), the readiness checklist and the T10/T16-T18/T21-T27 pilot evidence. Final protocol approval, lock creation and T11 execution remain separate decisions. |
| D-geometry-findings | After T10, T22 and T27: (a) accept run-to-run GPU non-determinism with a stated tolerance (T10: at most 0.44 ml / 0.27 pp at reference frames), require deterministic settings (T27: identical results, about 5% slower, on 9 pairs that never varied), or first approve a targeted repeat of the 13 pairs that varied (P-repeat-varying-pairs); (b) coverage: the last 5 mm of an odd-count 5 mm stack never reaches the model, and 8 mm stacks gain an edge copy or lose a whole slice depending on slice count (T22). Any protocol or preprocessing action? The slice spacing of the 40 locked patients is unknown until downloaded. |
| D-acdc-source | If the ACDC server stays down: wait, approve sending the T29 draft to the data owners, or approve a named alternative source after a licence check? |
| D-license | Which licence for this repository's own code and documentation, once ownership is confirmed? |
| D-refined-labels-permission | Usage and publication permission for the refined ACDC RV labels (no licence file published)? Approve sending the T29 draft request? |
