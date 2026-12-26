"""Convert one SAX cine stack from a DICOM export, segment all phases, measure, render.

Usage (project root, Git Bash):
    source scripts/env.sh
    "$PY" -I scripts/run_case.py --export <export> --case <case key> --series <series> \
        --models acdc_sax_0 mnms_sax_0 mnms2_sax_0

Requires the inventory (scripts/inventory_dicom.py). Writes the native 4D NIfTI to
data/processed/<export>/<case>/S<series>/ and results to runs/<timestamp>_<case>_S<series>/.
Research prototype - outputs are not clinically validated. No identifiers are logged.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import pickle
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.checkpoint import load_model_config, load_segmentation_model  # noqa: E402
from cinepipe.convert import load_stack, write_4d  # noqa: E402
from cinepipe.measure import LV, MYO, NAMES, RV, dice, function_summary, stack_flags, volumes_ml  # noqa: E402
from cinepipe.preprocess import (  # noqa: E402
    base_to_apex_is_ascending,
    label_centroid_lps,
    labels_model_to_native,
    model_grid,
    native_to_model,
)
from cinepipe.segment import segment_cine  # noqa: E402
from cinepipe.viz import LABEL_HEX, write_contact_sheet, write_side_by_side_mp4  # noqa: E402

log = logging.getLogger("run_case")


def segment_variant(model, cfg, arr, native, centre, z_mode, flip_z, device, amp):
    """native images -> model grid -> labels -> native grid. Returns (native labels, model labels, grid, stats)."""
    spacing = tuple(float(v) for v in cfg["input"]["spacing_mm"])
    patch = tuple(int(v) for v in cfg["input"]["patch_size"])
    grid = model_grid(native, centre, spacing=spacing, size_xy=patch[:2], z_mode=z_mode)
    images = native_to_model(arr, native, grid, flip_z)
    labels_model, stats = segment_cine(model, images, cfg["view"], patch, device, amp)
    labels_native = labels_model_to_native(labels_model, native, grid, flip_z)
    return labels_native, labels_model, grid, stats


def plot_curves(time_ms, vols, summary, title, path):
    """Volume-time curves, one y axis (ml). Colours follow the structure, as in the video overlay."""
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=150)
    fig.patch.set_facecolor("#fcfcfb")
    ax.set_facecolor("#fcfcfb")
    series = [("lv", "LV cavity", LABEL_HEX[LV]), ("rv", "RV cavity", LABEL_HEX[RV]), ("myo", "LV myocardium", LABEL_HEX[MYO])]
    ends = sorted(((vols[k][-1], lab) for k, lab, _ in series))
    span = max(float(np.max(vols[k])) for k, _, _ in series)
    y_lab, last = {}, -1e9
    for y, lab in ends:  # keep direct labels at least 6% of the range apart
        last = max(y, last + 0.06 * span)
        y_lab[lab] = last
    for key, label, colour in series:
        ax.plot(time_ms, vols[key], color=colour, lw=2, label=label, solid_capstyle="round")
        ax.annotate(label, (time_ms[-1], y_lab[label]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=8, color="#52514e")  # fmt: skip
    for key, colour, dy, va in (("lv", LABEL_HEX[LV], -11, "top"), ("rv", LABEL_HEX[RV], 9, "bottom")):
        for phase_key, tag in (("ed_phase", "ED"), ("es_phase", "ES")):
            t = summary[key][phase_key]
            ax.plot(time_ms[t], vols[key][t], "o", ms=7, color=colour, mec="#fcfcfb", mew=2, zorder=3)
            ax.annotate(f"{key.upper()} {tag} {vols[key][t]:.0f} ml", (time_ms[t], vols[key][t]), xytext=(0, dy),
                        textcoords="offset points", ha="center", va=va, fontsize=8, color="#0b0b0b")  # fmt: skip
    ax.set_xlabel("Trigger time (ms, mean over slices)", fontsize=9, color="#52514e")
    ax.set_ylabel("Volume (ml)", fontsize=9, color="#52514e")
    ax.set_ylim(0, span * 1.15)
    ax.set_xlim(0, time_ms[-1] * 1.22)
    ax.grid(axis="y", color="#e1e0d9", lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    ax.tick_params(colors="#898781", labelsize=8, length=0)
    ax.legend(loc="lower left", fontsize=8, frameon=False, ncols=3, bbox_to_anchor=(0, 1.0))
    ax.set_title(title, fontsize=10, color="#0b0b0b", loc="left", pad=30)
    fig.text(0.01, 0.01, DISCLAIMER, fontsize=7, color="#898781")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--export", required=True)
    ap.add_argument("--case", required=True)
    ap.add_argument("--series", type=int, required=True)
    ap.add_argument("--models", nargs="+", default=["acdc_sax_0"])
    ap.add_argument("--dicom-dir", default="DICOM ALL")
    args = ap.parse_args()

    key = f"{args.case}_S{args.series}"
    run_dir = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_{key}"
    run_dir.mkdir(parents=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(run_dir / "run.log", encoding="utf-8"), logging.StreamHandler()])  # fmt: skip
    logging.getLogger("httpx").setLevel(logging.WARNING)
    log.info(DISCLAIMER)

    # ---- select the stack from the inventory (metadata only) -----------------
    inv = ROOT / "data/processed" / args.export / "inventory"
    with (inv / "frames.pkl").open("rb") as f:
        frames = pickle.load(f)  # noqa: S301 - written by our inventory script
    recs = [r for r in frames if r["container"].startswith(args.case) and r["series_number"] == args.series]
    if not recs:
        raise SystemExit(f"No frames for {key} in the inventory")
    if len({(r["series_hash"], r["image_type"], r["iop"]) for r in recs}) != 1:
        raise SystemExit("Series contains more than one stack; refusing to combine.")
    zip_path = ROOT / "data/raw" / args.export / args.dicom_dir / recs[0]["container"]

    # ---- conversion to native-geometry 4D NIfTI ------------------------------
    arr, native, trig, info = load_stack(zip_path, recs)
    time_ms = trig.mean(axis=0)
    dt_ms = float(np.median(np.diff(time_ms)))
    hr = sorted({r["heart_rate"] for r in recs if r["heart_rate"]})
    out_dir = ROOT / "data/processed" / args.export / args.case / f"S{args.series}"
    out_dir.mkdir(parents=True, exist_ok=True)
    write_4d(arr, native, out_dir / "sax_native.nii.gz", dt_ms)
    flip_z = not base_to_apex_is_ascending(native)
    conversion = {
        "source": f"data/raw/{args.export}/{args.dicom_dir}/{recs[0]['container']}",
        "series_number": args.series,
        "scanner": f"{recs[0]['manufacturer']} {recs[0]['model']} {recs[0]['field_strength']}T",
        "array_convention": "arr[x=DICOM column, y=DICOM row, z ascending along row x col normal, t by trigger time]",
        "coordinate_system": "DICOM patient LPS, mm",
        "native_grid": native.to_dict(),
        "slice_thickness_mm": recs[0]["slice_thickness"],
        "trigger_time_ms_mean_over_slices": [round(float(v), 1) for v in time_ms],
        "trigger_time_ms_range_over_slices_max": float((trig.max(axis=0) - trig.min(axis=0)).max()),
        "heart_rate_bpm": hr,
        "slice_order_native": "apex->base" if flip_z else "base->apex",
        "slice_order_basis": "anatomical prior on LV long-axis direction (normal situs assumed); not visually confirmed",
        **info,
    }
    with (out_dir / "conversion_manifest.json").open("w", encoding="utf-8") as f:
        json.dump(conversion, f, indent=1)
    log.info("converted %s: size %s spacing %s, %d phases, dt %.1f ms, native order %s, flags %s",
             key, native.size, native.spacing, arr.shape[-1], dt_ms, conversion["slice_order_native"], info["flags"])  # fmt: skip

    device = torch.device("cuda")
    fov_centre = native.index_to_physical([(native.size[0] - 1) / 2, (native.size[1] - 1) / 2, 0])
    results, native_labels = {}, {}
    for name in args.models:
        cfg = load_model_config(ROOT / f"configs/seg_{name}.yaml")
        amp = getattr(torch, cfg["inference"]["amp_dtype"])
        t0 = time.perf_counter()
        loaded = load_segmentation_model(cfg)
        model = loaded.model.to(device)
        log.info("[%s] checkpoint sha256 verified %s (load %.1f s)", name, loaded.weights_sha256[:16], time.perf_counter() - t0)
        mdir = run_dir / name
        mdir.mkdir()

        # pass 1: window on the FOV centre, to locate the LV; pass 2: window on the LV centroid.
        lab1, lab1_model, grid1, _ = segment_variant(model, cfg, arr, native, fov_centre, "resample", flip_z, device, amp)
        ref = lab1_model[:, :, ::-1] if flip_z else lab1_model
        all_phase = (np.isin(ref, (LV, MYO))).any(axis=-1).astype(np.uint8) * LV
        centre = label_centroid_lps(all_phase, grid1, (LV,))
        if centre is None:
            log.error("[%s] no LV/myocardium found in pass 1; model skipped", name)
            results[name] = {"error": "no LV/myocardium found in pass 1"}
            continue
        shift = float(np.linalg.norm(native.physical_to_index(centre)[:2] * np.array(native.spacing[:2])
                                     - native.physical_to_index(fov_centre)[:2] * np.array(native.spacing[:2])))  # fmt: skip
        lab, lab_model, grid, stats = segment_variant(model, cfg, arr, native, centre, "resample", flip_z, device, amp)
        native_labels[name] = lab

        vols = volumes_ml(lab, native.spacing)
        summary = function_summary(vols)
        flags = stack_flags(lab, native.spacing, summary)
        # cross-check: same masks measured on the model grid before mapping back
        vols_model = volumes_ml(lab_model, grid.spacing)
        summary_model = function_summary(vols_model)

        # sensitivity variants (not used for the reported values)
        sens = {}
        for label, (z_mode, fz) in {"native_slices_no_z_resampling": ("native", flip_z),
                                    "slice_order_reversed": ("resample", not flip_z)}.items():  # fmt: skip
            lab_v, _, _, _ = segment_variant(model, cfg, arr, native, centre, z_mode, fz, device, amp)
            s_v = function_summary(volumes_ml(lab_v, native.spacing))
            sens[label] = {
                "lv": {k: s_v["lv"][k] for k in ("edv_ml", "esv_ml", "ef_percent", "ed_phase", "es_phase")},
                "rv": {k: s_v["rv"][k] for k in ("edv_ml", "esv_ml", "ef_percent", "ed_phase", "es_phase")},
                "dice_vs_primary": {NAMES[v]: dice(lab_v == v, lab == v) for v in NAMES},
            }

        # ---- outputs --------------------------------------------------------
        write_4d(lab, native, mdir / "mask_native.nii.gz", dt_ms)
        write_4d(lab_model[:, :, ::-1] if flip_z else lab_model, grid, mdir / "mask_model_grid.nii.gz", dt_ms)
        with (mdir / "volumes_per_phase.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["phase_index", "trigger_time_ms_mean", "lv_ml", "rv_ml", "myo_ml",
                        "lv_ml_model_grid", "rv_ml_model_grid", "lv_slices", "rv_slices"])  # fmt: skip
            for t in range(lab.shape[-1]):
                w.writerow([t, f"{time_ms[t]:.1f}", f"{vols['lv'][t]:.2f}", f"{vols['rv'][t]:.2f}", f"{vols['myo'][t]:.2f}",
                            f"{vols_model['lv'][t]:.2f}", f"{vols_model['rv'][t]:.2f}",
                            int((lab[..., t] == LV).any(axis=(0, 1)).sum()), int((lab[..., t] == RV).any(axis=(0, 1)).sum())])  # fmt: skip
        lv, rv = summary["lv"], summary["rv"]
        title = (f"{key} · {name} · LV EF {lv['ef_percent']:.0f}% (EDV {lv['edv_ml']:.0f}, ESV {lv['esv_ml']:.0f} ml)"
                 f" · RV EF {rv['ef_percent']:.0f}%")  # fmt: skip
        plot_curves(time_ms, vols, summary, title, mdir / "volume_curves.png")
        fps = 1000.0 / dt_ms
        write_side_by_side_mp4(arr, lab, mdir / "overlay_realtime.mp4", fps=fps, n_loops=6)
        write_side_by_side_mp4(arr, lab, mdir / "overlay_quarter_speed.mp4", fps=fps / 4, n_loops=2)
        write_contact_sheet(arr, lab, [lv["ed_phase"], lv["es_phase"]], mdir / "contact_sheet_ED_ES.png")

        results[name] = {
            "checkpoint": cfg["checkpoint"],
            "method": "segmentation-derived (slice summation on native grid); not CineMA's EF regression model",
            "function": summary,
            "function_on_model_grid_crosscheck": {k: summary_model[k] for k in ("lv", "rv")},
            "flags": flags,
            "preprocessing": {
                "model_grid": grid.to_dict(),
                "z_flip_for_model": flip_z,
                "window_centre_lps": [round(float(v), 2) for v in centre],
                "window_shift_from_fov_centre_mm": round(shift, 1),
                "steps": ["linear resample native->model grid", "clip 0.95/99.5 pct + normalise + uint8 per frame",
                          "per-frame min-max, zero-pad z to 16", "argmax", "nearest-neighbour resample model->native grid"],  # fmt: skip
            },
            "sensitivity": sens,
            "performance": stats,
        }
        with (mdir / "summary.json").open("w", encoding="utf-8") as f:
            json.dump(results[name], f, indent=1)
        log.info("[%s] LV EDV %.1f ESV %.1f SV %.1f EF %.1f%% (ED %d, ES %d) | RV EDV %.1f ESV %.1f EF %.1f%% (ED %d, ES %d)",
                 name, lv["edv_ml"], lv["esv_ml"], lv["sv_ml"], lv["ef_percent"], lv["ed_phase"], lv["es_phase"],
                 rv["edv_ml"], rv["esv_ml"], rv["ef_percent"], rv["ed_phase"], rv["es_phase"])  # fmt: skip
        for flag in flags:
            log.warning("[%s] FLAG %s", name, flag)
        del model
        torch.cuda.empty_cache()

    # ---- agreement between models (not accuracy: there is no reference mask) ---
    names = list(native_labels)
    agreement = {}
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            agreement[f"{a} vs {b}"] = {NAMES[v]: dice(native_labels[a] == v, native_labels[b] == v) for v in NAMES}
    manifest = {
        "disclaimer": DISCLAIMER,
        "created": datetime.now().isoformat(timespec="seconds"),
        "command": "python " + " ".join(sys.argv),
        "case": args.case, "series": args.series,
        "conversion": conversion,
        "timing": {"source": "DICOM TriggerTime, mean over slices", "median_dt_ms": dt_ms,
                   "note": "slices are separate breath-holds; phase index is matched across slices by order in the cycle"},  # fmt: skip
        "models": results,
        "inter_model_dice_all_phases": agreement,
        "environment": {"torch": torch.__version__, "gpu": torch.cuda.get_device_name(0)},
    }
    with (run_dir / "manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    log.info("inter-model Dice (all phases): %s", json.dumps(agreement))
    log.info("Done: %s", run_dir.relative_to(ROOT))


if __name__ == "__main__":
    main()
