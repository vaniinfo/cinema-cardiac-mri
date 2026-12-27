# Handoff (public, updated 2026-12-27, after T51-T56)

Read `CLAUDE.md` (including its "Session workflow"), then `STATUS.md`, `NEXT_STEPS.md` (task tracker: proposed,
approved, in progress, completed, deferred; open decisions) and `docs/research_topics.md`. If `private/HANDOFF_PRIVATE.md` exists on your machine, read it too: it holds the
project team's local handoff (not in this repository).

## State
- Repository: https://github.com/vaniinfo/cinema-cardiac-mri (public). `main` = verified initial release (2026-12-26);
  working branch = `research-initialization`. Never merge into `main` automatically; never force-push.
- External review: an independent AI reviewer (ChatGPT) reads this repository for planning, implementation review and scientific
  assessment. It sees only what is pushed, so keep STATUS, HANDOFF and NEXT_STEPS self-explanatory.
- Done: literature verification, protocols, the nine-checkpoint pilot benchmark on the ten previously examined ACDC cases (both RV
  references; refined-label results withheld), the label-only geometry round trip, repository preparation and first public release,
  the session workflow and `NEXT_STEPS.md`, and (2026-12-26) the lead-approved tasks T01-T09: corrected summary method, pair
  accounting, exclusive basal/mid/apical regions, minimum basal slice Dice, RV question reframed, geometry design revised, lock
  checks strengthened, and the pilot re-scored from saved predictions (no inference); then (same day) T12-T20 and T10: flag counts
  on the full grid, one complete cohort for the reference comparison, input verification against source archives, regression
  tests, descriptive relations on the pilot (T16-T18), ACDC access options (T19), protocol v0.3 and readiness checklist (T20), and
  the geometry pilot with new inference on the ten public pilot cases (T10, `docs/geometry_pilot_results.md`).
- T21-T30 (same day, lead-approved):
  - joint flag rule (T21);
  - coverage-rounding correction (T22);
  - crop and interpolation sensitivity, largest changes, relations and LV mass, all from saved T10 outputs (T23-T26);
  - prespecified repeatability study (T27; prespec committed first, b0dd7cd);
  - aggregate tables and figures (T28, `docs/figures/T28/`);
  - unsent draft requests (T29, `docs/drafts/`);
  - protocol v0.4 draft and revised topics, novelty and checklist (T30).

  Results: `docs/followup_results_T21_T27.md`.
- T31-T40 (2026-12-27, lead-approved):
  - lock schema 3 with the analysis-code import closure and environment pins; composite flag in the standard summaries (T31);
  - full-plane end-slice tracing on synthetic stacks (T32);
  - voting explanation corrected, pilot named a development set, protocol v0.4 archived (T33);
  - targeted repeatability of the 13 varying pairs (T34; prespec 7b29089 pushed first): within-session variation persists
    under deterministic settings, at most 0.27 EF points / 0.44 ml;
  - literature note, abstracts only (T35); instability measures specified before evaluation (T36, spec dbc342e) and
    evaluated descriptively on the pilot (T37);
  - manuscript outline/Methods draft (T38), design diagram and figures (T39), protocol v0.5 draft and checklist (T40).

  Results: `docs/followup_results_T31_T37.md`; figures `docs/figures/T39/`.
- T41-T50 (2026-12-27, lead-approved; no inference):
  - native-grid comparison of all T34 repeat pairs; the T34 "never at ED/ES frames" statement corrected everywhere (T41);
  - shift-only scores, phase regimes, held-out-seed rotation and simple baselines (T42-T45; spec 05871ff pushed before
    computing; `scripts/qc_scores.py`);
  - lock: runtime-vs-pin check and optional-analysis gating (T46);
  - full-text literature check (T47, `docs/literature_fulltext_T47.md`);
  - held-out statistical plan draft (T48), revised Introduction/Methods draft (T49), protocol v0.6 draft and readiness
    report (T50).

  Results: `docs/followup_results_T41_T46.md`.
- T51-T56 (2026-12-27, lead-approved; no inference, no new scores):
  - matched-baseline held-out comparison (T51; spec ac4b645 pushed first; `scripts/matched_baselines.py`);
  - one endpoint hierarchy (T52; `cinepipe.endpoints`);
  - one patient-indexed paired bootstrap for every interval (T53; `cinepipe.paired_bootstrap`);
  - lock schema 4 with the statistical plan, and a synthetic end-to-end rehearsal (T54; `scripts/rehearse_benchmark.py`);
  - full-text literature on the closest competitors (T55);
  - protocol v0.7 draft, statistical analysis plan draft 1.0, manuscript structure and readiness report (T56).

  Results: `docs/followup_results_T51_T55.md`.
