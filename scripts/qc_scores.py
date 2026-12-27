"""T42-T45: shift-only scores, phase regimes, held-out-seed rotation and comparison (docs/qc_scores_spec_T42_T45.md).

Saved T10 predictions and the T36 run only. No inference. The specification was committed and pushed before this script
first ran; its sha256 is recorded and checked. Exploratory, development data (ten public ACDC pilot patients), no thresholds.

  "$PY" -I scripts/qc_scores.py --t10 runs/<..._geometry_pilot_T10> --t36 runs/<..._instability_measures_T36>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import SimpleITK as sitk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark_relations import spearman  # noqa: E402
from cinepipe.benchmark_scoring import load_case, read_prediction  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
from cinepipe.instability import SHIFTS, frame_volumes_ml, top_k_overlap  # noqa: E402
from cinepipe.preprocess import labels_model_to_native  # noqa: E402
from cinepipe.qc_scores import (  # noqa: E402
    cyclic_distance, ef_at_frames, heldout_folds, max_abs_change, mean_of_two, pairwise_mask_disagreement, shift_spread,
)
from instability_measures import family_seed  # noqa: E402
from instability_vs_error import baseline_errors  # noqa: E402

SPEC = "docs/qc_scores_spec_T42_T45.md"
SPEC_COMMIT = "05871ff"
CODE = ("scripts/qc_scores.py", "src/cinepipe/qc_scores.py", "src/cinepipe/instability.py", SPEC)
PILOT_SRC = ROOT / "data/processed/acdc_pilot/source"
LABEL = {"LV": 3, "RV": 1}
Q = ["Q1_shift_range_ef", "Q2_shift_sd_ef", "Q3_shift_mpd_ef", "Q4_shift_mask"]
CANDIDATES = Q + ["S1_BF_crop_ef"]
COMPARATORS = ["S1_crop_ef", "B1_pred_edv", "B2_pred_ef"]


def grid_of(p: Path) -> Grid:
    img = sitk.ReadImage(str(p))
    return Grid(tuple(img.GetOrigin()[:3]), tuple(img.GetSpacing()[:3]),
                tuple(np.asarray(img.GetDirection()).reshape(4, 4)[:3, :3].flatten()), tuple(img.GetSize()[:3]))


def seedmean(ck: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    rows = []
    for (fam, case, ven), g in ck.groupby(["family", "case", "ventricle"]):
        r = {"family": fam, "case": case, "ventricle": ven}
        for c in cols:
            v = pd.to_numeric(g[c], errors="coerce").dropna()
            r[c] = float(v.mean()) if len(v) >= 2 else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


def corr_rows(df: pd.DataFrame, scores: list[str], outcome: str, setting: str, extra: dict) -> list[dict]:
    rows = []
    for (fam, ven), g in df.groupby(["family", "ventricle"], sort=False):
        g = g.set_index("case")
        for s in scores:
            rho, n = spearman(g[s], g[outcome])
            rs1, _ = spearman(g[s], g["S1_crop_ef"]) if s != "S1_crop_ef" else (1.0, n)
            rows.append({"setting": setting, **extra, "family": fam, "ventricle": ven, "score": s, "n_patients": n,
                         "n_missing": int(g[s].isna().sum() + g[outcome].isna().sum() - (g[s].isna() & g[outcome].isna()).sum()),
                         "spearman_rho_with_error": rho, "top3_overlap": top_k_overlap(g[s], g[outcome]),
                         "top3_chance": 0.9, "spearman_rho_with_S1": rs1})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--t10", type=Path, required=True)
    ap.add_argument("--t36", type=Path, required=True)
    a = ap.parse_args()
    t10, t36 = a.t10.resolve(), a.t36.resolve()
    spec_sha = hashlib.sha256((ROOT / SPEC).read_bytes()).hexdigest()
    committed = subprocess.run(["git", "show", f"{SPEC_COMMIT}:{SPEC}"], cwd=ROOT, capture_output=True).stdout
    if hashlib.sha256(committed.replace(b"\r\n", b"\n")).hexdigest() != hashlib.sha256(
            (ROOT / SPEC).read_bytes().replace(b"\r\n", b"\n")).hexdigest():
        raise SystemExit("specification differs from the version committed before analysis; stopping")
    man10 = json.loads((t10 / "manifest.json").read_text(encoding="utf-8"))
    pids, models = man10["cases"], list(man10["checkpoints"])
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_qc_scores_T42_T45"
    out.mkdir(parents=True)
    cases = {p: load_case(p, PILOT_SRC, None) for p in pids}

    # ---- per-frame volumes and native masks from saved predictions ----
    curves, missing = {}, []
    ck_rows, switch_rows, regime_rows = [], [], []
    auto = pd.read_csv(t36 / "LOCAL_t36_auto_phase_function.csv")
    aidx = {(r.model, r.case, r.condition): r for r in auto.itertuples()}
    fn = pd.read_csv(t10 / "function_metrics.csv")
    fn = fn[fn.reference == "original"]
    didx = {(r.model, r.case, r.condition): r for r in fn.itertuples()}
    for m in models:
        fam, seed = family_seed(m)
        for p in pids:
            nat, cur = {}, {}
            for cond in ("baseline", *SHIFTS):
                f = t10 / "predictions_model_space" / cond / m / f"{p}.nii.gz"
                if not f.exists():
                    missing.append({"model": m, "case": p, "condition": cond})
                    continue
                lab, sp = read_prediction(f)
                cur[cond] = frame_volumes_ml(lab, float(np.prod(sp)) / 1000.0)
                if cond != "baseline":
                    nat[cond] = labels_model_to_native(lab, cases[p]["native"], grid_of(f), False)
            b = aidx.get((m, p, "baseline"))
            bed, bes = (int(b.ed_frame), int(b.es_frame)) if b is not None and pd.notna(b.ed_frame) else (None, None)
            T = len(cur["baseline"][0]) if "baseline" in cur else None
            for ven in ("LV", "RV"):
                v = ven.lower()
                ind = [getattr(aidx[(m, p, s)], f"{v}_ef") if (m, p, s) in aidx else None for s in SHIFTS]
                ind = [None if x is None or pd.isna(x) else float(x) for x in ind]
                bf = [ef_at_frames(*cur[s], bed, bes)[f"{v}_ef"] if s in cur else None for s in SHIFTS]
                b_ef = None if b is None or pd.isna(getattr(b, f"{v}_ef")) else float(getattr(b, f"{v}_ef"))
                b_edv = None if b is None or pd.isna(getattr(b, f"{v}_edv")) else float(getattr(b, f"{v}_edv"))
                db = didx.get((m, p, "baseline"))
                df_ = [getattr(didx[(m, p, s)], f"{v}_ef_model_grid") if (m, p, s) in didx else None for s in SHIFTS]
                row = {"model": m, "family": fam, "seed": seed, "case": p, "ventricle": ven, **shift_spread(ind),
                       "Q4_shift_mask": pairwise_mask_disagreement([nat.get(s) for s in SHIFTS], LABEL[ven]),
                       "S1_IF_crop_ef": max_abs_change(ind, b_ef), "S1_BF_crop_ef": max_abs_change(bf, b_ef),
                       "S1_DF_crop_ef_control": max_abs_change(df_, getattr(db, f"{v}_ef_model_grid") if db else None),
                       "B1_pred_edv": b_edv, "B2_pred_ef": b_ef}
                ck_rows.append(row)
                for s, e_if, e_bf, e_df in zip(SHIFTS, ind, bf, df_):
                    regime_rows.append({"model": m, "family": fam, "seed": seed, "case": p, "ventricle": ven, "shift": s,
                                        "IF": None if e_if is None or b_ef is None else abs(e_if - b_ef),
                                        "BF": None if e_bf is None or b_ef is None else abs(e_bf - b_ef),
                                        "DF_control": None if e_df is None or db is None else
                                        abs(e_df - getattr(db, f"{v}_ef_model_grid"))})
            for s in SHIFTS:
                r = aidx.get((m, p, s))
                if r is None or bed is None or pd.isna(r.ed_frame):
                    switch_rows.append({"model": m, "family": fam, "case": p, "shift": s, "defined": False})
                    continue
                ded, des = cyclic_distance(int(r.ed_frame), bed, T), cyclic_distance(int(r.es_frame), bes, T)
                switch_rows.append({"model": m, "family": fam, "case": p, "shift": s, "defined": True, "n_frames": T,
                                    "ed_switched": ded > 0, "es_switched": des > 0, "ed_distance": ded, "es_distance": des,
                                    "ed_distance_frac": ded / T, "es_distance_frac": des / T})
    ck = pd.DataFrame(ck_rows)
    s1 = pd.read_csv(t36 / "LOCAL_t36_checkpoint_measures.csv")[["model", "case", "ventricle", "S1_crop_ef"]]
    ck = ck.merge(s1, on=["model", "case", "ventricle"], how="left", validate="one_to_one")
    # consistency check: S1_IF recomputed here must equal T36 S1
    dif = (ck.S1_IF_crop_ef - ck.S1_crop_ef).abs().max()
    if not (dif < 1e-3):
        raise SystemExit(f"S1 recomputation differs from T36 by {dif}; stopping")

    # ---- T42 distributions ----
    pm = seedmean(ck, Q + ["S1_crop_ef", "S1_BF_crop_ef", "S1_DF_crop_ef_control", "B1_pred_edv", "B2_pred_ef"])
    dist = []
    for (fam, ven), g in pm.groupby(["family", "ventricle"], sort=False):
        for c in Q + ["S1_crop_ef", "S1_BF_crop_ef", "S1_DF_crop_ef_control"]:
            d = g[c].dropna()
            dist.append({"family": fam, "ventricle": ven, "score": c, "n_patients": len(g), "n_defined": len(d),
                         "median": d.median(), "q1": d.quantile(.25), "q3": d.quantile(.75), "max": d.max()})
    ckm = ck.groupby(["family", "ventricle"])[Q].apply(lambda x: x.isna().sum()).reset_index()
    # ---- T43 phase regimes and switching ----
    sw = pd.DataFrame(switch_rows)
    swd = sw[sw.defined]
    sw_sum = swd.groupby("family").agg(shift_conditions=("shift", "size"), ed_switched=("ed_switched", "sum"),
                                       es_switched=("es_switched", "sum"),
                                       either_switched=("ed_switched", lambda s: int((s | swd.loc[s.index, "es_switched"]).sum())),
                                       max_ed_distance=("ed_distance", "max"), max_es_distance=("es_distance", "max"),
                                       median_ed_distance_if_switched=("ed_distance", lambda s: s[s > 0].median()),
                                       median_es_distance_if_switched=("es_distance", lambda s: s[s > 0].median()),
                                       max_ed_distance_frac=("ed_distance_frac", "max"),
                                       max_es_distance_frac=("es_distance_frac", "max")).reset_index()
    sw_sum["shift_conditions_undefined"] = sw.groupby("family").defined.apply(lambda s: int((~s).sum())).values
    reg = pd.DataFrame(regime_rows)
    reg_sum = []
    for (fam, ven), g in reg.groupby(["family", "ventricle"], sort=False):
        r = {"family": fam, "ventricle": ven, "shift_conditions": len(g)}
        for c in ("DF_control", "IF", "BF"):
            d = pd.to_numeric(g[c], errors="coerce").dropna()
            r.update({f"{c}_n": len(d), f"{c}_median": d.median(), f"{c}_q3": d.quantile(.75), f"{c}_max": d.max()})
        both = g[["IF", "BF"]].apply(pd.to_numeric, errors="coerce").dropna()
        r["IF_minus_BF_median"] = (both.IF - both.BF).median()
        r["conditions_IF_gt_BF"] = int((both.IF > both.BF + 1e-9).sum())
        r["conditions_IF_lt_BF"] = int((both.IF < both.BF - 1e-9).sum())
        reg_sum.append(r)
    reg_sum = pd.DataFrame(reg_sum)

    # ---- outcome ----
    fam_err, _ = baseline_errors(pd.read_csv(t10 / "function_metrics.csv"))
    ck_err = []
    b = fn[fn.condition == "baseline"]
    for r in b.itertuples():
        for v in ("lv", "rv"):
            ck_err.append({"model": r.model, "case": r.case, "ventricle": v.upper(),
                           "abs_ef_error": abs(getattr(r, f"{v}_ef_model_grid") - getattr(r, f"{v}_ef_ref"))})
    ck_err = pd.DataFrame(ck_err)

    # ---- T45 setting (a): seed mean ----
    scores = CANDIDATES + COMPARATORS
    ja = pm.merge(fam_err[["family", "case", "ventricle", "abs_ef_error"]], on=["family", "case", "ventricle"], how="left")
    corr = corr_rows(ja, scores, "abs_ef_error", "seed_mean", {"fold_heldout_seed": "all"})

    # ---- T44 / T45 setting (b): held-out seed rotation ----
    ck2 = ck.merge(ck_err, on=["model", "case", "ventricle"], how="left")
    fold_rows = []
    for k, (sa, sb) in heldout_folds():
        rows = []
        for (fam, case, ven), g in ck2.groupby(["family", "case", "ventricle"]):
            gi = g.set_index("seed")
            r = {"family": fam, "case": case, "ventricle": ven,
                 "abs_ef_error": gi.abs_ef_error.get(k, np.nan)}
            for s in scores:
                r[s] = mean_of_two(gi[s].get(sa), gi[s].get(sb)) if s not in ("B1_pred_edv", "B2_pred_ef") else None
            # simple baselines in the held-out setting are taken from the held-out checkpoint itself (reference-free)
            r["B1_pred_edv"], r["B2_pred_ef"] = gi.B1_pred_edv.get(k), gi.B2_pred_ef.get(k)
            ea, eb = gi.B2_pred_ef.get(sa), gi.B2_pred_ef.get(sb)
            r["Q5_seedpair_ef"] = abs(ea - eb) if pd.notna(ea) and pd.notna(eb) else None
            rows.append(r)
        fold_rows += corr_rows(pd.DataFrame(rows), scores + ["Q5_seedpair_ef"], "abs_ef_error", "heldout_seed",
                               {"fold_heldout_seed": k})
    fold = pd.DataFrame(fold_rows)
    fold_mean = (fold.groupby(["family", "ventricle", "score"])
                 .agg(folds=("spearman_rho_with_error", "size"), folds_defined=("spearman_rho_with_error", "count"),
                      mean_rho_over_folds=("spearman_rho_with_error", "mean"),
                      min_rho=("spearman_rho_with_error", "min"), max_rho=("spearman_rho_with_error", "max"),
                      min_n_patients=("n_patients", "min")).reset_index())
    corr = pd.DataFrame(corr)
    coupling = pd.DataFrame([
        {"score": "S1_crop_ef", "uses_baseline_prediction": "yes (|EF_shift - EF_baseline|)", "same_images": "yes",
         "same_checkpoint_as_outcome": "seed-mean: yes; held-out: no", "phases": "automatic, may differ from dataset frames"},
        {"score": "Q1-Q3", "uses_baseline_prediction": "no", "same_images": "yes",
         "same_checkpoint_as_outcome": "seed-mean: yes; held-out: no", "phases": "automatic per shifted prediction"},
        {"score": "Q4_shift_mask", "uses_baseline_prediction": "no", "same_images": "yes",
         "same_checkpoint_as_outcome": "seed-mean: yes; held-out: no", "phases": "none (all frames pooled)"},
        {"score": "S1_BF_crop_ef", "uses_baseline_prediction": "yes (EF and frames)", "same_images": "yes",
         "same_checkpoint_as_outcome": "seed-mean: yes; held-out: no", "phases": "baseline automatic frames"},
        {"score": "Q5_seedpair_ef", "uses_baseline_prediction": "other seeds' baseline predictions only", "same_images": "yes",
         "same_checkpoint_as_outcome": "no (held-out only)", "phases": "automatic"},
        {"score": "B1_pred_edv / B2_pred_ef", "uses_baseline_prediction": "yes (B2 is the EF inside the outcome)",
         "same_images": "yes", "same_checkpoint_as_outcome": "yes", "phases": "automatic; outcome uses dataset frames"},
    ])
    res = {"t42_score_distribution": pd.DataFrame(dist), "t42_missing_checkpoint_values": ckm,
           "t43_phase_regimes": reg_sum, "t43_frame_switching": sw_sum,
           "t44_heldout_folds": fold, "t44_heldout_fold_mean": fold_mean,
           "t45_seed_mean_correlations": corr, "t45_coupling": coupling,
           "LOCAL_t42_checkpoint_scores": ck, "LOCAL_t42_patient_scores": pm, "LOCAL_t43_regimes": reg,
           "LOCAL_t43_switching": sw}
    for k, d in res.items():
        d.round(5).to_csv(out / f"{k}.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T42-T45",
        "command": "python scripts/qc_scores.py " + " ".join(sys.argv[1:]), "inference": "none (saved predictions)",
        "source_runs": {"T10": t10.relative_to(ROOT).as_posix(), "T36": t36.relative_to(ROOT).as_posix()},
        "specification": {"file": SPEC, "sha256": spec_sha, "committed_before_analysis": SPEC_COMMIT},
        "prediction_files_missing": missing, "s1_recomputation_max_abs_diff": float(dif),
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE},
        "publication": "aggregate files only; LOCAL_* stay local; exploratory, development data, no thresholds"},
        indent=1, default=str), encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
