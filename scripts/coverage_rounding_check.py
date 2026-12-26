"""T22: coverage rounding, slab alignment, boundary fill and restored extent on SYNTHETIC stacks. No patient data, no model.

Official preprocessing (cinepipe.preprocess.model_grid) is used unchanged; 'floor' and 'ceil' slice counts are hypothetical
comparisons only. Cases: 15, 17, 19, 21 slices at 5 mm (round half to even goes up for 7.5 and 9.5, down for 8.5 and 10.5);
8-13 slices at 8 mm; 8 and 10 slices at 10 mm (control). Oblique check: the same 5 mm round-up cases in 40 random orientations
and positions, to see whether the model slice centred on the outer slab edge is zero-filled or edge-held.
Output: a NEW folder runs/<timestamp>_coverage_rounding_T22/ (synthetic only; all files may be published).

  "$PY" -I scripts/coverage_rounding_check.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import SimpleITK as sitk  # noqa: E402
from scipy.spatial.transform import Rotation  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.convert import Grid, from_sitk, to_sitk  # noqa: E402
from cinepipe.geometry_pilot import ROUNDING_RULES, coverage_rounding_case  # noqa: E402
from cinepipe.preprocess import _resample, model_grid  # noqa: E402

CODE = ("scripts/coverage_rounding_check.py", "src/cinepipe/geometry_pilot.py", "src/cinepipe/preprocess.py")


def oblique_edge_fill(n_slices: int, dz: float = 5.0, n_orient: int = 40, seed: int = 0) -> dict:
    """Value of the last model slice for a constant image (100) under random orientations / origins (official grid)."""
    rng = np.random.default_rng(seed)
    vals = []
    for i in range(n_orient):
        m = Rotation.random(random_state=i).as_matrix()
        nat = Grid(tuple(rng.uniform(-200, 200, 3)), (1.37, 1.37, dz), tuple(m.flatten()), (64, 64, n_slices))
        g = model_grid(nat, nat.index_to_physical([31.5, 31.5, n_slices / 2]), (1.0, 1.0, 10.0), (32, 32), "resample")
        vals.append(float(from_sitk(_resample(to_sitk(np.full(nat.size, 100, np.float32), nat), g, sitk.sitkLinear))[16, 16, -1]))
    v = np.array(vals)
    return {"native_slices": n_slices, "native_spacing_mm": dz, "orientations": n_orient, "model_slices": g.size[2],
            "last_model_slice_zero": int((v == 0).sum()), "last_model_slice_edge_held_100": int((v == 100).sum()),
            "last_model_slice_other": int(((v != 0) & (v != 100)).sum())}


def main() -> None:
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_coverage_rounding_T22"
    out.mkdir(parents=True)
    rows = [coverage_rounding_case(n, 5.0, r) for n in (15, 17, 19, 21) for r in ROUNDING_RULES]
    rows += [coverage_rounding_case(n, 8.0, r) for n in range(8, 14) for r in ROUNDING_RULES]
    rows += [coverage_rounding_case(n, 10.0, "official") for n in (8, 10)]
    pd.DataFrame(rows).round(4).to_csv(out / "coverage_rounding.csv", index=False)
    pd.DataFrame([oblique_edge_fill(n) for n in (15, 17, 19, 21)]).to_csv(out / "oblique_edge_fill.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T22",
        "command": "python scripts/coverage_rounding_check.py", "data": "synthetic only", "inference": "none",
        "official_preprocessing": "unchanged (cinepipe.preprocess.model_grid, np.round = round half to even)",
        "hypothetical_rules": "floor / ceil slice counts: comparison only, never used for inference",
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE}}, indent=1), encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
