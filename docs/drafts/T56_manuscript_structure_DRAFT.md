# DRAFT: manuscript structure, revision 3 (T56)

**Status: working draft, 2026-12-27. Not for submission. Not reviewed by the research lead or co-authors.**

- Revises the structure of `docs/drafts/T49_manuscript_intro_methods_DRAFT.md`, which is kept unchanged.
- Pending results are blank. The endpoint hierarchy follows protocol v0.7 section 4 and `docs/statistical_analysis_plan.md`
  section 2.
- Citation access levels: `docs/literature_fulltext_T47.md` and `docs/literature_competing_T55.md`.
- Research prototype; not clinical validation.

Working title: *[Accuracy of released cine-MRI foundation-model segmentation checkpoints for right-ventricular function: a
prespecified evaluation on held-out ACDC test patients]*

## 1. Introduction

- Automated short-axis volumetry; released foundation-model checkpoints (Fu et al. 2026, full text).
- Why the RV is the primary target: the largest and least consistent errors (ACDC: Bernard et al. 2018; basal slice
  selection: Caudron et al. 2012, abstract only).
- Checkpoint agreement is not accuracy. EF errors of segmentation models can be correlated: Iyer & Stough 2026 (preprint;
  0.93-0.96 on echo, 0.715 on ACDC MRI for two architectures).
- Known pipeline properties, cited rather than claimed:
  - CNN shift variance (Azulay & Weiss 2019; Zhang 2019; abstracts);
  - test-time augmentation as uncertainty (Wang 2019, full text);
  - cardiac QC, mostly judged against Dice (Ng 2023; Robinson 2019; Mehrtash 2020; Galati 2021; Fournel 2021, abstract;
    Ruijsink 2020; Full 2026).
- Aim: prespecified estimation of RV EF error and RV overlap for nine released checkpoints on 40 held-out patients, with LV
  and myocardial results as key secondary endpoints.

## 2. Methods

1. **Study design.** Retrospective technical evaluation. Development set (10 patients; held out from training, not from us)
   kept separate from the held-out set (40 patients). Protocol and statistical plan fixed by a SHA-256 lock (schema 4:
   protocol, statistical plan, code import closure, environment pins and installed versions, checkpoints, references,
   analysis definitions).
2. **Data.** ACDC test patients 101-150; official source; integrity by SHA-256; licence.
3. **Models and inference.** Nine checkpoints; official preprocessing and inference unchanged (proposed defaults); run once;
   all predictions saved.
4. **Reference standard.** Original ACDC masks at the dataset ED/ES frames. [Refined RV labels: conditional, pending
   permission.]
5. **Endpoints.**
   - Primary, per family: RV EF MAE; RV Dice at ED and ES.
   - Key secondary: LV EF error; LV and myocardial Dice at ED and ES.
   - Secondary: volumes, LV mass, basal disagreement, joint flags, error cancellation, surface distances.
   - Conditional secondary: RV reference sensitivity.
   - Exploratory (only if approved): preprocessing sensitivity, instability / QC.
6. **Statistical analysis.**
   - Patient as unit; family value = mean over seeds.
   - One patient-indexed paired bootstrap (10,000 draws, seed 0), shared by all intervals; eligibility inside each draw;
     effective n and undefined draws reported.
   - Estimation without primary hypothesis tests; accounting of all 360 pairs; no imputation.
7. **Development analyses (completed, reported as development).**
   - geometry and preprocessing sensitivity;
   - synthetic resampling-boundary analysis;
   - run-to-run repeatability (window-move mechanism; observed maxima, not tolerances);
   - reference-free instability scores against EF error, with held-out-seed and matched-baseline comparisons.
8. **Reporting.** Aggregates only; groups with fewer than 3 patients suppressed. [STARD-AI / CLAIM: to complete.]

## 3. Results

- 3.1 Cohort and accounting: [blank].
- 3.2 Primary endpoints, per family: [blank].
- 3.3 Key secondary endpoints: [blank].
- 3.4 Secondary endpoints: [blank].
- 3.5 Conditional secondary: [blank; or "not reported: permission not granted"].
- 3.6 Development results, labelled as development: summary of T10, T21-T45 and T51, and of T22/T32 (synthetic).

## 4. Discussion

- What the primary estimates support: [blank].
- Agreement between checkpoints is not accuracy.
- RV basal dependence; resampling-boundary behaviour of 10 mm model grids.
- Instability as a warning signal: development results are weak and mixed. Simple baselines perform comparably, and a
  preprint (echo) reports near-chance spread-based flags. No QC claim.

## 5. Limitations

- One public dataset and centre.
- Small development set, reused.
- Machine-specific run-to-run variation.
- Model-grid volumetry.
- Expert reference variability.
- Exploratory analyses only if approved.
- Non-systematic literature search, some sources abstract-only.

## 6. Availability

Public data from official sources only. Code in the public repository. No weights or labels redistributed.
