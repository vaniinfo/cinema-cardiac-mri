"""Geometry check of one finished case run: source geometry, model grid, label restoration.

Reads DICOM headers/pixels (read-only), the native NIfTI, and the cached masks of a case run.
Runs no model. Writes a NEW timestamped run folder with a JSON report, CSV tables and figures.
Research prototype - not clinically validated.

    "$PY" -I scripts/check_spatial_mapping.py --run runs/<case run folder>
"""

from __future__ import annotations

import argparse
import csv
import json
import pickle
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import SimpleITK as sitk  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.convert import Grid, from_sitk, load_stack, to_sitk  # noqa: E402
from cinepipe.measure import LV, MYO, RV, ejection_fraction  # noqa: E402
from cinepipe.preprocess import (  # noqa: E402
    labels_model_to_native,
    native_to_model,
    restoration_provenance,
    slab_overhang_mm,
)
from cinepipe.series_analysis import analyse_stack  # noqa: E402

RESTORED, PREDICTED = "#ffb000", "#40e0ff"


def read_4d(path: Path) -> tuple[np.ndarray, Grid]:
    img = sitk.ReadImage(str(path))
    arr = np.transpose(sitk.GetArrayFromImage(img))
    grid = Grid(tuple(img.GetOrigin()[:3]), tuple(img.GetSpacing()[:3]),
                tuple(np.array(img.GetDirection()).reshape(4, 4)[:3, :3].reshape(-1)), tuple(int(v) for v in arr.shape[:3]))  # fmt: skip
    return arr, grid


def grid_diff(a: Grid, b: Grid) -> dict:
    return {
        "origin_max_abs_diff_mm": float(np.abs(np.array(a.origin) - np.array(b.origin)).max()),
        "spacing_max_abs_diff_mm": float(np.abs(np.array(a.spacing) - np.array(b.spacing)).max()),
        "direction_max_abs_diff": float(np.abs(np.array(a.direction) - np.array(b.direction)).max()),
        "size_equal": tuple(a.size) == tuple(b.size),
    }


def contrast(img: np.ndarray, lab: np.ndarray) -> float | None:
    """Blood-pool vs myocardium contrast under the mask: high only if the mask sits on the anatomy."""
    lv, myo = lab == LV, lab == MYO
    if lv.sum() < 20 or myo.sum() < 20:
        return None
    a, b = float(img[lv].mean()), float(img[myo].mean())
    return (a - b) / (a + b + 1e-6)


def shift_scan(img: np.ndarray, lab: np.ndarray, spacing: tuple[float, float, float]) -> dict:
    """Contrast for the mask as stored and for deliberately shifted copies (control)."""
    out = {"as_stored": contrast(img, lab), "shifted": []}
    for axis, name, steps_mm in ((0, "x", (-6, -4, -2, 2, 4, 6)), (1, "y", (-6, -4, -2, 2, 4, 6))):
        for mm in steps_mm:
            out["shifted"].append({"axis": name, "shift_mm": mm, "contrast": contrast(img, np.roll(lab, int(round(mm / spacing[axis])), axis=axis))})
    for dz in (-1, 1):
        out["shifted"].append({"axis": "z", "shift_mm": dz * spacing[2], "contrast": contrast(img, np.roll(lab, dz, axis=2))})
    best = max((s for s in out["shifted"] if s["contrast"] is not None), key=lambda s: s["contrast"], default=None)
    out["best_shifted"] = best
    out["as_stored_is_best"] = bool(out["as_stored"] is not None and (best is None or out["as_stored"] >= best["contrast"]))
    return out


