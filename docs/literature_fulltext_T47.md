# T47: full-text check of the priority T35 papers, plus a proceedings and preprint search

Date: 2026-12-27. Task T47 (approved by the research lead, 2026-12-27; completes proposal P-literature-fulltext).
Non-systematic. A delegated search agent ran the work. The assistant then re-checked the one preprint that matters most for
novelty (Iyer & Stough) against its arXiv abstract page. **Access level is stated for every paper.** A number from a paper
read only as an abstract, a search snippet or a machine summary is marked as such. Check every number against the PDF before
it goes into a manuscript.

## Access levels

| # | Paper | Identifiers | Venue / status | Access |
|---|---|---|---|---|
| 1 | Wang G et al. 2019, test-time augmentation for aleatoric uncertainty in segmentation | doi:10.1016/j.neucom.2019.01.103; PMID 31595105; PMC6783308 | Neurocomputing, journal | FULL TEXT (PMC) |
| 2 | Ng M et al. 2023, estimating uncertainty in neural networks for cardiac MRI segmentation: a benchmark study | doi:10.1109/TBME.2022.3232730; PMID 37015623; arXiv:2012.15772 | IEEE TBME, journal | arXiv v2 full text, read through a summarising tool; PubMed abstract |
| 3 | Sander J et al. 2020, automatic segmentation with detection of local segmentation failures in cardiac MRI | doi:10.1038/s41598-020-77733-4; PMID 33303782; PMC7729401 | Sci Rep, journal | FULL TEXT (PMC) |
| 4 | Ruijsink B et al. 2020, fully automated, quality-controlled cardiac analysis from CMR | doi:10.1016/j.jcmg.2019.05.030; PMID 31326477; PMC7060799 | JACC CVI, journal | FULL TEXT (PMC) |
| 5 | Zhang X et al. 2022, echocardiography segmentation generalizability and uncertainty-based QC | doi:10.1007/s10554-022-02554-7; PMID 35201510 | Int J Cardiovasc Imaging, journal | ABSTRACT ONLY (no open full text) |
| 6 | Robinson R et al. 2019, automated quality control in image segmentation (UK Biobank CMR) | PMID 30866968; PMC6416857 | JCMR, journal | FULL TEXT (PMC) |
| 7 | Mehrtash A et al. 2020, confidence calibration and predictive uncertainty for medical image segmentation | PMID 32746129; PMC7704933 | IEEE TMI, journal | FULL TEXT (PMC) |
| 8 | Fournel J et al. 2021, cardiac MRI segmentation quality control | PMID 34455223 | Med Image Anal, journal | ABSTRACT ONLY |
| 9 | Full PM et al. 2026, NAKO cardiac MRI segmentation and QC | PMID 40946969; PMC13265423 | JCMR, journal | FULL TEXT (PMC) |
| 10 | Ayhan MS, Berens P 2018, test-time data augmentation for heteroscedastic aleatoric uncertainty | OpenReview rJZz-knjz | MIDL 2018, conference | TITLE AND METADATA ONLY (automated fetch blocked) |
| 11 | Galati F, Zuluaga MA 2021, efficient model monitoring for QC in cardiac image segmentation | doi:10.1007/978-3-030-78710-3_11; arXiv:2104.05533 | FIMH 2021 (LNCS 12738), proceedings | FULL TEXT (PDF pages 5-9) |
| 12 | Iyer E, Stough JV 2026, shared errors across segmentation architectures limit the accuracy of automated ejection fraction | arXiv:2612.32263 (v1, 19 Dec 2026) | preprint, not peer reviewed | ABSTRACT PAGE (re-checked by the assistant) |
| 13 | Azulay A, Weiss Y 2019, why do deep convolutional networks generalize so poorly to small image transformations? | arXiv:1805.12177 | JMLR 20(184), journal | ABSTRACT PAGE |
| 14 | Zhang R 2019, making convolutional networks shift-invariant again | arXiv:1904.11486 | ICML 2019 (PMLR 97), proceedings | ABSTRACT PAGE |
| 15 | Renard F et al. 2020, variability and reproducibility in deep learning for medical image segmentation | doi:10.1038/s41598-020-69920-0; PMID 32792540 | Sci Rep, journal | SEARCH SNIPPET ONLY |

Snippet-only leads, **not to be cited until read**:
- arXiv:2408.05148 (floating-point non-associativity and inference non-determinism);
- arXiv:1907.02865 (anatomical plausibility, ACDC EF error);
- arXiv:1808.08578 (10 mm slice staircase effect);
- arXiv:2508.14952 (reconstruction uncertainty carried through to LVEF);
- arXiv:2502.12713 (echo contour uncertainty to EF);
- arXiv:2608.17357 (slice-position perturbation and EF error, reconstruction model).

Author names for some of these were not confirmed.

## What the full texts show (key points only)

- **Wang 2019.**
  - The test-time augmentation framework includes translation in theory. The experiments used only flip, rotation, scaling
    and intensity noise.
  - Structure-level uncertainty is the volume variation coefficient (SD/mean of the volume across augmented samples).
  - It was judged only against Dice and surface distance, on fetal brain MRI and BraTS. No cardiac data, no crops, no
    clinical measure.
- **Ng 2023.**
  - Compared Bayes by Backprop, Monte Carlo dropout, deep ensembles and stochastic segmentation networks. No test-time
    augmentation.
  - Perturbations were noise, blur and deformation, not shifts or crops.
  - Data: UK Biobank cine plus ACDC as a test set.
  - QC was judged against surface distance (ASSD), not EF or volume. Abstract (verified): reviewing 31-48% of flagged images
    brought poor segmentations down to 5%.
  - Correlations with ASSD were reported in a machine summary only. Unverified.
