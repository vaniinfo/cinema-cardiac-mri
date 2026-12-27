# T35: literature on segmentation robustness, perturbation, resampling boundaries, uncertainty and automated cardiac QC

Date: 2026-12-27. Task T35 (approved by the research lead, 2026-12-27; replaces proposal P-stability-literature).
**Non-systematic search. Every paper below was examined as ABSTRACT ONLY** (PubMed records or arXiv abstract pages); no full
text was read in this pass, so methods details and numbers beyond the abstracts are not verified. Earlier verified sources are
in `docs/literature_evidence_inventory.md` (D1-D9 overlap with this list).

## How the search was done

- Tools: PubMed (search and record retrieval) and a web search restricted to arxiv.org for machine-learning preprints. Not
  searched: MICCAI / STACOM / MIDL proceedings, Google Scholar, IEEE Xplore, Embase. PubMed indexes few computer-science
  venues, so test-time augmentation and QC work published there is probably under-sampled.
- Spot check: the assistant re-retrieved four PubMed records independently (PMIDs 31595105, 37015623, 34455223, 35201510);
  title, journal, year and identifiers matched. One first-author initial was corrected (Zhang X, not Zhang J).

### Queries (all 2026-12-27; hits = PubMed total count)

| Topic | Tool | Query | Hits |
|---|---|---|---|
| Robustness | PubMed | cardiac MRI segmentation deep learning robustness perturbation | 2 (irrelevant) |
| Robustness | PubMed | cardiac MRI segmentation domain shift robustness | 15 |
| Robustness | PubMed | generalizability convolutional neural network segmentation cardiac MR images data augmentation | 1 |
| Robustness | PubMed | adversarial data augmentation cardiac MR segmentation robustness | 1 |
| Robustness | PubMed | deep learning segmentation sensitivity preprocessing cropping cardiac MRI | 0 |
| Robustness | web (arxiv.org) | why do deep convolutional networks generalize so poorly to small image transformations | n/a |
| Robustness | web (arxiv.org) | making convolutional networks shift-invariant again | n/a |
| Test-time augmentation | PubMed | test-time augmentation uncertainty medical image segmentation | 20 |
| Test-time augmentation | PubMed | test-time augmentation segmentation cardiac | 6 |
| Test-time augmentation | PubMed | test-time augmentation deep learning cell segmentation | 4 |
| Test-time augmentation | web (arxiv.org) | test-time augmentation uncertainty cardiac MRI segmentation quality control | n/a |
| Uncertainty | PubMed | uncertainty cardiac MRI segmentation ejection fraction error | 2 (irrelevant) |
| Uncertainty | PubMed | cardiac MRI segmentation uncertainty | 88 (first 25 screened) |
| Uncertainty | PubMed | uncertainty deep learning cardiac ejection fraction volume quality control cine | 0 |
| Uncertainty | PubMed | segmentation uncertainty clinical measurement error cardiac volumes | 5 |
| Uncertainty | PubMed | confidence calibration predictive uncertainty deep medical image segmentation | 18 |
| QC | PubMed | quality control cardiac magnetic resonance segmentation failure detection | 3 |
| QC | PubMed | cardiac segmentation uncertainty quality control deep learning | 3 |
| QC | PubMed | automated quality control cardiac MR segmentation | 14 |
| QC | PubMed | Fournel / Ruijsink / Galati Zuluaga targeted look-ups | 1 / 3 / 0 |
| Resampling, slice thickness | PubMed | slice thickness cine MRI ventricular volume deep learning segmentation | 3 |
| Resampling, slice thickness | PubMed | slice thickness gap cardiac magnetic resonance left ventricular volume accuracy | 1 |
| Resampling, slice thickness | PubMed | through-plane resolution anisotropic resampling cardiac segmentation | 0 |
| Resampling, slice thickness | PubMed | image resampling interpolation effect deep learning segmentation volume | 1 (brain, off-topic) |
| GPU non-determinism | PubMed | deep learning reproducibility nondeterminism GPU medical imaging | 0 |
| GPU non-determinism | PubMed | deep learning reproducibility GPU nondeterministic | 0 |
| GPU non-determinism | PubMed | variability and reproducibility in deep learning for medical image segmentation | 236 (first 10 screened) |
| GPU non-determinism | web (arxiv.org) | randomness in neural network training characterizing the impact of tooling nondeterminism GPU | n/a |
| Basal RV | PubMed | right ventricle basal slice segmentation deep learning variability | 1 |
| Basal RV | PubMed | right ventricular segmentation challenge cardiac MRI | 101 (first 10 screened) |
| Basal RV | PubMed | basal slice selection right ventricular volume cardiac magnetic resonance variability | 5 |

