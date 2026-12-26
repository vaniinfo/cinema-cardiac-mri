"""Side-by-side original / segmentation-overlay rendering."""

from __future__ import annotations

from pathlib import Path

import numpy as np

# Same entity -> colour mapping in videos and charts (RV blue, MYO yellow, LV green).
LABEL_HEX = {1: "#2a78d6", 2: "#eda100", 3: "#1baf7a"}
LABEL_COLOURS = {k: tuple(int(h[i : i + 2], 16) for i in (1, 3, 5)) for k, h in LABEL_HEX.items()}
ALPHA = 0.5


def _montage(vol: np.ndarray, n_cols: int) -> np.ndarray:
    """(x, y, z[, c]) -> one 2D tile image, slices in z order, row-major.

    Each slice is displayed with array axis x horizontal and y vertical.
    Anatomical left/right is NOT verified by this display convention.
    """
    nx, ny, nz = vol.shape[:3]
    n_rows = (nz + n_cols - 1) // n_cols
    out = np.zeros((n_rows * ny, n_cols * nx, *vol.shape[3:]), dtype=vol.dtype)
    for z in range(nz):
        r, c = divmod(z, n_cols)
        out[r * ny : (r + 1) * ny, c * nx : (c + 1) * nx] = np.swapaxes(vol[:, :, z], 0, 1)
    return out


def to_uint8(images: np.ndarray) -> np.ndarray:
    """Window the whole 4D cine once (1st-99.5th percentile) so brightness is constant in time."""
    lo, hi = np.percentile(images, [1.0, 99.5])
    scaled = (images.astype(np.float32) - lo) / max(hi - lo, 1e-6)
    return (np.clip(scaled, 0, 1) * 255).astype(np.uint8)


def render_frame(image_u8: np.ndarray, labels: np.ndarray, n_cols: int, scale: int = 2) -> np.ndarray:
    """Render one phase: [original montage | overlay montage] as RGB uint8.

    Args:
        image_u8: (x, y, z) uint8.
        labels: (x, y, z) integer labels.
    """
    grey = _montage(image_u8, n_cols)
    lab = _montage(labels, n_cols)
    rgb = np.repeat(grey[..., None], 3, axis=-1).astype(np.float32)
    overlay = rgb.copy()
    for value, colour in LABEL_COLOURS.items():
        m = lab == value
        overlay[m] = (1 - ALPHA) * overlay[m] + ALPHA * np.array(colour, dtype=np.float32)
    sep = np.full((rgb.shape[0], 4, 3), 255, dtype=np.float32)
    frame = np.concatenate([rgb, sep, overlay], axis=1).astype(np.uint8)
    frame = np.repeat(np.repeat(frame, scale, axis=0), scale, axis=1)
    # yuv420p needs even dimensions
    h, w = frame.shape[:2]
    return frame[: h - h % 2, : w - w % 2]


def write_side_by_side_mp4(
    images: np.ndarray,
    labels: np.ndarray,
    path: Path,
    fps: float,
    n_cols: int = 4,
    n_loops: int = 3,
) -> None:
    """Write synchronized original | overlay video; images/labels are (x, y, z, t)."""
    import imageio.v2 as imageio

    images_u8 = to_uint8(images)
    nt = images.shape[-1]
    with imageio.get_writer(path, fps=fps, codec="libx264", quality=8, macro_block_size=1) as writer:
        for _ in range(n_loops):
            for t in range(nt):
                writer.append_data(render_frame(images_u8[..., t], labels[..., t], n_cols))


def write_contact_sheet(images: np.ndarray, labels: np.ndarray, phases: list[int], path: Path, n_cols: int = 4) -> None:
    """Static PNG of selected phases (stacked vertically) for visual QC."""
    import imageio.v2 as imageio

    images_u8 = to_uint8(images)
    rows = [render_frame(images_u8[..., t], labels[..., t], n_cols) for t in phases]
    sep = np.full((6, rows[0].shape[1], 3), 255, dtype=np.uint8)
    stacked = []
    for r in rows:
        stacked += [r, sep]
    imageio.imwrite(path, np.concatenate(stacked[:-1], axis=0))
