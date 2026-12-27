# Readiness checklist for the locked public benchmark (T11)

Drafted 2026-12-26 under task T20 with protocol v0.3; revised 2026-12-26 under T30 with protocol v0.4 draft; revised 2026-12-27 under T40 with protocol v0.5 draft; revised 2026-12-27 under T50 with protocol v0.6 draft; revised 2026-12-27 under T56 with protocol v0.7 draft (summary: `docs/readiness_report_v0.7.md`). **Unapproved and unlocked.** The locked run (40 previously unexamined ACDC
test patients x nine checkpoints) may start only when every item below is ticked by the research lead. Ticking an item is a
lead decision. The assistant prepares the evidence but does not tick items.

Status key: DONE = evidence exists in the repository or a local run; OPEN = not yet satisfied; LEAD = needs the lead's decision.

## A. Statistics and analysis code

| # | Item | Status | Evidence |
|---|---|---|---|
| A1 | Family error per patient = mean over seeds of absolute error; bias, error of the mean prediction, seed SD and cancellation reported separately | DONE | T01; `cinepipe.benchmark_summary`; tests |
| A2 | Every expected patient x checkpoint pair accounted for; per-outcome denominators | DONE | T02; `account_pairs`, `outcome_missingness` |
| A3 | Patient flags by two of three observed votes, on the full expected patient x family x ventricle grid (absent = indeterminate) | DONE | T02, T12; `patient_flag_votes`, `patient_flag_counts`; T15 tests (one family with three passes and one entirely missing) |
| A4 | Basal / mid / apical regions mutually exclusive; regional errors sum to the total | DONE | T03; tests on short and reversed stacks |
| A5 | Minimum basal slice Dice with explicit empty-slice rules; HD95 continuous only | DONE | T04 |
| A6 | Reference sensitivity on one complete cohort per outcome; no ranking on an empty cohort; available-case secondary | DONE | T13; T15 tests (errors A and B give zero paired change and no reversal; empty intersection) |
| A7 | Descriptive relations (overlap vs error, cancellation, ED-ES decomposition, seed variability) defined before locked data | DONE (pilot only) | T16-T18; protocol section 6 |
| A8 | Re-scoring saved pilot predictions with the current code reproduces earlier metrics | DONE for v0.2 code (T09); summaries with the T31 code reproduce the previous summary and T21 (2026-12-27) | Re-run after any further scoring change |
| A9 | Re-running inference is not always bit-identical on the GPU. T10: 13 of 90 pairs differed. T27 (9 pairs chosen by ID): fully repeatable. T34 (the 13 varying pairs, prespecified): 10 of 13 vary within one session under official AND deterministic settings; at most 0.27 EF points / 0.44 ml / 0.4 g (observed maxima, not tolerances). T41 (native grid, all repeat pairs): differences reach the ED/ES reference frames whenever the pass-2 window moves (22 of 130 comparisons, 4 of 13 pairs); the T34 "never at reference frames" statement was wrong. Deterministic settings are not sufficient on this machine. Decide how run-to-run differences are reported (observed range beside results, not a tolerance) and whether to keep official settings | **LEAD** | D-geometry-findings (a); `docs/followup_results_T31_T37.md` T34; `docs/followup_results_T41_T46.md` T41 |
| A10 | Composite flags evaluated per checkpoint before the two-of-three vote (joint rule); separate rule secondary with discrepancies counted | DONE (code, pilot) | T21; `joint_and_separate_votes`; tests (split majorities, missing seeds, undefined values); pilot: 4 of 18 tables differ by one patient. Now part of the standard summaries (T31); explanation corrected (T33: the two majorities always share at least one checkpoint) |
| A11 | One endpoint hierarchy (primary per family: RV EF MAE, RV Dice ED and ES; key secondary: LV EF error, LV and myocardial Dice; conditional secondary: RV reference sensitivity; exploratory: preprocessing and QC) in protocol, statistical plan, manuscript and code | DONE (draft) | T52; `cinepipe.endpoints`; `tests/test_t52_t54.py` |
| A12 | One patient-indexed paired bootstrap shared by every interval; eligibility within draws; effective n and undefined draws reported; interval rules | DONE (code) | T53; `cinepipe.paired_bootstrap`; `tests/test_t53_paired_bootstrap.py`; pilot re-summary identical where all patients eligible |
| A13 | A single primary-endpoint table in the summaries (RV EF MAE and RV Dice are currently in two tables) | OPEN (gap found by T54) | `docs/followup_results_T51_T55.md` T54 |

## B. Inputs

| # | Item | Status | Evidence |
|---|---|---|---|
| B1 | Unpacked inputs verified against the locked source archives before inference, or freshly extracted into a new folder and verified; existing folders never trusted alone | DONE (code) | T14; `cinepipe.input_verification`; wired into `scripts/public_benchmark.py` (pilot and locked) and `scripts/rescore_benchmark.py`; T15 tests (clean, stale, altered, partial) |
| B2 | Remaining 40 test patients downloaded from an approved source, unchanged, sha256 recorded | **OPEN** | Official server unreachable (T08 paused); `docs/acdc_access.md` (T19) |
| B3 | Source decision if the official server stays down | **LEAD** | D-acdc-source |
| B4 | Locked cohort does not overlap the pilot | DONE (code) | `verify_lock` refuses overlap |
| B5 | Pilot described as a development set (held out from training, not from us) in every current document | DONE | T33 |

