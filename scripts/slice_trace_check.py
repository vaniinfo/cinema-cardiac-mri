"""T32: trace end-slice information through the OFFICIAL preprocessing and restoration. Synthetic only; no model, no data.

Native stacks of 5, 8 and 10 mm slices (the slice counts of T22) are traced under the identity orientation and under random
orientations, origins and in-plane window offsets. Every voxel of every plane is examined (cinepipe.slice_trace). Physical
coverage, image content of each model slice (interpolated / exact / copy of an end slice / zero-filled / mixed), the share of
last-slice content reaching the model (terminal marker), and what nearest-neighbour restoration carries back to each native
slice are reported separately. Official preprocessing is unchanged.

  "$PY" -I scripts/slice_trace_check.py [--orientations 20]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.slice_trace import trace_case  # noqa: E402

CASES = [(n, 5.0) for n in (15, 17, 19, 21)] + [(n, 8.0) for n in range(8, 14)] + [(n, 10.0) for n in (8, 10)]
CODE = ("src/cinepipe/slice_trace.py", "src/cinepipe/preprocess.py", "src/cinepipe/convert.py", "scripts/slice_trace_check.py")


def configurations(n_orient: int, seed: int = 0) -> list[dict]:
    rng = np.random.default_rng(seed)
    out = [{"config": "identity", "direction": (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), "origin": (0.0, 0.0, 0.0),
            "centre_offset_mm": (0.0, 0.0)}]
    for i in range(n_orient):
        m = Rotation.random(random_state=1000 + i).as_matrix()
        out.append({"config": f"random_{i:02d}", "direction": tuple(m.flatten()), "origin": tuple(rng.uniform(-200, 200, 3)),
                    "centre_offset_mm": tuple(rng.uniform(-20, 20, 2))})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--orientations", type=int, default=20)
    a = ap.parse_args()
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_slice_trace_T32"
    out.mkdir(parents=True)
    cases, slices, natives = [], [], []
    for cfg in configurations(a.orientations):
        for n, dz in CASES:
            c, sl, nr = trace_case(n, dz, cfg["direction"], cfg["origin"], cfg["centre_offset_mm"])
            key = {"config": cfg["config"], "native_slices": n, "native_spacing_mm": dz}
            cases.append({"config": cfg["config"], **c})
            slices += [{**key, **r} for r in sl]
            natives += [{**key, **r} for r in nr]
    cdf = pd.DataFrame(cases)
    cdf.round(6).to_csv(out / "t32_cases.csv", index=False)
    pd.DataFrame(slices).round(6).to_csv(out / "t32_model_slices.csv", index=False)
    pd.DataFrame(natives).round(6).to_csv(out / "t32_native_slices.csv", index=False)
    rows = []
    for (n, dz), g in cdf.groupby(["native_slices", "native_spacing_mm"]):
        r = g[g.config != "identity"]
        ident = g[g.config == "identity"].iloc[0]
        rows.append({
            "native_slices": n, "native_spacing_mm": dz, "model_slices": ident.model_slices,
            "physical_overhang_last_mm": ident.physical_overhang_last_mm,
            "identity_last_model_slice": ident.last_model_slice_observed,
            "identity_last_native_slice_source": ident.last_native_slice_source_content or "none",
            "identity_terminal_marker_max_weight": ident.max_terminal_marker_weight_any_slice,
            "random_configs": len(r),
            "random_last_slice_zero_filled": int((r.last_model_slice_observed == "zero_filled").sum()),
            "random_last_slice_copy_of_end": int((r.last_model_slice_observed == "copy_of_end_slice").sum()),
            "random_last_slice_interpolated": int((r.last_model_slice_observed == "interpolated").sum()),
            "random_last_slice_exact": int((r.last_model_slice_observed == "exact_native_slice").sum()),
            "random_last_slice_mixed_zero_and_copy": int((r.last_model_slice_observed == "mixed_zero_and_end_copy").sum()),
            "random_last_slice_mixed_frac_zero_min": r.loc[r.last_model_slice_observed == "mixed_zero_and_end_copy",
                                                           "last_model_slice_frac_zero"].min(),
            "random_last_slice_mixed_frac_zero_max": r.loc[r.last_model_slice_observed == "mixed_zero_and_end_copy",
                                                           "last_model_slice_frac_zero"].max(),
            "random_last_slice_other_mixed": int((r.last_model_slice_observed == "mixed").sum()),
            "random_overhang_last_mm_min": r.physical_overhang_last_mm.min(),
            "random_overhang_last_mm_max": r.physical_overhang_last_mm.max(),
            "random_terminal_marker_max_weight_min": r.max_terminal_marker_weight_any_slice.min(),
            "random_terminal_marker_max_weight_max": r.max_terminal_marker_weight_any_slice.max(),
            "random_native_receiving_nothing_max": int(r.native_slices_receiving_nothing.max()),
            "random_native_from_zero_filled": int((r.native_slices_restored_from_zero_filled > 0).sum()),
            "random_native_from_end_copy": int((r.native_slices_restored_from_end_copy > 0).sum()),
            "random_native_from_mixed_edge": int((r.native_slices_restored_from_mixed_edge > 0).sum()),
            "random_native_mixed_sources_max": int(r.native_slices_with_mixed_sources.max()),
            "geometry_vs_observed_mismatch_total": int(g.geometry_vs_observed_mismatch.sum()),
            "official_uint8_last_plane_all_zero": int(g.last_model_slice_official_uint8_all_zero.sum()),
        })
    agg = pd.DataFrame(rows)
    agg.round(4).to_csv(out / "t32_summary.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T32",
        "command": "python scripts/slice_trace_check.py " + " ".join(sys.argv[1:]), "data": "synthetic only",
        "inference": "none", "training": "none", "cases": CASES, "random_configurations": a.orientations,
        "random_seed": 0, "rotation_random_state": "1000 + i",
        "official_preprocessing": "unchanged: preprocess.model_grid, _resample (sitkLinear), native_to_model, labels_model_to_native",
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE}}, indent=1), encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())
    print(agg.to_string(index=False))


if __name__ == "__main__":
    main()
