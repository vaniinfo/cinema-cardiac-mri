# Proposed experimental protocol (draft for review, 2026-12-25)

Status: **proposal only. Nothing here has been run.** Each experiment needs the user's go-ahead; items marked [APPROVAL] also need
a specific decision (download, change of model input spacing, physician contact). No training or fine-tuning anywhere.
Research prototype; not clinically validated. Background: `docs/novelty_matrix.md` and an internal gap analysis (kept local).

## 1. Aims
- Primary (P): agreement of the three released CineMA SAX checkpoints (ACDC, M&Ms, M&Ms-2), applied unchanged, with clinical
  measurements on independent routine clinical exams, LV and RV separately, and the anatomical sources of disagreement.
- Secondary S1: RV reference sensitivity on public data (original vs refined ACDC RV-base labels; reframed 2026-12-26).
- Secondary S2: geometry and reconstruction effects on public data with expert masks.
- Secondary S3 (within P): how often apparently accurate EF coexists with reader-identified contour errors.
- Exploratory E1: per-case disagreement and consistency flags, described, not evaluated as a classifier.

## 2. Outcomes
- Primary outcomes (per patient, per checkpoint): signed difference model - reference for LV EDV, LV ESV, LV EF, RV EDV, RV ESV,
  RV EF; LV mass (myocardial volume x 1.05 g/ml at LV ED) as a secondary outcome, labelled exploratory until the lab's papillary
  muscle convention is known.
- Summaries: mean signed difference (bias) with 95% CI, SD of differences, 95% limits of agreement, mean and median absolute
  difference, range; number of patients with |EF difference| > 5 and > 10 pp; EF category agreement (< 40, 40-49, >= 50%).
  Always name the metric; never mix MAE with median absolute error or CV.
- Contour outcomes (public data only): Dice, HD95, per-slice volume error by level (basal / mid / apical), against expert masks.
- Reader outcomes: per slice/phase/variant, a pre-defined error category (none; basal over-inclusion; basal under-inclusion;
  apical; right-atrial inclusion; RVOT omission; myocardial boundary; missing/disconnected; other) and a "would change the
  measurement" yes/no.

## 3. Reference standards (kept separate in every table)
1. Public expert masks (ACDC; original and refined RV-base labels) -> contour and volume accuracy on public data.
2. Clinical report values -> numerical agreement only.
3. Blinded cardiologist slice review -> anatomical character and location of errors.
4. Corrected physician contours, if obtained later -> contour-level accuracy on local data.
5. Agreement between checkpoints -> consistency only; never accuracy.

## 4. Cohort
- Clinical pilot (exploratory): a local set of routine examinations. Patient = unit of analysis. Primary set fixed before any comparison
  from the inventory and report text, updated only on lab answers about mapping and stacks, never on agreement.
- Inclusion of a value: all values of the primary set are analysed (flags displayed); values with basal-coverage or stack flags
  are excluded only in a sensitivity analysis. (Change from the 2026-12-25 run, where they were excluded from the summary.)
- Confirmatory clinical set [APPROVAL, new data]: new exams with report values, SAX stack confirmed by the lab, mapping confirmed,
  analysed with this plan frozen beforehand. Size: at least 30 patients would give a bias CI of roughly +-1.4 pp for LVEF if the
  SD of differences is ~4 pp (approximation, normal theory); RV would need more. This is a precision target, not a power claim.
- Public data: ACDC test patients 101-150 (10 local; 40 need download [APPROVAL]); refined RV-base labels from Zhao 2024
  [APPROVAL, download]. ACDC is in-domain for the ACDC checkpoint: report it separately.

## 5. Methods per experiment

### P. Clinical agreement and failure analysis
- Inference: existing runs (seed 0). Optional [APPROVAL, weight download]: seeds 1-2 for each variant, because the published
  numbers average three seeds; report seed spread, do not ensemble by default.
