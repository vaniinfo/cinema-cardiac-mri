"""Compact clinician contour-review package (v4) from a v2 (probability rerun) folder. No model is run.

Baseline = model-grid predictions shown on the model-input images (RESAMPLED images, 1 x 1 x 10 mm).
Original scan images are shown separately. Nearest-neighbour and probability-restored scan-grid
overlays are comparisons only (appendix); neither is claimed to be more accurate.
v4: regional ED-to-ES changes are withheld (sectors were defined separately at each phase, so regional
correspondence is not established); a proposed single reference sector definition per reviewed slice
is shown for review only (no regional-change result is computed from it); the basal page runs to the
end of the stack, including slices without any label; volumes / EF are kept out of the review material.
Also writes a slice-accounting table and a volume-integration check.
Research prototype - not clinically validated.

    "$PY" -I scripts/clinician_package.py --v2 runs/<v2 folder>
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import textwrap
from datetime import datetime
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import imageio.v2 as imageio  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from scipy import ndimage  # noqa: E402

import review_case as rc  # noqa: E402
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
from cinepipe.measure import LV, MYO, RV, dice  # noqa: E402
from cinepipe.preprocess import labels_model_to_native, native_to_model  # noqa: E402
from cinepipe.regions import (  # noqa: E402
    COORDINATE_CONVENTION,
    REGIONAL_CHANGE_WITHHELD,
    RING_CLOSED_FRACTION,
    assign_levels,
    basal_coverage_slices,
    consensus_labels,
    radial_profile,
    reference_sectors,
    region_layout,
    regions_for_level,
    theta_of_u,
)
from cinepipe.viz import LABEL_COLOURS  # noqa: E402

ED, ES = rc.ED, rc.ES
INK, MUTED = rc.INK, rc.MUTED
C_NN, C_PROB = "#ffb000", "#ff5fd2"
RESAMPLED = "model-input image (RESAMPLED to 1 x 1 x 10 mm from the scan - not an original scan image)"


def orient_all(sl: list[dict], levels: list[str]) -> None:
    """Give every slice of one model/phase its regional layout (own orientation, else borrowed, else neutral)."""
    verified = [z for z in range(len(sl)) if sl[z]["own_orientation"] is not None and sl[z]["own_orientation"]["verified"]]
    for z in range(len(sl)):
        own = sl[z]["own_orientation"]
        if own is not None and own["verified"]:
            rc.finish_slice(sl[z], levels[z], own, None)
        elif verified and sl[z]["profile"] is not None:
            zd = min(verified, key=lambda q: abs(q - z))
            rc.finish_slice(sl[z], levels[z], {**sl[zd]["own_orientation"], "source": f"slice {zd}"},
                            f"RV insertion points not established on this slice; region orientation borrowed from slice {zd}")  # fmt: skip
        elif own is not None:
            rc.finish_slice(sl[z], levels[z], own, "anatomical orientation NOT established (insertion points ambiguous); neutral region labels")
        else:
            rc.finish_slice(sl[z], levels[z], None, "no RV insertion points found; neutral region labels" if sl[z]["profile"] is not None else None)


def regional_pairs(a: dict, b: dict) -> list[dict]:
    if not (a.get("regions") and b.get("regions")) or len(a["regions"]) != len(b["regions"]):
        return []
    out = []
    for ra, rb in zip(a["regions"], b["regions"]):
        same = ra["name"] == rb["name"]
        out.append({"region": ra["name"] if same else f"{ra['name']} / {rb['name']}", "anatomical": bool(ra["anatomical"] and rb["anatomical"]),
                    "t_ed": ra["thickness_mm"], "t_es": rb["thickness_mm"], "thickening": rc.pct_change(ra["thickness_mm"], rb["thickness_mm"]),
                    "r_ed": ra["cavity_radius_mm"], "r_es": rb["cavity_radius_mm"],
                    "radius_reduction": None if ra["cavity_radius_mm"] is None or rb["cavity_radius_mm"] is None else 100 * (ra["cavity_radius_mm"] - rb["cavity_radius_mm"]) / ra["cavity_radius_mm"]})  # fmt: skip
    return out


def banner(ax, title: str, lines: list[str]) -> None:
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, facecolor=rc.WARN_FILL, edgecolor=rc.WARN_EDGE, lw=1.5))
    ax.text(0.008, 0.92, title, transform=ax.transAxes, fontsize=10.5, fontweight="bold", color="#8a5200", va="top")
    wrapped = "\n".join(textwrap.fill("• " + x, width=215, subsequent_indent="   ") for x in lines)
    ax.text(0.008, 0.74, wrapped, transform=ax.transAxes, fontsize=8.4, color=INK, va="top", linespacing=1.3)


def plain_panel(ax, img, spacing, window, centre, title):
    rc.draw_model_panel(ax, img, None, None, spacing, window, centre)
    ax.set_title(title, fontsize=9.5, color=INK)


FOOT = ("RESEARCH ESTIMATES FROM AI OUTLINES - NOT VALIDATED AGAINST EXPERT CONTOURS - NOT FOR CLINICAL USE.\n"
        "Green: LV cavity. Yellow: outer LV wall. Blue: RV cavity (provisional). In the 'proposed reference sectors' panels: white triangles = proposed landmarks (up = anterior, down = inferior), "
        "dotted lines = sector borders, letters = provisional names.\n"
        "Wall thickness is measured along rays from the cavity centre of each frame separately; it does not follow tissue points and is not strain. "
        "LV cavity area reduction is not ejection fraction. No normal ranges are applied.")  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v2", required=True, type=Path)
    args = ap.parse_args()
    v2 = args.v2 if args.v2.is_absolute() else ROOT / args.v2
    man = json.loads((v2 / "manifest.json").read_text())
    src = ROOT / man["source_run"]
    conv, case, series = man["conversion"], man["case"], man["series"]
    export = Path(conv["source"]).parts[2]
    native = Grid(tuple(conv["native_grid"]["origin"]), tuple(conv["native_grid"]["spacing"]), tuple(conv["native_grid"]["direction"]), tuple(conv["native_grid"]["size"]))
    image = rc.read_xyzt(ROOT / "data/processed" / export / case / f"S{series}" / "sax_native.nii.gz").astype(np.float32)
    time_ms = np.array(conv["trigger_time_ms_mean_over_slices"], float)
    nz, nt, dz = native.size[2], image.shape[-1], native.spacing[2]
    slice0_is_apex = conv["slice_order_native"].startswith("apex")
    models = list(man["models"])
    short = {n: n.replace("_sax_0", "") for n in models}
    ph = json.loads((v2 / "review" / "phase_selection.json").read_text())
    ed_ref, es_ref = ph["reference_ed_phase"], ph["reference_es_phase"]
    v2_meas = json.loads((v2 / "review" / "measurements.json").read_text())
    scan_levels = [v2_meas["levels"][str(z)] for z in range(nz)]

    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_{case}_S{series}_v4_clinician_package"
    APX = "appendix_restoration_comparison"
    for sub in ("pages", "videos", "inspection", "tables", APX):
        (out / sub).mkdir(parents=True)

    A, B, C, G, MI, prov = {}, {}, {}, {}, {}, {}
    for n in models:
        rec = man["models"][n]
        G[n] = Grid(tuple(rec["model_grid"]["origin"]), tuple(rec["model_grid"]["spacing"]), tuple(rec["model_grid"]["direction"]), tuple(rec["model_grid"]["size"]))
        A[n] = rc.read_xyzt(v2 / n / "mask_model_grid.nii.gz").astype(np.uint8)
        B[n] = rc.read_xyzt(src / n / "mask_native.nii.gz").astype(np.uint8)
        C[n] = rc.read_xyzt(v2 / n / "mask_scan_grid_prob_restored.nii.gz").astype(np.uint8)
        MI[n] = native_to_model(image, native, G[n], False)  # the image the model was given (grid order), uint8
        prov[n] = rec["restoration"]["provenance_nearest_model_slice"]
    g0 = G[models[0]]  # reference grid for the proposed sectors (each model's window is centred slightly differently, < 1 mm apart)
    if any(G[n].size != g0.size or not np.allclose(G[n].spacing, g0.spacing) or not np.allclose(G[n].direction, g0.direction, atol=1e-6) for n in models):
        raise SystemExit("model grids differ in size, spacing or orientation; a shared reference needs parallel grids")
    grid_offsets_mm = {n: float(np.linalg.norm(np.array(G[n].origin) - np.array(g0.origin))) for n in models}
    nk = G[models[0]].size[2]
    dzm = G[models[0]].spacing[2]
    ci0 = prov[models[0]][0]["source_index_continuous"]
    if any(abs(prov[n][0]["source_index_continuous"] - ci0) > 1e-6 or G[n].size[2] != nk for n in models):
        raise SystemExit("model grids do not share slice positions; refusing to compare them slice by slice")
    pos_scan = lambda z: dz / 2 + z * dz  # noqa: E731  mm from the apical-end edge of the scanned slab
    pos_model = lambda k: dz / 2 + (k - ci0) * dzm  # noqa: E731
    scan_index_of_model = lambda k: (k - ci0) * dzm / dz  # noqa: E731

    # ------------------------------------------------------------------ model-grid analysis (baseline)
    SM = {n: {tag: [rc.analyse_slice(A[n][:, :, k, t], G[n], k) for k in range(nk)] for tag, t in ((ED, ed_ref), (ES, es_ref))} for n in models}
    need = len(models) // 2 + 1
    ring_votes = [sum(1 for n in models if SM[n][ED][k]["profile"] is not None and SM[n][ED][k]["profile"]["ring_valid_fraction"] >= RING_CLOSED_FRACTION) for k in range(nk)]
    cav_votes = [sum(1 for n in models if SM[n][ED][k]["lv_cavity_mm2"] > 0) for k in range(nk)]
    levels = assign_levels([v >= need for v in ring_votes], [v >= need for v in cav_votes], slice0_is_apex)
    for n in models:
        for tag in (ED, ES):
            orient_all(SM[n][tag], levels)
        for k in range(nk):
            oa, ob = SM[n][ED][k].get("orientation"), SM[n][ES][k].get("orientation")
            if oa and ob and regions_for_level(levels[k]):
                d_arc = abs(oa["septal_arc_deg"] - ob["septal_arc_deg"])
                d_ant = abs(((oa["anterior_deg"] - ob["anterior_deg"] + 180) % 360) - 180)
                if d_arc > 30 or d_ant > 30:
                    SM[n][ES][k]["flags"].append(f"region borders differ from end-diastole (septal arc {oa['septal_arc_deg']:.0f} vs {ob['septal_arc_deg']:.0f} degrees, anterior insertion "
                                                 f"shifted {d_ant:.0f} degrees): ED-to-ES regional changes compare different wall sections")  # fmt: skip

    # ------------------------------------------------------------------ proposed reference sectors (one definition per slice; review only)
    # Reference = consensus (strict majority) of the models at the reference ED frame on that model slice. Its RV insertion points fix
    # absolute in-plane sector angles that would be used unchanged for every model and both phases. No regional result is computed here.
    # every model's outline is first placed on the reference grid by nearest neighbour in physical coordinates (in-plane shift <= 0.5 pixel)
    A0 = {n: labels_model_to_native(A[n][..., [ed_ref, es_ref]], g0, G[n], False) for n in models}
    cons = {tag: [consensus_labels([A0[n][:, :, k, i] for n in models]) for k in range(nk)] for i, tag in enumerate((ED, ES))}
    REF = {}
    for k in range(nk):
        n_reg = regions_for_level(levels[k])
        if n_reg:
            r_ = reference_sectors(cons[ED][k], g0, k, n_reg, f"consensus of {', '.join(short[n] for n in models)} (voxel-wise majority) at reference end-diastole, frame {ed_ref}, model slice {k}")
            if r_ is not None:
                REF[k] = {**r_, "landmarks_from_this_slice": True}
    own_ks = sorted(REF)
    for k in range(nk):
        n_reg = regions_for_level(levels[k])
        if n_reg and k not in REF and own_ks:
            q = min(own_ks, key=lambda q: abs(q - k))
            o = REF[q]["orientation"]
            REF[k] = {**REF[q], "slice_index": k, "n_regions": n_reg, "landmarks_from_this_slice": False,
                      "source": f"BORROWED: no RV insertion points in the end-diastolic consensus on model slice {k}; angles and landmarks are those of model slice {q} ({REF[q]['source']})",
                      "sectors": [{"name": r["name"], "code": r["code"], "theta_start_deg": theta_of_u(r["u_start"], o), "width_deg": float(r["width"]),
                                   "theta_mid_deg": theta_of_u(r["u_start"] + r["width"] / 2, o), "anatomical_name": bool(r["anatomical"])} for r in region_layout(n_reg, o)]}  # fmt: skip

    # ------------------------------------------------------------------ 2. volume-integration check
    def slice_ml(lab, spacing, t):
        return (lab[..., t] == LV).sum(axis=(0, 1)) * float(np.prod(spacing)) / 1000.0

    reported = {}
    for r in csv.DictReader((v2 / "review" / "whole_ventricle_summary.csv").open()):
        if r["ventricle"] == "LV" and r["phase_basis"].startswith("common"):
            reported[(r["model"], "A" if r["grid"].startswith("model") else "C")] = (float(r["edv_ml"]), float(r["esv_ml"]))
    for r in csv.DictReader((v2 / "restoration_comparison" / "volumes_three_outputs.csv").open()):
        if r["ventricle"] == "LV" and r["output"].startswith("B"):
            reported[(r["model"], "B")] = (float(r["edv_ml"]), float(r["esv_ml"]))
    midway = [p["native_slice"] for p in prov[models[0]] if p["near_tie"]]
    vcheck = {"question": "Did excluding scan slices from regional analysis remove their contribution from any reported whole-LV volume?", "midway_scan_slices": midway, "models": {}}
    all_ok = True
    for n in models:
        vcheck["models"][n] = {}
        for tag_o, lab, sp in (("A_model_grid", A[n], G[n].spacing), ("B_nearest_neighbour_scan_grid", B[n], native.spacing), ("C_probability_restored_scan_grid", C[n], native.spacing)):
            ed_s, es_s = slice_ml(lab, sp, ed_ref), slice_ml(lab, sp, es_ref)
            rep_ed, rep_es = reported[(n, tag_o[0])]
            ok = abs(ed_s.sum() - rep_ed) < 0.06 and abs(es_s.sum() - rep_es) < 0.06
            all_ok &= ok
            entry = {"slices_integrated": int(lab.shape[2]), "per_slice_lv_ml_ed": [round(float(v), 2) for v in ed_s], "per_slice_lv_ml_es": [round(float(v), 2) for v in es_s],
                     "sum_all_slices_ed_ml": round(float(ed_s.sum()), 2), "sum_all_slices_es_ml": round(float(es_s.sum()), 2),
                     "reported_edv_ml": rep_ed, "reported_esv_ml": rep_es, "reported_equals_sum_of_all_slices": bool(ok)}  # fmt: skip
            if not tag_o.startswith("A"):
                entry["midway_slices_contribution_ed_ml"] = {str(z): round(float(ed_s[z]), 2) for z in midway}
                entry["midway_slices_contribution_es_ml"] = {str(z): round(float(es_s[z]), 2) for z in midway}
                entry["edv_without_midway_slices_ml_NOT_REPORTED"] = round(float(ed_s.sum() - sum(ed_s[z] for z in midway)), 2)
            vcheck["models"][n][tag_o] = entry
    vcheck["result"] = ("NUMERICAL completeness verified: every reported whole-LV volume equals the sum over ALL acquired slices of its grid (12 scan slices or 10 model slices); "
                        "the midway scan slices were excluded from regional analysis only and their volume contributions are included." if all_ok else
                        "MISMATCH: at least one reported volume does not equal the sum over all slices - see entries with reported_equals_sum_of_all_slices = false.")  # fmt: skip
    vcheck["caveat"] = ("The scan-grid volumes (B, C) include the midway slices, whose labels are tie-sensitive/unstable (C) or copies of a neighbour (B). "
                        "They are complete in coverage but not independent measurements slice by slice. The model-grid volume (A) is the direct integral of the prediction.")  # fmt: skip
    vcheck["not_verified"] = ("ANATOMICAL completeness is NOT verified. Summing every slice does not show that the ventricle was completely and correctly identified: "
                              "a ventricular cavity the models missed contributes zero, exactly like a slice that is correctly excluded. This needs expert review of basal and apical coverage.")  # fmt: skip
    (out / "tables" / "volume_integration_check.json").write_text(json.dumps(vcheck, indent=1))
    if not all_ok:
        raise SystemExit("volume integration check failed; see tables/volume_integration_check.json")

    # ------------------------------------------------------------------ choose package slices
    mids = [k for k in range(nk) if levels[k] == "mid"]
    apicals = [k for k in range(nk) if levels[k] == "apical"]
    k_mid, k_api = mids[len(mids) // 2], apicals[len(apicals) // 2]
    # basal coverage: from one slice below the last LV-labelled slice to the END of the stack, labelled or not
    lv_model = [any((A[n][:, :, k, t] == LV).any() for n in models for t in (ed_ref, es_ref)) for k in range(nk)]
    lv_scan = [any((lab[n][:, :, z, t] == LV).any() for lab in (B, C) for n in models for t in (ed_ref, es_ref)) for z in range(nz)]
    basal_ks = basal_coverage_slices(lv_model, slice0_is_apex)
    scan_basal = basal_coverage_slices(lv_scan, slice0_is_apex)
    k_last_lv = max(k for k in range(nk) if lv_model[k]) if slice0_is_apex else min(k for k in range(nk) if lv_model[k])
    z_last_lv = max(z for z in range(nz) if lv_scan[z]) if slice0_is_apex else min(z for z in range(nz) if lv_scan[z])
    stack_end = [nz - 1, nz - 2] if slice0_is_apex else [0, 1]
    if not all(z in scan_basal for z in stack_end + [z_last_lv]):
        raise SystemExit("basal coverage page would omit the end of the stack or the last labelled slice")
    z_midway = midway[0]
    nearest_scan = lambda k: int(np.clip(round(scan_index_of_model(k)), 0, nz - 1))  # noqa: E731
    page_of_model, page_of_scan = {}, {}
    page_of_model[k_mid], page_of_model[k_api] = "page_1_midventricular", "page_2_apical"
    for k in basal_ks:
        page_of_model.setdefault(k, "page_3_basal_coverage")
    page_of_scan[z_midway] = "appendix_B_midway_slice"

    # ------------------------------------------------------------------ 1. slice accounting (12 scan slices) + model slices
    v2_flags = list(csv.DictReader((v2 / "review" / "qc_flags.csv").open(encoding="utf-8")))
    v2_region_slices = {int(r["scan_slice"]) for r in csv.DictReader((v2 / "review" / "regional_measurements.csv").open(encoding="utf-8"))}
    v2_pages = {int(p.name.split("_")[1]) for p in (v2 / "review" / "slice_pages").glob("slice_*_review.png")}
    v2_videos = {int(p.name.split("_")[1]) for p in (v2 / "review" / "videos").glob("slice_*.mp4")}
    acc = []
    for z in range(nz):
        zc = (pos_scan(z) - pos_model(0)) / dzm  # continuous model index
        k_lo, k_hi = int(np.floor(zc)), int(np.floor(zc)) + 1
        p = prov[models[0]][z]
        lv = {tag: [int((C[n][:, :, z, t] == LV).any()) for n in models] for tag, t in ((ED, ed_ref), (ES, es_ref))}
        rv = {tag: [int((C[n][:, :, z, t] == RV).any()) for n in models] for tag, t in ((ED, ed_ref), (ES, es_ref))}
        ring = sum(1 for n in models if (rp := rc.analyse_slice(C[n][:, :, z, ed_ref], native, z)["profile"]) is not None and rp["ring_valid_fraction"] >= RING_CLOSED_FRACTION)
        if sum(lv[ED]) == 0 and sum(rv[ED]) == 0 and sum(lv[ES]) == 0 and sum(rv[ES]) == 0:
            cover = "no cardiac label from any model (beyond the labelled ventricles)"
        elif sum(lv[ED]) == 0:
            cover = "above the labelled LV base: RV label only (may be atrial/outflow structures; unverified)"
        elif sum(lv[ES]) == 0:
            cover = "LV cavity labelled at end-diastole only (" + ("apical tip" if z <= 1 else "basal end: leaves the slice in systole") + ")"
        else:
            cover = "LV cavity labelled at end-diastole and end-systole"
        if p["near_tie"]:
            qc = "tie-sensitive/unstable labels (midway between two model slices); wall ring closed in %d of %d models" % (ring, len(models))
        elif sum(lv[ED]) == 0:
            qc = "no LV contour to assess"
        else:
            qc = f"wall ring closed at end-diastole in {ring} of {len(models)} models"
        in_reg = z in v2_region_slices
        if in_reg:
            reason = ""
        elif p["near_tie"]:
            reason = "regional analysis excluded: midway slice, interpolated labels tie-sensitive/unstable"
        elif sum(lv[ED]) == 0:
            reason = "regional analysis not applicable: no LV cavity on this slice"
        elif sum(lv[ES]) == 0:
            reason = "regional analysis not reported: no LV cavity at end-systole on this slice, so ED-to-ES regional change cannot be computed"
        else:
            reason = "regional analysis excluded: " + scan_levels[z]
        n_flags = sum(1 for r in v2_flags if int(r["scan_slice"]) == z)
        acc.append({
            "scan_slice": z, "position_mm_from_apical_end": round(pos_scan(z), 1),
            "model_slice_towards_apex": k_lo if 0 <= k_lo < nk else None, "distance_mm_towards_apex": round((zc - k_lo) * dzm, 1) if 0 <= k_lo < nk else None,
            "model_slice_towards_base": k_hi if 0 <= k_hi < nk else None, "distance_mm_towards_base": round((k_hi - zc) * dzm, 1) if 0 <= k_hi < nk else None,
            "nearest_model_slice": p["source_slice"], "distance_to_nearest_mm": round(abs(p["offset_mm"]), 1), "midway_between_model_slices": p["near_tie"],
            "anatomical_coverage_status": cover,
            "lv_cavity_models_ed_of_%d" % len(models): sum(lv[ED]), "lv_cavity_models_es": sum(lv[ES]), "rv_cavity_models_ed": sum(rv[ED]), "rv_cavity_models_es": sum(rv[ES]),
            "level_scan_grid": scan_levels[z], "contour_qc": qc, "qc_flags_in_v2": n_flags,
            "in_numerical_sum_scan_grid_B_and_C": "yes (all 12 scan slices are summed)",
            "anatomical_inclusion_verified": "no - needs clinician review (a missed cavity adds zero, like a correctly excluded slice)",
            "lv_volume_contribution_ed_ml_C_range": f"{min(slice_ml(C[n], native.spacing, ed_ref)[z] for n in models):.1f} - {max(slice_ml(C[n], native.spacing, ed_ref)[z] for n in models):.1f}",
            "lv_volume_contribution_es_ml_C_range": f"{min(slice_ml(C[n], native.spacing, es_ref)[z] for n in models):.1f} - {max(slice_ml(C[n], native.spacing, es_ref)[z] for n in models):.1f}",
            "in_volume_integration_model_grid_A": f"covered by model slice(s) {[k for k in (k_lo, k_hi) if 0 <= k < nk]} (all 10 model slices are summed)",
            "in_regional_analysis_scan_grid_v2": "yes" if in_reg else "no",
            "in_v2_review_page": "yes" if z in v2_pages else "no", "in_v2_video": "yes" if z in v2_videos else "no",
            "in_clinician_package": page_of_scan.get(z, "shown as original scan image on: " + ", ".join(sorted({pg for k, pg in page_of_model.items() if abs(scan_index_of_model(k) - z) < 1.0})) if any(abs(scan_index_of_model(k) - z) < 1.0 for k in page_of_model) else "not shown"),
            "exclusion_reason": reason if reason else ("" if z in v2_pages else "not on review pages: no label from any model at the reference frames"),
        })  # fmt: skip
    macc = []
    for k in range(nk):
        zc = scan_index_of_model(k)
        z_lo = int(np.floor(zc + 1e-9))
        w_hi = zc - z_lo
        parts = [(z_lo, 1 - w_hi)] + ([(z_lo + 1, w_hi)] if w_hi > 1e-6 else [])
        beyond = [z for z, _ in parts if z > nz - 1 or z < 0]
        blend = ", ".join(f"scan slice {min(max(z, 0), nz - 1)} x {w:.2f}" + (" (edge value held: beyond the scanned stack)" if z in beyond else "") for z, w in parts if w > 1e-6)
        slab_hi = pos_model(k) + dzm / 2
        n_reg = regions_for_level(levels[k])
        macc.append({
            "model_slice": k, "centre_mm_from_apical_end": round(pos_model(k), 1), "image_is_blend_of": blend,
            "slab_extends_beyond_scanned_stack_mm": round(max(0.0, slab_hi - nz * dz), 1),
            "lv_cavity_models_ed": cav_votes[k], "lv_cavity_models_es": sum(1 for n in models if SM[n][ES][k]["lv_cavity_mm2"] > 0),
            "rv_cavity_models_ed": sum(1 for n in models if SM[n][ED][k]["rv_cavity_mm2"] > 0), "rv_cavity_models_es": sum(1 for n in models if SM[n][ES][k]["rv_cavity_mm2"] > 0),
            "wall_ring_closed_models_ed": ring_votes[k], "level_model_grid": levels[k],
            "in_numerical_sum": "yes (all 10 model slices are summed)",
            "anatomical_inclusion_verified": "no - needs clinician review",
            "lv_volume_contribution_ed_ml_range": f"{min(slice_ml(A[n], G[n].spacing, ed_ref)[k] for n in models):.1f} - {max(slice_ml(A[n], G[n].spacing, ed_ref)[k] for n in models):.1f}",
            "lv_volume_contribution_es_ml_range": f"{min(slice_ml(A[n], G[n].spacing, es_ref)[k] for n in models):.1f} - {max(slice_ml(A[n], G[n].spacing, es_ref)[k] for n in models):.1f}",
            "in_regional_analysis": "yes" if n_reg else "no", "regions": n_reg or "",
            "in_clinician_package": page_of_model.get(k, "neighbour on appendix_B_midway_slice" if k in (int(np.floor((pos_scan(z_midway) - pos_model(0)) / dzm)), int(np.floor((pos_scan(z_midway) - pos_model(0)) / dzm)) + 1) else "not shown (in tables only)"),
            "exclusion_reason": "" if n_reg else ("no LV cavity" if cav_votes[k] < need else levels[k]),
        })  # fmt: skip
    for fname, rows in (("slice_accounting_12_scan_slices.csv", acc), ("slice_accounting_10_model_slices.csv", macc)):
        with (out / "tables" / fname).open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    # ------------------------------------------------------------------ baseline measurement tables (model grid)
    srows, rrows = [], []
    for k in range(nk):
        for n in models:
            a, b = SM[n][ED][k], SM[n][ES][k]
            red = None if a["lv_cavity_mm2"] <= 0 or b["lv_cavity_mm2"] <= 0 else 100 * (a["lv_cavity_mm2"] - b["lv_cavity_mm2"]) / a["lv_cavity_mm2"]
            o = a.get("orientation")
            srows.append({"model_slice": k, "centre_mm_from_apical_end": round(pos_model(k), 1), "level": levels[k], "model": n, "ed_phase": ed_ref, "es_phase": es_ref,
                          "lv_cavity_area_ed_mm2": round(a["lv_cavity_mm2"], 1), "lv_cavity_area_es_mm2": round(b["lv_cavity_mm2"], 1),
                          "lv_cavity_area_reduction_percent": None if red is None else round(red, 1),
                          "lv_myocardial_area_ed_mm2": round(a["lv_myocardium_mm2"], 1), "lv_myocardial_area_es_mm2": round(b["lv_myocardium_mm2"], 1),
                          "rv_cavity_area_ed_mm2_provisional": round(a["rv_cavity_mm2"], 1), "rv_cavity_area_es_mm2_provisional": round(b["rv_cavity_mm2"], 1),
                          "mean_wall_thickness_ed_mm": None if a.get("mean_wall_thickness_mm") is None else round(a["mean_wall_thickness_mm"], 1),
                          "mean_wall_thickness_es_mm": None if b.get("mean_wall_thickness_mm") is None else round(b["mean_wall_thickness_mm"], 1),
                          "orientation_ed": "not available" if o is None else (("verified from DICOM geometry + RV insertion points" if o["verified"] else "unverified") + f" ({o['source']})"),
                          "flags": " | ".join([f"{ED}: {x}" for x in a["flags"]] + [f"{ES}: {x}" for x in b["flags"]])})  # fmt: skip
            for tag, m_ in ((ED, a), (ES, b)):
                for r in m_.get("regions") or []:
                    o_ = m_.get("orientation") or {}
                    rrows.append({"model_slice": k, "level": levels[k], "model": n, "phase": tag, "sector_defined_by": f"{n} at {tag} ({o_.get('source', 'no landmarks')})",
                                  "sector": r["name"], "name_status": "provisional" if r["anatomical"] else "neutral label",
                                  "wall_thickness_mm": None if r["thickness_mm"] is None else round(r["thickness_mm"], 1),
                                  "ed_to_es_regional_change": REGIONAL_CHANGE_WITHHELD})  # fmt: skip
    for fname, rows in (("slice_measurements_model_grid.csv", srows), ("regional_wall_thickness_by_phase_model_grid.csv", rrows)):
        with (out / "tables" / fname).open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    wv = [r for r in csv.DictReader((v2 / "review" / "whole_ventricle_summary.csv").open())]
    with (out / APX / "whole_ventricle_three_methods.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "method", "role", "ventricle", "ed_phase", "es_phase", "edv_ml", "esv_ml", "sv_ml", "ef_percent", "slices_integrated", "complete_stack", "notes"])
        for n in models:
            for tag_o, role in (("A_model_grid", "provisional computational baseline"), ("B_nearest_neighbour_scan_grid", "comparison"), ("C_probability_restored_scan_grid", "comparison (unsuccessful improvement experiment)")):
                e = vcheck["models"][n][tag_o]
                edv, esv = e["sum_all_slices_ed_ml"], e["sum_all_slices_es_ml"]
                flags = next((r["flags"] for r in wv if r["model"] == n and r["ventricle"] == "LV" and r["phase_basis"].startswith("common") and r["grid"].startswith("model" if tag_o[0] == "A" else "scan")), "") if tag_o[0] != "B" else "two scan slices are copies of a neighbour; midway slices assigned by rounding"
                w.writerow([n, tag_o, role, "LV", ed_ref, es_ref, round(edv, 1), round(esv, 1), round(edv - esv, 1), round(100 * (edv - esv) / edv, 1), e["slices_integrated"], "yes", flags])

    # ------------------------------------------------------------------ page helpers
    centre_m = {n: (np.argwhere(np.isin(A[n][..., ed_ref], (LV, MYO)))[:, :2].mean(axis=0)) for n in models}
    lv_all = np.argwhere(np.any([np.isin(C[n][..., ed_ref], (LV, MYO)) for n in models], axis=0))
    centre_s = lv_all[:, :2].mean(axis=0)
    win_m = lambda n, k: np.percentile(MI[n][:, :, k, :], [1.0, 99.5])  # noqa: E731
    win_s = lambda z: np.percentile(image[:, :, z, :], [1.0, 99.5])  # noqa: E731
    n0 = models[0]
    sxy0 = np.array(g0.spacing[:2])

    def model_panel(ax, n, k, tag, t, compact=False):
        """Outlines only. No model- or phase-specific sectors or landmarks are drawn on the baseline panels."""
        rc.draw_model_panel(ax, MI[n][:, :, k, t].astype(np.float32), A[n][:, :, k, t], None, G[n].spacing, win_m(n, k), centre_m[n])
        ax.set_title(f"{short[n]}, model slice {k}, {'ED' if tag == ED else 'ES'}" if compact else f"{n} - model slice {k}, {tag} (frame {t})", fontsize=9.5, color=INK)

    def compare_panel(ax, n, z, tag, t):
        rc.draw_model_panel(ax, image[:, :, z, t], None, None, native.spacing, win_s(z), centre_s)
        for lab, colour, style, lw in ((B[n][:, :, z, t], C_NN, "solid", 1.5), (C[n][:, :, z, t], C_PROB, "dashed", 1.5)):
            for vs in ((LV,), (LV, MYO)):
                msk = np.isin(lab, vs)
                if msk.any():
                    ax.contour(msk.T.astype(float), levels=[0.5], colors=[colour], linewidths=lw, linestyles=style)
        ax.set_title(f"{short[n]}, scan slice {z}, {tag}", fontsize=9, color=INK)

    def slice_table(ax, k):
        hdr = ["Whole slice (model grid)"] + [f"{short[n]}\n{c}" for n in models for c in ("ED", "ES", "change")]

        def trio(get, nd=0, change="pct"):
            cells = []
            for n in models:
                va, vb = get(SM[n][ED][k]), get(SM[n][ES][k])
                va, vb = (None if va == 0 else va), (None if vb == 0 else vb)
                ch = rc.pct_change(va, vb)
                cells += [rc.f(va, nd), rc.f(vb, nd), {"pct": (rc.f(ch, 0, "%") if ch is not None else "n/a"), "none": "", "withheld": "not reported †"}[change]]
            return cells
        red = []
        for n in models:
            r = next(r for r in srows if r["model_slice"] == k and r["model"] == n)
            red += ["", "", rc.f(r["lv_cavity_area_reduction_percent"], 0, "%")]
        rows = [["LV cavity area (mm²)"] + trio(lambda m: m["lv_cavity_mm2"], change="none"), ["LV cavity area reduction, ED to ES"] + red,
                ["LV myocardial area (mm²) - QC only"] + trio(lambda m: m["lv_myocardium_mm2"]), ["RV cavity area (mm²) - provisional"] + trio(lambda m: m["rv_cavity_mm2"], change="none"),
                ["Cavity diameter through mid-septum (mm) †"] + trio(lambda m: m["diameters"]["axis_through_mid_septum_mm"], change="withheld"),
                ["Cavity diameter, perpendicular axis (mm) †"] + trio(lambda m: m["diameters"]["perpendicular_axis_mm"], change="withheld"),
                ["Mean wall thickness, whole ring (mm)"] + trio(lambda m: m["mean_wall_thickness_mm"], 1)]  # fmt: skip
        rc.table(ax, rows, hdr, [0.235] + [0.085] * 9, f"Slice measurements on the model grid (baseline) at ED = frame {ed_ref}, ES = frame {es_ref}; n/a = not measurable. "
                 "† axis set separately at each phase, so the change is not reported")  # fmt: skip

    def regional_tables(fig, spec, k):
        """ED and ES wall thickness in two separate tables; no ED-to-ES regional change."""
        n_reg = regions_for_level(levels[k])
        sub = spec.subgridspec(2, 2, height_ratios=[1.0, 0.3], wspace=0.05, hspace=0.12)
        for j, tag in enumerate((ED, ES)):
            ax = fig.add_subplot(sub[0, j])
            if n_reg is None:
                ax.axis("off")
                if j == 0:
                    ax.set_title("Regional wall thickness", color=INK, fontsize=10.5, loc="left", fontweight="bold")
                    ax.text(0.0, 0.8, f"Not reported for this slice: {levels[k]}.", fontsize=9.5, color=INK, transform=ax.transAxes)
                continue
            rows = []
            for i in range(n_reg):
                names, cells = [], []
                for n in models:
                    regs = SM[n][tag][k].get("regions")
                    if not regs or len(regs) != n_reg:
                        cells.append("n/a")
                        continue
                    names.append(regs[i]["name"] + ("" if regs[i]["anatomical"] else " †"))
                    cells.append(rc.f(regs[i]["thickness_mm"], 1))
                rows.append([(names[0] if names and len(set(names)) == 1 else (" | ".join(dict.fromkeys(names)) if names else f"Region {i + 1}"))] + cells)
            rc.table(ax, rows, [f"Sector, as each model\ndefined it at {tag}"] + [f"{short[n]}\nwall (mm)" for n in models], [0.37, 0.19, 0.19, 0.19],
                     f"Wall thickness at {tag} (sectors defined at {tag} only)", fontsize=8.3, scale=1.45, header_height=1.9)  # fmt: skip
        axn = fig.add_subplot(sub[1, :])
        axn.axis("off")
        axn.text(0.0, 0.95, textwrap.fill(f"ED-to-ES regional thickening and regional cavity-radius change - {REGIONAL_CHANGE_WITHHELD} The sectors in the two tables were defined separately "
                                          "(at each phase, from each model's own RV outline), so a row on the left and the same row on the right are not measurements of the same wall section. "
                                          "Sector names are provisional. † = neutral label.", 205),
                 transform=axn.transAxes, fontsize=9.2, fontweight="bold", color="#8a5200", va="top", linespacing=1.3)  # fmt: skip

    def reference_row(fig, spec, k):
        """Proposed single sector definition for this slice, drawn for review. No value on the page uses it."""
        sub = spec.subgridspec(1, 3, wspace=0.05)
        ref = REF.get(k)
        for j, (tag, t) in enumerate(((ED, ed_ref), (ES, es_ref))):
            ax = fig.add_subplot(sub[0, j])
            lab = cons[tag][k]
            rc.draw_model_panel(ax, MI[n0][:, :, k, t].astype(np.float32), lab, None, g0.spacing, win_m(n0, k), centre_m[n0])
            prof = radial_profile(lab, (g0.spacing[0], g0.spacing[1]))
            if ref is not None and prof is not None:
                c_idx = prof["centre_mm"] / sxy0
                outer = prof["endo_mm"] + np.where(np.isfinite(prof["thickness_mm"]), prof["thickness_mm"], 0.0)
                r_lab = float(min(np.nanmax(outer) + 8.0, 52.0)) if np.isfinite(outer).any() else 40.0
                for s_ in ref["sectors"]:
                    for ang, r_, kind in ((s_["theta_start_deg"], r_lab - 3.0, "line"), (s_["theta_mid_deg"], r_lab, "text")):
                        d_ = np.array([np.cos(np.deg2rad(ang)), np.sin(np.deg2rad(ang))])
                        p1 = c_idx + r_ * d_ / sxy0
                        if kind == "line":
                            ax.plot([c_idx[0], p1[0]], [c_idx[1], p1[1]], color="white", lw=1.0, ls=":")
                        else:
                            ax.text(p1[0], p1[1], s_["code"], color="white", fontsize=9, ha="center", va="center", fontweight="bold", bbox={"facecolor": "black", "edgecolor": "none", "alpha": 0.55, "pad": 1.2})
                ax.plot(*c_idx, marker="+", color="white", ms=9, mew=1.5, ls="none")
                if tag == ED and ref["landmarks_from_this_slice"]:
                    for key, marker in (("anterior_landmark", "^"), ("inferior_landmark", "v")):
                        ax.plot(*ref["landmarks"][key]["index_xyz"][:2], marker=marker, color="white", ms=9, mec="black", mew=0.9, ls="none")
            ax.set_title((f"PROPOSED reference sectors, defined once at {tag} (frame {t})\noutline = majority of the three models" if tag == ED else
                          f"The SAME sector angles shown at {tag} (frame {t})\nillustration only; + = cavity centre at this frame"), fontsize=9.5, color=INK)  # fmt: skip
        axt = fig.add_subplot(sub[0, 2])
        axt.axis("off")
        if ref is None:
            lines = ["No reference sectors are proposed for this slice: " + (levels[k] if regions_for_level(levels[k]) is None else "no RV insertion points in the end-diastolic majority outline of any slice") + "."]
        else:
            o = ref["orientation"]
            la, li = ref["landmarks"]["anterior_landmark"], ref["landmarks"]["inferior_landmark"]
            lines = ["FOR REVIEW ONLY. No number on this page uses these sectors.",
                     f"Source: {ref['source']}.",
                     "Landmarks = the two points where the RV cavity outline meets the LV wall (proposed RV insertion points)" + ("." if ref["landmarks_from_this_slice"] else " ON THE SOURCE SLICE, not this one."),
                     f"Anterior landmark: model-grid index (x, y, slice) = {tuple(la['index_xyz'])}; patient coordinates LPS = {tuple(la['lps_mm'])} mm.",
                     f"Inferior landmark: index = {tuple(li['index_xyz'])}; LPS = {tuple(li['lps_mm'])} mm.",
                     f"Which landmark is 'anterior' was decided from patient coordinates (they are {o['insertion_separation_along_anterior_superior_mm']:.0f} mm apart along the patient's anterior-superior direction), "
                     "not from where they appear on screen. Screen position alone cannot show whether the labels are right or rotated.",
                     f"Septum = the {o['septal_arc_deg']:.0f} degree arc between the landmarks" + (", split in two; the rest of the wall in four equal sectors." if ref["n_regions"] == 6 else "; four 90-degree sectors, the septal one centred on the middle of that arc."),
                     f"Names: {ref['names_status']}.",
                     "The same angles would be used for all three models and both phases, measured from each outline's own cavity centre. That makes the sectors geometrically consistent. "
                     "It does not follow tissue and is not strain."]  # fmt: skip
        axt.text(0.0, 1.0, "\n".join(textwrap.fill("• " + x, width=74, subsequent_indent="   ") for x in lines), transform=axt.transAxes, fontsize=8.3, color=INK, va="top", linespacing=1.28)

    def agreement_table(ax, k):
        hdr = ["Between the three models (model grid)", "LV cavity\noverlap (Dice)", "LV myocardium\noverlap (Dice)", "RV cavity\noverlap (Dice)", "LV cavity area\nrange (mm²)", "models with\nLV / RV label"]
        rows = []
        for tag, t in ((ED, ed_ref), (ES, es_ref)):
            cells = [tag]
            for value in (LV, MYO, RV):
                ds = [d for d in (dice(A0[a][:, :, k, i_] == value, A0[b][:, :, k, i_] == value) for a, b in combinations(models, 2) for i_ in [0 if tag == ED else 1]) if d is not None]
                cells.append(f"{min(ds):.2f} - {max(ds):.2f}" if ds else "n/a")
            areas = [float((A[n][:, :, k, t] == LV).sum()) * G[n].spacing[0] * G[n].spacing[1] for n in models]
            cells += [f"{min(areas):,.0f} - {max(areas):,.0f}", f"{sum(a_ > 0 for a_ in areas)} / {sum((A[n][:, :, k, t] == RV).any() for n in models)} of {len(models)}"]
            rows.append(cells)
        rc.table(ax, rows, hdr, [0.26, 0.14, 0.14, 0.14, 0.17, 0.13], "Model disagreement (1.00 = identical outlines). The models share one design and pretraining: agreement is not evidence of correctness", scale=1.6, header_height=1.9)

    def blend_text(k):
        return next(m_["image_is_blend_of"] for m_ in macc if m_["model_slice"] == k)

    def nearest_scan_slices(k):
        return sorted({int(np.clip(np.floor(scan_index_of_model(k) + 1e-9), 0, nz - 1)), int(np.clip(np.floor(scan_index_of_model(k) + 1e-9) + 1, 0, nz - 1))}, key=lambda z: abs(z - scan_index_of_model(k)))

    def location_page(k, name, title_word):
        zs = nearest_scan_slices(k)
        fig = plt.figure(figsize=(17, 34), facecolor="white")
        gs = fig.add_gridspec(10, 12, height_ratios=[1.25, 3.0, 3.0, 0.22, 2.6, 0.22, 3.3, 1.45, 2.3, 0.95], left=0.03, right=0.97, top=0.968, bottom=0.035, hspace=0.2, wspace=0.08)
        flags = sorted({f"{short[n]} - {tag}: {x}" for n in models for tag in (ED, ES) for x in SM[n][tag][k]["flags"] if "region" not in x and "insertion" not in x})
        banner(fig.add_subplot(gs[0, :]), "WHAT THIS PAGE SHOWS / QC",
               [f"Model slice {k}, centred {pos_model(k):.0f} mm from the apical end of the scanned stack; level: {levels[k]}. Its image is a blend: {blend_text(k)}.",
                "Rows 1-2: the model's own outlines on the resampled image it was given (the computational baseline). Row 3: original scan slices, no outlines. Row 4: a PROPOSED single set of landmarks and wall sectors for this slice, for your review.",
                f"ED-to-ES regional changes are withheld on this page. {REGIONAL_CHANGE_WITHHELD}"]
               + (["At this level the RV touches only a small part of the LV wall, so the two landmarks lie close together or are taken from another slice. Please judge the proposed landmarks and labels from the anatomy; their position on screen does not by itself show whether they are right."] if levels[k] == "apical" else [])
               + (flags[:2] if flags else []))  # fmt: skip
        for i, (tag, t) in enumerate(((ED, ed_ref), (ES, es_ref))):
            for j, n in enumerate(models):
                model_panel(fig.add_subplot(gs[1 + i, 4 * j : 4 * j + 4]), n, k, tag, t)
        axh = fig.add_subplot(gs[3, :]); axh.axis("off")
        axh.text(0, 0.1, f"BASELINE (rows above): {RESAMPLED}.   ORIGINAL SCAN IMAGES (row below, no outlines): for anatomical review.", fontsize=10, fontweight="bold", color=INK)
        for j, (z, tag, t) in enumerate([(z, tag, t) for tag, t in ((ED, ed_ref), (ES, es_ref)) for z in zs]):
            plain_panel(fig.add_subplot(gs[4, 3 * j : 3 * j + 3]), image[:, :, z, t], native.spacing, win_s(z), centre_s,
                        f"Original scan slice {z}, {tag}\n({abs(pos_scan(z) - pos_model(k)):.0f} mm from model slice {k})")
        axh = fig.add_subplot(gs[5, :]); axh.axis("off")
        axh.text(0, 0.1, "PROPOSED REFERENCE LANDMARKS AND SECTORS (one definition per slice, for all models and both phases) - for review; names provisional until confirmed. Images are resampled model-input images.",
                 fontsize=10, fontweight="bold", color=INK)  # fmt: skip
        reference_row(fig, gs[6, :], k)
        slice_table(fig.add_subplot(gs[7, :]), k)
        regional_tables(fig, gs[8, :], k)
        agreement_table(fig.add_subplot(gs[9, :]), k)
        fig.suptitle(f"{case}, series {series} - {title_word}: model slice {k} ({levels[k]} level) - contour review page", fontsize=14, color=INK, y=0.987, fontweight="bold")
        fig.text(0.5, 0.004, FOOT, fontsize=8.2, color=MUTED, ha="center", va="bottom", linespacing=1.35)
        fig.savefig(out / "pages" / f"{name}.png", dpi=100, facecolor="white")
        plt.close(fig)
        return zs[0]

    z_mid = location_page(k_mid, "page_1_midventricular", "representative midventricular slice")
    z_api = location_page(k_api, "page_2_apical", "apical slice")

    # ---- page 3: basal coverage and inclusion (to the end of the stack, labelled or not) ----------
    nb = len(basal_ks)
    fig = plt.figure(figsize=(17, 4.05 * 2 * nb + 13.5), facecolor="white")
    gs = fig.add_gridspec(2 * nb + 5, 12, height_ratios=[1.25] + [2.55] * (2 * nb) + [0.2, 2.5, 2.5, 2.0], left=0.03, right=0.97, top=0.972, bottom=0.028, hspace=0.2, wspace=0.08)
    unl_m = [k for k in basal_ks if not any((A[n][:, :, k, t] > 0).any() for n in models for t in (ed_ref, es_ref))]
    unl_s = [z for z in scan_basal if not any((lab[n][:, :, z, t] > 0).any() for lab in (B, C) for n in models for t in (ed_ref, es_ref))]
    banner(fig.add_subplot(gs[0, :]), "WHAT THIS PAGE SHOWS / QC",
           [f"Model slices {basal_ks} and original scan slices {scan_basal}: from one slice below the last slice with an LV label (model slice {k_last_lv}, scan slice {z_last_lv}) to the END of the stack, at matched frames. "
            f"Slices with no label from any model are shown too (model {unl_m or 'none'}; scan {unl_s or 'none'}), so that nothing drops out of coverage review because the models predicted background.",
            "VERIFIED: every acquired slice is included in the numerical sum. NOT VERIFIED: that the ventricular anatomy is completely and correctly identified. A ventricular cavity the models missed adds zero, exactly like a slice that is correctly left out.",
            "No basal-slice rule (valve plane) is applied. Question for review: which slices should contribute to the LV (and RV) at end-diastole and at end-systole? The models disagree here; RV values are provisional.",
            f"The last model slice extends {macc[-1]['slab_extends_beyond_scanned_stack_mm']:.0f} mm beyond the scanned stack (its image holds the edge value there)."])  # fmt: skip
    r = 1
    for tag, t in ((ED, ed_ref), (ES, es_ref)):
        for k in basal_ks:
            for j, n in enumerate(models):
                model_panel(fig.add_subplot(gs[r, 4 * j : 4 * j + 4]), n, k, tag, t)
            r += 1
    axh = fig.add_subplot(gs[r, :]); axh.axis("off")
    axh.text(0, 0.1, "BASELINE (rows above): model-input images, RESAMPLED to 1 x 1 x 10 mm (not original scan images).   ORIGINAL SCAN SLICES (rows below): no outlines, for anatomy.", fontsize=9.5, fontweight="bold", color=INK)
    span = 12 // len(scan_basal)
    for i, (tag, t) in enumerate(((ED, ed_ref), (ES, es_ref))):
        for j, z in enumerate(scan_basal):
            tagz = " - NO LABEL FROM ANY MODEL" if z in unl_s else (" - last slice with an LV label" if z == z_last_lv else "")
            plain_panel(fig.add_subplot(gs[r + 1 + i, span * j : span * j + span]), image[:, :, z, t], native.spacing, win_s(z), centre_s, f"Original scan slice {z}, {tag}{tagz}\n({pos_scan(z):.0f} mm from the apical end)")
    hdr = ["Model slice\n(centre, mm)", "Image is a blend of"] + [f"{short[n]}\n{c}" for n in models for c in ("LV ED\n(mm² / ml)", "LV ES\n(mm² / ml)", "RV ED / ES\n(mm²)")] + ["In numerical\nsum", "Anatomical\ninclusion"]
    rows = []
    for k in basal_ks:
        cells = [f"{k} ({pos_model(k):.0f})", blend_text(k).replace(" (edge value held: beyond the scanned stack)", "*").replace("scan slice ", "scan ")]
        for n in models:
            a, b = SM[n][ED][k], SM[n][ES][k]
            cells += [f"{a['lv_cavity_mm2']:,.0f} / {a['lv_cavity_mm2'] * dzm / 1000:.1f}" if a["lv_cavity_mm2"] else "none",
                      f"{b['lv_cavity_mm2']:,.0f} / {b['lv_cavity_mm2'] * dzm / 1000:.1f}" if b["lv_cavity_mm2"] else "none",
                      f"{a['rv_cavity_mm2']:,.0f} / {b['rv_cavity_mm2']:,.0f}" if (a["rv_cavity_mm2"] or b["rv_cavity_mm2"]) else "none"]  # fmt: skip
        cells += ["yes", "not verified"]
        rows.append(cells)
    rc.table(fig.add_subplot(gs[r + 3, :]), rows, hdr, [0.075, 0.155] + [0.07] * 9 + [0.07, 0.07], "What each model labels on the basal model slices. 'none' may mean correctly excluded or a missed cavity: this table cannot tell which. * = beyond the scanned stack", fontsize=8.0, scale=1.75, header_height=2.3)  # fmt: skip
    fig.suptitle(f"{case}, series {series} - basal coverage and inclusion decisions - contour review page", fontsize=14, color=INK, y=0.989, fontweight="bold")
    fig.text(0.5, 0.003, FOOT, fontsize=8.2, color=MUTED, ha="center", va="bottom", linespacing=1.35)
    fig.savefig(out / "pages" / "page_3_basal_coverage.png", dpi=92, facecolor="white")
    plt.close(fig)

    # ---- appendix A: restoration comparison on the mid and apical scan slices -----------------------
    fig = plt.figure(figsize=(17, 8.6), facecolor="white")
    gs = fig.add_gridspec(3, 12, height_ratios=[0.6, 2.0, 2.0], left=0.03, right=0.97, top=0.9, bottom=0.07, hspace=0.3, wspace=0.08)
    banner(fig.add_subplot(gs[0, :]), "APPENDIX - NOT PART OF THE MAIN REVIEW TASK",
           ["Two ways of drawing the same 10 mm prediction onto an original scan slice (LV cavity and outer wall only): solid orange = nearest-neighbour, dashed pink = probability restoration. Neither is claimed to be more accurate."])
    for row_, (z_, word) in enumerate(((z_mid, "midventricular"), (z_api, "apical"))):
        for i, (tag, t) in enumerate(((ED, ed_ref), (ES, es_ref))):
            for j, n in enumerate(models):
                compare_panel(fig.add_subplot(gs[1 + row_, 2 * (3 * i + j) : 2 * (3 * i + j) + 2]), n, z_, tag, t)
    fig.suptitle(f"{case}, series {series} - appendix A: restoration comparison on scan slices {z_mid} (mid) and {z_api} (apical)", fontsize=13, color=INK, y=0.975, fontweight="bold")
    fig.text(0.5, 0.008, "RESEARCH ESTIMATES FROM AI OUTLINES - NOT VALIDATED AGAINST EXPERT CONTOURS - NOT FOR CLINICAL USE.", fontsize=8.2, color=MUTED, ha="center", va="bottom")
    fig.savefig(out / APX / "appendix_A_restoration_comparison.png", dpi=105, facecolor="white")
    plt.close(fig)

    # ---- appendix B: midway slice --------------------------------------------------------------------
    z = z_midway
    zc = (pos_scan(z) - pos_model(0)) / dzm
    k_lo, k_hi = int(np.floor(zc)), int(np.floor(zc)) + 1
    fig = plt.figure(figsize=(17, 30), facecolor="white")
    gs = fig.add_gridspec(8, 12, height_ratios=[1.15, 3.0, 3.0, 3.0, 3.0, 0.22, 2.3, 1.9], left=0.03, right=0.97, top=0.965, bottom=0.035, hspace=0.2, wspace=0.08)
    banner(fig.add_subplot(gs[0, :]), "APPENDIX - PROBLEM SLICE, DO NOT JUDGE CONTOUR QUALITY HERE",
           [f"Original scan slice {z} lies exactly midway between model slices {k_lo} and {k_hi} ({dzm / 2:.0f} mm from each). No model prediction exists at this position.",
            "Probability restoration blends the two neighbouring predictions 50/50. Where they differ, the label depends on very small differences in probability: the labels are tie-sensitive and unstable, and parts of the wall can be missing.",
            "Nearest-neighbour restoration copies one neighbour whole (chosen by rounding). Neither placement is a prediction for this slice. Its labels are still included in scan-grid volumes; it is excluded from regional analysis.",
            f"Model-grid baseline for this region: see model slices {k_lo} and {k_hi} in the bottom image row."])  # fmt: skip
    rowspec = (("probability restoration", C, ED, ed_ref), ("nearest-neighbour restoration", B, ED, ed_ref), ("probability restoration", C, ES, es_ref), ("nearest-neighbour restoration", B, ES, es_ref))
    for i, (label, src_lab, tag, t) in enumerate(rowspec):
        plain_panel(fig.add_subplot(gs[1 + i, 0:3]), image[:, :, z, t], native.spacing, win_s(z), centre_s, f"Original scan slice {z}, {tag} (frame {t})")
        for j, n in enumerate(models):
            ax = fig.add_subplot(gs[1 + i, 3 * (j + 1) : 3 * (j + 1) + 3])
            rc.draw_model_panel(ax, image[:, :, z, t], src_lab[n][:, :, z, t], None, native.spacing, win_s(z), centre_s)
            ax.set_title(f"{short[n]}: {label}, {tag}", fontsize=9.5, color=INK)
    axh = fig.add_subplot(gs[5, :]); axh.axis("off")
    axh.text(0, 0.1, f"MODEL-GRID NEIGHBOURS at end-diastole: {RESAMPLED}", fontsize=10, fontweight="bold", color=INK)
    for j, (n, k) in enumerate((n, k) for n in models for k in (k_lo, k_hi)):
        model_panel(fig.add_subplot(gs[6, 2 * j : 2 * j + 2]), n, k, ED, ed_ref, compact=True)
    hdr = ["Area (mm²)"] + [f"{short[n]}\n{c}" for n in models for c in (f"model\nslice {k_lo}", f"model\nslice {k_hi}", f"scan {z}\nnearest", f"scan {z}\nprobability")]
    rows = []
    for tag, t in ((ED, ed_ref), (ES, es_ref)):
        for value, nm in ((LV, "LV cavity"), (MYO, "LV myocardium")):
            cells = [f"{nm}, {tag}"]
            for n in models:
                am = lambda k: float((A[n][:, :, k, t] == value).sum()) * G[n].spacing[0] * G[n].spacing[1]  # noqa: E731
                asn = lambda lab: float((lab[n][:, :, z, t] == value).sum()) * native.spacing[0] * native.spacing[1]  # noqa: E731
                cells += [f"{am(k_lo):,.0f}", f"{am(k_hi):,.0f}", f"{asn(B):,.0f}", f"{asn(C):,.0f}"]
            rows.append(cells)
    rc.table(fig.add_subplot(gs[7, :]), rows, hdr, [0.16] + [0.07] * 12, "Areas at the two neighbouring model slices and on this scan slice under each placement method (same prediction, three placements)", fontsize=8.1, scale=1.6, header_height=2.6)
    fig.suptitle(f"{case}, series {series} - appendix B: problematic midway slice, original scan slice {z}", fontsize=14, color=INK, y=0.985, fontweight="bold")
    fig.text(0.5, 0.005, "RESEARCH ESTIMATES FROM AI OUTLINES - NOT VALIDATED AGAINST EXPERT CONTOURS - NOT FOR CLINICAL USE.   Green: LV cavity. Yellow: outer LV wall. Blue: RV cavity (provisional).", fontsize=8.2, color=MUTED, ha="center", va="bottom")
    fig.savefig(out / APX / "appendix_B_midway_slice.png", dpi=105, facecolor="white")
    plt.close(fig)

    # ---- proposed reference sectors: full record for review ------------------------------------------
    ref_json = {"status": "PROPOSED for review. Not used for any reported number. Regional ED-to-ES changes will not be regenerated until this reference orientation and sector method have been reviewed.",
                "what_it_is": "One fixed set of landmarks and sector angles per model slice, defined once at the reference end-diastolic frame and applied unchanged to every model and both phases "
                              "(rays from each outline's own cavity centroid). Consistent geometric sectors only: no tissue tracking, not strain.",
                "reference_grid": {"model": n0, **g0.to_dict()}, "offset_of_each_model_grid_origin_from_reference_mm": grid_offsets_mm,
                "source_phase": {"label": ED, "frame": ed_ref}, "coordinate_convention": COORDINATE_CONVENTION,
                "names": "provisional until clinician confirmation", "slices": {}}  # fmt: skip
    for k in range(nk):
        own = {n: {tag: (None if SM[n][tag][k].get("own_orientation") is None else {q: SM[n][tag][k]["own_orientation"][q] for q in ("anterior_deg", "inferior_deg", "septal_arc_deg", "verified")}) for tag in (ED, ES)} for n in models}
        ref_json["slices"][str(k)] = {"level": levels[k], "centre_mm_from_apical_end": pos_model(k), "reference": REF.get(k),
                                      "model_and_phase_specific_landmark_angles_for_comparison_only": own}  # fmt: skip
    (out / "tables" / "proposed_reference_sectors.json").write_text(json.dumps(ref_json, indent=1, default=lambda o_: o_.tolist() if isinstance(o_, np.ndarray) else (bool(o_) if isinstance(o_, np.bool_) else float(o_))))

    # ------------------------------------------------------------------ videos + inspection sheets
    scale = 3
    font, small = ImageFont.load_default(size=17), ImageFont.load_default(size=14)
    fps = 1000.0 / float(np.median(np.diff(time_ms))) / 4.0

    def crop_box(centre, spacing, size):
        hx, hy = int(round(rc.HALF_MM / spacing[0])), int(round(rc.HALF_MM / spacing[1]))
        cx, cy = int(round(centre[0])), int(round(centre[1]))
        return max(cx - hx, 0), min(cx + hx, size[0]), max(cy - hy, 0), min(cy + hy, size[1])

    def render(img_xy, lab_xy, lo, hi, box, target_hw=None):
        x0, x1, y0, y1 = box
        g = np.clip((img_xy[x0:x1, y0:y1].T.astype(np.float32) - lo) / max(hi - lo, 1e-6), 0, 1)
        hw = (g.shape[0] * scale, g.shape[1] * scale) if target_hw is None else target_hw
        base = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((hw[1], hw[0]), Image.BICUBIC))
        rgb = np.stack([base] * 3, axis=-1).copy()
        if lab_xy is not None:
            lab = np.asarray(Image.fromarray(lab_xy[x0:x1, y0:y1].T).resize((hw[1], hw[0]), Image.NEAREST))
            for value in (RV, MYO, LV):
                msk = np.isin(lab, (LV, MYO)) if value == MYO else lab == value
                rgb[msk & ~ndimage.binary_erosion(msk, iterations=2)] = LABEL_COLOURS[value]
        return rgb

    def assemble(rows_of_panels, row_labels, col_labels, head_lines):
        sep_w = 6
        rows = []
        for panels in rows_of_panels:
            sep = np.full((panels[0].shape[0], sep_w, 3), 30, np.uint8)
            rows.append(np.concatenate([x for p_ in panels for x in (p_, sep)][:-1], axis=1))
        width = rows[0].shape[1]
        parts = []
        head = Image.new("RGB", (width, 34 + 22 * (len(head_lines) - 1)), (18, 18, 18))
        d = ImageDraw.Draw(head)
        d.text((10, 6), head_lines[0], fill=(255, 255, 255), font=font)
        for i, line in enumerate(head_lines[1:]):
            d.text((10, 32 + 22 * i), line, fill=(200, 200, 200), font=small)
        parts.append(np.asarray(head))
        w_panel = rows_of_panels[0][0].shape[1] + sep_w
        for row, rlabel in zip(rows, row_labels):
            strip = Image.new("RGB", (width, 26), (18, 18, 18))
            d = ImageDraw.Draw(strip)
            for i, label in enumerate(col_labels):
                d.text((10 + i * w_panel, 3), (label if label.startswith("Original scan") else f"{label}{rlabel}")[:int(w_panel / 8.6)], fill=(255, 255, 255), font=small)
            parts += [np.asarray(strip), row]
        frame = np.concatenate(parts, axis=0)
        return frame[: frame.shape[0] - frame.shape[0] % 2, : frame.shape[1] - frame.shape[1] % 2]

    def write_video(name, frames, pick=None, folder="videos"):
        with imageio.get_writer(out / folder / f"{name}.mp4", fps=fps, codec="libx264", quality=8, macro_block_size=1) as wr:
            for _ in range(3):
                for fr in frames:
                    wr.append_data(fr)
        pick = pick or [0, 5, 9, es_ref, 16, 20, 24, ed_ref]
        sheet = np.concatenate([frames[t] for t in pick], axis=0)
        im = Image.fromarray(sheet)
        if im.width > 1250:
            im = im.resize((1250, int(im.height * 1250 / im.width)), Image.LANCZOS)
        im.save(out / "inspection" / f"{name}_frames_{'_'.join(map(str, pick))}.png")

    def mark(t):
        return "  <- reference END-DIASTOLE" if t == ed_ref else ("  <- reference END-SYSTOLE" if t == es_ref else "")

    video_list = []
    for k, word in ((k_mid, "midventricular"), (k_api, "apical"), (k_last_lv, "basal_last_lv_labelled")):
        frames = []
        boxes = {n: crop_box(centre_m[n], G[n].spacing, G[n].size) for n in models}
        wins = {n: win_m(n, k) for n in models}
        hw = None
        for t in range(nt):
            panels = []
            for n in models:
                p_ = render(MI[n][:, :, k, t], A[n][:, :, k, t], *wins[n], boxes[n], hw)
                hw = p_.shape[:2] if hw is None else hw
                panels.append(p_)
            frames.append(assemble([panels], [""], [f"{short[n]}: resampled image + outline" for n in models],
                                   [f"{case} S{series}   BASELINE model slice {k} ({word})   frame {t} of {nt - 1}   {time_ms[t]:.0f} ms after trigger{mark(t)}",
                                    "Images are RESAMPLED to 1 x 1 x 10 mm (not original scan images). Unvalidated AI outlines. Not for clinical use.", "Played 4x slower than acquired; timing from scanner trigger times."]))  # fmt: skip
        name = f"baseline_model_slice_{k:02d}_{word}"
        write_video(name, frames)
        video_list.append(name)
    for z_, word in ((z_mid, "midventricular"), (z_midway, "midway_problem_slice"), (z_last_lv, "basal")):
        frames = []
        box = crop_box(centre_s, native.spacing, native.size)
        lo, hi = win_s(z_)
        for t in range(nt):
            scan_panel = render(image[:, :, z_, t], None, lo, hi, box)
            rows = [[scan_panel] + [render(image[:, :, z_, t], C[n][:, :, z_, t], lo, hi, box) for n in models],
                    [scan_panel] + [render(image[:, :, z_, t], B[n][:, :, z_, t], lo, hi, box) for n in models]]
            frames.append(assemble(rows, [": probability restoration", ": nearest neighbour"], ["Original scan image"] + [short[n] for n in models],
                                   [f"{case} S{series}   COMPARISON, original scan slice {z_}   frame {t} of {nt - 1}   {time_ms[t]:.0f} ms after trigger{mark(t)}",
                                    "Two ways of placing the same 10 mm prediction on a scan slice. Neither is claimed to be more accurate.", "Unvalidated AI outlines. Not for clinical use. Played 4x slower than acquired.",
                                    ("MIDWAY BETWEEN TWO MODEL SLICES: labels are tie-sensitive/unstable. Do not judge contour quality here." if z_ in midway else
                                     f"Nearest model slice is {abs(prov[models[0]][z_]['offset_mm']):.0f} mm from this scan slice.")]))  # fmt: skip
        name = f"comparison_scan_slice_{z_:02d}_{word}"
        write_video(name, frames, pick=[0, es_ref, 20, ed_ref], folder=APX)
        video_list.append(name)

    # ------------------------------------------------------------------ package documents
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "version": "v4 clinician contour-review package",
        "command": "python scripts/clinician_package.py --v2 " + v2.relative_to(ROOT).as_posix(), "case": case, "series": series,
        "source_v2_run": v2.relative_to(ROOT).as_posix(), "source_original_run": man["source_run"], "models_run_in_this_step": "none",
        "baseline": "model-grid predictions (1 x 1 x 10 mm) on the model-input (resampled) images",
        "appendix_comparisons": ["nearest-neighbour restoration to the scan grid", "probability restoration to the scan grid (unsuccessful improvement experiment; not the default)"],
        "regional_changes": REGIONAL_CHANGE_WITHHELD + " Withheld on all review pages and tables.",
        "proposed_reference_sectors": "tables/proposed_reference_sectors.json (for review; not used for any number)",
        "reference_phases": {"ed": ed_ref, "es": es_ref},
        "package_slices": {"midventricular_model_slice": k_mid, "apical_model_slice": k_api, "basal_model_slices": basal_ks, "basal_scan_slices": scan_basal,
                           "last_lv_labelled_model_slice": k_last_lv, "last_lv_labelled_scan_slice": z_last_lv, "midway_scan_slice_appendix": z_midway},
        "model_grid_levels": {str(k): levels[k] for k in range(nk)}, "ring_votes": ring_votes, "cavity_votes": cav_votes,
        "volume_integration_check": vcheck["result"], "not_verified": vcheck["not_verified"], "videos": video_list,
        "note": "No result here has been validated against expert contours.",
    }, indent=1))  # fmt: skip
    wv3 = list(csv.DictReader((out / APX / "whole_ventricle_three_methods.csv").open()))
    vt = "\n".join(f"| {r['model']} | {r['method'].split('_', 1)[1].replace('_', ' ')} | {r['role']} | {r['edv_ml']} | {r['esv_ml']} | {r['sv_ml']} | {r['ef_percent']} | {r['slices_integrated']} |" for r in wv3)
    acc_t = "\n".join(f"| {r['scan_slice']} | {r['position_mm_from_apical_end']:.0f} | {r['nearest_model_slice']} ({r['distance_to_nearest_mm']:.0f} mm) | {r['anatomical_coverage_status']} | {r['contour_qc']} | yes | not verified | "
                      f"{r['in_clinician_package']} |" for r in acc)  # fmt: skip
    macc_t = "\n".join(f"| {r['model_slice']} | {r['centre_mm_from_apical_end']:.0f} | {r['image_is_blend_of']} | {r['level_model_grid']} | {r['lv_cavity_models_ed']} / {r['lv_cavity_models_es']} | yes | not verified | "
                       f"{r['in_clinician_package']} |" for r in macc)  # fmt: skip
    ref_t = "\n".join(f"| {k} | {levels[k]} | {'this slice' if REF[k]['landmarks_from_this_slice'] else 'borrowed from another slice'} | {tuple(REF[k]['landmarks']['anterior_landmark']['lps_mm'])} | "
                      f"{tuple(REF[k]['landmarks']['inferior_landmark']['lps_mm'])} | {REF[k]['orientation']['septal_arc_deg']:.0f} | {REF[k]['n_regions']} | {REF[k]['names_status']} |" for k in sorted(REF))  # fmt: skip
    (out / APX / "volumes_and_ef_NOT_FOR_INITIAL_CONTOUR_REVIEW.md").write_text(f"""# Whole-LV volumes and EF - appendix, not for the initial contour review

