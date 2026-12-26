"""Nine-checkpoint public benchmark + RV annotation-convention scoring (Phases E, F, H). Inference only; no training.

Protocol: docs/protocol_public_benchmark.md. Two case sets:
  pilot   the 10 ACDC test patients examined on 2026-11-29 (data/raw/acdc/selection.json): implementation verification only
  locked  the remaining 40 ACDC test patients: refused unless configs/public_benchmark_lock.json exists and its recorded
          sha256 of the protocol matches the current protocol file (the user creates the lock after approving the protocol)
Every prediction is scored against BOTH the original ACDC masks and the Zhao 2024 refined RV masks (identical predictions).
Model-space predictions (model grid) and native-space restorations (nearest neighbour, scan grid) are written to separate
folders. Patient is the unit: seeds, phases and slices are never counted as patients.

  "$PY" -I scripts/public_benchmark.py --set pilot --reproduce runs/20261129_080830_ACDC_public_reference_pilot
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import SimpleITK as sitk  # noqa: E402
import torch  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark import (  # noqa: E402
    LV, MYO, MYO_DENSITY_G_PER_ML, RV, apical_slab, base_is_low_index, basal_distance_mm, basal_slab, cancellation, dice, ef,
    most_basal_slice, per_slice_volumes_ml, slab_dice, surface_errors_mm, volume_ml,
)
from cinepipe.checkpoint import load_model_config, load_segmentation_model  # noqa: E402
from cinepipe.convert import Grid, write_4d  # noqa: E402
from cinepipe.preprocess import label_centroid_lps, labels_model_to_native, model_grid, native_to_model  # noqa: E402
from cinepipe.segment import segment_cine  # noqa: E402

sitk.ProcessObject.SetGlobalWarningDisplay(False)
MODELS = [f"{d}_sax_{s}" for d in ("acdc", "mnms", "mnms2") for s in (0, 1, 2)]
FAMILY = {"acdc": "ACDC", "mnms": "M&Ms", "mnms2": "M&Ms-2"}
STRUCT = ((LV, "lv_cavity"), (MYO, "lv_myocardium"), (RV, "rv_cavity"))
PILOT_SRC = ROOT / "data/processed/acdc_pilot/source"
LOCKED_ZIPS = ROOT / "data/raw/acdc/testing_remaining"
LOCKED_SRC = ROOT / "data/processed/acdc_locked/source"
REFINED = ROOT / "data/processed/acdc_refined_rv/labelsTs"
PROTOCOL = ROOT / "docs/protocol_public_benchmark.md"
LOCK = ROOT / "configs/public_benchmark_lock.json"
log = logging.getLogger("bench")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_xyz(p: Path) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(p))))


def case_list(which: str) -> tuple[list[str], Path]:
    sel = json.loads((ROOT / "data/raw/acdc/selection.json").read_text())["selected"]
    if which == "pilot":
        return sel, PILOT_SRC
    if not LOCK.exists():
        raise SystemExit("locked set refused: no configs/public_benchmark_lock.json (protocol not yet approved and locked)")
    lock = json.loads(LOCK.read_text())
    if lock.get("protocol_sha256") != sha(PROTOCOL):
        raise SystemExit("locked set refused: protocol changed since it was locked")
    pids = [f"patient{i}" for i in range(101, 151) if f"patient{i}" not in sel]
    for pid in pids:  # unpack images + masks only, from the unchanged zips
        d = LOCKED_SRC / pid
        if not d.exists():
            with zipfile.ZipFile(LOCKED_ZIPS / f"{pid}.zip") as z:
                for n in z.namelist():
                    if n.endswith((".nii.gz", "Info.cfg")) and ".." not in n:
                        d.mkdir(parents=True, exist_ok=True)
                        (d / Path(n).name).write_bytes(z.read(n))
    return pids, LOCKED_SRC


def load_case(pid: str, src: Path) -> dict:
    d = src / pid
    info = dict(line.split(": ", 1) for line in (d / "Info.cfg").read_text().strip().splitlines())
    img = sitk.ReadImage(str(d / f"{pid}_4d.nii.gz"))
    arr = np.transpose(sitk.GetArrayFromImage(img)).astype(np.float32)
    sp = img.GetSpacing()
    native = Grid((0.0, 0.0, 0.0), (float(sp[0]), float(sp[1]), float(sp[2])), (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), tuple(int(v) for v in arr.shape[:3]))
    c = {"pid": pid, "info": info, "arr": arr, "native": native, "ref": {}}
    for tag in ("ED", "ES"):
        fr = int(info[tag])
        orig = read_xyz(d / f"{pid}_frame{fr:02d}_gt.nii.gz").astype(np.uint8)
        refd = read_xyz(REFINED / f"{pid}_frame{fr:02d}.nii.gz").astype(np.uint8)
        frame = read_xyz(d / f"{pid}_frame{fr:02d}.nii.gz")
        if orig.shape != arr.shape[:3] or refd.shape != orig.shape or not np.array_equal(frame, arr[..., fr - 1]):
            raise SystemExit(f"{pid} {tag}: reference/frame geometry mismatch")
        if not (np.array_equal(orig == LV, refd == LV) and np.array_equal(orig == MYO, refd == MYO)):
            raise SystemExit(f"{pid} {tag}: refined labels change LV or MYO (expected RV only)")
        c["ref"][tag] = {"original": orig, "refined_rv": refd, "t": fr - 1}
    c["base_low"] = base_is_low_index(c["ref"]["ED"]["original"] == LV)
    return c


def infer(model, cfg, c, device) -> tuple[np.ndarray, np.ndarray, Grid]:
    """Exactly the pilot's two-pass procedure (scripts/public_reference_pilot.py)."""
    amp = getattr(torch, cfg["inference"]["amp_dtype"])
    spacing = tuple(float(v) for v in cfg["input"]["spacing_mm"])
    patch = tuple(int(v) for v in cfg["input"]["patch_size"])
    native, arr = c["native"], c["arr"]
    fov = native.index_to_physical([(native.size[0] - 1) / 2, (native.size[1] - 1) / 2, 0])
    g1 = model_grid(native, fov, spacing=spacing, size_xy=patch[:2], z_mode="resample")
    l1, _ = segment_cine(model, native_to_model(arr, native, g1, False), cfg["view"], patch, device, amp)
    centre = label_centroid_lps(np.isin(l1, (LV, MYO)).any(axis=-1).astype(np.uint8) * LV, g1, (LV,))
    if centre is None:
        return None, None, None
    g2 = model_grid(native, centre, spacing=spacing, size_xy=patch[:2], z_mode="resample")
    lab_m, _ = segment_cine(model, native_to_model(arr, native, g2, False), cfg["view"], patch, device, amp)
    return lab_m, labels_model_to_native(lab_m, native, g2, False), g2


