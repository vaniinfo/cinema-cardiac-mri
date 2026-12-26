# Next steps (public task tracker)

Last updated: 2026-12-26 (after T12-T20 and T10). Working branch: `research-initialization`. Research prototype; nothing here is clinically validated.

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

**Lead decision, 2026-12-26, after review of 1043c41.** Execute T21–T30 in dependency order on the existing ten public ACDC pilot cases with original labels only. Only T27 permits new inference. If saved outputs are missing, record the blocker and continue independent tasks. Keep T08 paused and T11 blocked. No new downloads, training, clinical work, restricted results, remaining 40 cases, protocol lock or external correspondence. Update tracking documents, run the full suite and privacy checks, verify noreply author and committer, commit and push sanitized changes only on `research-initialization`. Stop for review.

**Historical scope, superseded after T10.** Execute T12–T20 in dependency order, then T10 only if its conditions pass. Keep T08 paused and T11 blocked. No training, clinical work, restricted result release, real lock creation or access to the remaining 40 cases. Keep changes on `research-initialization`. Update tracker, status, handoff and automation records, run tests and privacy checks, commit and push sanitized changes to this branch only. Stop for review.

**T16–T18 scope.** Reuse saved predictions for the ten public ACDC pilot patients and nine checkpoints (90 pairs), original labels only. No inference. Patients are the analysis units. Publish aggregate descriptive results only.

**D-geometry-design resolved for T10 only.** Follow protocol v0.2 section 9 on the same ten public pilot cases with fixed released checkpoints and original labels. Use the official baseline and change one factor at a time. Compare both even and odd 5→10 mm offsets against common original 5 mm masks and corresponding subsampled references. Report the single 5 mm stack as a case study. Compare interpolated 5→8 mm against native 5 mm references and label this as simulation. Compare linear and nearest image interpolation, ±10 mm crop shifts along each in-plane axis, and native versus model-grid volumes. Track physical coverage and edge effects. Use phantoms for label-only checks.

## Approved

| ID | Task | Approved | State | Waiting on |
|---|---|---|---|---|
| T21 | Compare joint and separate majority votes. Primary flag requires EF absolute error ≤5 pp AND minimum basal Dice <0.70 in the same checkpoint, then two of three observed votes. Repeat at 0.60 and 0.80. Preserve missingness, report denominators and discrepancies, test split majorities and missing seeds. | 2026-12-26 | Pending | None |
| T22 | Correct the coverage description. Test rounding up and down on 15, 17, 19 and 21 slices at 5 mm and representative 8 mm stacks. Verify alignment, boundary fill and restored extent with synthetic masks. Preserve official preprocessing. | 2026-12-26 | Pending | None |
| T23 | Report patient-level crop and interpolation change distributions by family and ventricle. Include median, IQR, maximum, unique patients exceeding 5/10 EF points and 10/20/30 mL, and recurrence across seeds. Define how directions and seeds are aggregated. Thresholds are exploratory. | 2026-12-26 | Pending | Saved pilot outputs |
| T24 | Investigate largest changes with saved predictions and original expert masks. Check edge contact, phase, region and whether reference agreement improves or worsens. | 2026-12-26 | Pending | T23 and retained masks |
| T25 | Relate instability to basal disagreement, regional cancellation and ED versus ES cancellation. Keep analyses descriptive. | 2026-12-26 | Pending | T21, T23–T24 and retained outputs |
| T26 | Extend sensitivity analysis to LV mass using retained myocardial masks. Document phase, density, grid and missingness. | 2026-12-26 | Pending | Retained masks |
| T27 | Limited repeatability study only. Prespecify a small pilot subset and fixed checkpoints before running. Repeat 3–5 times each under official and deterministic settings. Keep official baseline primary. Record settings, runtime, failures, mask agreement and measurement variation. Avoid universal tolerance claims. | 2026-12-26 | Pending | T21–T22 checks, verified inputs and passing tests |
| T28 | Generate reproducible aggregate tables and figures with patient denominators, missingness, units and exploratory labels. Keep patient images and individual results local. | 2026-12-26 | Pending | Available T21–T27 results |
| T29 | Draft requests for official ACDC access and refined RV label permission. Do not send. | 2026-12-26 | Pending | None |
| T30 | Revise research questions, novelty assessment, protocol v0.4 and readiness checklist. Document limitations and unresolved decisions. Leave draft unapproved and unlocked. | 2026-12-26 | Pending | T21–T29 findings and blockers |
| T08 | Retry the official ACDC download for the remaining 40 only using scripts/fetch_acdc_testing.py. Verify integrity. No alternate source or scoring. If unavailable, log the blocker and continue independent work. | 2026-12-26 | **Paused** (lead decision 2026-12-26). Last retried 09:09-09:36, server unreachable on all 6 attempts; 0 files downloaded. Not retried since; access options documented in `docs/acdc_access.md` (T19) | A new lead decision; the official ACDC server; no alternative source without approval (D-acdc-source). |
| T11 | Locked benchmark on 40 previously unexamined patients with nine checkpoints. Keep the ten pilot cases separate. Any combined 50-patient summary is descriptive only. | 2026-12-25 (conditional) | **Blocked** | Verified data, applicable reference permissions, separate lead approval of the final protocol and explicit run approval, and a lead-created lock verified by the code. |
| T-rv-convention | RV reference sensitivity (reframed by T05): how each family's RV errors and the family ranking change between the original ACDC masks and the RVOT-inclusive refined labels (Zhao 2024) | 2026-12-25 (plan) | Pilot run on 10 patients done; **results withheld** | Usage and publication permission for the refined labels (D-refined-labels-permission); the locked protocol. |
| T-physician-review-design | Method for a blinded physician review (`docs/physician_review_design.md`) | 2026-12-25 (plan) | Design only | No materials are generated or sent until separately approved. |

## In progress

None. Stopped for independent review after T12-T20 and T10 (2026-12-26).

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

## Deferred

| ID | Task | Reason |
|---|---|---|
| D-license-task | Add a licence for this repository's own code and documentation | Waiting for ownership and dependency licensing to be resolved (decision D-license). See `THIRD_PARTY_NOTICES.md`. |
| D-regional | Regional ED-to-ES measures (thickening, cavity-radius change) | Withheld until a clinician reviews proposed reference landmarks and sectors. These measures are geometric only, not strain or tissue tracking. |
| D-training | Any model training or fine-tuning | Not part of the current work. Each training task needs a separate explicit approval. |

## Open decisions (research lead)

| ID | Question |
|---|---|
| D-protocol-v0.2 | Review the v0.3 draft (`docs/protocol_public_benchmark.md`), the readiness checklist and the T10/T16-T18 pilot evidence. Final protocol approval, lock creation and T11 execution remain separate decisions. |
| D-geometry-findings | After T10: (a) accept run-to-run GPU non-determinism with a stated tolerance (observed at most 0.44 ml / 0.27 pp at reference frames), or require deterministic inference settings for the locked run; (b) whether the coverage rounding (round half to even drops one 5 mm end slice of an odd 5 mm stack) needs any protocol action. (b) affects only stacks whose spacing is not 10 mm; the slice spacing of the 40 locked patients is unknown until they are downloaded. |
| D-acdc-source | If the ACDC server stays down: wait, or approve a named alternative source after a licence check? |
| D-license | Which licence for this repository's own code and documentation, once ownership is confirmed? |
| D-refined-labels-permission | Usage and publication permission for the refined ACDC RV labels (no licence file published)? |