{DISCLAIMER} Unvalidated model-derived values. They are kept out of the contour-review pages so that they do not steer the reading.
ED = frame {ed_ref}, ES = frame {es_ref}. Differences between methods are restoration sensitivity, not accuracy.

| Model | Method | Role | EDV (ml) | ESV (ml) | SV (ml) | EF (%) | Slices summed |
|---|---|---|---|---|---|---|---|
{vt}

- {vcheck['result']}
- {vcheck['not_verified']}
- {vcheck['caveat']}
""", encoding="utf-8", newline="\n")
    (out / "README_for_clinician.md").write_text(f"""# {case}, series {series}: request for expert review of AI outlines

**Research prototype. Not clinically validated. Not for diagnostic use.** Nothing in this package has been checked against expert
contours or clinical measurements. Model-derived volumes and ejection fractions are deliberately not shown in the review pages.

## What you are looking at

Three versions of one AI model (acdc, mnms, mnms2: same design, trained on three public datasets) outlined the LV cavity (green), the
outer LV wall (yellow) and the RV cavity (blue) on a short-axis cine stack. Agreement between them is not evidence that they are right.

The model does not work on the scan slices directly. The scan has {nz} slices {dz:.0f} mm apart; the model works on {nk} slices {dzm:.0f} mm
apart, made by blending neighbouring scan slices. So each page shows:

