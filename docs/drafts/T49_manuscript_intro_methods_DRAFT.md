# DRAFT: manuscript Introduction and Methods, revision 2 (T49)

**Status: working draft, 2026-12-27. Not for submission. Not reviewed by the research lead or co-authors.**

- Revises `docs/drafts/T38_manuscript_outline_methods_DRAFT.md`. That file is kept unchanged as the earlier version.
- Placeholders in square brackets: author list, affiliations, target journal, ethics and licence wording, and every result
  of the held-out evaluation.
- Pending results are **left blank** on purpose.
- Completed development (pilot) work is described separately from the proposed held-out analyses.
- Research prototype. Nothing here is clinical validation.

Access level of each citation:
- **FT** = full text read;
- **ABS** = abstract only;
- **PP** = preprint, not peer reviewed.

Sources: `docs/literature_evidence_inventory.md`, `docs/literature_stability_T35.md`, `docs/literature_fulltext_T47.md`.
Before submission, cite only FT items, or mark the others to be read.

Working title: *[Accuracy and preprocessing sensitivity of released cine-MRI foundation-model segmentation checkpoints: a
prespecified evaluation on held-out ACDC test patients]*

## 1. Introduction (draft text)

Automated segmentation of short-axis cine cardiac magnetic resonance (CMR) images is widely used to derive ventricular
volumes and ejection fraction (EF). The ACDC challenge showed that the best methods reach high agreement with experts for
clinical indices, while failures remain, particularly at the base (Bernard et al. 2018 [ABS; dataset paper]).

Foundation models for CMR are now released together with several fine-tuned checkpoints for the same task. CineMA (Fu et al.
2026 [FT]) provides short-axis segmentation checkpoints fine-tuned on three datasets, each with three random seeds.
Agreement between such checkpoints is not evidence of accuracy, because they share an architecture and pre-training.
Errors of different segmentation models can be strongly correlated (Iyer & Stough 2026 [PP, ABS]).

Two technical properties of these pipelines are known in general:
- Convolutional networks are not invariant to small translations of the input (Azulay & Weiss 2019 [ABS]; Zhang 2019 [ABS]).
- Predictions under test-time perturbation can serve as an uncertainty estimate (Ayhan & Berens 2018 [title only];
  Wang et al. 2019 [FT]).

Quality control (QC) for CMR segmentation has been developed with several approaches:
- uncertainty estimates (Ng et al. 2023 [FT via arXiv]; Mehrtash et al. 2020 [FT]);
- predicted segmentation quality (Robinson et al. 2019 [FT]; Galati & Zuluaga 2021 [FT]; Fournel et al. 2021 [ABS]);
- uncertainty-guided correction (Sander et al. 2020 [FT]);
- rule- and curve-based checks (Ruijsink et al. 2020 [FT]; Full et al. 2026 [FT]).

Most of this work judges QC against overlap or surface-distance metrics rather than against error in EF or volume. An
exception is echocardiography, where ensemble uncertainty was evaluated against volume error (Zhang X et al. 2022 [ABS]).
Basal-slice selection is a major source of RV variability for human readers too (Caudron et al. 2012 [ABS]).

In a non-systematic search, we did not find reports of:
- (i) per-patient EF changes of released cardiac checkpoints under small shifts of the model's crop window;
- (ii) the effect of slice-count rounding and boundary handling when anisotropic cine stacks are resampled to the model's
  10 mm grid;
- (iii) perturbation instability evaluated against EF error in cine CMR in peer-reviewed work.

Not finding them does not establish novelty [to be re-checked before submission].

Aims:
- (E) Accuracy of nine released checkpoints on 40 held-out ACDC test patients: LV and RV volumes and EF, and overlap metrics.
- (F) [Only if permission is obtained] Sensitivity of RV conclusions to the basal RV reference convention.
- (G) Development-set description of preprocessing sensitivity and of resampling-boundary behaviour.
- (I) [Only if separately approved] An exploratory, prespecified test of whether reference-free perturbation instability
  tracks EF error on the held-out patients.

## 2. Methods (draft text)

### 2.1 Study design

This is a retrospective technical evaluation of released segmentation checkpoints on a public dataset, under a written
protocol (`docs/protocol_public_benchmark.md`, version [final version and lock date: blank]). No model was trained or
fine-tuned.

The work has two parts, defined before any held-out data were obtained.

