# Research novelty and competing-publications matrix (2026-12-25)

Based on `docs/literature_evidence_inventory.md` (IDs) and an internal gap analysis (kept local). Ratings are judgements, not measurements.
Novelty confidence = how confident we are that the specific contribution is not already published (searches were not systematic).

## Summary table

| Topic | Closest competitors | Novelty confidence | Feasibility now | Importance | Reviewer risk | Recommendation |
|---|---|---|---|---|---|---|
| T1 / RQ1 cross-checkpoint clinical agreement (LV, RV, mass vs reports) | A1, B6, B4, A6 | Moderate (narrow claim only) | High (data exist) | Moderate | High: small pilot, report reference, mappings to confirm | **Retain, revise** (pilot framing; M&Ms-2 hypothesis for new cases) |
| T2 / RQ2 anatomical sources, incl. RV reference sensitivity | B2, C4, C1, B4, B1 | Moderate for LV+RV+mass attribution and RV reference sensitivity | Partial (needs reader + public experiment) | High | Moderate | **Retain, revise; make it the explanatory core** |
| T3 / RQ3 disagreement as failure detector | B2, D1-D5, B6, D8 | Low (concept pre-empted); only "dataset-variant disagreement" is new | Low (n too small) | Moderate | High | **Defer** as a study; keep descriptive per-case flags only |
| T4 / RQ4 geometry / reconstruction | C7, C8 (non-AI); none for AI 8 -> 10 mm | Moderate-high | Medium (public data; needs approval) | Moderate | Low-moderate | **Retain, revise** as a controlled public-data experiment |
| T9 / RQ5 accurate EF despite wrong contours | B11, B2, C5, D2 | Low as a stand-alone; moderate for slice-level decomposition | Low (needs contour reference) | High (message) | Moderate | **Merge into T2** (secondary analysis) |
| T5 ACDC pilot 10 -> 50 | A1 Supp. Tables, A3 | Low (supporting) | High (needs download approval) | Supporting | Low | **Retain** as supporting evidence; combine with convention experiment |
| T6 reports as reference | B4, B6, C6 | Low | High | Supporting | Low | **Merge** into limitations / methods |
| T7 regional motion | - | n/a | Low | Later | - | **Defer** (unchanged) |
| T8 scar (EMIDEC) | - | n/a | On hold | Later | - | **Defer** (unchanged) |
| New T10: RV reference-sensitivity experiment on public data (original vs refined ACDC RV labels; shared SOP, reframed 2026-12-26) | B2, B9, C4 | Moderate (B2 did it for retrained models, not for released CineMA variants) | Medium (public data + released labels; approval) | High | Low-moderate | **Add, as part of T2** |

## Detailed entries

### T1 / RQ1. Cross-checkpoint clinical generalization
- Question: how closely do the released ACDC, M&Ms and M&Ms-2 SAX checkpoints, unchanged, agree with clinically reported LV/RV
  EDV, ESV, EF and LV mass on the same independent routine clinical exams?
- Closest: A1 (CineMA external, LV only, per variant on Kaggle/Rescan); B6 (Philips 1.5T, report-derived reference, 3 commercial
  tools, LV+RV+mass); B4 (report reference, Siemens); A6 (released CineMA on 14 private patients, Dice only).
- Established: report-based validation designs; external LV results per CineMA variant; RV agreement worse than LV.
- Unanswered: RV, RVEF and mass for released CineMA variants on independent clinical data; Philips 3T; whether the authors'
  M&Ms-2 recommendation holds on such data.
- Our contribution: per-patient, per-variant LV+RV+mass agreement on routine clinical exams, with failures reported.
- Supporting evidence: published per-variant external results (A1).
- Missing: confirmed mappings; enough patients; second-seed check.
- Physician involvement: low (mapping, report conventions from the lab).
- Additional data: lab answers; ideally 20-40 more exams for a confirmatory set.
- Experiments: none new for the pilot; re-analysis with all values (flags shown) as primary.
- Feasibility high; importance moderate; novelty moderate if stated narrowly; reviewer risk high.
- Recommendation: retain, revise (pilot; never "first").

### T2 / RQ2. Anatomical sources of disagreement (+ RV reference sensitivity, + RQ5 merged)
- Question: which anatomical errors (basal over/under-inclusion, apical, right-atrial inclusion, RVOT, myocardial boundary,
  missing/disconnected contours, ED/ES choice, annotation convention) explain model-report differences, per variant?
- Closest: B2 (RV basal convention changes RVEF; high Dice, wrong EF), C4 (ACDC excludes RV infundibulum; SOPs differ from SCMR),
  C1 (basal error dominates), B4 (qualitative error list), B1 (public label base/RVOT problems).
- Established: base and RV are the main error sources; conventions change EF; Dice hides EF error.
- Unanswered: slice-level attribution of LV, RV and mass differences for released CineMA variants on clinical data; whether each
  variant's RV error depends on the reference convention (shared SOP vs RVOT-inclusive). The three training datasets state the same
  written SOP, so error differences between variants are not attributed to learned conventions (reframed 2026-12-26, T05).
