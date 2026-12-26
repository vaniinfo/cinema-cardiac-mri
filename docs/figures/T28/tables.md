# T28 aggregate tables (2026-12-26)

Research prototype - not clinically validated. Not for diagnostic use.

**EXPLORATORY - 10 public ACDC pilot patients per family - not clinically validated.** Patients are the unit; each family = three released checkpoints (seeds). Original ACDC labels only.
Thresholds are exploratory and were not pre-registered for the locked benchmark.

## T21: EF within 5 points AND poor basal contour (min basal slice Dice < threshold)

Joint = both conditions in the same checkpoint, then 2 of 3 observed votes (primary). Separate = 2-of-3 vote on each condition, then AND (T16 rule). Denominator: all 10 patients per family; no seed was missing.

| family | ventricle | poor_local_threshold | n_patients | patients_with_missing_seed | joint_positive | joint_negative | joint_indeterminate | separate_positive | discrepant_patients |
|---|---|---|---|---|---|---|---|---|---|
| ACDC | LV | 0.60 | 10 | 0 | 1 | 9 | 0 | 1 | 0 |
| ACDC | LV | 0.70 | 10 | 0 | 1 | 9 | 0 | 1 | 0 |
| ACDC | LV | 0.80 | 10 | 0 | 2 | 8 | 0 | 2 | 0 |
| ACDC | RV | 0.60 | 10 | 0 | 0 | 10 | 0 | 0 | 0 |
| ACDC | RV | 0.70 | 10 | 0 | 0 | 10 | 0 | 0 | 0 |
| ACDC | RV | 0.80 | 10 | 0 | 1 | 9 | 0 | 1 | 0 |
| M&Ms | LV | 0.60 | 10 | 0 | 1 | 9 | 0 | 1 | 0 |
| M&Ms | LV | 0.70 | 10 | 0 | 1 | 9 | 0 | 1 | 0 |
| M&Ms | LV | 0.80 | 10 | 0 | 1 | 9 | 0 | 1 | 0 |
| M&Ms | RV | 0.60 | 10 | 0 | 3 | 7 | 0 | 3 | 0 |
| M&Ms | RV | 0.70 | 10 | 0 | 3 | 7 | 0 | 4 | 1 |
| M&Ms | RV | 0.80 | 10 | 0 | 4 | 6 | 0 | 4 | 0 |
| M&Ms-2 | LV | 0.60 | 10 | 0 | 0 | 10 | 0 | 1 | 1 |
| M&Ms-2 | LV | 0.70 | 10 | 0 | 0 | 10 | 0 | 1 | 1 |
| M&Ms-2 | LV | 0.80 | 10 | 0 | 0 | 10 | 0 | 1 | 1 |
| M&Ms-2 | RV | 0.60 | 10 | 0 | 2 | 8 | 0 | 2 | 0 |
| M&Ms-2 | RV | 0.70 | 10 | 0 | 2 | 8 | 0 | 2 | 0 |
| M&Ms-2 | RV | 0.80 | 10 | 0 | 3 | 7 | 0 | 3 | 0 |


## T22: coverage rounding on synthetic stacks (official preprocessing; axis-aligned)

`last_model_slice_constant_value`: value in the last model slice when every native slice is 100 (0 = zero-filled). Volumes are of a synthetic cylinder filling every native slice (ml).

