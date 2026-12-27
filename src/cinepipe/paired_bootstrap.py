"""T53: one patient-indexed paired bootstrap for every interval in the benchmark summaries (draft statistical plan section 4).

- One draw matrix over the expected patient list, sorted by patient ID: draws[d, j] is the j-th patient drawn in draw d
  (10,000 draws, seed 0, with replacement). Every outcome, family, seed-level summary and fold is evaluated on the SAME
  drawn patients, so the pairing between outcomes and families is kept and a patient drawn twice counts twice everywhere.
- Values are looked up by patient ID, never by row position: reordering input rows cannot change a result.
- Eligibility is applied inside each draw: a drawn patient enters a statistic only if its value is defined there (for a
  paired difference: defined in both members). Ineligible patients are not removed before drawing.
- A draw is undefined for a statistic when fewer than `min_n_draw` eligible patients were drawn (default 1). The interval is
  the 2.5th and 97.5th percentiles over defined draws, reported only if at least `min_n_observed` patients are eligible in
  the observed data (default 5) and at most 1% of draws are undefined; otherwise it is withheld and the reason is given.
- Each result reports the observed estimate, the eligible n, effective sample sizes over draws (minimum and median eligible
  draws per draw) and the number of undefined draws.
"""

from __future__ import annotations

from typing import Callable, Mapping

import numpy as np
import pandas as pd

N_DRAWS = 10000
SEED = 0
MAX_UNDEFINED_FRACTION = 0.01
MIN_N_OBSERVED = 5


class PatientBootstrap:
    def __init__(self, patients, n_draws: int = N_DRAWS, seed: int = SEED):
        ids = sorted({str(p) for p in patients})
        if not ids:
            raise ValueError("no patients")
        self.patients = ids
        self.pos = {p: i for i, p in enumerate(ids)}
        self.n_draws, self.seed = n_draws, seed
        rng = np.random.default_rng(seed)
        self.draws = rng.integers(0, len(ids), size=(n_draws, len(ids)))
        # multiplicity of each patient in each draw
        self.counts = np.zeros((n_draws, len(ids)), dtype=np.int32)
        np.add.at(self.counts, (np.repeat(np.arange(n_draws), len(ids)), self.draws.ravel()), 1)

    # ---------- inputs ----------
    def vector(self, values) -> np.ndarray:
        """Values per patient (Series indexed by patient ID, or a mapping) as an array in patient order; NaN = ineligible."""
        s = pd.Series(values, dtype="object") if isinstance(values, Mapping) else pd.Series(values)
        s.index = s.index.map(str)
        if s.index.duplicated().any():
            raise ValueError("one value per patient required (aggregate seeds to the patient first)")
        unknown = set(s.index) - set(self.pos)
        if unknown:
            raise ValueError(f"{len(unknown)} patients not in the bootstrap patient list")
        v = np.full(len(self.patients), np.nan)
        for p, x in s.items():
            if x is not None and not (isinstance(x, float) and np.isnan(x)):
                v[self.pos[p]] = float(x)
        return v

    # ---------- summaries ----------
    def _summarise(self, est: float, n_obs: int, boot: np.ndarray, eff: np.ndarray, min_n_observed: int) -> dict:
        defined = np.isfinite(boot)
        n_undef = int((~defined).sum())
        out = {"estimate": est, "n_eligible": n_obs, "draws": self.n_draws, "undefined_draws": n_undef,
               "eff_n_min": int(eff.min()), "eff_n_median": float(np.median(eff)), "ci_lo": np.nan, "ci_hi": np.nan,
               "interval_reported": False, "interval_note": ""}
        if n_obs < min_n_observed:
            out["interval_note"] = f"fewer than {min_n_observed} eligible patients"
        elif n_undef > MAX_UNDEFINED_FRACTION * self.n_draws:
            out["interval_note"] = f"{n_undef} undefined draws (> {MAX_UNDEFINED_FRACTION:.0%})"
        else:
            out.update(ci_lo=float(np.percentile(boot[defined], 2.5)), ci_hi=float(np.percentile(boot[defined], 97.5)),
                       interval_reported=True)
        return out

    def mean(self, values, min_n_draw: int = 1, min_n_observed: int = MIN_N_OBSERVED) -> dict:
        v = self.vector(values)
        ok = np.isfinite(v)
        est = float(v[ok].mean()) if ok.any() else np.nan
        w = self.counts * ok                                  # eligible multiplicity per draw
        eff = w.sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            boot = (w * np.where(ok, v, 0.0)).sum(1) / eff
        boot[eff < min_n_draw] = np.nan
        return self._summarise(est, int(ok.sum()), boot, eff, min_n_observed)

    def paired_mean_difference(self, a, b, min_n_draw: int = 1, min_n_observed: int = MIN_N_OBSERVED) -> dict:
        """Mean of a - b over patients defined in BOTH (eligibility decided per patient, inside each draw)."""
        va, vb = self.vector(a), self.vector(b)
        d = np.where(np.isfinite(va) & np.isfinite(vb), va - vb, np.nan)
        return self.mean(pd.Series(d, index=self.patients), min_n_draw, min_n_observed)

    def generic(self, fn: Callable[[list[str]], float | None], min_n_observed: int = MIN_N_OBSERVED,
                n_eligible: int | None = None) -> dict:
        """Any statistic of a multiset of patient IDs (e.g. a Spearman correlation computed on the drawn patients,
        repeats included). fn returns None/NaN when undefined for that draw."""
        def f(ids):
            r = fn(ids)
            return np.nan if r is None else float(r)
        est = f(self.patients)
        boot = np.array([f([self.patients[j] for j in row]) for row in self.draws])
        eff = np.full(self.n_draws, len(self.patients))
        return self._summarise(est, len(self.patients) if n_eligible is None else n_eligible, boot, eff, min_n_observed)


def ci_text(r: dict) -> str | None:
    return f"{r['ci_lo']:.2f} to {r['ci_hi']:.2f}" if r["interval_reported"] else None
