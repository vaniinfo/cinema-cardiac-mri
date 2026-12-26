"""Group frame records into geometric stacks and check cine consistency.

Grouping uses only DICOM spatial/temporal metadata:
  series -> stacks (same matrix, pixel spacing, orientation, image type)
         -> slices (distinct positions along the slice normal)
         -> phases (ordered by trigger time).
Nothing here reads filenames or pixel data. Incompatible groups are never merged.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

import numpy as np

POS_TOL_MM = 0.05  # two frames are the same slice if their normal positions differ less than this
SPACING_TOL_MM = 0.1  # tolerance for "uniform" slice spacing
MIN_CINE_PHASES = 10

VIEW_PATTERNS = [  # checked in order, on series description + protocol name
    ("flow", r"(?<![a-z])(qf|q-?flow|flow|pc|venc|phase.?contrast)(?![a-z])"),
    ("perfusion", r"perf|stress|rest(?![a-z])|dyn"),
    ("lge", r"lge|psir|late|delayed|viab|scar|look.?locker|ti.?scout"),
    ("mapping", r"t1.?map|t2.?map|molli|shmolli|t2\*|mapping"),
    ("tagging", r"tag|grid|spamm"),
    ("survey", r"survey|scout|locali[sz]er|plan|ref"),
    ("sax", r"(?<![a-z])(sa|sax|short|sht)(?![a-z])|short.?axis"),
    ("4ch", r"4.?ch|four|hla|4c(?![a-z])"),
    ("2ch", r"2.?ch|two|vla|2c(?![a-z])"),
    ("3ch", r"3.?ch|three|lvot|3c(?![a-z])|aov"),
    ("rvot", r"rvot|rv.?2|rv.?in|rv.?out"),
]


def guess_view_from_text(*texts: str) -> str:
    """Label-based hint only; site naming conventions are unverified."""
    text = " ".join(t for t in texts if t).lower().replace("_", " ")
    for name, pattern in VIEW_PATTERNS:
        if re.search(pattern, text):
            return name
    return "unknown"


def slice_normal(iop: tuple[float, ...]) -> np.ndarray:
    """Unit normal = row direction x column direction (DICOM ImageOrientationPatient)."""
    row, col = np.asarray(iop[:3], float), np.asarray(iop[3:], float)
    n = np.cross(row, col)
    return n / np.linalg.norm(n)


def plane_name(normal: np.ndarray) -> str:
    """Dominant anatomical plane of the slice and its tilt from that plane (degrees)."""
    names = ["sagittal", "coronal", "axial"]  # normal along patient x (L), y (P), z (H)
    k = int(np.argmax(np.abs(normal)))
    tilt = float(np.degrees(np.arccos(min(1.0, abs(normal[k])))))
    return f"{names[k]}{'' if tilt < 10 else f' oblique {tilt:.0f}deg'}"


def _stack_key(r: dict) -> tuple:
    iop = tuple(round(v, 3) for v in r["iop"]) if r.get("iop") else None
    ps = tuple(round(v, 4) for v in r["pixel_spacing"]) if r.get("pixel_spacing") else None
    return (r.get("rows"), r.get("cols"), ps, iop, r.get("image_type"))


def split_stacks(records: list[dict]) -> list[list[dict]]:
    """Split one series into geometrically/type-compatible stacks."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in records:
        groups[_stack_key(r)].append(r)
    return list(groups.values())


def cluster_positions(values: np.ndarray, tol: float = POS_TOL_MM) -> tuple[np.ndarray, np.ndarray]:
    """Cluster 1D positions; returns (slice index per value, sorted slice positions)."""
    order = np.argsort(values)
    idx = np.zeros(len(values), dtype=int)
    centres: list[list[float]] = []
    for i in order:
        if centres and abs(values[i] - np.mean(centres[-1])) <= tol:
            centres[-1].append(values[i])
        else:
            centres.append([values[i]])
        idx[i] = len(centres) - 1
    return idx, np.array([np.mean(c) for c in centres])


