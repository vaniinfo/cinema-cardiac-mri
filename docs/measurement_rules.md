# Measurement rules: published guidance mapped to our implementation

Research prototype - not clinically validated. Written 2026-11-29. This file records what the
published sources say, how our code relates to each rule, and what stays a matter of judgment.

## Sources and how they were read

| Short name | Source | Read how |
|---|---|---|
| SCMR-PP 2020 | Schulz-Menger J, et al. Standardized image interpretation and post-processing in cardiovascular magnetic resonance - 2020 update. J Cardiovasc Magn Reson 2020;22:19. PMC7066763 | Full text (Europe PMC XML) |
| SCMR-REP 2022 | Hundley WG, et al. SCMR guidelines for reporting cardiovascular magnetic resonance examinations. J Cardiovasc Magn Reson 2022;24:29. doi:10.1186/s12968-021-00827-z. PMC9052489 | Full text (Europe PMC XML) |
| AHA 2002 | Cerqueira MD, et al. Standardized myocardial segmentation and nomenclature for tomographic imaging of the heart. Circulation 2002;105:539-542. doi:10.1161/hc0402.102975 | Full text (PDF copy of the Circulation printing) |

Not read, so not relied on:
- Selvadurai BSN, et al. Definition of left ventricular segments for cardiac magnetic resonance imaging. JACC Cardiovasc Imaging 2018;11:926-928. SCMR-PP 2020 cites it next to AHA 2002 for LV segmentation. It may refine the points marked "not specified" below.
- Bernard O, et al. IEEE TMI 2018 (the ACDC dataset paper), which holds the ACDC contouring rules.
- The SCMR 2024 reporting guideline (PMC11543539) was opened; it covers congenital heart disease and was not used for these rules.

Quotes are verbatim. "Section" is the heading in the source under which the sentence appears.

Rule types: **R** = recommended convention; **A** = acceptable alternative named by the source;
**J** = the source requires or leaves image-specific or site-specific judgment.

Audit classes: **1** implemented and technically verified; **2** implemented but anatomically
unvalidated; **3** missing; **4** inconsistent with the chosen convention.

## 1. ED / ES phase selection

| Rule | Type | Our implementation | Class |
|---|---|---|---|
| "The LV end-diastolic image should be chosen as the image with the largest LV blood volume. For its identification, the full image stack should be be evaluated and one phase has to be identified as end-diastole for all the short axis locations." (SCMR-PP 2020, Left ventricular chamber assessment) | R | `measure.function_summary`: ED = frame with the largest summed LV cavity volume; one frame for all slices. Tested. | 1 |
| "The LV end-systolic image should be chosen as the image with the smallest LV blood volume ... one phase has to be identified as end-systole for all the short axis locations." (same section) | R | ES = frame with the smallest summed LV cavity volume; one frame for all slices. Tested. | 1 |
| "In addition, closure of the mitral valve or the phase immediately before opening of the aortic valve may be used for orientation." / "Deviations may occur and extra care should be taken in the setting of LV dyssynchrony." | J | Not used. No valve information is available from a short-axis stack alone. | 3 |
| "The RV end-diastolic image should be chosen as the image with the largest RV blood volume ... one phase has to be identified as end-diastole for all locations." and the same for end-systole (SCMR-PP 2020, Right ventricular chamber assessment) | R | RV ED/ES chosen separately from the RV curve; one frame for all slices. | 1 (selection logic); the RV volumes it uses are class 2 |
| "In patients with severe arrhythmias, the end-systolic volumes tend to be overestimated and ejection fraction underestimated. In case of significant artifacts this should be denoted in the report." | J | Not assessed. No rhythm information is used. | 3 |

Caveat on class 1: the selection rule is correct, but it operates on model-derived volumes. The
pilot in `public_reference_validation.md` compares the selected frames with a dataset's own.

## 2. Volume integration, SV, EF, mass

