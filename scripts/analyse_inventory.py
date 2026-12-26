"""Phase 2 step 2: group inventory frames into stacks, check consistency, propose SAX/LAX candidates.

Usage:
    "$PY" -I scripts/analyse_inventory.py data/processed/<export>/inventory

Reads frames.pkl; writes series_report.csv and series_report.json next to it.
"""

from __future__ import annotations

import argparse
import csv
import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cinepipe.series_analysis import (  # noqa: E402
    analyse_stack,
    angle_between_planes_deg,
    guess_view_from_text,
    split_stacks,
)

SAX_MIN_SLICES = 6
SAX_MIN_ANGLE = 55.0  # degrees to every single-slice cine
PARALLEL_MAX_ANGLE = 30.0


def sequence_family(row: dict, series_image_types: set) -> str:
    """Heuristic sequence family from ImageType / sequence attributes / temporal structure."""
    types = " ".join(series_image_types).upper()
    it = (row.get("image_type") or "").upper()
    flags = " ".join(row.get("flags", []))
    if "PCA" in types or "PHASE CONTRAST" in types:
        return "flow_phase_contrast"
    if "MAP" in it or "R2_" in it:
        return "parametric_map"
    if "_IR" in it:
        return "inversion_recovery (LGE-like)"
    if "DERIVED" in it:
        return "derived (Dixon-like)"
    if "M_SE" in it:
        return "spin_echo (black-blood-like)"
    if "M_FFE" in it:
        if "DUPLICATES" in flags:
            return "dynamic_ungated_series (perfusion-like)"
        if row.get("is_cine") and row["scan_seq"].startswith("GR/SK/2D"):
            return "cine_bssfp"
        if row.get("is_cine"):
            return "gated_multiphase_non_bssfp (e.g. TI scout)"
        return "static_gradient_echo"
    return "other"


def case_of(container: str) -> str:
    return container.split("_MR")[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("inventory", type=Path)
    args = ap.parse_args()
    with (args.inventory / "frames.pkl").open("rb") as f:
        records = pickle.load(f)  # noqa: S301 - file written by our own inventory script

    by_series: dict[tuple, list[dict]] = defaultdict(list)
    for r in records:
        by_series[(case_of(r["container"]), r["series_number"], r["series_hash"])].append(r)

    rows = []
    for (case, snum, shash), recs in sorted(by_series.items(), key=lambda kv: (kv[0][0], kv[0][1] or 0)):
        stacks = split_stacks(recs)
        for k, stack in enumerate(sorted(stacks, key=len, reverse=True)):
            rep = analyse_stack(stack)
            r0 = stack[0]
            rep.pop("order", None)
            row = {
                "case": case,
                "series_number": int(snum) if snum is not None else None,
                "series_hash": shash,
                "stack": f"{k + 1}/{len(stacks)}",
                "series_desc": r0["series_desc"],
                "protocol": r0["protocol"],
                "label_view": guess_view_from_text(r0["series_desc"], r0["protocol"]),
                "scanner": f"{r0['model']} {r0['field_strength']}T",
                "scan_seq": f"{r0['scanning_sequence']}/{r0['sequence_variant']}/{r0['mr_acq_type']}",
                "tr_te_flip": f"{r0['tr']}/{r0['te']}/{r0['flip']}",
                **rep,
            }
            if len(stacks) > 1:
                row["flags"] = [*row["flags"], f"series contains {len(stacks)} incompatible stacks (kept separate)"]
            rows.append(row)

    # Sequence family from header attributes (heuristic; series descriptions may be blank).
    series_types: dict[tuple, set] = defaultdict(set)
    for row in rows:
        series_types[(row["case"], row["series_number"])].add(row.get("image_type") or "")
    for row in rows:
        row["family"] = sequence_family(row, series_types[(row["case"], row["series_number"])])

    # Study-level roles. A true SAX stack is perpendicular to the long-axis planes (which contain
    # the LV long axis); a stack parallel to a single-slice cine is a long-axis/transverse stack.
    by_case: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_case[row["case"]].append(row)
    for case_rows in by_case.values():
        cine = [r for r in case_rows if r["family"] == "cine_bssfp"]
        singles = [r for r in cine if r.get("n_slices") == 1]
        for r in case_rows:
            r["role"] = r["family"]
        for r in cine:
            n = r.get("n_slices") or 0
            if n == 1:
                r["role"] = "cine_single_slice (LAX candidate)"
            elif n < SAX_MIN_SLICES:
                r["role"] = "cine_few_slices"
            else:
                angles = [angle_between_planes_deg(r["normal"], s["normal"]) for s in singles]
                r["angles_to_single_slice_cines_deg"] = [round(a) for a in angles]
                if not angles:
                    r["role"] = "cine_stack (view undetermined: no single-slice cine)"
                elif min(angles) >= SAX_MIN_ANGLE:
                    r["role"] = "cine_stack_SAX_candidate"
                elif min(angles) <= PARALLEL_MAX_ANGLE:
                    r["role"] = "cine_stack_parallel_to_LAX (not SAX)"
                else:
                    r["role"] = "cine_stack (view ambiguous)"

    cols = ["case", "series_number", "stack", "series_desc", "label_view", "family", "role", "scanner", "scan_seq",
            "image_type", "rows", "cols", "pixel_spacing", "slice_thickness", "n_slices", "n_phases", "n_frames",
            "slice_spacing_mm", "slice_gap_mm", "extent_mm", "temporal_resolution_ms", "heart_rate_min_max",
            "plane", "angles_to_single_slice_cines_deg", "flags"]  # fmt: skip
    with (args.inventory / "series_report.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({**row, "flags": " | ".join(row["flags"])})
    with (args.inventory / "series_report.json").open("w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1, default=str)
    print(f"{len(by_series)} series, {len(rows)} stacks -> {args.inventory / 'series_report.csv'}")


if __name__ == "__main__":
    main()