- **Baseline images:** the blended (resampled) images with the model's outlines. These are what the model saw, not original scan images.
- **Original scan slices:** shown separately, without outlines, for anatomy.

End-diastole is frame {ed_ref} and end-systole is frame {es_ref} for all models.

## The three review pages

| Page | Content |
|---|---|
| `pages/page_1_midventricular.png` | Representative midventricular slice (model slice {k_mid}) |
| `pages/page_2_apical.png` | Apical slice (model slice {k_api}) |
| `pages/page_3_basal_coverage.png` | Base of the heart to the end of the stack: model slices {basal_ks} and original scan slices {scan_basal}, including slices where no model outlined anything |

Videos in `videos/` show the baseline images with the three models' outlines through the whole cycle (all {nt} frames, four times slower than acquired).

## Four questions

1. **Are the LV inner and outer contours anatomically acceptable?** (pages 1 and 2, end-diastole and end-systole; say which model, if any,
   and where you would redraw.)
2. **Which basal and apical slices should contribute at end-diastole and at end-systole?** (page 3 for the base, page 2 and its video for the apex.)
   Page 3 runs to the last acquired slice on purpose. We have checked that every acquired slice enters the numerical sum. We have **not**
   checked that the ventricle is completely and correctly identified: a cavity the models missed adds zero, just like a slice that is
   correctly left out. Only you can tell these apart.
