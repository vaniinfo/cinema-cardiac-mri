# DRAFT: manuscript outline and Methods (T38)

**Status: working draft, 2026-12-27. Not for submission. Not reviewed by the research lead or co-authors.** Author list,
affiliations, target journal, funding, ethics wording and all results of the planned frozen evaluation are placeholders
(`[...]`). Numbers quoted from the pilot are development results on ten previously examined cases and must not appear in
the Results of the frozen evaluation. Research prototype; nothing here is clinical validation.

Working title: *[Sensitivity of released cine-MRI foundation-model segmentation checkpoints to preprocessing geometry, and its
relation to volumetric error: a prespecified evaluation on the ACDC test set]*

## Outline

1. **Introduction**
   - Automated short-axis segmentation and ventricular volumetry; foundation models released with several fine-tuned
     checkpoints (CineMA; Fu et al., Communications Medicine 2026, doi:10.1038/s43856-026-01636-0).
   - Known issues to cite, not claim: RV and basal-slice difficulty (Bernard 2018; Martín-Isla 2023; Caudron 2012), shift
     variance of CNNs (Azulay & Weiss 2019; Zhang 2019), test-time-augmentation and uncertainty-based quality control (Wang
     2019; Ng 2023; Sander 2020; Robinson 2019; Ruijsink 2020; Fournel 2021). See `docs/literature_stability_T35.md`
     (abstract-level, non-systematic; full-text verification pending).
   - Gap, stated cautiously ("to our knowledge, in a non-systematic search"): [per-patient EF instability under small window
     shifts; slice-count rounding at resampling boundaries; perturbation instability against volumetric error].
   - Aims: (E) accuracy of nine released checkpoints on held-out ACDC test patients; (F) sensitivity of RV conclusions to the
     reference [pending permission]; (G) sensitivity to preprocessing geometry; (H) accurate EF despite local contour error;
     (I, exploratory) instability as a reference-free warning signal [only if approved for the frozen evaluation].
2. **Methods** (draft below).
3. **Results**
   - 3.1 Development pilot (ten cases; clearly labelled as development, not evaluation): implementation checks, geometry
     pilot, repeatability, synthetic coverage analysis. [Short; supplementary detail.]
   - 3.2 Frozen evaluation on 40 untouched test patients: [PENDING: protocol approval, lock, data access (D-acdc-source)].
   - 3.3 Synthetic resampling-boundary analysis (no patient data).
4. **Discussion**: what the results support; agreement between checkpoints is not accuracy; seeds share architecture and
   pre-training; dataset-specific in-domain advantage of the ACDC family; RV basal dependence; implications for pipelines that
   resample anisotropic stacks.
5. **Limitations**: single public dataset, one vendor family in ACDC [verify], 2D-acquired stacks, model-grid volumetry,
   expert reference variability, development-set reuse, small n, exploratory thresholds, machine-specific repeatability.
6. **Data and code availability**: public data from the official sources only; code at the public repository; no weights or
   labels redistributed.

## Methods (draft)

### Study design
This is a retrospective technical evaluation of released segmentation checkpoints on a public dataset, conducted under a
written protocol (`docs/protocol_public_benchmark.md`, version [v0.5 draft; final version and lock date pending]). No model was
trained or fine-tuned. Analyses were divided a priori into (i) a development pilot on ten test patients that had been examined
before the protocol was written and were used to develop and debug every analysis, and (ii) a frozen evaluation on the
remaining 40 test patients, to be run once after the protocol, cohort, code, software environment, checkpoints, reference
labels and analysis definitions are fixed by a cryptographic lock. Results from (i) are reported as development results only.

### Data
The ACDC dataset (Bernard et al., IEEE TMI 2018) provides cine short-axis MRI with expert segmentations of the left-ventricular
(LV) cavity, LV myocardium and right-ventricular (RV) cavity at end-diastole (ED) and end-systole (ES). The 50 official test
patients (101-150) were not used to train any of the evaluated checkpoints: the ACDC checkpoints were fine-tuned on patients
001-100 only, and neither the M&Ms nor M&Ms-2 training data contain ACDC data [cite upstream code and dataset papers]. The
development pilot comprised the first two patients by identifier in each of the five diagnostic groups (n = 10); the frozen
evaluation cohort comprises the other 40 (eight per group). Source archives were obtained from the official server and
verified by SHA-256 before every analysis. [Licence statement: CC BY-NC-SA 4.0; non-commercial research use.]