## Papers (abstract only; J = peer-reviewed journal, C = conference, P = preprint, R = review)

| # | Paper | Identifiers | Type | Key point (from the abstract) | Relevance |
|---|---|---|---|---|---|
| 1 | Azulay & Weiss 2019, JMLR 20(184) | arXiv:1805.12177 | J | Small translations or rescalings can change CNN outputs drastically; blamed on downsampling that ignores the sampling theorem; augmentation helps only partly. Not medical. | Shift instability is a known CNN property |
| 2 | Zhang R 2019, ICML | arXiv:1904.11486 | C | Downsampling makes CNNs shift-variant; anti-aliasing improves stability. Numbers not verified. Not medical. | As 1 |
| 3 | Chen C et al. 2020, Front Cardiovasc Med | doi:10.3389/fcvm.2020.00105; PMID 32714943 | J | UK Biobank-trained network with designed normalisation/augmentation; on ACDC Dice 0.90 LV, 0.81 MYO, 0.82 RV. | Robustness to domain shift |
| 4 | Campello et al. 2021, IEEE TMI (M&Ms) | doi:10.1109/TMI.2021.3090082; PMID 34138702 | J | 375 cases, 4 vendors; generalisation to unseen vendors remains open. | Robustness; RV |
| 5 | Martín-Isla et al. 2023, IEEE JBHI (M&Ms-2) | doi:10.1109/JBHI.2023.3267857; PMID 37067963 | J | RV segmentation is hard (shape, ill-defined borders). | Basal RV |
| 6 | Bernard et al. 2018, IEEE TMI (ACDC) | doi:10.1109/TMI.2018.2837502; PMID 29994302 | J | Best methods reached correlation 0.97 for clinical indices; failures remain. | Dataset reference |
| 7 | Wang G et al. 2019, Neurocomputing | doi:10.1016/j.neucom.2019.01.103; PMID 31595105 | J | Test-time augmentation (TTA) formulated as Monte Carlo sampling of transformations and noise; TTA uncertainty better than dropout alone (brain MRI, not cardiac). | Closest methodological ancestor of instability as a warning signal |
| 8 | Moshkov et al. 2020, Sci Rep | doi:10.1038/s41598-020-61808-3; PMID 32193485 | J | TTA improved accuracy (microscopy); used for accuracy, not QC. | TTA |
| 9 | Mehrtash et al. 2020, IEEE TMI | doi:10.1109/TMI.2020.3006437; PMID 32746129 | J | Networks overconfident; ensembling improves calibration; uncertainty used to predict segmentation quality (brain, heart, prostate). | Uncertainty |
| 10 | Ng M et al. 2023, IEEE TBME | doi:10.1109/TBME.2022.3232730; PMID 37015623 | J | Deep ensembles best; uncertainty correlated with segmentation accuracy; flagging 31-48% most uncertain reduced poor segmentations to 5% (vs 75-78% random review). | Uncertainty-based cardiac QC |
| 11 | Sander et al. 2020, Sci Rep | doi:10.1038/s41598-020-77733-4; PMID 33303782 | J | Uncertainty maps feed a detector of local failures (ACDC). | Cardiac QC |
| 12 | Robinson et al. 2019, JCMR | doi:10.1186/s12968-019-0523-x; PMID 30866968 | J | Reverse classification accuracy predicts Dice for QC. | Cardiac QC |
| 13 | Ruijsink et al. 2020, JACC CVI | doi:10.1016/j.jcmg.2019.05.030; PMID 31326477 | J | Pre- and post-analysis QC; sensitivity 95% for erroneous volume-derived outputs. | Plausibility QC for volumes |
| 14 | Fournel et al. 2021, Med Image Anal | doi:10.1016/j.media.2021.102213; PMID 34455223 | J | Slice- and volume-level QC predicting Dice (MAE 0.01-0.05); checked against cardiologists' scores in 1016 UK Biobank subjects. | Cardiac QC |
| 15 | Full et al. 2026, JCMR (NAKO) | doi:10.1016/j.jocmr.2025.101958; PMID 40946969 | J | 29,908 participants; time-volume curve outlier best single QC criterion (AUC 0.684); combined 0.748. | Cardiac QC |
| 16 | Tarroni et al. 2019, IEEE TMI | doi:10.1109/TMI.2018.2878509; PMID 30403623 | J | Image-quality (not segmentation) QC. | Adjacent |
| 17 | Albà et al. 2018, Med Image Anal | doi:10.1016/j.media.2017.10.001; PMID 29073531 | J | Large-scale CMR segmentation QC (no numbers read). | Cardiac QC |
| 18 | Puyol-Antón et al. 2020, JCMR | doi:10.1186/s12968-020-00650-y; PMID 32814579 | J | Uncertainty-based QC for T1 mapping (not cine). | Adjacent |
| 19 | Arega et al. 2023, Med Image Anal | doi:10.1016/j.media.2023.102773; PMID 36827870 | J | Uncertainty features gave QC AUC 0.927 (T1 mapping). | Adjacent |
| 20 | Arega et al. 2025, Comput Med Imaging Graph | doi:10.1016/j.compmedimag.2024.102476; PMID 39700904 | J | Post-hoc out-of-distribution detection for cine SAX segmentation, any pre-trained model. | Reference-free QC |
| 21 | Zhang X et al. 2022, Int J Cardiovasc Imaging | doi:10.1007/s10554-022-02554-7; PMID 35201510 | J | Echocardiography: removing high-uncertainty studies (14-71%) reduced volume/mass median absolute error by 6-10%. | One of few links from uncertainty to volume error (echo, not MRI) |
| 22 | Lin et al. 2026, Cardiovasc Eng Technol | doi:10.1007/s13239-026-00832-2; PMID 41941100 | J | AI uncertainty inversely related to Dice; human and AI uncertainty differ. | Uncertainty |
| 23 | Renard et al. 2020, Sci Rep | doi:10.1038/s41598-020-69920-0; PMID 32792540 | R | Sources of variability in DL segmentation; recommends reporting them. | Reproducibility |
| 24 | Zhuang et al. 2022 (venue unverified) | arXiv:2106.11872 | P/C | Tooling and GPU non-determinism in **training** barely changes top-line accuracy but affects subgroups; determinism can cost a lot of time. | Non-determinism (training, not inference) |
| 25 | Caudron et al. 2012, Acad Radiol | doi:10.1016/j.acra.2012.03.022; PMID 22608861 | J | Human readers: basal slice selection a main source of RV variability; RV variability 2-3 times LV. | Basal RV (human analogue) |
| 26 | Priya et al. 2024, Acad Radiol | doi:10.1016/j.acra.2023.07.008; PMID 37541826 | J | Slice-range classification before segmentation slightly raised RV Dice on M&Ms-2. | Basal slices |
| 27 | Farrant et al. 2025, Int J Cardiovasc Imaging | doi:10.1007/s10554-025-03370-5; PMID 40148709 | J | Inter-scan reproducibility improved when baseline scans guided basal slice selection (manual). | Basal slices (human) |

