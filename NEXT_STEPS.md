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
| T08 | Retry the official ACDC download for the remaining 40 only using scripts/fetch_acdc_testing.py. Verify integrity. No alternate source or scoring. If unavailable, log the blocker and continue independent work. | 2026-12-26 | **Blocked**: retried 2026-12-26 09:09-09:36, server unreachable on all 6 attempts; 0 files downloaded | The official ACDC server. Retry later; no alternative source without approval (D-acdc-source). |
| T11 | Locked benchmark on 40 previously unexamined patients with nine checkpoints. Keep the ten pilot cases separate. Any combined 50-patient summary is descriptive only. | 2026-12-25 (conditional) | **Blocked** | T08 (data), lead approval of protocol v0.2 and of the evaluation (D-protocol-v0.2), a lock created by the lead and verified by the code (`cinepipe.benchmark_lock`), applicable reference permissions. |
| T-rv-convention | RV reference sensitivity (reframed by T05): how each family's RV errors and the family ranking change between the original ACDC masks and the RVOT-inclusive refined labels (Zhao 2024) | 2026-12-25 (plan) | Pilot run on 10 patients done; **results withheld** | Usage and publication permission for the refined labels (D-refined-labels-permission); the locked protocol. |
| T-physician-review-design | Method for a blinded physician review (`docs/physician_review_design.md`) | 2026-12-25 (plan) | Design only | No materials are generated or sent until separately approved. |

## In progress

None. Stopped at the review checkpoint after T01-T09 (2026-12-26): next steps need the lead's decisions below.

## Proposed (not approved)

| ID | Proposal | Source |
|---|---|---|
| T10 | Model sensitivity experiments on public data only. Label-only parts 1–2 are complete. The revised design (T06) is in `docs/protocol_public_benchmark.md` section 9; awaits separate approval. | D-geometry-design |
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
| D-protocol-v0.2 | Review the v0.2 draft (`docs/protocol_public_benchmark.md`) and the corrected pilot summaries; approve it, then create the lock (`configs/public_benchmark_lock.json`, contents in protocol section 0)? |
| D-acdc-source | If the ACDC server stays down: wait, or approve a named alternative source after a licence check? |
| D-geometry-design | Approve the revised geometry design (protocol v0.2 section 9), which would move T10 to Approved? |
| D-license | Which licence for this repository's own code and documentation, once ownership is confirmed? |
| D-refined-labels-permission | Usage and publication permission for the refined ACDC RV labels (no licence file published)? |
