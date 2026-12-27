"""Lock record for the locked public benchmark (task T07; protocol section 0, introduced in v0.2; schema 3 since T31).

v0.1 locked only the protocol's sha256. The lock now also fixes everything that could change a result without changing the
protocol text: the cohort (patient list and the sha256 of each unchanged source zip), the scoring and summary code, the
preprocessing and inference code, each checkpoint (HF revision and weights sha256, plus its config file), the reference label
versions and the analysis definitions (thresholds). Before the locked run the current state is recomputed and compared field by
field; any drift refuses the run. The locked cohort must not overlap the pilot cohort.

This module only builds and compares records. Creating the real lock (configs/public_benchmark_lock.json) is the research
lead's decision after approving the protocol; nothing here writes it.

T31 (2026-12-27): schema 3. The two hand-written file lists missed modules that change results (for example
benchmark_relations.py, series_analysis.py, the package __init__ and rescore_benchmark.py). The lock now also records
`analysis_code_sha256`: the sha256 of every project file reachable by import from the benchmark entry points (computed with
`dependency_closure`, a static reading of the import statements, plus project scripts loaded by file path), and
`environment_sha256` (dependency pins and the pinned upstream CineMA commit). Third-party packages are fixed by those pins,
not hashed file by file.
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import yaml

from cinepipe.benchmark import ANALYSIS_DEFINITIONS

LOCK_SCHEMA = 3
SCORING_FILES = ("src/cinepipe/benchmark.py", "src/cinepipe/benchmark_scoring.py", "src/cinepipe/benchmark_summary.py",
                 "scripts/public_benchmark.py", "scripts/summarise_benchmark.py")
PREPROCESSING_FILES = ("src/cinepipe/preprocess.py", "src/cinepipe/segment.py", "src/cinepipe/checkpoint.py",
                       "src/cinepipe/convert.py", "src/cinepipe/input_verification.py")
PROTOCOL_FILE = "docs/protocol_public_benchmark.md"
# every script whose output feeds a locked result; their project imports are followed recursively (T31)
ENTRY_POINTS = ("scripts/public_benchmark.py", "scripts/rescore_benchmark.py", "scripts/summarise_benchmark.py")
ENVIRONMENT_FILES = ("configs/constraints.txt", "configs/requirements-extra.txt", "scripts/setup_env.sh", "pyproject.toml")
REQUIRED = ("lock_schema", "approved_by_user", "protocol_sha256", "cohort", "pilot_patients", "scoring_sha256",
            "preprocessing_sha256", "analysis_code_sha256", "environment_sha256", "models", "references",
            "analysis_definitions")


def sha_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def files_sha(root: Path, rels) -> dict:
    return {r: sha_file(root / r) for r in rels}


def _imports(path: Path) -> tuple[set[str], set[str]]:
    """Module names imported by a file, and string constants ending in .py (scripts loaded by file path)."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    mods, pyfiles = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            mods.add(node.module)
            mods.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(".py"):
            pyfiles.add(node.value)
    return mods, pyfiles


def _resolve(root: Path, mod: str) -> list[str]:
    """Project files for a module name: src/<pkg>/<mod>.py, its package __init__.py files, or scripts/<mod>.py."""
    out = []
    parts = mod.split(".")
    for i in range(1, len(parts) + 1):
        base = Path("src", *parts[:i])
        for cand in (base.with_suffix(".py"), base / "__init__.py"):
            if (root / cand).is_file():
                out.append(cand.as_posix())
    if len(parts) == 1 and (root / "scripts" / f"{mod}.py").is_file():
        out.append(f"scripts/{mod}.py")
    return out


def dependency_closure(root: Path, entries=ENTRY_POINTS) -> list[str]:
    """Every project file (src/ and scripts/) reachable by import from `entries`, the entries included. Static reading of
    import statements; scripts loaded via importlib by file name are included when their name appears as a string."""
    root = Path(root)
    todo, seen = list(entries), set()
    while todo:
        rel = todo.pop()
        if rel in seen:
            continue
        seen.add(rel)
        mods, pyfiles = _imports(root / rel)
        for m in mods:
            todo.extend(r for r in _resolve(root, m) if r not in seen)
        for f in pyfiles:
            name = Path(f).name
            if (root / "scripts" / name).is_file():
                todo.append(f"scripts/{name}")
    return sorted(seen)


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
            "analysis_code_sha256": files_sha(root, dependency_closure(root)),
            "environment_sha256": files_sha(root, [f for f in ENVIRONMENT_FILES if (root / f).is_file()]),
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
        problems.append(f"lock schema {lock.get('lock_schema')} != {LOCK_SCHEMA} (earlier lock schemas are not accepted)")
    for k in REQUIRED:
        if k in ("lock_schema", "approved_by_user") or k not in lock or k not in current:
            continue
        _diff(k, lock[k], current[k], problems)
    overlap = set(current.get("cohort", {}).get("patients", [])) & set(current.get("pilot_patients", []))
    if overlap:
        problems.append(f"locked cohort overlaps the pilot cohort ({len(overlap)} patients)")
    return problems
