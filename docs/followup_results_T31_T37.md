# Follow-up results T31-T37 (2026-12-27; approved by the research lead on 2026-12-27)

Public ACDC data only: the ten previously examined pilot patients, original labels only, plus synthetic stacks. No training.
New inference only in T34. Research prototype; nothing here is clinically validated. These ten patients were used to develop
every analysis, so their results are development results, not an independent evaluation (T33). Per-patient values stay in the
local run folders (`LOCAL_*` files); this document gives aggregates only.

Figures: `docs/figures/T39/` (T39). Protocol: `docs/protocol_public_benchmark.md` v0.5 draft (T40).

## Plain-English summary

- **T31: the "lock" now covers every piece of code that can change a result.** Before the final benchmark runs, the code checks
  that nothing has changed since the protocol was approved. That check used a hand-written list of files, and the list had gaps.
  It now finds every file the analysis imports, plus the software version pins, and refuses to run if any changed. The
  standard summaries now also report the stricter "same checkpoint" counting rule from T21. On the saved pilot scores they
  reproduce T21 exactly (18 of 18 tables).
- **T32: we traced, voxel by voxel, what happens to the last slices of a stack.** Two new findings, both on synthetic data:
  - When a 15- or 19-slice stack of 5 mm slices is resampled, the extra model slice at the edge is often **part blank and
    part a copy** of the last real slice, decided pixel by pixel by rounding (13-14 of 21 test geometries). Earlier checks
    looked only at the centre pixel.
  - The last real slice then receives the prediction the model made on that blank or half-blank slice. It is not simply
    "left empty", as we wrote before.
- **T33: we had explained the counting rule wrongly.** If two of three checkpoints say "EF is accurate" and two of three say
  "the top slice is poor", at least one checkpoint must say both. The two rules differ only when exactly one checkpoint says both.
  The counts were right; the explanation was wrong. We corrected it with a dated note and kept the old text. We also now say
  clearly that the ten pilot patients are a development set: held out from the model's training, but not from us.
- **T34: re-running the model on the same data does not always give the same mask, even with "deterministic" GPU settings,
  but the differences are tiny.** We repeated the 13 checkpoint-patient pairs that had differed between two earlier runs,
  five times each. Only 3 of the 13 gave five identical masks, with or without deterministic settings. The masks that differed
  did so by at most about 120 voxels, never in the end-diastolic or end-systolic frames used for measurement. EF moved by at most
  0.27 points and volumes by at most 0.44 ml. The two earlier versions of each mask both reappeared among the new repeats, so
  the earlier difference was ordinary run-to-run variation, not a change in software between the two days.
- **T35: much of this is already known in general.** Models change their answers when the image is shifted slightly, and
  running a model on shifted copies of an image is an established way to estimate uncertainty. We found no study of these
  exact effects on EF in cine MRI, but the search was small and read abstracts only. So we make no novelty claim.
- **T36-T37: is a less stable answer also a less accurate one? On these ten patients, mostly yes, but this is not proof.** We
  measured how much each patient's result moved when the crop shifted by 1 cm, without using the expert's contours. Patients
  whose result moved more also tended to have larger errors against the expert. The correlation was positive in all six
  family-ventricle groups (rank correlation 0.22 to 0.90). With ten patients the uncertainty is very wide. These patients
  also shaped the idea, so this needs testing on new patients before anyone relies on it.

## T31: composite flag in the standard summaries; lock covers the full analysis-code closure

What changed:
- `scripts/summarise_benchmark.py` writes `composite_flag_counts.csv` (joint same-checkpoint rule = primary; separate rule =
  secondary; 3 x 3 cross-tabulation and discrepancies; full expected patient x family x ventricle grid; missing seeds are
  missing votes) and `LOCAL_composite_flag_votes.csv`. `ANALYSIS_DEFINITIONS` gains `composite_flag_rule` (part of the lock).
- `cinepipe.benchmark_lock` schema 3 adds `analysis_code_sha256` (every project file reachable by import from
  `public_benchmark.py`, `rescore_benchmark.py` and `summarise_benchmark.py`, found by reading their import statements, plus
  scripts loaded by file path) and `environment_sha256` (dependency pins, the setup script with the pinned upstream commit,
  `pyproject.toml`). The closure found files the old lists missed: `benchmark_relations.py`, `series_analysis.py`,
  `benchmark_lock.py`, the package `__init__.py` and `rescore_benchmark.py`. Schema-2 locks are refused.

Checks:
- Synthetic tests (`tests/test_t31_lock_and_composite.py`, synthetic locks only): drift in a module reached only indirectly,
  a new analysis dependency, a changed version pin and an old-schema lock are each refused; an end-to-end synthetic summary
  gives the expected joint / separate states for a split-majority patient, a same-checkpoint patient and a patient with a
  missing seed; the summary folder is never overwritten.