3. **Are the proposed reference landmarks and regional labels correct?** Pages 1 and 2 each have a panel "proposed reference landmarks and
   sectors": two white triangles mark where the software places the junctions of the RV with the LV wall (up = anterior, down = inferior), and
   letters name the wall sectors (A anterior, AS anteroseptal, IS inferoseptal, I inferior, IL inferolateral, AL anterolateral; at the apical
   level S, I, L, A). "Anterior" was assigned from the scanner's patient coordinates, not from position on the screen, so a label that looks
   rotated on screen is not necessarily wrong, and one that looks conventional is not necessarily right. Please judge from the anatomy.
4. **Which errors would materially affect function measurements?** (for example a missed basal slice, an outline that includes papillary
   muscle, or a wall that is drawn too thick.)

## What is deliberately not shown

- **Regional change from end-diastole to end-systole** (wall thickening, change in cavity radius). {REGIONAL_CHANGE_WITHHELD}
  The sectors used so far were set separately at each phase and by each model, so they did not describe the same piece of wall. Wall thickness
  is still listed at each phase in two separate tables; a row in one table is not the same wall section as that row in the other.
  Regional changes will be recomputed only after you have reviewed the proposed landmarks and sectors (question 3).
- **Volumes and ejection fraction.** Kept in the appendix folder for later.

