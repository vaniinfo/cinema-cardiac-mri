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

## Approved

| ID | Task | Approved | State | Waiting on |
|---|---|---|---|---|
| T-acdc-download | Download the 40 remaining ACDC test patients (101-150, held out for all three SAX checkpoint families) from the official source with `scripts/fetch_acdc_testing.py` | 2026-12-25 (plan Phases A-I) | **Blocked** | The official ACDC server was unreachable on all 18 attempts on 2026-12-25/26. No alternative source without approval (decision D-acdc-source). |
| T-locked-benchmark | Full 50-patient ACDC benchmark, all nine official checkpoints, under the locked protocol (`docs/protocol_public_benchmark.md`) | 2026-12-25 (plan, conditional) | Not started | Protocol v0.2 decision and lock file (D-protocol-v0.2); T-acdc-download. The code refuses the locked run without `configs/public_benchmark_lock.json`. |
| T-geometry-experiments | Controlled geometry experiments on public data (how the model's 10 mm slice grid affects volumes) | 2026-12-25 (plan) | Parts 1-2 done as a label-only round trip; model-sensitivity part not started | Approval of part 3 variations (D-geometry-part3). |
| T-rv-convention | Right-ventricle convention experiment: the shared annotation SOP as applied in ACDC vs RVOT-inclusive refined labels (Zhao 2024) | 2026-12-25 (plan) | Pilot run on 10 patients done; **results withheld** | Reframing decision (D-rv-reframe); usage and publication permission for the refined labels (D-refined-labels-permission); the locked protocol. |
| T-physician-review-design | Method for a blinded physician review (`docs/physician_review_design.md`) | 2026-12-25 (plan) | Design only | No materials are generated or sent until separately approved. |

## In progress

None. Stopped at a review checkpoint (2026-12-26).

## Proposed (not approved)

| ID | Proposal | Source |
|---|---|---|
| P-protocol-v0.2 | Replace the HD95-only "poor local agreement" flag (it never triggers in the pilot) with a minimum basal-slice Dice below 0.70, then lock the protocol by hash | `docs/protocol_public_benchmark.md`; decision D-protocol-v0.2 |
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
| D-protocol-v0.2 | Adopt the basal-slice Dice flag and lock `docs/protocol_public_benchmark.md`? |
| D-rv-reframe | Accept the reframed RV-convention experiment (shared SOP as applied vs RVOT-inclusive refined labels)? |
| D-acdc-source | If the ACDC server stays down: wait, or approve a named alternative source after a licence check? |
| D-geometry-part3 | Approve geometry experiment part 3 variations (protocol section 9)? |
| D-license | Which licence for this repository's own code and documentation, once ownership is confirmed? |
| D-refined-labels-permission | Usage and publication permission for the refined ACDC RV labels (no licence file published)? |