| native_slices | native_spacing_mm | native_coverage_mm | model_slices | coverage_difference_mm | overhang_last_mm | last_model_slice_constant_value | native_mm_without_prediction | cylinder_native_ml | cylinder_model_grid_ml | cylinder_restored_ml |
|---|---|---|---|---|---|---|---|---|---|---|
| 15 | 5.00 | 75.00 | 8 | 5.00 | 5.00 | 0.00 | 0.00 | 23.70 | 22.12 | 22.12 |
| 17 | 5.00 | 85.00 | 8 | -5.00 | -5.00 | 100.00 | 5.00 | 26.86 | 25.28 | 25.28 |
| 19 | 5.00 | 95.00 | 10 | 5.00 | 5.00 | 0.00 | 0.00 | 30.02 | 28.44 | 28.44 |
| 21 | 5.00 | 105.00 | 10 | -5.00 | -5.00 | 100.00 | 5.00 | 33.18 | 31.60 | 31.60 |
| 8 | 8.00 | 64.00 | 6 | -4.00 | -4.00 | 100.00 | 8.00 | 20.22 | 18.96 | 17.70 |
| 9 | 8.00 | 72.00 | 7 | -2.00 | -2.00 | 100.00 | 0.00 | 22.75 | 22.12 | 22.75 |
| 10 | 8.00 | 80.00 | 8 | 0.00 | 0.00 | 100.00 | 0.00 | 25.28 | 25.28 | 25.28 |
| 11 | 8.00 | 88.00 | 9 | 2.00 | 2.00 | 100.00 | 0.00 | 27.81 | 28.44 | 27.81 |
| 12 | 8.00 | 96.00 | 10 | 4.00 | 4.00 | 100.00 | 0.00 | 30.34 | 31.60 | 30.34 |
| 13 | 8.00 | 104.00 | 10 | -4.00 | -4.00 | 100.00 | 8.00 | 32.86 | 31.60 | 30.34 |
| 8 | 10.00 | 80.00 | 8 | 0.00 | 0.00 | 100.00 | 0.00 | 25.28 | 25.28 | 25.28 |
| 10 | 10.00 | 100.00 | 10 | 0.00 | 0.00 | 100.00 | 0.00 | 31.60 | 31.60 | 31.60 |


Oblique grids (40 random orientations each): last model slice zero-filled vs edge-held.

| native_slices | native_spacing_mm | orientations | model_slices | last_model_slice_zero | last_model_slice_edge_held_100 | last_model_slice_other |
|---|---|---|---|---|---|---|
| 15 | 5.00 | 40 | 8 | 25 | 15 | 0 |
| 17 | 5.00 | 40 | 8 | 0 | 40 | 0 |
| 19 | 5.00 | 40 | 10 | 27 | 13 | 0 |
| 21 | 5.00 | 40 | 10 | 0 | 40 | 0 |


## T23: patient-level change from baseline (crop: worst of four 10 mm shifts; interpolation: nearest vs linear)

Per patient: mean over the three seeds of the per-checkpoint |change|; median, IQR (q1-q3) and maximum over patients. `max_single_checkpoint` is the largest single checkpoint-patient change. Run-to-run noise at the reference frames was up to 0.44 ml / 0.27 EF points (T10).

