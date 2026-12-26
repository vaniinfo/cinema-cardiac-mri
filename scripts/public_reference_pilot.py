"""Technical pilot against public expert masks (ACDC official testing set). Inference only, no training.

For a small pre-specified set of ACDC test patients and the three CineMA SAX checkpoints:
predictions are made with the project pipeline (recorded model grid, two-pass centring without
using reference masks), restored to the scan grid by nearest neighbour in physical coordinates
(the documented restoration; probability restoration is NOT used), and compared with the expert
masks on the scan grid at the reference ED/ES frames given in each case's Info.cfg.
This is a technical pilot, not a powered validation study.

    "$PY" -I scripts/public_reference_pilot.py
"""

from __future__ import annotations

import csv
import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import SimpleITK as sitk  # noqa: E402
import torch  # noqa: E402
from scipy import ndimage  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.checkpoint import load_model_config, load_segmentation_model  # noqa: E402
from cinepipe.convert import Grid, write_4d  # noqa: E402
from cinepipe.measure import LV, MYO, RV, dice, ejection_fraction  # noqa: E402
from cinepipe.preprocess import (  # noqa: E402
    label_centroid_lps,
    labels_model_to_native,
    model_grid,
    native_to_model,
    restoration_provenance,
)
from cinepipe.segment import segment_cine  # noqa: E402

sitk.ProcessObject.SetGlobalWarningDisplay(False)  # ACDC NIfTI headers trigger a harmless sform warning
MODELS = ("acdc_sax_0", "mnms_sax_0", "mnms2_sax_0")
STRUCT = ((LV, "lv_cavity"), (MYO, "lv_myocardium"), (RV, "rv_cavity"))
SRC = ROOT / "data/processed/acdc_pilot/source"
log = logging.getLogger("pilot")


def read_xyz(path: Path) -> tuple[np.ndarray, sitk.Image]:
    img = sitk.ReadImage(str(path))
    return np.transpose(sitk.GetArrayFromImage(img)), img


def surface(mask: np.ndarray) -> np.ndarray:
    return mask & ~ndimage.binary_erosion(mask)


def boundary_errors_mm(a: np.ndarray, b: np.ndarray, spacing) -> tuple[float | None, float | None]:
    """Symmetric mean surface distance and 95th-percentile Hausdorff distance (3D, physical mm)."""
    if not a.any() or not b.any():
        return None, None
    sa, sb = surface(a), surface(b)
    da = ndimage.distance_transform_edt(~sa, sampling=spacing)
    db = ndimage.distance_transform_edt(~sb, sampling=spacing)
    d_ab, d_ba = db[sa], da[sb]
    return float((d_ab.sum() + d_ba.sum()) / (len(d_ab) + len(d_ba))), float(max(np.percentile(d_ab, 95), np.percentile(d_ba, 95)))


def vol_ml(mask: np.ndarray, spacing) -> float:
    return float(mask.sum() * np.prod(spacing) / 1000.0)


