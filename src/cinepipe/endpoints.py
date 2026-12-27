"""T52: the single endpoint hierarchy for the held-out benchmark (draft; set by the research lead's decision of 2026-12-27).

The protocol (section 4), the statistical analysis plan (`docs/statistical_analysis_plan.md`) and the manuscript structure
all refer to these names. `tests/test_t52_t54.py` checks that each document lists every primary and key secondary endpoint.

All endpoints are per checkpoint family. The family value per patient is the mean over its three seeds (T01). Errors are on
the model grid, at the dataset ED/ES frames, against the original ACDC labels unless stated otherwise. Dice is whole-volume
Dice on the scan grid after restoration.
"""

from __future__ import annotations

TIERS = ("primary", "key_secondary", "secondary", "conditional_secondary", "exploratory")

# name -> (tier, outcome column or description, per-patient family aggregation, summary across patients)
ENDPOINTS: dict[str, dict] = {
    # primary
    "rv_ef_mae": {"tier": "primary", "column": "abs_rv_ef_error", "patient": "mean over seeds of |RV EF error|",
                  "summary": "mean over patients (MAE), percentage points"},
    "rv_dice_ed": {"tier": "primary", "column": "dice_rv_cavity_ED", "patient": "mean over seeds",
                   "summary": "mean over patients"},
    "rv_dice_es": {"tier": "primary", "column": "dice_rv_cavity_ES", "patient": "mean over seeds",
                   "summary": "mean over patients"},
    # key secondary
    "lv_ef_mae": {"tier": "key_secondary", "column": "abs_lv_ef_error", "patient": "mean over seeds of |LV EF error|",
                  "summary": "mean over patients (MAE), percentage points"},
    "lv_dice_ed": {"tier": "key_secondary", "column": "dice_lv_cavity_ED", "patient": "mean over seeds",
                   "summary": "mean over patients"},
    "lv_dice_es": {"tier": "key_secondary", "column": "dice_lv_cavity_ES", "patient": "mean over seeds",
                   "summary": "mean over patients"},
    "myo_dice_ed": {"tier": "key_secondary", "column": "dice_lv_myocardium_ED", "patient": "mean over seeds",
                    "summary": "mean over patients"},
    "myo_dice_es": {"tier": "key_secondary", "column": "dice_lv_myocardium_ES", "patient": "mean over seeds",
                    "summary": "mean over patients"},
    # secondary
    "volumes": {"tier": "secondary", "column": "LV/RV EDV and ESV errors (signed and absolute), ml",
                "patient": "mean over seeds", "summary": "mean over patients"},
    "lv_mass": {"tier": "secondary", "column": "LV mass error, g (1.05 g/ml)", "patient": "mean over seeds",
                "summary": "mean over patients"},
    "basal_disagreement": {"tier": "secondary", "column": "minimum basal per-slice Dice; basal signed volume error",
                           "patient": "mean over seeds", "summary": "mean over patients"},
    "joint_flags": {"tier": "secondary", "column": "composite flags by the joint two-of-three rule",
                    "patient": "two of three observed seed votes", "summary": "counts with indeterminate"},
    "error_cancellation": {"tier": "secondary", "column": "slice, regional, ED-ES and cross-seed cancellation",
                           "patient": "per section 6", "summary": "median, IQR"},
    # conditional secondary
    "rv_reference_sensitivity": {"tier": "conditional_secondary",
                                 "column": "change in RV errors and family ranking, original vs refined RV labels",
                                 "patient": "mean over seeds", "summary": "paired change; one complete cohort",
                                 "condition": "only if usage and publication permission is granted "
                                              "(D-refined-labels-permission); otherwise omitted and stated"},
    # exploratory
    "preprocessing_sensitivity": {"tier": "exploratory", "column": "crop / interpolation / resampling changes",
                                  "patient": "mean over seeds of |change|", "summary": "median, IQR, maximum",
                                  "condition": "only if separately approved; needs new inference"},
    "instability_qc": {"tier": "exploratory", "column": "frozen instability scores vs |EF error|",
                       "patient": "held-out-seed setting primary", "summary": "Spearman rho per fold",
                       "condition": "only if separately approved (D-instability-locked); needs new inference"},
}


def by_tier(tier: str) -> list[str]:
    if tier not in TIERS:
        raise ValueError(f"unknown tier {tier}")
    return [k for k, v in ENDPOINTS.items() if v["tier"] == tier]