| factor | outcome | unit | family | n_patients_with_value | patients_with_missing_seed | median | q1 | q3 | max_patient | max_single_checkpoint |
|---|---|---|---|---|---|---|---|---|---|---|
| crop | lv_edv | ml | ACDC | 10 | 0 | 0.91 | 0.69 | 1.27 | 2.68 | 4.41 |
| crop | lv_edv | ml | M&Ms | 10 | 0 | 0.86 | 0.74 | 1.03 | 2.11 | 3.73 |
| crop | lv_edv | ml | M&Ms-2 | 10 | 0 | 0.84 | 0.66 | 1.03 | 2.10 | 3.18 |
| crop | lv_ef | pp | ACDC | 10 | 0 | 0.72 | 0.41 | 1.12 | 5.04 | 7.61 |
| crop | lv_ef | pp | M&Ms | 10 | 0 | 0.83 | 0.56 | 1.25 | 2.42 | 3.14 |
| crop | lv_ef | pp | M&Ms-2 | 10 | 0 | 0.95 | 0.49 | 1.20 | 3.43 | 7.34 |
| crop | lv_esv | ml | ACDC | 10 | 0 | 1.24 | 0.85 | 1.70 | 7.81 | 11.77 |
| crop | lv_esv | ml | M&Ms | 10 | 0 | 1.03 | 0.76 | 2.17 | 3.34 | 5.25 |
| crop | lv_esv | ml | M&Ms-2 | 10 | 0 | 1.21 | 0.98 | 1.71 | 8.55 | 17.28 |
| crop | rv_edv | ml | ACDC | 10 | 0 | 1.68 | 1.28 | 4.40 | 18.85 | 34.50 |
| crop | rv_edv | ml | M&Ms | 10 | 0 | 4.71 | 2.61 | 5.45 | 6.46 | 9.92 |
| crop | rv_edv | ml | M&Ms-2 | 10 | 0 | 1.37 | 1.03 | 1.77 | 9.28 | 13.10 |
| crop | rv_ef | pp | ACDC | 10 | 0 | 2.86 | 1.47 | 5.30 | 8.43 | 11.91 |
| crop | rv_ef | pp | M&Ms | 10 | 0 | 2.30 | 1.70 | 2.62 | 4.60 | 6.16 |
| crop | rv_ef | pp | M&Ms-2 | 10 | 0 | 1.38 | 1.00 | 2.83 | 8.16 | 12.81 |
| crop | rv_esv | ml | ACDC | 10 | 0 | 3.15 | 1.47 | 3.90 | 18.15 | 31.88 |
| crop | rv_esv | ml | M&Ms | 10 | 0 | 1.70 | 1.44 | 2.42 | 4.33 | 8.76 |
| crop | rv_esv | ml | M&Ms-2 | 10 | 0 | 1.64 | 1.09 | 1.89 | 8.55 | 13.50 |
| interpolation | lv_edv | ml | ACDC | 10 | 0 | 0.99 | 0.51 | 1.30 | 8.25 | 9.27 |
| interpolation | lv_edv | ml | M&Ms | 10 | 0 | 1.88 | 1.28 | 3.27 | 11.18 | 12.82 |
| interpolation | lv_edv | ml | M&Ms-2 | 10 | 0 | 1.00 | 0.56 | 1.79 | 5.06 | 5.40 |
| interpolation | lv_ef | pp | ACDC | 10 | 0 | 0.92 | 0.57 | 1.61 | 2.44 | 4.14 |
| interpolation | lv_ef | pp | M&Ms | 10 | 0 | 0.90 | 0.54 | 1.49 | 3.83 | 5.28 |
| interpolation | lv_ef | pp | M&Ms-2 | 10 | 0 | 0.72 | 0.40 | 1.37 | 4.47 | 7.72 |
| interpolation | lv_esv | ml | ACDC | 10 | 0 | 1.69 | 1.24 | 2.80 | 8.84 | 11.85 |
| interpolation | lv_esv | ml | M&Ms | 10 | 0 | 2.61 | 1.46 | 3.52 | 11.43 | 12.06 |
| interpolation | lv_esv | ml | M&Ms-2 | 10 | 0 | 1.55 | 1.00 | 2.76 | 6.44 | 10.57 |
| interpolation | rv_edv | ml | ACDC | 10 | 0 | 1.69 | 0.79 | 2.89 | 10.22 | 29.40 |
| interpolation | rv_edv | ml | M&Ms | 10 | 0 | 6.96 | 6.02 | 7.86 | 23.09 | 36.03 |
| interpolation | rv_edv | ml | M&Ms-2 | 10 | 0 | 3.39 | 0.96 | 5.25 | 10.58 | 12.94 |
| interpolation | rv_ef | pp | ACDC | 10 | 0 | 2.53 | 0.76 | 3.41 | 4.21 | 10.84 |
| interpolation | rv_ef | pp | M&Ms | 10 | 0 | 1.47 | 1.26 | 3.23 | 9.92 | 10.91 |
| interpolation | rv_ef | pp | M&Ms-2 | 10 | 0 | 1.68 | 1.03 | 2.84 | 5.65 | 7.57 |
| interpolation | rv_esv | ml | ACDC | 10 | 0 | 2.32 | 0.99 | 3.56 | 11.38 | 14.77 |
| interpolation | rv_esv | ml | M&Ms | 10 | 0 | 4.36 | 2.81 | 9.37 | 13.92 | 21.22 |
| interpolation | rv_esv | ml | M&Ms-2 | 10 | 0 | 2.72 | 1.17 | 7.21 | 11.44 | 16.47 |


Unique patients (any family) above each exploratory threshold (strictly greater), and how many of those exceed it in at least 2 of 3 seeds of one family.

