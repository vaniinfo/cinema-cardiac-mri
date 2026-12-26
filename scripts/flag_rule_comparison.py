"""T21: joint versus separate majority votes for "EF within 5 points AND poor basal contour", on SAVED scores. No inference.

Input: a rescore run from scripts/rescore_benchmark.py (ten public ACDC pilot patients x nine checkpoints, original labels).
Joint rule (primary): EF absolute error <= 5 points AND minimum basal slice Dice < threshold in the SAME checkpoint, then two
of three observed votes. Separate rule (as in T16): two-of-three votes on each condition, then AND. Thresholds 0.70 (primary),
0.60 and 0.80 (sensitivity). Output: a NEW folder runs/<timestamp>_public_benchmark_<set>_flag_rules_T21/; aggregate files may be
published, LOCAL_* files hold per-patient values and stay local.

  "$PY" -I scripts/flag_rule_comparison.py --run runs/<..._public_benchmark_pilot_rescore_original>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.benchmark import ANALYSIS_DEFINITIONS  # noqa: E402
from cinepipe.benchmark_relations import joint_and_separate_votes, joint_vs_separate_summary  # noqa: E402
from cinepipe.benchmark_summary import account_pairs, checkpoint_flags  # noqa: E402

FAMS = ["ACDC", "M&Ms", "M&Ms-2"]
CODE = ("src/cinepipe/benchmark_relations.py", "src/cinepipe/benchmark_summary.py", "src/cinepipe/benchmark.py",
        "scripts/flag_rule_comparison.py")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True)
    a = ap.parse_args()
    src = a.run.resolve()
    man = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    seg = pd.read_csv(src / "segmentation_metrics.csv")
    fn = pd.read_csv(src / "function_metrics.csv")
    seg, fn = seg[seg.reference == "original"], fn[fn.reference == "original"]
    pids, models = man["cases"], list(man["checkpoints"])
    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_public_benchmark_{man.get('set', 'pilot')}_flag_rules_T21"
    out.mkdir(parents=True)
    acct = account_pairs(pids, models, set(zip(fn.model, fn.case)), None, seg)
    flags = checkpoint_flags(fn, seg, "original")
    votes = joint_and_separate_votes(flags, pids, FAMS)
    summ = joint_vs_separate_summary(votes)
    acct.to_csv(out / "pair_accounting.csv", index=False)
    summ.to_csv(out / "t21_joint_vs_separate_summary.csv", index=False)
    votes.to_csv(out / "LOCAL_t21_patient_votes.csv", index=False)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER, "created": datetime.now().isoformat(timespec="seconds"), "task": "T21",
        "command": "python scripts/flag_rule_comparison.py " + " ".join(sys.argv[1:]), "inference": "none (saved scores)",
        "training": "none", "source_run": src.relative_to(ROOT).as_posix(), "reference": "original ACDC labels only",
        "cases": pids, "checkpoints": models, "pairs_expected": len(pids) * len(models),
        "pairs_observed": int((acct.status == "observed").sum()),
        "rules": {"joint": "per checkpoint: accurate_ef AND poor_local_<th> (three-valued); then 2 of 3 observed votes",
                  "separate": "2 of 3 observed votes on accurate_ef; 2 of 3 on poor_local_<th>; then AND (three-valued)",
                  "missing_seed": "missing vote for both rules", "thresholds": [0.6, 0.7, 0.8], "primary_threshold": 0.7},
        "analysis_definitions": ANALYSIS_DEFINITIONS,
        "code_sha256": {c: hashlib.sha256((ROOT / c).read_bytes()).hexdigest() for c in CODE},
        "publication": "aggregate files only; LOCAL_* files hold per-patient values and stay local"}, indent=1, default=str),
        encoding="utf-8")
    print(out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
