# Readiness report, protocol v0.7 draft (T56)

Date: 2026-12-27.

**Status:**
- The protocol (`docs/protocol_public_benchmark.md` v0.7) and the statistical analysis plan
  (`docs/statistical_analysis_plan.md`, draft 1.0) are drafts: unapproved and unlocked.
- No lock file exists.
- The held-out run (T11) is blocked.

Item-by-item checklist: `docs/benchmark_readiness_checklist.md`. Research prototype; nothing here is clinical validation.

## Ready (code and drafts)

- **Endpoint hierarchy.** One hierarchy across protocol, plan, manuscript structure and code (T52). The primary endpoints are
  RV EF MAE and RV Dice at ED and ES, per family.
- **Uncertainty.** One shared patient-indexed bootstrap for every interval (T53).
- **Lock (schema 4).** It hashes:
  - the protocol and the statistical plan;
  - the code import closure, including the endpoint and bootstrap modules;
  - the environment pins, with installed versions checked against them;
  - the checkpoints, references and analysis definitions.

  Optional analyses run only if enabled by name (T46, T54).
- **Rehearsal.** The full chain was rehearsed on synthetic patients and mock predictions: 21 of 21 checks passed (T54).
- **Defaults.** Official preprocessing and inference remain the proposed defaults.

## Cross-document consistency (checked 2026-12-27)

| Check | Result |
|---|---|
| Primary and key secondary endpoints named in protocol section 4, plan section 2, manuscript structure and `cinepipe.endpoints` | Consistent (`tests/test_t52_t54.py`) |
| Bootstrap rule (10,000 draws, seed 0, shared, eligibility within draws, withholding rules) in protocol section 6, plan section 3, `ANALYSIS_DEFINITIONS` and code | Consistent |
| Lock contents in protocol section 0 vs `cinepipe.benchmark_lock` (schema 4) | Consistent |
| Optional QC on held-out patients | Pending a separate approval in every document; not authorised |
| Repeatability wording | "Observed maxima, not tolerances" everywhere (T41) |
| Iyer & Stough citation | Corrected to the full text (modality per number; the 0.47 AUROC belongs to the video network) in the T47 note, novelty matrix and manuscript structure (T55) |

## Blockers (each prevents T11)

1. **Data.** The 40 held-out patients are not downloaded: the official server is unreachable and T08 is paused
   (D-acdc-source).
2. **Approval.** The protocol v0.7 and the statistical plan need approval (D-protocol-v0.2).
3. **Lock.** It must be created by the lead after approval and data verification.
4. **Run approval.** A separate, explicit approval.

## Gaps found (not blockers by themselves)

- **A13.** The summaries report the primary endpoints in two tables:
  - RV EF MAE in `per_family_summary`;
  - RV Dice in `per_family_segmentation_summary`.

  A single primary-endpoint table should be added before locking. Not done in this cycle.
- **Rehearsal coverage.** The rehearsal did not cover:
  - model inference;
  - real-archive extraction and verification (tested separately on synthetic zips, T15);
  - the conditional and optional analyses beyond their gates.

## Lead decisions open

1. D-protocol-v0.2: approve or amend protocol v0.7 and the statistical plan.
2. D-geometry-findings: how to report run-to-run variation; coverage handling.
3. D-acdc-source.
4. D-refined-labels-permission. Without it, the conditional secondary endpoint is omitted.
5. D-instability-locked. Pilot evidence (T44, T51) is weak and mixed, and the literature (T55) is unfavourable. Held-out QC
   is not authorised.
6. D-license.

## Deviations and corrections recorded this cycle

- **T45.** Its held-out setting compared scores from two seeds with baselines from the held-out seed. T51 repeated the
  comparison with matched baselines, prespecified. The conclusions did not change.
- **T51.** The prespecified comparison uses raw rho. Because predicted EDV relates to error negatively, this favours the
  scores. The limitation is stated; it was not re-analysed.
- **T54.** A crashed first rehearsal (a mock-data column-name error, no results) was deleted. A superseded rehearsal folder
  is marked SUPERSEDED.
- **T47 literature notes.** Corrected by T55, with dated notes. The original wording is kept.