| factor | outcome | unit | threshold | n_patients_expected | patients_seed_mean_gt | patients_any_seed_gt | patients_2of3_seeds_gt | patients_3of3_seeds_gt |
|---|---|---|---|---|---|---|---|---|
| crop | lv_edv | ml | 10 | 10 | 0 | 0 | 0 | 0 |
| crop | lv_edv | ml | 20 | 10 | 0 | 0 | 0 | 0 |
| crop | lv_edv | ml | 30 | 10 | 0 | 0 | 0 | 0 |
| crop | lv_ef | pp | 5 | 10 | 1 | 2 | 1 | 0 |
| crop | lv_ef | pp | 10 | 10 | 0 | 0 | 0 | 0 |
| crop | lv_esv | ml | 10 | 10 | 0 | 2 | 1 | 0 |
| crop | lv_esv | ml | 20 | 10 | 0 | 0 | 0 | 0 |
| crop | lv_esv | ml | 30 | 10 | 0 | 0 | 0 | 0 |
| crop | rv_edv | ml | 10 | 10 | 1 | 3 | 2 | 0 |
| crop | rv_edv | ml | 20 | 10 | 0 | 1 | 0 | 0 |
| crop | rv_edv | ml | 30 | 10 | 0 | 1 | 0 | 0 |
| crop | rv_ef | pp | 5 | 10 | 3 | 6 | 2 | 0 |
| crop | rv_ef | pp | 10 | 10 | 0 | 3 | 0 | 0 |
| crop | rv_esv | ml | 10 | 10 | 2 | 3 | 2 | 0 |
| crop | rv_esv | ml | 20 | 10 | 0 | 1 | 0 | 0 |
| crop | rv_esv | ml | 30 | 10 | 0 | 1 | 0 | 0 |
| interpolation | lv_edv | ml | 10 | 10 | 1 | 1 | 1 | 0 |
| interpolation | lv_edv | ml | 20 | 10 | 0 | 0 | 0 | 0 |
| interpolation | lv_edv | ml | 30 | 10 | 0 | 0 | 0 | 0 |
| interpolation | lv_ef | pp | 5 | 10 | 0 | 2 | 1 | 0 |
| interpolation | lv_ef | pp | 10 | 10 | 0 | 0 | 0 | 0 |
| interpolation | lv_esv | ml | 10 | 10 | 1 | 2 | 1 | 1 |
| interpolation | lv_esv | ml | 20 | 10 | 0 | 0 | 0 | 0 |
| interpolation | lv_esv | ml | 30 | 10 | 0 | 0 | 0 | 0 |
| interpolation | rv_edv | ml | 10 | 10 | 3 | 7 | 2 | 2 |
| interpolation | rv_edv | ml | 20 | 10 | 2 | 3 | 1 | 0 |
| interpolation | rv_edv | ml | 30 | 10 | 0 | 1 | 0 | 0 |
| interpolation | rv_ef | pp | 5 | 10 | 2 | 6 | 2 | 2 |
| interpolation | rv_ef | pp | 10 | 10 | 0 | 2 | 0 | 0 |
| interpolation | rv_esv | ml | 10 | 10 | 2 | 5 | 3 | 1 |
| interpolation | rv_esv | ml | 20 | 10 | 0 | 1 | 0 | 0 |
| interpolation | rv_esv | ml | 30 | 10 | 0 | 0 | 0 | 0 |


## T24: the ten largest volume changes and the ten largest EF changes

