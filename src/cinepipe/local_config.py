"""Load the local-only clinical configuration (case linkage, exclusions, wording, local data locations).

Clinical details never live in tracked source code. They are read from a JSON file that stays on the research machine:

  1. the path given on the command line (``--clinical-config``), else
  2. the path in the environment variable ``CINEPIPE_CLINICAL_CONFIG``, else
  3. ``private/local_config/clinical_config.json`` (ignored by Git).

``examples/clinical_config.example.json`` is a fully synthetic example with the same structure, and
``docs/data_schemas.md`` documents every key. The loader only reads; it never writes or prints clinical content.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV_VAR = "CINEPIPE_CLINICAL_CONFIG"
DEFAULT_PATH = ROOT / "private" / "local_config" / "clinical_config.json"
EXAMPLE_PATH = ROOT / "examples" / "clinical_config.example.json"

# Keys a clinical-comparison script may read, with the value used when the key is absent (no clinical content).
DEFAULTS: dict = {
    "export": None,                      # name of the export folder under data/raw/ and data/processed/
    "report_values_csv": None,           # parsed report values (written by scripts/report_comparison.py)
    "confirmed_linkage": {},             # {"CaseNN": "who confirmed, when"}: report-to-scan matches confirmed by a person
    "exam_blockers": {},                 # {"CASE_00N/<series>": ["reason", ...]}: exam-level reasons a value cannot be primary
    "multi_stack_patients": [],          # exams with two candidate stacks (one patient, never counted twice)
    "shared_report_exams": [],           # exams sharing one report text (left out of aggregates)
    "secondary_cases": {},               # {"CASE_00N": "reason"}: outside the primary set of the all-case comparison
    "report_exclusions": [],             # [{"report_case": "CaseNN", "ventricle": "LV", "measure": "mass_g", "reason": "..."}]
    "case_mapping_note": "report CaseNN = export CASE_0NN by number; linkage not confirmed",
    "report_exclusion_rule_note": "report value not recorded or internally inconsistent",
    "sheet_note": "NOTE: research prototype; not clinically validated",
    "reader_cover_email": "",            # optional cover-email text printed with a question sheet
}


def config_path(cli_path: Path | None = None) -> Path:
    if cli_path is not None:
        return Path(cli_path)
    env = os.environ.get(ENV_VAR)
    return Path(env) if env else DEFAULT_PATH


def load_clinical_config(cli_path: Path | None = None, required: bool = True) -> dict:
    """Return the configuration with DEFAULTS filled in. Raises SystemExit with guidance if a required file is missing."""
    p = config_path(cli_path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        if required:
            raise SystemExit(f"clinical configuration not found: {p}\n"
                             f"Copy {EXAMPLE_PATH.relative_to(ROOT).as_posix()} to private/local_config/clinical_config.json and edit it, "
                             f"or pass --clinical-config / set {ENV_VAR}. See docs/data_schemas.md.")
        cfg: dict = {}
    else:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    out = {k: (json.loads(json.dumps(v)) if isinstance(v, (dict, list)) else v) for k, v in DEFAULTS.items()}
    out.update({k: v for k, v in cfg.items() if not k.startswith("_")})
    out["_path"] = p
    return out


def exam_blockers(cfg: dict) -> dict[tuple[str, str], list[str]]:
    """{(case, series): reasons} from the 'CASE/series' keys of the configuration."""
    return {tuple(k.split("/", 1)): list(v) for k, v in cfg["exam_blockers"].items()}  # type: ignore[misc]


def report_exclusions(cfg: dict) -> dict[tuple[str, str, str], str]:
    """{(report case, ventricle, measure): reason}."""
    return {(e["report_case"], e["ventricle"], e["measure"]): e["reason"] for e in cfg["report_exclusions"]}


def resolve(p: str | None) -> Path | None:
    if p is None:
        return None
    q = Path(p)
    return q if q.is_absolute() else ROOT / q
