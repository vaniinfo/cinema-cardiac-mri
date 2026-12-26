# What published rules and public expert annotations can and cannot tell us (decision report)

Research prototype - not clinically validated. Written 2026-11-29. No training. No clinical data are described here. Details of the rules are in `measurement_rules.md`.

## 1. Rules we can establish from published sources

Read in full: SCMR post-processing recommendations 2020, SCMR reporting guideline 2022, AHA
myocardial segmentation statement 2002.

Settled by the sources (no physician input needed):
- **ED and ES:** the frames with the largest and smallest blood volume, one frame for the whole stack, chosen separately for LV and RV.
- **Volumes:** sum of slice areas times (slice thickness + gap). **SV** = EDV - ESV. **EF** = SV / EDV. **Mass** = myocardial volume x 1.05 g/ml.
- **Papillary muscles and trabeculae:** ideally counted as myocardium; counting them in the blood pool "is acceptable", provided matching reference ranges are used.
- **LV outflow tract:** part of the LV blood volume, up to the aortic valve cusps.
- **Segments:** 17 segments; basal and mid slices in six, the apical slice in four; the septum identified by the attachment of the RV wall; only slices with myocardium in all 360 degrees; segment 17 from long-axis views.
- **Automatic contours** "must be checked for appropriateness by the reader".

Left to judgment by the sources themselves:
- **Basal slices.** SCMR asks for "a standardized consistent approach", names three (wall-thickening tracking, a 50% myocardium rule, long-axis cross-reference) and states: "Currently however, there is no expert consensus on which method to use."
- **Where the 60-degree sectors start** when the septum is not 120 degrees wide, and how the four apical sectors are oriented. The AHA text does not say.
- **Level boundaries**, which the AHA statement ties to anatomic landmarks (mitral annulus, papillary muscles).

## 2. Implementation issues found, and what was corrected

| Finding | Class | Action |
|---|---|---|
| Phase selection, volume integration, SV, EF, mass density, units | Implemented and technically verified | None needed |
| Contours, papillary convention, outflow tract, basal/apical inclusion, RV | Implemented but anatomically unvalidated | None possible without expert review or reference masks |
| No reader check of contours; no consistent basal-slice approach; no long-axis use; no segment 17; no BSA indexing | Missing | Left missing; the basal rule needs a decision, not code |
| Sectors were not 60 degrees each | Inconsistent with AHA 2002 | Added `region_layout_equal` (equal sectors, two possible anchors). Anchor left open. Not used for any result |
| Reference landmarks taken from the majority outline of three models | Inconsistent: model agreement is not an anatomical reference | Added `orientation_from_landmarks` so that landmarks marked by a person become the reference. Model-derived landmarks are now only candidates |
| Levels are thirds of usable slices, without anatomic landmarks | Inconsistent with AHA 2002 | Documented; unresolved |
| Wall thickness is radial, and reported on apical short-axis slices | Inconsistent with SCMR ("perpendicular to the LV wall"; apical short-axis "will be inaccurate") | Documented. A perpendicular measure would be a new measurement and is outside this milestone |
| Our "cavity diameters" are not the SCMR-defined diameter | Inconsistent | Documented; must not be labelled as cavity diameter in the SCMR sense |

No frozen result was changed. 90 tests pass.

## 3. Public reference data: what is local, and what each can support