| measure | ef_pp | volume_ml |
|---|---|---|
| n_events | 10.00 | 10.00 |
| unique_patients | 4.00 | 3.00 |
| unique_checkpoints | 6.00 | 6.00 |
| family_ACDC | 6.00 | 5.00 |
| family_M&Ms | 2.00 | 5.00 |
| family_M&Ms-2 | 2.00 | 0.00 |
| condition_interp_nearest | 3.00 | 6.00 |
| condition_shift_x+10 | 2.00 | 1.00 |
| condition_shift_x-10 | 3.00 | 2.00 |
| condition_shift_y+10 | 1.00 | 1.00 |
| condition_shift_y-10 | 1.00 |  |
| outcome_rv_ef | 10.00 |  |
| phase_ED | 2.00 | 8.00 |
| phase_ES | 8.00 | 2.00 |
| edge_contact_condition | 0.00 | 0.00 |
| edge_contact_baseline | 0.00 | 0.00 |
| region_basal | 10.00 | 6.00 |
| region_mid | 0.00 | 1.00 |
| region_apical | 0.00 | 3.00 |
| position_basal 20 mm | 10.00 | 7.00 |
| largest_slice_change_at_end_slice | 10.00 | 10.00 |
| events_with_slices_added_or_removed | 3.00 | 6.00 |
| median_fraction_in_largest_slice | 0.89 | 0.78 |
| agreement_improves | 7.00 | 4.00 |
| agreement_worsens | 3.00 | 6.00 |
| dice_improves | 5.00 | 4.00 |
| dice_worsens | 5.00 | 6.00 |
| abs_change_min | 9.84 | 18.30 |
| abs_change_max | 12.81 | 36.03 |
| outcome_rv_edv |  | 8.00 |
| outcome_rv_esv |  | 2.00 |
| position_apical 20 mm |  | 3.00 |


## T25: Spearman rho, instability vs baseline properties (n = 10 patients per cell; descriptive)

