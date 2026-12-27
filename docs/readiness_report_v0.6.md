# Readiness report for the held-out benchmark, protocol v0.6 draft (T50)

Date: 2026-12-27. Task T50 (approved by the research lead, 2026-12-27).
**Protocol status: draft, unapproved, unlocked.** No lock file exists (`configs/public_benchmark_lock.json` is absent,
as it should be). The item-by-item checklist is `docs/benchmark_readiness_checklist.md`. This report summarises what
blocks the held-out run (T11) and what the lead must decide. Research prototype; nothing here is clinical validation.

## Where things stand

- **Ready in code** (tested on synthetic fixtures and the pilot):
  - lock schema 3 (protocol, cohort, code import closure, environment pins, checkpoints, references, analysis definitions);
  - runtime-versus-pin check and optional-analysis gating (T46);
  - input verification;
  - accounting of every patient x checkpoint pair;
  - two-of-three seed votes with the joint composite rule;
  - patient-level bootstrap.
- **Proposed defaults kept.** Official CineMA preprocessing and inference, unchanged. No finding so far argues for changing
  them before the held-out run. The geometry findings are reported as properties of the pipeline, not fixed.
- **Development evidence.** Ten pilot patients only. These are held out from training but not from us, so every pilot result
  is a development result.

## Blockers (each prevents T11)

| Blocker | What is needed | Owner |
|---|---|---|
| Data: the 40 held-out patients are not downloaded (official server unreachable; T08 paused) | A working official source, or a lead decision on an alternative after a licence check (D-acdc-source) | Lead |
| Final protocol approval (C2) | Review of the v0.6 draft | Lead |
| Statistical plan (F4) | Approve, amend or reject the T48 draft | Lead |
| Lock (C3) | Created by the lead after approval and data verification | Lead |
| Run approval (F1) | Separate explicit approval | Lead |

## Lead decisions open

1. **D-protocol-v0.2.** Approve the v0.6 draft or request changes.
2. **D-geometry-findings.**
   - (a) Run-to-run variation. Proposal, not adopted: official settings; run once; save all predictions; report the
     observed range (T34/T41: up to 0.27 EF points, 0.44 ml, 0.4 g on 4 of 13 selected pairs; it reaches the ED/ES
     frames when the window moves); never re-run to change a result. No tolerance is claimed.
   - (b) Coverage. The last 5 mm of odd-count 5 mm stacks; edge planes (T22/T32). Any protocol action? The slice spacing of
     the 40 patients is unknown until download.
3. **D-instability-locked.** Apply the frozen instability measures to the held-out patients as an optional, exploratory
   analysis, or not at all.
   - It would need new inference (the shift conditions; about 3 GPU hours on the reference machine) and its own approval.
   - Pilot evidence is mixed: correlations shrink when score and outcome come from different checkpoints, and simple
     baselines match the candidates in some groups.
   - If approved, the held-out-seed setting is proposed as primary.
4. **D-refined-labels-permission.** Without it, outcome F is omitted (checklist D3).
5. **D-acdc-source** (above) and **D-license.**

## What was corrected in this cycle

- The T34 statement "never in an ED/ES reference frame" was wrong for comparisons in which the window moved. It is now
  corrected everywhere it appeared (T41).
- The proposed "< 0.3 EF points / 0.5 ml" wording no longer stands as a tolerance.

## What v0.6 does not do

- It does not approve or lock anything.
- It does not enable an optional analysis.
- It does not change preprocessing or inference.
- It does not authorise a download, a new inference run or any contact with external parties.
