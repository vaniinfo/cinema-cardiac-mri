# Methodology (research prototype - not clinically validated)

## DICOM to native 4D volume (`cinepipe.convert`)

- Frames of one series are split into stacks by matrix, pixel spacing, orientation and image
  type; slices are ordered by position along the slice normal (row x column direction) and
  phases by `TriggerTime`. Filenames are never used. Stacks with missing slices, unequal
  phases, duplicates or inconsistent spacing are refused.
- Array convention `arr[x, y, z, t]`: x = DICOM column index, y = DICOM row index (same as
  upstream CineMA / ukbb_cardiac), z ascending along the normal. Geometry is kept in DICOM
  patient coordinates (LPS, mm): origin = `ImagePositionPatient` of the first slice, in-plane
  spacing from `PixelSpacing`, slice spacing measured from slice positions (not from the
  `SpacingBetweenSlices` header, which is only cross-checked).
- Slices of a breath-held cine stack are acquired separately. Phase index *p* of every slice
  is treated as the same point in the cardiac cycle; trigger times are averaged over slices
  for the time axis. The spread between slices is recorded in the manifest.

## Model preprocessing and inverse (`cinepipe.preprocess`)

- Native volume -> model grid in one linear resampling: 1 x 1 x 10 mm, 192 x 192 window.
  Then per frame: clip to the 0.95/99.5 percentiles, normalise, uint8 (upstream dataset
  preprocessing); then min-max scaling and zero-padding to 16 slices (upstream inference).
- Window centre: pass 1 uses the field-of-view centre; pass 2 re-centres on the centroid of
  the LV + myocardium found in pass 1 (upstream centres on ground-truth LV, which we lack).
- Slice order given to the model is base -> apex, as in the upstream ACDC sample. Base/apex is
  decided from an anatomical prior on the long-axis direction (normal situs assumed).
- Inverse (`labels_model_to_native`): discrete labels are restored to the scan grid by nearest
  neighbour in physical coordinates. The source model slice is chosen once per scan slice
  (nearest slice centre along the normal, round half up) and in-plane indices are mapped once,
  so a slice is never a voxel-wise mixture of two model slices. `restoration_provenance`
  lists, per scan slice, the source slice and the distance between them.
- Loss: with a 10 mm model grid and thinner scan slices every scan slice carries an outline
  predicted up to 5 mm away, and some scan slices are copies of a neighbour (for example, with
  8 mm slices the offsets cycle through 1/3/5 mm and some slices are copies). Class probabilities are not cached,
  so labels cannot be interpolated. Scan-grid masks are a display approximation only.
- The model slab is rounded to whole 10 mm slices and can extend beyond the scanned stack at
  the high-index end (by a few millimetres); values there are extrapolated by the resampler.
- Measurements must use the geometry of the grid the mask lives on. Volumes and areas of the
  prediction are measured on the model grid (1 x 1 x 10 mm); restored scan-grid masks can give
  systematically different volumes from the prediction grid, so they are never used for measurement.
- Both grids are stored in `summary.json`. `scripts/check_spatial_mapping.py` verifies source
  geometry against DICOM, the recorded transforms, the restoration and the alignment.

## Baseline and status of the placement methods (decided 2026-11-29)

- **Provisional computational baseline: the model-grid prediction** (1 x 1 x 10 mm), measured
  with the model grid's geometry and shown on the model-input images. Those images are
  resampled from the scan (each model slice is a weighted blend of two scan slices; the last
  slice can extend beyond the scanned stack) and must always be labelled as resampled.
  Original scan slices are shown separately for anatomical review.
- Nearest-neighbour restoration and probability restoration to the scan grid are kept as
  comparisons. Neither is claimed to be more accurate than the other.
- Probability restoration is an unsuccessful improvement experiment, not the default. Labels on
  scan slices midway between two model slices are tie-sensitive/unstable; "random" is not used,
  because the same inputs give the same labels.
- Whole-ventricle volumes always sum every slice of the grid being measured. Slices excluded
  from regional analysis are not removed from volumes; `scripts/clinician_package.py` verifies
  this and writes a slice-accounting table for all source slices.