### Models and inference
Nine released short-axis segmentation checkpoints were evaluated: three fine-tuning datasets (ACDC, M&Ms, M&Ms-2) x three
random seeds (Hugging Face revision [b1251ee5...], weights verified by SHA-256 at load). Images were linearly resampled to
1 x 1 x 10 mm, cropped to 192 x 192 in-plane, scaled per volume to [0, 255] and segmented frame by frame with bfloat16
autocast. A first pass centred on the field of view located the LV and myocardium; a second pass was centred on their
predicted centroid. No reference mask was used at any step of inference. Predictions were kept on the model grid; labels were
restored to the acquisition grid by nearest neighbour for overlap metrics only.

### Reference standard and outcomes
Primary reference: the original ACDC expert masks at the dataset ED and ES frames. [Secondary reference: refined basal RV
labels (Zhao et al., MICCAI 2024); reporting pending permission.] Outcomes per patient and checkpoint: LV and RV end-diastolic
volume (EDV), end-systolic volume (ESV) and ejection fraction (EF), LV mass (ED myocardial volume x 1.05 g/ml); Dice, 95th
percentile Hausdorff distance and average symmetric surface distance per structure and phase; minimum per-slice Dice within
the basal 20 mm (empty-slice rules prespecified). Volumes were measured on the model grid.

### Statistical analysis
The patient is the unit of analysis; seeds are repeated measurements of the same patient. For each checkpoint family, the
per-patient absolute error is the mean over seeds of the absolute error; signed bias, error of the seed-averaged prediction and
between-seed SD are reported separately. Every expected patient x checkpoint pair is accounted for as observed, failed or
missing. Descriptive flags (e.g. "accurate EF" = |EF error| <= 5 percentage points; "poor basal contour" = minimum basal
slice Dice < 0.70, sensitivity 0.60 and 0.80) are formed per checkpoint, combined per checkpoint where they are composite,
and assigned to a patient only with at least two of three observed concordant seed votes. Paired family comparisons use
percentile bootstrap intervals over patients (10,000 resamples, seed 0). No hypothesis tests are primary; no correction for
multiplicity is claimed. [Preprocessing sensitivity and instability analyses on the frozen cohort: only if separately
approved; specification `docs/instability_measures_spec_T36.md`.]

### Preprocessing sensitivity (development pilot)
On the ten pilot patients, inference was repeated with the second-pass window shifted by +/-10 mm along each in-plane axis,
with nearest-neighbour instead of linear image resampling, and with two-fold through-plane subsampling of a 5 mm stack. Changes
were computed per checkpoint against the unperturbed run of the same session and summarised per patient (mean over seeds of
the absolute change; crop factor = largest of the four shifts).

### Resampling-boundary analysis (synthetic)
Synthetic stacks (5, 8 and 10 mm slices; 21 geometries each, including 20 random orientations and origins) with slice-specific
intensities and a terminal marker were passed through the unchanged preprocessing and nearest-neighbour restoration functions,
and every voxel of each resampled plane was classified as interpolated, copied from the last acquired slice, zero-filled or
mixed.

### Repeatability
Run-to-run repeatability was assessed under the default and a deterministic GPU configuration in two prespecified studies
(nine pairs chosen by identifier; 13 pairs chosen because they had varied between sessions), each with five repeats per
setting [results: see development results].

### Reporting
Per-patient values are not published; groups with fewer than three patients are suppressed in public tables. [STARD-AI /
CLAIM checklist: to be completed.]

## Placeholders still open
- Frozen-evaluation results, figures and tables (blocked: protocol approval, lock, data access).
- Refined-label results (blocked: D-refined-labels-permission).
- Full-text verification of the cited QC and uncertainty literature; MICCAI/STACOM/MIDL search.
- Licence and data-use wording (D-license); author contributions; competing interests.