**(i) Development analyses (completed).**
- Data: ten ACDC test patients.
- These patients are held out from model training (authors' split) but were examined repeatedly by us. Every analysis was
  developed and debugged on them.
- Their results are development results. They are not pooled with, or used as, evaluation results.

**(ii) Held-out evaluation (proposed, not yet performed).**
- Data: the remaining 40 test patients, eight per diagnostic group, not yet obtained or examined.
- To be run once, after the protocol, cohort, code (including every project module reachable from the analysis entry
  points), software environment (pins and the installed versions), checkpoints, reference labels and analysis definitions
  are fixed by a SHA-256 lock.
- The statistical plan is drafted in `docs/drafts/T48_heldout_statistical_plan_DRAFT.md` and is not yet approved.

### 2.2 Data

The ACDC dataset (Bernard et al. 2018) provides cine short-axis CMR with expert segmentations of the LV cavity, LV
myocardium and RV cavity at end-diastole (ED) and end-systole (ES).

The 50 official test patients (101-150) were not used to train the evaluated checkpoints:
- the ACDC-family checkpoints were fine-tuned on patients 001-100 (upstream split files);
- the M&Ms and M&Ms-2 training sets do not contain ACDC data [cite dataset papers; verify].

Cohorts:
- Development set: the first two patients by identifier in each diagnostic group.
- Held-out set: the other 40.

Source archives come from the official server only and are verified by SHA-256 before every analysis. [Licence: CC BY-NC-SA
4.0, non-commercial research use; verify wording.]

### 2.3 Models and inference

Nine checkpoints were used: three fine-tuning datasets (ACDC, M&Ms, M&Ms-2) x three seeds. They were loaded by pinned Hugging
Face revision, and their weights were verified by SHA-256 at load.

Official preprocessing and inference were used unchanged. These are the proposed defaults for the held-out evaluation:
- linear resampling to 1 x 1 x 10 mm;
- in-plane crop to 192 x 192;
- per-frame intensity scaling;
- frame-by-frame segmentation;
- a first pass centred on the field of view, and a second pass centred on the predicted LV and myocardium.

No reference mask is used at any inference step. Predictions are kept on the model grid. Labels are restored to the
acquisition grid by nearest neighbour, for overlap metrics only.

### 2.4 Reference standard and outcomes

- Primary reference: the original ACDC expert masks at the dataset ED and ES frames.
- [Secondary reference: refined basal RV labels (Zhao et al. 2024); used only if permission is granted.]
- Outcomes per patient and checkpoint:
  - LV and RV EDV, ESV and EF;
  - LV mass (ED myocardial volume x 1.05 g/ml);
  - Dice, HD95 and mean surface distance per structure and phase;
  - minimum per-slice Dice in the basal 20 mm, with empty-slice rules fixed in advance.
- Volumes are measured on the model grid (primary) and on the acquisition grid after restoration (secondary).
- Automatic phase selection (the frames with the largest and smallest predicted LV volume) is reported separately from
  dataset-frame results.

### 2.5 Statistical analysis (held-out evaluation; proposed)

- The patient is the unit of analysis. Seeds are repeated measurements of the same patient.
- A family's per-patient absolute error is the mean over its seeds of the absolute error.
- Every expected patient x checkpoint pair is accounted for.
- Undefined values are never counted as zero or as false.
- Uncertainty: 95% percentile bootstrap intervals over patients (10,000 resamples, seed 0), with paired family comparisons.
- Primary analyses are estimation, without hypothesis tests. No multiplicity-adjusted claims are made.
- Results: [blank].

### 2.6 Development analyses (completed; development results only)

**Preprocessing sensitivity.** On the ten development patients, inference was repeated with these changes, one at a time:
- the second-pass crop window shifted by +/-10 mm along each in-plane axis;
- nearest-neighbour instead of linear image resampling;
- two-fold through-plane subsampling of a 5 mm stack.

Changes were measured against the unperturbed run of the same session and summarised per patient.

**Resampling-boundary analysis (synthetic).**
- Synthetic stacks: 5, 8 and 10 mm slices; 21 geometries each.
- Each stack had slice-specific intensities and a terminal marker.
- They were passed through the unchanged preprocessing and restoration functions.
- Every voxel of each resampled plane was classified as interpolated, copied from the last acquired slice, zero-filled or
  mixed.

**Run-to-run repeatability.** Two prespecified studies, each with five repeats under the default and under a deterministic
GPU configuration:
- (a) nine checkpoint-patient pairs chosen by identifier;
- (b) the 13 pairs that had differed between two earlier sessions.

Repeats were compared on the model grid when the second-pass window was unchanged. All pairs of repeats were also compared
on the acquisition grid at the dataset ED/ES frames, stratified by whether the window had moved. Observed maxima are reported
as descriptive ranges, not tolerances.

**Reference-free instability measures.** These were specified and committed before any comparison with error:
- crop-shift EF change (S1);
- shift-only spreads (Q1-Q3);
- mask disagreement between shifted predictions (Q4);
- EF change at fixed baseline frames (S1_BF);
- the EF difference between seeds (Q5).

They were compared descriptively with baseline absolute EF error in two settings:
- the seed-mean setting;
- a held-out-seed setting, in which the score comes from two seeds and the error from the third.

Simple reference-free baselines (predicted EDV and EF) were included. There was no threshold selection.

### 2.7 Optional held-out instability analysis (proposed; only if separately approved)

This analysis would apply the frozen instability specification unchanged to the held-out patients, with the held-out-seed
setting as primary. It needs a separate approval and new inference (the shift conditions). Results: [blank].

### 2.8 Reporting

- Per-patient values are not published.
- Groups with fewer than three patients are suppressed in public tables.
- [STARD-AI / CLAIM checklist: to be completed.]

## 3. Results

- 3.1 Development: [summary of the pilot findings, labelled as development; see the `docs/followup_results_*` files].
- 3.2 Held-out evaluation: [blank].
- 3.3 Synthetic boundary analysis: [summary of T22/T32].

## Changes from T38

- Citations now carry their access level. QC literature added after full-text checking (T47): Mehrtash, Galati, Full, and
  Iyer & Stough as a preprint.
- "Frozen evaluation" was renamed "held-out evaluation". The ten pilot patients are a development set (T33).
- The repeatability methods now describe the native-grid, all-pairs comparison and its stratification (T41). They no longer
  imply that differences are absent from the measured frames.
- The lock description now includes the code import closure, the installed-versus-pinned runtime check and optional-analysis
  gating (T31, T46).
- Instability methods now include the shift-only scores, the phase regimes, the held-out-seed setting and the simple
  baselines (T42-T45).