- **Sander 2020.**
  - Entropy and Monte Carlo dropout uncertainty guided the detection and correction of local failures on ACDC.
  - It reports EDV, EF and mass agreement before and after correction (Table 2).
  - The uncertainty is used to guide correction, not as a per-patient predictor of EF error.
  - In-plane resampling only; no through-plane resampling. No test-time augmentation.
- **Ruijsink 2020.** QC rules and classifiers on volume and strain curves (for example, LV-RV stroke volume differing by more
  than 10%). Error was a cardiologist's visual judgement. No uncertainty and no augmentation.
- **Robinson 2019, Mehrtash 2020, Galati 2021.**
  - Robinson and Mehrtash predict segmentation quality or calibrate confidence against Dice or Hausdorff distance.
  - Galati 2021 uses an autoencoder pseudo-reference and also predicts against Dice/Hausdorff distance, on ACDC.
  - None of them uses EF error as the target.
- **Full 2026 (NAKO).**
  - Outlier-based and visual QC on 29,908 participants. The time-volume curve was the best single discriminator.
  - Base/apex "fraying" from interpolation or partial volume is noted qualitatively.
  - No augmentation-based instability.
- **Iyer & Stough 2026 (preprint, abstract re-checked).** *Corrected 2026-12-27 by T55 (full text): the 0.93-0.96 range is for
  four architectures on echo; on ACDC MRI two architectures correlate at 0.715; the TTA MAE change was measured on echo; the
  AUROC 0.47 exists but is the direct-regression video network's TTA spread for wrong-side EF calls. See
  `docs/literature_competing_T55.md`.*
  - Errors of five segmentation architectures are highly correlated (per-study error correlation 0.93-0.96), which limits EF
    accuracy.
  - Test-time augmentation or dropout sampling changed a segmentation network's MAE by 0.11 points or less.
  - Data: EchoNet-Dynamic and CAMUS, plus ACDC cardiac MRI.
  - A search-engine summary attributed an AUROC of 0.47 for spread-based flagging to this paper. That number is **not** in
    the abstract and is UNVERIFIED.
  - Directly relevant to our observation that agreement between checkpoints is not accuracy.

## What this changes for us

1. **Must cite:**
   - CNN shift variance (Azulay & Weiss; Zhang R);
   - test-time augmentation as uncertainty (Ayhan & Berens, a classification paper; Wang 2019, segmentation);
   - uncertainty and QC in cardiac MRI segmentation (Ng; Robinson; Mehrtash; Galati; Fournel; Sander; Ruijsink; Full 2026);
   - ensemble uncertainty against volume/EF error in echo (Zhang X 2022);
   - correlated errors across segmentation models (Iyer & Stough, preprint, cited as such);
   - GPU non-determinism as a known reproducibility issue (Renard 2020: read the full text first).
2. **Not found in this search** (not evidence of novelty; Springer/MICCAI full-text coverage was limited):
   - [A] per-patient EF instability under small crop-window shifts for released cardiac checkpoints;
   - [B] slice-count rounding and part-zero / edge-copy planes when resampling cine stacks to 10 mm;
   - [C] perturbation instability judged against EF or volume error (not Dice) in cine MRI in peer-reviewed work. Closest:
     Sander 2020 (correction), Zhang X 2022 (echo, ensembles), Iyer & Stough (preprint, mainly echo).
3. **Tempering.** Iyer & Stough report that test-time augmentation barely changes EF error, and that segmentation models
   share their errors. That fits our T44 result: correlations fall when score and outcome come from different checkpoints.
   Any claim that perturbation instability flags EF error needs held-out evidence and a comparison with simple baselines.
   Pilot data cannot provide that.

## Searches (all 2026-12-27)

| Tool | Query |
|---|---|
| PubMed | cardiac MRI segmentation test-time augmentation uncertainty (0 hits) |
| PubMed | cine MRI deep learning segmentation robustness perturbation ejection fraction variability (0 hits) |
| PubMed | Renard variability and reproducibility deep learning medical image segmentation (PMID 32792540) |
| Web, restricted to arxiv / Springer / PMLR / OpenReview | test-time augmentation uncertainty cardiac MRI segmentation ejection fraction error quality control |
| same | robustness cardiac segmentation deep learning translation cropping shift equivariance short-axis |
| same | cardiac MRI segmentation adversarial or spatial perturbation robustness benchmark ACDC M&Ms clinical indices volume |
| same | resampling short-axis cine stack slice spacing interpolation deep learning segmentation volume error number of slices |
| Web | cardiac MRI segmentation uncertainty clinical measures volume ejection fraction uncertainty estimation arxiv |
| Web | slice thickness through-plane resolution effect deep learning cardiac MRI left ventricular volume ejection fraction segmentation |
| Web | GPU non-determinism inference reproducibility deep learning medical imaging segmentation cuDNN |
| Web | title look-ups: Ng 2023 arXiv; Ayhan & Berens; Galati & Zuluaga; Azulay & Weiss; Zhang 2019 |
| PubMed full-text tool | PMC6783308, PMC7729401, PMC7060799, PMC6416857, PMC7704933, PMC13265423 |
| arXiv abstract page (assistant re-check) | arXiv:2612.32263 |

Not searched: Embase, IEEE Xplore full text, Google Scholar, systematic MICCAI/STACOM proceedings browsing.