| Rule | Type | Our implementation | Class |
|---|---|---|---|
| LV mass calculation: "sum of epicardial cross-sectional areas multiplied by the sum of the slice thickness and interslice gap ... minus the total endocardial volume (sum of endocardial cross-sectional areas multiplied by the sum of the slice thickness and interslice gap), which is then multiplied by the specific density of myocardium (1.05 g/ml)." (SCMR-PP 2020, Left ventricular chamber assessment) | R | Volume = labelled voxels x pixel area x centre-to-centre slice spacing, measured from slice positions. Centre-to-centre spacing equals thickness plus gap. Tested on synthetic geometry with a gap. Mass = myocardial volume x 1.05 (`derived.lv_mass_g`). | 1 |
| RV: "Total volumes are taken as the sum of volumes from individual 2D slices, accounting for any interslice gap and slice thickness." (Right ventricular chamber assessment) | R | Same integration for the RV. | 1 |
| "LV stroke volume (LVSV): ... (LVESV subtracted from LVEDV)." "LV ejection fraction (LVEF): ... (LVSV/LVEDV)." "LV mass (LVM): defined as the LV myocardial volume multiplied by 1.05 reported in grams (g)." (SCMR-REP 2022, section II.A) | R | SV = EDV - ESV; EF = 100 x (EDV - ESV) / EDV. Tested. | 1 |
| "Calculated parameters: ... body-surface area indexed values of all except ejection fraction." (SCMR-PP 2020); "LVEDV index = LVEDV/body surface area (BSA)" (SCMR-REP 2022) | R | Not possible when height and weight are not available with the images; our code does not index volumes. | 3 |
| "Measurements ... should be reported relative to normal values for acquisition technique and field." (SCMR-REP 2022) | R | Deliberately not done. Our values are unvalidated and are not compared with normal ranges. | 3 (by project rule) |
| "If no shunts or valvular regurgitation is present, the RV and LV stroke volumes should be nearly equal ... the LV data can be used to validate RV data." (SCMR-PP 2020, RV section) | J | Not used as a check. It presupposes clinical information we do not have. | 3 |

Volume on which grid: the prediction lives on a 1 x 1 x 10 mm model grid. Each volume is measured
with the geometry of the grid its mask is on (see `methodology.md`). The guidelines do not address
this; it is our own technical requirement.

## 3. Endocardial and epicardial contours

| Rule | Type | Our implementation | Class |
|---|---|---|---|
| "Contours of endocardial and epicardial borders at end-diastole and end-systole." (SCMR-PP 2020, LV) | R | Contours are the borders of the model's LV-cavity and myocardium labels. No manual step. | 2 |
| "Epicardial borders should be drawn on the middle of the chemical shift artifact line (when present)." | R | Whatever the model learned. Not checked. | 2 |
| "Automatic contour delineation algorithms must be checked for appropriateness by the reader." (LV) and "Automatically generated contours have to be carefully reviewed." (RV) | R | **Not done.** No qualified reader has reviewed any contour. | 3 |
| RV: "Endocardial borders are contoured at end-diastole and end-systole." "The pulmonary valve may be visualized, and contours are included just up to, but not superior to this level." "An axial stack of cines covering the RV provides the best identification of the tricuspid valve plane." | R / J | RV cavity label from the model on short-axis slices only. No valve-plane information. | 2 |

## 4. Papillary muscles and trabeculations

| Rule | Type | Our implementation | Class |
|---|---|---|---|
| "Papillary muscles and trabecular tissue are myocardial tissue and thus ideally should be included with the myocardium as part of LV mass." (SCMR-PP 2020, LV) | R | Not what our models do (see next row). | n/a |
| "... they are often included in the blood pool volume in clinical practice, which is acceptable. Reference ranges that use the same approach both on the acquisition and post-processing side must be used." | A | The models' cavity label defines the cavity. Whether the models place papillary structures inside the cavity outline (the "included in blood pool" alternative) must be checked on the images; it has not been verified systematically. No post-processing changes it. | 2 |
| "However, readers may decide to exclude trabecular tissue and papillary muscles from the myocardial mass. Reference ranges that use the same approach must be used." | A | Consequence for us: LV mass excludes papillary muscle. Any later comparison with clinical values or reference ranges must use the same convention. | 2 |
| "RV trabeculae and papillary muscles are typically included in RV volumes." (RV) | R | Whatever the model labels. | 2 |

Which convention a scanning site uses is a site-specific fact. Public sources
cannot answer it.

## 5. Basal and apical slice inclusion

