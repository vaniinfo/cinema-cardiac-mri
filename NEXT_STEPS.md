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

**Lead decision, 2026-12-26.** Execute T01–T09 only, in order where dependencies permit. T08 replaces T-acdc-download. T04 covers the draft revision only. T05 resolves the wording decision. T10 and T11 retain the prior geometry and benchmark dependencies. Stop for review before locking, new inference, training, clinical work or releasing restricted results. Keep changes on `research-initialization`. Update status, handoff and test evidence at the checkpoint.

## Approved

| ID | Task | Approved | State | Waiting on |
|---|---|---|---|---|
| T01 | Correct family accuracy estimates. Average absolute errors across seeds within each patient before summarizing patients. Separately report signed bias, absolute error of the mean prediction and seed SD. Use consistent paired patient comparisons and test cancellation across seeds. | 2026-12-26 | Not started | None |
| T02 | Account for every expected patient × checkpoint pair (90 pilot, 360 locked). Record failures, empty structures and undefined outcomes. Report denominators and missingness. Require two observed positive votes out of three for a majority. Mark unresolved votes indeterminate and test missing seeds. | 2026-12-26 | Not started | None |
| T03 | Make basal, middle and apical contributions mutually exclusive for cancellation. Document overlap handling and test short stacks, reversed order and regional sums against total error. | 2026-12-26 | Not started | None |
| T04 | Implement minimum basal per-slice Dice with explicit empty-mask rules. Keep continuous results primary. Use <0.70 descriptively with 0.60 and 0.80 sensitivity checks. Keep HD95 continuous. Update and test scoring, then draft protocol v0.2 for review. | 2026-12-26 | Not started | None |
| T05 | Reframe the RV question around sensitivity to original versus refined references and changes in family rankings. Reconcile shared SOP evidence across documents. Avoid assuming different learned conventions. Documentation only. | 2026-12-26 | Not started | None |
| T06 | Revise geometry design only. Separate 5 to 10 mm subsampling from interpolated 5 to 8 mm resampling, synthetic phantoms, interpolation, crop shifts and native versus model-grid volumetry. Specify physical coverage and boundary handling. | 2026-12-26 | Not started | None |
| T07 | Strengthen lock checks for protocol, cohort manifests, scoring revision, model hashes, preprocessing, reference versions and analysis definitions. Test drift and pilot overlap with synthetic fixtures. Do not create the real lock. | 2026-12-26 | Not started | None |
| T08 | Retry the official ACDC download for the remaining 40 only using scripts/fetch_acdc_testing.py. Verify integrity. No alternate source or scoring. If unavailable, log the blocker and continue independent work. | 2026-12-26 | Not started | None |
| T09 | Recompute corrected summaries using existing ten-patient pilot predictions and original ACDC labels only. Preserve prior results. Check all 90 combinations and explain differences. No inference. If inputs are missing, report the gap. | 2026-12-26 | Not started | T01–T04 tested and existing pilot artifacts available. |
| T11 | Locked benchmark on 40 previously unexamined patients with nine checkpoints. Keep the ten pilot cases separate. Any combined 50-patient summary is descriptive only. | 2026-12-25 (conditional) | **Blocked** | T08, separate lead approval of v0.2 and evaluation, verified lock and applicable reference permissions. |
| T-rv-convention | Right-ventricle convention experiment: the shared annotation SOP as applied in ACDC vs RVOT-inclusive refined labels (Zhao 2024) | 2026-12-25 (plan) | Pilot run on 10 patients done; **results withheld** | Usage and publication permission for the refined labels (D-refined-labels-permission); the locked protocol. |
| T-physician-review-design | Method for a blinded physician review (`docs/physician_review_design.md`) | 2026-12-25 (plan) | Design only | No materials are generated or sent until separately approved. |

## In progress

None. Stopped at a review checkpoint (2026-12-26).

## Proposed (not approved)

| ID | Proposal | Source |
|---|---|---|
| T10 | Model sensitivity experiments on public data only. Label-only parts 1–2 are complete. Await separate approval of T06 design. | D-geometry-part3 |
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

## Deferred

| ID | Task | Reason |
|---|---|---|
| D-license-task | Add a licence for this repository's own code and documentation | Waiting for ownership and dependency licensing to be resolved (decision D-license). See `THIRD_PARTY_NOTICES.md`. |
| D-regional | Regional ED-to-ES measures (thickening, cavity-radius change) | Withheld until a clinician reviews proposed reference landmarks and sectors. These measures are geometric only, not strain or tissue tracking. |
| D-training | Any model training or fine-tuning | Not part of the current work. Each training task needs a separate explicit approval. |

## Open decisions (research lead)

| ID | Question |
|---|---|
| D-protocol-v0.2 | After reviewing the revised metrics and pilot results, approve and lock `docs/protocol_public_benchmark.md`? |
| D-acdc-source | If the ACDC server stays down: wait, or approve a named alternative source after a licence check? |
| D-geometry-part3 | Approve geometry experiment part 3 variations (protocol section 9)? |
| D-license | Which licence for this repository's own code and documentation, once ownership is confirmed? |
| D-refined-labels-permission | Usage and publication permission for the refined ACDC RV labels (no licence file published)? |
