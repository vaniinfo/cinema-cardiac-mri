"""T32: end-slice tracing through the official preprocessing. Synthetic only."""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from cinepipe.slice_trace import geometric_class, summarise_plane, observed_class, trace_case


def test_geometric_classes():
    assert geometric_class(3.0, 10) == "between_native_centres"
    assert geometric_class(9.25, 10) == "between_last_centre_and_slab_edge"
    assert geometric_class(9.5, 10) == "on_slab_edge" and geometric_class(-0.5, 10) == "on_slab_edge"
    assert geometric_class(9.75, 10) == "outside_slab"


def test_mixed_plane_label_requires_only_zero_and_end_copy():
    v = np.full((4, 4), 100 + 10 * 9, np.float32)
    v[:2] = 0
    cls = observed_class(v, 10)
    assert summarise_plane(cls, "on_slab_edge") == "mixed_zero_and_end_copy"
    v[0, 0] = 135.0  # an interpolated voxel makes it a plain mixed plane
    assert summarise_plane(observed_class(v, 10), "on_slab_edge") == "mixed"


@pytest.mark.parametrize("n,dz,last,nothing,from_zero,from_copy", [
    (15, 5.0, "zero_filled", 0, 1, 0),        # rounds up: edge slice blank; last native slice restored FROM it
    (17, 5.0, "interpolated", 1, 0, 0),       # rounds down: last native slice receives nothing
    (11, 8.0, "copy_of_end_slice", 0, 0, 1),  # +2 mm: edge copy
    (13, 8.0, "interpolated", 1, 0, 0),       # -4 mm: last native slice lost
    (10, 10.0, "exact_native_slice", 0, 0, 0),
])
def test_identity_traces(n, dz, last, nothing, from_zero, from_copy):
    c, sl, nr = trace_case(n, dz)
    assert c["last_model_slice_observed"] == last
    assert c["native_slices_receiving_nothing"] == nothing
    assert c["native_slices_restored_from_zero_filled"] == from_zero
    assert c["native_slices_restored_from_end_copy"] == from_copy
    assert c["geometry_vs_observed_mismatch"] == 0
    assert all(r["n_distinct_sources"] <= 1 for r in nr)   # full planes restore from one model slice


def test_terminal_marker_weight_8mm():
    # last native centre at 8*(n-1) mm; last model centre 1 mm + 10*(nz-1) mm from the first native centre
    for n, w in ((8, 0.375), (9, 0.625), (10, 0.875), (11, 1.0)):
        assert trace_case(n, 8.0)[0]["max_terminal_marker_weight_any_slice"] == pytest.approx(w, abs=1e-5)


def test_17_slices_last_native_content_never_reaches_model():
    c, _, nr = trace_case(17, 5.0)
    assert c["max_terminal_marker_weight_any_slice"] == 0.0
    assert nr[-1]["receives_nothing"]


def test_oblique_tracing_is_consistent_with_geometry():
    m = Rotation.random(random_state=7).as_matrix()
    c, sl, _ = trace_case(11, 8.0, tuple(m.flatten()), (12.3, -40.0, 7.7), (5.0, -3.0))
    assert c["geometry_vs_observed_mismatch"] == 0 and c["last_model_slice_observed"] == "copy_of_end_slice"