## C. Lock

| # | Item | Status | Evidence |
|---|---|---|---|
| C1 | Lock schema covers protocol, cohort zips, pilot list, scoring + preprocessing code (now including input verification), checkpoints, references, analysis definitions, approver | DONE (code) | T07; `cinepipe.benchmark_lock` |
| C1b | Lock schema 3 also covers every analysis module reachable by import from the entry points, and the environment pins; tested on synthetic locks (indirect-module drift, new dependency, changed pin, old schema refused) | DONE (code) | T31; `dependency_closure`; `tests/test_t31_lock_and_composite.py` |
| C1c | Runtime versions checked against exact pins; optional analyses gated by name with spec and code-closure hashes; disabled/absent never run; tested on synthetic fixtures (runtime drift, spec drift, code drift, unknown analysis) | DONE (code) | T46; `runtime_record`, `verify_optional`, `optional_analysis_allowed`; `tests/test_t41_t46.py`; current runtime: 0 mismatches |
| C1d | Lock schema 4 also hashes the statistical analysis plan; drift and schema-3 locks refused; full chain rehearsed with synthetic patients, mock predictions and temporary synthetic locks (21/21 checks) | DONE (code, synthetic) | T54; `scripts/rehearse_benchmark.py`; gaps: inference and real-archive verification not rehearsed |
| C2 | Final protocol text approved | **LEAD** | D-protocol-v0.2 (now the v0.7 draft; v0.6, v0.5 and v0.4 archived in `docs/protocol_versions/`) |
| C3 | Lock file created by the lead after C2, B2 | **LEAD** | `configs/public_benchmark_lock.json` does not exist (correct) |
| C4 | Code refuses the locked set without a valid lock (verified) | DONE | `--set locked` refused: no lock file |

## D. References and permissions

| # | Item | Status | Evidence |
|---|---|---|---|
| D1 | Original ACDC masks: CC BY-NC-SA 4.0, cited | DONE | `data/raw/acdc/SOURCE.md` (local), `docs/acdc_access.md` |
| D2 | Refined RV labels: usage and publication permission | **LEAD / OPEN** | D-refined-labels-permission; results withheld |
| D3 | If D2 stays open: run the locked benchmark against original masks only, with F deferred | **LEAD** | Not decided |

## E. Geometry details (protocol section 9)

| # | Item | Status | Evidence |
|---|---|---|---|
| E1 | Physical coverage, edge handling and the 16-slice limit defined | DONE (design) | Protocol section 9 |
| E2 | Geometry pilot (T10) on the ten public pilot cases, one factor at a time, run-to-run noise floor measured | DONE (pilot, 2026-12-26) | `docs/geometry_pilot_results.md` |
| E4 | Coverage rounding (corrected by T22): np.round rounds half to even, so odd-count 5 mm stacks round up (15, 19 slices) or down (17, 21). In both directions the last 5 mm never reaches the model (outside the grid, or a model slice centred on the scan edge that is zero-filled or edge-held depending on floating-point rounding). v0.3 wording "loses one end slice" was imprecise. Check the slice spacing and count of the locked cohort once downloaded. T32 (full-plane tracing): the edge-centred slice is usually part zero, part copy (13-14 of 21 geometries), and restoration gives the last native slice the prediction made on it | **LEAD / OPEN** | D-geometry-findings (b); `docs/followup_results_T21_T27.md` T22; `docs/followup_results_T31_T37.md` T32 |
| E5 | 8 mm stacks (relevant to non-ACDC data only): the model-grid overhang is a copy of the last slice (not zero), up to +4 mm counted; or one whole 8 mm slice receives no prediction (8 or 13 slices) | OPEN (documented; not in ACDC pilot) | T22 synthetic checks |
| E6 | Preprocessing sensitivity reported as patient-level spread (median, IQR, maximum, recurrence across seeds), RV-dominated; largest changes basal-slice, no edge contact | DONE (pilot) | T23-T26 |
| E7 | Reference-independent instability measures (T36) and shift-only / held-out-seed extensions (T42-T45) specified before evaluation; pilot evaluations (T37, T42-T45) are development-only. On the pilot, correlations shrink in the held-out-seed setting and simple baselines match the candidates in some groups. Whether to apply them unchanged to the locked cohort (would need new shift inference) | **LEAD** | `docs/instability_measures_spec_T36.md`, `docs/qc_scores_spec_T42_T45.md`; D-instability-locked |
| E3 | Decision whether any geometry result changes the locked protocol (e.g. reporting model-grid and scan-grid volumes) | **LEAD** | After review of T10 |

## F. Run approval

| # | Item | Status |
|---|---|---|
| F1 | Separate explicit approval to run T11 | **LEAD** |
| F2 | Estimated cost stated (about 50 min inference + 20 min scoring on the RTX 3090; protocol section 10) | DONE |
| F3 | Full test suite and privacy check pass on the commit that is locked | Check at lock time |
| F4 | Statistical plan for the held-out patients approved (draft 1.0: `docs/statistical_analysis_plan.md`; hashed by the lock) | **LEAD** |
