"""Scoring of one checkpoint's predictions for one ACDC patient (protocol docs/protocol_public_benchmark.md; rules introduced in v0.2).

Shared by scripts/public_benchmark.py (after inference) and scripts/rescore_benchmark.py (saved predictions, no inference), so
both use identical definitions. Moved here from scripts/public_benchmark.py on 2026-12-26 (T04/T09); the earlier columns are
computed exactly as before except the cancellation split, whose regions are now mutually exclusive (T03).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import SimpleITK as sitk

from cinepipe.benchmark import (
    LV, MYO, MYO_DENSITY_G_PER_ML, RV, apical_slab, base_is_low_index, basal_distance_mm, basal_slab, cancellation, dice, ef,
    min_slice_dice, most_basal_slice, per_slice_volumes_ml, slab_dice, surface_errors_mm, volume_ml,
)
from cinepipe.convert import Grid

FAMILY = {"acdc": "ACDC", "mnms": "M&Ms", "mnms2": "M&Ms-2"}
STRUCT = ((LV, "lv_cavity"), (MYO, "lv_myocardium"), (RV, "rv_cavity"))
REFSETS = ("original", "refined_rv")


def read_xyz(p: Path) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(p))))


def load_case(pid: str, src: Path, refined_dir: Path | None) -> dict:
    """Image, native grid and reference masks at the dataset ED/ES frames.

    refined_dir None -> original ACDC masks only (the refined RV labels are not read at all).
    """
    d = src / pid
    info = dict(line.split(": ", 1) for line in (d / "Info.cfg").read_text().strip().splitlines())
    img = sitk.ReadImage(str(d / f"{pid}_4d.nii.gz"))
    arr = np.transpose(sitk.GetArrayFromImage(img)).astype(np.float32)
    sp = img.GetSpacing()
    native = Grid((0.0, 0.0, 0.0), (float(sp[0]), float(sp[1]), float(sp[2])), (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0),
                  tuple(int(v) for v in arr.shape[:3]))
    c = {"pid": pid, "info": info, "arr": arr, "native": native, "ref": {}}
    for tag in ("ED", "ES"):
        fr = int(info[tag])
        orig = read_xyz(d / f"{pid}_frame{fr:02d}_gt.nii.gz").astype(np.uint8)
        frame = read_xyz(d / f"{pid}_frame{fr:02d}.nii.gz")
        if orig.shape != arr.shape[:3] or not np.array_equal(frame, arr[..., fr - 1]):
            raise SystemExit(f"{pid} {tag}: reference/frame geometry mismatch")
        c["ref"][tag] = {"original": orig, "t": fr - 1}
        if refined_dir is not None:
            refd = read_xyz(refined_dir / f"{pid}_frame{fr:02d}.nii.gz").astype(np.uint8)
            if refd.shape != orig.shape:
                raise SystemExit(f"{pid} {tag}: refined reference geometry mismatch")
            if not (np.array_equal(orig == LV, refd == LV) and np.array_equal(orig == MYO, refd == MYO)):
                raise SystemExit(f"{pid} {tag}: refined labels change LV or MYO (expected RV only)")
            c["ref"][tag]["refined_rv"] = refd
    c["base_low"] = base_is_low_index(c["ref"]["ED"]["original"] == LV)
    return c


def read_prediction(path: Path) -> tuple[np.ndarray, tuple[float, float, float]]:
    """A saved 4D prediction (written by convert.write_4d) as (x, y, z, t) labels and its 3D spacing."""
    img = sitk.ReadImage(str(path))
    return np.transpose(sitk.GetArrayFromImage(img)).astype(np.uint8), tuple(float(v) for v in img.GetSpacing()[:3])


def score(name: str, c: dict, lab_m: np.ndarray, lab_n: np.ndarray, g2: Grid,
          refsets: tuple[str, ...] = REFSETS) -> tuple[list, list, list]:
    """Segmentation rows, function rows and (only when both references are scored) RV basal-convention rows."""
    seg_rows, fn_rows, rv_rows = [], [], []
    native, pid = c["native"], c["pid"]
    fam, seed = FAMILY[name.rsplit("_sax_", 1)[0]], int(name[-1])
    base = {"model": name, "family": fam, "seed": seed, "case": pid, "group": c["info"]["Group"],
            "slice_spacing_mm": native.spacing[2]}
    dz = native.spacing[2]
    vols = {}
    for tag in ("ED", "ES"):
        t = c["ref"][tag]["t"]
        pn, pm = lab_n[..., t], lab_m[..., t]
        for refset in refsets:
            ref = c["ref"][tag][refset]
            first = len(seg_rows)
            for v, nm in STRUCT:
                a, b = pn == v, ref == v
                assd, hd = surface_errors_mm(a, b, native.spacing)
                # v0.2 (T04): minimum per-slice Dice in this structure's basal region, defined from the scored reference
                msd = min_slice_dice(a, b, basal_slab([b], a, c["base_low"], dz))
                seg_rows.append({**base, "phase": tag, "reference": refset, "structure": nm, "dice": dice(a, b),
                                 "assd_mm": assd, "hd95_mm": hd, "vol_pred_model_grid_ml": volume_ml(pm == v, g2.spacing),
                                 "vol_pred_native_ml": volume_ml(a, native.spacing), "vol_ref_ml": volume_ml(b, native.spacing),
                                 "empty_prediction": not a.any(), "empty_reference": not b.any(),
                                 "basal_min_slice_dice": msd["min"], "basal_n_slices": msd["n_slices"],
                                 "basal_n_slices_defined": msd["n_defined"], "basal_n_pred_only": msd["n_pred_only"],
                                 "basal_n_ref_only": msd["n_ref_only"]})
                vols[(tag, refset, nm)] = (volume_ml(pm == v, g2.spacing), volume_ml(a, native.spacing),
                                           volume_ml(b, native.spacing))
            # Phase H: slice-level cancellation, LV and RV cavity (regions mutually exclusive, T03)
            for v, nm in ((LV, "lv_cavity"), (RV, "rv_cavity")):
                a, b = pn == v, ref == v
                sb = basal_slab([b], a, c["base_low"], dz)
                sa = apical_slab([b], a, c["base_low"], dz)
                cz = cancellation(per_slice_volumes_ml(a, native.spacing), per_slice_volumes_ml(b, native.spacing), sb, sa)
                seg_rows[first + [LV, MYO, RV].index(v)].update({f"cancel_{k}": x for k, x in cz.items()})
        if set(REFSETS) <= set(refsets):  # Phase F: RV basal analysis against both references on the same slices
            pr = pn == RV
            ro, rr = c["ref"][tag]["original"] == RV, c["ref"][tag]["refined_rv"] == RV
            slab = basal_slab([ro, rr], pr, c["base_low"], dz)
            nz = native.size[2]

            def bd(m):
                z = most_basal_slice(m, c["base_low"])
                return None if z is None else float(basal_distance_mm(z, c["base_low"], nz, dz))
            ps_p, ps_o, ps_r = (per_slice_volumes_ml(m, native.spacing) for m in (pr, ro, rr))
            rv_rows.append({**base, "phase": tag, "basal_slab_slices": " ".join(map(str, np.flatnonzero(slab))),
                            "basal_rv_dice_original": slab_dice(pr, ro, slab), "basal_rv_dice_refined": slab_dice(pr, rr, slab),
                            "basal_rv_vol_pred_ml": float(ps_p[slab].sum()), "basal_rv_vol_original_ml": float(ps_o[slab].sum()),
                            "basal_rv_vol_refined_ml": float(ps_r[slab].sum()),
                            "most_basal_rv_mm_from_stack_base_pred": bd(pr), "most_basal_rv_mm_from_stack_base_original": bd(ro),
                            "most_basal_rv_mm_from_stack_base_refined": bd(rr),
                            "per_slice_rv_ml_pred": " ".join(f"{x:.2f}" for x in ps_p),
                            "per_slice_rv_ml_original": " ".join(f"{x:.2f}" for x in ps_o),
                            "per_slice_rv_ml_refined": " ".join(f"{x:.2f}" for x in ps_r), "base_is_low_index": c["base_low"]})
    for refset in refsets:
        row = {**base, "reference": refset}
        for nm, short in (("lv_cavity", "lv"), ("rv_cavity", "rv")):
            for gi, grid in ((0, "model_grid"), (1, "native")):
                edv, esv = vols[("ED", refset, nm)][gi], vols[("ES", refset, nm)][gi]
                row[f"{short}_edv_{grid}_ml"], row[f"{short}_esv_{grid}_ml"], row[f"{short}_ef_{grid}"] = edv, esv, ef(edv, esv)
            redv, resv = vols[("ED", refset, nm)][2], vols[("ES", refset, nm)][2]
            row[f"{short}_edv_ref_ml"], row[f"{short}_esv_ref_ml"], row[f"{short}_ef_ref"] = redv, resv, ef(redv, resv)
        m_mg, m_n, m_r = vols[("ED", refset, "lv_myocardium")]
        row.update({"myo_vol_ed_model_grid_ml": m_mg, "myo_vol_ed_ref_ml": m_r,
                    "lv_mass_model_grid_g": m_mg * MYO_DENSITY_G_PER_ML, "lv_mass_ref_g": m_r * MYO_DENSITY_G_PER_ML})
        fn_rows.append(row)
    return seg_rows, fn_rows, rv_rows


def cohort_manifest(pids: list[str], zips_dir: Path) -> dict:
    """Patient list plus sha256 of each unchanged source zip (used by the lock, T07)."""
    import hashlib
    return {"patients": sorted(pids),
            "source_sha256": {p: hashlib.sha256((zips_dir / f"{p}.zip").read_bytes()).hexdigest() for p in sorted(pids)}}


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")