| Rule | Type | Our implementation | Class |
|---|---|---|---|
| "Outflow tract: The LV outflow tract is included as part of the LV blood volume. When aortic valve cusps are identified on the basal slice(s) the contour is drawn to include the outflow tract to the level of the aortic valve cusps." (SCMR-PP 2020, LV) | R, needs the reader to identify the cusps | No rule. A slice contributes wherever a model labels LV cavity. | 2 (outcome), 3 (rule) |
| "Basal descent: ... care must be taken with the one or two most basal slices by using a standardized consistent approach. A slice that contains LV blood volume at end-diastole may include only left atrium (LA) without LV blood volume at end-systole. The LA can be identified by tracking wall thickening ... and cavity ... Alternatively, the basal slice may be defined by at least 50% of the blood volume surrounded by myocardium. **Currently however, there is no expert consensus on which method to use.** Some software packages automatically adjust for systolic atrioventricular ring descent using cross-referencing from long axis locations." | **J** (the source names three approaches and states there is no consensus) | **Missing.** No "standardized consistent approach" is implemented: no wall-thickening test, no 50% rule, no long-axis cross-reference. We have the long-axis cines in the export but do not use them. | 3 |
| "Basal descent and apex: When the most basal slice contains only a small crescent of basal lateral myocardium and no discernable ventricular blood pool, an epicardial contour for the visible myocardium is included for LV mass only. Similarly, when the most apical slice contains only a circle of myocardium without cavitary blood pool, an epicardial contour without an endocardial contour should be drawn for LV mass calculations." | R | If a model labels myocardium without cavity, that myocardium is counted in mass and adds no cavity volume. This matches the rule in arithmetic only; whether the model labels such slices correctly is unknown. | 2 |
| Whole-heart coverage is assumed ("a stack of short axis slices that cover the whole left ventricle", Fig. 1 caption) | R | Every acquired slice enters the sum (verified). Whether the ventricle is completely and correctly identified is **not** verified: a missed cavity adds zero, like a correctly excluded slice. | 1 (numerical) / 2 (anatomical) |

We deliberately do not turn the basal-slice question into a fixed rule. The source says a
consistent approach is needed and that the choice among approaches is not settled.

## 6. Levels, landmarks and regional sectors

| Rule | Type | Our implementation | Class |
|---|---|---|---|
| "The heart should be divided into equal thirds perpendicular to the long axis. Anatomic landmarks should be used to select slices ..." (AHA 2002, Selection and Thickness of Cardiac Slices for Display, Recommendation) | R | `regions.assign_levels`: slices with a closed wall ring are ordered base to apex and split into three groups of near-equal count. This is thirds of the usable slices, not of the measured long axis, and no anatomic landmark is used. | **4** |
| "the basal third should be acquired and displayed from the area extending from the mitral annulus to the tips of the papillary muscles at end diastole. The mid-cavity view should be selected from the region that includes the entire length of the papillary muscles. The apical short-axis view should be selected from the area beyond the papillary muscles to just before the cavity ends." (same section; stated for echocardiography, with Figure 3 adding "All imaging modalities should use these same landmarks, when available, for slice selection.") | R, needs anatomic identification | Papillary muscles and the mitral annulus are not detected. | 3 |
| "Because of the complex mixing of myocardium and connective tissue at the base of the heart, especially the septum, only slices containing myocardium in all 360° should be selected." | R | Implemented: a slice gets a regional layout only if the wall ring is closed (at least 95% of rays) in a majority of models. | 2 |
| "the basal and mid-cavity slices should be divided into 6 segments of 60° each ... The attachment of the right ventricular wall to the left ventricle should be used to identify and separate the septum from the left ventricular anterior and inferior free walls." (AHA 2002, Nomenclature and Location) | R; **the text does not say where the 60-degree grid is anchored when the septal arc between the two attachments is not 120 degrees** | `regions.region_layout` splits the arc between the two landmarks in two and the rest of the wall in four. Sectors are then 60 degrees only if the septal arc is 120 degrees. | **4** against "60° each" |
| same | | **Added in this audit:** `regions.region_layout_equal` gives six 60-degree sectors, anchored either on the bisector of the two landmarks or on the anterior landmark. Not used for any result. Which anchor is right is left open. | 1 (geometry tested), anchoring **J** |
| "The left ventricle tapers as it approaches the true apex, and it was believed appropriate to use just 4 segments. The names for segments 13 to 16 are apical anterior, apical septal, apical inferior, and apical lateral." | R; the source gives no angular definition or landmark for the four apical segments | Four 90-degree sectors, the septal one centred on the middle of the septal arc. At the apical level the RV often touches little of the LV, so landmarks are borrowed from another slice. | 2 |
| "The apical cap represents the true muscle at the extreme tip of the ventricle where there is no longer cavity present, and this is defined as segment 17" / "The true apex ... can be evaluated from the vertical and horizontal long-axis planes" | R | Segment 17 is not assessed. Long-axis views are not used. | 3 |
| Landmark source: "Allow precise localization by using anatomic landmarks whenever possible." (AHA 2002, criteria) | R | `regions.reference_sectors` takes its landmarks from the **majority outline of three models** and from where the model's RV *cavity* label lies next to the LV wall. Agreement between models is not an anatomical reference, and RV cavity contact is a proxy for "attachment of the right ventricular wall". | **4** |
| same | | **Added in this audit:** `regions.orientation_from_landmarks` accepts landmarks marked by a person and cross-checks them against patient coordinates. This is the intended anatomical reference; the model-derived landmarks are now described only as candidates. | 1 (geometry tested) |
| Anterior versus inferior | not specified by the source beyond the names | Decided from DICOM patient coordinates (anterior-superior direction), normal situs assumed. | 2 |
| Display: "All cardiac imaging modalities should define, orient, and display the heart using the long axis of the left ventricle and selected planes oriented at 90° angles relative to the long axis." (AHA 2002, Orientation of the Heart) | R | The series is a short-axis stack by geometry. Our display is array order; its match to the standard display (AHA Figure 1) has not been confirmed. | 2 |

