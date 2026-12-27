# Next steps (public task tracker)

Last updated: 2026-12-27 (T41–T50 completed; stopped for review). Working branch: `research-initialization`. Research prototype; nothing here is clinically validated.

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

**Lead decision, 2026-12-27, following review of 4ba4a46.** Execute T41–T50 in dependency order. Limit experiments to saved ten-patient public pilot outputs with original references and synthetic fixtures. No new inference, training, dataset downloads, access to the remaining 40 patients, clinical data or clinical work, restricted results release, external correspondence, real protocol lock or main changes. T08 stays paused, T11 blocked and P-nondeterminism-source deferred. Record missing outputs as blockers without rerunning models. Continue independent tasks. Update tracking documents, run full tests and privacy checks, verify noreply author and committer, commit and push sanitized changes only on `research-initialization`. Stop for review.

**Historical decision, superseded after T40.** Execute T31–T40 in dependency order. Use only synthetic fixtures and the existing ten public ACDC pilot cases with original labels. Only T34 permits new inference. T08 remains paused and T11 blocked. No training, dataset downloads, remaining 40 cases, clinical work or patient-image access outside the public pilot, restricted result release, external correspondence, real protocol lock or main changes. Record missing artifacts as blockers and continue independent work. Update tracking documents, run full tests and privacy checks, verify noreply author and committer, commit and push sanitized changes on `research-initialization` only. Stop for review.

**Historical decision, 2026-12-26, superseded after T30.** Execute T21–T30 in dependency order on the existing ten public ACDC pilot cases with original labels only. Only T27 permits new inference. If saved outputs are missing, record the blocker and continue independent tasks. Keep T08 paused and T11 blocked. No new downloads, training, clinical work, restricted results, remaining 40 cases, protocol lock or external correspondence. Update tracking documents, run the full suite and privacy checks, verify noreply author and committer, commit and push sanitized changes only on `research-initialization`. Stop for review.

**Historical scope, superseded after T10.** Execute T12–T20 in dependency order, then T10 only if its conditions pass. Keep T08 paused and T11 blocked. No training, clinical work, restricted result release, real lock creation or access to the remaining 40 cases. Keep changes on `research-initialization`. Update tracker, status, handoff and automation records, run tests and privacy checks, commit and push sanitized changes to this branch only. Stop for review.

**T16–T18 scope.** Reuse saved predictions for the ten public ACDC pilot patients and nine checkpoints (90 pairs), original labels only. No inference. Patients are the analysis units. Publish aggregate descriptive results only.

**D-geometry-design resolved for T10 only.** Follow protocol v0.2 section 9 on the same ten public pilot cases with fixed released checkpoints and original labels. Use the official baseline and change one factor at a time. Compare both even and odd 5→10 mm offsets against common original 5 mm masks and corresponding subsampled references. Report the single 5 mm stack as a case study. Compare interpolated 5→8 mm against native 5 mm references and label this as simulation. Compare linear and nearest image interpolation, ±10 mm crop shifts along each in-plane axis, and native versus model-grid volumes. Track physical coverage and edge effects. Use phantoms for label-only checks.

## Approved

| ID | Task | Approved | State | Waiting on |
|---|---|---|---|---|
| T08 | Retry the official ACDC download for the remaining 40 only using scripts/fetch_acdc_testing.py. Verify integrity. No alternate source or scoring. If unavailable, log the blocker and continue independent work. | 2026-12-26 | **Paused** (lead decision 2026-12-26). Last retried 09:09-09:36, server unreachable on all 6 attempts; 0 files downloaded. Not retried since; access options documented in `docs/acdc_access.md` (T19) | A new lead decision; the official ACDC server; no alternative source without approval (D-acdc-source). |
| T11 | Locked benchmark on 40 previously unexamined patients with nine checkpoints. Keep the ten pilot cases separate. Any combined 50-patient summary is descriptive only. | 2026-12-25 (conditional) | **Blocked** | Verified data, applicable reference permissions, separate lead approval of the final protocol and explicit run approval, and a lead-created lock verified by the code. |
| T-rv-convention | RV reference sensitivity (reframed by T05): how each family's RV errors and the family ranking change between the original ACDC masks and the RVOT-inclusive refined labels (Zhao 2024) | 2026-12-25 (plan) | Pilot run on 10 patients done; **results withheld** | Usage and publication permission for the refined labels (D-refined-labels-permission); the locked protocol. |
| T-physician-review-design | Method for a blinded physician review (`docs/physician_review_design.md`) | 2026-12-25 (plan) | Design only | No materials are generated or sent until separately approved. |

## In progress

None. T41–T50 completed 2026-12-27; stopped for independent review.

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
| M4 | ACDC technical pilot: 10 test patients (held out from training; since used by us as the development set), three seed-0 checkpoints, against expert masks | 2026-11-29 | `docs/public_reference_validation.md` |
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

