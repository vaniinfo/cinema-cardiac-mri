"""Lock record for the locked public benchmark (task T07; protocol v0.2 draft, section 0).

v0.1 locked only the protocol's sha256. The lock now also fixes everything that could change a result without changing the
protocol text: the cohort (patient list and the sha256 of each unchanged source zip), the scoring and summary code, the
preprocessing and inference code, each checkpoint (HF revision and weights sha256, plus its config file), the reference label
versions and the analysis definitions (thresholds). Before the locked run the current state is recomputed and compared field by
field; any drift refuses the run. The locked cohort must not overlap the pilot cohort.

This module only builds and compares records. Creating the real lock (configs/public_benchmark_lock.json) is the research
lead's decision after approving the protocol; nothing here writes it.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

from cinepipe.benchmark import ANALYSIS_DEFINITIONS

LOCK_SCHEMA = 2
SCORING_FILES = ("src/cinepipe/benchmark.py", "src/cinepipe/benchmark_scoring.py", "src/cinepipe/benchmark_summary.py",
                 "scripts/public_benchmark.py", "scripts/summarise_benchmark.py")
PREPROCESSING_FILES = ("src/cinepipe/preprocess.py", "src/cinepipe/segment.py", "src/cinepipe/checkpoint.py",
                       "src/cinepipe/convert.py", "src/cinepipe/input_verification.py")
PROTOCOL_FILE = "docs/protocol_public_benchmark.md"
REQUIRED = ("lock_schema", "approved_by_user", "protocol_sha256", "cohort", "pilot_patients", "scoring_sha256",
            "preprocessing_sha256", "models", "references", "analysis_definitions")


def sha_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def files_sha(root: Path, rels) -> dict:
    return {r: sha_file(root / r) for r in rels}


def model_records(root: Path, models: list[str]) -> dict:
    out = {}
    for m in models:
        cfg_path = root / "configs" / f"seg_{m}.yaml"
        ck = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))["checkpoint"]
        out[m] = {"revision": ck["revision"], "weights_sha256": ck["sha256"], "config_sha256": sha_file(cfg_path)}
    return out


def cohort_record(pids: list[str], zips_dir: Path) -> dict:
    return {"patients": sorted(pids), "source_zip_sha256": {p: sha_file(zips_dir / f"{p}.zip") for p in sorted(pids)}}


def reference_record(refined_dir: Path | None, pids: list[str], refined_source: str | None) -> dict:
    """Original masks are inside the cohort zips (covered by their sha256). Refined labels: source string + file hashes."""
    rec = {"original": "ACDC expert masks inside the cohort source zips (see cohort.source_zip_sha256)"}
    if refined_dir is not None:
        files = sorted(f for p in pids for f in Path(refined_dir).glob(f"{p}_frame*.nii.gz"))
        rec["refined_rv"] = {"source": refined_source, "file_sha256": {f.name: sha_file(f) for f in files}}
    return rec


def current_record(root: Path, cohort_pids: list[str], pilot_pids: list[str], zips_dir: Path, models: list[str],
                   refined_dir: Path | None = None, refined_source: str | None = None) -> dict:
    """Everything the lock fixes, computed from the files as they are now (no approval fields)."""
    return {"lock_schema": LOCK_SCHEMA, "protocol_sha256": sha_file(root / PROTOCOL_FILE),
            "cohort": cohort_record(cohort_pids, zips_dir), "pilot_patients": sorted(pilot_pids),
            "scoring_sha256": files_sha(root, SCORING_FILES), "preprocessing_sha256": files_sha(root, PREPROCESSING_FILES),
            "models": model_records(root, models), "references": reference_record(refined_dir, cohort_pids, refined_source),
            "analysis_definitions": json.loads(json.dumps(ANALYSIS_DEFINITIONS))}


def _diff(path: str, a, b, out: list[str]) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a:
                out.append(f"{path}.{k}: not in lock")
            elif k not in b:
                out.append(f"{path}.{k}: missing now")
            else:
                _diff(f"{path}.{k}", a[k], b[k], out)
    elif a != b:
        out.append(f"{path}: changed")


def verify_lock(lock: dict, current: dict) -> list[str]:
    """Problems that must refuse the locked run (empty list = OK). Never prints hashes of patient data, only field names."""
    problems = [f"lock missing field: {k}" for k in REQUIRED if k not in lock]
    if not lock.get("approved_by_user"):
        problems.append("lock not approved by the research lead (approved_by_user empty)")
    if lock.get("lock_schema") != LOCK_SCHEMA:
        problems.append(f"lock schema {lock.get('lock_schema')} != {LOCK_SCHEMA} (v0.1 protocol-only locks are not accepted)")
    for k in REQUIRED:
        if k in ("lock_schema", "approved_by_user") or k not in lock or k not in current:
            continue
        _diff(k, lock[k], current[k], problems)
    overlap = set(current.get("cohort", {}).get("patients", [])) & set(current.get("pilot_patients", []))
    if overlap:
        problems.append(f"locked cohort overlaps the pilot cohort ({len(overlap)} patients)")
    return problems