- Real saved scores (no inference): a new summary of the pilot re-score run reproduces the T21 table in all 18 family x
  ventricle x threshold rows (0 differing cells). Every other summary file is identical to the previous summary, except for
  the extra accounting columns added in T12 and one -0.0 vs 0.0.
- The real lock file was not created.

## T32: end-slice tracing through the official preprocessing (synthetic)

Method: synthetic stacks of 5 mm (15, 17, 19, 21 slices), 8 mm (8-13) and 10 mm (8, 10) slices; 21 geometries each (axis-aligned
plus 20 random orientations, origins and in-plane window offsets). Each native slice holds its own constant intensity over the
whole plane, so every model voxel can be decoded to the position it was read from; a separate marker exists only in the last
native slice; a model label map numbered by slice shows what restoration carries back. The official functions are used
unchanged. Every voxel of every plane is classified. Physical coverage is reported separately from content.

Results (counts over 21 geometries per stack):

| Stack | Model slices | Last model slice contains | Last native slice receives |
|---|---|---|---|
| 15 x 5 mm | 8 | part zero / part copy 14, all zero 7 | the prediction made on that plane |
| 17 x 5 mm | 8 | interpolated 21 | nothing (outside the model slab) |
| 19 x 5 mm | 10 | part zero / part copy 13, all zero 8 | the prediction made on that plane |
| 21 x 5 mm | 10 | interpolated 21 | nothing |
| 8 or 13 x 8 mm | 6 / 10 | interpolated 21; 37.5% last-slice content | nothing |
| 9, 10 x 8 mm | 7 / 8 | interpolated 21; 62.5% / 87.5% last-slice content | an interpolated plane |
| 11, 12 x 8 mm | 9 / 10 | exact copy of the last slice 21 (+2 / +4 mm) | the copy |
| 8, 10 x 10 mm | 8 / 10 | the exact native slice 21 | the exact slice |

- In the part-zero planes the zero share ranged from 1.3% to 99.9%. No other kind of mixing occurred, and every plane that does
  not sit on the slab edge matched its geometric expectation (0 mismatches in 252 traced stacks). The model's actual 8-bit input
  showed an all-zero last plane in 7 (15 slices) and 8 (19 slices) of 21 geometries.
- For 17- and 21-slice 5 mm stacks the last native slice's content never reaches the model at all (marker weight 0).
- Correction to T22: T22 reported the edge slice as "zero in 25-27 of 40" from one centre voxel per plane. The full-plane
  result is that it is usually part zero, part copy. T22's statement that the last native 5 mm "never reaches the model" was
  imprecise for the rounded-up case: the last native slice gets a prediction, but one made on an image with no data, or
  partly no data, for it.

Limitations: synthetic constant-intensity planes; what the model predicts on a blank or half-blank plane is not tested here.
Real ACDC stacks are 5-10 mm; the pilot has one 5 mm stack and no 8 mm stack.

## T33: voting explanation corrected; pilot vs locked cohort distinguished

- Two majorities of two among three checkpoints always share at least one checkpoint, because 2 + 2 > 3. A patient positive
  by the separate rule therefore always has at least one checkpoint satisfying both conditions. The rules disagree when only
  one does, because the joint rule needs two. The T21 text and protocol v0.4 said the separate rule could flag a patient in
  whom no single checkpoint satisfies both. That was wrong; the counts were unaffected. Corrected:
  - `docs/followup_results_T21_T27.md`: a dated correction note; the original text is kept;
  - protocol v0.5, section 5 (v0.4 archived verbatim);
  - the docstring in `cinepipe.benchmark_relations`.
  An exhaustive test over all 729 patterns of (true / false / missing) for three seeds x two conditions confirms it.
