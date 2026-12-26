"""Measurement and clinician-review outputs for a probability-restored case run (v2 folder).

Provisional scan-grid results (probability restoration) with model-grid measurements alongside.
Neither has been validated against expert contours. No model is run.

    "$PY" -I scripts/review_case.py --v2 runs/<v2 folder>
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import imageio.v2 as imageio  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import SimpleITK as sitk  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from scipy import ndimage  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
from cinepipe.measure import LV, MYO, RV, dice, ejection_fraction, stack_flags  # noqa: E402
from cinepipe.regions import (  # noqa: E402
    AHA_NUMBER,
    RING_CLOSED_FRACTION,
    assign_levels,
    cavity_diameters,
    establish_orientation,
    radial_profile,
    ray_u,
    region_layout,
    region_values,
    regions_for_level,
    rv_insertions,
    theta_of_u,
)
from cinepipe.viz import LABEL_COLOURS, LABEL_HEX  # noqa: E402

INK, MUTED, WARN_FILL, WARN_EDGE = "#1c1c1c", "#5f5f5f", "#fff3d6", "#d98a00"
MODEL_COLOURS = ("#7a4fd1", "#d6492a", "#3a3a3a")
MODEL_STYLES = ("o", "s", "D")
HALF_MM = 62.0
ED, ES = "end-diastole", "end-systole"
LEVEL_MIDWAY = "midway between two model slices (interpolated outline unstable; no regional analysis)"


def read_xyzt(path: Path) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(path))))


def f(v, nd=1, unit=""):
    return "n/a" if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:,.{nd}f}{unit}"


def pct_change(a, b):
    return None if a is None or b is None or a <= 0 else 100.0 * (b - a) / a


def curves(lab: np.ndarray, spacing) -> dict:
    k = float(np.prod(spacing)) / 1000.0
    return {"lv": (lab == LV).sum(axis=(0, 1, 2)) * k, "rv": (lab == RV).sum(axis=(0, 1, 2)) * k, "myo": (lab == MYO).sum(axis=(0, 1, 2)) * k}


def function_at(curve: np.ndarray, ed: int, es: int) -> dict:
    edv, esv = float(curve[ed]), float(curve[es])
    ok = edv > 0 and 0 <= esv <= edv
    return {"ed_phase": int(ed), "es_phase": int(es), "edv_ml": edv, "esv_ml": esv, "sv_ml": edv - esv, "ef_percent": ejection_fraction(edv, esv) if ok else None}


def analyse_slice(lab_xy: np.ndarray, grid: Grid, z: int) -> dict:
    sx, sy = grid.spacing[0], grid.spacing[1]
    px = sx * sy
    m = {"lv_cavity_mm2": float((lab_xy == LV).sum() * px), "lv_myocardium_mm2": float((lab_xy == MYO).sum() * px), "rv_cavity_mm2": float((lab_xy == RV).sum() * px),
         "profile": None, "insertions": None, "own_orientation": None, "flags": []}  # fmt: skip
    if not (lab_xy == LV).any():
        m["flags"].append("no LV cavity outlined")
        return m
    prof = radial_profile(lab_xy, (sx, sy))
    if prof is None:
        m["flags"].append("cavity centre lies outside the cavity outline; radial measurements not possible")
        return m
    m["profile"] = prof
    m["ring_valid_fraction"] = prof["ring_valid_fraction"]
    if prof["ring_valid_fraction"] < RING_CLOSED_FRACTION:
        m["flags"].append(f"wall ring open on {100 * (1 - prof['ring_valid_fraction']):.0f}% of the circumference")
    ins = rv_insertions(prof)
    m["insertions"] = ins
    if ins is not None:
        m["own_orientation"] = establish_orientation(prof, ins, lab_xy, grid, z)
    return m


def finish_slice(m: dict, level: str, orientation: dict | None, note: str | None) -> None:
    """Apply the level's regional layout with the orientation to use."""
    m["orientation"] = orientation
    m["orientation_note"] = note
    m["regions"], m["diameters"], m["mean_wall_thickness_mm"] = None, {"axis_through_mid_septum_mm": None, "perpendicular_axis_mm": None}, None
    prof = m["profile"]
    if prof is None:
        return
    if note:
        m["flags"].append(note)
    m["diameters"] = cavity_diameters(prof, orientation)
    if prof["ring_valid_fraction"] >= 0.8:
        m["mean_wall_thickness_mm"] = float(np.nanmean(prof["thickness_mm"]))
    n = regions_for_level(level)
    if n is None:
        return
    layout = region_layout(n, orientation)
    m["regions"] = region_values(prof, layout, orientation)
    missing = [r["code"] for r in m["regions"] if r["thickness_mm"] is None]
    if missing:
        m["flags"].append("wall thickness not measurable in " + ", ".join(missing))


# ------------------------------------------------------------------------------------------ figures
def draw_model_panel(ax, img, lab, m, spacing, window, centre, show_regions=True):
    sx, sy = spacing[0], spacing[1]
    ax.imshow(img.T, cmap="gray", vmin=window[0], vmax=window[1], interpolation="bilinear")
    if lab is not None:
        for mask, colour in ((np.isin(lab, (LV, MYO)), LABEL_HEX[MYO]), (lab == LV, LABEL_HEX[LV]), (lab == RV, LABEL_HEX[RV])):
            if mask.any():
                ax.contour(mask.T.astype(float), levels=[0.5], colors=[colour], linewidths=1.3)
        prof = None if m is None else m["profile"]
        if prof is not None and show_regions and m.get("regions"):
            o = m["orientation"]
            th = prof["theta_deg"]
            k_of = lambda a: int(np.argmin(np.abs(((th - a + 180) % 360) - 180)))  # noqa: E731
            pt = lambda k, r: (prof["centre_mm"] + r * prof["dirs"][k]) / np.array([sx, sy])  # noqa: E731
            for reg in m["regions"]:
                k = k_of(theta_of_u(reg["u_start"], o))
                if np.isfinite(prof["endo_mm"][k]) and np.isfinite(prof["thickness_mm"][k]):
                    p0, p1 = pt(k, prof["endo_mm"][k]), pt(k, prof["endo_mm"][k] + prof["thickness_mm"][k] + 1.5)
                    ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color="white", lw=0.9, ls=":")
                km = k_of(theta_of_u(reg["u_mid"], o))
                r_out = (prof["endo_mm"][km] if np.isfinite(prof["endo_mm"][km]) else 15.0) + (prof["thickness_mm"][km] if np.isfinite(prof["thickness_mm"][km]) else 8.0) + 6.0
                p = pt(km, r_out)
                ax.text(p[0], p[1], reg["code"], color="white", fontsize=8.5, ha="center", va="center", fontweight="bold",
                        bbox={"facecolor": "black", "edgecolor": "none", "alpha": 0.55, "pad": 1.2})  # fmt: skip
        own = None if m is None else m.get("own_orientation")
        if own is not None:
            for key, marker in (("anterior_point_index_xy", "^"), ("inferior_point_index_xy", "v")):
                ax.plot(*own[key], marker=marker if own["verified"] else "o", color="white", ms=6, mec="black", mew=0.8, ls="none")
    ax.set_xlim(centre[0] - HALF_MM / sx, centre[0] + HALF_MM / sx)
    ax.set_ylim(centre[1] + HALF_MM / sy, centre[1] - HALF_MM / sy)
    ax.set_xticks([])
    ax.set_yticks([])


