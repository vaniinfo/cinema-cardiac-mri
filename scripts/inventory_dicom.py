"""Phase 2 step 1: header-only DICOM inventory (no pixel data read, source untouched).

Usage:
    "$PY" -I scripts/inventory_dicom.py data/raw/<export>/<dicom folder> --out data/processed/<export>/inventory

Writes frames.pkl (all frame records, local only), phi_audit.json, problems.csv.
No patient-identifying values are written or printed.
"""

from __future__ import annotations

import argparse
import csv
import json
import pickle
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cinepipe.dicom_inventory import build_inventory  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if "raw" in args.out.resolve().parts:
        raise SystemExit("Refusing to write into data/raw.")
    args.out.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    records, phi, problems = build_inventory(args.source)
    print(f"{len(records)} frame records, {len(problems)} problem files, {time.perf_counter() - t0:.0f} s")

    with (args.out / "frames.pkl").open("wb") as f:
        pickle.dump(records, f)
    with (args.out / "phi_audit.json").open("w", encoding="utf-8") as f:
        json.dump(phi, f, indent=1)
    with (args.out / "problems.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["container", "member", "problem"])
        w.writeheader()
        w.writerows(problems)

    print("problem types:", dict(Counter(p["problem"] for p in problems)))
    print("object kinds:", dict(Counter(r["sop_kind"] for r in records)))
    print("transfer syntaxes:", dict(Counter(r["transfer_syntax"] for r in records)))
    print("manufacturer/model/field:", dict(Counter((r["manufacturer"], r["model"], r["field_strength"]) for r in records)))

    # PHI audit: categories only, aggregated over all containers.
    agg: dict[str, Counter] = {}
    distinct: dict[str, list[int]] = {}
    for tags in phi.values():
        for tag, cats in tags.items():
            agg.setdefault(tag, Counter()).update({k: v for k, v in cats.items() if k != "n_distinct"})
            distinct.setdefault(tag, []).append(cats.get("n_distinct", 0))
    print("\nPHI audit (file counts by category; values never shown):")
    for tag, cnt in agg.items():
        print(f"  {tag:32s} {dict(cnt)}  distinct-per-case max={max(distinct[tag])}")


if __name__ == "__main__":
    main()
