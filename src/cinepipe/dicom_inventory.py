"""Header-only DICOM inventory for cine CMR exports.

Reads classic single-frame and enhanced multiframe MR objects from folders or
zip archives (in memory; the source is never modified or extracted), and emits
one record per image frame. Frames are grouped later using spatial/temporal
metadata only (never filenames) - see ``series_analysis.py``.

Privacy: identifying attributes are never copied into records. The PHI audit
reports only a *category* per attribute (empty / placeholder / present), never
the value. Series UIDs are stored as short hashes.
"""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

import pydicom

ENHANCED_MR = "1.2.840.10008.5.1.4.1.1.4.1"
CLASSIC_MR = "1.2.840.10008.5.1.4.1.1.4"

# Attributes audited for de-identification. Values are never output.
PHI_TAGS = [
    "PatientName", "PatientID", "PatientBirthDate", "PatientAddress", "PatientTelephoneNumbers",
    "OtherPatientIDs", "OtherPatientNames", "AccessionNumber", "StudyID", "StudyDate", "SeriesDate",
    "AcquisitionDate", "ContentDate", "InstitutionName", "InstitutionAddress",
    "InstitutionalDepartmentName", "ReferringPhysicianName", "PerformingPhysicianName",
    "OperatorsName", "PhysiciansOfRecord", "StationName", "DeviceSerialNumber",
    "StudyDescription", "PatientComments", "ImageComments",
]  # fmt: skip
PLACEHOLDER_RE = re.compile(r"^(anon\w*|anonymi[sz]ed|unknown|none|removed|deidentified|case[_ -]?\d+|x+|0+|n/?a)$", re.I)


def _uid_hash(uid: object) -> str:
    return hashlib.sha1(str(uid).encode()).hexdigest()[:10]


def _f(v: object) -> float | None:
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def _floats(v: object) -> tuple[float, ...] | None:
    try:
        return None if v is None else tuple(float(x) for x in v)
    except (TypeError, ValueError):
        return None


def _s(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, pydicom.multival.MultiValue)):
        return "\\".join(str(x) for x in v)
    return str(v).strip()


def iter_sources(root: Path) -> Iterator[tuple[str, str, bytes]]:
    """Yield (container, member, bytes) for every candidate file under root.

    container is the zip file name or the top-level folder; member is the path inside.
    """
    root = Path(root)
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    yield path.name, info.filename, zf.read(info)
        elif path.suffix.lower() in {".dcm", ".ima", ""}:
            yield path.parent.name, path.name, path.read_bytes()


def phi_category(value: object) -> str:
    text = _s(value)
    if text == "":
        return "empty"
    if PLACEHOLDER_RE.match(text):
        return "placeholder"
    return "present"


def audit_phi(ds: pydicom.Dataset) -> dict[str, str]:
    out = {tag: ("absent" if tag not in ds else phi_category(ds.get(tag))) for tag in PHI_TAGS}
    out["PatientIdentityRemoved"] = _s(ds.get("PatientIdentityRemoved")) or "absent"
    out["DeidentificationMethod"] = "present" if _s(ds.get("DeidentificationMethod")) else "absent"
    out["BurnedInAnnotation"] = _s(ds.get("BurnedInAnnotation")) or "absent"
    return out


def _private(ds: pydicom.Dataset, group: int, elem: int) -> object:
    el = ds.get((group, elem))
    if el is None:
        return None
    v = el.value
    if isinstance(v, bytes):
        try:
            v = v.decode("ascii", "ignore").strip("\x00 ")
        except Exception:  # noqa: BLE001
            return None
    return v


def _common(ds: pydicom.Dataset) -> dict:
    sop = str(ds.get("SOPClassUID", ""))
    kind = "enhanced" if sop == ENHANCED_MR else "classic" if sop == CLASSIC_MR else f"other:{sop}"
    ts = str(getattr(ds.file_meta, "TransferSyntaxUID", "")) if hasattr(ds, "file_meta") else ""
    return {
        "study_hash": _uid_hash(ds.get("StudyInstanceUID", "")),
        "series_hash": _uid_hash(ds.get("SeriesInstanceUID", "")),
        "sop_hash": _uid_hash(ds.get("SOPInstanceUID", "")),
        "sop_kind": kind,
        "modality": _s(ds.get("Modality")),
        "manufacturer": _s(ds.get("Manufacturer")),
        "model": _s(ds.get("ManufacturerModelName")),
        "software": _s(ds.get("SoftwareVersions")),
        "field_strength": _f(ds.get("MagneticFieldStrength")),
        "series_number": _f(ds.get("SeriesNumber")),
        "series_desc": _s(ds.get("SeriesDescription")),
        "protocol": _s(ds.get("ProtocolName")),
        "rows": _f(ds.get("Rows")),
        "cols": _f(ds.get("Columns")),
        "n_frames": int(ds.get("NumberOfFrames", 1) or 1),
        "bits_stored": _f(ds.get("BitsStored")),
        "pixel_repr": _f(ds.get("PixelRepresentation")),
        "photometric": _s(ds.get("PhotometricInterpretation")),
        "transfer_syntax": ts,
        "scanning_sequence": _s(ds.get("ScanningSequence")),
        "sequence_variant": _s(ds.get("SequenceVariant")),
        "mr_acq_type": _s(ds.get("MRAcquisitionType")),
        "tr": _f(ds.get("RepetitionTime")),
        "te": _f(ds.get("EchoTime")),
        "flip": _f(ds.get("FlipAngle")),
        "heart_rate": _f(ds.get("HeartRate")),
        "nominal_interval": _f(ds.get("NominalInterval")),
        "cardiac_n_images": _f(ds.get("CardiacNumberOfImages")),
        "low_rr": _f(ds.get("LowRRValue")),
        "high_rr": _f(ds.get("HighRRValue")),
        "patient_position": _s(ds.get("PatientPosition")),
        "has_weight": bool(_f(ds.get("PatientWeight"))),
        "has_height": bool(_f(ds.get("PatientSize"))),
    }