- Our contribution: case-level attribution with blinded reader review + a public-data reference-sensitivity test (T10).
- Supporting evidence: ACDC pilot per-slice data; published base/RV error literature.
- Missing: blinded reader review; the convention experiment.
- Physician involvement: high (blinded slice review; confirm lab conventions).
- Feasibility medium; importance high; novelty moderate; reviewer risk moderate (small n, one reader).
- Recommendation: retain as the explanatory core; merge RQ5 here.

### T3 / RQ3. Automated failure detection from dataset-variant disagreement + consistency checks
- Closest: B2 (disagreement AUROC 0.43-0.73), D3 (physiology/coverage QC, sens 95%/spec 83%), D4 (ensembles), D5 (AUC 0.748), B6.
- Established: disagreement and consistency checks are modest flags; models share errors (C1, D8).
- Unanswered: whether disagreement between *dataset-specific* checkpoints (convention + domain) predicts volume/EF error.
- Feasibility now: low (needs dozens of failures). Reviewer risk high with a small pilot.
- Recommendation: defer; report flags descriptively per case; write the analysis plan before new data.

### T4 / RQ4. Geometry and reconstruction sensitivity
- Closest: C7, C8 (non-AI reconstruction); none found for AI 8 -> 10 mm resampling and native-space restoration.
- Unanswered: separate model error, resampling error, label restoration error and integration error, against expert masks.
- Our contribution: controlled experiment on public data with expert masks (resample at different spacings; compare model-grid vs
  native-grid measurement).
- Physician involvement: none. Data: public (ACDC; 40 more test patients need download approval).
- Feasibility medium; novelty moderate-high; reviewer risk low-moderate.
- Recommendation: retain, revise into a controlled experiment (needs your approval: it changes model input spacing in an
  experiment).

### T9 / RQ5. Accurate EF despite wrong contours
- Closest: B11 (cancellation shown), B2 ("silent failures"), C5 (reader EF bias near 0 despite large volume bias), D2.
- Established mechanism; unanswered: slice-level decomposition for released CineMA variants on clinical data.
- Recommendation: merge into T2 as a secondary analysis; not a separate paper.

### T10 (new). RV reference sensitivity, public data (reframed 2026-12-26, T05)
- Run the released checkpoints on ACDC test patients scored against both original and refined RV-base labels (B9); measure how
  each family's RV errors and the family ranking change with the reference. The three training datasets share one written SOP
  (C4 and the 2026-12-25 additions in the evidence inventory), so this is not a test of learned convention differences.
- Closest: B2 (retrained models; not released CineMA variants).
- Needs: download of refined labels and remaining ACDC test cases (approval); inference only.
- Recommendation: add as part of T2.

## Publication strategy

| Option | Assessment |
|---|---|
| A. One integrated clinical evaluation + failure analysis | Clinical part alone is weak (small pilot, report reference, few readers) |
| B. Clinical paper + separate technical paper (geometry + QC) | Forces two thin papers; QC is not feasible yet |
| **C. Public-data methodological core + independent clinical pilot, one paper** | **Recommended.** Public data give expert references for convention and geometry effects (T10, T4, T5); the clinical evaluation tests whether the same patterns appear on routine exams (T1, T2) |
| D. Other | A short clinical communication first is possible if the team wants speed, but it would pre-empt the stronger paper |

- Strongest primary question: **Do the three released CineMA SAX variants, applied unchanged, agree with clinical measurements on
  independent routine clinical exams, and are their disagreements explained by basal-slice handling and the reference convention
  (shared SOP vs RVOT-inclusive)?** (T1 + T2)
- Secondary questions (up to three): (1) RV reference sensitivity on public data with original vs refined labels (T10);
  (2) geometry/reconstruction effects on expert-masked public data (T4); (3) accurate EF despite contour errors, as a slice-level
  secondary analysis (T9, within T2).
- What would make it substantially stronger than "external evaluation of an existing model": an expert-referenced mechanism
  (reference convention + geometry) tested on public data and then seen in clinical data; a blinded reader; patient-level reporting of every
  case including failures; a pre-written plan for any new cases.
- Strongest defensible novelty claim: "To our knowledge (non-systematic search, December 2026), no study has compared the three
  released CineMA short-axis variants, applied without retraining, on the same independent routine clinical cohort for LV and RV
  volumes, EF and LV mass, nor measured how much their RV error estimates depend on the reference convention."

## Revision 2026-12-26 (T30, after the geometry pilot T10 and follow-ups T21-T27)

No new literature search was made for this revision. The ratings below change only where our own pilot evidence changed
feasibility or the precise claim. Novelty statements still rest on the non-systematic searches of 2026-12-25.

