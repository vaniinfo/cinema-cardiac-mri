# T55: full texts of Iyer & Stough and the closest competing studies

Date: 2026-12-27. Task T55 (approved by the research lead, 2026-12-27). Non-systematic.

How the evidence was gathered:
- A delegated search agent did the reading. A first attempt stopped on a network error and was rerun.
- The assistant re-checked four key statements of Iyer & Stough against the arXiv full text: the four-architecture
  correlation range, the ACDC 0.715, the AUROC 0.47 and the TTA MAE change.
- Most arXiv full texts were read through a tool that returns model-extracted text, so numbers may contain extraction
  errors. Check every number against the PDF before citing it in a manuscript.

Earlier notes: `docs/literature_fulltext_T47.md` (T47) and `docs/literature_stability_T35.md` (T35).

## Papers

| Paper | Identifiers | Status | Modality | Endpoint | Access |
|---|---|---|---|---|---|
| Iyer E, Stough JV 2026, shared errors across segmentation architectures limit the accuracy of automated EF | arXiv:2612.32263 v1 (19 Dec 2026) | Preprint. Not peer reviewed; no published version found. | Echo (main; EchoNet-Dynamic 1276 test studies; CAMUS) plus ACDC cine MRI (150 studies, scored out of fold) in some analyses | Per-study EF-error correlation between models; MAE; AUROC for EF calls on the wrong side of a cut point | FULL TEXT (HTML, sections 1-11, Tables 1-2) |
| Sander J et al. 2020 | doi:10.1038/s41598-020-77733-4; PMID 33303782; PMC7729401 | Journal | Cine MRI (ACDC) | Dice/HD; group EF/EDV/mass agreement before and after uncertainty-guided correction | FULL TEXT |
| Zhang X et al. 2022 | doi:10.1007/s10554-022-02554-7; PMID 35201510 | Journal | Echo (47,431 studies) | Median absolute volume/mass error after removing high-uncertainty studies | ABSTRACT ONLY (publisher page unavailable) |
| Fischer P et al., CUTE-MRI | arXiv:2508.14952 v1 (20 Aug 2025) | Preprint | Cine MRI (in-house, raw k-space; test n = 10) | Conformal LVEF intervals: coverage, and error at the stopping point | FULL TEXT (HTML sections 2-4) |
| Judge T et al., contour-sampling uncertainty (CASUS) | arXiv:2502.12713 v2 (14 Oct 2026) | Preprint | Echo (CAMUS, plus two private sets) | EF uncertainty calibration error | FULL TEXT (v2 HTML, most sections) |
| Li X et al., LV-CARE-Diff | arXiv:2608.17357 v1 (18 Aug 2026) | Preprint | Cine MRI (in-house, 240 subjects; test n = 36) | Group EF/EDV MAE with and without random input-slice shifts | FULL TEXT (PDF) |
| Galati F, Zuluaga MA 2021, out-of-distribution detection for model refinement in cardiac image segmentation | doi:10.1007/978-3-030-93722-5_40 (STACOM 2021, LNCS 13131) | Proceedings | Cine MRI (M&Ms-2) | Not verified | UNAVAILABLE (publisher error; no open copy reached) |
| Fournel J et al. 2021 | doi:10.1016/j.media.2021.102213; PMID 34455223; HAL hal-03818732 | Journal | Cine MRI (UK Biobank) | Predicted Dice; checked against cardiologists' semi-qualitative scores | ABSTRACT ONLY (HAL PDF blocked) |
| Sun X et al. 2024 (found in the extra search) | doi:10.1016/j.jocmr.2023.100003; PMID 38211658 | Journal | 4D flow MRI, not cine | Uncertainty shown as regions (abstract) | ABSTRACT ONLY |

Extra search: PubMed, 2026-12-27, "cardiac MRI segmentation uncertainty ejection fraction error correlation". One hit
(Sun 2024), which is 4D flow MRI, not cine.

## Iyer & Stough: what the full text says

- **Correlated errors.**
  - On echo (EchoNet-Dynamic, 1276 test studies), the per-study EF errors of **four** segmentation architectures correlate
    at 0.926-0.959 (section 5). Five architectures were trained, but per-seed predictions were saved for only four.
  - On ACDC cine MRI, scored out of fold, **two** architectures correlate at **0.715** (section 5).
  - Section 9 gives a range by diagnostic group, 0.55-0.95. The excerpt did not confirm it is ACDC.
- **Test-time augmentation (TTA) and dropout.**
  - Averaging 8 augmentations lowers MAE by 0.04-0.11 points. This was measured on the four echo segmentation networks,
    EchoNet-Dynamic (section 5).
  - Averaging 20 dropout samples changes MAE by 0.02 or less.
  - Not shown for ACDC.
- **Flagging.** For EF calls on the wrong side of a cut point, all spread-based scores perform near chance (section 10):
  - pipeline disagreement: AUROC 0.53;
  - ensemble spread: AUROC 0.535;
  - **TTA spread of the direct-regression video network: AUROC 0.47.** This is not a segmentation network.
  - A prior-based score did better: AUROC 0.674.
- **No correlation coefficient** between spread and per-study EF error is reported.

## Claims checked

| Claim | Verdict | Where |
|---|---|---|
| C1. Perturbation/TTA spread has been evaluated against per-patient EF error in cine MRI, in peer-reviewed work | **Not found in this check** | Sander 2020: correction effects only. LV-CARE-Diff and CUTE-MRI: preprints with group-level or qualitative results. Iyer & Stough: a preprint, echo, wrong-side-call AUROC rather than a correlation. |
| C2. EF errors of different segmentation architectures are highly correlated | **Supported by a preprint only**: strongly for echo (0.93-0.96), less so for ACDC MRI (0.715, two architectures) | Iyer & Stough, section 5 |
| C3. TTA does not materially change EF error | **Supported by a preprint only, for echo segmentation networks** | Iyer & Stough, section 5 |

## Corrections to earlier notes

These correct `docs/literature_fulltext_T47.md` and the T47 novelty-matrix revision. The original text is kept, with a
dated correction note.

- "Errors of five segmentation architectures correlated 0.93-0.96": the range is for **four** architectures, on echo. On
  ACDC MRI the reported value is 0.715, for two architectures.
- "TTA or dropout changes MAE by 0.11 points or less": correct as the abstract says, but measured on echo
  (EchoNet-Dynamic).
- The AUROC of 0.47 that a search summary attributed to "TTA spread" exists. It is the **video network's** TTA spread, for
  wrong-side EF calls, not a segmentation network's.

## What this means for our novelty assessment

- Our pilot observation, that instability links to EF error weaken when score and outcome come from different checkpoints,
  fits Iyer & Stough's echo finding that spread-based flags perform near chance. It does not establish anything new by
  itself.
- For cine MRI, no peer-reviewed study read in this check relates perturbation spread to per-patient EF error. "Not found"
  is not evidence of novelty: proceedings coverage was incomplete, and two key texts (Fournel; Galati STACOM) could not be
  read.
- Any manuscript wording must cite Iyer & Stough as a preprint, give the modality of each number (echo or MRI) and avoid
  "first" claims.
