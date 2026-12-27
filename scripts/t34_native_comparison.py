"""T41: compare the saved T34 repeats on a common native grid (no inference).

T34 compared repeats only on the model grid and only when the model window did not move; for the 11 (official) / 7
(deterministic) comparisons whose window moved, "reference_frames_differing" was undefined and the summary counted it as
"not differing". This script restores every saved repeat to the native (scan) grid with the pipeline's own
nearest-neighbour restoration and compares ALL pairs of repeats (5 repeats -> 10 unordered pairs per checkpoint-patient
pair and setting) at the dataset ED and ES frames (frame indices only; the reference masks are not read for scoring).

Rules (T41): strata = unchanged model window vs moved model window; denominators and missing comparisons are reported;
an undefined value (e.g. Dice of two empty masks) is recorded as missing, never as 0 or 1; observed maxima are
descriptive and are NOT tolerances.

  "$PY" -I scripts/t34_native_comparison.py --t34 runs/<..._repeatability_targeted_T34>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

STRUCT = ((3, "lv_cavity"), (2, "lv_myocardium"), (1, "rv_cavity"))
MEAS = ["lv_edv_model_grid_ml", "lv_esv_model_grid_ml", "lv_ef_model_grid", "rv_edv_model_grid_ml", "rv_esv_model_grid_ml",
        "rv_ef_model_grid", "lv_mass_model_grid_g"]


def dice_or_nan(a: np.ndarray, b: np.ndarray) -> float:
    """Dice of two boolean masks; NaN (undefined) when both are empty - never 0 or 1."""
    s = int(a.sum()) + int(b.sum())
    return float("nan") if s == 0 else 2.0 * int(np.logical_and(a, b).sum()) / s


def compare_pair(nat_a: np.ndarray, nat_b: np.ndarray, frames: dict[str, int]) -> dict:
    """Native-grid comparison of two restored 4D label maps at the given frames (plus the whole cycle)."""
    r = {}
    diff = nat_a != nat_b
    r["native_voxels_differing_all_frames"] = int(diff.sum())
    r["native_frames_differing"] = int(diff.reshape(-1, diff.shape[-1]).any(0).sum())
    for tag, t in frames.items():
        r[f"native_voxels_differing_{tag}"] = int(diff[..., t].sum())
        for v, nm in STRUCT:
            r[f"dice_{nm}_{tag}"] = dice_or_nan(nat_a[..., t] == v, nat_b[..., t] == v)
    return r


def summarise_comparisons(df: pd.DataFrame) -> pd.DataFrame:
    """Per setting and stratum: denominators, missing values and observed ranges (descriptive only)."""
    rows = []
    dcols = [c for c in df.columns if c.startswith("dice_")]
    for (s, st), g in df.groupby(["setting", "stratum"]):
        row = {"setting": s, "stratum": st, "comparisons": len(g), "pairs": g[["model", "case"]].drop_duplicates().shape[0],
               "comparisons_identical_native_all_frames": int((g.native_voxels_differing_all_frames == 0).sum()),
               "comparisons_differing_at_ED_or_ES": int(((g.native_voxels_differing_ED > 0) |
                                                          (g.native_voxels_differing_ES > 0)).sum()),
               "comparisons_differing_at_ED": int((g.native_voxels_differing_ED > 0).sum()),
               "comparisons_differing_at_ES": int((g.native_voxels_differing_ES > 0).sum()),
               "max_native_voxels_differing_ED_or_ES": int(g[["native_voxels_differing_ED",
                                                              "native_voxels_differing_ES"]].max().max()),
               "max_native_frames_differing": int(g.native_frames_differing.max()),
               "dice_values": int(g[dcols].notna().sum().sum()), "dice_undefined": int(g[dcols].isna().sum().sum()),
               "min_dice_ED_ES": float(np.nanmin(g[dcols].to_numpy())) if g[dcols].notna().any().any() else float("nan"),
               "comparisons_model_grid_undefined": int(g.model_grid_voxels_differing.isna().sum()),
               "max_centre_shift_mm": float(g.centre_shift_mm.max())}
        rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--t34", type=Path, required=True)
    a = ap.parse_args()
    t34 = a.t34.resolve()
    from geometry_pilot import PILOT_SRC
    import SimpleITK as sitk

    from cinepipe import DISCLAIMER
    from cinepipe.benchmark_scoring import load_case, read_prediction
    from cinepipe.convert import Grid
    from cinepipe.preprocess import labels_model_to_native

    def grid_of(p):
        img = sitk.ReadImage(str(p))
        return Grid(tuple(img.GetOrigin()[:3]), tuple(img.GetSpacing()[:3]),
                    tuple(np.asarray(img.GetDirection()).reshape(4, 4)[:3, :3].flatten()), tuple(img.GetSize()[:3]))

    man = json.loads((t34 / "manifest.json").read_text(encoding="utf-8"))
    pairs, settings = [tuple(x) for x in man["pairs"]], man["settings_run"]
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_t34_native_comparison_T41"
    out.mkdir(parents=True)
    cases = {p: load_case(p, PILOT_SRC, None) for p in sorted({c for _, c in pairs})}
    rows, missing = [], []
    expected_repeats = int(man["repeats"])
    for s in settings:
        for m, p in pairs:
            files = {int(f.name.split("_rep")[1].split(".")[0]): f
                     for f in (t34 / "predictions_model_space" / s / m).glob(f"{p}_rep*.nii.gz")}
            for k in range(1, expected_repeats + 1):
                if k not in files:
                    missing.append({"setting": s, "model": m, "case": p, "repeat": k, "reason": "prediction file missing"})
            c = cases[p]
            frames = {t: c["ref"][t]["t"] for t in ("ED", "ES")}
            labs = {k: read_prediction(f)[0] for k, f in files.items()}
            grids = {k: grid_of(f) for k, f in files.items()}
            nat = {k: labels_model_to_native(labs[k], c["native"], grids[k], False) for k in labs}
            for i, j in combinations(sorted(labs), 2):
                same = grids[i] == grids[j]
                r = {"setting": s, "model": m, "case": p, "repeat_a": i, "repeat_b": j,
                     "stratum": "window_unchanged" if same else "window_moved",
                     "centre_shift_mm": float(np.linalg.norm(np.subtract(grids[i].origin, grids[j].origin))),
                     # model-grid voxel comparison is undefined when the windows differ: recorded as missing
                     "model_grid_voxels_differing": int((labs[i] != labs[j]).sum()) if same else np.nan}
                r.update(compare_pair(nat[i], nat[j], frames))
                rows.append(r)
    df = pd.DataFrame(rows)
    summ = summarise_comparisons(df)
    # pair-level measurement ranges, stratified by whether any repeat of the pair had a different window
    mv = pd.read_csv(t34 / "LOCAL_t34_measurement_variation.csv")
    moved = (df.groupby(["setting", "model", "case"]).stratum.apply(lambda x: (x == "window_moved").any())
             .rename("any_window_moved").reset_index())
    mv = mv.merge(moved, on=["setting", "model", "case"], how="left")
    rng = []
    for (s, any_m), g in mv.groupby(["setting", "any_window_moved"]):
        row = {"setting": s, "pair_stratum": "some_repeat_window_moved" if any_m else "all_repeat_windows_identical",
               "pairs": len(g)}
        for c in MEAS:
            row[f"max_range_{c}"] = g[f"{c}_range"].max()
            row[f"pairs_with_nonzero_range_{c}"] = int((g[f"{c}_range"] > 0).sum())
        rng.append(row)
    rng = pd.DataFrame(rng)
    den = pd.DataFrame([{"setting": s, "pairs": len(pairs), "repeats_expected": expected_repeats,
                         "comparisons_expected": len(pairs) * expected_repeats * (expected_repeats - 1) // 2,
                         "comparisons_made": int((df.setting == s).sum()),
                         "repeat_files_missing": sum(1 for x in missing if x["setting"] == s)} for s in settings])
    res = {"t41_denominators": den, "t41_native_summary": summ, "t41_measurement_ranges_by_stratum": rng,
           "LOCAL_t41_native_comparisons": df, "LOCAL_t41_missing": pd.DataFrame(missing, columns=["setting", "model", "case",
                                                                                                    "repeat", "reason"])}
    for k, d in res.items():
        d.round(5).to_csv(out / f"{k}.csv", index=False)
    me = Path(__file__)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T41",
        "command": f"python scripts/t34_native_comparison.py --t34 {t34.relative_to(ROOT).as_posix()}",
        "inference": "none (saved T34 predictions only)", "source_run": t34.relative_to(ROOT).as_posix(),
        "restoration": "cinepipe.preprocess.labels_model_to_native (nearest neighbour, as in the pipeline)",
        "frames": "dataset ED/ES frame indices from Info.cfg; reference masks not used in any comparison",
        "undefined_rule": "Dice of two empty masks = missing (NaN); model-grid comparison across different windows = missing",
        "tolerance_note": "observed maxima are descriptive; they are not validated tolerances",
        "script_sha256": hashlib.sha256(me.read_bytes()).hexdigest()}, indent=1), encoding="utf-8")
    print("written:", out.relative_to(ROOT).as_posix())
    print(den.to_string(index=False))
    print(summ.to_string(index=False))
    print(rng.to_string(index=False))


if __name__ == "__main__":
    main()