| instability | predictor | LV ACDC | LV M&Ms | LV M&Ms-2 | RV ACDC | RV M&Ms | RV M&Ms-2 |
|---|---|---|---|---|---|---|---|
| crop_edv_abs_change | basal_min_slice_dice_min | -0.33 | 0.07 | 0.04 | 0.25 | -0.58 | -0.02 |
| crop_edv_abs_change | basal_slices_one_side_only | 0.17 | -0.19 | 0.05 | -0.53 | 0.30 | -0.22 |
| crop_edv_abs_change | between_region_cancel_ml | 0.28 | 0.13 | 0.54 | 0.50 | 0.20 | 0.10 |
| crop_edv_abs_change | dice_mean | -0.39 | 0.05 | 0.03 | 0.35 | -0.27 | 0.13 |
| crop_edv_abs_change | ed_es_cancel_ml | 0.09 | 0.07 | -0.02 | 0.30 | 0.04 | 0.04 |
| crop_edv_abs_change | slice_cancel_ml | 0.37 | 0.08 | 0.27 | 0.38 | 0.31 | 0.02 |
| crop_ef_abs_change | basal_min_slice_dice_min | -0.38 | -0.64 | -0.58 | -0.50 | -0.72 | -0.43 |
| crop_ef_abs_change | basal_slices_one_side_only | 0.41 | 0.60 | 0.73 | -0.40 | 0.50 | 0.41 |
| crop_ef_abs_change | between_region_cancel_ml | -0.38 | 0.38 | -0.01 | -0.27 | -0.13 | -0.54 |
| crop_ef_abs_change | dice_mean | -0.35 | -0.59 | -0.32 | -0.28 | -0.43 | -0.09 |
| crop_ef_abs_change | ed_es_cancel_ml | -0.02 | -0.23 | -0.43 | 0.44 | 0.33 | 0.39 |
| crop_ef_abs_change | slice_cancel_ml | -0.54 | 0.32 | -0.24 | -0.03 | -0.18 | -0.55 |
| crop_esv_abs_change | basal_min_slice_dice_min | 0.13 | -0.63 | -0.18 | -0.16 | -0.08 | -0.11 |
| crop_esv_abs_change | basal_slices_one_side_only | 0.41 | 0.63 | 0.36 | -0.40 | -0.21 | 0.14 |
| crop_esv_abs_change | between_region_cancel_ml | 0.33 | 0.58 | 0.35 | -0.20 | -0.53 | -0.30 |
| crop_esv_abs_change | dice_mean | 0.04 | -0.47 | -0.07 | 0.05 | 0.01 | 0.10 |
| crop_esv_abs_change | ed_es_cancel_ml | 0.26 | -0.10 | -0.25 | 0.15 | 0.71 | 0.37 |
| crop_esv_abs_change | slice_cancel_ml | 0.04 | 0.52 | -0.04 | 0.24 | -0.42 | -0.18 |
| interpolation_edv_abs_change | basal_min_slice_dice_min | -0.20 | 0.61 | 0.22 | -0.47 | 0.18 | 0.47 |
| interpolation_edv_abs_change | basal_slices_one_side_only | -0.06 | -0.62 | -0.33 | -0.24 | -0.15 | -0.64 |
| interpolation_edv_abs_change | between_region_cancel_ml | 0.47 | 0.11 | 0.35 | 0.60 | 0.21 | 0.36 |
| interpolation_edv_abs_change | dice_mean | -0.27 | 0.41 | 0.04 | -0.20 | 0.44 | 0.22 |
| interpolation_edv_abs_change | ed_es_cancel_ml | 0.16 | 0.13 | 0.14 | 0.43 | 0.18 | 0.10 |
| interpolation_edv_abs_change | slice_cancel_ml | 0.60 | 0.12 | 0.60 | 0.62 | 0.25 | 0.39 |
| interpolation_ef_abs_change | basal_min_slice_dice_min | -0.84 | -0.42 | -0.73 | -0.33 | 0.12 | 0.17 |
| interpolation_ef_abs_change | basal_slices_one_side_only | 0.52 | 0.38 | 0.68 | -0.40 | -0.30 | -0.21 |
| interpolation_ef_abs_change | between_region_cancel_ml | -0.12 | -0.04 | -0.19 | -0.26 | -0.71 | -0.30 |
| interpolation_ef_abs_change | dice_mean | -0.83 | -0.25 | -0.58 | -0.31 | -0.09 | -0.01 |
| interpolation_ef_abs_change | ed_es_cancel_ml | 0.28 | -0.52 | -0.31 | 0.30 | 0.75 | 0.81 |
| interpolation_ef_abs_change | slice_cancel_ml | -0.07 | -0.16 | -0.22 | -0.13 | -0.75 | -0.18 |
| interpolation_esv_abs_change | basal_min_slice_dice_min | -0.41 | 0.15 | 0.15 | -0.19 | 0.12 | 0.48 |
| interpolation_esv_abs_change | basal_slices_one_side_only | 0.41 | -0.02 | -0.17 | -0.40 | -0.30 | -0.58 |
| interpolation_esv_abs_change | between_region_cancel_ml | 0.48 | 0.30 | -0.02 | -0.28 | -0.58 | 0.05 |
| interpolation_esv_abs_change | dice_mean | -0.43 | 0.43 | 0.26 | 0.02 | 0.32 | 0.26 |
| interpolation_esv_abs_change | ed_es_cancel_ml | 0.59 | 0.13 | -0.22 | 0.13 | 0.88 | 0.45 |
| interpolation_esv_abs_change | slice_cancel_ml | 0.56 | 0.27 | 0.15 | 0.15 | -0.53 | 0.18 |


## T26: LV mass (ED myocardium x 1.05 g/ml, model grid; reference on the native grid)

| factor | outcome | unit | family | n_patients_with_value | patients_with_missing_seed | median | q1 | q3 | max_patient | max_single_checkpoint |
|---|---|---|---|---|---|---|---|---|---|---|
| crop | lv_mass | g | ACDC | 10 | 0 | 1.67 | 1.39 | 2.06 | 2.84 | 3.50 |
| crop | lv_mass | g | M&Ms | 10 | 0 | 1.78 | 1.46 | 2.39 | 3.00 | 4.33 |
| crop | lv_mass | g | M&Ms-2 | 10 | 0 | 1.21 | 1.04 | 1.68 | 8.03 | 9.32 |
| interpolation | lv_mass | g | ACDC | 10 | 0 | 2.61 | 1.43 | 3.99 | 6.26 | 7.64 |
| interpolation | lv_mass | g | M&Ms | 10 | 0 | 1.57 | 0.68 | 4.98 | 5.46 | 8.74 |
| interpolation | lv_mass | g | M&Ms-2 | 10 | 0 | 4.01 | 2.76 | 6.97 | 8.37 | 9.83 |


