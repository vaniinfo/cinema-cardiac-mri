"""Verify unpacked public-benchmark inputs against their source archives before any inference (task T14).

Until 2026-12-26 the locked-set loader unpacked a patient's zip only when the target folder did not exist, and otherwise used
whatever the folder held. A folder left over from an earlier archive, edited by hand, or half-written by an interrupted unpack
would have been used silently. Now an existing folder is never trusted on its own:

- `verify_extracted` compares every kept member of the source zip (images, masks, Info.cfg) with the unpacked file, byte for
  byte via sha256, and reports missing files (partial unpack), altered files, and extra files that are not in the archive
  (stale leftovers). Optionally the zip itself is checked against an expected sha256 (from the lock).
- `extract_fresh` unpacks into a folder that must not exist yet (an isolated, new directory), refuses unsafe member names, and
  verifies the result.
- `prepare_inputs` does one of the two for every patient and refuses the run on any problem.

Messages name files only; hashes of data are never printed. Synthetic fixtures only in tests.
"""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path, PurePosixPath

KEEP_SUFFIXES = (".nii.gz", "Info.cfg")


class InputVerificationError(RuntimeError):
    pass


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def archive_members(zip_path: Path, pid: str) -> dict[str, str]:
    """{file name: sha256} of the kept members of one patient's archive. Unsafe or ambiguous archives raise."""
    out: dict[str, str] = {}
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            n = info.filename
            parts = PurePosixPath(n).parts
            if n.startswith(("/", "\\")) or ".." in parts or ":" in n or "\\" in n:
                raise InputVerificationError(f"{Path(zip_path).name}: unsafe member name")
            if not n.endswith(KEEP_SUFFIXES):
                continue
            if len(parts) != 2 or parts[0] != pid:
                raise InputVerificationError(f"{Path(zip_path).name}: member outside the patient folder")
            name = parts[1]
            if name in out:
                raise InputVerificationError(f"{Path(zip_path).name}: duplicate member {name}")
            out[name] = sha256_bytes(z.read(info))
    if not out:
        raise InputVerificationError(f"{Path(zip_path).name}: no image, mask or Info.cfg members")
    return out


def verify_extracted(dest: Path, zip_path: Path, pid: str, expected_zip_sha256: str | None = None) -> list[str]:
    """Problems with an unpacked patient folder (empty list = identical to the archive's kept members)."""
    problems = []
    if expected_zip_sha256 is not None and sha256_file(zip_path) != expected_zip_sha256:
        problems.append(f"{pid}: source archive differs from the locked archive")
    if not Path(dest).is_dir():
        return problems + [f"{pid}: not extracted"]
    want = archive_members(zip_path, pid)
    have = {p.name: p for p in Path(dest).iterdir()}
    for name, h in sorted(want.items()):
        if name not in have:
            problems.append(f"{pid}: missing {name} (partial extraction)")
        elif not have[name].is_file() or sha256_file(have[name]) != h:
            problems.append(f"{pid}: {name} differs from the archive (altered or stale)")
    for name in sorted(set(have) - set(want)):
        problems.append(f"{pid}: extra file {name} not in the archive (stale)")
    return problems


def extract_fresh(zip_path: Path, pid: str, dest: Path, expected_zip_sha256: str | None = None) -> Path:
    """Unpack the kept members into a NEW folder (must not exist), then verify it. Raises on any problem."""
    dest = Path(dest)
    if dest.exists():
        raise InputVerificationError(f"{pid}: fresh extraction target already exists")
    if expected_zip_sha256 is not None and sha256_file(zip_path) != expected_zip_sha256:
        raise InputVerificationError(f"{pid}: source archive differs from the locked archive")
    members = archive_members(zip_path, pid)  # validates names before anything is written
    dest.mkdir(parents=True)
    with zipfile.ZipFile(zip_path) as z:
        for name in members:
            (dest / name).write_bytes(z.read(f"{pid}/{name}"))
    problems = verify_extracted(dest, zip_path, pid, expected_zip_sha256)
    if problems:
        raise InputVerificationError("; ".join(problems))
    return dest


def prepare_inputs(pids: list[str], zips_dir: Path, src_root: Path, expected_zip_sha256: dict[str, str] | None = None) -> dict:
    """Verify each existing patient folder, or freshly extract a missing one; refuse on any problem.

    Returns a record for the run manifest: patient -> "verified existing" | "freshly extracted", plus the archive sha256s.
    """
    expected_zip_sha256 = expected_zip_sha256 or {}
    record, problems = {"patients": {}, "source_zip_sha256": {}}, []
    for pid in pids:
        z = Path(zips_dir) / f"{pid}.zip"
        if not z.is_file():
            problems.append(f"{pid}: source archive not found")
            continue
        d = Path(src_root) / pid
        exp = expected_zip_sha256.get(pid)
        try:
            if d.exists():
                p = verify_extracted(d, z, pid, exp)
                if p:
                    problems += p
                    continue
                record["patients"][pid] = "verified existing"
            else:
                extract_fresh(z, pid, d, exp)
                record["patients"][pid] = "freshly extracted"
        except (InputVerificationError, zipfile.BadZipFile) as e:
            problems.append(str(e))
            continue
        record["source_zip_sha256"][pid] = sha256_file(z)
    if problems:
        raise InputVerificationError("input verification failed:\n  " + "\n  ".join(problems))
    return record
