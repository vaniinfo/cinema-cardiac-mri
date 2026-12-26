"""Per-frame short-axis segmentation with a fine-tuned CineMA ConvUNetR.

Reproduces the model-side preprocessing of the upstream example
(cinema/examples/inference/segmentation_sax.py): per-frame min-max intensity
scaling and zero padding at the END of each axis up to the patch size, with the
prediction cropped back to the input size. Unlike the demo, every cardiac phase
is segmented (the demo uses every 5th frame).
"""

from __future__ import annotations

import time

import numpy as np
import torch


def check_input_shape(shape_xyz: tuple[int, ...], patch_size: tuple[int, ...]) -> None:
    """The model has a fixed input grid; inputs may be smaller (padded) but not larger."""
    if len(shape_xyz) != 3:
        raise ValueError(f"Expected (x, y, z), got shape {shape_xyz}")
    too_big = [f"axis {i}: {s} > {p}" for i, (s, p) in enumerate(zip(shape_xyz, patch_size)) if s > p]
    if too_big:
        raise ValueError(
            f"Input {shape_xyz} exceeds model patch size {tuple(patch_size)} ({'; '.join(too_big)}). "
            "Crop/resample first; this is not handled silently."
        )


def scale_intensity(frame: torch.Tensor) -> torch.Tensor:
    """Min-max scale to [0, 1]; identical to monai ScaleIntensity defaults."""
    lo, hi = frame.min(), frame.max()
    if hi - lo == 0:
        return torch.zeros_like(frame)
    return (frame - lo) / (hi - lo)


def pad_end(frame: torch.Tensor, patch_size: tuple[int, ...]) -> torch.Tensor:
    """Zero-pad (x, y, z) at the end of each axis (monai SpatialPad(method='end'))."""
    pads: list[int] = []
    for s, p in zip(reversed(frame.shape), reversed(patch_size)):
        pads += [0, p - s]
    return torch.nn.functional.pad(frame, pads)


def segment_cine(
    model: torch.nn.Module,
    images: np.ndarray,
    view: str,
    patch_size: tuple[int, ...],
    device: torch.device,
    amp_dtype: torch.dtype,
    return_probabilities: bool = False,
) -> tuple[np.ndarray, dict] | tuple[np.ndarray, dict, np.ndarray]:
    """Segment every frame of a 4D cine.

    Args:
        images: (x, y, z, t) array.
        return_probabilities: also return the per-class probabilities, i.e. softmax over the
            class axis of the network logits (the activation the upstream training loss and
            evaluation use), computed in float32 and stored as float16, shape (class, x, y, z, t),
            background included. Labels are always argmax of the logits, as before.

    Returns:
        labels (x, y, z, t) uint8 and a timing/memory dict[, probabilities].
    """
    if images.ndim != 4:
        raise ValueError(f"Expected (x, y, z, t), got {images.shape}")
    nx, ny, nz, nt = images.shape
    check_input_shape((nx, ny, nz), patch_size)

    use_cuda = device.type == "cuda"
    if use_cuda:
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
    labels = np.zeros(images.shape, dtype=np.uint8)
    probs = None
    per_frame_s = []
    for t in range(nt):
        t0 = time.perf_counter()
        frame = torch.from_numpy(np.ascontiguousarray(images[..., t])).to(device=device, dtype=torch.float32)
        x = pad_end(scale_intensity(frame), patch_size)[None, None]  # (1, 1, x, y, z)
        with torch.no_grad(), torch.autocast("cuda", dtype=amp_dtype, enabled=use_cuda):
            logits = model({view: x})[view]  # (1, n_classes, x, y, z)
        pred = torch.argmax(logits, dim=1)[0, :nx, :ny, :nz]
        labels[..., t] = pred.to(torch.uint8).cpu().numpy()
        if return_probabilities:
            p = torch.softmax(logits.float(), dim=1)[0, :, :nx, :ny, :nz]
            if probs is None:
                probs = np.zeros((p.shape[0], nx, ny, nz, nt), dtype=np.float16)
            probs[..., t] = p.to(torch.float16).cpu().numpy()
        if use_cuda:
            torch.cuda.synchronize()
        per_frame_s.append(time.perf_counter() - t0)

    stats = {
        "n_frames": nt,
        "first_frame_s": per_frame_s[0],  # includes CUDA/cuDNN warm-up
        "mean_frame_s_excluding_first": float(np.mean(per_frame_s[1:])) if nt > 1 else None,
        "total_inference_s": float(np.sum(per_frame_s)),
    }
    if use_cuda:
        stats["peak_gpu_allocated_mib"] = torch.cuda.max_memory_allocated() / 2**20
        stats["peak_gpu_reserved_mib"] = torch.cuda.max_memory_reserved() / 2**20
    if return_probabilities:
        return labels, stats, probs
    return labels, stats
