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
  references), the label-only geometry round trip, and repository preparation for public release, first public release (2026-12-26),
  permanent session workflow and `NEXT_STEPS.md` (2026-12-26).
- Blocked: `scripts/fetch_acdc_testing.py` (40 remaining ACDC test patients). The ACDC server timed out on every attempt on
  2026-12-25/26. Rerun the script later; do not substitute another source (e.g. re-hosted copies) without approval.
- **Do not run** `scripts/public_benchmark.py --set locked` until protocol v0.2 is approved and the lock file exists:
  `{"protocol_sha256": "<sha256 of docs/protocol_public_benchmark.md>", "approved_by_user": "<date>"}` in
  `configs/public_benchmark_lock.json`.

## Decisions waiting for the research lead
1. Protocol v0.2: replace the HD95 >= 10 mm "poor local" flag with minimum basal-slice Dice < 0.70, then lock.
2. Accept the reframed RV experiment (shared ACDC/M&Ms/M&Ms-2 SOP; SOP-as-applied vs RVOT-inclusive refined labels).
3. If the ACDC server stays down: wait, or approve a named alternative source (after a licence check).
4. Approve geometry experiment part 3 variations (protocol section 9) before any model-sensitivity run.

## Cautions
- Pilot numbers (10 cases) are implementation checks on previously seen cases, not results. ACDC is in-domain for the ACDC family.
- Seeds are not patients; patient-level counts require agreement of at least 2 of 3 seeds.
- SV-Cine: do not cite. Novelty statements stay "to our knowledge, non-systematic search".
- Before every commit run `"$PY" -I scripts/privacy_check.py --staged` (the Git pre-commit hook does this automatically once
  `git config core.hooksPath .githooks` is set).