def score(name: str, c: dict, lab_m, lab_n, g2: Grid) -> tuple[list, list, list]:
    seg_rows, fn_rows, rv_rows = [], [], []
    native, pid = c["native"], c["pid"]
    fam, seed = FAMILY[name.rsplit("_sax_", 1)[0]], int(name[-1])
    base = {"model": name, "family": fam, "seed": seed, "case": pid, "group": c["info"]["Group"], "slice_spacing_mm": native.spacing[2]}
    vols = {}
    for tag in ("ED", "ES"):
        t = c["ref"][tag]["t"]
        pn, pm = lab_n[..., t], lab_m[..., t]
        for refset in ("original", "refined_rv"):
            ref = c["ref"][tag][refset]
            for v, nm in STRUCT:
                a, b = pn == v, ref == v
                assd, hd = surface_errors_mm(a, b, native.spacing)
                seg_rows.append({**base, "phase": tag, "reference": refset, "structure": nm, "dice": dice(a, b),
                                 "assd_mm": assd, "hd95_mm": hd, "vol_pred_model_grid_ml": volume_ml(pm == v, g2.spacing),
                                 "vol_pred_native_ml": volume_ml(a, native.spacing), "vol_ref_ml": volume_ml(b, native.spacing),
                                 "empty_prediction": not a.any()})
                vols[(tag, refset, nm)] = (volume_ml(pm == v, g2.spacing), volume_ml(a, native.spacing), volume_ml(b, native.spacing))
            # Phase H: slice-level cancellation, LV and RV cavity
            for v, nm in ((LV, "lv_cavity"), (RV, "rv_cavity")):
                a, b = pn == v, ref == v
                sb = basal_slab([b], a, c["base_low"], native.spacing[2])
                sa = apical_slab([b], a, c["base_low"], native.spacing[2])
                cz = cancellation(per_slice_volumes_ml(a, native.spacing), per_slice_volumes_ml(b, native.spacing), sb, sa)
                seg_rows[-3 + [LV, MYO, RV].index(v)].update({f"cancel_{k}": x for k, x in cz.items()})
        # Phase F: RV basal analysis against both references on the same slices
        pr = pn == RV
        ro, rr = c["ref"][tag]["original"] == RV, c["ref"][tag]["refined_rv"] == RV
        slab = basal_slab([ro, rr], pr, c["base_low"], native.spacing[2])
        nz, dz = native.size[2], native.spacing[2]
        def bd(m):  # noqa: E306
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
    for refset in ("original", "refined_rv"):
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


