# Research topics (cardiac cine MRI, CineMA)

Public version. Internal working notes are kept outside this repository. Research prototype; nothing here is clinically
validated. Last revised 2026-12-26.

## Where the topics come from

- **Public-data evidence:** a 10-case technical pilot on the ACDC test split (held out for the three CineMA short-axis checkpoint
  families), with expert masks; a label-only geometry round trip; a nine-checkpoint pilot benchmark against the original labels
  (refined-RV-label results withheld pending permissions). See `STATUS.md` and `docs/public_reference_validation.md`.
- **Independent clinical evaluation (research objective):** routine clinical examinations analysed locally with the released
  checkpoints and compared with clinical report values and blinded expert review. No clinical data or results are published here.
- **Literature:** rapid review, not systematic (`docs/literature_review_2026-12-25.md`, verified sources in
  `docs/literature_evidence_inventory.md`). RV difficulty, basal-slice variability, vendor shift and automatic quality control are
  all published and must be cited, not claimed.

## Proposed study structure

| Component | Purpose | Status | Topic |
|---|---|---|---|
| Public benchmark | Implementation check and contour accuracy against expert masks | 10-case ACDC pilot done; 40 more test cases pending download | 5 |
| Independent clinical evaluation | Agreement with routine report values (RQ1) | Research objective; not reported here | 1 |
| Physician review | Anatomical character of failures (RQ2, RQ5) | Design (`docs/physician_review_design.md`) | 2, 9 |
| Geometry experiment | Separate resampling from model error (RQ4) | Label-only round trip done on public data | 4 |
| Exploratory QC | Does disagreement flag unreliable output? (RQ3) | Idea | 3 |

## Summary

| # | Topic | Role | Status |
|---|---|---|---|
| 1 | Independent head-to-head test of the three released CineMA short-axis families on routine clinical scans | Core study | Research objective |
| 2 | Why the AI disagrees with the report (base, RV, phase choice, slice spacing) | Core study | Hypothesis; needs blinded expert review |
| 3 | Can warning signals (model disagreement, coverage flags) predict unreliable results? | Extension | Deferred; describe flags only |
| 4 | Effect of the 10 mm model grid on thinner clinical slices | Methods | Public-data round trip done |
| 5 | Expand the public ACDC pilot from 10 to 50 cases | Supporting evidence | Approved; data server unreachable so far |
| 6 | Quality of clinical reports as a reference standard | Limitations | Rule: report values kept as printed; arithmetic inconsistencies flagged |
| 9 | How often do accurate-looking numbers hide wrong contours? (RQ5) | Part of 2 | Hypothesis |
| 10 | RV reference sensitivity (original vs refined RV-base labels) | Secondary aim, public data | Pilot run; results withheld pending label permissions |
| 7 | Regional wall motion from the cine videos | Later phase | Withheld |
| 8 | Scar segmentation (EMIDEC fine-tuning) | Later phase | On hold |

---

## Topic 1. Independent head-to-head test of three CineMA families on routine clinical scans

- **Question (RQ1):** how closely do the three released CineMA short-axis models (ACDC, M&Ms, M&Ms-2), used without additional
  training, agree with clinically reported LV and RV measurements on independent clinical examinations? Outcomes: LV EDV, ESV, EF,
  mass; RV EDV, ESV, EF. RV is a main outcome because CineMA's published external tests did not cover it.
- **Why it matters:** foundation models are released with results on public test splits. Hospitals need to know how they behave
  on their own scanners and patients before anyone relies on them.
- **Novel vs known:** a head-to-head of all three dataset-specific variants on the same routine clinical cohort, with RV, against
  report values: not found (non-systematic search, December 2026). CineMA itself has been used independently (Jacob 2025), so never
  say "first".
- **Reference rules:** report values are kept exactly as printed. Values that fail the report's own arithmetic are flagged and
  analysed only in a sensitivity analysis. The scan-report match must be confirmed by a person; a match is never chosen by
  agreement. Reference categories: A = confirmed, consistent; B = confirmed, questionable value; C = unconfirmed.
- **Stopping rule:** if no contour reference can be obtained, publish only as a report-agreement pilot, not as a validation study.
- **Do not claim:** that a checkpoint is "best"; accuracy from EF agreement.

## Topic 2. Why the AI disagrees with the report (error attribution)

- **Question (RQ2):** which steps cause the differences: basal-slice inclusion, RV coverage near the valves, ED/ES frame choice,
  apical slices, or slice-spacing resampling?
- **Why it matters:** an error that sits in one predictable place (the base) can be fixed or flagged; random error cannot.
- **Regions to examine:** basal and apical slices, RV outflow tract, valve-plane descent between ED and ES, missing or
  disconnected regions, myocardial boundaries, ED/ES frame choice.
- **Blinding:** the reader does not know which checkpoint drew an outline or how far its numbers differ from the report; outlines
  are shown in random order, labelled A/B/C.
- **Disproved if:** the reader finds the basal outlines acceptable in the cases with the largest differences.
- **Do not claim:** that an explanation found in one examination applies to others until it is checked on them.

## Topic 3. Can warning signals predict unreliable results?

