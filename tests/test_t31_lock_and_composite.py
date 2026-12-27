"""T31: lock covers every result-affecting analysis module; composite flag in the standard summaries. Synthetic data only;
synthetic locks only (the real configs/public_benchmark_lock.json is never created here)."""

import importlib.metadata
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from cinepipe.benchmark_lock import ENTRY_POINTS, current_record, dependency_closure, verify_lock

ROOT = Path(__file__).resolve().parents[1]


def test_real_closure_contains_modules_the_old_lists_missed():
    c = set(dependency_closure(ROOT))
    for rel in ("src/cinepipe/benchmark_relations.py", "src/cinepipe/series_analysis.py", "src/cinepipe/__init__.py",
                "scripts/rescore_benchmark.py", "scripts/summarise_benchmark.py", "src/cinepipe/benchmark_lock.py"):
        assert rel in c, rel
    assert not (ROOT / "configs" / "public_benchmark_lock.json").exists()


def _root(tmp_path):
    root = tmp_path / "repo"
    files = {
        "scripts/public_benchmark.py": "from cinepipe.helper import f\n",
        "scripts/rescore_benchmark.py": "import importlib.util\nP = 'summarise_benchmark.py'\n",
        "scripts/summarise_benchmark.py": "from cinepipe import DISCLAIMER\nfrom cinepipe.helper import f\n",
        "src/cinepipe/__init__.py": "DISCLAIMER = 'x'\n",
        "src/cinepipe/helper.py": "from cinepipe.deep import g\nf = g\n",
        "src/cinepipe/deep.py": "g = 1\n",
        "src/cinepipe/unused.py": "h = 2\n",
        "docs/protocol_public_benchmark.md": "protocol\n",
        "docs/statistical_analysis_plan.md": "plan\n",   # T54: hashed by the lock (schema 4)
        # T46: pins are now compared with the running environment, so the fixture pins the installed pytest version
        "configs/constraints.txt": f"pytest=={importlib.metadata.version('pytest')}\n",
        "configs/seg_acdc_sax_0.yaml": "checkpoint:\n  revision: abc\n  sha256: h\n",
    }
    from cinepipe.benchmark_lock import PREPROCESSING_FILES, SCORING_FILES
    for rel in (*SCORING_FILES, *PREPROCESSING_FILES):
        files.setdefault(rel, f"# {rel}\n")
    for rel, txt in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(txt)
    zips = root / "zips"
    zips.mkdir()
    (zips / "patient201.zip").write_bytes(b"z")
    return root, zips


def _cur(root, zips):
    return current_record(root, ["patient201"], ["patient101"], zips, ["acdc_sax_0"])


def test_closure_follows_imports_and_file_loaded_scripts(tmp_path):
    root, _ = _root(tmp_path)
    c = dependency_closure(root)
    assert "src/cinepipe/deep.py" in c and "src/cinepipe/helper.py" in c and "src/cinepipe/__init__.py" in c
    assert "src/cinepipe/unused.py" not in c
    assert set(ENTRY_POINTS) <= set(c)


@pytest.mark.parametrize("rel,expect", [
    ("src/cinepipe/deep.py", "analysis_code_sha256.src/cinepipe/deep.py: changed"),
    ("configs/constraints.txt", "environment_sha256.configs/constraints.txt: changed"),
])
def test_drift_in_indirect_analysis_code_or_environment_refuses(tmp_path, rel, expect):
    root, zips = _root(tmp_path)
    lock = {**_cur(root, zips), "approved_by_user": "synthetic"}
    assert verify_lock(lock, _cur(root, zips)) == []
    (root / rel).write_text("changed\n")
    assert expect in verify_lock(lock, _cur(root, zips))


def test_new_analysis_dependency_refuses(tmp_path):
    root, zips = _root(tmp_path)
    lock = {**_cur(root, zips), "approved_by_user": "synthetic"}
    (root / "src/cinepipe/helper.py").write_text("from cinepipe.deep import g\nfrom cinepipe.unused import h\nf = g\n")
    probs = verify_lock(lock, _cur(root, zips))
    assert "analysis_code_sha256.src/cinepipe/unused.py: not in lock" in probs
    assert "analysis_code_sha256.src/cinepipe/helper.py: changed" in probs


def test_schema2_lock_without_closure_refused(tmp_path):
    root, zips = _root(tmp_path)
    cur = _cur(root, zips)
    old = {k: v for k, v in cur.items() if k not in ("analysis_code_sha256", "environment_sha256")}
    probs = verify_lock({**old, "lock_schema": 2, "approved_by_user": "synthetic"}, cur)
    assert any("schema" in p for p in probs) and "lock missing field: analysis_code_sha256" in probs


# ---------- composite flag inside the standard summaries (end to end, synthetic) ----------