- "Held out" had been used for the pilot patients. They are held out from training (authors' split) but not from us: every
  analysis since 2026-11-29 was developed on them. Protocol sections 1-2, `docs/research_topics.md` and the automation
  milestone now say so. Only the 40 locked patients are held out in both senses.
- Current-state references to "protocol v0.2" in code docstrings, `HANDOFF.md` and `docs/REPRODUCIBILITY.md` now point to the
  current draft. Historical entries (completed tasks, past session logs) are unchanged.

## T34: targeted repeatability of the 13 pairs that varied

Prespecification: `docs/repeatability_prespec_T34.md`, committed and pushed (7b29089) before inference. Run: 13 pairs (8
checkpoints, 4 pilot patients; exactly the pairs that differed between T10 and 2026-12-25) x 5 repeats x 2 settings = 130
two-pass inferences, 0 failures, 0 deterministic-algorithm errors or warnings. RTX 3090, torch 2.11.0+cu128, CUDA 12.8.
Wall time 508 s (official) and 487 s (deterministic); median inference 6.9 s and 6.7 s (deterministic was not slower here).

| Outcome | Official (primary) | Deterministic |
|---|---|---|
| Pairs with all 5 repeats bit-identical | 3 of 13 | 3 of 13 |
| Repeat-vs-repeat-1 comparisons identical | 28 of 52 | 33 of 52 |
| Comparisons where the pass-2 window moved (by at most 0.003 mm) | 11 | 7 |
| Differing comparisons with an unchanged window: max voxels / max frames | 96 / 2 | 123 / 1 |
| Comparisons differing in an ED or ES reference frame, model grid, same window only (41 / 45 of 52; moved-window comparisons were NOT assessed here: see T41 correction) | 0 | 0 |
| Lowest Dice vs repeat 1 at the reference frames (native grid) | 0.996 | 0.996 |
| Largest range across repeats: LV EF / RV EF (points) | 0.16 / 0.27 | 0.16 / 0.27 |
| Largest range: LV EDV / RV EDV / RV ESV (ml); LV mass (g) | 0.40 / 0.43 / 0.44; 0.40 | same |
| Pairs whose EF changed at all | 4 | 4 |
| Pairs where both earlier masks (T10 and 2026-12-25) reappear among the repeats | 9 | 4 |
| Pairs reproducing only T10 / only 2026-12-25 / a mix / neither | 1 / 2 / 10 / 0 | 0 / 3 / 10 / 0 |
| Deterministic repeat 1 identical to official repeat 1 | | 7 of 13 |

Reading, by the table fixed in advance:
- **Row "repeats differ from each other" applies.** Within-session non-repeatability exists on this machine for these pairs.
  Its size here is at most 0.27 EF points, 0.44 ml and 0.4 g, equal to the largest run-to-run difference seen in T10.
- **Row "deterministic repeats also differ" applies.** PyTorch's deterministic settings did not remove it. Our study cannot say
  where it comes from. It shows up in two ways: (a) different masks from an identical window, and (b) a slightly different
  first-pass mask that moves the second-pass window centre by a few thousandths of a millimetre, so the whole second-pass input
  is resampled slightly differently. Possible sources include an operation not covered by PyTorch's deterministic mode or
  multi-threaded CPU preprocessing. These are untested hypotheses, and the prespecification forbids extending the study to
  test them.
- Both earlier masks reappeared within one session for most pairs, so the T10 vs 2026-12-25 difference needs no
  between-session explanation.
- T27's nine pairs were all fully repeatable. Variation is therefore specific to some pairs: in T10, 13 of 90 pairs differed
  once.

Selection bias, stated in advance: these pairs were chosen because they had varied, so 10 of 13 varying says nothing about
how often other pairs vary. The 77 pairs that did not vary in T10 were not repeated.

Consequence for the reference value used elsewhere: the largest observed run-to-run EF difference stays 0.27 EF points
(T36/T37 print it beside each distribution). It is an observed maximum on 13 selected pairs on one machine, not a validated
tolerance, and no threshold for "ignorable" differences follows from it. (Corrected by T41; the earlier sentence said such
differences "should not be interpreted", which treated the maximum as a tolerance.)

**Correction (T41, 2026-12-27).** The T34 summary computed "reference frames differing" only for comparisons whose model
window was unchanged. For moved-window comparisons the value was undefined and was then counted as "not differing", which
produced the statement "never in an ED/ES reference frame". T41 restored all saved repeats to the native (scan) grid with
the pipeline's own nearest-neighbour restoration and compared all 10 pairs of the 5 repeats for every pair and setting at the
dataset ED and ES frames (frame indices only; reference masks not used). Run `runs/<..._t34_native_comparison_T41>`, script
`scripts/t34_native_comparison.py`; 130 of 130 expected comparisons per setting, 0 repeat files missing, 0 undefined Dice
values.

| Stratum (per setting; official and deterministic identical here) | Comparisons (pairs) | Differ at ED or ES | Max voxels differing at ED or ES (native) | Lowest Dice, ED/ES | Identical over all frames |
|---|---|---|---|---|---|
| Model window unchanged | 108 (13) | 0 | 0 | 1.000 | 69 official / 76 deterministic |
| Model window moved (by at most 0.003 mm) | 22 (4) | 22 (all, at both ED and ES) | 69 | 0.996 | 0 |

- Every comparison in which the window moved differed at both reference frames. Where the window was unchanged, differences
  were confined to 1-2 non-reference frames.
- All measurement variation came from the 4 pairs in which some repeat's window moved: in the other 9 pairs every volume, EF
  and mass range was 0. In the 4 pairs: LV EF range up to 0.16, RV EF 0.27 points; LV EDV 0.40, RV EDV 0.43, RV ESV 0.44
  ml; LV mass 0.40 g (EF changed in 4 of 4 pairs).
- Interpretation: on this machine, run-to-run variation reaches the measured frames through tiny pass-2 window moves, which
  re-sample the whole input. This is an observation on 4 selected pairs, not a mechanism test. The observed maxima are not
  tolerances.

## T35: literature (non-systematic, abstracts only)

See `docs/literature_stability_T35.md`: 31 logged query rows (33 queries; one row groups three look-ups) and 27 papers with identifiers. Four PubMed records were re-checked
independently. Already published, so to be cited: CNN shift variance; test-time augmentation as an uncertainty estimate;
uncertainty-based and other automated cardiac segmentation QC; basal-slice dominance of RV variability for human readers;
training-time non-determinism. Not found in this search, which is not evidence of novelty: EF instability under crop shifts of
released cardiac checkpoints; slice-count rounding at resampling boundaries; perturbation instability evaluated against
volume or EF error in cine MRI (closest: an echocardiography study). Proceedings (MICCAI, STACOM, MIDL) and full texts are
still to be searched and read before any novelty wording.

## T36: reference-independent instability measures (specification)

`docs/instability_measures_spec_T36.md`, committed (dbc342e) before any evaluation. The measures:
- S1: crop-shift EF instability, automatic phases;
- S2: crop-shift EDV instability;
- S3: interpolation EF instability;
- S4: seed SD of EF;
- S5: range of the three family EFs;
- S6: crop-shift mask instability (secondary, dataset frames);
- S1r: S1 at dataset frames (secondary).

How they are built:
- Inputs are predictions only. An explicit allow-list drops every reference column, and a test checks that changing reference
  values cannot change a measure.
- ED/ES are chosen automatically from the predicted LV volume curve. The dataset's frame numbers are used only for the
  secondary measures.
- Patient value = mean over seeds, defined with at least 2 of 3 seeds. Crop measures need all four shifts. Undefined values are
  never set to zero.

Build (saved T10 predictions, 540 files, no inference):
- every measure was defined for all 10 patients in every group;
- the automatic ED or ES frame changed in 53-66 of the 120 shift conditions per family, so S1 partly measures how stable the
  phase choice is;
- crop EF instability (S1) median per group: LV 0.6-0.8 EF points, RV 2.4-4.4 EF points;
- no patient value of S1 fell below the 0.27-point noise floor.

## T37: instability against expert-reference error (descriptive)

Spearman rank correlation per family x ventricle (n = 10 patients each) between each measure and the seed-averaged baseline
absolute error (EF; EDV for S2). Positive = more instability goes with more error.

| Measure | Groups with rho > 0 (of 6) | rho range | Groups where >= 2 of the top-3 unstable are top-3 in error |
|---|---|---|---|
| S1 crop EF (automatic phases) | 6 | 0.22 to 0.90 | 4 |
| S1r crop EF (dataset frames) | 6 | 0.26 to 0.73 | 2 |
| S2 crop EDV | 6 | 0.05 to 0.72 | 1 |
| S6 crop mask (1 - Dice) | 6 | 0.05 to 0.83 | 5 |
| S3 interpolation EF | 4 | -0.49 to 0.85 | 2 |
| S4 seed SD EF | 5 | -0.05 to 0.76 | 3 |
| S5 family range EF (2 groups: LV, RV) | 2 | 0.84 to 0.92 | 1 |

- For the RV, crop EF instability (S1) correlated with EF error at rho 0.82 (ACDC), 0.90 (M&Ms) and 0.52 (M&Ms-2).
- Per-group 95% bootstrap intervals over patients (a display added in T39, not prespecified) are wide. Several include zero,
  for example LV S1 for ACDC, -0.61 to 0.74.
- Against the prespecified "count against" rule (correlations near zero or negative in most groups for S1-S3), the crop
  measures do not count against the idea, and interpolation (S3) is mixed.

Interpretation and limits:
- S4 and S5 are partly positive by arithmetic: when the three predictions spread widely, their average distance from any
  reference value is bounded below by that spread. Their correlation with error is therefore not evidence of a warning signal.
- The same ten patients appear in all 38 correlations; none is corrected for multiplicity; they are not independent.
- These patients were examined while the idea was formed (T25), so the pattern is hypothesis-generating. Testing it would need
  the 40 untouched patients, the T36 specification frozen, and a separate decision by the research lead.
- Correlation is not a threshold. No cut-off, sensitivity or clinical use follows from it.
