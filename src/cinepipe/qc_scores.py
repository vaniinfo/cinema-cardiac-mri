"""T42-T45 score functions (docs/qc_scores_spec_T42_T45.md). Pure functions, no I/O.

Shift-only scores use the four shifted predictions only (the baseline prediction, whose error is the outcome, is excluded).
Undefined inputs give undefined (None) scores, never zero.
"""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np

N_SHIFTS = 4


def _ok(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x))


def shift_spread(efs: list) -> dict:
    """Q1 range, Q2 SD (ddof=1), Q3 mean of the six absolute pairwise differences of the four shifted EF values.
    All four values must be defined."""
    if len(efs) != N_SHIFTS or not all(_ok(v) for v in efs):
        return {"Q1_shift_range_ef": None, "Q2_shift_sd_ef": None, "Q3_shift_mpd_ef": None}
    v = np.asarray(efs, float)
    return {"Q1_shift_range_ef": float(v.max() - v.min()), "Q2_shift_sd_ef": float(v.std(ddof=1)),
            "Q3_shift_mpd_ef": float(np.mean([abs(a - b) for a, b in combinations(v, 2)]))}


def dice_or_none(a: np.ndarray, b: np.ndarray) -> float | None:
    s = int(a.sum()) + int(b.sum())
    return None if s == 0 else 2.0 * int(np.logical_and(a, b).sum()) / s


def pairwise_mask_disagreement(masks: list, label: int) -> float | None:
    """Q4: mean over all pairs of (1 - Dice) of one label, pooled over all frames; masks must share one (native) grid.
    Requires exactly four masks and every pair defined."""
    if len(masks) != N_SHIFTS or any(m is None for m in masks):
        return None
    vals = [dice_or_none(a == label, b == label) for a, b in combinations(masks, 2)]
    if any(v is None for v in vals):
        return None
    return float(np.mean([1.0 - v for v in vals]))


def ef_at_frames(lv: np.ndarray, rv: np.ndarray, ed: int | None, es: int | None) -> dict:
    """EF/EDV of a prediction's own volume curves read at given frames (e.g. the baseline's automatic frames)."""
    if ed is None or es is None:
        return {"lv_ef": None, "rv_ef": None, "lv_edv": None, "rv_edv": None}
    out = {}
    for v, curve in (("lv", lv), ("rv", rv)):
        edv, esv = float(curve[ed]), float(curve[es])
        out[f"{v}_edv"] = edv
        out[f"{v}_ef"] = None if edv <= 0 else 100.0 * (edv - esv) / edv
    return out


def cyclic_distance(a: int | None, b: int | None, n_frames: int) -> int | None:
    """Frame distance on a cyclic cardiac cycle of n_frames frames."""
    if a is None or b is None:
        return None
    d = abs(int(a) - int(b)) % n_frames
    return min(d, n_frames - d)


def max_abs_change(values: list, base) -> float | None:
    """S1-type value: max over the four shifts of |value - base|; all four and the base must be defined."""
    if not _ok(base) or len(values) != N_SHIFTS or not all(_ok(v) for v in values):
        return None
    return float(max(abs(v - base) for v in values))


def heldout_folds(seeds=(0, 1, 2)) -> list[tuple[int, tuple[int, int]]]:
    """(held-out seed, the two seeds used to build the score) for each fold."""
    return [(k, tuple(s for s in seeds if s != k)) for k in seeds]


def mean_of_two(a, b) -> float | None:
    """Patient score from the two non-held-out seeds; both required."""
    return float((a + b) / 2.0) if _ok(a) and _ok(b) else None


def heldout_fold_table(ck, cols: list[str], k: int, outcome: str = "abs_ef_error", pred_ef: str = "B2_pred_ef"):
    """T51 setting A: one row per family x case x ventricle for held-out seed k.

    Every column in `cols` (scores AND baselines) is the mean of the two other seeds (both required); Q5 is the absolute
    difference of `pred_ef` between those two seeds; the outcome is seed k's value alone. No seed-k value enters a score or
    baseline. `ck` has one row per checkpoint x case x ventricle with columns family, seed, case, ventricle, cols, outcome."""
    import pandas as pd

    used = [s for s in (0, 1, 2) if s != k]
    rows = []
    for (fam, case, ven), g in ck.groupby(["family", "case", "ventricle"], sort=True):
        by = {int(s): r for s, r in zip(g.seed, g.to_dict("records"))}
        a, b = by.get(used[0], {}), by.get(used[1], {})
        r = {"family": fam, "case": case, "ventricle": ven, "heldout_seed": k,
             outcome: by.get(k, {}).get(outcome)}
        for c in cols:
            r[c] = mean_of_two(a.get(c), b.get(c))
        ea, eb = a.get(pred_ef), b.get(pred_ef)
        r["Q5_seedpair_ef"] = abs(ea - eb) if _ok(ea) and _ok(eb) else None
        rows.append(r)
    return pd.DataFrame(rows)
