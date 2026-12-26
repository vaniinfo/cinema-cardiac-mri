"""Download the remaining official ACDC testing patients (public, CC BY-NC-SA 4.0) from the dataset's own server.

Source: https://humanheart-project.creatis.insa-lyon.fr/database/ (Girder API, no login). Root folder id from the CineMA ACDC
README (cinema/data/acdc/README.md). Downloads each patient folder of `testing/` as a zip, unchanged, into
data/raw/acdc/testing_remaining/ (the 10 pilot zips in testing_selected/ are not touched; their patients are skipped), and
writes SHA256SUMS.txt and SOURCE_remaining.json. Retries while the server is unreachable. Nothing is unpacked or run.

Usage: "$PY" -I scripts/fetch_acdc_testing.py [--retries 18 --wait 600]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://humanheart-project.creatis.insa-lyon.fr/database/api/v1"
ROOT_FOLDER = "637218e573e9f0047faa00fc"
DEST = ROOT / "data/raw/acdc/testing_remaining"
SELECTED = ROOT / "data/raw/acdc/testing_selected"


def get_json(url: str):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def subfolders(parent: str) -> list[dict]:
    return get_json(f"{API}/folder?parentType=folder&parentId={parent}&limit=500")


def find(parent: str, name: str) -> dict:
    hits = [f for f in subfolders(parent) if f["name"] == name]
    if len(hits) != 1:
        raise RuntimeError(f"expected one folder '{name}' under {parent}, found {len(hits)}")
    return hits[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--retries", type=int, default=18)
    ap.add_argument("--wait", type=int, default=600)
    args = ap.parse_args()
    for attempt in range(1, args.retries + 1):
        try:
            top = subfolders(ROOT_FOLDER)
            break
        except Exception as e:  # noqa: BLE001
            print(f"{datetime.now():%H:%M:%S} attempt {attempt}: server unreachable ({type(e).__name__})", flush=True)
            if attempt == args.retries:
                raise SystemExit("ACDC server unreachable; blocker recorded, nothing downloaded")
            time.sleep(args.wait)
    names = [f["name"] for f in top]
    testing = next((f for f in top if f["name"] == "testing"), None) or find(find(ROOT_FOLDER, "database")["_id"], "testing")
    patients = sorted((f for f in subfolders(testing["_id"]) if f["name"].startswith("patient")), key=lambda f: f["name"])
    print(f"top-level: {names}; testing patients listed: {len(patients)}", flush=True)
    if [p["name"] for p in patients] != [f"patient{i}" for i in range(101, 151)]:
        raise SystemExit("testing folder does not hold exactly patient101-150; stopping")
    have = {p.stem for p in SELECTED.glob("patient*.zip")}
    DEST.mkdir(parents=True, exist_ok=True)
    sums, rec = [], []
    for p in patients:
        if p["name"] in have:
            continue
        out = DEST / f"{p['name']}.zip"
        if not out.exists():
            tmp = out.with_suffix(".part")
            with urllib.request.urlopen(f"{API}/folder/{p['_id']}/download", timeout=600) as r, tmp.open("wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            tmp.rename(out)
        h = hashlib.sha256(out.read_bytes()).hexdigest()
        sums.append(f"{h}  {out.name}")
        rec.append({"patient": p["name"], "girder_folder_id": p["_id"], "bytes": out.stat().st_size, "sha256": h})
        print(p["name"], out.stat().st_size, flush=True)
    (DEST / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    (DEST / "SOURCE_remaining.json").write_text(json.dumps({
        "source": API, "root_folder": ROOT_FOLDER, "testing_folder_id": testing["_id"], "fetched": datetime.now().isoformat(timespec="seconds"),
        "licence": "CC BY-NC-SA 4.0, non-commercial scientific research only (data/raw/acdc/SOURCE.md)",
        "skipped_already_local": sorted(have), "files": rec}, indent=1), encoding="utf-8")
    print(f"done: {len(rec)} patients in {DEST.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
