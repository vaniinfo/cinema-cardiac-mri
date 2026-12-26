"""The public-release privacy check catches what it should, without echoing it (synthetic strings only)."""

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("privacy_check", ROOT / "scripts" / "privacy_check.py")
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)


def hits(text, deny=()):
    return pc.check_text("x.md", text, list(deny))


def test_secrets_are_caught_and_masked():
    tok = "hf_" + "A1b2C3d4" * 5          # built at run time so this file holds no token-shaped string
    gh = "ghp_" + "Z9y8X7w6" * 5
    key = "-----BEGIN RSA " + "PRIVATE KEY-----"
    for s in (tok, gh, key, 'api_key = "' + "q" * 12 + '"'):
        h = hits(f"value {s} here")
        assert h and tok not in " ".join(h) and gh not in " ".join(h)


def test_personal_data_and_paths():
    assert hits("mail me at someone" + "@" + "hospital.org")
    assert not hits("contact: someone" + "@" + "example.com")
    assert not hits("Co-Authored-By: bot <no" + "reply" + "@" + "anthropic.com>")
    assert hits("uid 1.2.840" + ".113619.2.55.3.604688119")
    assert hits("PatientID" + ": AB12345")
    assert hits("see D:" + "/data/" + "case1/file")
    assert hits("built at /d/" + "someuser/project/")
    assert hits("home /home/" + "alice")
    assert not hits("the LV/RV/MYO labels and https://github.com/mathpluscode/CineMA")


def test_local_denylist_and_allow_marker():
    deny = [("deny list entry 1", re.compile(r"\bgeneral hospital\b", re.IGNORECASE))]
    assert hits("scanned at Example General Hospital", deny)
    assert not hits("scanned at Example General Hospital  # privacy-check: " + "allow", deny)


def test_restricted_paths():
    for p in ("private/notes.md", "data/raw/x.txt", "runs/a/b.csv", "review_packages/a.md", "x/scan.nii.gz", "x/a.dcm",
              "docs/sheet.docx", "x/weights.safetensors", "x/clinical_config.json", "README.png"):
        assert pc.check_path(p), p
    for p in ("data/sample/README.md", "runs/.gitkeep", "src/cinepipe/measure.py", "docs/figures/workflow.png"):
        assert not pc.check_path(p), p


def test_binary_blocked():
    assert any("binary" in x for x in pc.check_file("tools/blob.bin", b"\x00\x01\x02abc", []))