- Region method, known weaknesses: at the apical level the septal region is anchored on the
  small RV-LV contact; region borders are set per phase and can differ between ED and ES.

## Regional correspondence and the proposed reference sectors (decided 2026-11-29)

- Regional ED-to-ES change values (wall thickening, regional cavity-radius change, change in
  septal-axis diameter) are withheld: "Not reported: regional correspondence not established."
  The sectors described under "Regional description" below are derived per model and per phase,
  so the same sector name at ED and ES did not denote the same wall section. Per-phase wall
  thickness may be shown, in separate ED and ES tables, never as the same region.
- Proposed replacement (`reference_sectors`, `apply_reference_sectors`): one reference per
  slice, used for all models and both phases. Source = majority outline of the models at the
  reference end-diastolic frame, on one reference grid (other models' outlines are placed on it
  by nearest neighbour in physical coordinates). Landmarks = RV insertion points of that
  outline; anterior/inferior from DICOM patient coordinates; sectors stored as absolute in-plane
  angles and applied as rays from each outline's own cavity centroid. Slices without landmarks
  borrow the nearest slice's angles (flagged). The record keeps landmarks (grid index and LPS),
  source phase and coordinate convention.
- This yields consistent geometric sectors only. It does not track tissue and does not
  establish strain. Names are provisional until a clinician confirms them, and no
  regional-change result is computed from it before that review.
- A region's position on screen neither confirms nor refutes its label; orientation is judged
  from patient coordinates and anatomy.
- Coverage: "every acquired slice is in the numerical sum" (verified by
  `clinician_package.py`) is a different statement from "the ventricular anatomy is completely
  and correctly identified" (not verified). A missed cavity contributes zero just as a correctly
  excluded slice does. Coverage review pages must run to the end of the stack, including slices
  no model labelled (`basal_coverage_slices`).

## Probability restoration (v2; `segment_cine(return_probabilities=True)`, `probabilities_model_to_native`)

- Output activation: softmax over the class axis of the logits (as in upstream training and
  evaluation). All four class maps, background included, are cached on the model grid.
- Restoration: each class map is resampled to the scan grid with trilinear interpolation in
  physical coordinates; points outside the model grid are set to background = 1; the result is
  checked (values in [0, 1], classes sum to 1) and labels are assigned by argmax on the scan grid.
- This yields interpolated predictions from a 10 mm model grid, not anatomy at the scan's slice
  resolution. Because the probabilities are mostly 0 or 1, the nearer model slice wins almost
  everywhere (result close to nearest neighbour), and on scan slices exactly midway between two
  model slices the labels are unstable and thin structures can break up. Midway slices are
  flagged and excluded from regional analysis.
- Model-grid masks remain the direct prediction; measurements are reported on both grids.

## Regional description (`cinepipe.regions`, `scripts/review_case.py`)

- Radial profile: 360 rays from the LV cavity centroid, 0.25 mm steps, physical units. Cavity
  radius = distance to the cavity border; wall thickness = run of myocardium directly after the
  cavity. Regional value = mean over the region's rays if >= 80% are measurable, else missing.
- RV insertion points: ends of the longest arc of wall with RV cavity within 4 mm outside it
  (gaps <= 12 degrees closed; arc 40-200 degrees).
- Orientation: the two insertion points are converted to DICOM patient coordinates; the anterior
  one is further along the anterior-superior direction. Accepted only with >= 8 mm separation
  along that direction and the RV on the patient's right-anterior side of the LV (normal situs
  assumed). Otherwise neutral labels. Screen position is never used.
- Levels first: slices with a closed wall ring (>= 95% of rays, majority of models, reference
  ED), ordered base to apex, split by position into thirds. Six regions at basal/mid level
  (septum between the insertion points in two parts, free wall in four), four 90-degree regions
  at apical level centred on the mid-septum. Open-ring basal slices, the apex and midway slices
  get no regional layout. Segment 17 is not assessed.