def volumes(lab_xyzt: np.ndarray, spacing, value: int) -> np.ndarray:
    return (lab_xyzt == value).sum(axis=(0, 1, 2)) * float(np.prod(spacing)) / 1000.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path)
    ap.add_argument("--figure-model", default="mnms_sax_0")
    args = ap.parse_args()
    src = args.run if args.run.is_absolute() else ROOT / args.run
    manifest = json.loads((src / "manifest.json").read_text())
    case, series, conv = manifest["case"], manifest["series"], manifest["conversion"]
    export = Path(conv["source"]).parts[2]
    models = list(manifest["models"])
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = ROOT / "runs" / f"{stamp}_{case}_S{series}_geometry_check"
    out.mkdir(parents=True)
    report: dict = {"disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "case": case, "series": series,
                    "source_run": src.relative_to(ROOT).as_posix(), "checks": {}}  # fmt: skip
    checks = report["checks"]

    # ---- 1. source geometry: DICOM headers and pixels vs stored NIfTI ------------------------
    with (ROOT / "data/processed" / export / "inventory" / "frames.pkl").open("rb") as f:
        frames = pickle.load(f)  # noqa: S301 - written by our inventory script
    recs = [r for r in frames if r["container"].startswith(case) and r["series_number"] == series]
    rep = analyse_stack(recs)
    arr_dcm, grid_dcm, trig, info = load_stack(ROOT / conv["source"], recs)
    arr_nii, grid_nii = read_4d(ROOT / "data/processed" / export / case / f"S{series}" / "sax_native.nii.gz")
    native = Grid(tuple(conv["native_grid"]["origin"]), tuple(conv["native_grid"]["spacing"]), tuple(conv["native_grid"]["direction"]), tuple(conv["native_grid"]["size"]))
    normal = grid_dcm.matrix()[:, 2]
    pos = np.array([float(np.dot(recs[m[0]]["ipp"], normal)) for m in rep["order"]])
    sbs = sorted({float(r["spacing_between_slices"]) for r in recs if r.get("spacing_between_slices") not in (None, "")})
    thick = sorted({float(r["slice_thickness"]) for r in recs})
    m = grid_dcm.matrix()
    checks["source_geometry"] = {
        "n_frames": len(recs), "n_slices": rep["n_slices"], "n_phases": rep["n_phases"], "stack_flags": rep["flags"],
        "pixel_spacing_row_col_mm_unique": sorted({tuple(float(v) for v in r["pixel_spacing"]) for r in recs}),
        "image_orientation_unique_count": len({tuple(r["iop"]) for r in recs}),
        "slice_positions_along_normal_mm_relative": [round(float(p - pos[0]), 4) for p in pos],
        "slice_spacing_measured_mm": {"min": float(np.diff(pos).min()), "max": float(np.diff(pos).max())},
        "spacing_between_slices_header_mm": sbs, "slice_thickness_header_mm": thick,
        "gap_mm_measured_spacing_minus_thickness": float(np.diff(pos).mean() - thick[0]) if len(thick) == 1 else None,
        "in_plane_origin_drift_max_mm": float(max(np.linalg.norm((np.array(recs[mm[0]]["ipp"]) - np.array(recs[rep["order"][0][0]]["ipp"]))
                                                               - normal * (p - pos[0])) for mm, p in zip(rep["order"], pos))),  # fmt: skip
        "direction_orthonormal_error": float(np.abs(m.T @ m - np.eye(3)).max()), "direction_determinant": float(np.linalg.det(m)),
        "array_axis_order": "arr[x = DICOM column index, y = DICOM row index, z ascending along row x column normal, t by trigger time]",
        "nifti_header_vs_dicom_grid": grid_diff(grid_nii, grid_dcm), "manifest_grid_vs_dicom_grid": grid_diff(native, grid_dcm),
        "nifti_pixels_vs_dicom_pixels_max_abs_diff": float(np.abs(arr_nii.astype(np.float32) - arr_dcm).max()),
        "trigger_times_increasing_every_slice": bool((np.diff(trig, axis=1) > 0).all()),
    }  # fmt: skip
    sg = checks["source_geometry"]
    sg["pass"] = bool(not rep["flags"] and sg["nifti_pixels_vs_dicom_pixels_max_abs_diff"] == 0.0 and sg["nifti_header_vs_dicom_grid"]["size_equal"]
                      and max(sg["nifti_header_vs_dicom_grid"]["origin_max_abs_diff_mm"], sg["nifti_header_vs_dicom_grid"]["spacing_max_abs_diff_mm"]) < 1e-3
                      and sg["nifti_header_vs_dicom_grid"]["direction_max_abs_diff"] < 1e-5 and sg["direction_orthonormal_error"] < 1e-5)  # fmt: skip

    # ---- 2-4. model grids, restoration, alignment, volumes -----------------------------------
    prov_rows, vol_rows, area_rows = [], [], []
    checks["models"] = {}
    cached = {}
    for name in models:
        summary = json.loads((src / name / "summary.json").read_text())
        mg = summary["preprocessing"]["model_grid"]
        flip_z = bool(summary["preprocessing"]["z_flip_for_model"])
        lab_model, grid_model_hdr = read_4d(src / name / "mask_model_grid.nii.gz")  # stored unflipped, in model-grid order
        lab_native, grid_native_hdr = read_4d(src / name / "mask_native.nii.gz")
        model = Grid(tuple(mg["origin"]), tuple(mg["spacing"]), tuple(mg["direction"]), tuple(mg["size"]))
        cached[name] = (lab_native, lab_model, model)
        prov = restoration_provenance(native, model)
        lo, hi = slab_overhang_mm(native, model)
        win0 = native.physical_to_index(model.index_to_physical([0.0, 0.0, 0.0]))
        # restoration recomputed from the cached model-grid masks (function expects model order -> re-apply the flip)
        to_model_order = lab_model[:, :, ::-1] if flip_z else lab_model
        restored_new = labels_model_to_native(to_model_order, native, model, flip_z)
        restored_old = np.zeros_like(lab_native)
        for t in range(lab_model.shape[-1]):  # the previous method: one 3D nearest-neighbour resampling per phase
            restored_old[..., t] = from_sitk(sitk.Resample(to_sitk(lab_model[..., t].astype(np.uint8), model), native.size, sitk.Transform(),
                                                           sitk.sitkNearestNeighbor, native.origin, native.spacing, native.direction, 0, sitk.sitkUInt8))  # fmt: skip
        diff_new = lab_native != restored_new
        # per native slice: is the cached slice a single source slice (no voxel mixing)?
        mixed = []
        for p in prov:
            z, k = p["native_slice"], p["source_slice"]
            if k is not None and (lab_native[:, :, z] != restored_new[:, :, z]).any():
                mixed.append(z)
            prov_rows.append({"model": name, **{kk: (round(v, 4) if isinstance(v, float) else v) for kk, v in p.items()},
                              "cached_slice_differs_from_single_source_slice": z in mixed})  # fmt: skip
        t_ed, t_es = summary["function"]["lv"]["ed_phase"], summary["function"]["lv"]["es_phase"]
        # alignment evidence: contrast under the mask, as stored vs deliberately shifted
        img_model = native_to_model(arr_nii[..., [t_ed, t_es]].astype(np.float32), native, model, False)
        align = {
            "model_grid_ED": shift_scan(img_model[..., 0].astype(np.float32), lab_model[..., t_ed], model.spacing),
            "model_grid_ES": shift_scan(img_model[..., 1].astype(np.float32), lab_model[..., t_es], model.spacing),
            "native_grid_ED": shift_scan(arr_nii[..., t_ed].astype(np.float32), lab_native[..., t_ed], native.spacing),
            "native_grid_ES": shift_scan(arr_nii[..., t_es].astype(np.float32), lab_native[..., t_es], native.spacing),
            "native_per_slice_contrast_ED": [contrast(arr_nii[:, :, z, t_ed].astype(np.float32), lab_native[:, :, z, t_ed]) for z in range(native.size[2])],
            "model_per_slice_contrast_ED": [contrast(img_model[:, :, k, 0].astype(np.float32), lab_model[:, :, k, t_ed]) for k in range(model.size[2])],
        }  # fmt: skip
        # in-plane agreement between each native slice and its source slice (physical centroids)
        inplane = []
        for p in prov:
            z, k = p["native_slice"], p["source_slice"]
            if k is None:
                continue
            a, b = np.argwhere(lab_native[:, :, z, t_ed] == LV), np.argwhere(lab_model[:, :, k, t_ed] == LV)
            if len(a) and len(b):
                pa = native.index_to_physical([*a.mean(axis=0), z])
                pb = model.index_to_physical([*b.mean(axis=0), k])
                d = pa - pb
                inplane.append(float(np.linalg.norm(d - normal * (d @ normal))))
        # volumes, each with the geometry of the grid the mask lives on
        for key, value in (("lv", LV), ("rv", RV)):
            vm, vn = volumes(lab_model, model.spacing, value), volumes(lab_native, native.spacing, value)
            ed_m, es_m, ed_n, es_n = int(np.argmax(vm)), int(np.argmin(vm)), int(np.argmax(vn)), int(np.argmin(vn))
            vol_rows.append({"model": name, "structure": key.upper(),
                             "prediction_grid_edv_ml": round(float(vm[ed_m]), 1), "prediction_grid_esv_ml": round(float(vm[es_m]), 1),
                             "prediction_grid_ef_percent": round(ejection_fraction(float(vm[ed_m]), float(vm[es_m])), 1),
                             "prediction_grid_ed_phase": ed_m, "prediction_grid_es_phase": es_m,
                             "restored_scan_grid_edv_ml": round(float(vn[ed_n]), 1), "restored_scan_grid_esv_ml": round(float(vn[es_n]), 1),
                             "restored_scan_grid_ef_percent": round(ejection_fraction(float(vn[ed_n]), float(vn[es_n])), 1),
                             "restored_scan_grid_ed_phase": ed_n, "restored_scan_grid_es_phase": es_n,
                             "edv_difference_percent": round(100 * (float(vn[ed_n]) - float(vm[ed_m])) / float(vm[ed_m]), 1),
                             "esv_difference_percent": round(100 * (float(vn[es_n]) - float(vm[es_m])) / float(vm[es_m]), 1)})  # fmt: skip
        for p in prov:
            z, k = p["native_slice"], p["source_slice"]
            for tag, t in (("ED", t_ed), ("ES", t_es)):
                area_rows.append({"model": name, "phase": tag, "native_slice": z, "source_model_slice": k, "offset_mm": None if p["offset_mm"] is None else round(p["offset_mm"], 2),
                                  "lv_area_restored_mm2": round(float((lab_native[:, :, z, t] == LV).sum() * native.spacing[0] * native.spacing[1]), 1),
                                  "lv_area_source_slice_mm2": None if k is None else round(float((lab_model[:, :, k, t] == LV).sum() * model.spacing[0] * model.spacing[1]), 1)})  # fmt: skip
        checks["models"][name] = {
            "model_grid": mg, "z_flip_for_model": flip_z,
            "model_grid_header_vs_recorded": grid_diff(grid_model_hdr, model), "native_mask_header_vs_native_grid": grid_diff(grid_native_hdr, native),
            "axes_parallel_to_native": bool(np.allclose(model.matrix(), native.matrix(), atol=1e-6)),
            "window_first_voxel_in_native_index_xy": [float(win0[0]), float(win0[1])],
            "window_extent_native_index_xy": [float(v) for v in native.physical_to_index(model.index_to_physical([model.size[0] - 1.0, model.size[1] - 1.0, 0.0]))[:2]],
            "slab_overhang_low_high_mm": [round(lo, 3), round(hi, 3)],
            "labels_in_last_model_slice_any_phase": bool(lab_model[:, :, -1].any()), "labels_in_first_model_slice_any_phase": bool(lab_model[:, :, 0].any()),
            "max_abs_through_plane_offset_mm": max(abs(p["offset_mm"]) for p in prov if p["offset_mm"] is not None),
            "near_tie_native_slices": [p["native_slice"] for p in prov if p["near_tie"]],
            "copied_native_slices": [p["native_slice"] for p in prov if p["copy_of_previous"]],
            "cached_native_mask_equals_corrected_restoration": bool(not diff_new.any()),
            "voxels_differing_from_corrected_restoration": int(diff_new.sum()),
            "cached_native_mask_equals_previous_method_recomputed": bool(np.array_equal(lab_native, restored_old)),
            "native_slices_with_mixed_sources_in_cache": sorted(set(mixed)),
            "in_plane_centroid_distance_native_vs_source_slice_mm_max": max(inplane) if inplane else None,
            "alignment_contrast": align,
        }  # fmt: skip

    for fname, rows in (("restoration_provenance.csv", prov_rows), ("volumes_by_grid.csv", vol_rows), ("lv_area_restored_vs_source_slice.csv", area_rows)):
        with (out / fname).open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    # ---- 5. three orthogonal views ------------------------------------------------------------
    name = args.figure_model
    lab_native, lab_model, model = cached[name]
    fn = manifest["models"][name]["function"]["lv"]
    prov = restoration_provenance(native, model)
    nrm = native.matrix()[:, 2]
    n_fine = int(round(native.size[2] * native.spacing[2])) + 8
    fine = Grid(tuple(float(v) for v in native.index_to_physical([0.0, 0.0, -0.5]) + nrm * 0.5), (native.spacing[0], native.spacing[1], 1.0), native.direction, (*native.size[:2], n_fine))

    def to_fine(vol, grid, interp):
        return from_sitk(sitk.Resample(to_sitk(vol, grid), fine.size, sitk.Transform(), interp, fine.origin, fine.spacing, fine.direction, 0, sitk.sitkFloat32))

    for tag, t in (("ED", fn["ed_phase"]), ("ES", fn["es_phase"])):
        img_f = to_fine(arr_nii[..., t].astype(np.float32), native, sitk.sitkNearestNeighbor)
        nat_f = to_fine(lab_native[..., t].astype(np.float32), native, sitk.sitkNearestNeighbor)
        mod_f = to_fine(lab_model[..., t].astype(np.float32), model, sitk.sitkNearestNeighbor)
        c = np.argwhere(np.isin(lab_native[..., t], (LV, MYO))).mean(axis=0)
        cx, cy = int(round(c[0])), int(round(c[1]))
        lo_, hi_ = np.percentile(arr_nii[..., t], [1, 99.5])
        labelled = [z for z in range(native.size[2]) if (lab_native[:, :, z, t] == LV).any()]
        picks = [labelled[0] if len(labelled) == 1 else labelled[1], labelled[len(labelled) // 2], labelled[-1]]
        fig = plt.figure(figsize=(15, 14.5), facecolor="black")
        gs = fig.add_gridspec(3, 3, left=0.04, right=0.99, top=0.90, bottom=0.085, hspace=0.22, wspace=0.06)
        half = 60.0 / native.spacing[0]
        for j, z in enumerate(picks):
            ax = fig.add_subplot(gs[0, j])
            ax.imshow(arr_nii[:, :, z, t].T, cmap="gray", vmin=lo_, vmax=hi_, interpolation="bilinear")
            for value_set, lw in (((LV,), 1.4), ((LV, MYO), 1.4), ((RV,), 1.0)):
                msk = np.isin(lab_native[:, :, z, t], value_set)
                if msk.any():
                    ax.contour(msk.T.astype(float), levels=[0.5], colors=[RESTORED], linewidths=lw)
            ax.set_xlim(c[0] - half, c[0] + half)
            ax.set_ylim(c[1] + half, c[1] - half)
            ax.axis("off")
            p = prov[z]
            where = "apical end" if j == 0 else ("mid" if j == 1 else "basal end")
            ax.set_title(f"In-plane (short-axis), scan slice {z} ({where})\noutline was predicted {abs(p['offset_mm']):.0f} mm away"
                         + (" - copy of the previous slice" if p["copy_of_previous"] else ""), color="white", fontsize=10.5)  # fmt: skip
        for row, (axis_name, sl_img, sl_nat, sl_mod, extent_mm, c_line) in enumerate((
            ("Through-plane reformat A (along image x, through the LV centre)", img_f[:, cy, :], nat_f[:, cy, :], mod_f[:, cy, :], native.size[0] * native.spacing[0], c[0] * native.spacing[0]),
            ("Through-plane reformat B (along image y, through the LV centre)", img_f[cx, :, :], nat_f[cx, :, :], mod_f[cx, :, :], native.size[1] * native.spacing[1], c[1] * native.spacing[1]),
        ), start=1):  # fmt: skip
            ax = fig.add_subplot(gs[row, :])
            ext = (0, extent_mm, n_fine, 0)
            ax.imshow(sl_img.T, cmap="gray", vmin=lo_, vmax=hi_, extent=ext, aspect="equal", interpolation="nearest")
            xs = (np.arange(sl_img.shape[0]) + 0.5) * extent_mm / sl_img.shape[0]
            zs = np.arange(n_fine) + 0.5
            for value_set in ((LV,), (LV, MYO)):
                for data, colour, style in ((sl_nat, RESTORED, "solid"), (sl_mod, PREDICTED, "dashed")):
                    msk = np.isin(np.rint(data).astype(int), value_set)
                    if msk.any():
                        ax.contour(xs, zs, msk.T.astype(float), levels=[0.5], colors=[colour], linewidths=1.5, linestyles=style)
            ax.set_xlim(c_line - 70, c_line + 70)
            ax.set_ylim(n_fine, 0)
            ax.axhline(native.size[2] * native.spacing[2], color="#ff6b6b", linewidth=1.0, linestyle=":")
            ax.set_ylabel("Distance along the stack (mm)\n0 = apical end of the scanned stack", color="white", fontsize=9.5)
            ax.set_xlabel("In-plane position (mm)", color="white", fontsize=9.5)
            ax.tick_params(colors="#bbbbbb", labelsize=8)
            ax.set_title(axis_name, color="white", fontsize=11)
        fig.suptitle(f"{case}, series {series}, {tag} (time frame {t}), model {name}: where each outline was predicted vs where it is drawn", color="white", fontsize=13.5, y=0.965)
        fig.text(0.5, 0.012, "Dashed cyan: the model's prediction at its true position (model slices). Solid orange: the same prediction after restoration to the scan slices.\n"
                 "Background: scan slices shown as blocks of their true thickness, not interpolated. Red dotted line: end of the scanned stack.\n"
                 "The stack is oblique, so these are in-plane and through-plane views, not true axial/coronal/sagittal. Research estimate, not clinically validated.",
                 color="#bbbbbb", fontsize=9, ha="center")  # fmt: skip
        fig.savefig(out / f"three_views_{tag}_{name}.png", dpi=130, facecolor="black")
        plt.close(fig)

    report["outputs"] = sorted(p.name for p in out.iterdir()) + ["geometry_report.json"]
    (out / "geometry_report.json").write_text(json.dumps(report, indent=1, default=float))
    print(out.relative_to(ROOT).as_posix())
    print(json.dumps({k: v for k, v in sg.items() if k not in ("slice_positions_along_normal_mm_relative",)}, indent=1, default=float))
    for name in models:
        cm = checks["models"][name]
        print(name, json.dumps({k: v for k, v in cm.items() if k not in ("alignment_contrast", "model_grid")}, default=float))
        for key in ("model_grid_ED", "model_grid_ES", "native_grid_ED", "native_grid_ES"):
            a = cm["alignment_contrast"][key]
            print("  ", key, "as stored %.3f" % a["as_stored"], "best shifted", a["best_shifted"], "stored is best:", a["as_stored_is_best"])
        print("   native per-slice contrast ED", [None if v is None else round(v, 2) for v in cm["alignment_contrast"]["native_per_slice_contrast_ED"]])
        print("   model  per-slice contrast ED", [None if v is None else round(v, 2) for v in cm["alignment_contrast"]["model_per_slice_contrast_ED"]])
    for r in vol_rows:
        print(r)


if __name__ == "__main__":
    main()
