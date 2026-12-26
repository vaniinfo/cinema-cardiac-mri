"""The public automation files are valid, complete and free of restricted content."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("privacy_check", ROOT / "scripts" / "privacy_check.py")
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)


def test_project_status_schema():
    s = json.loads((ROOT / "automation" / "project_status.json").read_text(encoding="utf-8"))
    for key in ("project", "research_phase", "completed_milestones", "approved_tasks", "pending_decisions", "latest_experiments",
                "tests", "git", "known_limitations", "next_recommended_actions"):
        assert s[key], key
    assert s["git"]["pushed"] is False or s["git"]["pushed"] is True
    assert "not for diagnostic use" in s["project"]["clinical_validation"]


def test_checkpoint_template_sections():
    t = (ROOT / "automation" / "checkpoint_template.md").read_text(encoding="utf-8")
    for h in ("Task identifier", "Research objective", "Implementation changes", "Files changed", "Experiments performed",
              "Tests and results", "Evidence supporting conclusions", "Remaining uncertainties", "Decisions required",
              "Recommended next steps"):
        assert h in t, h


def test_automation_files_pass_privacy_rules():
    for f in ("project_status.json", "checkpoint_template.md"):
        rel = f"automation/{f}"
        assert pc.check_file(rel, (ROOT / rel).read_bytes(), pc.load_denylist()) == []


def test_next_steps_tracker_sections():
    t = (ROOT / "NEXT_STEPS.md").read_text(encoding="utf-8")
    for h in ("## Approved", "## In progress", "## Proposed (not approved)", "## Completed", "## Deferred",
              "## Open decisions"):
        assert h in t, h
    assert pc.check_file("NEXT_STEPS.md", t.encode("utf-8"), pc.load_denylist()) == []
