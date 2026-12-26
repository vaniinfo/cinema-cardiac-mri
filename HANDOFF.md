# Handoff (public, updated 2026-12-26)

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
  checks strengthened, and the pilot re-scored from saved predictions (no inference).
- `docs/protocol_public_benchmark.md` is **v0.2, draft for review**. Not approved, not locked.
- Blocked: `scripts/fetch_acdc_testing.py` (40 remaining ACDC test patients). The official server was unreachable on every
  attempt on 2026-12-25/26, including the T08 retry. Rerun the script later; no other source (e.g. re-hosted copies) without approval.
- **Do not run** `scripts/public_benchmark.py --set locked` until the lead approves protocol v0.2 and creates
  `configs/public_benchmark_lock.json`. The lock now has to record the protocol, cohort, code, checkpoints, references and analysis
  definitions (protocol section 0; `cinepipe.benchmark_lock.current_record` computes them). Never create the lock on the lead's
  behalf. The code refuses a v0.1-style (protocol-hash-only) lock.
- New commands: `scripts/rescore_benchmark.py` (re-score saved predictions, original labels only) and the corrected
  `scripts/summarise_benchmark.py` (writes a new `summary_<time>` folder, never overwrites).

## Decisions waiting for the research lead
(IDs as in `NEXT_STEPS.md`.)
1. D-protocol-v0.2: review the v0.2 draft and the corrected pilot summaries; approve; create the lock.
2. D-geometry-design: approve the revised geometry design (protocol section 9) before any model-sensitivity run (T10).
3. D-acdc-source: if the ACDC server stays down, wait or approve a named alternative source (after a licence check).
4. D-refined-labels-permission and D-license.

## Cautions
- Pilot numbers (10 cases) are implementation checks on previously seen cases, not results. ACDC is in-domain for the ACDC family.
- Seeds are not patients; patient-level counts require at least 2 observed votes of 3 seeds (otherwise indeterminate).
- Family absolute error = mean over seeds of |error| (v0.2). Earlier pilot summaries used |mean over seeds|; they are kept
  unchanged in their run folders and are superseded, not edited.
- The three training datasets share one written annotation SOP: never describe family differences as learned conventions.
- SV-Cine: do not cite. Novelty statements stay "to our knowledge, non-systematic search".
- Before every commit run `"$PY" -I scripts/privacy_check.py --staged` (the Git pre-commit hook does this automatically once
  `git config core.hooksPath .githooks` is set).
