# Next steps (public task tracker)

Last updated: 2026-12-26. Working branch: `research-initialization`. Research prototype; nothing here is clinically validated.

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

**Lead decision, 2026-12-26, following the T01–T09 review.** Execute T12–T20 in dependency order, then T10 only if its conditions pass. Keep T08 paused and T11 blocked. No training, clinical work, restricted result release, real lock creation or access to the remaining 40 cases. Keep changes on `research-initialization`. Update tracker, status, handoff and automation records, run tests and privacy checks, commit and push sanitized changes to this branch only. Stop for review.

**T16–T18 scope.** Reuse saved predictions for the ten public ACDC pilot patients and nine checkpoints (90 pairs), original labels only. No inference. Patients are the analysis units. Publish aggregate descriptive results only.

**D-geometry-design resolved for T10 only.** Follow protocol v0.2 section 9 on the same ten public pilot cases with fixed released checkpoints and original labels. Use the official baseline and change one factor at a time. Compare both even and odd 5→10 mm offsets against common original 5 mm masks and corresponding subsampled references. Report the single 5 mm stack as a case study. Compare interpolated 5→8 mm against native 5 mm references and label this as simulation. Compare linear and nearest image interpolation, ±10 mm crop shifts along each in-plane axis, and native versus model-grid volumes. Track physical coverage and edge effects. Use phantoms for label-only checks.

## Approved

| ID | Task | Approved | State | Waiting on |
|---|---|---|---|---|
| T12 | Correct patient_flag_counts using the expected patient × family × ventricle grid. Retain failures and count fully missing families as indeterminate. Require two observed matching votes out of three. | 2026-12-26 | Pending | None |
| T13 | For each outcome in reference_sensitivity, use one complete patient cohort across all families and both references for means, changes and rankings. Report n and exclusions. Available-case results are secondary. No ranking on an empty intersection. Synthetic references only. | 2026-12-26 | Pending | None |
| T14 | Verify extracted inputs against locked source archives before inference or freshly extract into an isolated directory and verify. Never trust an existing directory alone. Develop with synthetic fixtures only. | 2026-12-26 | Pending | None |
| T15 | Add regression tests for T12–T14. Include one family with three passes and another entirely missing. Test original/refined errors A (1/1, 9/missing), B (2/2 on first case only), expecting zero paired change and no reversal. Include empty intersection and clean, stale, altered and partial inputs. Run targeted tests and full suite. | 2026-12-26 | Pending | T12–T14 |
| T16 | Relate whole-volume Dice, minimum basal Dice and HD95 to absolute EF, EDV and ESV errors. Cross-tabulate EF error ≤5 percentage points against basal Dice <0.70, varying cutoff to 0.60 and 0.80. Report patient counts by family and ventricle using the two-of-three rule, including indeterminate outcomes. | 2026-12-26 | Pending | T15 passing |
| T17 | Quantify cancellation of signed slice errors across basal, mid and apical regions at ED and ES. Separate ED–ES cancellation in stroke volume from proportional EDV and ESV errors preserving EF. | 2026-12-26 | Pending | T15 passing |
| T18 | Compare within-family seed variability with absolute error against the original reference by patient and outcome, separately for LV and RV. Descriptive only. | 2026-12-26 | Pending | T15 passing |
| T19 | Investigate legitimate ACDC access options and terms. Document provenance and outstanding permissions. No downloads or further retry loops. | 2026-12-26 | Pending | None |
| T20 | Draft protocol v0.3 and readiness checklist covering corrected statistics, input verification, lock checks and geometry details. Keep it unapproved and unlocked. | 2026-12-26 | Pending | T12–T19 findings |
| T10 | Run the limited public geometry pilot below under D-geometry-design. Stop for review afterward. | 2026-12-26 | Conditional | T12–T20 complete, fixes verified and targeted and full tests passing. Independent of T08. |
| T08 | Retry the official ACDC download for the remaining 40 only using scripts/fetch_acdc_testing.py. Verify integrity. No alternate source or scoring. If unavailable, log the blocker and continue independent work. | 2026-12-26 | **Blocked**: retried 2026-12-26 09:09-09:36, server unreachable on all 6 attempts; 0 files downloaded | The official ACDC server. Paused pending a new lead decision; no alternative source without approval (D-acdc-source). |
| T11 | Locked benchmark on 40 previously unexamined patients with nine checkpoints. Keep the ten pilot cases separate. Any combined 50-patient summary is descriptive only. | 2026-12-25 (conditional) | **Blocked** | Verified data, applicable reference permissions, separate lead approval of the final protocol and explicit run approval, and a lead-created lock verified by the code. |
| T-rv-convention | RV reference sensitivity (reframed by T05): how each family's RV errors and the family ranking change between the original ACDC masks and the RVOT-inclusive refined labels (Zhao 2024) | 2026-12-25 (plan) | Pilot run on 10 patients done; **results withheld** | Usage and publication permission for the refined labels (D-refined-labels-permission); the locked protocol. |
| T-physician-review-design | Method for a blinded physician review (`docs/physician_review_design.md`) | 2026-12-25 (plan) | Design only | No materials are generated or sent until separately approved. |

## In progress

None.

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

## Deferred

| ID | Task | Reason |
|---|---|---|
| D-license-task | Add a licence for this repository's own code and documentation | Waiting for ownership and dependency licensing to be resolved (decision D-license). See `THIRD_PARTY_NOTICES.md`. |
| D-regional | Regional ED-to-ES measures (thickening, cavity-radius change) | Withheld until a clinician reviews proposed reference landmarks and sectors. These measures are geometric only, not strain or tissue tracking. |
| D-training | Any model training or fine-tuning | Not part of the current work. Each training task needs a separate explicit approval. |

## Open decisions (research lead)

| ID | Question |
|---|---|
| D-protocol-v0.2 | After T20 and T10, review the revised draft and pilot evidence. Final protocol approval, lock creation and T11 execution remain separate decisions. |
| D-acdc-source | If the ACDC server stays down: wait, or approve a named alternative source after a licence check? |
| D-license | Which licence for this repository's own code and documentation, once ownership is confirmed? |
| D-refined-labels-permission | Usage and publication permission for the refined ACDC RV labels (no licence file published)? |
