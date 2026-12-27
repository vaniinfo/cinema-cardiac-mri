"""T34: targeted repeatability study, as prespecified in docs/repeatability_prespec_T34.md (committed before this ran).

Exactly the 13 public ACDC pilot checkpoint-patient pairs whose T10 baseline masks were not bit-identical to the 2026-12-25
predictions (read from the T10 run's baseline_reproduction.csv). Official two-pass inference repeated 5 times under the official
settings (primary) and under deterministic settings (secondary), each setting in its own process. Every repeat is compared with
repeat 1 and with both earlier masks. Inference only; no training; original labels only. Derived from
scripts/repeatability_pilot.py (T27), which is left unchanged.

  "$PY" -I scripts/repeatability_targeted.py                     # driver: both settings (subprocesses), then the summary
  "$PY" -I scripts/repeatability_targeted.py --summarise runs/<..._repeatability_targeted_T34>
"""

from __future__ import annotations

import os
import sys

if "--setting" in sys.argv and sys.argv[sys.argv.index("--setting") + 1].startswith("deterministic"):
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"          # must be set before the first cuBLAS call

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from datetime import datetime  # noqa: E402
from itertools import combinations  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

PRESPEC = ROOT / "docs/repeatability_prespec_T34.md"
T10_RUN = "runs/20261226_123933_geometry_pilot_T10"
PILOT_1225 = "runs/20261225_215941_public_benchmark_pilot"
N_PAIRS_EXPECTED = 13
MODEL_ORDER = ["acdc_sax_0", "acdc_sax_1", "acdc_sax_2", "mnms_sax_0", "mnms_sax_1", "mnms_sax_2",
               "mnms2_sax_0", "mnms2_sax_1", "mnms2_sax_2"]
STRUCT = ((3, "lv_cavity"), (2, "lv_myocardium"), (1, "rv_cavity"))
MEAS = ["lv_edv_model_grid_ml", "lv_esv_model_grid_ml", "lv_ef_model_grid", "rv_edv_model_grid_ml", "rv_esv_model_grid_ml",
        "rv_ef_model_grid", "lv_mass_model_grid_g"]
CODE = ("scripts/repeatability_targeted.py", "scripts/geometry_pilot.py", "src/cinepipe/segment.py", "src/cinepipe/preprocess.py",
        "src/cinepipe/benchmark_scoring.py", "src/cinepipe/input_verification.py", "docs/repeatability_prespec_T34.md")


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def target_pairs() -> list[tuple[str, str]]:
    """The prespecified pairs: every T10 baseline_reproduction row with voxels_differing > 0, in a fixed order."""
    b = pd.read_csv(ROOT / T10_RUN / "baseline_reproduction.csv")
    v = b[b.voxels_differing > 0]
    pairs = sorted(zip(v.model, v.case), key=lambda mc: (MODEL_ORDER.index(mc[0]), mc[1]))
    if len(pairs) != N_PAIRS_EXPECTED:
        raise SystemExit(f"stopping rule: {len(pairs)} pairs found, {N_PAIRS_EXPECTED} prespecified")
    return pairs


def models_and_cases(pairs):
    out = {}
    for m, c in pairs:
        out.setdefault(m, []).append(c)
    return out