| Topic | Change | Reason |
|---|---|---|
| T4 / RQ4 geometry | Feasibility medium -> **high on public data**; claim narrowed | T10 ran with the model, and T22 checked rounding and boundary fill on synthetic stacks. The defensible claim is narrow: how one released model's official preprocessing treats stack coverage, the slab edge and the crop, and how far that moves measurements. Novelty for the AI 8 -> 10 mm case stays moderate-high but **unverified**: no AI paper on it was found, and the search was not systematic. |
| New T11 measurement stability (crop, interpolation, re-runs) | Added. Novelty **unknown** (not searched). Feasibility high (public data). Importance moderate. Reviewer risk moderate | Robustness of segmentation to preprocessing and test-time perturbation is a known general topic, which needs a search before any claim. The pilot-specific findings (RV-basal concentration, no edge contact, mixed direction relative to the expert) are descriptive on 10 patients. |
| T3 / RQ3 failure detection | Unchanged (**defer**); one new candidate signal | T25: instability under a 1 cm crop shift was larger where the basal contour already disagreed with the expert (descriptive, n = 10 per group). This is a hypothesis for a pre-registered study, not evidence of a detector. |
| T9 / RQ5 accurate EF, wrong contour | Unchanged (merged into T2); method fixed | T21 fixed the counting rule: both conditions must hold in the same checkpoint. The separate rule over-counted one patient in 4 of 18 pilot tables. |
| T10 RV reference sensitivity | Unchanged; still blocked by permissions | Draft permission request prepared (T29, not sent). |

What would lower these ratings: a published study of CineMA or a comparable released foundation model under crop and
interpolation perturbation, or of slice-count rounding in 10 mm resampling pipelines. Searching for these is a recommended next step
(proposal only).

## Revision 2026-12-27 (after T31-T37)

A non-systematic, abstract-level search was made (T35, `docs/literature_stability_T35.md`).

| Topic | Change | Reason |
|---|---|---|
| T11 measurement stability | Novelty **unknown -> low for the general idea, unverified for the specifics** | CNN shift variance (Azulay & Weiss 2019; Zhang 2019) and test-time augmentation as uncertainty (Wang 2019) are published. Not found: EF instability under crop shifts of released cardiac checkpoints, and slice-count rounding at resampling boundaries (T32 adds the part-zero edge plane). Not found is not evidence of novelty. |
| T3 / RQ3 failure detection | Still **defer**; candidate signal specified | Uncertainty-based cardiac QC is published (Ng 2023, Sander 2020, Robinson 2019, Fournel 2021). Perturbation instability against volume or EF error (not Dice) was not found for cine MRI (closest: Zhang X 2022, echocardiography). T37 is development-set evidence only. |
| Re-run repeatability | New sub-finding, low importance on its own | T34: within-session non-repeatability survives PyTorch deterministic settings on this machine; tiny in size. Training-time non-determinism is published (Zhuang 2022); inference-time not found in this search. |

Before any novelty wording: full texts of the key papers and a MICCAI / STACOM / MIDL search (done in T47, see the next revision).

## Revision 2026-12-27 (T47 full-text check, after T41-T45)

Full texts were read where open (`docs/literature_fulltext_T47.md`; access level per paper is stated there; Zhang X 2022 and
Fournel 2021 remain ABSTRACT ONLY; Ayhan & Berens 2018 TITLE ONLY).

| Topic | Change | Reason |
|---|---|---|
| T11 measurement stability | Unchanged: **low for the general idea; specifics [A] crop-shift EF instability of released cardiac checkpoints and [B] slice-count rounding / edge planes not found** | Full texts confirm Wang 2019 used flip/rotation/scale (not translation) and Dice-level evaluation; Ng 2023 used noise/blur/deformation. Not found is not evidence of novelty. |
| T3 / RQ3 failure detection | **Lowered further; defer** | Cardiac QC against Dice/HD is well established (Robinson, Mehrtash, Galati, Ng). Instability against EF error in cine MRI not found in peer-reviewed work, but a December 2026 preprint (Iyer & Stough, arXiv:2612.32263, mainly echo, with ACDC) reports correlated errors across segmentation models and negligible test-time-augmentation effect on EF error. Our own T44: correlations shrink when score and outcome come from different checkpoints, and simple baselines (predicted EDV/EF) match the candidates in some groups (T45). |
| Re-run repeatability | Unchanged, low importance; corrected by T41 | GPU non-determinism is a known issue (Renard 2020, snippet only). T41: run-to-run differences reach the measured frames through tiny pass-2 window moves. |

## Revision 2026-12-27 (T55, full text of Iyer & Stough and closest competing studies)

See `docs/literature_competing_T55.md`.

| Topic | Change | Reason |
|---|---|---|
| T3 / RQ3 failure detection | Unchanged: **defer; low** | Iyer & Stough (preprint, full text): spread-based flags for wrong-side EF calls perform near chance on echo (AUROC 0.47-0.535); EF errors of segmentation architectures correlate 0.93-0.96 on echo but 0.715 on ACDC MRI (two architectures). No peer-reviewed cine-MRI study relating perturbation spread to per-patient EF error was found (Sander 2020: correction effects only; LV-CARE-Diff and CUTE-MRI: preprints, group-level or qualitative). Our T44/T51 pilot results are consistent with weak spread-error links. |
| Correction to the T47 revision | Dated correction | The T47 row said "test-time augmentation barely changes EF error" and "correlated errors" without modality: both are echo results from a preprint; the ACDC value is 0.715. |

