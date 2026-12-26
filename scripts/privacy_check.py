"""Public-release privacy and secret check for files that Git would publish.

    "$PY" -I scripts/privacy_check.py --staged        # files staged for the next commit (used by .githooks/pre-commit)
    "$PY" -I scripts/privacy_check.py --all           # every tracked or committable (not ignored) file
    "$PY" -I scripts/privacy_check.py PATH [PATH ...] # specific files

Blocks (exit code 1):
  * restricted locations: private/, data/ (except placeholders), runs/, review_packages/, models/, third_party/, .venv/
  * restricted file types: medical images (DICOM, NIfTI), arrays, pickles, model weights, archives, office documents, videos,
    and any other binary file (images are only allowed under docs/figures/ and must pass a manual review)
  * secrets: Hugging Face / GitHub / AWS / OpenAI / Slack tokens, private keys, password or token assignments
  * personal data: e-mail addresses (example.com/org and noreply addresses allowed), DICOM UIDs, DICOM patient tags
  * absolute local paths (Windows drive paths, /home/<user>, /Users/<user>, Git Bash drive paths)
  * project-specific terms from a LOCAL deny list (private/local_config/privacy_denylist.txt, one regular expression per line;
    case-insensitive). The deny list holds names, institutions and real case keys, so it is never committed itself.
A line containing the marker "privacy-check: allow" is skipped (use sparingly; every use is visible in review).
Findings are printed as file:line and rule; matched text is masked so the check does not echo what it is protecting.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DENYLIST = ROOT / "private" / "local_config" / "privacy_denylist.txt"
ALLOW_MARK = "privacy-check: allow"

PLACEHOLDERS = {"data/raw/.gitkeep", "data/processed/.gitkeep", "data/sample/.gitkeep", "data/sample/README.md", "models/.gitkeep",
                "runs/.gitkeep"}
BLOCKED_DIRS = ("private/", "data/", "runs/", "review_packages/", "models/", "third_party/", ".venv/", ".cache/")
BLOCKED_SUFFIXES = (".dcm", ".ima", ".nii", ".nii.gz", ".mha", ".mhd", ".nrrd", ".npz", ".npy", ".pkl", ".pickle", ".h5", ".hdf5",
                    ".safetensors", ".pt", ".pth", ".ckpt", ".onnx", ".zip", ".7z", ".tar", ".gz", ".docx", ".doc", ".pdf",
                    ".xlsx", ".xls", ".pptx", ".mp4", ".avi", ".mov", ".gif", ".env")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".svg")
IMAGE_DIR = "docs/figures/"
BLOCKED_NAMES = {"DICOMDIR", "clinical_config.json", "privacy_denylist.txt", "settings.local.json", "CLAUDE.local.md"}

RULES: list[tuple[str, re.Pattern]] = [
    ("secret: Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("secret: GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})")),
    ("secret: AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("secret: OpenAI/Anthropic-style key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}")),
    ("secret: Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("secret: private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("secret: credential assignment", re.compile(r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]")),
    ("personal data: e-mail address", re.compile(r"\b[A-Za-z0-9._%+-]+@(?!example\.(?:com|org)\b)(?!users\.noreply\.github\.com\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("personal data: DICOM UID", re.compile(r"\b(?:1\.2\.840\.(?!10008\.)\d+|1\.3\.46\.\d+|2\.25)(?:\.\d+){3,}\b")),
    ("personal data: DICOM patient tag with value", re.compile(r"(?i)\b(?:PatientName|PatientID|PatientBirthDate|InstitutionName|ReferringPhysicianName)\b\s*[:=]\s*['\"]?[A-Za-z0-9^]{2,}")),
    ("local path: Windows drive", re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]+(?:Users|Documents|Desktop|tools|Windows|Program|[A-Za-z_]\w*[\\/])", re.IGNORECASE)),
    ("local path: user home", re.compile(r"(?:/home/|/Users/)[A-Za-z0-9._-]+")),
    ("local path: Git Bash drive", re.compile(r"(?<![\w/.:<-])/[a-zA-Z]/[A-Za-z_][\w.-]*/")),
]
EMAIL_ALLOW = re.compile(r"(?i)noreply@|@users\.noreply\.github\.com|@example\.(?:com|org)|git@github\.com")


def git(*args: str) -> list[str]:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [x for x in out.splitlines() if x.strip()]


def load_denylist(path: Path = DENYLIST) -> list[tuple[str, re.Pattern]]:
    if not path.exists():
        return []
    rules = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if line and not line.startswith("#"):
            rules.append((f"deny list entry {i}", re.compile(line, re.IGNORECASE)))
    return rules


def mask(s: str) -> str:
    return s[0] + "*" * max(1, len(s) - 2) + s[-1] if len(s) > 2 else "**"


def check_path(rel: str) -> list[str]:
    low = rel.lower()
    if rel in PLACEHOLDERS:
        return []
    probs = []
    if low.startswith(BLOCKED_DIRS):
        probs.append("restricted location")
    if Path(rel).name in BLOCKED_NAMES:
        probs.append("restricted file name")
    if low.endswith(BLOCKED_SUFFIXES):
        probs.append("restricted file type")
    if low.endswith(IMAGE_SUFFIXES) and not low.startswith(IMAGE_DIR):
        probs.append(f"image outside {IMAGE_DIR} (images need manual review)")
    return probs


def check_text(rel: str, text: str, deny: list[tuple[str, re.Pattern]]) -> list[str]:
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if ALLOW_MARK in line:
            continue
        for name, rx in RULES + deny:
            for m in rx.finditer(line):
                if name.startswith("personal data: e-mail") and EMAIL_ALLOW.search(m.group(0)):
                    continue
                out.append(f"{rel}:{n}: {name} [{mask(m.group(0))}]")
    return out


def check_file(rel: str, data: bytes, deny: list[tuple[str, re.Pattern]]) -> list[str]:
    probs = [f"{rel}: {p}" for p in check_path(rel)]
    if b"\0" in data[:8192] and not rel.lower().endswith(IMAGE_SUFFIXES):
        probs.append(f"{rel}: binary file")
        return probs
    if rel.lower().endswith(IMAGE_SUFFIXES):
        return probs
    return probs + check_text(rel, data.decode("utf-8", errors="replace"), deny)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--staged", action="store_true", help="check the staged version of every staged file")
    g.add_argument("--all", action="store_true", help="check every tracked or committable (not ignored) file")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--denylist", type=Path, default=DENYLIST)
    a = ap.parse_args(argv)
    deny = load_denylist(a.denylist)
    findings: list[str] = []
    if a.staged:
        for rel in git("diff", "--cached", "--name-only", "--diff-filter=ACMR"):
            data = subprocess.run(["git", "show", f":{rel}"], cwd=ROOT, capture_output=True, check=True).stdout
            findings += check_file(rel, data, deny)
    else:
        rels = git("ls-files", "--cached", "--others", "--exclude-standard") if a.all or not a.paths else \
            [Path(p).resolve().relative_to(ROOT).as_posix() for p in a.paths]
        for rel in rels:
            p = ROOT / rel
            if p.is_file():
                findings += check_file(rel, p.read_bytes(), deny)
    scope = "staged files" if a.staged else ("given files" if a.paths else "tracked and committable files")
    note = f"local deny list: {len(deny)} entries" if deny else "local deny list: not present (generic rules only)"
    if findings:
        print(f"privacy check FAILED on {scope} ({note}):")
        print("\n".join(findings))
        return 1
    print(f"privacy check passed on {scope} ({note})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