def main() -> None:
    sel = json.loads((ROOT / "data/raw/acdc/selection.json").read_text())
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_ACDC_public_reference_pilot"
    out.mkdir(parents=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(out / "run.log", encoding="utf-8"), logging.StreamHandler()])  # fmt: skip
    logging.getLogger("httpx").setLevel(logging.WARNING)
    log.info(DISCLAIMER)
    log.info("technical pilot, inference only; cases: %s", sel["selected"])
    device = torch.device("cuda")

    cases = {}
    for pid in sel["selected"]:
        d = SRC / pid
        info = dict(line.split(": ", 1) for line in (d / "Info.cfg").read_text().strip().splitlines())
        img = sitk.ReadImage(str(d / f"{pid}_4d.nii.gz"))
        arr = np.transpose(sitk.GetArrayFromImage(img)).astype(np.float32)  # (x, y, z, t)
        sp = img.GetSpacing()
        native = Grid((0.0, 0.0, 0.0), (float(sp[0]), float(sp[1]), float(sp[2])), (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), tuple(int(v) for v in arr.shape[:3]))
        ed, es = int(info["ED"]) - 1, int(info["ES"]) - 1  # Info.cfg frame numbers are 1-based
        gt = {}
        for tag, t in (("ED", ed), ("ES", es)):
            g, gi = read_xyz(d / f"{pid}_frame{t + 1:02d}_gt.nii.gz")
            f_, _ = read_xyz(d / f"{pid}_frame{t + 1:02d}.nii.gz")
            if g.shape != arr.shape[:3] or not np.allclose(gi.GetSpacing(), sp[:3], atol=1e-4) or not np.array_equal(f_, arr[..., t]):
                raise SystemExit(f"{pid}: reference frame {tag} does not match the 4D image geometry/pixels")
            gt[tag] = g.astype(np.uint8)
        # which end of the stack is the base? decided from the reference LV cavity at ED (larger end area = base); used for reporting only
        a_lv = (gt["ED"] == LV).sum(axis=(0, 1))
        zs = np.flatnonzero(a_lv)
        base_is_low_index = bool(a_lv[zs[0]] >= a_lv[zs[-1]])
        cases[pid] = {"info": info, "arr": arr, "native": native, "ed": ed, "es": es, "gt": gt, "base_is_low_index": base_is_low_index}

    case_rows, slice_rows, phase_rows = [], [], []
    manifest_models, case_meta = {}, {}
    for name in MODELS:
        cfg = load_model_config(ROOT / f"configs/seg_{name}.yaml")
        loaded = load_segmentation_model(cfg)  # pinned revision, sha256 verified
        model = loaded.model.to(device)
        amp = getattr(torch, cfg["inference"]["amp_dtype"])
        spacing = tuple(float(v) for v in cfg["input"]["spacing_mm"])
        patch = tuple(int(v) for v in cfg["input"]["patch_size"])
        manifest_models[name] = {**cfg["checkpoint"], "sha256_verified_at_load": loaded.weights_sha256}
        for pid, c in cases.items():
            arr, native = c["arr"], c["native"]
            t0 = time.perf_counter()
            # pass 1: window on the field-of-view centre; pass 2: window on the LV + myocardium centroid of pass 1 (no reference mask used).
            # Slice order: ACDC stacks are fed in their stored order, as in the upstream ACDC preprocessing (no flip).
            fov = native.index_to_physical([(native.size[0] - 1) / 2, (native.size[1] - 1) / 2, 0])
            g1 = model_grid(native, fov, spacing=spacing, size_xy=patch[:2], z_mode="resample")
            l1, _ = segment_cine(model, native_to_model(arr, native, g1, False), cfg["view"], patch, device, amp)
            centre = label_centroid_lps(np.isin(l1, (LV, MYO)).any(axis=-1).astype(np.uint8) * LV, g1, (LV,))
            if centre is None:
                log.error("[%s] %s: no LV/myocardium in pass 1 - recorded as a failed case", name, pid)
                for tag in ("ED", "ES"):
                    case_rows.append({"model": name, "case": pid, "group": c["info"]["Group"], "phase": tag, "failure": "no LV/myocardium found in pass 1"})
                continue
            g2 = model_grid(native, centre, spacing=spacing, size_xy=patch[:2], z_mode="resample")
            lab_m, stats = segment_cine(model, native_to_model(arr, native, g2, False), cfg["view"], patch, device, amp)
            lab_n = labels_model_to_native(lab_m, native, g2, False)
            prov = restoration_provenance(native, g2)
            pdir = out / "predictions" / name
            pdir.mkdir(parents=True, exist_ok=True)
            write_4d(lab_m, g2, pdir / f"{pid}_mask_model_grid.nii.gz", 1.0)
            write_4d(lab_n, native, pdir / f"{pid}_mask_scan_grid_nn.nii.gz", 1.0)
            case_meta[(name, pid)] = {"model_grid": g2.to_dict(), "native_grid": native.to_dict(), "z_flip_for_model": False,
                                      "max_abs_through_plane_offset_mm": max(abs(p["offset_mm"]) for p in prov if p["offset_mm"] is not None),
                                      "copied_scan_slices": [p["native_slice"] for p in prov if p["copy_of_previous"]],
                                      "midway_scan_slices": [p["native_slice"] for p in prov if p["near_tie"]],
                                      "scan_slices_outside_model_grid": [p["native_slice"] for p in prov if p["source_slice"] is None],
                                      "inference_s": time.perf_counter() - t0}  # fmt: skip
            vols = {}
            for tag, t in (("ED", c["ed"]), ("ES", c["es"])):
                ref, pred, pred_m = c["gt"][tag], lab_n[..., t], lab_m[..., t]
                row = {"model": name, "case": pid, "group": c["info"]["Group"], "phase": tag, "reference_frame": t, "slice_spacing_mm": native.spacing[2],
                       "n_slices": native.size[2], "restoration": "nearest neighbour to scan grid", "failure": ""}  # fmt: skip
                for value, nm in STRUCT:
                    a, b = pred == value, ref == value
                    row[f"{nm}_dice"] = None if dice(a, b) is None else round(dice(a, b), 4)
                    assd, hd95 = boundary_errors_mm(a, b, native.spacing)
                    row[f"{nm}_mean_surface_distance_mm"] = None if assd is None else round(assd, 2)
                    row[f"{nm}_hd95_mm"] = None if hd95 is None else round(hd95, 2)
                    row[f"{nm}_volume_pred_scan_grid_ml"] = round(vol_ml(a, native.spacing), 1)
                    row[f"{nm}_volume_pred_model_grid_ml"] = round(vol_ml(pred_m == value, g2.spacing), 1)
                    row[f"{nm}_volume_reference_ml"] = round(vol_ml(b, native.spacing), 1)
                    row[f"{nm}_volume_error_scan_grid_ml"] = round(vol_ml(a, native.spacing) - vol_ml(b, native.spacing), 1)
                    vols[(tag, nm)] = (vol_ml(a, native.spacing), vol_ml(pred_m == value, g2.spacing), vol_ml(b, native.spacing))
                case_rows.append(row)
                # slice-level LV cavity: position class from the REFERENCE mask
                ref_z = np.flatnonzero((ref == LV).any(axis=(0, 1)))
                pred_z = np.flatnonzero((pred == LV).any(axis=(0, 1)))
                base_z, apex_z = (ref_z[0], ref_z[-1]) if c["base_is_low_index"] else (ref_z[-1], ref_z[0])
                for z in range(native.size[2]):
                    in_ref, in_pred = z in ref_z, z in pred_z
                    if not (in_ref or in_pred):
                        continue
                    if in_ref:
                        pos = "basal-most reference slice" if z == base_z else ("apical-most reference slice" if z == apex_z else "between (mid)")
                    else:
                        beyond_base = (z < base_z) if c["base_is_low_index"] else (z > base_z)
                        pos = "beyond reference base" if beyond_base else "beyond reference apex"
                    d2 = dice(pred[:, :, z] == LV, ref[:, :, z] == LV)
                    slice_rows.append({"model": name, "case": pid, "group": c["info"]["Group"], "phase": tag, "slice": int(z), "position": pos,
                                       "reference_has_lv": in_ref, "prediction_has_lv": in_pred,
                                       "outcome": "both" if in_ref and in_pred else ("missed by model" if in_ref else "extra in model"),
                                       "lv_cavity_dice_2d": None if d2 is None else round(d2, 4),
                                       "lv_area_reference_mm2": round(float((ref[:, :, z] == LV).sum() * native.spacing[0] * native.spacing[1]), 1),
                                       "lv_area_prediction_mm2": round(float((pred[:, :, z] == LV).sum() * native.spacing[0] * native.spacing[1]), 1)})  # fmt: skip
            # EF at the reference frames (prediction vs reference-derived, same integration)
            for nm, short in (("lv_cavity", "lv"), ("rv_cavity", "rv")):
                (p_ed, pm_ed, r_ed), (p_es, pm_es, r_es) = vols[("ED", nm)], vols[("ES", nm)]
                ef = lambda a, b: ejection_fraction(a, b) if a > 0 and 0 <= b <= a else None  # noqa: E731
                e_p, e_pm, e_r = ef(p_ed, p_es), ef(pm_ed, pm_es), ef(r_ed, r_es)
                for r in case_rows[-2:]:
                    r[f"{short}_ef_pred_scan_grid_percent"] = None if e_p is None else round(e_p, 1)
                    r[f"{short}_ef_pred_model_grid_percent"] = None if e_pm is None else round(e_pm, 1)
                    r[f"{short}_ef_reference_percent"] = None if e_r is None else round(e_r, 1)
                    r[f"{short}_ef_error_points_scan_grid"] = None if e_p is None or e_r is None else round(e_p - e_r, 1)
                    r[f"{short}_ef_error_points_model_grid"] = None if e_pm is None or e_r is None else round(e_pm - e_r, 1)
            # automatic phase selection (separate question): frames of largest / smallest predicted LV volume vs the dataset's ED/ES frames
            curve = (lab_n == LV).sum(axis=(0, 1, 2)) * float(np.prod(native.spacing)) / 1000.0
            a_ed, a_es = int(np.argmax(curve)), int(np.argmin(curve))
            nt = arr.shape[-1]
            cyc = lambda a, b: min(abs(a - b), nt - abs(a - b))  # noqa: E731
            phase_rows.append({"model": name, "case": pid, "group": c["info"]["Group"], "n_frames": nt, "reference_ed_frame": c["ed"], "reference_es_frame": c["es"],
                               "auto_ed_frame": a_ed, "auto_es_frame": a_es, "ed_frame_difference_cyclic": cyc(a_ed, c["ed"]), "es_frame_difference": abs(a_es - c["es"]),
                               "pred_lv_volume_at_reference_ed_ml": round(float(curve[c["ed"]]), 1), "pred_lv_volume_at_auto_ed_ml": round(float(curve[a_ed]), 1),
                               "pred_lv_volume_at_reference_es_ml": round(float(curve[c["es"]]), 1), "pred_lv_volume_at_auto_es_ml": round(float(curve[a_es]), 1),
                               "pred_lv_ef_reference_frames": round(ejection_fraction(curve[c["ed"]], curve[c["es"]]), 1) if curve[c["ed"]] > 0 and curve[c["es"]] <= curve[c["ed"]] else None,
                               "pred_lv_ef_auto_frames": round(ejection_fraction(curve[a_ed], curve[a_es]), 1) if curve[a_ed] > 0 else None})  # fmt: skip
            log.info("[%s] %s done (%.1f s)", name, pid, time.perf_counter() - t0)
        del model
        torch.cuda.empty_cache()

    for fname, rows in (("per_case_metrics.csv", case_rows), ("per_slice_lv_cavity.csv", slice_rows), ("phase_selection.csv", phase_rows)):
        keys = list(dict.fromkeys(k for r in rows for k in r))
        with (out / fname).open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "purpose": "technical pilot against public expert masks; not a powered validation study",
        "command": "python scripts/public_reference_pilot.py", "training": "none (inference only)",
        "dataset": {"name": "ACDC official testing set", "citation": "Bernard et al., IEEE TMI 2018, doi:10.1109/TMI.2018.2837502", "licence": "CC BY-NC-SA 4.0, non-commercial research only",
                    "selection_rule": sel["rule"], "cases": sel["selected"], "groups": {p: sel["info"][p]["Group"] for p in sel["selected"]},
                    "reference_labels": "expert masks at the ED and ES frames named in each Info.cfg; labels 1 RV cavity, 2 LV myocardium, 3 LV cavity; no other frames or structures are annotated"},
        "checkpoints": manifest_models,
        "method": {"preprocessing": "project pipeline: linear resampling to the checkpoint grid (1 x 1 x 10 mm, 192 x 192 window), clip 0.95/99.5 pct, normalise, uint8; two passes "
                                    "(FOV centre, then LV + myocardium centroid of pass 1); no reference mask is used at any step; stored slice order kept (as upstream ACDC preprocessing)",
                   "restoration": "nearest neighbour in physical coordinates to the scan grid (cinepipe.preprocess.labels_model_to_native); probability restoration not used",
                   "comparison_grid": "scan grid of each case (its own in-plane spacing and slice spacing)",
                   "volumes": "labelled voxels x voxel volume of the grid measured; reference volumes derived from the expert masks with the same integration; no clinical reference measurements are supplied with ACDC",
                   "boundary_error": "3D symmetric mean surface distance and 95th-percentile Hausdorff distance, physical spacing; with 5-10 mm slice spacing a missed or extra slice dominates these values",
                   "base_apex": "the end of the reference LV cavity stack with the larger end-diastolic area is called the base; used only to group slices in the report"},
        "per_case": {f"{k[0]}|{k[1]}": v for k, v in case_meta.items()},
        "not_assessed": ["wall thickness", "regional naming / AHA segments (ACDC NIfTI carry no patient orientation and no landmark annotations)", "frames other than ED and ES", "full-cycle motion"],
    }, indent=1))  # fmt: skip
    print(out.relative_to(ROOT).as_posix())
    print("rows", len(case_rows), len(slice_rows), len(phase_rows), "failures", sum(1 for r in case_rows if r.get("failure")))


if __name__ == "__main__":
    main()