- Reported quantities and wording: LV cavity area reduction (slice level, not EF); wall
  thickening = 100 x (ES - ED) / ED; regional cavity-radius reduction = 100 x (ED - ES) / ED,
  radii relative to the cavity centre of each phase (no tissue tracking, not strain);
  myocardial-area change as a QC observation only. No normal ranges or thresholds.
- Papillary muscles/trabeculations: no post-processing; the model's cavity label defines the
  cavity, and they are excluded from wall measurements.

## Volumes and EF (`cinepipe.measure`)

- Slice summation on the native grid: volume = number of labelled voxels x pixel area x
  centre-to-centre slice spacing. Inter-slice gaps are thereby attributed to adjacent slices.
- No basal-slice rule (e.g. partial-volume weighting or valve-plane tracking from long-axis
  views) and no apical extrapolation is applied. Papillary muscles/trabeculae are whatever the
  model labels them (the training datasets include them in the cavity).
- ED = phase with maximal, ES = phase with minimal cavity volume, chosen separately for LV and
  RV; RV values at the LV-defined phases are reported too.
- SV = EDV - ESV; EF = 100 x (EDV - ESV) / EDV. This segmentation-derived EF is independent of
  CineMA's direct EF regression model, which is not used.
- Flags (not corrected): label on the first/last slice of the stack, unlabelled slice inside
  the labelled range, number of labelled slices changing across phases, discontinuous volume
  curve, LV cavity not enclosed by myocardium.
- Volumes are not indexed to body surface area (height/weight absent from the export).

## Exploratory derived measurements (`cinepipe.derived`, `scripts/export_measurements_xlsx.py`)

Calculated from the existing label maps; tested on synthetic geometry only; not compared with
any reference.

- LV mass = myocardial volume x 1.05 g/ml, at ED and at ES (the two should agree; a large
  difference indicates contour or coverage problems).
- Cardiac output = LV SV x heart rate from the DICOM header / 1000.
- Peak ejection / filling rate = extreme values of dV/dt (central differences, non-cyclic) of
  the LV volume curve. Depends on the phases between ED and ES, which the checkpoints were
  probably not trained on.
- LV diameter = equivalent-circle diameter of the largest cavity slice; length = labelled
  slices x slice spacing; sphericity = volume / volume of a sphere of that length.
- Wall thickness: rays from the LV cavity centroid; thickness = run of myocardium directly
  after the cavity; mean per 60-degree sector if >= 80% of rays are valid. Sector 0 starts at
  the direction to the RV cavity centroid and turns towards the anterior wall (LPS prior
  anterior + superior, normal situs assumed). This approximates, but is not, the AHA
  segmentation (no RV insertion points, no basal/mid/apical grouping). Thickening =
  100 x (ES - ED) / ED at the same slice position (through-plane motion ignored).
- Native slices that received the same model slice (10 mm grid -> thinner native slices) are
  marked as copies; they are not independent measurements.

### Regional map (`scripts/regional_map.py`, `aha16_wall_thickening`)

- Input: label maps on the model grid (1 x 1 x 10 mm), i.e. the slices the model segmented,
  to avoid native slices that are copies of each other.
- Usable slices: closed myocardial ring (>= 95% of rays valid) at both ED and ES; ordered
  base -> apex and split into three near-equal groups (basal, mid, apical).
- 16 segments (AHA 17 without the apical cap): six 60-degree arcs at basal and mid level,
  four 90-degree arcs at apical level; mid-septum = direction to the RV cavity centroid.
  Segment value = mean ray thickness over its arc in all slices of its level.
- Display: bullseye with anterior at top and septal at left by convention; the naming itself
  rests on the unverified orientation prior.

## Video

- Left: original slices; right: same slices with overlay (RV blue, myocardium yellow, LV
  green), tiles in native slice order. Frame rate from the median trigger-time interval
  (`overlay_realtime.mp4`); `overlay_quarter_speed.mp4` is slowed 4x for review.
- Display orientation is array order; anatomical left/right labelling is not verified.
- Segmentation and EF do not establish regional wall-motion abnormality.
