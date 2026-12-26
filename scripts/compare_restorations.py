"""Compare three versions of the same predictions at identical ED/ES phases:
  A. model-grid masks (the prediction, 1 x 1 x 10 mm),
  B. previous nearest-neighbour restoration to the scan grid,
  C. probability restoration to the scan grid (interpolated prediction).
Differences are restoration sensitivity, not accuracy. No model is run.

    "$PY" -I scripts/compare_restorations.py --v2 runs/<v2 folder>
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import SimpleITK as sitk  # noqa: E402
from scipy import ndimage  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.convert import Grid, from_sitk, to_sitk  # noqa: E402
from cinepipe.measure import LV, MYO, RV, dice, ejection_fraction  # noqa: E402

C_MODEL, C_NN, C_PROB = "#40e0ff", "#ffb000", "#ff5fd2"  # A, B, C
INK, MUTED = "#222222", "#666666"
STRUCT = ((LV, "lv_cavity"), (MYO, "lv_myocardium"), (RV, "rv_cavity"))


def read_xyzt(path: Path) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(path))))


def vol_ml(lab_xyz: np.ndarray, spacing, value: int) -> float:
    return float((lab_xyz == value).sum() * np.prod(spacing) / 1000.0)


def mean_contour_distance_mm(a: np.ndarray, b: np.ndarray, spacing_xy) -> float | None:
    """Symmetric mean distance between the borders of two 2D masks (mm); None if either is empty."""
    if not a.any() or not b.any():
        return None
    ea, eb = a & ~ndimage.binary_erosion(a), b & ~ndimage.binary_erosion(b)
    da, db = ndimage.distance_transform_edt(~ea, sampling=spacing_xy), ndimage.distance_transform_edt(~eb, sampling=spacing_xy)
    return float(0.5 * (db[ea].mean() + da[eb].mean()))


def coverage(lab_xyz: np.ndarray, value: int, centre_mm) -> dict:
    zs = np.flatnonzero((lab_xyz == value).any(axis=(0, 1)))
    if len(zs) == 0:
        return {"slices": [], "first_mm": None, "last_mm": None, "n": 0}
    return {"slices": [int(z) for z in zs], "first_mm": float(centre_mm(zs[0])), "last_mm": float(centre_mm(zs[-1])), "n": int(len(zs)),
            "gaps": sorted(set(range(int(zs[0]), int(zs[-1]) + 1)) - set(int(z) for z in zs))}  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v2", required=True, type=Path)
    ap.add_argument("--figure-model", default="mnms_sax_0")
    args = ap.parse_args()
    v2 = args.v2 if args.v2.is_absolute() else ROOT / args.v2
    man = json.loads((v2 / "manifest.json").read_text())
    src = ROOT / man["source_run"]
    src_man = json.loads((src / "manifest.json").read_text())
    conv = man["conversion"]
    case, series = man["case"], man["series"]
    export = Path(conv["source"]).parts[2]
    native = Grid(tuple(conv["native_grid"]["origin"]), tuple(conv["native_grid"]["spacing"]), tuple(conv["native_grid"]["direction"]), tuple(conv["native_grid"]["size"]))
    image = read_xyzt(ROOT / "data/processed" / export / case / f"S{series}" / "sax_native.nii.gz").astype(np.float32)
    out = v2 / "restoration_comparison"
    out.mkdir(exist_ok=True)
    dz_n = native.spacing[2]
    # position along the stack, mm from the apical-end edge of the scanned slab (scan slice z centre = dz/2 + z*dz)
    pos_native = lambda z: dz_n / 2 + z * dz_n  # noqa: E731

    vol_rows, slice_rows, cov_rows = [], [], []
    report = {"disclaimer": DISCLAIMER, "note": "Differences between A, B and C are restoration sensitivity. None has been validated against expert contours.", "models": {}}
    data = {}
    for name, rec in man["models"].items():
        grid = Grid(tuple(rec["model_grid"]["origin"]), tuple(rec["model_grid"]["spacing"]), tuple(rec["model_grid"]["direction"]), tuple(rec["model_grid"]["size"]))
        a = read_xyzt(v2 / name / "mask_model_grid.nii.gz").astype(np.uint8)
        a_prev = read_xyzt(src / name / "mask_model_grid.nii.gz").astype(np.uint8)
        b = read_xyzt(src / name / "mask_native.nii.gz").astype(np.uint8)
        c = read_xyzt(v2 / name / "mask_scan_grid_prob_restored.nii.gz").astype(np.uint8)
        data[name] = (a, b, c, grid)
        prov = rec["restoration"]["provenance_nearest_model_slice"]
        ci0 = prov[0]["source_index_continuous"]
        pos_model = lambda k, ci0=ci0, g=grid: dz_n / 2 + (k - ci0) * g.spacing[2]  # noqa: E731
        fn = src_man["models"][name]["function"]
        phases = {"lv": (fn["lv"]["ed_phase"], fn["lv"]["es_phase"]), "rv": (fn["rv"]["ed_phase"], fn["rv"]["es_phase"])}
        m_rep = {"phases_from_original_run": phases, "model_grid_mask_equal_to_previous_at_these_phases": {}}
        for key, value in (("lv", LV), ("rv", RV)):
            ed, es = phases[key]
            m_rep["model_grid_mask_equal_to_previous_at_these_phases"][key] = bool(np.array_equal(a[..., ed], a_prev[..., ed]) and np.array_equal(a[..., es], a_prev[..., es]))
            own = {}
            for tag, lab, sp in (("A_model_grid", a, grid.spacing), ("B_nearest_neighbour_scan_grid", b, native.spacing), ("C_probability_restored_scan_grid", c, native.spacing)):
                edv, esv = vol_ml(lab[..., ed], sp, value), vol_ml(lab[..., es], sp, value)
                curve = (lab == value).sum(axis=(0, 1, 2)) * float(np.prod(sp)) / 1000.0
                own[tag] = (int(np.argmax(curve)), int(np.argmin(curve)))
                vol_rows.append({"model": name, "ventricle": key.upper() + (" (provisional)" if key == "rv" else ""), "output": tag,
                                 "ed_phase": ed, "es_phase": es, "edv_ml": round(edv, 1), "esv_ml": round(esv, 1), "sv_ml": round(edv - esv, 1),
                                 "ef_percent": round(ejection_fraction(edv, esv), 1) if edv > 0 and 0 <= esv <= edv else None,
                                 "own_max_volume_phase": own[tag][0], "own_min_volume_phase": own[tag][1]})  # fmt: skip
            m_rep[f"{key}_phase_each_output_would_select"] = own
        # contour changes B vs C and per-slice profile, at the LV phases
        contour = {}
        for tag, t in (("ED", phases["lv"][0]), ("ES", phases["lv"][1])):
            contour[tag] = {"dice_B_vs_C": {nm: dice(b[..., t] == v, c[..., t] == v) for v, nm in STRUCT},
                            "voxels_differing_B_vs_C": int((b[..., t] != c[..., t]).sum())}  # fmt: skip
            for z in range(native.size[2]):
                p = prov[z]
                row = {"model": name, "phase": tag, "scan_slice": z, "position_mm": round(pos_native(z), 1),
                       "nearest_model_slice": p["source_slice"], "distance_to_nearest_model_slice_mm": None if p["offset_mm"] is None else round(abs(p["offset_mm"]), 1),
                       "midway_between_model_slices": p["near_tie"], "copy_under_nearest_neighbour": p["copy_of_previous"]}  # fmt: skip
                for v, nm in STRUCT:
                    row[f"{nm}_area_B_mm2"] = round(float((b[:, :, z, t] == v).sum() * native.spacing[0] * native.spacing[1]), 1)
                    row[f"{nm}_area_C_mm2"] = round(float((c[:, :, z, t] == v).sum() * native.spacing[0] * native.spacing[1]), 1)
                row["lv_cavity_dice_B_vs_C"] = dice(b[:, :, z, t] == LV, c[:, :, z, t] == LV)
                d = mean_contour_distance_mm(b[:, :, z, t] == LV, c[:, :, z, t] == LV, native.spacing[:2])
                row["lv_cavity_mean_contour_distance_B_vs_C_mm"] = None if d is None else round(d, 2)
                row["C_identical_to_previous_slice"] = bool(z > 0 and c[:, :, z, t].any() and np.array_equal(c[:, :, z, t], c[:, :, z - 1, t]))
                row["B_identical_to_previous_slice"] = bool(z > 0 and b[:, :, z, t].any() and np.array_equal(b[:, :, z, t], b[:, :, z - 1, t]))
                slice_rows.append(row)
            for v, nm in STRUCT:
                for otag, lab, cm in (("A_model_grid", a, pos_model), ("B_nearest_neighbour_scan_grid", b, pos_native), ("C_probability_restored_scan_grid", c, pos_native)):
                    cv = coverage(lab[..., t], v, cm)
                    sp = grid.spacing[2] if otag.startswith("A") else dz_n
                    cov_rows.append({"model": name, "phase": tag, "structure": nm, "output": otag, "labelled_slices": " ".join(map(str, cv["slices"])), "n_slices": cv["n"],
                                     "apical_most_slice_centre_mm": None if cv["first_mm"] is None else round(cv["first_mm"], 1),
                                     "basal_most_slice_centre_mm": None if cv["last_mm"] is None else round(cv["last_mm"], 1),
                                     "extent_mm_slices_x_spacing": round(cv["n"] * sp, 1), "unlabelled_slices_inside_range": " ".join(map(str, cv.get("gaps", []))),
                                     "label_on_first_slice_of_grid": bool(cv["slices"] and cv["slices"][0] == 0),
                                     "label_on_last_slice_of_grid": bool(cv["slices"] and cv["slices"][-1] == lab.shape[2] - 1)})  # fmt: skip
        m_rep["contour_change_B_vs_C_at_lv_phases"] = contour
        report["models"][name] = m_rep

    for fname, rows in (("volumes_three_outputs.csv", vol_rows), ("per_slice_B_vs_C.csv", slice_rows), ("coverage.csv", cov_rows)):
        with (out / fname).open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    # ---- figure 1: LV cavity area along the stack, three outputs, all models -------------------
    fig, axes = plt.subplots(2, len(data), figsize=(5.2 * len(data), 7.4), sharex=True, sharey="row")
    for j, (name, (a, b, c, grid)) in enumerate(data.items()):
        prov = man["models"][name]["restoration"]["provenance_nearest_model_slice"]
        ci0 = prov[0]["source_index_continuous"]
        fn = src_man["models"][name]["function"]["lv"]
        for i, (tag, t) in enumerate((("End-diastole", fn["ed_phase"]), ("End-systole", fn["es_phase"]))):
            ax = axes[i, j]
            xm = [dz_n / 2 + (k - ci0) * grid.spacing[2] for k in range(grid.size[2])]
            xn = [pos_native(z) for z in range(native.size[2])]
            ax.plot(xm, (a[..., t] == LV).sum(axis=(0, 1)) * grid.spacing[0] * grid.spacing[1], color=C_MODEL, lw=1.6, ls="--", marker="s", ms=6, label="A. Model grid (10 mm slices)")
            ax.plot(xn, (b[..., t] == LV).sum(axis=(0, 1)) * native.spacing[0] * native.spacing[1], color=C_NN, lw=1.6, marker="o", ms=6, label="B. Nearest neighbour on scan slices")
            ax.plot(xn, (c[..., t] == LV).sum(axis=(0, 1)) * native.spacing[0] * native.spacing[1], color=C_PROB, lw=1.8, marker="D", ms=5, label="C. Probability restored on scan slices")
            for p in prov:
                if p["copy_of_previous"]:
                    ax.axvline(pos_native(p["native_slice"]), color="#bbbbbb", lw=0.8, ls=":")
            ax.axvline(native.size[2] * dz_n, color="#d04040", lw=0.9, ls=":")
            ax.set_title(f"{name} - {tag} (frame {t})", fontsize=10, color=INK)
            ax.grid(axis="y", color="#e6e6e6", lw=0.7)
            ax.set_axisbelow(True)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            ax.tick_params(labelsize=8, colors=MUTED)
            if j == 0:
                ax.set_ylabel("LV cavity area (mm²)", fontsize=9, color=INK)
            if i == 1:
                ax.set_xlabel("Position along the stack (mm from the apical end)", fontsize=9, color=INK)
    handles, labels_ = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels_, fontsize=8.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncols=3)
    fig.suptitle(f"{case}, series {series}: LV cavity area per slice from the same prediction, three ways of placing it", fontsize=12, color=INK, y=0.985)
    fig.text(0.5, 0.008, "Grey dotted lines: scan slices that are copies of their neighbour under nearest neighbour. Red dotted line: end of the scanned stack.\n"
             "Differences show sensitivity to the restoration method, not accuracy. Research estimate, not clinically validated.", ha="center", fontsize=8, color=MUTED)  # fmt: skip
    fig.tight_layout(rect=(0, 0.045, 1, 0.92))
    fig.savefig(out / "lv_area_along_stack_three_outputs.png", dpi=140, facecolor="white")
    plt.close(fig)

    # ---- figure 2: through-plane views with the three outputs ----------------------------------
    name = args.figure_model
    a, b, c, grid = data[name]
    fn = src_man["models"][name]["function"]["lv"]
    nrm = native.matrix()[:, 2]
    n_fine = int(round(native.size[2] * dz_n)) + 8
    fine = Grid(tuple(float(v) for v in native.index_to_physical([0.0, 0.0, -0.5]) + nrm * 0.5), (native.spacing[0], native.spacing[1], 1.0), native.direction, (*native.size[:2], n_fine))

    def to_fine(vol, g):
        return from_sitk(sitk.Resample(to_sitk(vol.astype(np.float32), g), fine.size, sitk.Transform(), sitk.sitkNearestNeighbor, fine.origin, fine.spacing, fine.direction, 0, sitk.sitkFloat32))

    for tag, t in (("ED", fn["ed_phase"]), ("ES", fn["es_phase"])):
        img_f, a_f, b_f, c_f = to_fine(image[..., t], native), to_fine(a[..., t], grid), to_fine(b[..., t], native), to_fine(c[..., t], native)
        ctr = np.argwhere(np.isin(c[..., t], (LV, MYO))).mean(axis=0)
        cx, cy = int(round(ctr[0])), int(round(ctr[1]))
        lo_, hi_ = np.percentile(image[..., t], [1, 99.5])
        fig, axes = plt.subplots(2, 1, figsize=(13, 12.5), facecolor="black")
        for ax, (title, sl, sa, sb, sc, extent_mm, c_line) in zip(axes, (
            ("Through-plane view A (along image x, through the LV centre)", img_f[:, cy, :], a_f[:, cy, :], b_f[:, cy, :], c_f[:, cy, :], native.size[0] * native.spacing[0], ctr[0] * native.spacing[0]),
            ("Through-plane view B (along image y, through the LV centre)", img_f[cx, :, :], a_f[cx, :, :], b_f[cx, :, :], c_f[cx, :, :], native.size[1] * native.spacing[1], ctr[1] * native.spacing[1]),
        )):  # fmt: skip
            ax.imshow(sl.T, cmap="gray", vmin=lo_, vmax=hi_, extent=(0, extent_mm, n_fine, 0), aspect="equal", interpolation="nearest")
            xs, zs = (np.arange(sl.shape[0]) + 0.5) * extent_mm / sl.shape[0], np.arange(n_fine) + 0.5
            for value_set in ((LV,), (LV, MYO)):
                for dat, colour, style, lw in ((sa, C_MODEL, "dashed", 1.3), (sb, C_NN, "solid", 1.2), (sc, C_PROB, "solid", 1.8)):
                    msk = np.isin(np.rint(dat).astype(int), value_set)
                    if msk.any():
                        ax.contour(xs, zs, msk.T.astype(float), levels=[0.5], colors=[colour], linewidths=lw, linestyles=style)
            ax.set_xlim(c_line - 70, c_line + 70)
            ax.set_ylim(n_fine, 0)
            ax.axhline(native.size[2] * dz_n, color="#ff6b6b", lw=1.0, ls=":")
            ax.set_ylabel("Position along the stack (mm)\n0 = apical end of the scanned stack", color="white", fontsize=9.5)
            ax.set_xlabel("In-plane position (mm)", color="white", fontsize=9.5)
            ax.tick_params(colors="#bbbbbb", labelsize=8)
            ax.set_title(title, color="white", fontsize=11)
        fig.suptitle(f"{case}, series {series}, {tag} (frame {t}), model {name}: LV cavity and outer wall, three placements of one prediction", color="white", fontsize=13, y=0.975)
        fig.text(0.5, 0.012, "Dashed cyan: A, the prediction on the model grid (10 mm slices). Orange: B, nearest-neighbour restoration. Pink: C, probability restoration (interpolated).\n"
                 "Background: scan slices as blocks of their true thickness. Red dotted line: end of the scanned stack. C is still an interpolated 10 mm prediction,\n"
                 "not anatomy at the scan's slice resolution. Research estimate, not clinically validated.", color="#bbbbbb", fontsize=9, ha="center")  # fmt: skip
        fig.subplots_adjust(left=0.09, right=0.98, top=0.92, bottom=0.11, hspace=0.2)
        fig.savefig(out / f"through_plane_three_outputs_{tag}_{name}.png", dpi=130, facecolor="black")
        plt.close(fig)

    (out / "comparison.json").write_text(json.dumps(report, indent=1, default=float))
    print(out.relative_to(ROOT).as_posix())
    for r in vol_rows:
        print(r["model"], r["ventricle"], r["output"][:1], r["ed_phase"], r["es_phase"], r["edv_ml"], r["esv_ml"], r["ef_percent"], "own phases", r["own_max_volume_phase"], r["own_min_volume_phase"])
    for name in data:
        print(name, json.dumps(report["models"][name]["contour_change_B_vs_C_at_lv_phases"], default=float))
        print("   equal to previous at reference phases:", report["models"][name]["model_grid_mask_equal_to_previous_at_these_phases"])
    for r in slice_rows:
        if r["model"] == args.figure_model:
            print(r["phase"], r["scan_slice"], r["distance_to_nearest_model_slice_mm"], "LV B/C", r["lv_cavity_area_B_mm2"], r["lv_cavity_area_C_mm2"], "RV B/C", r["rv_cavity_area_B_mm2"], r["rv_cavity_area_C_mm2"],
                  "dist", r["lv_cavity_mean_contour_distance_B_vs_C_mm"], "C copy" if r["C_identical_to_previous_slice"] else "", "B copy" if r["B_identical_to_previous_slice"] else "")
    for r in cov_rows:
        if r["model"] == args.figure_model:
            print(r["phase"], r["structure"], r["output"][:1], r["labelled_slices"], "| gaps:", r["unlabelled_slices_inside_range"], "| first/last grid slice:", r["label_on_first_slice_of_grid"], r["label_on_last_slice_of_grid"])


if __name__ == "__main__":
    main()