- **Question (RQ3):** do disagreement between checkpoints, coverage flags (outline reaching the end of the stack, slices switching
  on and off) and anatomical inconsistencies identify cases with large error?
- **Caution:** agreement between checkpoints is not accuracy. They share an architecture and pre-training and can fail the same way.
- **Known:** automatic QC exists (Robinson 2019, Ruijsink 2020). Using checkpoint disagreement of a foundation model as a QC signal on
  independent clinical data: not found.
- **Needs:** many more cases than a pilot; thresholds written down before new data are seen. Until then, describe flags only.

## Topic 4. Effect of the 10 mm model grid

- **Question (RQ4):** how much do volumes change because the model works on 10 mm slices while clinical scans are often thinner?
- **Done (public data, no model):** label-only round trip native -> model grid -> native. Lossless for 10 mm ACDC stacks; copied
  slices, a lost end slice and 2-8% volume loss for a 5 mm ACDC stack and synthetic 8 mm phantoms.
- **Constraint:** no new restoration method and no change of the model's input spacing without an explicit decision.

## Topic 9. Accurate-looking numbers with wrong contours (RQ5)

- Errors can cancel (an extra basal slice adds volume, a missed apical region removes it), so EF can look right while outlines are
  wrong. Needs blinded reader review on cases where EF agrees well, not only where it disagrees. Do not claim a frequency from a
  handful of cases.

## Topic 5. Expand the public ACDC pilot to 50 cases

- Tightens error estimates on data with expert masks. Limits: ACDC is in-domain for one family; it cannot choose a checkpoint for
  other scanners. Protocol: `docs/protocol_public_benchmark.md` (draft, not locked).

## Topic 10. RV reference sensitivity (reframed 2026-12-26, T05)

- Question: how much do each family's RV error estimates, and the ranking of the three families, change when the reference is the
  original ACDC masks rather than the RVOT-inclusive refined masks (Zhao 2024)?
- ACDC, M&Ms and M&Ms-2 state the *same* annotation SOP (M&Ms paper: "we chose to apply the SOP that was already used by the ACDC
  challenge"; RV excludes the pulmonary artery; M&Ms-2 adds long-axis guidance for the basal RV slice). So this is not a test of
  different learned conventions, and family differences are not attributed to conventions. How the SOP was applied, population,
  scanners and initialisation remain possible explanations (protocol section 8). The real convention contrast is the shared SOP
  vs RVOT inclusion.

## Topics 7-8. Later phases

- **Regional wall motion (7):** withheld until person-marked landmarks, agreed sectors and clinician review. Not tissue tracking
  or strain.
- **Scar segmentation (8):** on hold; any training requires an explicit decision.

## Verified literature facts that shaped the topics

- CineMA's own external test (Fu 2026) is LV only (volumes and EF), on Kaggle and Rescan data, mostly pooled across all nine
  checkpoints. No RV, myocardium or mass on external data.
- The paper's supplementary per-variant table shows the ACDC-trained variant performing worse externally (Rescan LV volume MAE
  34.58 ml, LVEF MAE 8.43) than the M&Ms-2 variant (17.58 ml, 3.95).
- Independent uses of the released weights exist: Jacob 2025, Guo 2026 (arXiv preprint). The SV-Cine preprint is withdrawn and
  must not be cited. Amirrajab 2026 fine-tuned from M&Ms-2 (not "released, unchanged").
- Gionanidis 2026 is the closest related work on RV conventions and silent failures (not CineMA-specific).
- No AI study found on the effect of resampling 8 mm stacks to 10 mm.

## Claims to avoid

| Avoid | Why | Say instead |
|---|---|---|
| "First to externally validate CineMA" | CineMA authors tested LV EF externally; Jacob 2025 used its released weights | "We evaluated three released CineMA variants on an independent clinical cohort" |
| "CineMA has never been independently tested" | Jacob 2025 | "Independent evaluations of all three variants in routine clinical settings remain limited" |
| "Never evaluated on Philips" | M&Ms and M&Ms-2 include Philips scanners | "Routine examinations from an independent institution" |
| "First to evaluate AI-derived RV EF" | Many studies report RV EF | "External RV EF agreement across the three released variants" |
| "We discovered that basal slices cause errors" | Long established | "We characterised how basal errors affect measurements across CineMA variants" |
| "Report values are ground truth" | Readers, software and conventions differ | "Clinical reports served as the reference for measurement agreement" |
| "Segmentation is accurate because EF is accurate" | Errors can cancel (Topic 9) | "Functional agreement and anatomical quality were evaluated separately" |
| "10 mm resampling caused the failures" | Not isolated experimentally | "We investigated whether resampling contributed" |
| "Checkpoint agreement confirms accuracy" | Shared architecture and pre-training | "Checkpoint agreement was evaluated as a candidate quality indicator" |
| "CineMA matches cardiologists" / "clinically ready" | No comparative design; pilot size | "The pilot identifies limitations requiring larger validation" |

Protocols: `docs/protocol_public_benchmark.md` (public data, draft v0.1, not locked), `docs/protocol_proposal.md` (overall study),
`docs/physician_review_design.md` (design only). Novelty reasoning: `docs/novelty_matrix.md`.