def analyse_stack(records: list[dict]) -> dict:
    """Analyse one stack. Returns a report with ordering and a list of flags.

    report["order"] is a list (slices, ascending along the normal) of lists
    (phases, ascending trigger time) of indices into ``records``.
    """
    flags: list[str] = []
    rep: dict = {"n_frames": len(records), "flags": flags}
    r0 = records[0]
    rep.update(rows=r0.get("rows"), cols=r0.get("cols"), image_type=r0.get("image_type"),
               pixel_spacing=r0.get("pixel_spacing"), slice_thickness=r0.get("slice_thickness"),
               header_spacing_between_slices=r0.get("spacing_between_slices"))  # fmt: skip

    if any(r.get("iop") is None or r.get("ipp") is None for r in records):
        flags.append("UNSUPPORTED: missing ImageOrientationPatient/ImagePositionPatient")
        return rep
    if r0.get("pixel_spacing") is None:
        flags.append("UNSUPPORTED: missing PixelSpacing")

    normal = slice_normal(r0["iop"])
    rep["normal"] = [float(v) for v in normal]
    rep["plane"] = plane_name(normal)
    ipp = np.array([r["ipp"] for r in records], float)
    pos = ipp @ normal
    slice_idx, slice_pos = cluster_positions(pos)
    n_slices = len(slice_pos)
    rep["n_slices"] = n_slices
    rep["slice_positions_mm"] = [float(v) for v in slice_pos]

    # In-plane origin must be consistent across slices for a rectilinear stack.
    inplane = ipp - np.outer(pos, normal)
    drift = float(np.linalg.norm(inplane - inplane[0], axis=1).max())
    rep["inplane_origin_drift_mm"] = drift
    if drift > 0.5:
        flags.append(f"slices not aligned in-plane (origin drift {drift:.1f} mm)")

    # Slice spacing from positions (authoritative), compared with header values.
    if n_slices > 1:
        diffs = np.diff(slice_pos)
        rep["slice_spacing_mm"] = float(np.median(diffs))
        rep["slice_spacing_min_max_mm"] = [float(diffs.min()), float(diffs.max())]
        if diffs.max() - diffs.min() > SPACING_TOL_MM:
            ratio = diffs / np.median(diffs)
            if np.any(np.abs(ratio - np.round(ratio)) < 0.05) and np.any(np.round(ratio) >= 2):
                flags.append(f"MISSING SLICE(S): spacing {np.round(diffs, 2).tolist()} mm")
            else:
                flags.append(f"INCONSISTENT SLICE SPACING: {np.round(diffs, 2).tolist()} mm")
        hdr = r0.get("spacing_between_slices")
        if hdr and abs(hdr - rep["slice_spacing_mm"]) > SPACING_TOL_MM:
            flags.append(f"header SpacingBetweenSlices {hdr} != measured {rep['slice_spacing_mm']:.2f} mm")
        th = r0.get("slice_thickness")
        if th:
            rep["slice_gap_mm"] = rep["slice_spacing_mm"] - th
    else:
        rep["slice_spacing_mm"] = None

    # Temporal structure per slice.
    order: list[list[int]] = []
    phases_per_slice: list[int] = []
    dup_total = 0
    no_trigger = 0
    dt_all: list[float] = []
    t_max: list[float] = []
    order_mismatch = 0
    for s in range(n_slices):
        members = [i for i in range(len(records)) if slice_idx[i] == s]
        trig = [records[i].get("trigger_time") for i in members]
        if any(t is None for t in trig):
            no_trigger += 1
            # fall back to temporal position / instance number, clearly flagged
            key = [(records[i].get("temporal_pos") or 0, records[i].get("instance_number") or 0) for i in members]
            members = [m for _, m in sorted(zip(key, members))]
        else:
            counts = Counter(round(t, 3) for t in trig)
            dup_total += sum(c - 1 for c in counts.values())
            members = [m for _, m in sorted(zip(trig, members))]
            t_sorted = sorted(counts)
            if len(t_sorted) > 1:
                dt_all.extend(np.diff(t_sorted).tolist())
            t_max.append(t_sorted[-1])
            # cross-check trigger-time order against the vendor phase counter / instance number
            for alt in ("philips_phase", "instance_number"):
                vals = [records[m].get(alt) for m in members]
                if all(v is not None for v in vals) and len(set(vals)) == len(vals):
                    if vals != sorted(vals):
                        order_mismatch += 1
                    break
        order.append(members)
        phases_per_slice.append(len(members))
    rep["order"] = order
    rep["phases_per_slice"] = phases_per_slice
    rep["n_phases"] = int(np.median(phases_per_slice))

    if no_trigger:
        flags.append(f"no TriggerTime on {no_trigger}/{n_slices} slices (phase order from fallback counters)")
    if dup_total:
        flags.append(f"DUPLICATES: {dup_total} frames share slice position and trigger time")
    if len(set(phases_per_slice)) > 1:
        flags.append(f"MISSING/UNEQUAL PHASES per slice: {dict(Counter(phases_per_slice))}")
    if order_mismatch:
        flags.append(f"trigger-time order disagrees with phase/instance counter on {order_mismatch} slices")

    if dt_all:
        rep["temporal_resolution_ms"] = float(np.median(dt_all))
        rep["temporal_resolution_min_max_ms"] = [float(min(dt_all)), float(max(dt_all))]
        rep["last_trigger_ms_min_max"] = [float(min(t_max)), float(max(t_max))]
        if max(dt_all) > 1.5 * rep["temporal_resolution_ms"] + 1:
            flags.append("irregular phase spacing in time (possible missing phase)")
        if max(t_max) - min(t_max) > 2 * rep["temporal_resolution_ms"]:
            flags.append("trigger-time range differs between slices (per-slice heart-rate variation)")
    nominal = [r.get("nominal_interval") for r in records if r.get("nominal_interval")]
    hr = [r.get("heart_rate") for r in records if r.get("heart_rate")]
    rep["nominal_interval_ms_min_max"] = [min(nominal), max(nominal)] if nominal else None
    rep["heart_rate_min_max"] = [min(hr), max(hr)] if hr else None

    rep["is_cine"] = bool(rep["n_phases"] >= MIN_CINE_PHASES and not no_trigger)
    rep["extent_mm"] = float(slice_pos[-1] - slice_pos[0] + (r0.get("slice_thickness") or 0)) if n_slices else 0.0
    return rep


def angle_between_planes_deg(n1: list[float], n2: list[float]) -> float:
    """Angle between two slice planes (0 = parallel, 90 = perpendicular)."""
    c = abs(float(np.dot(n1, n2)))
    return float(np.degrees(np.arccos(min(1.0, c))))
