"""T54: end-to-end rehearsal of the locked benchmark with SYNTHETIC patients and MOCK predictions only.

No model is loaded, no image or label of any real patient is read, and the real lock (configs/public_benchmark_lock.json)
is never created: temporary synthetic locks live only inside the rehearsal's run folder and are marked as such.

Stages exercised with the real code:
  1. lock: current_record / verify_lock (schema 4, incl. statistical plan, runtime pins), drift refusals, optional-analysis
     gates (disabled, enabled, drifted), real-lock path untouched;
  2. scoring: cinepipe.benchmark_scoring.score on synthetic ellipsoid "patients" with perturbed mock predictions;
  3. failures and missingness: a failed pair (in failures.csv), a pair missing without a failure record, an empty predicted
     RV at ES, a patient with two seeds of one family missing;
  4. summaries: scripts/summarise_benchmark.summarise (shared patient bootstrap, accounting, flags, endpoint hierarchy).
Stages NOT exercised (documented as gaps): model inference, real archive extraction and input verification of real zips.

  "$PY" -I scripts/rehearse_benchmark.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark_lock import (  # noqa: E402
    LOCK_SCHEMA, OPTIONAL_ANALYSES, current_record, optional_analysis_allowed, optional_record, verify_lock,
    verify_optional,
)
from cinepipe.benchmark_scoring import score  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
from cinepipe.endpoints import by_tier  # noqa: E402

MODELS = ["acdc_sax_0", "acdc_sax_1", "acdc_sax_2", "mnms_sax_0", "mnms_sax_1", "mnms_sax_2",
          "mnms2_sax_0", "mnms2_sax_1", "mnms2_sax_2"]
SYN = [f"synth{i:02d}" for i in range(1, 9)]          # synthetic cohort (not ACDC identifiers)
SYN_PILOT = ["synthpilot01", "synthpilot02"]
GROUPS = ["NOR", "MINF", "DCM", "HCM", "RV"]
SHAPE, T = (40, 40, 8), 6                               # x, y, z (10 mm slices), frames
REAL_LOCK = ROOT / "configs" / "public_benchmark_lock.json"


def ellipsoid(shape, c, r):
    x, y, z = np.ogrid[:shape[0], :shape[1], :shape[2]]
    return ((x - c[0]) / r[0]) ** 2 + ((y - c[1]) / r[1]) ** 2 + ((z - c[2]) / r[2]) ** 2 <= 1.0


def synthetic_case(i: int, pid: str, rng) -> dict:
    """LV cavity, myocardial ring and RV cavity on a 1.5 x 1.5 x 10 mm grid; ED frame 0, ES frame 3."""
    native = Grid((0.0, 0.0, 0.0), (1.5, 1.5, 10.0), (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), SHAPE)
    ref, arr = {}, np.zeros((*SHAPE, T), np.float32)
    for tag, t, k in (("ED", 0, 1.0), ("ES", 3, 0.72 + 0.04 * (i % 3))):
        lab = np.zeros(SHAPE, np.uint8)
        lv = ellipsoid(SHAPE, (20, 22, 3.5), (7 * k, 7 * k, 3.2))
        myo = ellipsoid(SHAPE, (20, 22, 3.5), (7 * k + 2.5, 7 * k + 2.5, 3.6)) & ~lv
        rv = ellipsoid(SHAPE, (20, 10, 3.5), (6 * k, 4 * k, 3.0)) & ~myo & ~lv
        lab[rv], lab[myo], lab[lv] = 1, 2, 3
        ref[tag] = {"original": lab, "t": t}
        arr[..., t] = lab * 50 + rng.normal(0, 1, SHAPE)
    return {"pid": pid, "info": {"Group": GROUPS[i % 5], "ED": "1", "ES": "4"}, "arr": arr, "native": native, "ref": ref,
            "base_low": True}


def mock_prediction(c: dict, rng, empty_rv_es: bool = False) -> np.ndarray:
    """Reference labels with a random in-plane shift and random erosion of a few boundary voxels (mock, not a model)."""
    lab = np.zeros((*SHAPE, T), np.uint8)
    for tag in ("ED", "ES"):
        r = c["ref"][tag]["original"].copy()
        r = np.roll(r, int(rng.integers(-1, 2)), axis=0)
        drop = (rng.random(SHAPE) < 0.04) & (r > 0)
        r[drop] = 0
        if empty_rv_es and tag == "ES":
            r[r == 1] = 0
        lab[..., c["ref"][tag]["t"]] = r
    return lab


def lock_checks(out: Path) -> list[dict]:
    zips = out / "synthetic_zips"
    zips.mkdir()
    for p in SYN:
        (zips / f"{p}.zip").write_bytes(hashlib.sha256(p.encode()).digest())   # synthetic bytes, not archives
    cur = current_record(ROOT, SYN, SYN_PILOT, zips, MODELS)
    lock = {**cur, "approved_by_user": "SYNTHETIC REHEARSAL ONLY - not a lead approval"}
    lock.pop("runtime_mismatches", None)
    (out / "SYNTHETIC_TEMPORARY_LOCK.json").write_text(json.dumps(lock, indent=1), encoding="utf-8")
    rows = []

    def check(name, problems, expect_refused, must_contain=None):
        refused = bool(problems)
        ok = refused == expect_refused and (must_contain is None or any(must_contain in p for p in problems))
        rows.append({"check": name, "expected": "refused" if expect_refused else "accepted",
                     "observed": "refused" if refused else "accepted", "pass": ok,
                     "first_problem": problems[0] if problems else ""})

    check("unchanged synthetic lock", verify_lock(lock, cur) + verify_optional(lock, ROOT), False)
    check("statistical plan drift", verify_lock({**lock, "statistical_plan_sha256": "0" * 64}, cur), True,
          "statistical_plan_sha256")
    check("protocol drift", verify_lock({**lock, "protocol_sha256": "0" * 64}, cur), True, "protocol_sha256")
    check("analysis definition drift",
          verify_lock({**lock, "analysis_definitions": {**lock["analysis_definitions"], "accurate_ef_abs_pp": 4.0}}, cur),
          True, "analysis_definitions")
    check("runtime differs from pins", verify_lock(lock, {**cur, "runtime_mismatches": ["torch: pinned X, installed Y"]}),
          True, "runtime differs")
    check("schema 3 lock refused", verify_lock({**lock, "lock_schema": 3}, cur), True, "schema")
    check("unapproved lock refused", verify_lock({**lock, "approved_by_user": ""}, cur), True, "not approved")
    check("pilot overlap refused", verify_lock(lock, {**cur, "pilot_patients": [SYN[0]]}), True, "overlaps")
    for name in OPTIONAL_ANALYSES:
        rows.append({"check": f"optional {name}: absent -> never allowed", "expected": "not allowed",
                     "observed": "allowed" if optional_analysis_allowed(lock, ROOT, name) else "not allowed",
                     "pass": not optional_analysis_allowed(lock, ROOT, name), "first_problem": ""})
        dis = {**lock, "optional_analyses": {name: {"enabled": False}}}
        rows.append({"check": f"optional {name}: disabled -> never allowed", "expected": "not allowed",
                     "observed": "allowed" if optional_analysis_allowed(dis, ROOT, name) else "not allowed",
                     "pass": not optional_analysis_allowed(dis, ROOT, name), "first_problem": ""})
        en = {**lock, "optional_analyses": {name: optional_record(ROOT, name)}}
        rows.append({"check": f"optional {name}: enabled, unchanged -> allowed", "expected": "allowed",
                     "observed": "allowed" if optional_analysis_allowed(en, ROOT, name) else "not allowed",
                     "pass": optional_analysis_allowed(en, ROOT, name), "first_problem": ""})
        rec = optional_record(ROOT, name)
        spec0 = next(iter(rec["spec_sha256"]))
        drift = {**lock, "optional_analyses": {name: {**rec, "spec_sha256": {**rec["spec_sha256"], spec0: "0" * 64}}}}
        check(f"optional {name}: spec drift refused", verify_optional(drift, ROOT), True, "spec_sha256")
    rows.append({"check": "real lock file absent", "expected": "absent", "observed": "present" if REAL_LOCK.exists()
                 else "absent", "pass": not REAL_LOCK.exists(), "first_problem": ""})
    return rows


def main() -> None:
    if REAL_LOCK.exists():
        raise SystemExit("a real lock exists; the rehearsal refuses to run beside it")
    from summarise_benchmark import summarise
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_benchmark_rehearsal_T54"
    out.mkdir(parents=True)
    rng = np.random.default_rng(0)
    checks = lock_checks(out)

    cases = {p: synthetic_case(i, p, rng) for i, p in enumerate(SYN)}
    failed = {("mnms_sax_1", SYN[2])}                               # recorded failure
    silently_missing = {("acdc_sax_2", SYN[4])}                     # missing without a failure record
    missing_two_seeds = {("mnms2_sax_0", SYN[6]), ("mnms2_sax_1", SYN[6])}
    empty_rv = {("acdc_sax_0", SYN[1])}
    seg, fn, fails = [], [], []
    for m in MODELS:
        for p in SYN:
            if (m, p) in failed:
                fails.append({"model": m, "case": p, "failure": "synthetic failure (rehearsal)"})
                continue
            if (m, p) in silently_missing or (m, p) in missing_two_seeds:
                continue
            c = cases[p]
            lab = mock_prediction(c, rng, empty_rv_es=(m, p) in empty_rv)
            s, f, _ = score(m, c, lab, lab, c["native"], refsets=("original",))
            seg += s
            fn += f
    seg, fn, fails = pd.DataFrame(seg), pd.DataFrame(fn), pd.DataFrame(fails, columns=["model", "case", "failure"])
    for d, nm in ((seg, "segmentation_metrics"), (fn, "function_metrics"), (fails, "failures")):
        d.to_csv(out / f"{nm}.csv", index=False)
    res = summarise(seg, fn, None, fails, SYN, MODELS, out / "summary")

    acc = res["pair_accounting"]
    status_col = next(c for c in acc.columns if "status" in c)
    counts = acc[status_col].value_counts().to_dict()
    prim = res["per_family_summary"]
    prim_rv = prim[(prim.reference == "original") & (prim.outcome == "err_rv_ef_model_grid")]
    checks += [
        {"check": "every expected pair accounted (72)", "expected": 72, "observed": len(acc), "pass": len(acc) == 72,
         "first_problem": json.dumps(counts)},
        {"check": "recorded failure counted as failed", "expected": ">=1 failed", "observed": json.dumps(counts),
         "pass": any("fail" in str(k) for k in counts), "first_problem": ""},
        {"check": "unrecorded absence counted as missing", "expected": ">=3 missing", "observed": json.dumps(counts),
         "pass": sum(v for k, v in counts.items() if "missing" in str(k)) >= 3, "first_problem": ""},
        {"check": "empty predicted RV at ES flagged", "expected": "flagged",
         "observed": int(seg[(seg.structure == "rv_cavity") & (seg.phase == "ES")].empty_prediction.sum()),
         "pass": int(seg[(seg.structure == "rv_cavity") & (seg.phase == "ES")].empty_prediction.sum()) >= 1,
         "first_problem": ""},
        {"check": "empty predicted structure counts as failure by protocol", "expected": "rv_cavity@ES, True",
         "observed": acc[acc.empty_structures != ""][["empty_structures", "counts_as_failure_by_protocol"]].to_dict("records"),
         "pass": bool(((acc.empty_structures == "rv_cavity@ES") & acc.counts_as_failure_by_protocol).sum() == 1),
         "first_problem": ""},
        {"check": "primary RV EF MAE per family with shared-bootstrap columns", "expected": "3 families",
         "observed": len(prim_rv), "pass": len(prim_rv) == 3 and "abs_error_eff_n_min" in prim_rv,
         "first_problem": ""},
        {"check": "incomplete patients excluded from primary family summary", "expected": "n_used < 8 for 3 families",
         "observed": prim_rv[["family", "n_patients_used"]].to_dict("records"),
         "pass": bool((prim_rv.n_patients_used < 8).all()), "first_problem": ""},
        {"check": "endpoint hierarchy written with primary tier", "expected": ", ".join(by_tier("primary")),
         "observed": ", ".join(res["endpoint_hierarchy"].query("tier == 'primary'").endpoint),
         "pass": list(res["endpoint_hierarchy"].query("tier == 'primary'").endpoint) == by_tier("primary"),
         "first_problem": ""},
    ]
    chk = pd.DataFrame(checks)
    chk.to_csv(out / "t54_rehearsal_checks.csv", index=False)
    gaps = ["model inference (public_benchmark two-pass) not exercised: mock predictions only",
            "real archive extraction and input verification not exercised here (covered by T15 tests on synthetic zips)",
            "summary outputs map primary endpoints by column name: RV Dice ED/ES are in per_family_segmentation_summary "
            "(dice_rv_cavity_ED/ES) and RV EF MAE in per_family_summary (err_rv_ef_model_grid); a single primary-endpoint "
            "table is not yet produced",
            "conditional secondary (refined RV labels) and optional analyses not exercised end to end (gates only)"]
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T54",
        "command": "python scripts/rehearse_benchmark.py", "data": "synthetic patients and mock predictions only",
        "inference": "none", "real_lock_created": False, "lock_schema": LOCK_SCHEMA,
        "temporary_lock": "SYNTHETIC_TEMPORARY_LOCK.json (synthetic, in this folder only)",
        "checks_passed": int(chk["pass"].sum()), "checks_total": len(chk), "gaps": gaps}, indent=1, default=str),
        encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())
    print(chk[["check", "expected", "observed", "pass"]].to_string(index=False))
    if not chk["pass"].all():
        raise SystemExit("rehearsal check failed")


if __name__ == "__main__":
    main()
