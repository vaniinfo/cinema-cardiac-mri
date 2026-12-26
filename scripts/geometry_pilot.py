"""T10: limited public geometry pilot (protocol v0.3 section 9). Inference only with the nine released checkpoints; no training.

Ten public ACDC pilot patients, original labels only (the refined labels are not read). One factor changes at a time against
the official baseline (two-pass procedure of scripts/public_benchmark.py):
  baseline         official preprocessing (linear resampling to 1 x 1 x 10 mm, two-pass window centring)
  interp_nearest   nearest-neighbour instead of linear image resampling (both passes)
  shift_x+10 / shift_x-10 / shift_y+10 / shift_y-10   pass-2 window centre moved 10 mm along one in-plane grid axis
  5 mm stack only (case study):
  subsample_even / subsample_odd   every second slice (5 -> 10 mm, no interpolation); scored against the subsampled reference
                                   AND against the common original 5 mm masks
  interp_5to8_sim  images linearly interpolated to 8 mm, then official processing; SIMULATION; scored on the native 5 mm masks
Label-only: phantoms with known volume (5 / 8 / 10 mm, subsampling, model grid, restoration); reference masks on the model grid.
The baseline is compared with the saved 2026-12-25 predictions (run-to-run noise floor). Inputs are verified against the source
archives first (T14). Output: new runs/<timestamp>_geometry_pilot_T10/ (predictions and per-patient tables stay local).

  "$PY" -I scripts/geometry_pilot.py --baseline-run runs/20261225_215941_public_benchmark_pilot
  "$PY" -I scripts/geometry_pilot.py --summarise runs/<..._geometry_pilot_T10>      # summaries only, no inference
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import platform
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import SimpleITK as sitk  # noqa: E402
import torch  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark import LV, MYO, RV, base_is_low_index, dice  # noqa: E402
from cinepipe.benchmark_scoring import load_case, read_prediction, score  # noqa: E402
from cinepipe.checkpoint import load_model_config, load_segmentation_model  # noqa: E402
from cinepipe.convert import Grid, from_sitk, to_sitk, write_4d  # noqa: E402
from cinepipe.geometry_pilot import (  # noqa: E402
    coverage, ellipsoid_volume_ml, mask_volume_ml, native_to_model_interp, phantom_mask, prediction_touches_edge,
    ref_outside_window, resample_stack_z, shifted_centre, subsample_stack,
)
from cinepipe.input_verification import prepare_inputs  # noqa: E402
from cinepipe.preprocess import (  # noqa: E402
    _resample, label_centroid_lps, labels_model_to_native, model_grid, native_to_model, restoration_provenance,
)
from cinepipe.segment import segment_cine  # noqa: E402

sitk.ProcessObject.SetGlobalWarningDisplay(False)
MODELS = [f"{d}_sax_{s}" for d in ("acdc", "mnms", "mnms2") for s in (0, 1, 2)]
PILOT_SRC = ROOT / "data/processed/acdc_pilot/source"
PILOT_ZIPS = ROOT / "data/raw/acdc/testing_selected"
STRUCT = ((LV, "lv_cavity"), (MYO, "lv_myocardium"), (RV, "rv_cavity"))
SHIFTS = {"shift_x+10": (0, 10.0), "shift_x-10": (0, -10.0), "shift_y+10": (1, 10.0), "shift_y-10": (1, -10.0)}
ALL_CASE_CONDITIONS = ["baseline", "interp_nearest", *SHIFTS]
FIVE_MM_CONDITIONS = ["subsample_even", "subsample_odd", "interp_5to8_sim"]
CODE = ("scripts/geometry_pilot.py", "src/cinepipe/geometry_pilot.py", "src/cinepipe/preprocess.py", "src/cinepipe/segment.py",
        "src/cinepipe/benchmark_scoring.py", "src/cinepipe/benchmark.py", "src/cinepipe/input_verification.py")
log = logging.getLogger("geom")


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def two_pass(model, cfg, native: Grid, arr: np.ndarray, device, interpolation: str = "linear", shift=None):
    """Official two-pass inference; only the image interpolator or the pass-2 centre may differ."""
    amp = getattr(torch, cfg["inference"]["amp_dtype"])
    spacing = tuple(float(v) for v in cfg["input"]["spacing_mm"])
    patch = tuple(int(v) for v in cfg["input"]["patch_size"])

    def to_model(g):
        return native_to_model(arr, native, g, False) if interpolation == "linear" else native_to_model_interp(arr, native, g, interpolation)

    fov = native.index_to_physical([(native.size[0] - 1) / 2, (native.size[1] - 1) / 2, 0])
    g1 = model_grid(native, fov, spacing=spacing, size_xy=patch[:2], z_mode="resample")
    l1, _ = segment_cine(model, to_model(g1), cfg["view"], patch, device, amp)
    centre = label_centroid_lps(np.isin(l1, (LV, MYO)).any(axis=-1).astype(np.uint8) * LV, g1, (LV,))
    if centre is None:
        return None
    if shift is not None:
        centre = shifted_centre(centre, native, *shift)
    g2 = model_grid(native, centre, spacing=spacing, size_xy=patch[:2], z_mode="resample")
    lab_m, _ = segment_cine(model, to_model(g2), cfg["view"], patch, device, amp)
    return lab_m, labels_model_to_native(lab_m, native, g2, False), g2


def sub_case(c: dict, offset: int) -> dict:
    g, arr, keep = subsample_stack(c["native"], c["arr"], offset)
    ref = {tag: {"original": c["ref"][tag]["original"][:, :, keep], "t": c["ref"][tag]["t"]} for tag in ("ED", "ES")}
    return {"pid": c["pid"], "info": c["info"], "arr": arr, "native": g, "ref": ref,
            "base_low": base_is_low_index(ref["ED"]["original"] == LV), "kept_slices": keep.tolist()}


def agreement(a_n: np.ndarray, b_n: np.ndarray, c: dict) -> dict:
    """Dice between two native-grid predictions at the reference frames (agreement, not accuracy)."""
    out = {}
    for tag in ("ED", "ES"):
        t = c["ref"][tag]["t"]
        for v, nm in STRUCT:
            out[f"dice_vs_baseline_{nm}_{tag}"] = dice(a_n[..., t] == v, b_n[..., t] == v)
    return out


def ref_on_model_grid(c: dict, g2: Grid) -> dict:
    """Reference-only effect (g): reference masks resampled to the model grid (nearest) vs measured natively."""
    out = {}
    for tag in ("ED", "ES"):
        ref = c["ref"][tag]["original"]
        rm = from_sitk(_resample(to_sitk(ref.astype(np.uint8), c["native"]), g2, sitk.sitkNearestNeighbor))
        for v, nm in STRUCT:
            vn = float((ref == v).sum()) * c["native"].voxel_volume_ml()
            vm = float((rm == v).sum()) * g2.voxel_volume_ml()
            out[f"{nm}_{tag}_native_ml"], out[f"{nm}_{tag}_model_grid_ml"], out[f"{nm}_{tag}_diff_ml"] = vn, vm, vm - vn
    return out


def phantoms() -> list[dict]:
    """Label-only: ellipsoids of known volume at 5 / 8 / 10 mm, 5 -> 10 mm subsampling, model grid (nearest) and restoration."""
    rows = []
    shapes = {"lv_like": (22.0, 22.0, 38.0), "rv_like": (30.0, 18.0, 34.0)}
    for name, radii in shapes.items():
        truth = ellipsoid_volume_ml(*radii)
        for dz in (5.0, 8.0, 10.0):
            for z_off in (0.0, 0.25, 0.5, 0.75):  # phantom centre offset as a fraction of the slice spacing
                nz = int(np.ceil(2 * radii[2] / dz)) + 4
                native = Grid((0.0, 0.0, 0.0), (1.5, 1.5, dz), (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), (80, 80, nz))
                centre = np.array([59.25, 59.25, (nz - 1) / 2 * dz + z_off * dz])
                m = phantom_mask(native, centre, radii)
                base = {"phantom": name, "truth_ml": truth, "slice_spacing_mm": dz, "centre_offset_fraction": z_off}
                rows.append({**base, "condition": "native", "volume_ml": mask_volume_ml(m, native)})
                g = model_grid(native, centre, (1.0, 1.0, 10.0), (192, 192), "resample")
                mm = from_sitk(_resample(to_sitk(m.astype(np.uint8), native), g, sitk.sitkNearestNeighbor)) > 0
                rows.append({**base, "condition": "model_grid_nearest", "volume_ml": mask_volume_ml(mm, g)})
                back = labels_model_to_native(mm[..., None].astype(np.uint8), native, g, False)[..., 0] > 0
                rows.append({**base, "condition": "restored_to_native", "volume_ml": mask_volume_ml(back, native)})
                if dz == 5.0:
                    for off, lab in ((0, "subsample_even"), (1, "subsample_odd")):
                        gs, ms, _ = subsample_stack(native, m, off)
                        rows.append({**base, "condition": lab, "volume_ml": mask_volume_ml(ms, gs)})
    for r in rows:
        r["error_ml"] = r["volume_ml"] - r["truth_ml"]
        r["error_pct"] = 100 * r["error_ml"] / r["truth_ml"]
    return rows


def run(args) -> Path:
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_geometry_pilot_T10"
    out.mkdir(parents=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(out / "run.log", encoding="utf-8"), logging.StreamHandler()])
    logging.getLogger("httpx").setLevel(logging.WARNING)
    log.info(DISCLAIMER)
    sel = json.loads((ROOT / "data/raw/acdc/selection.json").read_text())["selected"]
    pids = sel if not args.cases else [p for p in sel if p in args.cases]
    input_record = prepare_inputs(pids, PILOT_ZIPS, PILOT_SRC)  # T14: refuse unless inputs match the archives
    cases = {p: load_case(p, PILOT_SRC, None) for p in pids}
    five = [p for p, c in cases.items() if abs(c["native"].spacing[2] - 5.0) < 0.01]
    log.info("cases=%d; 5 mm stacks=%d; models=%s", len(pids), len(five), args.models)

    t_ph = time.perf_counter()
    pd.DataFrame(phantoms()).to_csv(out / "phantoms.csv", index=False)
    log.info("phantoms (label only) %.1f s", time.perf_counter() - t_ph)

    # official-vs-local interpolation helper check (CPU): linear must reproduce the official resampling exactly
    c0 = cases[pids[0]]
    g_chk = model_grid(c0["native"], c0["native"].index_to_physical([c0["native"].size[0] / 2, c0["native"].size[1] / 2, 0]))
    helper_identical = bool(np.array_equal(native_to_model(c0["arr"], c0["native"], g_chk, False),
                                           native_to_model_interp(c0["arr"], c0["native"], g_chk, "linear")))
    log.info("local linear resampling identical to official: %s", helper_identical)
    if not helper_identical:
        raise SystemExit("stopping: local resampling helper does not reproduce the official preprocessing")

    device = torch.device("cuda")
    gpu = {"device": torch.cuda.get_device_name(0), "torch": torch.__version__, "cuda": torch.version.cuda,
           "cudnn_deterministic": torch.backends.cudnn.deterministic, "cudnn_benchmark": torch.backends.cudnn.benchmark}
    seg, fn, agree, win, cov, refg, repro, fails, timing, ckpts = [], [], [], [], [], [], [], [], [], {}
    t_all = time.perf_counter()
    for name in args.models:
        cfg = load_model_config(ROOT / f"configs/seg_{name}.yaml")
        loaded = load_segmentation_model(cfg)
        model = loaded.model.to(device)
        ckpts[name] = {**cfg["checkpoint"], "sha256_verified_at_load": loaded.weights_sha256}
        for pid, c in cases.items():
            conds = ALL_CASE_CONDITIONS + (FIVE_MM_CONDITIONS if pid in five else [])
            base_n = None
            for cond in conds:
                if cond.startswith("subsample"):
                    ci = sub_case(c, 0 if cond.endswith("even") else 1)
                    native, arr, kw = ci["native"], ci["arr"], {}
                elif cond == "interp_5to8_sim":
                    native, arr = resample_stack_z(c["native"], c["arr"], 8.0)
                    ci, kw = None, {}
                else:
                    ci, native, arr = c, c["native"], c["arr"]
                    kw = {"interpolation": "nearest"} if cond == "interp_nearest" else {"shift": SHIFTS[cond]} if cond in SHIFTS else {}
                torch.cuda.synchronize()
                t0 = time.perf_counter()
                res = two_pass(model, cfg, native, arr, device, **kw)
                torch.cuda.synchronize()
                dt = time.perf_counter() - t0
                timing.append({"model": name, "case": pid, "condition": cond, "inference_s": round(dt, 3)})
                if res is None:
                    fails.append({"model": name, "case": pid, "condition": cond, "failure": "no LV/myocardium in pass 1"})
                    log.error("[%s] %s %s failed", name, pid, cond)
                    continue
                lab_m, lab_n, g2 = res
                (out / "predictions_model_space" / cond / name).mkdir(parents=True, exist_ok=True)
                write_4d(lab_m, g2, out / "predictions_model_space" / cond / name / f"{pid}.nii.gz", 1.0)
                tag = {"condition": cond}
                cov.append({"model": name, "case": pid, **tag, **coverage(native, g2)})
                scored = []
                if ci is not None:
                    scored.append(("input_stack_reference" if cond.startswith("subsample") else "native_reference", ci, lab_m, lab_n))
                if pid in five and cond in FIVE_MM_CONDITIONS:
                    scored.append(("common_5mm_masks", c, lab_m, labels_model_to_native(lab_m, c["native"], g2, False)))
                for against, cc, lm, ln in scored:
                    s, f, _ = score(name, cc, lm, ln, g2, refsets=("original",))
                    seg += [{**r, **tag, "scored_against": against} for r in s]
                    fn += [{**r, **tag, "scored_against": against} for r in f]
                ln_common = scored[-1][3]
                if cond == "baseline":
                    base_n = lab_n
                    refg.append({"model": name, "case": pid, **ref_on_model_grid(c, g2)})
                    old_p = args.baseline_run / "predictions_model_space" / name / f"{pid}.nii.gz"
                    if old_p.exists():
                        old, _ = read_prediction(old_p)
                        same = old.shape == lab_m.shape
                        diff_t = ((old != lab_m).reshape(-1, lab_m.shape[-1]).any(0)) if same else None
                        repro.append({"model": name, "case": pid, "same_shape": same,
                                      "voxels_differing": int((old != lab_m).sum()) if same else None, "voxels_total": int(lab_m.size),
                                      "frames_differing": int(diff_t.sum()) if same else None, "frames_total": lab_m.shape[-1],
                                      "reference_frames_differing": int(sum(diff_t[c["ref"][t]["t"]] for t in ("ED", "ES"))) if same else None})
                elif base_n is not None:
                    agree.append({"model": name, "case": pid, **tag, **agreement(ln_common, base_n, c)})
                if ci is not None:
                    for t in ("ED", "ES"):
                        fr = c["ref"][t]["t"]
                        row = {"model": name, "case": pid, **tag, "phase": t,
                               "prediction_touches_window_edge": prediction_touches_edge(lab_m[..., fr]),
                               "prediction_touches_edge_any_frame": any(prediction_touches_edge(lab_m[..., k]) for k in range(lab_m.shape[-1]))}
                        uncovered = [p["native_slice"] for p in restoration_provenance(native, g2) if p["source_slice"] is None]
                        row["native_slices_outside_model_extent"] = len(uncovered)
                        for v, nm in STRUCT:
                            r_ = ci["ref"][t]["original"] == v
                            row[f"{nm}_ref_ml_in_slices_outside_model_extent"] = float(r_[:, :, uncovered].sum()) * native.voxel_volume_ml()
                            w = ref_outside_window(ci["ref"][t]["original"], native, g2, v)
                            row[f"{nm}_ref_voxels_outside_window"] = w["n_outside"]
                            row[f"{nm}_ref_fraction_outside_window"] = w["fraction_outside"]
                        win.append(row)
                log.info("[%s] %s %-16s %.1f s", name, pid, cond, dt)
        del model
        torch.cuda.empty_cache()
    wall = time.perf_counter() - t_all
    tables = {"segmentation_metrics": seg, "function_metrics": fn, "agreement_with_baseline": agree, "window_checks": win,
              "coverage": cov, "reference_on_model_grid": refg, "baseline_reproduction": repro, "failures": fails, "timing": timing}
    for k, rows in tables.items():
        pd.DataFrame(rows).to_csv(out / f"{k}.csv", index=False)
    tim = pd.DataFrame(timing)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T10",
        "command": "python scripts/geometry_pilot.py " + " ".join(sys.argv[1:]), "training": "none (inference only)",
        "cases": pids, "five_mm_cases": five, "input_verification": input_record, "references": "original ACDC masks only",
        "refined_labels": "not read", "baseline_run_compared": args.baseline_run.relative_to(ROOT).as_posix(),
        "conditions": {"all_cases": ALL_CASE_CONDITIONS, "five_mm_case_only": FIVE_MM_CONDITIONS, "shifts_mm": SHIFTS,
                       "interp_5to8_sim": "SIMULATION: linear through-plane interpolation of images to 8 mm; not a real 8 mm acquisition",
                       "subsample": "every second slice, no interpolation; images and references identically"},
        "checkpoints": ckpts, "gpu": gpu, "host": {"python": platform.python_version(), "os": platform.platform()},
        "local_linear_helper_identical_to_official": helper_identical,
        "runtime": {"inference_wall_s_including_scoring_and_io": round(wall, 1), "inference_only_sum_s": round(float(tim.inference_s.sum()), 1),
                    "n_inferences": len(tim), "median_inference_s": float(tim.inference_s.median()) if len(tim) else None},
        "code_sha256": {c: sha(ROOT / c) for c in CODE}}, indent=1, default=str), encoding="utf-8")
    log.info("done: %d inferences, %.1f min wall", len(tim), wall / 60)
    return out


# ---------------- summaries (no inference) ----------------

KEYS = ["model", "family", "seed", "case"]
FN_OUT = {f"{v}_{q}": f"{v}_{q}_model_grid_ml" for v in ("lv", "rv") for q in ("edv", "esv")} | {
    "lv_ef": "lv_ef_model_grid", "rv_ef": "rv_ef_model_grid"}


def summarise(run: Path) -> Path:
    out = run / f"summary_{datetime.now():%Y%m%d_%H%M%S}"
    out.mkdir()
    fn = pd.read_csv(run / "function_metrics.csv")
    seg = pd.read_csv(run / "segmentation_metrics.csv")
    man = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    five = set(man["five_mm_cases"])
    res = {}

    # 1. condition minus baseline, all-case conditions, native reference; per patient = mean over seeds; then across patients
    base = fn[(fn.condition == "baseline")].set_index(KEYS)
    rows, pp_rows = [], []
    for cond in [c for c in ALL_CASE_CONDITIONS if c != "baseline"]:
        cur = fn[(fn.condition == cond) & (fn.scored_against == "native_reference")].set_index(KEYS)
        idx = cur.index.intersection(base.index)
        for k, col in FN_OUT.items():
            d = (cur.loc[idx, col] - base.loc[idx, col]).rename("d").reset_index()
            for fam, g in d.groupby("family"):
                pp = g.groupby("case").d.mean()
                pp_abs = g.assign(a=g.d.abs()).groupby("case").a.mean()
                rows.append({"condition": cond, "family": fam, "outcome": k, "n_patients": len(pp),
                             "mean_change": pp.mean(), "median_change": pp.median(), "mean_abs_change": pp_abs.mean(),
                             "max_abs_change_checkpoint": g.d.abs().max()})
    res["condition_vs_baseline_volumes"] = pd.DataFrame(rows)

    # 2. accuracy against the reference under each condition (family x outcome mean abs error over patients)
    fe = fn.copy()
    for k, col in FN_OUT.items():
        ref = col.replace("_model_grid_ml", "_ref_ml").replace("_model_grid", "_ref")
        fe[f"abs_err_{k}"] = (fe[col] - fe[ref]).abs()
    errs = [c for c in fe.columns if c.startswith("abs_err_")]
    all_case = fe[fe.condition.isin(ALL_CASE_CONDITIONS) & (fe.scored_against == "native_reference")]
    pp = all_case.groupby(["condition", "family", "case"])[errs].mean().reset_index()
    res["condition_abs_error_vs_reference"] = pp.groupby(["condition", "family"])[errs].agg(["mean", "median"]).round(3)
    res["condition_abs_error_vs_reference"].columns = [f"{a}_{b}" for a, b in res["condition_abs_error_vs_reference"].columns]
    res["condition_abs_error_vs_reference"] = res["condition_abs_error_vs_reference"].reset_index()

    # 3. Dice under each condition (seed mean per patient, then across patients) and agreement with the baseline prediction
    s = seg[seg.condition.isin(ALL_CASE_CONDITIONS) & (seg.scored_against == "native_reference")]
    sp = s.groupby(["condition", "family", "structure", "phase", "case"])[["dice", "hd95_mm", "basal_min_slice_dice"]].mean().reset_index()
    res["condition_dice"] = sp.groupby(["condition", "family", "structure", "phase"])[["dice", "hd95_mm", "basal_min_slice_dice"]].mean().reset_index()
    ag = pd.read_csv(run / "agreement_with_baseline.csv")
    if not ag.empty:
        ag["family"] = ag.model.map(lambda m: {"acdc": "ACDC", "mnms": "M&Ms", "mnms2": "M&Ms-2"}[m.rsplit("_sax_", 1)[0]])
        dc = [c for c in ag.columns if c.startswith("dice_vs_baseline")]
        a_all = ag[ag.condition.isin(ALL_CASE_CONDITIONS)]
        res["agreement_with_baseline"] = (a_all.groupby(["condition", "family", "case"])[dc].mean().reset_index()
                                          .groupby(["condition", "family"])[dc].agg(["median", "min"]))
        res["agreement_with_baseline"].columns = [f"{a}_{b}" for a, b in res["agreement_with_baseline"].columns]
        res["agreement_with_baseline"] = res["agreement_with_baseline"].reset_index()

    # 4. window/crop checks and coverage
    w = pd.read_csv(run / "window_checks.csv")
    wc = [c for c in w.columns if c.endswith("_ref_voxels_outside_window")]
    uc = [c for c in w.columns if c.endswith("_ref_ml_in_slices_outside_model_extent")]
    res["window_checks_summary"] = w.groupby("condition").agg(
        pairs=("case", "size"), prediction_touches_edge=("prediction_touches_window_edge", "sum"),
        **{f"max_{c}": (c, "max") for c in uc}, pairs_with_uncovered_native_slices=("native_slices_outside_model_extent", lambda x: int((x > 0).sum())),
        prediction_touches_edge_any_frame=("prediction_touches_edge_any_frame", "sum"),
        **{f"pairs_with_{c}": (c, lambda x: int((x > 0).sum())) for c in wc}).reset_index()
    cv = pd.read_csv(run / "coverage.csv")
    res["coverage_summary"] = cv.groupby(["condition", "native_spacing_mm"]).agg(
        n=("case", "size"), coverage_difference_mm_min=("coverage_difference_mm", "min"),
        coverage_difference_mm_max=("coverage_difference_mm", "max"), overhang_first_max=("model_overhang_first_mm", "max"),
        overhang_last_max=("model_overhang_last_mm", "max"), exceeds_16=("exceeds_16_slices", "sum")).reset_index()

    # 5. native vs model grid (g): predictions (baseline) and reference-only
    b = fn[fn.condition == "baseline"]
    rows = []
    for v in ("lv", "rv"):
        for q in ("edv", "esv"):
            d = (b[f"{v}_{q}_native_ml"] - b[f"{v}_{q}_model_grid_ml"])
            rows.append({"quantity": f"{v}_{q} prediction: scan grid (restored) - model grid", "n_pairs": int(d.notna().sum()),
                         "mean_ml": d.mean(), "median_ml": d.median(), "mean_abs_ml": d.abs().mean(), "max_abs_ml": d.abs().max()})
    rg = pd.read_csv(run / "reference_on_model_grid.csv")
    for c in [c for c in rg.columns if c.endswith("_diff_ml")]:
        rows.append({"quantity": f"reference {c[:-8]}: model grid (nearest) - native", "n_pairs": int(rg[c].notna().sum()),
                     "mean_ml": rg[c].mean(), "median_ml": rg[c].median(), "mean_abs_ml": rg[c].abs().mean(), "max_abs_ml": rg[c].abs().max()})
    res["native_vs_model_grid"] = pd.DataFrame(rows)

    # 6. 5 mm case study: conditions vs baseline, against the common 5 mm masks (and subsampled references)
    if five:
        f5 = fn[fn.case.isin(five)]
        bb = f5[f5.condition == "baseline"].set_index(["model"])
        rows = []
        for (cond, against), g in f5[f5.condition.isin(FIVE_MM_CONDITIONS + ["interp_nearest"])].groupby(["condition", "scored_against"]):
            g = g.set_index("model")
            for k, col in FN_OUT.items():
                ref = col.replace("_model_grid_ml", "_ref_ml").replace("_model_grid", "_ref")
                for fam in ("ACDC", "M&Ms", "M&Ms-2"):
                    ms = [m for m in g.index if m in bb.index and g.loc[m, "family"] == fam]
                    if not ms:
                        continue
                    d = g.loc[ms, col] - bb.loc[ms, col]
                    rows.append({"condition": cond, "scored_against": against, "family": fam, "outcome": k, "n_checkpoints": len(ms),
                                 "reference_value": float(g.loc[ms, ref].iloc[0]), "baseline_mean": float(bb.loc[ms, col].mean()),
                                 "condition_mean": float(g.loc[ms, col].mean()), "change_mean": float(d.mean()),
                                 "change_min": float(d.min()), "change_max": float(d.max())})
        res["LOCAL_five_mm_case_study"] = pd.DataFrame(rows)

    # 7. reproduction, failures, runtime, phantoms
    rp = pd.read_csv(run / "baseline_reproduction.csv")
    res["baseline_reproduction_summary"] = pd.DataFrame([{
        "pairs_compared": len(rp), "pairs_identical": int((rp.voxels_differing == 0).sum()),
        "pairs_reference_frames_identical": int((rp.reference_frames_differing == 0).sum()),
        "max_voxels_differing": int(rp.voxels_differing.max()) if len(rp) else None,
        "max_fraction_voxels_differing": float((rp.voxels_differing / rp.voxels_total).max()) if len(rp) else None}])
    ph = pd.read_csv(run / "phantoms.csv")
    res["phantoms_summary"] = ph.groupby(["phantom", "slice_spacing_mm", "condition"]).agg(
        truth_ml=("truth_ml", "first"), error_pct_min=("error_pct", "min"), error_pct_max=("error_pct", "max"),
        error_ml_min=("error_ml", "min"), error_ml_max=("error_ml", "max")).reset_index()
    tim = pd.read_csv(run / "timing.csv")
    res["runtime_by_condition"] = tim.groupby("condition").inference_s.agg(["size", "sum", "median", "max"]).reset_index()
    for k, df in res.items():
        df.round(4).to_csv(out / f"{k}.csv", index=False)
    print("written:", out.relative_to(ROOT).as_posix())
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline-run", type=Path, default=ROOT / "runs/20261225_215941_public_benchmark_pilot")
    ap.add_argument("--models", nargs="+", default=MODELS)
    ap.add_argument("--cases", nargs="*", help="subset of pilot cases (smoke test only)")
    ap.add_argument("--summarise", type=Path, help="existing T10 run folder: write summaries only, no inference")
    a = ap.parse_args()
    if a.summarise:
        summarise(a.summarise.resolve())
        return
    a.baseline_run = a.baseline_run.resolve()
    summarise(run(a))


if __name__ == "__main__":
    main()
