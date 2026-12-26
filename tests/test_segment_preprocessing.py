"""Tests for the model-side preprocessing used at inference (no GPU or weights needed)."""

import numpy as np
import pytest
import torch

from cinepipe.segment import check_input_shape, pad_end, scale_intensity, segment_cine

PATCH = (192, 192, 16)


def test_scale_intensity_matches_monai():
    from monai.transforms import ScaleIntensity

    x = torch.rand(20, 30, 5) * 300 - 20
    assert torch.allclose(scale_intensity(x), ScaleIntensity()(x[None])[0], atol=1e-6)


def test_scale_intensity_constant_frame_is_zero():
    assert scale_intensity(torch.full((4, 4, 2), 7.0)).abs().sum() == 0


def test_pad_end_matches_monai_and_keeps_origin():
    from monai.transforms import SpatialPad

    x = torch.rand(180, 192, 9)
    padded = pad_end(x, PATCH)
    assert padded.shape == PATCH
    assert torch.equal(padded, SpatialPad(spatial_size=PATCH, method="end")(x[None])[0])
    # original voxels stay at the same indices -> masks crop back without any shift
    assert torch.equal(padded[:180, :192, :9], x)
    assert padded[180:].abs().sum() == 0 and padded[..., 9:].abs().sum() == 0


def test_oversized_input_is_rejected_not_cropped():
    with pytest.raises(ValueError, match="exceeds model patch size"):
        check_input_shape((192, 192, 17), PATCH)
    with pytest.raises(ValueError, match="exceeds model patch size"):
        check_input_shape((256, 192, 10), PATCH)


class _ThresholdModel(torch.nn.Module):
    """Fake model: label 3 where the scaled input is > 0.5, else background."""

    def forward(self, batch):
        x = batch["sax"]
        logits = torch.zeros(x.shape[0], 4, *x.shape[2:])
        logits[:, 3] = (x[:, 0] > 0.5).float() * 2 - 1
        return {"sax": logits}


def test_segment_cine_alignment_and_all_phases():
    """Masks come back on the input grid, one per phase, with no spatial shift."""
    images = np.zeros((100, 120, 7, 6), dtype=np.float32)
    for t in range(6):
        images[10 + t : 20 + t, 30:50, 2:4, t] = 100.0  # block that moves with phase
    labels, stats = segment_cine(_ThresholdModel(), images, "sax", PATCH, torch.device("cpu"), torch.float32)
    assert labels.shape == images.shape and labels.dtype == np.uint8
    assert stats["n_frames"] == 6
    assert np.array_equal(labels == 3, images > 50)