## Appendix (optional, not the main task)

`{APX}/` holds a comparison of two ways of drawing the outlines back onto original scan slices, including one slice where neither
works (scan slice {z_midway} lies exactly between two model slices). Neither way is claimed to be more accurate.

## Known limitations

- The model predicts on 10 mm slices blended from scan slices acquired in separate breath-holds.
- There is no valve-plane rule at the base; right ventricle results are provisional.
- The proposed sectors are geometric: fixed angles around the cavity centre. They do not follow tissue and are not strain.
- Frames between end-diastole and end-systole are probably outside what the models were trained on.
- Image display orientation has not been confirmed against standard viewing.
""", encoding="utf-8", newline="\n")
    (out / "methods_and_qc.md").write_text(f"""# Methods and QC - {case}, series {series} - v4 clinician contour-review package

{DISCLAIMER} **Nothing here has been validated against expert contours.** No model was run in this step; predictions come from
`{v2.relative_to(ROOT).as_posix()}` (inference only, three existing checkpoints, sha256 verified).

## Changes from the v3 package

1. ED-to-ES regional changes (wall thickening, regional cavity-radius reduction) are withheld everywhere: "{REGIONAL_CHANGE_WITHHELD}"
   The earlier sectors were derived independently from each model's RV outline at each phase. Cavity-diameter change along the septal
   axis is withheld for the same reason. ED and ES wall thickness remain, in separate tables, and are not presented as the same region.