def run_setting(out: Path, setting: str, repeats: int) -> None:
    import torch
    from geometry_pilot import PILOT_SRC, PILOT_ZIPS, two_pass

    from cinepipe.benchmark_scoring import load_case, score
    from cinepipe.checkpoint import load_model_config, load_segmentation_model
    from cinepipe.convert import write_4d
    from cinepipe.input_verification import prepare_inputs

    rec = {"setting": setting, "errors": [], "warnings": []}
    if setting.startswith("deterministic"):
        torch.use_deterministic_algorithms(True, warn_only=setting == "deterministic_warn_only")
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    rec["torch_settings"] = {"deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
                             "deterministic_warn_only": torch.is_deterministic_algorithms_warn_only_enabled(),
                             "cudnn_deterministic": torch.backends.cudnn.deterministic,
                             "cudnn_benchmark": torch.backends.cudnn.benchmark,
                             "CUBLAS_WORKSPACE_CONFIG": os.environ.get("CUBLAS_WORKSPACE_CONFIG")}
    pairs = target_pairs()
    by_model = models_and_cases(pairs)
    pids = sorted({c for _, c in pairs})
    rec["input_verification"] = prepare_inputs(pids, PILOT_ZIPS, PILOT_SRC)
    cases = {p: load_case(p, PILOT_SRC, None) for p in pids}
    device = torch.device("cuda")
    rec["gpu"] = {"device": torch.cuda.get_device_name(0), "torch": torch.__version__, "cuda": torch.version.cuda,
                  "cudnn": torch.backends.cudnn.version(), "driver_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES")}
    fn_rows, timing, ckpts = [], [], {}
    t_all = time.perf_counter()
    for name, model_cases in by_model.items():
        cfg = load_model_config(ROOT / f"configs/seg_{name}.yaml")
        loaded = load_segmentation_model(cfg)
        model = loaded.model.to(device)
        ckpts[name] = {**cfg["checkpoint"], "sha256_verified_at_load": loaded.weights_sha256}
        for rep in range(1, repeats + 1):
            for pid in model_cases:
                c = cases[pid]
                torch.cuda.synchronize()
                t0 = time.perf_counter()
                try:
                    with warnings.catch_warnings(record=True) as w:
                        warnings.simplefilter("always")
                        res = two_pass(model, cfg, c["native"], c["arr"], device)
                    rec["warnings"] += sorted({str(x.message)[:300] for x in w})
                except RuntimeError as e:
                    rec["errors"].append({"model": name, "case": pid, "repeat": rep, "error": str(e)[:500]})
                    (out / f"setting_{setting}.json").write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
                    raise
                torch.cuda.synchronize()
                dt = time.perf_counter() - t0
                if res is None:
                    rec["errors"].append({"model": name, "case": pid, "repeat": rep, "error": "no LV/myocardium in pass 1"})
                    continue
                lab_m, lab_n, g2 = res
                d = out / "predictions_model_space" / setting / name
                d.mkdir(parents=True, exist_ok=True)
                write_4d(lab_m, g2, d / f"{pid}_rep{rep}.nii.gz", 1.0)
                _, f, _ = score(name, c, lab_m, lab_n, g2, refsets=("original",))
                fn_rows += [{**r, "setting": setting, "repeat": rep, "centre_origin": list(g2.origin)} for r in f]
                timing.append({"setting": setting, "model": name, "case": pid, "repeat": rep, "inference_s": round(dt, 3)})
                print(f"[{setting}] {name} {pid} rep{rep} {dt:.1f}s", flush=True)
        del model
        torch.cuda.empty_cache()
    rec["warnings"] = sorted(set(rec["warnings"]))
    rec["checkpoints"] = ckpts
    rec["wall_s"] = round(time.perf_counter() - t_all, 1)
    pd.DataFrame(fn_rows).to_csv(out / f"function_metrics_{setting}.csv", index=False)
    pd.DataFrame(timing).to_csv(out / f"timing_{setting}.csv", index=False)
    (out / f"setting_{setting}.json").write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")


# ---------------- summary (no inference) ----------------

def _dice(a, b):
    s = a.sum() + b.sum()
    return 1.0 if s == 0 else 2.0 * np.logical_and(a, b).sum() / s