- Phases: ED/ES = largest/smallest cavity volume per model and ventricle (matches CineMA's external analysis and SCMR); report the
  frames.
- Measurement: model grid (baseline A, user decision 2026-11-29).
- Statistics: per-patient table for every exam (including secondary-set exams, shown separately); Bland-Altman style bias and
  LoA per checkpoint with n stated; paired differences between checkpoints described with CIs (bootstrap over patients), no
  hypothesis tests on the exploratory pilot exams. Pre-specified hypothesis for the confirmatory set only: M&Ms-2 has the smallest mean
  absolute LVEF and RVEF difference (from the authors' published recommendation).
- Reader review: 3-5 exams with the largest and 2-3 with the smallest EF differences (so accurate-EF cases are reviewed too, for
  S3); basal two slices, one mid, apex, at ED and ES; outlines of the three variants shown as A/B/C in random order; no model or
  report numbers shown; one-page tick-box sheet per exam (user preference). Second reader on a subset if available, to measure
  reader spread. Answers recorded word for word; definite vs tentative kept apart; no data changes from answers.

### S1. RV reference sensitivity (public) [APPROVAL: download refined labels and 40 ACDC test cases]
- Run the three released checkpoints (inference only) on ACDC test patients; score RV against original and refined RV-base labels.
- Outcomes: RV EDV/ESV/EF error per label set and checkpoint; per-slice RV volume at the two most basal slices; Dice.
- Question (reframed 2026-12-26, T05; detail in `docs/protocol_public_benchmark.md`): how much do each family's RV errors and the
  family ranking change between the two references? The three training datasets share one written SOP, so family differences are
  described, not attributed to learned conventions. No sensitivity would be shown by paired changes with CIs including zero and an
  unchanged ranking. (The earlier expectation, ACDC closer to the original labels than M&Ms-2, assumed convention differences
  that the shared SOP does not support; it is withdrawn.)

### S2. Geometry and reconstruction (public) [APPROVAL: this changes model input spacing in an experiment]
- On ACDC patients with expert masks: (a) measure expert masks on their native grid vs after resampling to 1 x 1 x 10 mm
  (reference-only effect, no model); (b) model predictions measured on the model grid vs restored to the native grid;
  (c) simulate 8 mm stacks from 5 mm data where available (the 5 mm stacks in the test set) to mimic our scans.
- Separates: acquisition thickness, centre-to-centre spacing, gaps, preprocessing resampling, model error, restoration error,
  integration error, display artefacts. Do not assume 8 -> 10 mm loses 25% volume; physical resampling preserves volume to first
  order; the measured effect is the result.
- Stopping rule: if (a) and (b) differ by less than 2 ml / 1 pp in all summaries, report geometry as a negligible source and stop.

### E1. Disagreement and consistency flags (exploratory)
- Per exam: pairwise inter-checkpoint Dice, range of EDV/ESV/EF across checkpoints, labels at stack ends, missing intermediate
  slices, disconnected components, volume-curve jumps, LV vs RV stroke volume difference (only where the report states no
  significant regurgitation or shunt).
- Description only (examples and scatter plots against report differences). No sensitivity/specificity on a small pilot.

## 6. Missing and inconsistent references
- Report values are kept exactly as printed. Internal inconsistencies (e.g. an indexed volume or mass index that does not match
  the printed volume and BSA) are flagged; the affected value is excluded from the primary analysis by rule and analysed in a
  sensitivity analysis with each candidate value; lab adjudication requested. Identical reports stay in the secondary set until
  ownership is confirmed; mapping is never chosen by
  agreement. A missing value is "not recorded".

## 7. Bias and confounding
- Reference convention bias: lab rules (basal slice, papillary muscles, RVOT) unknown; differences may reflect conventions, not
  model error. Mitigation: ask the lab; S1.
- Spectrum: a small, non-consecutive set of clinical exams; results may not generalise.
- Selection: exams chosen by the lab, not consecutive.
- Stack selection: some exams have more than one candidate SAX stack.
- Phase selection: automatic max/min vs reader-chosen phases.
- Reader bias: one reader, who has seen earlier outlines and questions; blinding to variant and numbers mitigates.
- Single seed: seed 0 may be unrepresentative of a variant.
- Multiple comparisons: 3 checkpoints x 7 measures; descriptive only, no significance claims.

## 8. Exploratory vs confirmatory
- Exploratory (already seen or informed by observation): any clinical exams already inspected; ACDC pilot 10 cases; all flags.
- Confirmatory (only if new data are obtained after this plan is approved): new clinical exams; the 40 unseen ACDC test patients
  for S1/S2. Hypotheses for these are those written in this document.

## 9. Order of work (each step a separate approval)
1. Lab questions (mapping, duplicates, stacks, questionable report values, conventions). No computation.
2. Re-summarise the existing comparison with all values as primary (reads existing CSV; no inference).
3. Blinded reader sheets for a sample of exams (needs permission to view those images and to contact the reader).
4. S1 convention experiment (downloads + inference on public data).
5. S2 geometry experiment.
6. Confirmatory clinical set, if more exams can be obtained.