2. A single reference landmark and sector definition per slice is proposed and drawn for review. It is not used for any number.
3. The basal page runs from one slice below the last LV-labelled slice to the end of the stack and includes slices with no label.
4. The request to the clinician is reduced to four questions. Volumes/EF and the restoration comparison are in `{APX}/`.

## Baseline and comparisons

| Method | Role |
|---|---|
| A. Model grid (1 x 1 x {dzm:.0f} mm), shown on the model-input (resampled) images | **Provisional computational baseline** |
| B. Nearest-neighbour restoration to the scan grid | Comparison (appendix) |
| C. Probability restoration to the scan grid | Comparison (appendix); unsuccessful improvement experiment, not the default |

No claim is made that B or C is more accurate. On scan slices midway between two model slices ({midway}) the labels of C are
tie-sensitive and unstable; the same inputs give the same labels, and stochastic behaviour has not been demonstrated.

## Proposed reference landmarks and sectors (for review; not used for any number)

- **One definition per model slice, for all models and both phases.** Sectors are no longer redefined from each model's RV outline at each phase.
- **Reference source:** the voxel-wise majority outline of the three models at the reference end-diastolic frame ({ed_ref}) on that model slice.
  Each model's outline is first placed on one reference grid ({n0}'s model grid) by nearest neighbour in physical coordinates; the grids are
  parallel and their origins differ by {max(grid_offsets_mm.values()):.2f} mm at most.