def table(ax, rows, col_labels, col_widths, title, fontsize=8.6, first_col_left=True, scale=1.32, header_height=1.7):
    ax.axis("off")
    ax.set_title(title, color=INK, fontsize=10.5, loc="left", pad=3, fontweight="bold")
    tab = ax.table(cellText=rows, colLabels=col_labels, colWidths=col_widths, loc="upper left", cellLoc="center")
    tab.auto_set_font_size(False)
    tab.set_fontsize(fontsize)
    tab.scale(1, scale)
    for (r_, c_), cell in tab.get_celld().items():
        cell.set_edgecolor("#bdbdbd")
        cell.set_linewidth(0.6)
        cell.set_facecolor("#ececec" if r_ == 0 else ("#ffffff" if r_ % 2 else "#f7f7f7"))
        cell.get_text().set_color(INK)
        if r_ == 0:
            cell.set_height(cell.get_height() * header_height)
            cell.get_text().set_fontweight("bold")
        if c_ == 0 and first_col_left:
            cell._loc = "left"
            cell.set_text_props(ha="left")
    return tab


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v2", required=True, type=Path)
    ap.add_argument("--skip-videos", action="store_true")
    args = ap.parse_args()
    v2 = args.v2 if args.v2.is_absolute() else ROOT / args.v2
    man = json.loads((v2 / "manifest.json").read_text())
    src_man = json.loads((ROOT / man["source_run"] / "manifest.json").read_text())
    conv, case, series = man["conversion"], man["case"], man["series"]
    export = Path(conv["source"]).parts[2]
    native = Grid(tuple(conv["native_grid"]["origin"]), tuple(conv["native_grid"]["spacing"]), tuple(conv["native_grid"]["direction"]), tuple(conv["native_grid"]["size"]))
    image = read_xyzt(ROOT / "data/processed" / export / case / f"S{series}" / "sax_native.nii.gz").astype(np.float32)
    time_ms = np.array(conv["trigger_time_ms_mean_over_slices"], float)
    nz, nt = native.size[2], image.shape[-1]
    slice0_is_apex = conv["slice_order_native"].startswith("apex")
    models = list(man["models"])
    out = v2 / "review"
    (out / "slice_pages").mkdir(parents=True, exist_ok=True)
    (out / "videos").mkdir(exist_ok=True)
    scan, mgrid, mlab, prov = {}, {}, {}, {}
    for name in models:
        rec = man["models"][name]
        scan[name] = read_xyzt(v2 / name / "mask_scan_grid_prob_restored.nii.gz").astype(np.uint8)
        mlab[name] = read_xyzt(v2 / name / "mask_model_grid.nii.gz").astype(np.uint8)
        mgrid[name] = Grid(tuple(rec["model_grid"]["origin"]), tuple(rec["model_grid"]["spacing"]), tuple(rec["model_grid"]["direction"]), tuple(rec["model_grid"]["size"]))
        prov[name] = rec["restoration"]["provenance_nearest_model_slice"]
        if scan[name].shape != image.shape:
            raise SystemExit(f"{name}: scan-grid mask shape differs from the image")

    # ------------------------------------------------------------------ phases
    cur_scan = {n: curves(scan[n], native.spacing) for n in models}
    cur_model = {n: curves(mlab[n], mgrid[n].spacing) for n in models}
    mean_lv = np.mean([cur_scan[n]["lv"] for n in models], axis=0)
    ed_ref, es_ref = int(np.argmax(mean_lv)), int(np.argmin(mean_lv))
    phase_sel = {"reference_rule": "common reference phases = frames with the largest / smallest LV cavity volume averaged over the models (scan-grid, probability-restored masks)",
                 "reference_ed_phase": ed_ref, "reference_es_phase": es_ref, "models": {}}  # fmt: skip
    for n in models:
        orig = src_man["models"][n]["function"]
        sel = {"scan_grid": {k: [int(np.argmax(cur_scan[n][k])), int(np.argmin(cur_scan[n][k]))] for k in ("lv", "rv")},
               "model_grid": {k: [int(np.argmax(cur_model[n][k])), int(np.argmin(cur_model[n][k]))] for k in ("lv", "rv")},
               "original_run_nearest_neighbour": {k: [orig[k]["ed_phase"], orig[k]["es_phase"]] for k in ("lv", "rv")}}  # fmt: skip
        sel["lv_differs_from_reference"] = sel["scan_grid"]["lv"] != [ed_ref, es_ref]
        sel["rv_differs_between_grids_or_runs"] = len({tuple(sel[g]["rv"]) for g in sel if isinstance(sel[g], dict)}) > 1
        phase_sel["models"][n] = sel
    (out / "phase_selection.json").write_text(json.dumps(phase_sel, indent=1))

    # ------------------------------------------------------------------ whole-ventricle summary
    gap = native.spacing[2] - float(conv["slice_thickness_mm"])
    geometry_ok = (not conv.get("flags")) and abs(gap) < 0.05 and nz == conv["n_slices"]
    wv_rows, wv_json = [], {"geometry_gate": {"stack_flags": conv.get("flags"), "slice_spacing_mm": native.spacing[2], "slice_thickness_mm": conv["slice_thickness_mm"],
                                              "gap_mm": gap, "passed": bool(geometry_ok)}, "models": {}}  # fmt: skip
    basal_end = nz - 1 if slice0_is_apex else 0
    apical_end = 0 if slice0_is_apex else nz - 1
    for n in models:
        wv_json["models"][n] = {}
        for grid_tag, lab, cur, sp, g_base, g_apex in (("scan grid (probability restored, provisional)", scan[n], cur_scan[n], native.spacing, basal_end, apical_end),
                                                      ("model grid (prediction)", mlab[n], cur_model[n], mgrid[n].spacing, mlab[n].shape[2] - 1 if slice0_is_apex else 0, 0 if slice0_is_apex else mlab[n].shape[2] - 1)):  # fmt: skip
            for vent, value in (("lv", LV), ("rv", RV)):
                own_ed, own_es = int(np.argmax(cur[vent])), int(np.argmin(cur[vent]))
                for basis, (ed, es) in (("model-specific phases", (own_ed, own_es)), ("common reference phases", (ed_ref, es_ref))):
                    if vent == "rv" and basis.startswith("common"):
                        continue  # the reference phases are defined on the LV
                    fn = function_at(cur[vent], ed, es)
                    flags = []
                    for tag, t in ((ED, ed), (ES, es)):
                        zs = np.flatnonzero((lab[..., t] == value).any(axis=(0, 1)))
                        if len(zs) == 0:
                            flags.append(f"no label at {tag}")
                            continue
                        if g_base in zs:
                            flags.append(f"label reaches the basal-end slice of the grid at {tag} (basal coverage may be incomplete)")
                        if g_apex in zs:
                            flags.append(f"label reaches the apical-end slice of the grid at {tag} (apical coverage may be incomplete)")
                        gaps = sorted(set(range(int(zs[0]), int(zs[-1]) + 1)) - set(int(z) for z in zs))
                        if gaps:
                            flags.append(f"unlabelled slice(s) {gaps} inside the labelled range at {tag}")
                    v = (lab == value).sum(axis=(0, 1, 2)).astype(float)
                    jump = np.abs(np.diff(np.concatenate([v, v[:1]]))).max() / max(v.max(), 1.0)
                    if jump > 0.15:
                        flags.append(f"volume changes by {100 * jump:.0f}% of its maximum between adjacent frames")
                    n_sl = (lab == value).any(axis=(0, 1)).sum(axis=0)
                    if n_sl.max() - n_sl.min() >= 2:
                        flags.append(f"number of labelled slices varies {int(n_sl.min())}-{int(n_sl.max())} over the cycle")
                    if grid_tag.startswith("scan"):
                        mid_z = [p_["native_slice"] for p_ in prov[n] if p_["near_tie"]]
                        if mid_z:
                            flags.append(f"scan slices {mid_z} lie midway between model slices; their labels are unstable blends")
                    blocked = (not geometry_ok) or any("basal-end" in x for x in flags) or fn["ef_percent"] is None
                    status = "unavailable" if blocked else ("provisional (RV segmentation unreliable near the base)" if vent == "rv" else "reported, unvalidated")
                    row = {"model": n, "grid": grid_tag, "ventricle": vent.upper(), "phase_basis": basis, **{k: (round(x, 1) if isinstance(x, float) else x) for k, x in fn.items()},
                           "status": status, "flags": "; ".join(flags)}  # fmt: skip
                    if blocked:
                        for k in ("edv_ml", "esv_ml", "sv_ml", "ef_percent"):
                            row[k] = None
                    wv_rows.append(row)
                    wv_json["models"][n].setdefault(grid_tag, {}).setdefault(vent, {})[basis] = {**fn, "status": status, "flags": flags}
    with (out / "whole_ventricle_summary.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(wv_rows[0]))
        w.writeheader()
        w.writerows(wv_rows)
    with (out / "volume_phase_curve.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["phase", "trigger_time_ms_mean_over_slices"] + [f"{n}|{g}|{k}_ml" for n in models for g in ("scan_grid", "model_grid") for k in ("lv", "rv", "myo")])
        for t in range(nt):
            w.writerow([t, time_ms[t]] + [round(float(c[n][k][t]), 2) for n in models for c in (cur_scan, cur_model) for k in ("lv", "rv", "myo")])

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), facecolor="white")
    for ax, key, title in ((axes[0], "lv", "LV cavity volume"), (axes[1], "rv", "RV cavity volume - PROVISIONAL (segmentation unreliable near the base)")):
        for i, n in enumerate(models):
            ax.plot(time_ms, cur_scan[n][key], color=MODEL_COLOURS[i], lw=2, marker=MODEL_STYLES[i], ms=3.5, label=f"{n} - scan grid (probability restored)")
            ax.plot(time_ms, cur_model[n][key], color=MODEL_COLOURS[i], lw=1.2, ls="--", label=f"{n} - model grid")
        if key == "lv":
            for t, tag in ((ed_ref, "reference end-diastole"), (es_ref, "reference end-systole")):
                ax.axvline(time_ms[t], color="#9a9a9a", lw=0.9, ls=":")
                right = time_ms[t] > 0.7 * time_ms[-1]
                ax.text(time_ms[t], 0.02, f" {tag} \n frame {t} ", transform=ax.get_xaxis_transform(), fontsize=8, color=MUTED, va="bottom", ha="right" if right else "left")
        ax.set_title(title, fontsize=10.5, color=INK, loc="left")
        ax.set_xlabel("Trigger time (ms, mean over slices)", fontsize=9, color=MUTED)
        ax.set_ylabel("Volume (ml)", fontsize=9, color=MUTED)
        ax.set_ylim(0, None)
        ax.grid(axis="y", color="#e6e6e6", lw=0.7)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=8, colors=MUTED)
    handles, labels_ = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels_, fontsize=8, frameon=False, ncols=3, loc="lower center", bbox_to_anchor=(0.5, 0.045))
    fig.suptitle(f"{case}, series {series}: volume over the cardiac cycle, three models, two grids", fontsize=12, color=INK, x=0.02, ha="left")
    fig.text(0.99, 0.01, "Unvalidated research estimates. Frames other than end-diastole/end-systole are less certain. Slices were acquired in separate breath-holds.", fontsize=7.5, color=MUTED, ha="right")
    fig.tight_layout(rect=(0, 0.17, 1, 0.95))
    fig.savefig(out / "volume_phase_curves.png", dpi=140, facecolor="white")
    plt.close(fig)

    # ------------------------------------------------------------------ per-slice analysis at the reference phases
    S = {n: {tag: [analyse_slice(scan[n][:, :, z, t], native, z) for z in range(nz)] for tag, t in ((ED, ed_ref), (ES, es_ref))} for n in models}
    ring_votes = [sum(1 for n in models if (S[n][ED][z]["profile"] is not None and S[n][ED][z]["profile"]["ring_valid_fraction"] >= RING_CLOSED_FRACTION)) for z in range(nz)]
    cav_votes = [sum(1 for n in models if S[n][ED][z]["lv_cavity_mm2"] > 0) for z in range(nz)]
    need = len(models) // 2 + 1
    midway = [z for z in range(nz) if prov[models[0]][z]["near_tie"]]
    levels = assign_levels([v >= need and z not in midway for z, v in enumerate(ring_votes)], [v >= need for v in cav_votes], slice0_is_apex)
    levels = [LEVEL_MIDWAY if (z in midway and cav_votes[z] >= need) else lv for z, lv in enumerate(levels)]
    # how saturated are the cached probabilities? (explains the behaviour of the interpolation)
    saturation = {}
    for n in models:
        pr = np.load(v2 / n / "probabilities_model_grid.npz")["probabilities"][..., ed_ref].astype(np.float32)
        top = np.sort(pr, axis=0)
        lab_any = pr.argmax(axis=0) > 0
        edge = lab_any & ~ndimage.binary_erosion(lab_any, structure=np.ones((3, 3, 1), bool))
        saturation[n] = {"labelled_voxels_with_max_probability_above_0.99": float((top[-1][lab_any] > 0.99).mean()),
                         "labelled_voxels_with_max_probability_below_0.75": float((top[-1][lab_any] < 0.75).mean()),
                         "boundary_voxels_with_max_probability_above_0.99": float((top[-1][edge] > 0.99).mean())}  # fmt: skip
    for n in models:
        for tag in (ED, ES):
            sl = S[n][tag]
            verified = [z for z in range(nz) if sl[z]["own_orientation"] is not None and sl[z]["own_orientation"]["verified"]]
            for z in range(nz):
                own = sl[z]["own_orientation"]
                if own is not None and own["verified"]:
                    finish_slice(sl[z], levels[z], own, None)
                elif verified and sl[z]["profile"] is not None:
                    zd = min(verified, key=lambda q: abs(q - z))
                    donor = {**sl[zd]["own_orientation"], "source": f"slice {zd}"}
                    finish_slice(sl[z], levels[z], donor, f"RV insertion points not established on this slice; region orientation borrowed from slice {zd}")
                elif own is not None:
                    finish_slice(sl[z], levels[z], own, "anatomical orientation NOT established (insertion points ambiguous); neutral region labels")
                else:
                    finish_slice(sl[z], levels[z], None, "no RV insertion points found; neutral region labels" if sl[z]["profile"] is not None else None)
    usable = [z for z in range(nz) if any(scan[n][:, :, z, t].any() for n in models for t in (ed_ref, es_ref))]
    pos_mm = lambda z: native.spacing[2] / 2 + z * native.spacing[2]  # noqa: E731

    slice_rows, region_rows, agree_rows, flag_rows = [], [], [], []
    for z in usable:
        for n in models:
            a, b = S[n][ED][z], S[n][ES][z]
            p = prov[n][z]
            muscle_change = pct_change(a["lv_myocardium_mm2"], b["lv_myocardium_mm2"]) if a["lv_myocardium_mm2"] > 0 and b["lv_myocardium_mm2"] > 0 else None
            reduction = None if a["lv_cavity_mm2"] <= 0 or b["lv_cavity_mm2"] <= 0 else 100.0 * (a["lv_cavity_mm2"] - b["lv_cavity_mm2"]) / a["lv_cavity_mm2"]
            flags = [f"{ED}: {x}" for x in a["flags"]] + [f"{ES}: {x}" for x in b["flags"]]
            if p["near_tie"]:
                flags.append("slice lies midway between two model slices: the outline is an unstable blend of two 10 mm predictions and parts of the wall can be missing; do not judge contour quality here")
            if a["lv_cavity_mm2"] > 0 and b["lv_cavity_mm2"] <= 0:
                flags.append("LV cavity outlined at end-diastole but not at end-systole on this slice: area reduction not reported")
            if muscle_change is not None and abs(muscle_change) >= 15:
                flags.append(f"QC observation: myocardial area changes {muscle_change:+.0f}% from end-diastole to end-systole (possible contributions: through-plane motion, contour error, partial volume; cause not established)")
            for x in flags:
                flag_rows.append({"scan_slice": z, "level": levels[z], "model": n, "flag": x})
            o = a["orientation"]
            slice_rows.append({
                "scan_slice": z, "position_mm_from_apical_end": round(pos_mm(z), 1), "level": levels[z], "model": n,
                "ed_phase": ed_ref, "es_phase": es_ref,
                "distance_to_nearest_model_slice_mm": round(abs(p["offset_mm"]), 1) if p["offset_mm"] is not None else None, "midway_between_model_slices": p["near_tie"],
                "lv_cavity_area_ed_mm2": round(a["lv_cavity_mm2"], 1), "lv_cavity_area_es_mm2": round(b["lv_cavity_mm2"], 1),
                "lv_cavity_area_reduction_percent": None if reduction is None else round(reduction, 1),
                "lv_myocardial_area_ed_mm2": round(a["lv_myocardium_mm2"], 1), "lv_myocardial_area_es_mm2": round(b["lv_myocardium_mm2"], 1),
                "myocardial_area_change_percent_qc": None if muscle_change is None else round(muscle_change, 1),
                "rv_cavity_area_ed_mm2_provisional": round(a["rv_cavity_mm2"], 1), "rv_cavity_area_es_mm2_provisional": round(b["rv_cavity_mm2"], 1),
                "diameter_through_mid_septum_ed_mm": None if a["diameters"]["axis_through_mid_septum_mm"] is None else round(a["diameters"]["axis_through_mid_septum_mm"], 1),
                "diameter_through_mid_septum_es_mm": None if b["diameters"]["axis_through_mid_septum_mm"] is None else round(b["diameters"]["axis_through_mid_septum_mm"], 1),
                "diameter_perpendicular_ed_mm": None if a["diameters"]["perpendicular_axis_mm"] is None else round(a["diameters"]["perpendicular_axis_mm"], 1),
                "diameter_perpendicular_es_mm": None if b["diameters"]["perpendicular_axis_mm"] is None else round(b["diameters"]["perpendicular_axis_mm"], 1),
                "mean_wall_thickness_ed_mm": None if a["mean_wall_thickness_mm"] is None else round(a["mean_wall_thickness_mm"], 1),
                "mean_wall_thickness_es_mm": None if b["mean_wall_thickness_mm"] is None else round(b["mean_wall_thickness_mm"], 1),
                "orientation_ed": "not available" if o is None else (("verified from DICOM geometry + RV insertion points" if o["verified"] else "unverified") + f" ({o['source']})"),
                "septal_arc_ed_deg": None if o is None else round(o["septal_arc_deg"], 0),
                "insertion_separation_ed_mm": None if a["own_orientation"] is None else round(a["own_orientation"]["insertion_separation_along_anterior_superior_mm"], 1),
                "flags": " | ".join(flags),
            })  # fmt: skip
            if a["regions"] and b["regions"] and len(a["regions"]) == len(b["regions"]):
                for ra, rb in zip(a["regions"], b["regions"]):
                    same = ra["name"] == rb["name"]
                    region_rows.append({
                        "scan_slice": z, "level": levels[z], "model": n, "region": ra["name"] if same else f"{ra['name']} / {rb['name']}", "anatomical_name": ra["anatomical"] and rb["anatomical"],
                        "aha_segment": AHA_NUMBER.get((levels[z], ra["name"])) if ra["anatomical"] and same else None,
                        "wall_thickness_ed_mm": None if ra["thickness_mm"] is None else round(ra["thickness_mm"], 1),
                        "wall_thickness_es_mm": None if rb["thickness_mm"] is None else round(rb["thickness_mm"], 1),
                        "wall_thickening_percent": None if pct_change(ra["thickness_mm"], rb["thickness_mm"]) is None else round(pct_change(ra["thickness_mm"], rb["thickness_mm"]), 0),
                        "cavity_radius_ed_mm": None if ra["cavity_radius_mm"] is None else round(ra["cavity_radius_mm"], 1),
                        "cavity_radius_es_mm": None if rb["cavity_radius_mm"] is None else round(rb["cavity_radius_mm"], 1),
                        "regional_cavity_radius_reduction_percent": None if ra["cavity_radius_mm"] is None or rb["cavity_radius_mm"] is None else round(100 * (ra["cavity_radius_mm"] - rb["cavity_radius_mm"]) / ra["cavity_radius_mm"], 0),
                        "orientation_source_ed": a["orientation"]["source"] if a["orientation"] else "none", "orientation_source_es": b["orientation"]["source"] if b["orientation"] else "none",
                    })  # fmt: skip
        for tag, t in ((ED, ed_ref), (ES, es_ref)):
            row = {"scan_slice": z, "level": levels[z], "phase": tag, "frame": t}
            for value, nm in ((LV, "lv_cavity"), (MYO, "lv_myocardium"), (RV, "rv_cavity")):
                ds = [dice(scan[a][:, :, z, t] == value, scan[b][:, :, z, t] == value) for a, b in combinations(models, 2)]
                ds = [d for d in ds if d is not None]
                areas = [float((scan[n][:, :, z, t] == value).sum() * native.spacing[0] * native.spacing[1]) for n in models]
                row[f"{nm}_dice_min"], row[f"{nm}_dice_max"] = (round(min(ds), 3), round(max(ds), 3)) if ds else (None, None)
                row[f"{nm}_area_min_mm2"], row[f"{nm}_area_max_mm2"] = round(min(areas), 1), round(max(areas), 1)
                row[f"{nm}_models_with_label"] = sum(a_ > 0 for a_ in areas)
            agree_rows.append(row)

    # level aggregates (16 segments) per model, only from slices with anatomical region names
    seg_rows = []
    for n in models:
        for (level, name), number in sorted(AHA_NUMBER.items(), key=lambda kv: kv[1]):
            rs = [r for r in region_rows if r["model"] == n and r["level"] == level and r["region"] == name and r["anatomical_name"]]
            def mean(key):
                vals = [r[key] for r in rs if r[key] is not None]
                return round(float(np.mean(vals)), 1) if vals else None
            seg_rows.append({"model": n, "aha_segment": number, "level": level, "region": name, "scan_slices_used": " ".join(str(r["scan_slice"]) for r in rs), "n_slices": len(rs),
                             "wall_thickness_ed_mm": mean("wall_thickness_ed_mm"), "wall_thickness_es_mm": mean("wall_thickness_es_mm"),
                             "wall_thickening_percent": mean("wall_thickening_percent"), "regional_cavity_radius_reduction_percent": mean("regional_cavity_radius_reduction_percent")})  # fmt: skip
        seg_rows.append({"model": n, "aha_segment": 17, "level": "apex", "region": "apical cap", "scan_slices_used": "", "n_slices": 0, "wall_thickness_ed_mm": None, "wall_thickness_es_mm": None,
                         "wall_thickening_percent": None, "regional_cavity_radius_reduction_percent": None})  # fmt: skip
    for fname, rows in (("slice_measurements.csv", slice_rows), ("regional_measurements.csv", region_rows), ("segments_by_level.csv", seg_rows),
                        ("model_agreement_by_slice.csv", agree_rows), ("qc_flags.csv", flag_rows)):  # fmt: skip
        with (out / fname).open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["empty"])
            w.writeheader()
            w.writerows(rows)

    # ------------------------------------------------------------------ review pages
    lv_all = np.argwhere(np.any([np.isin(scan[n][..., ed_ref], (LV, MYO)) for n in models], axis=0))
    centre = lv_all[:, :2].mean(axis=0) if len(lv_all) else np.array(native.size[:2]) / 2
    for z in usable:
        window = np.percentile(image[:, :, z, :], [1.0, 99.5])
        fig = plt.figure(figsize=(17, 22.5), facecolor="white")
        gs = fig.add_gridspec(6, 4, height_ratios=[1.15, 3.0, 3.0, 1.75, 1.75, 0.95], left=0.03, right=0.97, top=0.955, bottom=0.055, hspace=0.17, wspace=0.03)
        # QC banner
        axq = fig.add_subplot(gs[0, :])
        axq.axis("off")
        p0 = prov[models[0]][z]
        lines = [f"Level: {levels[z]}.  Outlines are interpolated from 10 mm model slices; nearest model slice is {abs(p0['offset_mm']):.0f} mm from this scan slice"
                 + (" (midway between two: equal blend of both)." if p0["near_tie"] else ".")]  # fmt: skip
        per_model = {n: sorted({r["flag"] for r in flag_rows if r["scan_slice"] == z and r["model"] == n and "midway" not in r["flag"]}) for n in models}
        common = set.intersection(*[set(v) for v in per_model.values()]) if per_model else set()
        for x in sorted(common):
            lines.append("All models - " + x)
        for n in models:
            for x in per_model[n]:
                if x not in common:
                    lines.append(f"{n} - {x}")
        shown = lines[:8] + ([f"... {len(lines) - 8} more flags for this slice in qc_flags.csv"] if len(lines) > 8 else [])
        axq.add_patch(plt.Rectangle((0, 0), 1, 1, transform=axq.transAxes, facecolor=WARN_FILL, edgecolor=WARN_EDGE, lw=1.5))
        axq.text(0.008, 0.93, "QC FLAGS", transform=axq.transAxes, fontsize=10.5, fontweight="bold", color="#8a5200", va="top")
        axq.text(0.075, 0.93, "\n".join(("• " + x)[:205] for x in shown), transform=axq.transAxes, fontsize=8.3, color=INK, va="top", linespacing=1.3)
        for i, (tag, t) in enumerate(((ED, ed_ref), (ES, es_ref))):
            ax = fig.add_subplot(gs[1 + i, 0])
            draw_model_panel(ax, image[:, :, z, t], None, None, native.spacing, window, centre)
            ax.set_title(f"Scan image, {tag} (frame {t})", fontsize=10.5, color=INK)
            for j, n in enumerate(models):
                ax = fig.add_subplot(gs[1 + i, 1 + j])
                draw_model_panel(ax, image[:, :, z, t], scan[n][:, :, z, t], S[n][tag][z], native.spacing, window, centre)
                ax.set_title(f"{n}, {tag} (frame {t})", fontsize=10.5, color=INK)
        # slice table
        hdr = ["Whole slice"] + [f"{n.replace('_sax_0', '')}\n{c}" for n in models for c in ("ED", "ES", "change")]
        def trio(key_a, key_b=None, nd=0, change=True):
            cells = []
            for n in models:
                a, b = S[n][ED][z], S[n][ES][z]
                va = a[key_a] if key_b is None else a[key_a][key_b]
                vb = b[key_a] if key_b is None else b[key_a][key_b]
                va = None if (va == 0 and key_b is None and key_a.endswith("mm2")) else va
                vb = None if (vb == 0 and key_b is None and key_a.endswith("mm2")) else vb
                ch = pct_change(va, vb)
                cells += [f(va, nd), f(vb, nd), f(ch, 0, "%") if change and ch is not None else ("n/a" if change else "")]
            return cells
        red = []
        for n in models:
            r = next(r for r in slice_rows if r["scan_slice"] == z and r["model"] == n)
            red += ["", "", f(r["lv_cavity_area_reduction_percent"], 0, "%")]
        rows = [["LV cavity area (mm²)"] + trio("lv_cavity_mm2", change=False), ["LV cavity area reduction, ED to ES"] + red,
                ["LV myocardial area (mm²) - QC only"] + trio("lv_myocardium_mm2"), ["RV cavity area (mm²) - provisional"] + trio("rv_cavity_mm2", change=False),
                ["Cavity diameter through mid-septum (mm)"] + trio("diameters", "axis_through_mid_septum_mm", 0),
                ["Cavity diameter, perpendicular axis (mm)"] + trio("diameters", "perpendicular_axis_mm", 0),
                ["Mean wall thickness (mm)"] + trio("mean_wall_thickness_mm", None, 1)]  # fmt: skip
        table(fig.add_subplot(gs[3, :]), rows, hdr, [0.235] + [0.085] * 9, f"Slice measurements at the common reference frames (ED = frame {ed_ref}, ES = frame {es_ref}); n/a = not measurable")
        # regional table
        axr = fig.add_subplot(gs[4, :])
        n_reg = regions_for_level(levels[z])
        if n_reg is None:
            axr.axis("off")
            axr.set_title("Regional measurements", color=INK, fontsize=10.5, loc="left", fontweight="bold")
            axr.text(0.0, 0.8, f"Not reported for this slice: {levels[z]}. Regions are only defined on basal, mid and apical slices with a closed wall ring.", fontsize=9.5, color=INK, transform=axr.transAxes)
        else:
            hdr = ["Region"] + [f"{n.replace('_sax_0', '')}\n{c}" for n in models for c in ("wall ED (mm)", "wall ES (mm)", "thickening", "radius red.")]
            rows = []
            for i in range(n_reg):
                names, cells = [], []
                for n in models:
                    rr = [r for r in region_rows if r["scan_slice"] == z and r["model"] == n]
                    if len(rr) != n_reg:
                        cells += ["n/a"] * 4
                        continue
                    r = rr[i]
                    names.append(r["region"] + ("" if r["anatomical_name"] else " †"))
                    cells += [f(r["wall_thickness_ed_mm"], 1), f(r["wall_thickness_es_mm"], 1), f(r["wall_thickening_percent"], 0, "%"), f(r["regional_cavity_radius_reduction_percent"], 0, "%")]
                label = names[0] if names and len(set(names)) == 1 else (" | ".join(dict.fromkeys(names)) if names else f"Region {i + 1}")
                rows.append([label] + cells)
            table(axr, rows, hdr, [0.16] + [0.07] * 12, f"Regional measurements ({n_reg} regions at the {levels[z]} level). 'radius red.' = regional cavity-radius reduction. † = neutral label, anatomical assignment unverified", fontsize=8.1, scale=1.5)
        # agreement table
        hdr = ["Between the three models", "LV cavity\noverlap (Dice)", "LV myocardium\noverlap (Dice)", "RV cavity\noverlap (Dice)", "LV cavity area\nrange (mm²)", "RV cavity area\nrange (mm²)", "models with\nLV / RV label"]
        rows = []
        for tag in (ED, ES):
            r = next(r for r in agree_rows if r["scan_slice"] == z and r["phase"] == tag)
            rng = lambda nm: "n/a" if r[f"{nm}_dice_min"] is None else f"{r[f'{nm}_dice_min']:.2f} - {r[f'{nm}_dice_max']:.2f}"  # noqa: E731
            rows.append([tag, rng("lv_cavity"), rng("lv_myocardium"), rng("rv_cavity"), f"{r['lv_cavity_area_min_mm2']:,.0f} - {r['lv_cavity_area_max_mm2']:,.0f}",
                         f"{r['rv_cavity_area_min_mm2']:,.0f} - {r['rv_cavity_area_max_mm2']:,.0f}", f"{r['lv_cavity_models_with_label']} / {r['rv_cavity_models_with_label']} of {len(models)}"])  # fmt: skip
        table(fig.add_subplot(gs[5, :]), rows, hdr, [0.2, 0.13, 0.13, 0.13, 0.15, 0.15, 0.11],
              "Model disagreement (overlap 1.00 = identical outlines). The models share one design and pretraining: agreement is not evidence of correctness", scale=1.6, header_height=1.9)  # fmt: skip
        fig.suptitle(f"{case}, series {series} - short-axis scan slice {z} of {nz - 1} ({pos_mm(z):.0f} mm from the apical end of the stack) - review page", fontsize=14, color=INK, y=0.985, fontweight="bold")
        fig.text(0.5, 0.006,
                 "RESEARCH ESTIMATES FROM AI OUTLINES - NOT VALIDATED AGAINST EXPERT CONTOURS - NOT FOR CLINICAL USE.\n"
                 "Green: LV cavity. Yellow: outer LV wall. Blue: RV cavity (provisional). White triangles: RV insertion points (up = anterior, down = inferior; dots if unverified).\n"
                 "Wall thickness and cavity radius are measured along rays from the cavity centre of each frame separately. They do not follow the same tissue points and are not strain.\n"
                 "Thickening = 100 x (ES - ED) / ED of wall thickness. Radius reduction = 100 x (ED - ES) / ED of the mean cavity radius in a region. LV cavity area reduction is not ejection fraction.\n"
                 "Papillary muscles and trabeculations: whatever the model labels as cavity is counted as cavity; they are not part of the wall measurements. No normal ranges are applied.",
                 fontsize=8.2, color=MUTED, ha="center", va="bottom", linespacing=1.35)  # fmt: skip
        fig.savefig(out / "slice_pages" / f"slice_{z:02d}_review.png", dpi=110, facecolor="white")
        plt.close(fig)

    # ------------------------------------------------------------------ synchronized cine overlays
    video_info = {"timing": "frame times from scanner trigger times (mean over slices); slices were acquired in separate breath-holds, so timing across slices is approximate",
                  "median_frame_interval_ms": float(np.median(np.diff(time_ms))), "playback": "4x slower than the acquisition timing", "files": []}  # fmt: skip
    if args.skip_videos:
        video_info["files"] = sorted(p_.name for p_ in (out / "videos").glob("*.mp4"))
    else:
        scale = 3
        hx, hy = int(round(HALF_MM / native.spacing[0])), int(round(HALF_MM / native.spacing[1]))
        cx, cy = int(round(centre[0])), int(round(centre[1]))
        x0, x1, y0, y1 = max(cx - hx, 0), min(cx + hx, native.size[0]), max(cy - hy, 0), min(cy + hy, native.size[1])
        font, small = ImageFont.load_default(size=17), ImageFont.load_default(size=14)
        fps = 1000.0 / video_info["median_frame_interval_ms"] / 4.0
        for z in usable:
            lo, hi = np.percentile(image[:, :, z, :], [1.0, 99.5])
            frames = []
            for t in range(nt):
                g = np.clip((image[x0:x1, y0:y1, z, t].T - lo) / max(hi - lo, 1e-6), 0, 1)
                base = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((g.shape[1] * scale, g.shape[0] * scale), Image.BICUBIC))
                panels = [np.stack([base] * 3, axis=-1)]
                for n in models:
                    rgb = np.stack([base] * 3, axis=-1).copy()
                    lab = np.repeat(np.repeat(scan[n][x0:x1, y0:y1, z, t].T, scale, axis=0), scale, axis=1)
                    for value in (RV, MYO, LV):
                        msk = np.isin(lab, (LV, MYO)) if value == MYO else lab == value
                        edge = msk & ~ndimage.binary_erosion(msk, iterations=2)
                        rgb[edge] = LABEL_COLOURS[value]
                    panels.append(rgb)
                sep = np.full((panels[0].shape[0], 6, 3), 30, np.uint8)
                row = np.concatenate([x for p_ in panels for x in (p_, sep)][:-1], axis=1)
                head = Image.new("RGB", (row.shape[1], 86), (18, 18, 18))
                d = ImageDraw.Draw(head)
                mark = "  <- reference END-DIASTOLE" if t == ed_ref else ("  <- reference END-SYSTOLE" if t == es_ref else "")
                d.text((10, 6), f"{case} S{series}   scan slice {z} of {nz - 1} ({levels[z]})   frame {t} of {nt - 1}   {time_ms[t]:.0f} ms after trigger{mark}", fill=(255, 255, 255), font=font)
                d.text((10, 32), "Unvalidated AI outlines, interpolated from 10 mm model slices. Not for clinical use. Played 4x slower than acquired; timing from scanner trigger times.", fill=(200, 200, 200), font=small)
                w_panel = panels[0].shape[1] + 6
                for i, label in enumerate(["Scan image (no outline)"] + models):
                    d.text((10 + i * w_panel, 60), label, fill=(255, 255, 255), font=font)
                frame = np.concatenate([np.asarray(head), row], axis=0)
                frames.append(frame[: frame.shape[0] - frame.shape[0] % 2, : frame.shape[1] - frame.shape[1] % 2])
            path = out / "videos" / f"slice_{z:02d}_cine_three_models_quarter_speed.mp4"
            with imageio.get_writer(path, fps=fps, codec="libx264", quality=8, macro_block_size=1) as wr:
                for _ in range(3):
                    for fr in frames:
                        wr.append_data(fr)
            video_info["files"].append(path.name)

    # ------------------------------------------------------------------ json + methods/QC summary
    def strip(m):
        return {k: v for k, v in m.items() if k not in ("profile",)}

    summary = {
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "case": case, "series": series,
        "status": "provisional review outputs; neither the scan-grid nor the model-grid results have been validated against expert contours",
        "command": "python scripts/review_case.py --v2 " + v2.relative_to(ROOT).as_posix(),
        "phase_selection": phase_sel, "whole_ventricle": wv_json, "levels": {str(z): levels[z] for z in range(nz)},
        "level_rule_votes": {"closed_ring_models_per_slice_at_reference_ed": ring_votes, "cavity_models_per_slice_at_reference_ed": cav_votes, "models_needed": need},
        "usable_slices": usable, "midway_scan_slices": midway, "probability_saturation_at_reference_ed": saturation, "slice_order": conv["slice_order_native"], "slice_order_basis": conv["slice_order_basis"] + "; assistant's visual check on 2026-11-18 agreed (plausibility only)",
        "video": video_info,
        "per_slice": {n: {tag: {str(z): strip(S[n][tag][z]) for z in usable} for tag in (ED, ES)} for n in models},
    }  # fmt: skip
    (out / "measurements.json").write_text(json.dumps(summary, indent=1, default=lambda o: o.tolist() if isinstance(o, np.ndarray) else float(o)))

    n_named = sum(1 for r in slice_rows if r["orientation_ed"].startswith("verified"))
    lines = [
        f"# Methods and QC summary - {case}, series {series} (v2, probability restoration)", "",
        f"{DISCLAIMER} Provisional review outputs. **Neither the scan-grid results nor the model-grid results have been validated against expert contours.**", "",
        "## What these outputs are", "",
        "- Predictions come from three CineMA short-axis checkpoints (same network design and pretraining, three fine-tuning datasets). Agreement between them is not evidence of correctness.",
        "- The models predict on a 1 x 1 x 10 mm grid. Class probabilities (softmax over 4 classes including background) were cached and restored to the scan grid "
        f"({native.spacing[0]:.2f} x {native.spacing[1]:.2f} x {native.spacing[2]:.1f} mm) by trilinear interpolation in physical coordinates; labels were then assigned on the scan grid.",
        "- Scan-grid outlines are therefore **interpolated predictions from a 10 mm model grid**. They do not recover anatomy at the scan's slice resolution, do not remove segmentation error, "
        "and neighbouring slices are not independent predictions.",
        "- Model-grid measurements are kept alongside for methodological comparison.", "",
        "## How the probability restoration behaves (important)", "",
        "- The cached probabilities are saturated: at reference end-diastole "
        + "; ".join(f"{n}: {100 * saturation[n]['labelled_voxels_with_max_probability_above_0.99']:.0f}% of labelled voxels and "
                    f"{100 * saturation[n]['boundary_voxels_with_max_probability_above_0.99']:.0f}% of boundary voxels have a winning probability above 0.99" for n in models) + ".",
        "- With probabilities this close to 0 or 1, linear interpolation between two model slices lets the nearer slice win almost everywhere. The probability-restored masks are therefore close to the "
        "nearest-neighbour masks (see `restoration_comparison/`), except that no slice is an exact copy of its neighbour.",
        f"- Scan slices {midway} lie exactly midway between two model slices. There the blend is 50/50 wherever the two predictions differ, the label is decided by very small numerical differences, "
        "and thin structures such as the LV wall can break up or vanish. These slices are flagged, get no level and no regional analysis, and their outlines should not be used to judge contour quality.",
        "- Probability restoration did not add through-plane detail. It is a different way of placing the same 10 mm prediction on the scan slices.", "",
        "## Phases", "",
        f"- Common reference frames for contour comparison: end-diastole = frame {ed_ref}, end-systole = frame {es_ref} ({phase_sel['reference_rule']}).",
        "- One phase is used for all slices of a ventricular measurement. Per-slice maxima/minima are never combined.",
        "- Model-specific selections (frame of largest / smallest volume) are recorded in `phase_selection.json`: "
        + "; ".join(f"{n}: LV {phase_sel['models'][n]['scan_grid']['lv']}, RV {phase_sel['models'][n]['scan_grid']['rv']}" for n in models) + ".", "",
        "## Whole-ventricle volumes", "",
        f"- Slice summation: labelled voxels x pixel area x centre-to-centre slice spacing. Scan grid: spacing {native.spacing[2]:.3f} mm measured from slice positions; header slice thickness "
        f"{float(conv['slice_thickness_mm']):.1f} mm; gap {gap:.3f} mm. Slice thickness is not assumed to equal spacing; here they are equal. Model grid: 10 mm.",
        "- No basal-slice rule (valve-plane tracking, partial-volume weighting) and no apical extrapolation. Basal and apical inclusion is whatever the model labels; coverage flags are listed with every value.",
        f"- Geometry gate: {'passed' if geometry_ok else 'FAILED'} (complete stack of {nz} slices, no stack flags, uniform spacing; see the geometry check run).",
        "- EF = 100 x (EDV - ESV) / EDV; SV = EDV - ESV.",
        "- RV values are provisional: RV segmentation near the base is unreliable (models disagree on basal slices).", "",
        "| Model | Grid | LV EDV (ml) | LV ESV (ml) | LV SV (ml) | LV EF (%) | Flags |", "|---|---|---|---|---|---|---|",
    ]  # fmt: skip
    for r in wv_rows:
        if r["ventricle"] == "LV" and r["phase_basis"].startswith("common"):
            lines.append(f"| {r['model']} | {r['grid']} | {f(r['edv_ml'])} | {f(r['esv_ml'])} | {f(r['sv_ml'])} | {f(r['ef_percent'])} | {r['flags'] or 'none'} |")
    lines += ["", "| Model | Grid | RV EDV (ml) | RV ESV (ml) | RV EF (%) | Frames | Status / flags |", "|---|---|---|---|---|---|---|"]
    for r in wv_rows:
        if r["ventricle"] == "RV":
            lines.append(f"| {r['model']} | {r['grid']} | {f(r['edv_ml'])} | {f(r['esv_ml'])} | {f(r['ef_percent'])} | {r['ed_phase']} / {r['es_phase']} | {r['status']}; {r['flags'] or 'no flags'} |")
    lines += [
        "", "## Slice and regional measurements (scan grid, reference frames)", "",
        "- All distances and areas use physical units: pixel spacing from the DICOM header is applied to every count.",
        "- **LV cavity area reduction** = 100 x (area at ED - area at ES) / area at ED, for one slice. It is a slice-level description and is not ejection fraction.",
        "- **Radial profile**: 360 rays from the centroid of the LV cavity, sampled every 0.25 mm. Cavity radius = distance to the cavity border. Wall thickness = length of the run of myocardium "
        "directly after the cavity. Radial thickness overestimates true thickness where the wall is oblique to the ray.",
        "- **Regional averages**: mean over the rays of a region; reported only if at least 80% of its rays are measurable, otherwise shown as n/a (never zero).",
        "- **Cavity diameters**: sum of the mean cavity radius within +/-5 degrees of two opposite directions; one axis through the middle of the septum, one perpendicular. Not caliper diameters.",
        "- **Wall thickening** = 100 x (ES - ED) / ED of regional wall thickness. **Regional cavity-radius reduction** = 100 x (ED - ES) / ED of the regional mean cavity radius. "
        "Radii are measured relative to the cavity centre at each phase. This does not track the same tissue points and is not strain. Low variation between regions or models does not establish accuracy.",
        "- **Myocardial area change** between ED and ES is reported as a QC observation only. Possible contributions are through-plane motion, contour error and partial volume; no cause is assigned.",
        "- **Papillary muscles and trabeculations**: no post-processing. Whatever a model labels as LV cavity counts as cavity (on the slices viewed, the dark papillary structures lie inside the cavity outline); "
        "they are excluded from wall thickness and myocardial area. The convention is the same for all models and outputs but was not checked on every slice.",
        "- No normal/abnormal classification and no clinical thresholds are applied.", "",
        "## Anatomical naming", "",
        "- **RV insertion points**: on each slice, the ends of the arc of LV wall that has RV cavity within 4 mm outside it (gaps up to 12 degrees closed; arc must span 40-200 degrees).",
        "- **Orientation**: both insertion points are converted to DICOM patient coordinates. The anterior insertion is the one further along the patient's anterior-superior direction. The assignment is accepted "
        "only if the two points are at least 8 mm apart along that direction and the RV lies on the patient's right-anterior side of the LV (normal situs assumed). Screen position is not used.",
        "- If a slice has no usable insertion points, the orientation of the nearest slice that has them is borrowed (flagged). If none is available, regions are numbered (Region 1-6 / 1-4) and marked unverified.",
        f"- In this case {n_named} of {len(slice_rows)} slice/model combinations have an orientation verified from geometry and landmarks at end-diastole (own or borrowed). "
        "**No clinician has confirmed the naming.**",
        "- **Levels** are set before any regional layout: slices whose wall ring is closed (>= 95% of rays) in a majority of models at reference end-diastole are ordered base to apex and split by position "
        "into thirds (basal, mid, apical). Six regions at basal and mid level (septum between the insertion points split in two, free wall in four); four 90-degree regions at apical level, the septal one "
        "centred on the mid-septum. Slices with cavity but an open ring towards the base (outflow-tract level) and slices beyond the apical-most closed ring (apex) get no regional layout. "
        "Segment 17 (apical cap) is not assessed on short-axis slices.",
        "- Levels here are thirds of the usable slices, not of a measured long axis, and were not confirmed against papillary-muscle landmarks.", "",
        "| Scan slice | Position (mm) | Level |", "|---|---|---|",
    ]  # fmt: skip
    lines += [f"| {z} | {pos_mm(z):.0f} | {levels[z]} |" for z in range(nz)]
    lines += [
        "", "## QC flags", "",
        f"- {len(flag_rows)} flags over {len(usable)} usable slices and {len(models)} models; full list in `qc_flags.csv`, shown at the top of each review page.",
    ]
    by_kind: dict[str, int] = {}
    for r in flag_rows:
        k = r["flag"].split(": ", 1)[-1].split(" (")[0][:70]
        by_kind[k] = by_kind.get(k, 0) + 1
    lines += [f"  - {v} x {k}" for k, v in sorted(by_kind.items(), key=lambda kv: -kv[1])[:12]]
    lines += [
        "", "## Playback", "",
        f"- One MP4 per usable slice: scan image and the three models' outlines side by side, all {nt} cached frames, slice number and frame shown. "
        f"Frame timing from the scanner trigger times (median interval {video_info['median_frame_interval_ms']:.1f} ms), played 4x slower. Slices were acquired in separate breath-holds, "
        "so timing between slices is approximate.", "",
        "## Remaining limitations", "",
        "- No expert contours or clinical measurements exist for this case: accuracy is unknown for every number here.",
        "- The prediction is made on 10 mm slices built by interpolating scan slices from separate breath-holds; restoration cannot add detail beyond that.",
        "- Basal slices: the models disagree, there is no valve-plane rule, and RV values are provisional.",
        "- Frames other than end-diastole and end-systole are probably outside the models' training data (unverified); the volume curve and playback are less certain there.",
        "- Inference is not bit-for-bit repeatable under mixed precision (a few boundary voxels on single frames; see `rerun_difference_investigation.json`).",
        "- Display orientation of the images is array order and has not been confirmed by a clinician.", "",
        "## Files", "",
        "- `whole_ventricle_summary.csv`, `volume_phase_curve.csv`, `volume_phase_curves.png`, `phase_selection.json`",
        "- `slice_measurements.csv`, `regional_measurements.csv`, `segments_by_level.csv`, `model_agreement_by_slice.csv`, `qc_flags.csv`, `measurements.json`",
        "- `slice_pages/slice_NN_review.png` (one per usable slice), `videos/slice_NN_cine_three_models_quarter_speed.mp4`",
    ]  # fmt: skip
    (out / "methods_qc_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(out.relative_to(ROOT).as_posix())
    print("reference phases", ed_ref, es_ref, "| usable slices", usable)
    print("levels", levels)
    print("ring votes", ring_votes, "cavity votes", cav_votes)
    for r in wv_rows:
        print(r["model"], "|", r["grid"][:10], r["ventricle"], r["phase_basis"][:6], r["ed_phase"], r["es_phase"], r["edv_ml"], r["esv_ml"], r["ef_percent"], "|", r["status"][:12], "|", r["flags"][:110])
    for r in slice_rows:
        print(r["scan_slice"], r["model"][:6], r["orientation_ed"][:44], r["septal_arc_ed_deg"], r["insertion_separation_ed_mm"], "red", r["lv_cavity_area_reduction_percent"])
    print("flags", len(flag_rows), "| regional rows", len(region_rows))


if __name__ == "__main__":
    main()
