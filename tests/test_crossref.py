"""Cross-reference geometry (a short-axis slice drawn on a long-axis view) on known synthetic geometry."""

import numpy as np

from cinepipe.convert import Grid
from cinepipe.crossref import intersection_line, profile_offset, stack_index_on_plane

# short-axis-like stack: axis aligned, 1 x 1 x 10 mm
STACK = Grid(origin=(0.0, 0.0, 0.0), spacing=(1.0, 1.0, 10.0), direction=(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0), size=(100, 100, 8))
# long-axis-like plane at y = 50 mm: image x runs along stack x, image y runs along stack z (columns of the matrix are the axes)
PLANE = Grid(origin=(0.0, 50.0, 0.0), spacing=(1.0, 1.0, 8.0), direction=(1.0, 0.0, 0.0, 0.0, 0.0, -1.0, 0.0, 1.0, 0.0), size=(100, 80, 1))

BLOBS = [((30.0, 50.0, 30.0), 6.0, 1.0), ((52.0, 47.0, 31.0), 4.0, 0.7), ((70.0, 52.0, 28.0), 8.0, 0.5), ((45.0, 50.0, 42.0), 5.0, 0.9)]


def scene(p: np.ndarray) -> np.ndarray:
    return sum(w * np.exp(-((p - np.array(c)) ** 2).sum(axis=-1) / (2 * s**2)) for c, s, w in BLOBS)


def render(grid: Grid, z: float, shift=(0.0, 0.0, 0.0)) -> np.ndarray:
    ii, jj = np.meshgrid(np.arange(grid.size[0]), np.arange(grid.size[1]), indexing="ij")
    phys = grid.index_to_physical(np.stack([ii, jj, np.full_like(ii, z, dtype=float)], axis=-1).reshape(-1, 3).astype(float))
    return scene(phys - np.array(shift)).reshape(ii.shape)


def test_stack_index_on_plane_matches_known_geometry():
    idx = stack_index_on_plane(PLANE, STACK)
    assert idx.shape == (100, 80, 3)
    assert np.allclose(idx[17, 30], [17.0, 50.0, 3.0])  # plane pixel (17, 30) is at x=17, y=50, z=30 mm -> stack slice 3
    assert np.allclose(idx[:, :, 1], 50.0)
    assert np.allclose(idx[:, 45, 2], 4.5)  # midway between stack slices 4 and 5: the edge of both 10 mm bands


def test_intersection_line_lies_in_both_planes():
    ln = intersection_line(STACK, 3.0, PLANE, 0.0, near=np.array([40.0, 0.0, 0.0]))
    assert np.isclose(abs(ln["along"] @ np.array([1.0, 0.0, 0.0])), 1.0)
    assert np.allclose(ln["point"], [40.0, 50.0, 30.0])
    assert np.isclose(ln["angle_between_planes_deg"], 90.0)
    for d in (ln["perp_in_a"], ln["perp_in_b"]):
        assert np.isclose(d @ ln["along"], 0.0)


def test_profile_offset_is_zero_when_images_agree():
    r = profile_offset(render(STACK, 3.0), STACK, 3.0, render(PLANE, 0.0), PLANE, 0.0, near=np.array([50.0, 50.0, 30.0]), half_mm=40.0)
    assert r["ncc_no_shift"] > 0.999
    assert r["best_shift_along_line_mm"] == 0.0 and r["best_shift_across_line_mm"] == 0.0


def test_profile_offset_recovers_a_known_displacement():
    moved = render(PLANE, 0.0, shift=(3.0, 0.0, 4.0))  # the anatomy sits 3 mm along the line and 4 mm across it in the second image
    r = profile_offset(render(STACK, 3.0), STACK, 3.0, moved, PLANE, 0.0, near=np.array([50.0, 50.0, 30.0]), half_mm=40.0)
    assert abs(abs(r["best_shift_along_line_mm"]) - 3.0) <= 1.0
    assert abs(abs(r["best_shift_across_line_mm"]) - 4.0) <= 1.0
    assert r["ncc_best"] > r["ncc_no_shift"]
    assert not r["best_at_search_edge"]