- **Landmarks:** the two ends of the arc of LV wall that has RV cavity within 4 mm outside it (proposed RV insertion points).
- **Anterior vs inferior:** decided from the landmarks' DICOM patient coordinates (the one further along the patient's anterior-superior
  direction is anterior; at least 8 mm apart along that direction; RV on the patient's right-anterior side of the LV, normal situs assumed).
  Screen position is not used, and a region's position on screen neither confirms nor refutes its label.
- **Sectors:** basal and mid levels, six: the septal arc between the landmarks split in two, the remaining wall in four equal parts. Apical
  level, four 90-degree sectors, the septal one centred on the middle of the septal arc. Stored as absolute in-plane angles.
- **Application (not yet done):** the same angles for every model and both phases, as rays from each outline's own cavity centroid.
  This gives consistent geometric sectors. It does not track tissue and does not establish strain.
- **Borrowing:** where the end-diastolic majority outline has no usable RV contact on a slice, the angles of the nearest slice that has
  them are proposed and marked as borrowed.
- **Coordinate convention:** {COORDINATE_CONVENTION}
- **Names are provisional until a clinician confirms them.** Regional-change results will not be regenerated until the reference
  orientation and sector method have been reviewed.

| Model slice | Level | Landmarks from | Anterior landmark, LPS (mm) | Inferior landmark, LPS (mm) | Septal arc (deg) | Sectors | Names |
|---|---|---|---|---|---|---|---|
{ref_t}