def summarise(out: Path) -> None:
    from geometry_pilot import PILOT_SRC

    from cinepipe.benchmark_scoring import load_case, read_prediction
    from cinepipe.convert import Grid
    from cinepipe.preprocess import labels_model_to_native
    import SimpleITK as sitk

    def grid_of(p):
        img = sitk.ReadImage(str(p))
        return Grid(tuple(img.GetOrigin()[:3]), tuple(img.GetSpacing()[:3]),
                    tuple(np.asarray(img.GetDirection()).reshape(4, 4)[:3, :3].flatten()), tuple(img.GetSize()[:3]))

    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    pairs, settings = [tuple(x) for x in man["pairs"]], man["settings_run"]
    pids = sorted({c for _, c in pairs})
    cases = {p: load_case(p, PILOT_SRC, None) for p in pids}
    fn = pd.concat([pd.read_csv(out / f"function_metrics_{s}.csv") for s in settings], ignore_index=True)
    pair_rows, rep_rows = [], []
    extra = {"T10_baseline": ROOT / man["compare_runs"]["T10_baseline"] / "predictions_model_space" / "baseline",
             "pilot_2026-12-25": ROOT / man["compare_runs"]["pilot_2026-12-25"] / "predictions_model_space"}
    earlier_rows = []
    old_masks = {}
    for lab_name, root in extra.items():
        for m, p in pairs:
            f_old = root / m / f"{p}.nii.gz"
            if f_old.exists():
                old_masks[(lab_name, m, p)] = (read_prediction(f_old)[0], grid_of(f_old))
    for s in settings:
        for m, p in pairs:
            files = sorted((out / "predictions_model_space" / s / m).glob(f"{p}_rep*.nii.gz"),
                           key=lambda x: int(x.stem.split("_rep")[1].split(".")[0]))
            if not files:
                continue
            c = cases[p]
            labs = [read_prediction(f)[0] for f in files]
            grids = [grid_of(f) for f in files]
            nat = [labels_model_to_native(lab, c["native"], g, False) for lab, g in zip(labs, grids)]
            ident = all(np.array_equal(labs[0], x) for x in labs[1:]) and all(g == grids[0] for g in grids[1:])
            row = {"setting": s, "model": m, "case": p, "repeats": len(files), "all_repeats_bit_identical": ident}
            for i in range(1, len(files)):
                same_grid = grids[i] == grids[0]
                dv = int((labs[i] != labs[0]).sum()) if same_grid else None
                ft = (labs[i] != labs[0]).reshape(-1, labs[0].shape[-1]).any(0) if same_grid else None
                r = {"setting": s, "model": m, "case": p, "repeat": i + 1, "vs": "repeat 1", "same_window": same_grid,
                     "centre_shift_mm": float(np.linalg.norm(np.subtract(grids[i].origin, grids[0].origin))),
                     "voxels_differing": dv, "frames_differing": int(ft.sum()) if same_grid else None,
                     "reference_frames_differing": int(sum(ft[c["ref"][t]["t"]] for t in ("ED", "ES"))) if same_grid else None}
                for t in ("ED", "ES"):
                    fr = c["ref"][t]["t"]
                    for v, nm in STRUCT:
                        r[f"dice_{nm}_{t}"] = _dice(nat[i][..., fr] == v, nat[0][..., fr] == v)
                rep_rows.append(r)
            for lab_name in extra:
                if (lab_name, m, p) not in old_masks:
                    continue
                old, g_old = old_masks[(lab_name, m, p)]
                same = [bool(g_old == g and np.array_equal(old, lab)) for lab, g in zip(labs, grids)]
                row[f"repeats_identical_to_{lab_name}"] = int(sum(same))
                row[f"rep1_identical_to_{lab_name}"] = same[0]
                for i, (lab, g) in enumerate(zip(labs, grids)):
                    ft = (lab != old).reshape(-1, lab.shape[-1]).any(0) if lab.shape == old.shape else None
                    earlier_rows.append({"setting": s, "model": m, "case": p, "repeat": i + 1, "vs": lab_name,
                                         "bit_identical": same[i], "same_window": g_old == g,
                                         "voxels_differing": int((lab != old).sum()) if ft is not None else None,
                                         "frames_differing": int(ft.sum()) if ft is not None else None,
                                         "reference_frames_differing": int(sum(ft[c["ref"][t]["t"]] for t in ("ED", "ES")))
                                         if ft is not None else None})
            if "repeats_identical_to_T10_baseline" in row and "repeats_identical_to_pilot_2026-12-25" in row:
                n = row["repeats"]
                row["repeats_reproduce"] = ("T10" if row["repeats_identical_to_T10_baseline"] == n else
                                            "2026-12-25" if row["repeats_identical_to_pilot_2026-12-25"] == n else
                                            "neither" if row["repeats_identical_to_T10_baseline"] + row["repeats_identical_to_pilot_2026-12-25"] == 0
                                            else "mixed")
            pair_rows.append(row)
    # between settings: deterministic repeat 1 vs official repeat 1
    between = []
    if "official" in settings and len(settings) > 1:
        other = [s for s in settings if s != "official"][-1]
        for m, p in pairs:
            a = out / "predictions_model_space" / "official" / m / f"{p}_rep1.nii.gz"
            b = out / "predictions_model_space" / other / m / f"{p}_rep1.nii.gz"
            if a.exists() and b.exists():
                la, lb = read_prediction(a)[0], read_prediction(b)[0]
                between.append({"model": m, "case": p, "settings": f"{other} rep1 vs official rep1",
                                "same_window": grid_of(a) == grid_of(b),
                                "voxels_differing": int((la != lb).sum()) if la.shape == lb.shape else None})
    # measurement variation across repeats
    mv = fn.groupby(["setting", "model", "family", "case"])[MEAS].agg(["std", "min", "max"])
    mv.columns = [f"{a}_{b}" for a, b in mv.columns]
    mv = mv.reset_index()
    for c in MEAS:
        mv[f"{c}_range"] = mv[f"{c}_max"] - mv[f"{c}_min"]
    pairs_df = pd.DataFrame(pair_rows)
    reps = pd.DataFrame(rep_rows)
    tim = pd.concat([pd.read_csv(out / f"timing_{s}.csv") for s in settings], ignore_index=True)
    summ = []
    for s in settings:
        ps, rs, ms, ts = (pairs_df[pairs_df.setting == s], reps[reps.setting == s], mv[mv.setting == s],
                          tim[tim.setting == s])
        dcols = [c for c in rs.columns if c.startswith("dice_")]
        row = {"setting": s, "pairs": len(ps), "pairs_all_repeats_bit_identical": int(ps.all_repeats_bit_identical.sum()),
               "repeat_comparisons": len(rs), "comparisons_identical": int((rs.voxels_differing == 0).sum()),
               "comparisons_window_moved": int((~rs.same_window).sum()), "max_centre_shift_mm": rs.centre_shift_mm.max(),
               "comparisons_reference_frames_differing": int((rs.reference_frames_differing > 0).sum()),
               "max_voxels_differing": rs.voxels_differing.max(), "min_dice_at_reference_frames": rs[dcols].min().min(),
               "inferences": len(ts), "median_inference_s": ts.inference_s.median(), "total_inference_s": ts.inference_s.sum()}
        for c in MEAS:
            row[f"max_range_{c}"] = ms[f"{c}_range"].max()
        for lab_name in extra:
            k = f"repeats_identical_to_{lab_name}"
            row[f"pairs_all_repeats_identical_to_{lab_name}"] = int((ps[k] == ps.repeats).sum()) if k in ps else None
            row[f"repeats_identical_to_{lab_name}"] = int(ps[k].sum()) if k in ps else None
        if "repeats_reproduce" in ps:
            for v in ("T10", "2026-12-25", "neither", "mixed"):
                row[f"pairs_reproducing_{v}"] = int((ps.repeats_reproduce == v).sum())
        summ.append(row)
    er = pd.DataFrame(earlier_rows)
    by_ckpt = pairs_df.groupby(["setting", "model"]).agg(pairs=("case", "size"),
                                                         all_repeats_identical=("all_repeats_bit_identical", "sum"))
    res = {"t34_summary": pd.DataFrame(summ), "t34_by_checkpoint": by_ckpt.reset_index(),
           "LOCAL_t34_between_settings": pd.DataFrame(between), "LOCAL_t34_pairs": pairs_df,
           "LOCAL_t34_repeat_comparisons": reps, "LOCAL_t34_vs_earlier_runs": er, "LOCAL_t34_measurement_variation": mv}
    for k, df in res.items():
        df.round(5).to_csv(out / f"{k}.csv", index=False)
    print("summary written:", out.relative_to(ROOT).as_posix())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--setting", choices=["official", "deterministic", "deterministic_warn_only"])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--summarise", type=Path)
    a = ap.parse_args()
    if a.summarise:
        summarise(a.summarise.resolve())
        return
    if a.setting:
        run_setting(a.out.resolve(), a.setting, a.repeats)
        return
    # driver
    from cinepipe import DISCLAIMER
    pairs = target_pairs()
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_repeatability_targeted_T34"
    out.mkdir(parents=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    prespec_commit = subprocess.run(["git", "log", "-1", "--format=%H %cI", "--", str(PRESPEC.relative_to(ROOT))], cwd=ROOT,
                                    capture_output=True, text=True).stdout.strip()
    man = {"disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T34",
           "command": "python scripts/repeatability_targeted.py", "training": "none (inference only)",
           "pairs": [list(p) for p in pairs], "cases": sorted({c for _, c in pairs}),
           "selection_rule": f"every row of {T10_RUN}/baseline_reproduction.csv with voxels_differing > 0",
           "selection_bias": "pairs chosen because they differed once; not representative of all pairs",
           "checkpoints": list(models_and_cases(pairs)),
           "repeats": a.repeats, "prespecification": {"file": PRESPEC.relative_to(ROOT).as_posix(), "sha256": sha(PRESPEC),
                                                      "last_commit": prespec_commit}, "git_head_at_start": head,
           "compare_runs": {"T10_baseline": T10_RUN, "pilot_2026-12-25": PILOT_1225},
           "host": {"python": platform.python_version(), "os": platform.platform()}, "settings_run": [], "runs": {}}
    py = sys.executable
    for s in ("official", "deterministic"):
        t0 = time.perf_counter()
        p = subprocess.run([py, "-I", str(Path(__file__)), "--setting", s, "--out", str(out), "--repeats", str(a.repeats)],
                           cwd=ROOT, capture_output=True, text=True)
        (out / f"stdout_{s}.log").write_text(p.stdout + "\n--- stderr ---\n" + p.stderr, encoding="utf-8")
        man["runs"][s] = {"returncode": p.returncode, "wall_s": round(time.perf_counter() - t0, 1)}
        if p.returncode == 0:
            man["settings_run"].append(s)
        elif s == "deterministic":
            info = json.loads((out / "setting_deterministic.json").read_text(encoding="utf-8")) if (out / "setting_deterministic.json").exists() else {}
            man["runs"][s]["errors"] = info.get("errors")
            if info.get("errors"):   # prespecified fallback: warn-only, labelled
                s2 = "deterministic_warn_only"
                t0 = time.perf_counter()
                p2 = subprocess.run([py, "-I", str(Path(__file__)), "--setting", s2, "--out", str(out), "--repeats", str(a.repeats)],
                                    cwd=ROOT, capture_output=True, text=True)
                (out / f"stdout_{s2}.log").write_text(p2.stdout + "\n--- stderr ---\n" + p2.stderr, encoding="utf-8")
                man["runs"][s2] = {"returncode": p2.returncode, "wall_s": round(time.perf_counter() - t0, 1)}
                if p2.returncode == 0:
                    man["settings_run"].append(s2)
        else:
            man["stopped"] = f"official setting failed (return code {p.returncode}); see stdout_official.log"
            break
    man["code_sha256"] = {c: sha(ROOT / c) for c in CODE}
    (out / "manifest.json").write_text(json.dumps(man, indent=1, default=str), encoding="utf-8")
    if man["settings_run"]:
        summarise(out)
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