def _fg(frame: pydicom.Dataset, shared: pydicom.Dataset | None, seq: str, attr: str) -> object:
    """Read attr from a functional group in the per-frame item, else the shared item."""
    for item in (frame, shared):
        if item is not None and seq in item and len(item[seq].value):
            v = item[seq][0].get(attr)
            if v is not None:
                return v
    return None


def frame_records(ds: pydicom.Dataset, container: str, member: str) -> list[dict]:
    """One record per image frame (1 for classic objects, N for enhanced multiframe)."""
    base = _common(ds) | {"container": container, "member": member}
    if base["sop_kind"] == "enhanced":
        shared = ds.SharedFunctionalGroupsSequence[0] if "SharedFunctionalGroupsSequence" in ds else None
        out = []
        for i, fr in enumerate(ds.get("PerFrameFunctionalGroupsSequence", [])):
            rec = dict(base)
            rec.update(
                frame_index=i,
                iop=_floats(_fg(fr, shared, "PlaneOrientationSequence", "ImageOrientationPatient")),
                ipp=_floats(_fg(fr, shared, "PlanePositionSequence", "ImagePositionPatient")),
                pixel_spacing=_floats(_fg(fr, shared, "PixelMeasuresSequence", "PixelSpacing")),
                slice_thickness=_f(_fg(fr, shared, "PixelMeasuresSequence", "SliceThickness")),
                spacing_between_slices=_f(_fg(fr, shared, "PixelMeasuresSequence", "SpacingBetweenSlices")),
                trigger_time=_f(_fg(fr, shared, "CardiacSynchronizationSequence", "NominalCardiacTriggerDelayTime")),
                temporal_pos=_f(_fg(fr, shared, "FrameContentSequence", "TemporalPositionIndex")),
                instance_number=_f(_fg(fr, shared, "FrameContentSequence", "InStackPositionNumber")),
                image_type=_s(_fg(fr, shared, "MRImageFrameTypeSequence", "FrameType")),
                rescale_slope=_f(_fg(fr, shared, "PixelValueTransformationSequence", "RescaleSlope")),
                rescale_intercept=_f(_fg(fr, shared, "PixelValueTransformationSequence", "RescaleIntercept")),
                philips_phase=None,
                philips_slice=None,
                acq_number=_f(ds.get("AcquisitionNumber")),
            )
            out.append(rec)
        return out
    base.update(
        frame_index=0,
        iop=_floats(ds.get("ImageOrientationPatient")),
        ipp=_floats(ds.get("ImagePositionPatient")),
        pixel_spacing=_floats(ds.get("PixelSpacing")),
        slice_thickness=_f(ds.get("SliceThickness")),
        spacing_between_slices=_f(ds.get("SpacingBetweenSlices")),
        trigger_time=_f(ds.get("TriggerTime")),
        temporal_pos=_f(ds.get("TemporalPositionIdentifier")),
        instance_number=_f(ds.get("InstanceNumber")),
        image_type=_s(ds.get("ImageType")),
        rescale_slope=_f(ds.get("RescaleSlope")),
        rescale_intercept=_f(ds.get("RescaleIntercept")),
        philips_phase=_f(_private(ds, 0x2001, 0x1008)),  # Philips: cardiac phase number
        philips_slice=_f(_private(ds, 0x2001, 0x100A)),  # Philips: slice number
        acq_number=_f(ds.get("AcquisitionNumber")),
    )
    return [base]


def build_inventory(root: Path, progress: bool = True) -> tuple[list[dict], dict, list[dict]]:
    """Scan root. Returns (frame records, PHI audit summary, unreadable/unsupported files)."""
    records: list[dict] = []
    problems: list[dict] = []
    phi: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    phi_unique: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    n = 0
    for container, member, blob in iter_sources(root):
        n += 1
        if progress and n % 2000 == 0:
            print(f"  scanned {n} files", flush=True)
        try:
            ds = pydicom.dcmread(io.BytesIO(blob), stop_before_pixels=True, force=False)
        except Exception as exc:  # noqa: BLE001
            problems.append({"container": container, "member": member, "problem": f"unreadable: {type(exc).__name__}"})
            continue
        for tag, cat in audit_phi(ds).items():
            phi[container][tag][cat] += 1
        for tag in PHI_TAGS:  # count distinct values (hashed) without keeping them
            if tag in ds and _s(ds.get(tag)):
                phi_unique[container][tag].add(_uid_hash(_s(ds.get(tag))))
        if ds.get("Modality") != "MR":
            problems.append({"container": container, "member": member, "problem": f"non-MR modality {_s(ds.get('Modality'))}"})
            continue
        try:
            recs = frame_records(ds, container, member)
        except Exception as exc:  # noqa: BLE001
            problems.append({"container": container, "member": member, "problem": f"parse error: {type(exc).__name__}"})
            continue
        if not recs:
            problems.append({"container": container, "member": member, "problem": "no frames parsed"})
        records.extend(recs)
    phi_summary = {
        c: {t: dict(cnt) | {"n_distinct": len(phi_unique[c].get(t, ()))} for t, cnt in tags.items()}
        for c, tags in phi.items()
    }
    return records, phi_summary, problems
