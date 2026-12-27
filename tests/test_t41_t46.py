"""T41-T46: native-grid repeat comparison helpers, shift-only scores, phase regimes, held-out folds, optional lock checks and
runtime-vs-pin checks. Synthetic data and synthetic locks only (the real configs/public_benchmark_lock.json is never created)."""

import importlib.metadata
import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

from cinepipe.benchmark_lock import (
    OPTIONAL_ANALYSES, current_record, dependency_closure, optional_analysis_allowed, optional_record, parse_pins,
    runtime_mismatches, runtime_record, verify_lock, verify_optional,
)
from cinepipe.qc_scores import (
    cyclic_distance, ef_at_frames, heldout_folds, max_abs_change, mean_of_two, pairwise_mask_disagreement, shift_spread,
)

ROOT = Path(__file__).resolve().parents[1]


def _load_t41():
    spec = importlib.util.spec_from_file_location("t34_native_comparison", ROOT / "scripts/t34_native_comparison.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------- T41 ----------

def test_t41_dice_of_two_empty_masks_is_missing_not_one_or_zero():
    t41 = _load_t41()
    e = np.zeros((3, 3), bool)
    assert math.isnan(t41.dice_or_nan(e, e))
    assert t41.dice_or_nan(e, ~e) == 0.0


def test_t41_compare_pair_counts_reference_frame_differences():
    t41 = _load_t41()
    a = np.zeros((4, 4, 2, 5), np.uint8)
    a[1:3, 1:3, :, :] = 3
    b = a.copy()
    b[1, 1, 0, 2] = 0          # differs only in frame 2
    r = t41.compare_pair(a, b, {"ED": 0, "ES": 2})
    assert r["native_voxels_differing_ED"] == 0 and r["native_voxels_differing_ES"] == 1
    assert r["native_frames_differing"] == 1
    assert math.isnan(r["dice_rv_cavity_ED"])          # no RV in either: undefined, not 1
    assert r["dice_lv_cavity_ED"] == 1.0


def test_t41_summary_keeps_moved_window_model_grid_values_missing():
    import pandas as pd
    t41 = _load_t41()
    base = {"setting": "official", "model": "m", "case": "c", "native_voxels_differing_all_frames": 5,
            "native_frames_differing": 1, "native_voxels_differing_ED": 0, "native_voxels_differing_ES": 0,
            "dice_lv_cavity_ED": 1.0, "centre_shift_mm": 0.0, "model_grid_voxels_differing": 5}
    moved = {**base, "stratum": "window_moved", "native_voxels_differing_ED": 3, "model_grid_voxels_differing": np.nan,
             "centre_shift_mm": 0.002, "dice_lv_cavity_ED": 0.99}
    s = t41.summarise_comparisons(pd.DataFrame([{**base, "stratum": "window_unchanged"}, moved]))
    m = s[s.stratum == "window_moved"].iloc[0]
    assert m.comparisons_differing_at_ED_or_ES == 1 and m.comparisons_model_grid_undefined == 1


# ---------- T42 ----------

def test_t42_shift_spread_values():
    r = shift_spread([50.0, 52.0, 51.0, 55.0])
    assert r["Q1_shift_range_ef"] == 5.0
    assert r["Q2_shift_sd_ef"] == pytest.approx(np.std([50, 52, 51, 55], ddof=1))
    pairs = [2, 1, 5, 1, 3, 4]
    assert r["Q3_shift_mpd_ef"] == pytest.approx(np.mean(pairs))


@pytest.mark.parametrize("vals", [[50.0, 52.0, None, 55.0], [50.0, 52.0, 51.0], [50.0, float("nan"), 51.0, 1.0]])
def test_t42_missing_shift_gives_missing_score(vals):
    assert all(v is None for v in shift_spread(vals).values())


def test_t42_mask_disagreement_common_grid_and_undefined():
    a = np.zeros((4, 4, 1, 2), np.uint8)
    a[:2, :2] = 3
    b = a.copy()
    assert pairwise_mask_disagreement([a, a, a, a], 3) == 0.0
    b[:2, :2] = 0
    b[2:, 2:] = 3
    assert pairwise_mask_disagreement([a, a, b, b], 3) == pytest.approx(4 / 6)   # 4 of 6 pairs disjoint
    assert pairwise_mask_disagreement([a, a, a, a], 1) is None                    # label absent everywhere: undefined
    assert pairwise_mask_disagreement([a, a, a, None], 3) is None


def test_t42_scores_do_not_take_the_baseline():
    import inspect
    from cinepipe import qc_scores
    assert "base" not in inspect.signature(qc_scores.shift_spread).parameters
    assert "base" not in inspect.signature(qc_scores.pairwise_mask_disagreement).parameters


# ---------- T43 ----------

def test_t43_fixed_frames_and_cyclic_distance():
    lv = np.array([100.0, 80, 50, 60, 90])
    rv = np.array([90.0, 70, 45, 50, 85])
    r = ef_at_frames(lv, rv, 0, 2)
    assert r["lv_ef"] == pytest.approx(50.0) and r["rv_ef"] == pytest.approx(50.0)
    assert ef_at_frames(lv, rv, None, 2)["lv_ef"] is None
    assert cyclic_distance(0, 29, 30) == 1 and cyclic_distance(3, 3, 30) == 0 and cyclic_distance(None, 1, 30) is None
    assert max_abs_change([1.0, 2.0, 3.0, 0.5], 1.0) == 2.0
    assert max_abs_change([1.0, 2.0, 3.0], 1.0) is None and max_abs_change([1.0] * 4, None) is None


# ---------- T44 ----------

def test_t44_folds_never_use_the_heldout_seed():
    folds = heldout_folds()
    assert [k for k, _ in folds] == [0, 1, 2]
    for k, used in folds:
        assert k not in used and len(used) == 2
    assert mean_of_two(1.0, 3.0) == 2.0 and mean_of_two(1.0, None) is None and mean_of_two(float("nan"), 1.0) is None


# ---------- T46 ----------

def test_t46_parse_pins_and_runtime_mismatch():
    pins = parse_pins("# c\ntorch==2.11.0+cu128\nimageio-ffmpeg   # unpinned\nhuggingface_hub==1.8.0 ; python_version>'3'\n")
    assert pins == {"torch": "2.11.0+cu128", "huggingface-hub": "1.8.0"}
    assert runtime_mismatches(pins, {"torch": "2.11.0+cu128", "huggingface-hub": "1.8.0"}) == []
    mm = runtime_mismatches(pins, {"torch": "2.12.0", "huggingface-hub": None})
    assert len(mm) == 2 and "torch: pinned 2.11.0+cu128, installed 2.12.0" in mm


def test_t46_runtime_drift_refuses_synthetic_lock(tmp_path):
    root = tmp_path
    (root / "configs").mkdir()
    (root / "configs/constraints.txt").write_text("pytest==0.0.1\n")
    assert runtime_record(root) == [f"pytest: pinned 0.0.1, installed {importlib.metadata.version('pytest')}"]
    (root / "configs/constraints.txt").write_text(f"pytest=={importlib.metadata.version('pytest')}\n")
    assert runtime_record(root) == []


def _opt_root(tmp_path):
    root = tmp_path / "repo"
    files = {"docs/instability_measures_spec_T36.md": "spec36\n", "docs/qc_scores_spec_T42_T45.md": "spec42\n",
             "scripts/instability_measures.py": "from cinepipe.instability import x\n",
             "scripts/instability_vs_error.py": "import instability_measures\n",
             "scripts/qc_scores.py": "from cinepipe.qc_scores import y\nimport instability_vs_error\n",
             "src/cinepipe/__init__.py": "", "src/cinepipe/instability.py": "x = 1\n", "src/cinepipe/qc_scores.py": "y = 2\n"}
    for rel, txt in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(txt)
    return root


def test_t46_optional_analysis_disabled_by_default_and_never_allowed(tmp_path):
    root = _opt_root(tmp_path)
    assert optional_analysis_allowed({}, root, "instability") is False
    assert optional_analysis_allowed({"optional_analyses": {"instability": {"enabled": False}}}, root, "instability") is False
    assert verify_optional({"optional_analyses": {"instability": {"enabled": False}}}, root) == []


def test_t46_optional_analysis_enabled_checks_spec_and_code_drift(tmp_path):
    root = _opt_root(tmp_path)
    rec = optional_record(root, "instability")
    assert set(rec["code_sha256"]) >= {"scripts/qc_scores.py", "scripts/instability_measures.py",
                                        "src/cinepipe/instability.py", "src/cinepipe/qc_scores.py"}
    lock = {"optional_analyses": {"instability": rec}}
    assert optional_analysis_allowed(lock, root, "instability") is True
    (root / "docs/qc_scores_spec_T42_T45.md").write_text("edited\n")
    probs = verify_optional(lock, root)
    assert "optional_analyses.instability.spec_sha256.docs/qc_scores_spec_T42_T45.md: changed" in probs
    assert optional_analysis_allowed(lock, root, "instability") is False
    (root / "docs/qc_scores_spec_T42_T45.md").write_text("spec42\n")
    (root / "src/cinepipe/instability.py").write_text("x = 2\n")
    assert "optional_analyses.instability.code_sha256.src/cinepipe/instability.py: changed" in verify_optional(lock, root)


def test_t46_unknown_optional_analysis_refuses(tmp_path):
    assert verify_optional({"optional_analyses": {"other": {"enabled": True}}}, tmp_path) == \
        ["optional_analyses.other: unknown analysis"]


def test_t46_real_optional_definitions_resolve_and_no_real_lock():
    for name in OPTIONAL_ANALYSES:
        rec = optional_record(ROOT, name)
        assert rec["spec_sha256"] and "scripts/qc_scores.py" in rec["code_sha256"]
    assert "scripts/instability_measures.py" in dependency_closure(ROOT, ("scripts/qc_scores.py",))
    assert not (ROOT / "configs" / "public_benchmark_lock.json").exists()
