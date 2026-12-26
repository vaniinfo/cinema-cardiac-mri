# Handoff (public, updated 2026-12-26, after T12-T20 and T10)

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
- `docs/protocol_public_benchmark.md` is **v0.3, draft for review**. Not approved, not locked. Readiness:
  `docs/benchmark_readiness_checklist.md`.
- Paused (lead decision 2026-12-26): `scripts/fetch_acdc_testing.py` (T08, 40 remaining ACDC test patients). The official server
  was unreachable on every attempt on 2026-12-25/26. Do not retry until the lead says so; no other source without approval
  (`docs/acdc_access.md`).
- **Do not run** `scripts/public_benchmark.py --set locked` until the lead approves protocol v0.2 and creates
  `configs/public_benchmark_lock.json`. The lock now has to record the protocol, cohort, code, checkpoints, references and analysis
  definitions (protocol section 0; `cinepipe.benchmark_lock.current_record` computes them). Never create the lock on the lead's
  behalf. The code refuses a v0.1-style (protocol-hash-only) lock.
- Commands: `scripts/rescore_benchmark.py` (re-score saved predictions, original labels only), `scripts/summarise_benchmark.py`
  (new `summary_<time>` folder), `scripts/benchmark_relations.py` (T16-T18, no inference), `scripts/geometry_pilot.py` (T10;
  `--summarise` for summaries only). All verify inputs against the source archives first (`cinepipe.input_verification`).

## Decisions waiting for the research lead
(IDs as in `NEXT_STEPS.md`.)
1. D-protocol-v0.2: review the v0.3 draft, the readiness checklist and the pilot evidence; approval, lock and T11 are separate.
2. D-geometry-findings: tolerance for GPU non-determinism or deterministic settings; coverage rounding.
3. D-acdc-source: while the ACDC server stays down.
4. D-refined-labels-permission and D-license.

## Cautions
- Pilot numbers (10 cases) are implementation checks on previously seen cases, not results. ACDC is in-domain for the ACDC family.
- Re-running inference on the GPU is not bit-identical (T10: at most 0.44 ml / 0.27 EF points at the reference frames);
  do not interpret differences below that.
- Seeds are not patients; patient-level counts require at least 2 observed votes of 3 seeds (otherwise indeterminate).
- Family absolute error = mean over seeds of |error| (v0.2). Earlier pilot summaries used |mean over seeds|; they are kept
  unchanged in their run folders and are superseded, not edited.
- The three training datasets share one written annotation SOP: never describe family differences as learned conventions.
- SV-Cine: do not cite. Novelty statements stay "to our knowledge, non-systematic search".
- Before every commit run `"$PY" -I scripts/privacy_check.py --staged` (the Git pre-commit hook does this automatically once
  `git config core.hooksPath .githooks` is set).