Seen but not checked for relevance: Childs 2011 JCMR (PMID 21834992); Tayebi Arasteh 2023 (PMID 37904806); Yalcinkaya and
Hasan papers on perfusion/T1 QC (PMIDs 39142567, 35634478). Not found or not verified: Ayhan & Berens 2018 (TTA, MIDL) and
Galati & Zuluaga; if cited later, they must be verified first.

## What this means for our claims

**Already published (cite, do not claim):**
- CNN outputs are not shift-invariant; small translations change predictions (1, 2).
- Test-time augmentation, i.e. running the model on transformed copies of the input, is an established uncertainty
  estimate (7), and uncertainty from ensembles, dropout or TTA correlates with segmentation error and supports cardiac QC
  triage (9-11, 22).
- Automated cardiac segmentation QC is a mature field (12-15, 17, 20).
- Basal slice choice dominates RV variability for human readers (25); the RV is the hardest structure in the public
  challenges (4-6).
- Training-time non-determinism and sources of variability in medical segmentation have been described (23, 24).

**Not found in this non-systematic search** (this is not evidence that nothing exists):
- Per-patient instability of RV EF under a 1 cm crop-window shift for released cardiac segmentation checkpoints.
- Slice-count rounding and resampling-boundary effects (the last native slice never reaching the model; zero-filled,
  copied or partly zero-filled edge slices) when stacks of 5 or 8 mm slices are resampled to 10 mm.
- Perturbation instability evaluated against expert-reference error in volumes or EF (rather than Dice) for cine MRI; the
  closest found is in echocardiography (21).
- Inference-time (not training-time) bit-level non-repeatability in medical segmentation.

**Limits on novelty statements.** Any manuscript wording stays "to our knowledge, in a non-systematic search". Before any
novelty claim the search must add MICCAI / STACOM / MIDL proceedings and a citation search, and the key papers (7, 10, 11,
13, 21) must be read in full text.
