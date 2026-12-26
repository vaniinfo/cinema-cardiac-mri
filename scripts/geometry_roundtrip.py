"""Phase G parts 1-2: label-only geometry round trip (no neural network).

Expert masks are moved scan grid -> model grid (1 x 1 x 10 mm, 192 x 192; nearest neighbour, as upstream does for labels)
-> scan grid, by two inverse implementations:
  A  project restoration: cinepipe.preprocess.labels_model_to_native (separable nearest-slice copy, physical coordinates)
  B  generic physical resampler: SimpleITK 3D nearest-neighbour resampling with the full grid geometry (independent check)
Any loss here is geometry, not model error. Model grids are the ones the seed-0 pilot actually used (read from its manifest),
so the round trip reproduces the real windows. A synthetic phantom on an oblique 8 mm stack (the slice spacing of our Philips
SAX series) shows what 8 -> 10 -> 8 mm does without any model and without patient data.

Pilot cases only (previously examined). Usage:
  "$PY" -I scripts/geometry_roundtrip.py --pilot-run runs/20261129_080830_ACDC_public_reference_pilot
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import SimpleITK as sitk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark import (  # noqa: E402
    LV, MYO, RV, apical_slab, base_is_low_index, basal_slab, dice, per_slice_volumes_ml, surface_errors_mm, volume_ml,
)
from cinepipe.convert import Grid, from_sitk, to_sitk  # noqa: E402
from cinepipe.preprocess import _resample, labels_model_to_native, model_grid, restoration_provenance  # noqa: E402

sitk.ProcessObject.SetGlobalWarningDisplay(False)
SRC = ROOT / "data/processed/acdc_pilot/source"
REFINED = ROOT / "data/processed/acdc_refined_rv/labelsTs"
STRUCT = ((LV, "lv_cavity"), (MYO, "lv_myocardium"), (RV, "rv_cavity"))


def grid_from(d: dict) -> Grid:
    return Grid(tuple(d["origin"]), tuple(d["spacing"]), tuple(d["direction"]), tuple(d["size"]))


def roundtrip(lab: np.ndarray, native: Grid, mg: Grid) -> dict:
    fwd = from_sitk(_resample(to_sitk(lab.astype(np.uint8), native), mg, sitk.sitkNearestNeighbor))
    inv_a = labels_model_to_native(fwd[..., None], native, mg, False)[..., 0]
    inv_b = from_sitk(_resample(to_sitk(fwd.astype(np.uint8), mg), native, sitk.sitkNearestNeighbor))
    return {"model": fwd, "A": inv_a, "B": inv_b}


def compare(lab, rt, native: Grid, mg: Grid, base_low: bool, tag: dict) -> list[dict]:
    rows = []
    for v, nm in STRUCT:
        ref = lab == v
        if not ref.any():
            continue
        r = {**tag, "structure": nm, "volume_native_ml": round(volume_ml(ref, native.spacing), 2),
             "volume_model_grid_ml": round(volume_ml(rt["model"] == v, mg.spacing), 2)}
        r["model_grid_volume_change_pct"] = round(100 * (r["volume_model_grid_ml"] / r["volume_native_ml"] - 1), 2)
        for k in ("A", "B"):
            m = rt[k] == v
            assd, hd = surface_errors_mm(m, ref, native.spacing)
            ps_ref, ps = per_slice_volumes_ml(ref, native.spacing), per_slice_volumes_ml(m, native.spacing)
            sb = basal_slab([ref], m, base_low, native.spacing[2])
            sa = apical_slab([ref], m, base_low, native.spacing[2])
            r.update({f"{k}_volume_ml": round(volume_ml(m, native.spacing), 2),
                      f"{k}_volume_change_pct": round(100 * (volume_ml(m, native.spacing) / r["volume_native_ml"] - 1), 2),
                      f"{k}_dice": round(dice(m, ref), 4), f"{k}_assd_mm": None if assd is None else round(assd, 3),
                      f"{k}_hd95_mm": None if hd is None else round(hd, 2),
                      f"{k}_basal_change_ml": round(float((ps - ps_ref)[sb].sum()), 2),
                      f"{k}_apical_change_ml": round(float((ps - ps_ref)[sa].sum()), 2),
                      f"{k}_slices_lost": int(((ps_ref > 0) & (ps == 0)).sum()),
                      f"{k}_slices_added": int(((ps_ref == 0) & (ps > 0)).sum())})
        r["A_vs_B_voxels_differing"] = int(((rt["A"] == v) != (rt["B"] == v)).sum())
        rows.append(r)
    return rows


def phantom(native: Grid) -> np.ndarray:
    """Truncated ellipsoids (LV cavity, myocardial shell, RV crescent) in physical coordinates; base at slice 0."""
    ijk = np.stack(np.meshgrid(*[np.arange(n) for n in native.size], indexing="ij"), -1).reshape(-1, 3)
    p = native.index_to_physical(ijk) - native.index_to_physical(np.array(native.size) / 2 - 0.5)
    u = p @ native.matrix()  # coordinates along the native axes (mm)
    x, y, z = u[:, 0], u[:, 1], u[:, 2]
    zc = z + 40  # base near slice 0
    lab = np.zeros(len(u), np.uint8)
    inner = (x / 25) ** 2 + (y / 25) ** 2 + ((zc - 10) / 75) ** 2 <= 1
    outer = (x / 33) ** 2 + (y / 33) ** 2 + ((zc - 10) / 82) ** 2 <= 1
    rv = ((x + 38) / 22) ** 2 + (y / 34) ** 2 + ((zc - 15) / 65) ** 2 <= 1
    keep = zc >= -5
    lab[outer & keep] = MYO
    lab[inner & keep] = LV
    lab[rv & keep & ~outer] = RV
    return lab.reshape(native.size)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot-run", type=Path, required=True)
    args = ap.parse_args()
    man = json.loads((args.pilot_run / "manifest.json").read_text())
    sel = man["dataset"]["cases"]
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_geometry_roundtrip_labels_only"
    out.mkdir(parents=True)
    rows, prov_rows = [], []
    for pid in sel:
        info = dict(line.split(": ", 1) for line in (SRC / pid / "Info.cfg").read_text().strip().splitlines())
        rec = man["per_case"][f"acdc_sax_0|{pid}"]
        native, mg = grid_from(rec["native_grid"]), grid_from(rec["model_grid"])
        prov = restoration_provenance(native, mg)
        for p in prov:
            prov_rows.append({"case": pid, **p})
        ed_gt = np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(SRC / pid / f"{pid}_frame{int(info['ED']):02d}_gt.nii.gz"))))
        base_low = base_is_low_index(ed_gt == LV)
        for phase, fr in (("ED", int(info["ED"])), ("ES", int(info["ES"]))):
            for refset, path in (("original", SRC / pid / f"{pid}_frame{fr:02d}_gt.nii.gz"), ("refined_rv", REFINED / f"{pid}_frame{fr:02d}.nii.gz")):
                lab = np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(path)))).astype(np.uint8)
                if lab.shape != tuple(native.size):
                    raise SystemExit(f"{pid} {refset}: shape {lab.shape} != native {native.size}")
                rt = roundtrip(lab, native, mg)
                tag = {"source": "ACDC pilot", "case": pid, "phase": phase, "reference": refset, "slice_spacing_mm": native.spacing[2],
                       "inplane_mm": round(native.spacing[0], 4), "copied_slices": sum(p["copy_of_previous"] for p in prov),
                       "midway_slices": sum(p["near_tie"] for p in prov),
                       "slices_outside_model_grid": sum(p["source_slice"] is None for p in prov),
                       "max_abs_offset_mm": max(abs(p["offset_mm"]) for p in prov if p["offset_mm"] is not None)}
                rows += compare(lab, rt, native, mg, base_low, tag)
    # synthetic oblique stacks: 8 mm (our Philips SAX spacing), plus 10 mm and 5 mm controls
    th = np.deg2rad(30)
    rot = np.array([[np.cos(th), 0, np.sin(th)], [0, 1, 0], [-np.sin(th), 0, np.cos(th)]])
    for dz, nz in ((8.0, 14), (10.0, 11), (5.0, 22)):
        native = Grid((10.0, -20.0, 5.0), (1.3, 1.3, dz), tuple(rot.reshape(-1)), (200, 200, nz))
        lab = phantom(native)
        centre = native.index_to_physical(np.array([100, 100, 0.0]))
        mg = model_grid(native, centre, spacing=(1.0, 1.0, 10.0), size_xy=(192, 192), z_mode="resample")
        prov = restoration_provenance(native, mg)
        for p in prov:
            prov_rows.append({"case": f"phantom_{dz:g}mm", **p})
        tag = {"source": "synthetic phantom", "case": f"phantom_{dz:g}mm", "phase": "-", "reference": "phantom", "slice_spacing_mm": dz,
               "inplane_mm": 1.3, "copied_slices": sum(p["copy_of_previous"] for p in prov), "midway_slices": sum(p["near_tie"] for p in prov),
               "slices_outside_model_grid": sum(p["source_slice"] is None for p in prov),
               "max_abs_offset_mm": max(abs(p["offset_mm"]) for p in prov if p["offset_mm"] is not None)}
        rows += compare(lab, roundtrip(lab, native, mg), native, mg, True, tag)

    for name, rr in (("roundtrip_metrics.csv", rows), ("slice_provenance.csv", prov_rows)):
        keys = list(dict.fromkeys(k for r in rr for k in r))
        with (out / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rr)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "model_run": False,
        "command": f"python scripts/geometry_roundtrip.py --pilot-run {args.pilot_run.as_posix()}",
        "cases": sel, "model_grids_from": args.pilot_run.as_posix() + "/manifest.json (acdc_sax_0 windows)",
        "forward": "SimpleITK nearest neighbour, labels, native -> model grid (upstream uses nearest for labels)",
        "inverse_A": "cinepipe.preprocess.labels_model_to_native", "inverse_B": "SimpleITK 3D nearest neighbour, full geometry",
        "references": ["ACDC original expert masks", "Zhao 2024 refined RV labels (data/raw/acdc_refined_rv_zhao2024)"],
        "phantom": "ellipsoid LV/MYO/RV, 30 degree oblique stack, in-plane 1.3 mm, slice spacing 8 / 10 / 5 mm"}, indent=1), encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