FAMS = {"acdc": "ACDC", "mnms": "M&Ms", "mnms2": "M&Ms-2"}
# per patient: seed -> (LV EF error in points, LV minimum basal slice Dice) ; None = seed missing for every family
DESIGN = {
    "p_split": {0: (2.0, 0.9), 1: (9.0, 0.5), 2: (1.0, 0.5)},   # EF ok in 0,2; poor in 1,2 -> separate +, joint - (1 of 3)
    "p_joint": {0: (1.0, 0.5), 1: (2.0, 0.6), 2: (9.0, 0.9)},   # same-checkpoint in 0,1 -> both +
    "p_missing": {0: (1.0, 0.5), 1: (1.0, 0.9), 2: None},       # one observed vote each way -> indeterminate (both rules)
}


def _tables():
    fn_rows, seg_rows = [], []
    for case, seeds in DESIGN.items():
        for pre, fam in FAMS.items():
            for s, v in seeds.items():
                if v is None:
                    continue
                efe, bdice = v
                m = f"{pre}_sax_{s}"
                base = {"model": m, "family": fam, "seed": s, "case": case, "group": "SYN", "slice_spacing_mm": 10.0,
                        "reference": "original"}
                r = dict(base)
                for ven in ("lv", "rv"):
                    edv_ref, esv_ref = 150.0, 75.0
                    ef_ref = 100 * (edv_ref - esv_ref) / edv_ref
                    ef_p = ef_ref + (efe if ven == "lv" else 0.0)
                    edv_p = edv_ref
                    esv_p = edv_p * (1 - ef_p / 100)
                    r.update({f"{ven}_edv_model_grid_ml": edv_p, f"{ven}_esv_model_grid_ml": esv_p, f"{ven}_ef_model_grid": ef_p,
                              f"{ven}_edv_native_ml": edv_p, f"{ven}_esv_native_ml": esv_p, f"{ven}_ef_native": ef_p,
                              f"{ven}_edv_ref_ml": edv_ref, f"{ven}_esv_ref_ml": esv_ref, f"{ven}_ef_ref": ef_ref})
                r.update({"myo_vol_ed_model_grid_ml": 100.0, "myo_vol_ed_ref_ml": 100.0, "lv_mass_model_grid_g": 105.0,
                          "lv_mass_ref_g": 105.0})
                fn_rows.append(r)
                for ph in ("ED", "ES"):
                    for st in ("lv_cavity", "lv_myocardium", "rv_cavity"):
                        seg_rows.append({**base, "phase": ph, "structure": st, "dice": 0.92, "assd_mm": 1.0, "hd95_mm": 3.0,
                                         "basal_min_slice_dice": bdice if st == "lv_cavity" else 0.95,
                                         "empty_prediction": False})
    return pd.DataFrame(seg_rows), pd.DataFrame(fn_rows)


def _summarise_module():
    spec = importlib.util.spec_from_file_location("summarise_benchmark", ROOT / "scripts" / "summarise_benchmark.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_standard_summary_writes_joint_primary_and_separate_sensitivity(tmp_path):
    seg, fn = _tables()
    models = [f"{p}_sax_{s}" for p in FAMS for s in (0, 1, 2)]
    res = _summarise_module().summarise(seg, fn, None, None, list(DESIGN), models, tmp_path / "summary")
    assert (tmp_path / "summary" / "composite_flag_counts.csv").exists()
    assert (tmp_path / "summary" / "LOCAL_composite_flag_votes.csv").exists()
    v = res["LOCAL_composite_flag_votes"]
    lv = v[(v.ventricle == "LV") & (v.poor_local_threshold == 0.7)].set_index(["family", "case"])
    for fam in FAMS.values():
        assert (lv.loc[(fam, "p_split"), "joint"], lv.loc[(fam, "p_split"), "separate"]) == ("negative", "positive")
        assert (lv.loc[(fam, "p_joint"), "joint"], lv.loc[(fam, "p_joint"), "separate"]) == ("positive", "positive")
        assert (lv.loc[(fam, "p_missing"), "joint"], lv.loc[(fam, "p_missing"), "separate"]) == ("indeterminate", "indeterminate")
    c = res["composite_flag_counts"]
    row = c[(c.family == "ACDC") & (c.ventricle == "LV") & (c.poor_local_threshold == 0.7)].iloc[0]
    assert row.n_patients == 3 and row.joint_positive == 1 and row.separate_positive == 2
    assert row.joint_neg__separate_pos == 1 and row.discrepant_patients == 1 and row.patients_with_missing_seed == 1
    # the whole expected grid is present: 3 families x 2 ventricles x 3 thresholds x 3 patients
    assert len(v) == 3 * 2 * 3 * 3
    # missing seeds are visible in the pair accounting, never silently dropped
    pa = res["pair_accounting"]
    assert (pa.status == "missing").sum() == 3


def test_summary_refuses_to_overwrite(tmp_path):
    seg, fn = _tables()
    models = [f"{p}_sax_{s}" for p in FAMS for s in (0, 1, 2)]
    mod = _summarise_module()
    mod.summarise(seg, fn, None, None, list(DESIGN), models, tmp_path / "s")
    with pytest.raises(FileExistsError):
        mod.summarise(seg, fn, None, None, list(DESIGN), models, tmp_path / "s")