def write_csv(path: Path, rows: list[dict]) -> None:
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=("pilot", "locked"), default="pilot")
    ap.add_argument("--models", nargs="+", default=MODELS)
    ap.add_argument("--reproduce", type=Path, help="earlier pilot run to compare seed-0 model-grid masks against")
    args = ap.parse_args()
    pids, src = case_list(args.set)
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_public_benchmark_{args.set}"
    out.mkdir(parents=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(out / "run.log", encoding="utf-8"), logging.StreamHandler()])
    logging.getLogger("httpx").setLevel(logging.WARNING)
    log.info(DISCLAIMER)
    log.info("set=%s cases=%s models=%s", args.set, pids, args.models)
    cases = {p: load_case(p, src) for p in pids}
    device = torch.device("cuda")
    seg, fn, rvb, fails, repro, ckpts, timing = [], [], [], [], [], {}, {}
    for name in args.models:
        cfg = load_model_config(ROOT / f"configs/seg_{name}.yaml")
        loaded = load_segmentation_model(cfg)
        model = loaded.model.to(device)
        ckpts[name] = {**cfg["checkpoint"], "sha256_verified_at_load": loaded.weights_sha256}
        for pid, c in cases.items():
            t0 = time.perf_counter()
            lab_m, lab_n, g2 = infer(model, cfg, c, device)
            if lab_m is None:
                fails.append({"model": name, "case": pid, "failure": "no LV/myocardium in pass 1"})
                log.error("[%s] %s failed", name, pid)
                continue
            for sub, arr, grid in (("predictions_model_space", lab_m, g2), ("predictions_native_nn", lab_n, c["native"])):
                (out / sub / name).mkdir(parents=True, exist_ok=True)
                write_4d(arr, grid, out / sub / name / f"{pid}.nii.gz", 1.0)
            s, f, r = score(name, c, lab_m, lab_n, g2)
            seg += s
            fn += f
            rvb += r
            timing[f"{name}|{pid}"] = round(time.perf_counter() - t0, 2)
            if args.reproduce and name.endswith("_0"):
                old_p = args.reproduce / "predictions" / name / f"{pid}_mask_model_grid.nii.gz"
                old = np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(old_p))))  # (x, y, z, t), as written by write_4d
                same_shape = old.shape == lab_m.shape
                repro.append({"model": name, "case": pid, "same_shape": same_shape,
                              "voxels_differing": int((old != lab_m).sum()) if same_shape else None,
                              "voxels_total": int(lab_m.size), "frames_differing": int(((old != lab_m).reshape(-1, lab_m.shape[-1]).any(0)).sum()) if same_shape else None})
            log.info("[%s] %s %.1f s", name, pid, time.perf_counter() - t0)
        del model
        torch.cuda.empty_cache()
    for fname, rows in (("segmentation_metrics.csv", seg), ("function_metrics.csv", fn), ("rv_basal_convention.csv", rvb),
                        ("failures.csv", fails), ("reproduction_seed0.csv", repro)):
        if rows:
            write_csv(out / fname, rows)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "set": args.set, "cases": pids,
        "command": "python scripts/public_benchmark.py " + " ".join(sys.argv[1:]), "training": "none (inference only)",
        "protocol": {"path": PROTOCOL.relative_to(ROOT).as_posix(), "sha256": sha(PROTOCOL) if PROTOCOL.exists() else None},
        "checkpoints": ckpts, "references": {"original": "ACDC expert masks (Bernard 2018, CC BY-NC-SA 4.0)",
                                             "refined_rv": "Zhao 2024 refined RV labels, gitlab.tudelft.nl/yidongzhao/rvot_seg @24ab91d5"},
        "pipeline": "two-pass inference identical to scripts/public_reference_pilot.py; volumes on the model grid (primary) and on the "
                    "scan grid after nearest-neighbour restoration (secondary); Dice/ASSD/HD95 on the scan grid",
        "timing_s": timing}, indent=1), encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
