"""Convert one analysed cine stack (classic single-frame DICOM) to a native-geometry 4D volume.

Array convention (same as upstream CineMA / ukbb_cardiac): arr[x, y, z, t] with
x = DICOM column index, y = DICOM row index (i.e. pixel_array.T), z = slice index
ascending along the slice normal (row x column direction), t = phase by trigger time.
Geometry is kept in DICOM patient coordinates (LPS, mm). Source files are only read.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pydicom
import SimpleITK as sitk  # noqa: N813

from cinepipe.series_analysis import analyse_stack, slice_normal


@dataclass
class Grid:
    """Rectilinear 3D sampling grid in LPS mm. direction columns = x, y, z axis unit vectors."""

    origin: tuple[float, float, float]  # centre of voxel (0, 0, 0)
    spacing: tuple[float, float, float]
    direction: tuple[float, ...]  # 3x3 row-major, as SimpleITK
    size: tuple[int, int, int]

    def matrix(self) -> np.ndarray:
        return np.array(self.direction, float).reshape(3, 3)

    def index_to_physical(self, ijk: np.ndarray) -> np.ndarray:
        return np.asarray(self.origin) + (np.asarray(ijk, float) * np.asarray(self.spacing)) @ self.matrix().T

    def physical_to_index(self, p: np.ndarray) -> np.ndarray:
        return ((np.asarray(p, float) - np.asarray(self.origin)) @ self.matrix()) / np.asarray(self.spacing)

    def to_dict(self) -> dict:
        return asdict(self)

    def voxel_volume_ml(self) -> float:
        return float(np.prod(self.spacing)) / 1000.0


def stack_grid(records: list[dict], report: dict) -> Grid:
    """Native grid of an analysed stack; refuses stacks with geometry flags."""
    blocking = [f for f in report["flags"] if any(k in f for k in ("UNSUPPORTED", "MISSING", "INCONSISTENT", "DUPLICATES", "not aligned"))]
    if blocking:
        raise ValueError(f"Stack not convertible: {blocking}")
    first = records[report["order"][0][0]]
    row_dir, col_dir = np.array(first["iop"][:3]), np.array(first["iop"][3:])
    normal = slice_normal(first["iop"])
    row_spacing, col_spacing = first["pixel_spacing"]  # DICOM: (between rows, between columns)
    n_slices = report["n_slices"]
    dz = report["slice_spacing_mm"] if n_slices > 1 else float(first["slice_thickness"])
    direction = np.stack([row_dir, col_dir, normal], axis=1)  # columns: x (along a row), y (down a column), z
    return Grid(
        origin=tuple(float(v) for v in first["ipp"]),
        spacing=(float(col_spacing), float(row_spacing), float(dz)),
        direction=tuple(float(v) for v in direction.reshape(-1)),
        size=(int(first["cols"]), int(first["rows"]), int(n_slices)),
    )


def trigger_times(records: list[dict], report: dict) -> np.ndarray:
    """(z, t) trigger times in ms."""
    return np.array([[records[i]["trigger_time"] for i in members] for members in report["order"]], float)


def load_stack(zip_path: Path, records: list[dict]) -> tuple[np.ndarray, Grid, np.ndarray, dict]:
    """Read pixels for one stack. Returns (arr[x,y,z,t] float32, grid, trigger_ms[z,t], info)."""
    report = analyse_stack(records)
    grid = stack_grid(records, report)
    if len(set(report["phases_per_slice"])) != 1:
        raise ValueError("Unequal phases per slice")
    nz, nt = report["n_slices"], report["n_phases"]
    arr = np.zeros((*grid.size[:2], nz, nt), dtype=np.float32)
    scale_slopes = set()
    with zipfile.ZipFile(zip_path) as zf:
        for z, members in enumerate(report["order"]):
            for t, i in enumerate(members):
                ds = pydicom.dcmread(io.BytesIO(zf.read(records[i]["member"])))
                px = ds.pixel_array.astype(np.float32)
                slope = float(ds.get("RescaleSlope", 1.0) or 1.0)
                intercept = float(ds.get("RescaleIntercept", 0.0) or 0.0)
                arr[:, :, z, t] = (px * slope + intercept).T
                el = ds.get((0x2005, 0x100E))  # Philips scale slope
                scale_slopes.add((slope, intercept, None if el is None else round(float(el.value), 9)))
    info = {
        "n_slices": nz,
        "n_phases": nt,
        "intensity_scaling_sets": len(scale_slopes),
        "flags": list(report["flags"]),
    }
    if len(scale_slopes) > 1:
        info["flags"].append(f"intensity scaling differs between frames ({len(scale_slopes)} sets); stored values used")
    return arr, grid, trigger_times(records, report), info


def to_sitk(vol_xyz: np.ndarray, grid: Grid) -> sitk.Image:
    img = sitk.GetImageFromArray(np.ascontiguousarray(np.transpose(vol_xyz)))
    img.SetOrigin(grid.origin)
    img.SetSpacing(grid.spacing)
    img.SetDirection(grid.direction)
    return img


def from_sitk(img: sitk.Image) -> np.ndarray:
    return np.transpose(sitk.GetArrayFromImage(img))


def write_4d(arr_xyzt: np.ndarray, grid: Grid, path: Path, dt_ms: float = 1.0) -> None:
    """Write (x, y, z, t) as 4D NIfTI with the native geometry; time spacing = dt_ms."""
    frames = [to_sitk(arr_xyzt[..., t], grid) for t in range(arr_xyzt.shape[-1])]
    sitk.WriteImage(sitk.JoinSeries(frames, 0.0, float(dt_ms)), str(path), useCompression=True)
