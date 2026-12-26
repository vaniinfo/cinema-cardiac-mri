"""T23-T26: follow-up of the T10 geometry pilot on SAVED outputs. No inference, no training, original ACDC labels only.

  T23  patient-level distributions of the crop (four 10 mm shifts, worst direction) and interpolation (nearest) changes
  T24  the largest checkpoint-level changes, examined in the saved model-grid predictions and the original expert masks
  T25  instability against basal disagreement, regional cancellation and ED-ES cancellation (descriptive Spearman)
  T26  the same sensitivity analysis for LV mass (ED myocardium, 1.05 g/ml, model grid), with missingness
Aggregation rules: see cinepipe.geometry_followup. Output: a NEW folder runs/<timestamp>_geometry_followup_T23_T26/; aggregate
files may be published; LOCAL_* files hold per-patient values and stay local.

  "$PY" -I scripts/geometry_followup.py --run runs/<..._geometry_pilot_T10>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import SimpleITK as sitk  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark import LV, MYO, MYO_DENSITY_G_PER_ML, RV, base_is_low_index  # noqa: E402
from cinepipe.benchmark_relations import (  # noqa: E402
    checkpoint_table, ed_es_decomposition, patient_means, regional_cancellation,
)
from cinepipe.benchmark_scoring import load_case, read_prediction  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
from cinepipe.geometry_followup import (  # noqa: E402
    FACTORS, THRESHOLDS, change_distribution, checkpoint_factor_changes, condition_changes, dominant_phase,
    instability_relations, largest_events, patient_factor_values, per_condition_distribution, per_slice_change,
    unique_patients_any_family,
)
from cinepipe.input_verification import prepare_inputs  # noqa: E402
from cinepipe.preprocess import restoration_provenance  # noqa: E402

FAMS = ["ACDC", "M&Ms", "M&Ms-2"]
PILOT_SRC = ROOT / "data/processed/acdc_pilot/source"
PILOT_ZIPS = ROOT / "data/raw/acdc/testing_selected"
CODE = ("scripts/geometry_followup.py", "src/cinepipe/geometry_followup.py", "src/cinepipe/benchmark_relations.py",
        "src/cinepipe/benchmark_scoring.py", "src/cinepipe/benchmark.py", "src/cinepipe/preprocess.py")
CAV = {"LV": (LV, "lv_cavity"), "RV": (RV, "rv_cavity")}


def grid_of(path: Path) -> Grid:
    img = sitk.ReadImage(str(path))
    return Grid(tuple(img.GetOrigin()[:3]), tuple(img.GetSpacing()[:3]),
                tuple(np.asarray(img.GetDirection()).reshape(4, 4)[:3, :3].flatten()), tuple(img.GetSize()[:3]))


def slice_position(c: dict, phase: str, label: int, native: Grid, g: Grid, k: int) -> dict:
    """Where model slice k sits relative to the reference structure at that phase (native slices it restores to)."""
    ref = c["ref"][phase]["original"] == label
    present = np.flatnonzero(ref.any(axis=(0, 1)))
    nat = [p["native_slice"] for p in restoration_provenance(native, g) if p["source_slice"] == k]
    ci = float(native.physical_to_index(g.index_to_physical([0.0, 0.0, float(k)]))[2])
    if len(present) == 0:
        return {"model_slice_native_index": ci, "reference_present_in_slice": False, "position": "no reference"}
    base_low = base_is_low_index(c["ref"]["ED"]["original"] == LV)
    base, apex = (present.min(), present.max()) if base_low else (present.max(), present.min())
    d_base = (ci - base) * (1 if base_low else -1) * native.spacing[2]          # mm towards the apex from the reference base
    d_apex = (apex - ci) * (1 if base_low else -1) * native.spacing[2]          # mm towards the base from the reference apex
    pos = ("beyond reference base" if d_base < -native.spacing[2] / 2 else "beyond reference apex" if d_apex < -native.spacing[2] / 2
           else "basal 20 mm" if d_base < 20 else "apical 20 mm" if d_apex < 20 else "mid")
    return {"model_slice_native_index": ci, "reference_present_in_slice": bool(any(ref[:, :, z].any() for z in nat)),
            "mm_from_reference_base": d_base, "position": pos}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--top-k", type=int, default=10)
    ap.add_argument("--t21", type=Path, help="T21 run folder (LOCAL_t21_patient_votes.csv) to compare instability by joint flag")
    a = ap.parse_args()
    run = a.run.resolve()
    man = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    fn = pd.read_csv(run / "function_metrics.csv")
    seg = pd.read_csv(run / "segmentation_metrics.csv")
    win = pd.read_csv(run / "window_checks.csv")
    pids = man["cases"]
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_geometry_followup_T23_T26"
    out.mkdir(parents=True)
    res: dict[str, pd.DataFrame] = {}

    # ---- T23 (and T26 rows for lv_mass) ----
    ch = condition_changes(fn)
    ch = ch[ch.condition.isin([c for f in FACTORS.values() for c in f])]
    cf = checkpoint_factor_changes(ch)
    pv = patient_factor_values(cf, pids, FAMS)
    dist = change_distribution(pv)
    res["t23_change_distribution"] = dist[dist.outcome != "lv_mass"]
    res["t23_unique_patients_any_family"] = unique_patients_any_family(pv[pv.outcome != "lv_mass"])
    res["t23_per_condition_distribution"] = per_condition_distribution(ch[ch.outcome != "lv_mass"])
    res["LOCAL_t23_checkpoint_changes"] = ch
    res["LOCAL_t23_patient_values"] = pv
    worst_dir = cf[cf.factor == "crop"].groupby(["outcome", "worst_condition"]).size().unstack(fill_value=0).reset_index()
    res["t23_crop_worst_direction_counts"] = worst_dir

    # ---- T24 ----
    input_record = prepare_inputs(pids, PILOT_ZIPS, PILOT_SRC)
    cases = {p: load_case(p, PILOT_SRC, None) for p in pids}
    ev = largest_events(ch[ch.outcome != "lv_mass"], a.top_k)
    s_nat = seg[seg.scored_against == "native_reference"]
    rows = []
    for e in ev.to_dict("records"):
        ven = e["ventricle"]
        label, st = CAV[ven]
        q = e["outcome"].split("_")[1]
        key = dict(model=e["model"], case=e["case"])
        same = ch[(ch.model == e["model"]) & (ch.case == e["case"]) & (ch.condition == e["condition"])].set_index("outcome")
        v = ven.lower()
        d_edv, d_esv = same.loc[f"{v}_edv", "change"], same.loc[f"{v}_esv", "change"]
        if q == "ef":
            phase = dominant_phase(d_edv, d_esv, same.loc[f"{v}_edv", "baseline"], same.loc[f"{v}_esv", "baseline"])
        else:
            phase = "ED" if q == "edv" else "ES"
        r = {**{k: e[k] for k in ("event_set", "model", "family", "seed", "case", "condition", "outcome", "unit", "change",
                                   "abs_err_baseline", "abs_err_condition", "agreement_with_reference")},
             "edv_change_ml": d_edv, "esv_change_ml": d_esv, "phase_examined": phase}
        if phase in ("ED", "ES"):
            w = win[(win.model == e["model"]) & (win.case == e["case"]) & (win.phase == phase)].set_index("condition")
            r["edge_contact_condition"] = bool(w.loc[e["condition"], "prediction_touches_window_edge"])
            r["edge_contact_baseline"] = bool(w.loc["baseline", "prediction_touches_window_edge"])
            r[f"{st}_ref_fraction_outside_window"] = float(w.loc[e["condition"], f"{st}_ref_fraction_outside_window"])
            sg = s_nat[(s_nat.model == e["model"]) & (s_nat.case == e["case"]) & (s_nat.structure == st) & (s_nat.phase == phase)]
            sg = sg.set_index("condition")
            for reg in ("basal", "mid", "apical"):
                r[f"{reg}_volume_change_ml"] = float(sg.loc[e["condition"], f"cancel_{reg}_ml"] - sg.loc["baseline", f"cancel_{reg}_ml"])
            r["region_largest_change"] = max(("basal", "mid", "apical"), key=lambda x: abs(r[f"{x}_volume_change_ml"]))
            r["dice_baseline"], r["dice_condition"] = float(sg.loc["baseline", "dice"]), float(sg.loc[e["condition"], "dice"])
            r["dice_change"] = r["dice_condition"] - r["dice_baseline"]
            # saved predictions, model grid
            pb = run / "predictions_model_space" / "baseline" / e["model"] / f"{e['case']}.nii.gz"
            pc = run / "predictions_model_space" / e["condition"] / e["model"] / f"{e['case']}.nii.gz"
            lb, _ = read_prediction(pb)
            lc, _ = read_prediction(pc)
            gc = grid_of(pc)
            c = cases[e["case"]]
            t = c["ref"][phase]["t"]
            ps = per_slice_change(lb[..., t], lc[..., t], label, gc.voxel_volume_ml())
            r.update(ps)
            r.update(slice_position(c, phase, label, c["native"], gc, ps["slice_largest_change"]))
        rows.append(r)
    evt = pd.DataFrame(rows)
    res["LOCAL_t24_largest_events"] = evt
    summ = []
    for es, g in evt.groupby("event_set"):
        summ.append({"event_set": es, "n_events": len(g), "unique_patients": g.case.nunique(),
                     "unique_checkpoints": g.model.nunique(),
                     **{f"family_{f}": int((g.family == f).sum()) for f in FAMS},
                     **{f"condition_{c}": int((g.condition == c).sum()) for c in sorted(g.condition.unique())},
                     **{f"outcome_{o}": int((g.outcome == o).sum()) for o in sorted(g.outcome.unique())},
                     "phase_ED": int((g.phase_examined == "ED").sum()), "phase_ES": int((g.phase_examined == "ES").sum()),
                     "edge_contact_condition": int(g.edge_contact_condition.sum()),
                     "edge_contact_baseline": int(g.edge_contact_baseline.sum()),
                     **{f"region_{x}": int((g.region_largest_change == x).sum()) for x in ("basal", "mid", "apical")},
                     **{f"position_{x}": int((g.position == x).sum()) for x in sorted(g.position.dropna().unique())},
                     "largest_slice_change_at_end_slice": int(g.largest_change_at_end_slice.sum()),
                     "events_with_slices_added_or_removed": int((g.slices_added_or_removed > 0).sum()),
                     "median_fraction_in_largest_slice": g.fraction_of_abs_change_in_largest_slice.median(),
                     "agreement_improves": int((g.agreement_with_reference == "improves").sum()),
                     "agreement_worsens": int((g.agreement_with_reference == "worsens").sum()),
                     "dice_improves": int((g.dice_change > 0).sum()), "dice_worsens": int((g.dice_change < 0).sum()),
                     "abs_change_min": g.change.abs().min(), "abs_change_max": g.change.abs().max()})
    res["t24_event_summary"] = pd.DataFrame(summ)

    # ---- T25 ----
    fb = fn[(fn.condition == "baseline") & (fn.scored_against == "native_reference")]
    sb = s_nat[s_nat.condition == "baseline"]
    ct = checkpoint_table(fb, sb)
    pred = patient_means(ct, ["basal_min_slice_dice_min", "dice_mean"])
    one_side = sb[sb.structure.isin(["lv_cavity", "rv_cavity"])].assign(
        ventricle=lambda d: d.structure.map({"lv_cavity": "LV", "rv_cavity": "RV"}),
        basal_slices_one_side_only=lambda d: d.basal_n_pred_only + d.basal_n_ref_only)
    one_side = one_side.groupby(["family", "ventricle", "case", "seed"]).basal_slices_one_side_only.sum().groupby(
        ["family", "ventricle", "case"]).mean().reset_index()
    rc = regional_cancellation(sb)
    rc["ventricle"] = rc.structure.map({"lv_cavity": "LV", "rv_cavity": "RV"})
    rcp = rc.groupby(["family", "ventricle", "case", "seed"])[["slice_cancel_ml", "between_region_cancel_ml"]].mean().groupby(
        ["family", "ventricle", "case"]).mean().reset_index()
    dec = ed_es_decomposition(ct).groupby(["family", "ventricle", "case"]).ed_es_cancel_ml.mean().reset_index()
    predictors = pred.drop(columns="n_seeds").merge(one_side, on=["family", "ventricle", "case"], how="outer").merge(
        rcp, on=["family", "ventricle", "case"], how="outer").merge(dec, on=["family", "ventricle", "case"], how="outer")
    inst = pv[pv.outcome != "lv_mass"].assign(q=lambda d: d.outcome.str.split("_").str[1])
    inst = inst.pivot_table(index=["family", "ventricle", "case"], columns=["factor", "q"], values="seed_mean_abs_change")
    inst.columns = [f"{f}_{q}_abs_change" for f, q in inst.columns]
    inst = inst.reset_index()
    icols = [c for c in inst.columns if c.endswith("_abs_change")]
    pcols = ["basal_min_slice_dice_min", "basal_slices_one_side_only", "slice_cancel_ml", "between_region_cancel_ml",
             "ed_es_cancel_ml", "dice_mean"]
    res["t25_instability_relations"] = instability_relations(inst, predictors, icols, pcols)
    res["LOCAL_t25_patient_table"] = inst.merge(predictors, on=["family", "ventricle", "case"], how="outer")

    if a.t21:
        v21 = pd.read_csv(a.t21.resolve() / "LOCAL_t21_patient_votes.csv")
        v21 = v21[v21.poor_local_threshold == 0.7][["family", "ventricle", "case", "joint"]]
        m21 = inst.merge(v21, on=["family", "ventricle", "case"], how="right")
        res["t25_instability_by_t21_joint_flag"] = m21.groupby(["family", "ventricle", "joint"]).agg(
            n_patients=("case", "size"), crop_ef_median=("crop_ef_abs_change", "median"),
            crop_ef_max=("crop_ef_abs_change", "max"), interpolation_ef_median=("interpolation_ef_abs_change", "median"),
            crop_edv_median=("crop_edv_abs_change", "median")).reset_index()
        res["LOCAL_t25_instability_by_t21_joint_flag"] = res["t25_instability_by_t21_joint_flag"].copy()
        small = res["t25_instability_by_t21_joint_flag"].n_patients < 3       # groups of 1-2 patients would expose individuals
        vc = [c for c in res["t25_instability_by_t21_joint_flag"].columns if c.endswith(("_median", "_max"))]
        res["t25_instability_by_t21_joint_flag"].loc[small, vc] = np.nan
        res["t25_instability_by_t21_joint_flag"]["note"] = np.where(small, "suppressed: fewer than 3 patients", "")

    # ---- T26: LV mass ----
    res["t26_lv_mass_change_distribution"] = dist[dist.outcome == "lv_mass"]
    fm = fn[fn.scored_against == "native_reference"].copy()
    fm["mass_defined"] = fm.lv_mass_model_grid_g.notna() & fm.lv_mass_ref_g.notna()
    fm["abs_err_mass_g"] = (fm.lv_mass_model_grid_g - fm.lv_mass_ref_g).abs()
    fm["signed_err_mass_g"] = fm.lv_mass_model_grid_g - fm.lv_mass_ref_g
    miss = fm.groupby("condition").agg(pairs_observed=("case", "size"), mass_defined=("mass_defined", "sum")).reset_index()
    miss["pairs_expected"] = miss.condition.map(lambda c: len(pids) * len(man["checkpoints"]) if c in
                                                ["baseline", *[x for f in FACTORS.values() for x in f]] else np.nan)
    res["t26_lv_mass_missingness"] = miss
    pp = fm[fm.condition.isin(["baseline", *[x for f in FACTORS.values() for x in f]])].groupby(["condition", "family", "case"])[
        ["abs_err_mass_g", "signed_err_mass_g"]].mean().reset_index()
    res["t26_lv_mass_error_vs_reference"] = pp.groupby(["condition", "family"]).agg(
        n_patients=("case", "size"), abs_err_mean=("abs_err_mass_g", "mean"), abs_err_median=("abs_err_mass_g", "median"),
        signed_err_median=("signed_err_mass_g", "median")).reset_index()
    myo = sb[(sb.structure == "lv_myocardium") & (sb.phase == "ED")]
    d = (myo.vol_pred_native_ml - myo.vol_pred_model_grid_ml) * MYO_DENSITY_G_PER_ML
    rg = pd.read_csv(run / "reference_on_model_grid.csv")
    dr = rg["lv_myocardium_ED_diff_ml"] * MYO_DENSITY_G_PER_ML
    res["t26_lv_mass_grid_effects"] = pd.DataFrame([
        {"quantity": "prediction mass: scan grid (restored) - model grid (baseline, ED)", "n_pairs": int(d.notna().sum()),
         "mean_g": d.mean(), "median_g": d.median(), "mean_abs_g": d.abs().mean(), "max_abs_g": d.abs().max()},
        {"quantity": "reference mass: model grid (nearest) - native (ED)", "n_pairs": int(dr.notna().sum()),
         "mean_g": dr.mean(), "median_g": dr.median(), "mean_abs_g": dr.abs().mean(), "max_abs_g": dr.abs().max()}])
    five = set(man.get("five_mm_cases", []))
    if five:
        f5 = fn[fn.case.isin(five) & (fn.scored_against.isin(["common_5mm_masks", "native_reference"]))]
        b5 = f5[f5.condition == "baseline"].set_index("model").lv_mass_model_grid_g
        c5 = f5[f5.condition.isin(["subsample_even", "subsample_odd", "interp_5to8_sim"]) & (f5.scored_against == "common_5mm_masks")]
        c5 = c5.assign(mass_change_g=c5.lv_mass_model_grid_g.values - b5.reindex(c5.model).values)
        res["LOCAL_t26_five_mm_mass"] = c5[["model", "family", "seed", "case", "condition", "lv_mass_model_grid_g", "lv_mass_ref_g",
                                            "mass_change_g"]]
        res["t26_five_mm_mass_case_study_ranges"] = c5.groupby(["condition", "family"]).mass_change_g.agg(
            ["size", "min", "max"]).reset_index().rename(columns={"size": "n_checkpoints"})
        sub_ref = fn[fn.case.isin(five) & (fn.scored_against == "input_stack_reference")].groupby("condition").lv_mass_ref_g.first()
        nat_ref = f5[f5.condition == "baseline"].lv_mass_ref_g.iloc[0]
        res["t26_five_mm_reference_mass_change_pct"] = pd.DataFrame(
            [{"condition": k, "reference_mass_change_pct": 100 * (v - nat_ref) / nat_ref} for k, v in sub_ref.items()])

    for k, df in res.items():
        df.round(4).to_csv(out / f"{k}.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "tasks": ["T23", "T24", "T25", "T26"],
        "command": "python scripts/geometry_followup.py " + " ".join(sys.argv[1:]), "inference": "none (saved T10 outputs)",
        "training": "none", "source_run": run.relative_to(ROOT).as_posix(),
        "t21_run": a.t21.resolve().relative_to(ROOT).as_posix() if a.t21 else None, "reference": "original ACDC labels only",
        "input_verification": input_record, "cases": pids, "checkpoints": man["checkpoints"] if isinstance(man["checkpoints"], list)
        else list(man["checkpoints"]), "factors": FACTORS, "thresholds_exploratory": THRESHOLDS, "top_k_events": a.top_k,
        "aggregation": "crop: worst of four directions per checkpoint; seeds: mean of |change| (primary), recurrence = seeds "
                       "above threshold (2 of 3 observed); exceeding = strictly greater; patient counted once",
        "lv_mass": {"phase": "ED reference frame", "density_g_per_ml": MYO_DENSITY_G_PER_ML, "grid": "model grid (prediction); "
                    "native (reference)", "label": int(MYO)},
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE},
        "publication": "aggregate files only; LOCAL_* files hold per-patient values and stay local"}, indent=1, default=str),
        encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