| T31 | Composite flag (joint primary, separate secondary) in the standard summaries; lock schema 3 adds the analysis-code import closure and environment pins (old lists missed e.g. `benchmark_relations.py`, `series_analysis.py`). Synthetic tests: indirect-module drift, new dependency, changed pin, old schema refused; end-to-end synthetic summary incl. missing seed. Real saved scores: reproduces T21 in 18/18 tables. Synthetic locks only | 2026-12-27 | `docs/followup_results_T31_T37.md`; `cinepipe.benchmark_lock`; `scripts/summarise_benchmark.py`; `tests/test_t31_lock_and_composite.py` |
| T32 | Full-plane end-slice tracing (unique slice intensities, terminal marker, slice-numbered restoration; 12 stacks x 21 geometries, official functions unchanged). New: the edge-centred slice of 15/19 x 5 mm stacks is part zero, part copy in 13-14 of 21 geometries; the last native slice is restored from it. 8 mm: 37.5-100% of last-slice content reaches the model. 0 geometry mismatches | 2026-12-27 | same; `cinepipe.slice_trace`; `scripts/slice_trace_check.py`; `tests/test_t32_slice_trace.py` |
| T33 | Voting explanation corrected (two 2-of-3 majorities share >= 1 checkpoint; rules differ when exactly one); exhaustive test over 729 patterns; dated correction in the T21 text; protocol v0.4 archived verbatim; "held out from training" vs "from us" made explicit for the pilot; stale "v0.2" current-state references updated | 2026-12-27 | same; `docs/protocol_versions/` |
| T34 | Targeted repeatability (prespec 7b29089 before inference): 13 varying pairs x 5 repeats x official/deterministic = 130 inferences, 0 failures. 10 of 13 pairs vary within one session in BOTH settings; at most 0.27 EF points / 0.44 ml / 0.4 g (observed maxima; the summary's "never at ED/ES frames" was wrong for moved windows, corrected by T41); both earlier masks reappear (9 of 13 pairs, official). Deterministic settings insufficient on this machine; selection bias reported; no extension | 2026-12-27 | `docs/repeatability_prespec_T34.md`, `docs/followup_results_T31_T37.md`; `scripts/repeatability_targeted.py` |
| T35 | Non-systematic literature search (31 logged query rows, 27 papers, abstracts only; 4 PubMed records re-checked): shift variance, TTA uncertainty and cardiac QC are published; no novelty claim | 2026-12-27 | `docs/literature_stability_T35.md` |
| T36 | Reference-independent instability measures specified before evaluation (commit dbc342e): S1-S6 + S1r, automatic phases, allow-list of prediction columns, seed mean with >= 2 of 3, all four shifts required; built from 540 saved T10 predictions | 2026-12-27 | `docs/instability_measures_spec_T36.md`; `cinepipe.instability`; `scripts/instability_measures.py`; `tests/test_t36_instability.py` |
| T37 | Descriptive evaluation against original-label errors (saved outputs; n = 10 per group): crop measures positive in 6 of 6 groups (S1 rho 0.22-0.90), interpolation mixed; S4/S5 partly positive by arithmetic; 38 uncorrected correlations on the development set; hypothesis-generating only | 2026-12-27 | `docs/followup_results_T31_T37.md`; `scripts/instability_vs_error.py` |
| T38 | Manuscript outline and Methods draft with placeholders; development pilot vs frozen evaluation kept apart | 2026-12-27 | `docs/drafts/T38_manuscript_outline_methods_DRAFT.md` |
| T39 | Study design diagram and aggregate figures (T32 end-slice counts, T37 correlations with bootstrap intervals labelled as a display, not prespecified); no individual results or images | 2026-12-27 | `docs/figures/T39/`; `scripts/study_figures.py` |
| T40 | Protocol **v0.5 draft (unapproved, unlocked)**; readiness checklist (A8, A9, A10, B5, C1b, C2, E4, E7); limitations and decisions reconciled | 2026-12-27 | `docs/protocol_public_benchmark.md`, `docs/benchmark_readiness_checklist.md` |
| T41 | Saved T34 repeats compared on the native grid, all 10 repeat pairs x 13 pairs x 2 settings (130/130 per setting, 0 missing, 0 undefined Dice). Window unchanged: 108 comparisons, 0 differ at ED/ES. Window moved (≤ 0.003 mm): 22 comparisons in 4 pairs, all differ at ED and ES (≤ 69 voxels, Dice ≥ 0.996); all measurement variation from those 4 pairs. T34 "never at ED/ES frames" corrected in results, protocol, STATUS, HANDOFF, NEXT_STEPS and checklist; observed maxima no longer worded as tolerances | 2026-12-27 | `docs/followup_results_T41_T46.md`; `scripts/t34_native_comparison.py` |
| T42 | Shift-only scores Q1–Q4 (baseline and expert inputs excluded) specified (spec 05871ff pushed before computing) and computed; 0 missing; Q1–Q3 near-identical rankings | 2026-12-27 | `docs/qc_scores_spec_T42_T45.md`; `scripts/qc_scores.py`; `src/cinepipe/qc_scores.py` |
| T43 | Crop effects under dataset frames (reference-dependent control), fixed baseline automatic frames and independent automatic frames; automatic ED/ES switched in 53–66 of 120 shift conditions per family, median 1 frame, max 4 | 2026-12-27 | `docs/followup_results_T41_T46.md` |
| T44 | Held-out-seed rotation (3 folds per family, n = 10 per fold, 0 missing): correlations with error shrink when score and outcome come from different checkpoints (e.g. ACDC RV S1 0.82 → mean 0.37) | 2026-12-27 | `docs/followup_results_T41_T46.md` |
| T45 | Candidates vs S1 and simple baselines (predicted EDV, EF): no candidate consistently better than S1; Q1–Q3/S1_BF largely the same signal as S1; simple baselines match in some groups (M&Ms-2 LV); coupling table; no thresholds | 2026-12-27 | `docs/followup_results_T41_T46.md` |
| T46 | Lock: runtime vs exact pins (0 mismatches now) and optional-analysis gating with spec and code-closure hashes; disabled/absent never run; synthetic tests only; no real lock | 2026-12-27 | `src/cinepipe/benchmark_lock.py`; `tests/test_t41_t46.py` |
| T47 | Full-text literature check (completes P-literature-fulltext): 9 journal papers checked (7 full text, 2 abstract only), proceedings/preprints searched, access level per paper; novelty matrix revised (failure-detection topic lowered) | 2026-12-27 | `docs/literature_fulltext_T47.md`, `docs/novelty_matrix.md` |
| T48 | Held-out 40-patient statistical plan **draft** (estimands, paired patient bootstrap, missingness, multiplicity, optional QC with held-out-seed primary); not executed | 2026-12-27 | `docs/drafts/T48_heldout_statistical_plan_DRAFT.md` |
| T49 | Manuscript Introduction and Methods revised with access-labelled citations; development and proposed analyses separated; pending results blank | 2026-12-27 | `docs/drafts/T49_manuscript_intro_methods_DRAFT.md` |
| T50 | Protocol **v0.6 draft (unapproved, unlocked)**, v0.5 archived verbatim; readiness report and checklist (A9, C1c, C2, E7, F4); official preprocessing and inference kept as proposed defaults | 2026-12-27 | `docs/protocol_public_benchmark.md`, `docs/readiness_report_v0.6.md` |

## Deferred

| ID | Task | Reason |
|---|---|---|
| D-license-task | Add a licence for this repository's own code and documentation | Waiting for ownership and dependency licensing to be resolved (decision D-license). See `THIRD_PARTY_NOTICES.md`. |
| D-regional | Regional ED-to-ES measures (thickening, cavity-radius change) | Withheld until a clinician reviews proposed reference landmarks and sectors. These measures are geometric only, not strain or tissue tracking. |
| D-training | Any model training or fine-tuning | Not part of the current work. Each training task needs a separate explicit approval. |
| P-nondeterminism-source | Locate the source of within-session non-repeatability (diagnostic only) | Deferred by the lead decision of 2026-12-27. T41 shows the measured frames change through tiny pass-2 window moves. |

## Open decisions (research lead)

| ID | Question |
|---|---|
| D-protocol-v0.2 | Review the v0.6 draft (supersedes v0.5 and v0.4, archived in `docs/protocol_versions/`), the T48 statistical plan draft and `docs/readiness_report_v0.6.md` (`docs/protocol_public_benchmark.md`), the readiness checklist and the T10/T16-T18/T21-T37 pilot evidence. Final protocol approval, lock creation and T11 execution remain separate decisions. |
| D-geometry-findings | After T10, T22, T27, T32 and T34: (a) T34 showed within-session non-repeatability (10 of 13 selected pairs; at most 0.27 EF points / 0.44 ml / 0.4 g, observed maxima) that PyTorch deterministic settings do not remove; T41 showed it reaches the ED/ES frames whenever the pass-2 window moves (4 of 13 pairs). Keep official settings, run once, save all predictions and report the observed range beside results (not as a tolerance; never re-run to change a result)? The source investigation (P-nondeterminism-source) is deferred by the lead. (b) coverage: the last 5 mm of an odd-count 5 mm stack never reaches the model or reaches it as a part-zero plane that is restored to the last native slice (T22, T32); 8 mm stacks gain an edge copy or lose a whole slice. Any protocol or preprocessing action? The slice spacing of the 40 locked patients is unknown until downloaded. |
| D-acdc-source | If the ACDC server stays down: wait, approve sending the T29 draft to the data owners, or approve a named alternative source after a licence check? |
| D-license | Which licence for this repository's own code and documentation, once ownership is confirmed? |
| D-instability-locked | Apply the frozen instability measures (T36, T42–T45 specification) to the 40 locked patients as an optional, exploratory analysis (enabled in the lock, T46), or not at all? Needs new shift inference (~3 GPU h) and its own approval; held-out-seed setting proposed as primary, simple baselines mandatory. Pilot results (T37, T42–T45) are development-only and mixed. |
| D-refined-labels-permission | Usage and publication permission for the refined ACDC RV labels (no licence file published)? Approve sending the T29 draft request? |