Mass defined in all 90 pairs for every condition.

| condition | family | n_patients | abs_err_mean | abs_err_median | signed_err_median |
|---|---|---|---|---|---|
| baseline | ACDC | 10 | 8.16 | 7.79 | 0.54 |
| baseline | M&Ms | 10 | 13.78 | 12.06 | 12.06 |
| baseline | M&Ms-2 | 10 | 8.80 | 5.69 | -2.93 |
| interp_nearest | ACDC | 10 | 9.84 | 9.55 | 0.61 |
| interp_nearest | M&Ms | 10 | 13.45 | 11.20 | 11.20 |
| interp_nearest | M&Ms-2 | 10 | 11.83 | 8.63 | -7.12 |
| shift_x+10 | ACDC | 10 | 7.57 | 6.20 | -0.39 |
| shift_x+10 | M&Ms | 10 | 13.31 | 12.15 | 12.15 |
| shift_x+10 | M&Ms-2 | 10 | 9.08 | 5.73 | -2.93 |
| shift_x-10 | ACDC | 10 | 7.91 | 7.34 | 0.24 |
| shift_x-10 | M&Ms | 10 | 14.15 | 11.68 | 11.68 |
| shift_x-10 | M&Ms-2 | 10 | 9.14 | 6.00 | -2.35 |
| shift_y+10 | ACDC | 10 | 8.43 | 7.84 | 0.81 |
| shift_y+10 | M&Ms | 10 | 13.79 | 12.62 | 12.62 |
| shift_y+10 | M&Ms-2 | 10 | 8.80 | 5.37 | -2.43 |
| shift_y-10 | ACDC | 10 | 8.27 | 7.57 | 1.12 |
| shift_y-10 | M&Ms | 10 | 13.69 | 12.30 | 12.30 |
| shift_y-10 | M&Ms-2 | 10 | 8.15 | 4.47 | -1.81 |


| quantity | n_pairs | mean_g | median_g | mean_abs_g | max_abs_g |
|---|---|---|---|---|---|
| prediction mass: scan grid (restored) - model grid (baseline, ED) | 90 | 0.05 | 0.06 | 0.46 | 1.78 |
| reference mass: model grid (nearest) - native (ED) | 90 | -0.24 | -0.00 | 0.59 | 3.44 |


## T27: repeatability (3 pilot patients x 3 checkpoints x 5 repeats per setting; prespecified)

| measure | official | deterministic |
|---|---|---|
| pairs | 9.000 | 9.000 |
| pairs_all_repeats_bit_identical | 9.000 | 9.000 |
| repeat_comparisons | 36.000 | 36.000 |
| comparisons_identical | 36.000 | 36.000 |
| comparisons_window_moved | 0.000 | 0.000 |
| max_centre_shift_mm | 0.000 | 0.000 |
| comparisons_reference_frames_differing | 0.000 | 0.000 |
| max_voxels_differing | 0.000 | 0.000 |
| min_dice_at_reference_frames | 1.000 | 1.000 |
| inferences | 45.000 | 45.000 |
| median_inference_s | 6.315 | 6.624 |
| total_inference_s | 287.610 | 298.822 |
| max_range_lv_edv_model_grid_ml | 0.000 | 0.000 |
| max_range_lv_esv_model_grid_ml | 0.000 | 0.000 |
| max_range_lv_ef_model_grid | 0.000 | 0.000 |
| max_range_rv_edv_model_grid_ml | 0.000 | 0.000 |
| max_range_rv_esv_model_grid_ml | 0.000 | 0.000 |
| max_range_rv_ef_model_grid | 0.000 | 0.000 |
| max_range_lv_mass_model_grid_g | 0.000 | 0.000 |
| pairs_rep1_identical_to_T10_baseline | 9.000 | 9.000 |
| pairs_rep1_identical_to_pilot_2026-12-25 | 9.000 | 9.000 |


| settings | pairs | pairs_identical | max_voxels_differing |
|---|---|---|---|
| deterministic rep1 vs official rep1 | 9 | 9 | 0 |