Full record, including each model's own landmark angles at each phase for comparison: `tables/proposed_reference_sectors.json`.

## Coverage: what is and is not verified

- **Verified (numerical):** {vcheck['result']}
- **Not verified (anatomical):** {vcheck['not_verified']}
- No basal-slice rule and no apical extrapolation. On the model grid the last slice extends {macc[-1]['slab_extends_beyond_scanned_stack_mm']:.0f} mm
  beyond the scanned stack.

### The 12 source (scan) slices

| Scan slice | Position (mm) | Nearest model slice | What the models label | Contour QC | In numerical sum | Anatomical inclusion | In this package |
|---|---|---|---|---|---|---|---|
{acc_t}

### The 10 model slices (baseline)

| Model slice | Centre (mm) | Image is a blend of | Level | Models with LV cavity ED / ES | In numerical sum | Anatomical inclusion | In this package |
|---|---|---|---|---|---|---|---|
{macc_t}

Full tables: `tables/slice_accounting_12_scan_slices.csv`, `tables/slice_accounting_10_model_slices.csv`.

## Measurements shown on the pages (model grid, reference frames)

- Physical units throughout. LV cavity area reduction = 100 x (ED - ES) / ED for one slice; it is not ejection fraction.
- Wall thickness: rays from the cavity centroid of that frame; run of myocardium directly after the cavity; mean over a sector if at least
  80% of its rays are measurable, else n/a. Whole-ring mean wall thickness and its change are shown (no sector involved).
- Myocardial-area change is a QC observation; possible contributions are through-plane motion, contour error and partial volume.
- Papillary muscles and trabeculations: the model's cavity label defines the cavity.
- No normal ranges or thresholds. Volumes and EF: `{APX}/volumes_and_ef_NOT_FOR_INITIAL_CONTOUR_REVIEW.md`.

## Levels (model grid)

{", ".join(f"{k}: {levels[k].split(' (')[0]}" for k in range(nk))}. Closed wall ring in a majority of models at ED; thirds by position. Not confirmed against anatomical landmarks.

## Playback

All {nt} frames, slice and frame shown, timing from scanner trigger times (median interval {float(np.median(np.diff(time_ms))):.1f} ms), played four
times slower. Slices were acquired in separate breath-holds.

## Inspection before delivery

Every page and sampled frames of every video (`inspection/`) were looked at by the assistant. This checks layout, labelling and obvious
failures. It is not an anatomical review, and passing software tests does not establish anatomical accuracy.
""", encoding="utf-8", newline="\n")
    print(out.relative_to(ROOT).as_posix())
    print("model-grid levels", levels, "| ring votes", ring_votes, "| cavity votes", cav_votes)
    print("package slices: mid", k_mid, "apical", k_api, "basal model", basal_ks, "basal scan", scan_basal, "last LV model/scan", k_last_lv, z_last_lv, "| midway scan", z_midway)
    print("reference sectors:", {k: (REF[k]["landmarks_from_this_slice"], round(REF[k]["orientation"]["septal_arc_deg"]), REF[k]["orientation"]["verified"], REF[k]["n_regions"]) for k in sorted(REF)})
    print("grid offsets mm", grid_offsets_mm)
    print(vcheck["result"])
    print(vcheck["not_verified"])
    for n in models:
        for tag_o in vcheck["models"][n]:
            e = vcheck["models"][n][tag_o]
            print(n, tag_o[:1], e["sum_all_slices_ed_ml"], e["sum_all_slices_es_ml"], "reported", e["reported_edv_ml"], e["reported_esv_ml"], e["reported_equals_sum_of_all_slices"],
                  e.get("midway_slices_contribution_ed_ml", ""), e.get("midway_slices_contribution_es_ml", ""))
    for r in acc:
        print(r["scan_slice"], "|", r["anatomical_coverage_status"][:52], "|", r["contour_qc"][:60], "| reg:", r["in_regional_analysis_scan_grid_v2"], "| pkg:", r["in_clinician_package"][:50], "|", r["exclusion_reason"][:60])
    for r in macc:
        print("model", r["model_slice"], r["level_model_grid"][:28], "|", r["image_is_blend_of"][:70], "| reg", r["in_regional_analysis"], "|", r["in_clinician_package"])
    print("videos", video_list)


if __name__ == "__main__":
    main()