| Dataset | Local? | Expert labels | Phases labelled | Geometry | Reference function values | Can score |
|---|---|---|---|---|---|---|
| ACDC official testing set, 10 of 50 patients (downloaded for this pilot) | Yes, `data/raw/acdc/` | RV cavity, LV myocardium, LV cavity, by "one clinical expert" (dataset website) | ED and ES only | Voxel spacing only; identity orientation, no patient coordinates | None supplied. Height, weight, group and ED/ES frame numbers are supplied; volumes must be derived from the masks | Dice, boundary error, volumes, EF at ED/ES |
| ACDC training set (100 patients) | No | same | ED/ES | same | same | Not eligible for the acdc checkpoint (training/validation data) |
| CineMA bundled samples (`third_party/CineMA/cinema/examples/data`: ACDC, M&Ms, M&Ms-2 images) | Yes | **None** (images only) | n/a | Already resampled to 1 x 1 x 10 mm | None | Nothing. Provenance of each sample (which patient, which split) is not documented upstream |
| EMIDEC (100 patients) | Yes, unextracted zip | LV cavity, myocardium, infarct, no-reflow | One static contrast image per case | Voxel spacing | Clinical text file per case | Not applicable: late-enhancement images, not cine; the cine checkpoints were not trained for them |
| M&Ms, M&Ms-2 | No | RV, MYO, LV | ED/ES | n/a | n/a | Not accessed (download requires the organisers' site; not attempted) |

What ACDC does **not** annotate, and what we therefore did not score: frames other than ED and ES;
wall thickness; RV insertion points or any landmark; segment names; levels; papillary muscles as a
separate structure. Absence of a label in an unannotated frame or structure is not a negative finding.

ACDC contouring conventions (papillary muscles, basal rules, RV outflow) are defined in the dataset
paper (Bernard et al., IEEE TMI 2018), which we could not read. They are therefore **unverified**
here. The dataset website states the acquisition: Siemens 1.5 T and 3.0 T at one hospital,
slice thickness 5 mm (sometimes 8 mm), sometimes a 5 mm gap. In the files, 9 of our 10 cases
have 10 mm slice spacing and one has 5 mm.

### Provenance of clinical data

Clinical examinations analysed locally are not assumed to belong to any public dataset; membership in a public dataset should be
checked before any claim of independence. No clinical acquisition details are given in this public document.

## 4. Training overlap for the three checkpoints

Evidence is the authors' code at the pinned commit (`c10daa1`) and the model card at the pinned
Hugging Face revision. We cannot verify that the released weights were produced by exactly this
code; that is the authors' documentation.

| Checkpoint | Fine-tuning train | Validation | Authors' test split | ACDC testing set (patient101-150) |
|---|---|---|---|---|
| `acdc_sax_0` | ACDC `training/` minus 10 (`cinema/segmentation/acdc/train.py`: 2 per pathology, `random_state=0`) | those 10 training patients | ACDC `testing/` (`cinema/data/acdc/preprocess.py`) | **Excluded from training and validation by the published split.** Same hospital and scanners as the training data |
| `mnms_sax_0` | M&Ms `Training/Labeled` | M&Ms `Validation` | M&Ms `Testing` | Not part of M&Ms: a different dataset |
| `mnms2_sax_0` | M&Ms-2 patients 1-160 | 161-200 | 201-360 | Not part of M&Ms-2: a different dataset |

- **Pretraining:** the model card says the backbone "has been pre-trained on UK Biobank data". ACDC is not mentioned as pretraining data. We have no further evidence either way.
- **Seeds:** we used seed 0 of each checkpoint, as in our other analyses.
- **"Held out" here means** excluded by the authors' split files, not merely new to our machine.
- **The bundled ACDC sample** used in Phase 1 has unknown split membership and is not used as evidence.
- **Caveat:** ACDC is a widely used benchmark. Model design choices by the authors may have been informed by its test set; we cannot assess that.

## 5. Ten-case ACDC technical pilot against expert masks

**This is a ten-case ACDC technical pilot, not a powered validation study.** It tests whether our
pipeline, as built, reproduces expert masks on eligible public data. **No checkpoint is selected or
preferred for clinical data on the basis of this result.** Run:
`runs/20261129_080830_ACDC_public_reference_pilot/` (per-case, per-slice and phase tables, manifest).

- **Cases:** the first two patients by ID in each of the five diagnosis groups of the ACDC testing set, fixed before any prediction: 101, 106 (DCM); 102, 107 (NOR); 103, 112 (MINF); 104, 105 (HCM); 109, 119 (RV).
- **Method:** our pipeline unchanged (1 x 1 x 10 mm model grid, two-pass centring that uses no reference mask, stored slice order). Predictions restored to each case's scan grid by nearest neighbour in physical coordinates. Probability restoration was not used.
- **Comparison:** on the scan grid, at the ED and ES frames named in each case's `Info.cfg`.
- **Reference volumes:** derived from the expert masks with the same integration. ACDC supplies no separate clinical measurements.
- **Failed runs:** none (30 of 30 model-case runs produced a prediction).

### Results by checkpoint (median, with range over the 10 cases)

| Measure | `acdc` (same-dataset test split) | `mnms` (other dataset) | `mnms2` (other dataset) |
|---|---|---|---|
| LV cavity Dice, ED | 0.965 (0.917-0.974) | 0.950 (0.897-0.966) | 0.960 (0.898-0.975) |
| LV cavity Dice, ES | 0.945 (0.829-0.968) | 0.924 (0.749-0.955) | 0.926 (0.763-0.966) |
| LV myocardium Dice, ED | 0.874 (0.789-0.916) | 0.833 (0.789-0.888) | 0.858 (0.786-0.901) |
| LV myocardium Dice, ES | 0.906 (0.849-0.942) | 0.868 (0.803-0.896) | 0.868 (0.848-0.915) |
| RV cavity Dice, ED | 0.956 (0.890-0.970) | 0.924 (0.758-0.956) | 0.939 (0.769-0.969) |
| RV cavity Dice, ES | 0.911 (0.785-0.951) | 0.899 (0.698-0.937) | 0.896 (0.701-0.959) |
| LV cavity mean surface distance, mm (ED and ES) | 0.29 (0.19-1.81) | 0.45 (0.25-2.71) | 0.48 (0.18-2.77) |
| LV cavity 95% Hausdorff, mm | 1.6 (1.4-10.0) | 2.3 (1.4-10.0) | 2.2 (1.6-10.7) |
| RV cavity 95% Hausdorff, mm | 2.1 (1.4-10.0) | 3.4 (1.5-12.1) | 4.1 (1.4-12.8) |
| LV EDV error, ml | -3.9 (-8.7 to +11.9) | -6.1 (-13.8 to +10.1) | +2.7 (-12.7 to +17.2) |
| LV ESV error, ml | -2.9 (-9.3 to +4.7) | -0.5 (-10.7 to +13.2) | +3.5 (-6.7 to +15.2) |
| RV EDV error, ml | -4.5 (-12.7 to +8.4) | -13.4 (-32.1 to +17.2) | -6.9 (-36.6 to +17.9) |

Hausdorff values of about 10 mm are one slice spacing: they mark a slice that one mask labels and
the other does not. With 10 mm slices, boundary error is dominated by such slices.


### Ejection fraction error (percentage points)

All errors are prediction minus the EF derived from the expert masks at the dataset's own ED and
ES frames. Each cell gives: signed median / mean absolute / median absolute (range); number of
the 10 cases with an absolute error above 5 points. Tables: `runs/20261129_082300_ACDC_pilot_ef_summary/`.

**A. Reference phases** (prediction measured at the dataset's ED and ES frames; this is the
primary contour-based comparison)

| Measure | `acdc` | `mnms` | `mnms2` |
|---|---|---|---|
| LV EF, scan grid | +0.1 / 0.9 / 0.8 (-1.7 to +1.8); 0 of 10 beyond 5 | -3.1 / 4.6 / 3.1 (-14.7 to +0.2); 3 of 10 beyond 5 | -1.4 / 4.6 / 1.9 (-15.6 to +3.6); 3 of 10 beyond 5 |
| LV EF, model grid | +0.2 / 0.8 / 0.8 (-1.3 to +2.0); 0 of 10 beyond 5 | -3.0 / 4.6 / 3.0 (-14.2 to +0.4); 3 of 10 beyond 5 | -1.2 / 4.6 / 1.7 (-15.5 to +3.7); 3 of 10 beyond 5 |
| RV EF, scan grid | +2.5 / 2.8 / 2.6 (-2.5 to +5.2); 1 of 10 beyond 5 | -1.4 / 4.1 / 3.2 (-13.6 to +4.3); 3 of 10 beyond 5 | -1.8 / 6.1 / 1.8 (-21.6 to +1.6); 3 of 10 beyond 5 |

**B. Automatically selected phases** (prediction measured at the frames our rule picks: largest
and smallest predicted LV volume; still compared with the expert-mask EF at the dataset's frames,
because no other reference exists)

| Measure | `acdc` | `mnms` | `mnms2` |
|---|---|---|---|
| LV EF, scan grid | +0.9 / 1.1 / 0.9 (-0.5 to +2.4); 0 of 10 beyond 5 | -1.9 / 3.8 / 1.9 (-12.8 to +1.4); 3 of 10 beyond 5 | -0.8 / 4.2 / 1.6 (-14.8 to +3.7); 3 of 10 beyond 5 |

RV EF at automatically selected phases was not computed in the pilot. Table B mixes two effects
(contour error and frame choice) and must not be read as the contour comparison.

Per-case values are kept in the local run outputs and are not listed in this public document; the selection rule above
lets anyone with ACDC access regenerate them.

For the two M&Ms checkpoints the mean absolute LV EF error (4.6 points) is well above the median absolute error (3.1 and
1.9), because three cases carry most of it.

### Failures (counts; not hidden in the averages)

- **LV EF error larger than 5 points:** `acdc` 0 of 10; `mnms` 3 of 10; `mnms2` 3 of 10 (the same three patients for both
  M&Ms checkpoints). In all six the model's ESV is 9 to 15 ml above the reference; ES LV Dice is 0.75-0.79.
- **RV EF error larger than 5 points:** `acdc` 1 of 10; `mnms` 3 of 10; `mnms2` 3 of 10.
- **RV EDV error beyond 30 ml:** `mnms` 1 of 10; `mnms2` 3 of 10.
- **The one 5 mm stack in the pilot:** results are in the same range as the others (LV Dice 0.94-0.95 at ED). Its predictions
  were still made on 10 mm model slices.

We do not assign causes. Possible explanations that cannot be separated here: model error; differences in how the shared
annotation SOP (ACDC, M&Ms and M&Ms-2 state the same one) was applied by different annotators and centres; and population or
scanner differences between the training data and ACDC.

### Basal and apical slices against mid slices (LV cavity, per slice)

| | `acdc` | `mnms` | `mnms2` |
|---|---|---|---|
| Mid slices where reference has LV: found by the model | 141 of 141 | 140 of 141 | 141 of 141 |
| Basal-most reference slice missed (of 20) | 0 | 0 | 1 |
| Apical-most reference slice missed (of 20) | 1 | 2 | 1 |
| Extra LV slice beyond the reference base | 2 | 4 | 3 |
| Median per-slice Dice, mid | 0.95-0.97 | 0.94-0.96 | 0.95-0.97 |
| Median per-slice Dice, basal-most | 0.94-0.96 | 0.94-0.95 | 0.93-0.96 |
| Median per-slice Dice, apical-most | 0.86-0.92 | 0.82-0.92 | 0.77-0.93 |

Ranges are ED to ES. Slice-inclusion disagreements occur at the two ends of the ventricle and
almost never in the middle, for all three checkpoints. This matches where the guidelines say
judgment is required.

### Automatic phase selection (assessed separately)

ACDC names an ED and an ES frame per case (ED is frame 1 in all ten). Our rule picks the frames of
largest and smallest predicted LV volume.

- **ES frame:** identical in 16 of 30 model-case runs, within 1 frame in 25, at most 4 frames away.
- **ED frame:** identical in 8 of 30, within 1 frame (counting around the cycle) in 22, at most 4 frames away.
- **Effect on the predicted LV EF** (auto-phase minus reference-phase prediction): median 0.7 points, 1.2 points or less in 24 of 30, largest 5.7 points (`mnms`). Errors against the expert masks are in table B above.

This compares our choice with the dataset's stated frames. We do not know how ACDC chose them.

### What the pilot supports, and its limits

- **Supported:** on these 10 eligible ACDC cases, the pipeline (preprocessing, model grid, nearest-neighbour restoration, integration) reproduces expert LV masks closely for the `acdc` checkpoint at the reference phases (LV EF within 2 points in every case). The chain of code is therefore not broken.
- **Not supported:** any statement about accuracy on clinical data, and any choice of checkpoint for another vendor's data. The `acdc` checkpoint was tested on its own dataset's test split; that is the expected best case for it and says nothing about which checkpoint suits another scanner. ACDC is one hospital on Siemens scanners with mostly 10 mm slice spacing. The `acdc` result is same-dataset performance. The two M&Ms checkpoints show that performance can fall substantially on data from another source, at least as measured against that dataset's reference masks.
- **Size:** 10 cases, 2 per diagnosis group. Ranges are descriptive. No confidence intervals or significance tests are given, and none would be meaningful.
- **Label noise:** one expert per case; no inter-observer reference.

### Corrected nine-checkpoint pilot summaries (2026-12-26, tasks T01-T04, T09)

The nine-checkpoint pilot (same ten patients, three seeds per family, original ACDC masks only) was re-scored from its saved
predictions with the corrected summary method of protocol v0.2 (draft). No model was run. Re-scoring reproduced every earlier
per-checkpoint metric for all 90 patient x checkpoint pairs (differences only at floating-point rounding). None of the 90 pairs
failed, none was missing and no outcome was undefined.

What changed: earlier, a family's error for a patient was the absolute value of the *average* of its three seeds' signed errors.
When one seed overestimates and another underestimates, those errors cancel, so that value understated how far a single checkpoint
is from the reference. The corrected value averages the three seeds' *absolute* errors. Mean over the ten patients, model grid:

| Outcome | ACDC (earlier -> corrected) | M&Ms | M&Ms-2 |
|---|---|---|---|
| LV EF, absolute error (pp) | 0.99 -> 1.01 | 4.37 -> 4.40 | 4.48 -> 4.65 |
| RV EF, absolute error (pp) | 4.60 -> 5.13 | 3.37 -> 3.54 | 6.57 -> 7.08 |
| LV EDV, absolute error (ml) | 4.03 -> 4.37 | 7.98 -> 7.98 | 5.20 -> 6.04 |
| RV EDV, absolute error (ml) | 8.11 -> 8.11 | 14.13 -> 14.43 | 16.11 -> 16.20 |
| LV mass, absolute error (g) | 7.29 -> 8.16 | 13.52 -> 13.78 | 8.20 -> 8.81 |
| RV EF, signed bias (pp) | +3.99 | -1.81 | -5.73 |
| RV EF, seed SD (median over patients, pp) | 2.82 | 1.51 | 1.15 |

- The corrected errors are larger by 0 to 0.9 units, most where seeds disagree most. The earlier value is exactly the "absolute
  error of the mean prediction", which is still reported, separately.
- The order of the three families by absolute error is the same under both methods for every absolute-error row above.
- Patient-level flag counts did not change under the new two-of-three observed-vote rule: with no missing seeds, the old and new
  rules give the same answer. The rule matters only when seeds fail or outcomes are undefined.
- "Poor local contour" is now the minimum basal per-slice Dice below 0.70 instead of HD95 >= 10 mm. Patients flagged (LV / RV):
  ACDC 1 / 4, M&Ms 3 / 7, M&Ms-2 3 / 5 (with the HD95 rule: 1 / 4, 3 / 7, 4 / 5). At the 0.60 and 0.80 sensitivity thresholds:
  LV 1-2, 3-4 and 3 patients; RV 4-5, 5-7 and 5-6 patients.
- In these ten stacks the basal and apical regions never overlapped, so the T03 correction changes no pilot value.
- Limits as above: ten previously examined patients, ACDC in-domain for the ACDC family, exploratory. Results against the refined
  RV labels are withheld.
- T12 check (2026-12-26): counting flags on the full expected patient x family x ventricle grid gives the same counts on this
  pilot (no pair failed or was missing). The fix matters only when results are absent.

### How contour quality, volume errors and seed variation relate (2026-12-26, tasks T16-T18; descriptive)

Same saved pilot scores (ten patients x nine checkpoints, original ACDC masks, no model run). A patient's value for a family is
the mean over its three seeds; flags use the two-of-three observed-vote rule. Every patient had all three seeds for every
outcome, so no result was indeterminate. Ten patients per family: the correlations below are descriptive, unstable, and can be
driven by one or two patients. No significance test was made.

**Do overlap scores track EF error? (T16).** Spearman correlation (rho; -1 to +1) across the ten patients, per family:

| Score vs absolute EF error | ACDC LV | M&Ms LV | M&Ms-2 LV | ACDC RV | M&Ms RV | M&Ms-2 RV |
|---|---|---|---|---|---|---|
| Whole-volume Dice (mean of ED, ES) | +0.08 | -0.78 | -0.90 | -0.49 | -0.73 | -0.48 |
| Minimum basal slice Dice (lower of ED, ES) | -0.05 | -0.82 | -0.96 | -0.77 | -0.63 | -0.73 |
| HD95 (larger of ED, ES) | -0.05 | +0.81 | +0.90 | +0.58 | +0.92 | +0.82 |

- Where EF errors were large (M&Ms and M&Ms-2 families, and the RV generally), worse contours went with larger EF errors. For the
  ACDC family's LV, EF errors were all small (median 0.9 points), and the contour scores showed no relation with them.
- Phase-matched pairs (ED scores with EDV error, ES scores with ESV error) varied widely in strength between families (for example
  LV Dice at ED against LV EDV error: -0.61, -0.05 and -0.36), so no general rule follows from ten patients.

**Can EF be accurate while the basal contour is poor? (T16).** Patients with EF within 5 points *and* a minimum basal slice
Dice below the cutoff (first number), out of patients with EF within 5 points (second number):

| Cutoff | ACDC LV | M&Ms LV | M&Ms-2 LV | ACDC RV | M&Ms RV | M&Ms-2 RV |
|---|---|---|---|---|---|---|
| 0.60 | 1 of 10 | 1 of 7 | 1 of 7 | 0 of 6 | 3 of 7 | 2 of 7 |
| 0.70 | 1 of 10 | 1 of 7 | 1 of 7 | 0 of 6 | 4 of 7 | 2 of 7 |
| 0.80 | 2 of 10 | 1 of 7 | 1 of 7 | 1 of 6 | 4 of 7 | 3 of 7 |

- Yes, in every family. An accurate EF does not show that the basal contour is right.
- The reverse: at 0.70, every patient whose RV EF error exceeded 5 points also had a poor basal RV contour (4, 3 and 3 patients).
  For the LV, 2 of 3 such patients in each of the M&Ms and M&Ms-2 families did.

**Do errors cancel? (T17).** Slice-level (scan grid, nearest-neighbour restoration, LV and RV cavity):
- Part of the summed absolute slice error disappears before it reaches the total volume: the median share was 13-46% across
  family, ventricle and phase. Both kinds of cancellation occur: whole regions offsetting each other (basal vs mid vs apical; mean
  0.7-3.6 ml) and slices within a region offsetting each other (mean 0.6-1.8 ml). In 3-6 of 10 patients per family and phase, the
  basal, mid and apical errors had opposite signs.
- Between ED and ES (model grid): the EDV and ESV errors had the same sign in 7-10 of 10 patients (LV) and 7-8 of 10 (RV), so they
  partly cancel in stroke volume (median 3.2-6.3 ml LV, 4.3-7.7 ml RV). Proportional errors leave EF unchanged: EF error depends
  only on the ratio of the ESV and EDV errors (checked to rounding precision for every pair). Patients whose two volumes were both
  off by 10% or more in the same proportion while EF stayed within 5 points: LV 1 / 0 / 0, RV 2 / 3 / 2 (ACDC / M&Ms / M&Ms-2).

**Is seed variation small compared with error? (T18).** Median seed SD as a share of the median absolute error, per family and
outcome: 0.18-0.79 (LV EDV, ESV, EF, mass; RV EDV, ESV, EF). For most outcomes, the spread between seeds was well below the error
against the reference. One exception: the ACDC family's LV EDV, where seed spread (median 2.3 ml) was close to its small error
(2.9 ml). Patients whose seed SD exceeded the error of the seed-averaged prediction: 0-5 of 10 per family and outcome. Patients
with larger errors tended to have larger seed spread for EF (rho +0.37 to +0.76), but not consistently for volumes (-0.14 to
+0.66).

What this supports: on these ten patients, EF accuracy alone does not establish contour accuracy, especially for the RV base, and
errors cancel both along the stack and between ED and ES. It does not show how often this happens in unseen patients; that is a
question for the locked set.

## 6. Questions public data cannot answer for a clinical examination

1. Whether any outline on that examination is correct, without a reference for that patient.
2. Which basal slices should count at ED and ES in that heart. The guideline leaves this to a consistent, image-specific approach.
3. Where the RV insertion points are, and so how its sectors should be oriented.
4. Which papillary-muscle convention the scanning site uses for its own reports and reference ranges.
5. How these checkpoints behave on another vendor's data or slice spacing in general.

## 7. What to ask a physician

Definitions and formulas are settled by the sources above and are **not** asked. Questions should cover basal inclusion at
end-diastole and, separately, at end-systole (the base descends in systole); apical inclusion; the two RV insertion points on a
midventricular slice; and the site's conventions (papillary muscles, basal inclusion). Sector, level, wall-thickness and diameter
methods that depart from published conventions (section 2) are not offered for review: a clinician's approval of a page cannot
validate a method that is known to depart from the standard.

## 8. Routes to accuracy on our own data

Several routes exist; they answer different questions and none is the only one.

| Reference | What agreement with it shows | What it does not show |
|---|---|---|
| Clinical report values (EDV, ESV, EF) for the same series | **Numerical agreement** of the final numbers | Contour accuracy. Numbers can agree while contours differ (errors can cancel), and can differ because of conventions (papillary muscles, basal slices, software) while contours are sound |
| Saved expert contours for the same series | **Contour accuracy** (overlap, boundary distance, slice inclusion), and volumes derived from them with our own integration | Whether that expert's convention is the one we want; inter-observer spread |
| Independent expert measurements or contours on a small subset | The same, where reports or saved contours do not exist; with two readers, the human spread to compare against | Performance beyond the subset |
| Public data closer to our scanner (e.g. the Philips part of M&Ms / M&Ms-2 test sets) | General behaviour of a checkpoint on that kind of data, if split eligibility holds | Anything about a specific patient of ours |

The request to the clinical team for local reference data is kept local.

## Follow-up analyses (T21-T27, 2026-12-26)

Joint versus separate vote rules, coverage rounding, patient-level geometry sensitivity, largest changes, LV mass and a
prespecified repeatability study: `docs/followup_results_T21_T27.md` (aggregate tables and figures: `docs/figures/T28/`).