- `docs/protocol_public_benchmark.md` is **v0.7, draft for review** (v0.6, v0.5 and v0.4 archived in `docs/protocol_versions/`).
  The statistical analysis plan is `docs/statistical_analysis_plan.md` (draft 1.0; the lock hashes it). Not approved, not locked. Readiness:
  `docs/benchmark_readiness_checklist.md`.
- Paused (lead decision 2026-12-26): `scripts/fetch_acdc_testing.py` (T08, 40 remaining ACDC test patients). The official server
  was unreachable on every attempt on 2026-12-25/26. Do not retry until the lead says so; no other source without approval
  (`docs/acdc_access.md`).
- **Do not run** `scripts/public_benchmark.py --set locked` until the lead approves the current protocol draft and creates
  `configs/public_benchmark_lock.json`. The lock now has to record the protocol, cohort, code, checkpoints, references and analysis
  definitions (protocol section 0; `cinepipe.benchmark_lock.current_record` computes them). Never create the lock on the lead's
  behalf. The code refuses a v0.1-style (protocol-hash-only) lock.
- Commands: `scripts/rescore_benchmark.py` (re-score saved predictions, original labels only), `scripts/summarise_benchmark.py`
  (new `summary_<time>` folder), `scripts/benchmark_relations.py` (T16-T18, no inference), `scripts/geometry_pilot.py` (T10;
  `--summarise` for summaries only). All verify inputs against the source archives first (`cinepipe.input_verification`).

## Decisions waiting for the research lead
(IDs as in `NEXT_STEPS.md`.)
1. D-protocol-v0.2: review the v0.7 draft, `docs/statistical_analysis_plan.md` and `docs/readiness_report_v0.7.md`; approval,
   lock and T11 are separate. Known gap before locking: a single primary-endpoint summary table (checklist A13).
2. D-geometry-findings: how run-to-run differences are reported (observed range beside results, not a tolerance; T34/T41)
   and whether to keep official settings (P-nondeterminism-source is deferred); coverage findings (T22, T32).
3. D-acdc-source: while the ACDC server stays down; the T29 drafts are NOT sent and must not be sent without approval.
4. D-instability-locked (frozen T36/T42 measures on the locked set or not; needs new shift inference), D-refined-labels-permission
   and D-license.

## Cautions
- Pilot numbers (10 cases) are implementation checks on previously seen cases, not results. ACDC is in-domain for the ACDC family.
- Re-running inference on the GPU is not always bit-identical (T10: at most 0.44 ml / 0.27 EF points at the reference frames);
  these are observed maxima, not tolerances. T27 found 9 other pairs fully repeatable; T34 found 10 of the 13 varying pairs
  vary within one session even with PyTorch deterministic settings (at most 0.27 EF points / 0.44 ml / 0.4 g); T41 showed
  the differences reach the ED/ES frames whenever the pass-2 window moves slightly (4 of 13 pairs).
- The ten pilot patients are held out from training but NOT from us (development set); never call pilot results an
  independent evaluation (T33).
- The lock is schema 4: any change to the protocol, the statistical plan, a module imported by the benchmark scripts or the
  version pins refuses the locked run;
  so does an installed package that differs from its pin (T46). Optional analyses never run unless the lock enables them.
- Instability scores share predictions with the error they are compared with unless the held-out-seed setting is used (T44);
  simple baselines (predicted EDV/EF) must come from the same seeds as the scores and be reported beside them (T45, T51).
  Held-out QC execution is not authorised.
- Every summary interval uses one shared patient-indexed bootstrap (T53); never add a separate resampling for one outcome.
- MONAI (imported by CineMA) sets `CUBLAS_WORKSPACE_CONFIG=:4096:8` at import in every run.
- The coverage wording "drops one end slice" was imprecise; see T22 (both rounding directions lose the last 5 mm).
- Public tables suppress groups with fewer than 3 patients; per-patient files are named LOCAL_* and stay in `runs/`.
- Seeds are not patients; patient-level counts require at least 2 observed votes of 3 seeds (otherwise indeterminate).
- Family absolute error = mean over seeds of |error| (v0.2). Earlier pilot summaries used |mean over seeds|; they are kept
  unchanged in their run folders and are superseded, not edited.
- The three training datasets share one written annotation SOP: never describe family differences as learned conventions.
- SV-Cine: do not cite. Novelty statements stay "to our knowledge, non-systematic search".
- Before every commit run `"$PY" -I scripts/privacy_check.py --staged` (the Git pre-commit hook does this automatically once
  `git config core.hooksPath .githooks` is set).