## 7. Wall thickness, diameters, regional function

| Rule | Type | Our implementation | Class |
|---|---|---|---|
| "For maximal LV wall thickness, the measurement should be made perpendicular to the LV wall to ensure accurate measurements. At the apex, short-axis images are oblique to the axis of the wall and will be inaccurate. In this location in particular, long-axis views should be used." (SCMR-PP 2020, LV) | R | Our thickness is radial: along rays from the cavity centroid, not perpendicular to the wall. It is reported on apical slices too. Maximal thickness is not reported. | **4** (radial, and apical short-axis values) |
| "Cavity diameter and LV wall thickness can be obtained similar to echocardiography using two CMR approaches: Basal short-axis slice: immediately basal to the tips of the papillary muscles. 3-chamber view: in the LV minor axis plane at the mitral chordae level basal to the tips of the papillary muscles." | A | Our "cavity diameters" are sums of opposite radii on any slice. They are not the diameters this rule defines. | **4** (not equivalent; must not be labelled as such) |
| "Segmental wall motion is based on segmental wall thickening during systole. Wall motion is categorized as: hyperkinetic, normokinetic, hypokinetic, akinetic, dyskinetic." (SCMR-PP 2020, LV); "Regional wall motion (recommended): should be described according to the 17-segment model ... classified qualitatively ..." and "Quantitative measurement (optional): wall thickening or strain per segment" (SCMR-REP 2022) | R (qualitative, by a reader) / optional (quantitative) | No wall-motion category is assigned. Regional ED-to-ES change is withheld ("regional correspondence not established"). | 3 (by decision) |
| "Quantitative evaluation of LV myocardial dynamics (e.g., strain ...) ... the Task Force chooses to refrain from making a dedicated statement at this time." | none | Not done. | n/a |
| "Wall thickness (recommended): should be reported as thin, hypertrophied, or normal." (SCMR-REP 2022) | R | Not done; no normal/abnormal classification. | 3 (by project rule) |

## Summary of the audit

**Class 1, implemented and technically verified:** one ED and one ES frame for all slices, chosen
by largest and smallest LV (and, separately, RV) volume; volume as area times thickness-plus-gap;
SV, EF and the 1.05 density for mass; physical units throughout; every acquired slice in the sum.
"Verified" here means the arithmetic and geometry are tested. It says nothing about the anatomy.

**Class 2, implemented but anatomically unvalidated:** all contours; the papillary convention; LV
outflow tract and basal/apical inclusion as the models happen to label them; RV contours; the
360-degree ring criterion; anterior/inferior assignment; display orientation.

**Class 3, missing:** reader check of automatic contours; any consistent basal-slice approach
(the source gives alternatives and no consensus); long-axis cross-reference; papillary and
mitral-annulus landmarks for level selection; segment 17; BSA indexing; wall-motion categories.

**Class 4, inconsistent with the chosen convention:**
1. Sectors are not 60 degrees each (AHA 2002). Equal sectors were added as an option; the anchor is unresolved.
2. Levels are thirds of usable slices, not thirds of the long axis selected by anatomic landmarks.
3. Reference landmarks come from model agreement and RV-cavity contact, not from an anatomical reference. An expert-landmark entry point was added.
4. Wall thickness is radial, not perpendicular to the wall, and is produced on apical short-axis slices where SCMR says it "will be inaccurate".
5. Our cavity diameters are not the SCMR-defined cavity diameter.

## Corrections made in this audit (new code, frozen results untouched)

- `regions.region_layout_equal`: AHA equal sectors (6 x 60 degrees, 4 x 90 degrees), with two anchors.
- `regions.orientation_from_landmarks`: orientation from landmarks supplied by a person.
- Test `test_aha_equal_sectors_and_expert_landmarks` (90 tests pass).
- No measurement was regenerated. The v4 clinician package and all earlier runs are unchanged.

## Left unresolved on purpose

- Basal slice inclusion at ED and ES (image-specific; no consensus in the source).
- Where the 60-degree sector grid is anchored, and how the four apical sectors are oriented.
- Level boundaries without papillary-muscle landmarks.
- Whether a perpendicular wall-thickness measure should replace the radial one. This would be a new measurement and is outside this milestone.
