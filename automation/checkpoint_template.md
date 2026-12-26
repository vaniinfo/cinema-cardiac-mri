# Research checkpoint: <TASK-ID>

<!--
Reusable template for a research checkpoint report. PUBLIC FILE: a filled-in copy may be committed only if it contains no
clinical information (no patient-level values, case keys, report extracts, physician names or answers, institution names,
acquisition details of local data), no unpublished clinical results and no execution logs. Clinical checkpoints are written
in the local-only private/ layer instead. Run `"$PY" -I scripts/privacy_check.py <file>` before committing a filled-in copy.
-->

| Field | Value |
|---|---|
| Task identifier | <TASK-ID> |
| Date | <YYYY-MM-DD> |
| Git commit (before / after) | <hash> / <hash> |
| Data used | <public dataset and split / synthetic> |
| Model checkpoints | <names, pinned revision, sha256 verified: yes/no> |
| Run identifiers | <runs/... folder names> |

## 1. Research objective
<The question, why it matters, and what result would disprove the hypothesis.>

## 2. Implementation changes
<What changed in code, configs or protocols, and why. State explicitly whether measurement methodology changed.>

## 3. Files changed
| File | Change |
|---|---|
| <path> | <added / modified / moved; one line> |

## 4. Experiments performed
| Run identifier | Data | Checkpoints | Purpose | Status |
|---|---|---|---|---|
| <runs/...> | <public data> | <...> | <...> | <complete / failed / partial> |

Failed runs, exclusions and flagged inputs, with counts: <...>

## 5. Tests and results
- Command: `"$PY" -m pytest -q` -> <n passed, n failed>
- Privacy check: `"$PY" -I scripts/privacy_check.py --all` -> <passed / failed>
- Numerical equivalence or reproduction checks: <what was compared, result>

## 6. Evidence supporting conclusions
Keep these apart:
- **Observed results** (numbers verified against run artifacts, with n and uncertainty): <...>
- **Supported conclusions:** <...>
- **Possible explanations / unverified hypotheses:** <...>
- **Negative or inconclusive findings:** <...>
- **Implementation defects found:** <...>
- **Methodological limitations:** <...>

## 7. Remaining uncertainties
<What cannot yet be claimed and why (sample size, dataset overlap, reference convention, seeds are not patients, ...).>

## 8. Decisions required
| ID | Decision | Options | Recommendation |
|---|---|---|---|
| <D-...> | <...> | <...> | <...> |

## 9. Recommended next steps
<The smallest useful next experiment, with its stopping rule.>
