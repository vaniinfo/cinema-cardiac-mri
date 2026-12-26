# Literature evidence inventory (verified 2026-12-25)

Supersedes the evidence base of `docs/literature_review_2026-12-25.md` (kept as history; its section 3 correction still applies).
Built from three verification passes run on 2026-12-25 (PubMed/PMC full text, Europe PMC incl. supplementary files, OpenAlex,
Semantic Scholar, Crossref, arXiv HTML, publisher pages) plus the assistant's own spot check of CineMA Supplementary Table 7 and
the published "deployment strategy" paragraph. Not a systematic review. "Not found" means not found in these sources.

Legend. Status: PR = peer-reviewed, PP = preprint, CONF = conference, WD = withdrawn. Examined: FT = full text, ABS = abstract only,
SEC = secondary summary only (never treated as verified). Metrics: MAE = mean absolute error; MedAE = median absolute error;
bias = mean signed difference; SDdiff = SD of differences; LoA = 95% limits of agreement; CV = coefficient of variation;
ICC = intraclass correlation; r = Pearson correlation. pp = percentage points.

---

## A. CineMA and direct applications

### A1. Fu et al. 2026, Communications Medicine (CineMA, published)
- doi:10.1038/s43856-026-01636-0; PMID 42129472; PMC13396196. PR. Examined: FT + Supplementary Material + peer-review file + source data.
- Data (main Table 1): pre-training UK Biobank 74,916 studies (1.5T Siemens Aera). Fine-tuning: ACDC 150 (Siemens 1.5/3T; split
  90/10/50), M&Ms 375 (Siemens, **Philips Achieva 1.5T**, GE, Canon; 175/40/160), M&Ms-2 360 (**Philips Achieva 1.5T**, GE,
  Siemens; 160/40/160). External: Kaggle 397 (vendor N/A; LV volumes only), Rescan 206 (Siemens and Philips, 1.5/3T; LV only).
- Released SAX checkpoints: 3 datasets x 3 seeds = 9 (HF model card). Metrics in the paper are per dataset, averaged over seeds.
- Preprocessing: SAX resampled to 1 x 1 x 10 mm, 192 x 192, 16 slices (Methods). Volume = voxel count x voxel volume.
- Internal (Supp. Table 6, mean +- SD of absolute error, ED/ES frames from datasets): pooled LVEF MAE 3.55 +- 3.16, RVEF 5.56 +- 5.23 pp.
  Per variant LVEF/RVEF MAE: ACDC 2.23/3.82, M&Ms 4.08/5.87, M&Ms-2 3.52/5.85. Volumes (Supp. Table 5) RV 10.71, MYO 8.99, LV 7.52 ml.
  Myocardium as volume (ml), never mass (g).
- **External, per variant (Supp. Table 7; verified by the assistant in the extracted supplement text):**

  | Test | Fine-tuned on | LV vol MAE (ml) | LVEF MAE (pp) | LVEF CV (%) |
  |---|---|---|---|---|
  | Kaggle | ACDC | 13.68 +- 16.37 | 5.21 +- 4.00 | - |
  | Kaggle | M&Ms | 15.03 +- 17.38 | 3.83 +- 3.59 | - |
  | Kaggle | M&Ms-2 | 11.67 +- 15.47 | 3.77 +- 4.03 | - |
  | Rescan | ACDC | **34.58 +- 23.39** | **8.43 +- 6.25** | 9.79 |
  | Rescan | M&Ms | 10.09 +- 7.98 | 3.98 +- 3.91 | 7.39 |
  | Rescan | M&Ms-2 | 17.58 +- 9.54 | 3.95 +- 3.65 | 6.51 |
  | Kaggle+Rescan | all 9 models | 16.07 +- 16.97 | 4.65 +- 4.07 | 6.73 (Rescan) |

  The headline 4.65 pp and 6.73% are pooled over nine models. External tests used the segmentation models (LV only; LVEF from
  max/min LV volume), not the EF regression model. **No external RV, RVEF, myocardium or LV mass.**
- Deployment advice (Discussion, verified): "Practitioners should prioritise direct inference for short-axis segmentation using
  the M&Ms2 fine-tuned model ... Prediction stability can be further enhanced through model ensembling across different training
  seeds and datasets." Added at revision; not in the preprint, README or HF card. Ensembling suggested, not tested.
- Limitations stated: UKB-only pre-training; little benefit on LGE/T2; no myocarditis or valvular disease; compute cost; no
  multiple-comparison correction.
- Unreconciled oddities (source data): Kaggle labels 402 vs 397 in text; internal LVEF median 3.85 vs MAE 3.55.
- Relevance: defines what CineMA's own external evidence covers (LV, two datasets) and does not (RV, mass, clinical reports,
  clinician review).

### A2. Fu et al. 2025, arXiv:2506.00679 (preprint v1 2025-05-31, v2 2025-08-31). PP, FT (HTML).
- Internal LVEF/RVEF MAE 3.33/5.49 pp (bootstrap CIs); external LVEF MAE 4.83, CV 8.45%; Kaggle n = 440.
- Material differences to the published paper: nnUNet added (requested by a reviewer); claims softened ("outperforms CNNs" ->
  "approaches nnUNet"); numbers changed (above; per-variant Rescan ACDC 7.98 -> 8.43); CIs replaced by mean +- SD; deployment
  advice added; Kaggle 440 -> 397 (reason not stated).

### A3. Jacob et al. 2025, JCMR. doi:10.1016/j.jocmr.2025.101967; PMID 41046013; PMC12745146. PR, FT.
- Own DINO ViT-S/8 foundation model (UKB + 2 clinical centres, weights not released). Used CineMA's released fine-tuned SAX weights,
  "averaged across the three officially released model checkpoints (initialized with different random seeds)"; **dataset variant
  not stated**. Test: ACDC, 50 patients, ED/ES. Table 5 Dice: CineMA LV 0.927, MYO 0.875, RV 0.886; theirs 0.933/0.879/0.907.
  No volumes or EF.
- Difference from us: seed variability of one variant on public data, Dice only; we compare three dataset variants on clinical
  exams against report values.

### A4. Cunge 2026, "SV-Cine", arXiv:2609.12997. **WD** (removed by arXiv administrators: licence rights). ABS + SEC.
- Abstract: diagnosis-conditioned adaptation of CineMA for single-ventricle physiology. The claimed baseline "CineMA M&Ms-2, median
  Dice LV 0.75 / RV 0.00 / MYO 0.55" is **not verified** (only a blog reports RV 0.00; no source for 0.75 or 0.55; unchanged vs
  fine-tuned unknown). **Do not cite.**

### A5. Amirrajab et al. 2026, arXiv:2608.07291 (CMR-Multi challenge, MICCAI 2026). PP, FT.
- M&Ms-2 SAX checkpoint used as initialisation and **fine-tuned**. Validation set (n = 15 SAX): Dice 86.2% vs nnUNet 89.6%.
  CineMA segmentation-derived LVEF MAE 9.49 pp vs nnUNet 3.97 (n not stated). No RV, mass, clinician review.

### A6. Guo et al. 2026, arXiv:2612.36356 ("Does GPT-6.3 Astra end the era of task-specific models...?"). PP, FT.
- Released CineMA checkpoints "without further training"; variant and seed not stated. Private clinical cohort, 14 patients,
  380 volumes: Dice RV 0.716, MYO 0.784, LV 0.898 (Table 8); vendor not reported; no volumes/EF/mass.
- Closest existing example of unchanged released CineMA on a private clinical cohort (Dice only).

### A7. Other citing works (forward-citation search: OpenAlex 40, Semantic Scholar 14 + 17, Europe PMC 4, Crossref 6)
- Fine-tuned or encoder-only uses, not evaluations of the released SAX checkpoints: CineMR (2610.01166), MoViD (2606.04414),
  Med-DualLoRA (2603.10967), Pix2Rep-v2 (2609.01427), Risk Control (2612.35058), Heart-JEPA (2611.40012), Chagas ECG (2609.08582).
- Huang et al. 2026 J Imaging Inform Med (LVNC; doi:10.1007/s10278-026-01956-6): whether CineMA is included is not verified.
- **No study found** applying the released SAX checkpoints unchanged to routine clinical exams with RV volumes, RVEF or LV mass
  against clinical values, comparing the three dataset variants, with clinician slice review.

---

## B. External / clinical validation of AI ventricular volumetry

| ID | Paper | Status / examined | Data, vendor | Reference | Key verified results (location) | Overlap with us |
|---|---|---|---|---|---|---|
| B1 | Mariscal-Harana 2023, EHJ-DH, doi:10.1093/ehjdh/ztad044 | PR, FT (no supplement) | Train 2793 NHS; internal test 414 incl. **Philips Achieva 1.5/3T, Ingenia 1.5T**; external Duke, UKBB, ACDC, M&Ms, M&Ms-2 | Expert SCMR contours | MedAE (Table 3) internal: LVEDV 6.7 ml, LVESV 6.3, LVEF 3.4, LVM 8.9 g, RVEDV 8.5, RVESV 6.4, RVEF 4.2. QC flagged 6.6% internal, 7-15% external (Supp S4). Ground-truth review excluded ACDC/M&Ms/M&Ms-2 cases for missing basal slices and RV not reaching the pulmonary valve | All seven measures externally incl. Philips: already done (not CineMA). Public label conventions at base/RVOT documented |
| B2 | **Gionanidis 2026**, Diagnostics, doi:10.3390/diagnostics16233934, PMID 43174330 | PR, FT (no supplement) | ACDC 150 with original vs refined basal-RV labels (Zhao 2024); external M&Ms 320 (Philips 125) | Two label sets | Label refinement: RVEF -3.01 pp (LoA -12.76 to 6.74); abs change >5 pp in 63/150; category change at 45% in 18/150. Dice >= 0.90 yet dRVEF > 5 pp in 50/132. nnU-Net RVEF MAE 4.75 (original) vs 7.38 (refined). Disagreement flags: AUROC 0.43-0.58 (synchronised pairs), up to 0.73 (seeds/folds). External M&Ms RVEF MAE 6.71 | **Closest competitor.** Pre-empts: RV-convention effect on RVEF, "high Dice, wrong EF", ensemble disagreement as flag. Not covered: LV, mass, CineMA, clinical reports, Philips clinical data, dataset-variant disagreement |
| B3 | Bhuva 2019, Circ CVI, doi:10.1161/CIRCIMAGING.119.009214 | PR, partial FT | 110 patients, 5 UK centres, Siemens + Philips Achieva 3T, scan-rescan | Expert / trainee | LVEF scan-rescan CV: expert 6.1%, trainee 8.3%, automated 8.8%; minimal detectable change LVEF 8.7%, LVM 20 g. LV only | Likely CineMA's "Rescan" set (inference; check CineMA reference list). Human precision benchmark |
| B4 | **Hatipoglu 2022**, Int J Cardiovasc Imaging, doi:10.1007/s10554-022-02649-1 | PR, FT | 300 clinical exams, **Siemens 1.5T only** | **Values from clinical reports**; subset re-analysed (n = 20) | CV (Table 2): LVEF 6.5%, RVEF 13.1%, RVESVi 16.6%, LVMi 8.0%; ICC LVEF 0.946, RVEF 0.784. Study-level visual grade good/adequate/suboptimal 30/220/50. Errors: LVOT not included, wrong ED/ES, RVOT excluded / RA included | **Method precedent** for report-based validation + physician grading. Possible copy error in DCM row |
| B5 | Backhaus 2019, JCMR, doi:10.1186/s12968-019-0532-9 | PR, FT | 300 clinical, Siemens 1.5/3T | One expert, manual | Bias (SDdiff): LVEF -2.5 (5.9), RVEF 5.8 (9.6), ICC RVEF 0.72; worse with poor image quality; basal RV underestimated | High ICC hides large per-patient errors |
| B6 | **Wang 2022**, JACC CVI, doi:10.1016/j.jcmg.2021.08.011, PMID 34656471 | PR, FT (per one pass; ABS per another) | 200 consecutive, **Philips Achieva 1.5T** | **Clinical values from the medical record** (Medis; papillary in blood pool; LVOT/RVOT to valves) | 3 commercial AI tools: r LVEF 0.83-0.93, RVEF 0.59-0.68, LVM 0.75-0.85; EF error > 10 pp in LV 5-18%, RV 23-43%; AI tools disagreed with each other as much as with the reference | **Strong precedent for RQ1-like design** (Philips, report reference, multiple models, LV+RV+mass). Not CineMA, not public-dataset variants |
| B7 | Tao 2019, Radiology, doi:10.1148/radiol.2018180513 | PR, ABS | Same U-Net, 3 training sets, same 196-patient multivendor test | Expert | Most varied training set best | Closest "different training data, same external cohort" precedent (LV only) |
| B8 | Joy 2026, JCMR, doi:10.1016/j.jocmr.2025.102014 | PR, ABS | 1923 train; 4118 UKB | Two conventions | EF ~4% higher with trabecular vs rounded segmentation | LV convention effect |
| B9 | Zhao 2024, MICCAI, doi:10.1007/978-3-031-72114-4_40 | CONF, ABS | ACDC | Re-annotated RV base | Released refined ACDC RV-base labels | Public resource for a convention experiment |
| B10 | Lin Y 2026, QIMS, doi:10.21037/qims-2026-1-0364 | PR, ABS | 104 | Manual | LVEF 54.2 (papillary in blood) vs 58.3 (in myocardium) vs manual 60.0 | LV convention effect |
| B11 | Puyol-Anton 2025, Int J Cardiovasc Imaging, doi:10.1007/s10554-025-03596-3 | PR, FT | 359, Siemens | cvi42 SCMR consensus | LVEDV -4.48 / LVESV -3.28 ml -> LVEF +1.14; RVEDV -5.14 / RVESV +1.60 -> RVEF -2.48; "may either cancel out or accumulate"; most discrepancies basal | Clearest published illustration of error cancellation (RQ5) |
| B12 | Xu 2026 CorSeg-CineSAX, medRxiv doi:10.64898/2026.04.01.26349955 | PP, FT (one pass) | 2382 private + public | Manual | RVEF bias -18.0% attributed to LV-based phase selection | Supports choosing RV phases separately (we do) |

## C. Anatomy, conventions, measurement standards

| ID | Paper | Status / examined | Key verified content | Relevance |
|---|---|---|---|---|
| C1 | Ammann 2023, Front Cardiovasc Med, doi:10.3389/fcvm.2023.1118499 | PR, FT | 148 patients Siemens 1.5T; per-slice absolute volume error basal 4.2 +- 4.5 ml vs mid 0.9, apical 0.9 (Table 4); basal Dice 51.7%, RV basal Dice 33.4%; "repeated errors were made by all networks" | Base dominates volume error; architectures share errors |
| C2 | Marcus 1999, JCMR, doi:10.3109/10976649909080828 | PR, ABS | 57 healthy, 10 mm slices: with vs without the most basal slice EDV 134 vs 113 ml, EF 70 vs 64% | One basal slice at 10 mm moves EF ~6 pp |
| C3 | Schulz-Menger 2020 (SCMR), JCMR, doi:10.1186/s12968-020-00610-6 | PR (guideline), FT | ED/ES = largest/smallest LV blood volume, one phase for all slices; papillary muscles ideally myocardium, blood pool "acceptable" with matching reference ranges; LVOT included to aortic cusps; basal slice "Currently however, there is no expert consensus on which method to use"; RV "just up to, but not superior to" the pulmonary valve; RV trabeculae/papillary typically in volume; LV SV ~ RV SV "can be used to validate RV data" without shunt/regurgitation; long-axis correction of the AV plane recommended | Reference rules for RQ2; physiological check for RQ3 |
| C4 | ACDC / M&Ms / M&Ms-2 annotation rules | ACDC website quote (via search engine; site timed out) = SEC; M&Ms-2 Martin-Isla 2023 FT | ACDC: papillary muscles in cavity, "the infundibulum is not included in the right cavity". M&Ms (**verified 2026-12-25**, Campello 2021 IEEE TMI doi:10.1109/TMI.2021.3090082, NSF PAR full text, Sec. II-A): "we chose to apply the SOP that was already used by the ACDC challenge": (a) LV and RV cavities include papillary muscles; (b) no interpolation of MYO at the base; (c) RV larger at ED than ES; (d) "The RV does not include the pulmonary artery"; contours in cvi42. M&Ms-2: papillary in cavities, no basal myocardial interpolation, RV basal slice from the tricuspid annulus on the 4-chamber view | **None follows SCMR "RV up to the pulmonary valve"; ACDC explicitly excludes the RV outflow tract.** Testable explanation for RV differences at the base |
| C5 | Suinesiaputra 2015, JCMR, doi:10.1186/s12968-015-0170-9 | PR, FT | 15 cases (6 Philips), 7 core-lab readers: reader EDV bias -36.6 to +40.5 ml, EF -11.7 to +12.8 pp vs consensus; bias mostly from consistent contour position, not base/apex | Human convention spread; references disagree |
| C6 | JCMR 2013 Suppl P101, doi:10.1186/1532-429X-15-S1-P101 | Conference abstract, FT | 129 papers: basal criterion unspecified in 35%; ED50 cut-off excluded 5.4 +- 6.5 g LV mass | Reference standard itself varies |
| C7 | Swingen 2003, JMRI, doi:10.1002/jmri.10290 | PR, ABS | Basal-slice effect on ESV 25.0% (slice summation) vs 6.9% (3D model) | Geometry/reconstruction (RQ4) |
| C8 | O'Dell 2019, JAHA, doi:10.1161/JAHA.118.009124 | PR, partial FT | Ex-vivo: SAX summation LVV error ~10%, 3D surface < 2.5%; 8-10 mm slices increase partial volume | RQ4 background (non-AI) |

## D. Quality control and failure detection

| ID | Paper | Status / examined | Key verified content | Relevance to RQ3 |
|---|---|---|---|---|
| D1 | Robinson 2019, JCMR, doi:10.1186/s12968-019-0523-x | PR, FT | Reverse classification accuracy; predicts Dice; 95-99% accuracy classifying good/poor (mostly simulated failures), UKB only | Ground-truth-free QC baseline; not volume/EF |
| D2 | Sander 2020, Sci Rep, doi:10.1038/s41598-020-77733-4 | PR, FT | Uncertainty maps + detector, ACDC; slice-level average precision 67-87%; correction improved EF modestly | Single-model uncertainty |
| D3 | Ruijsink 2020, JACC CVI, doi:10.1016/j.jcmg.2019.05.030 | PR, FT | QC rules: LV vs RV SV > 10%, first/last phase volume > 10%, missing slices, LAX/SAX coverage, curve classifiers; sensitivity 95%, specificity 83% (n = 700 UKB) | Physiological/coverage QC already exists |
| D4 | Ng 2023, IEEE TBME, doi:10.1109/TBME.2022.3232730 | PR, ABS | Deep ensembles best uncertainty; reviewing top 31-48% uncertain cut poor segmentations to 5% | Ensemble disagreement works (same-data ensembles, Dice) |
| D5 | Full 2026 (NAKO), JCMR, doi:10.1016/j.jocmr.2025.101958 | PR, ABS | 29,908; time-volume curve best single QC criterion AUC 0.684; combined 0.748 | Consistency checks only modest |
| D6 | Lin 2026, Cardiovasc Eng Technol, doi:10.1007/s13239-026-00832-2 | PR, ABS | 483 scans; AI uncertainty inversely related to Dice (no number in abstract); does not evaluate CineMA | Low-moderate |
| D7 | Rumman 2026, Proc SPIE, doi:10.1117/12.3087524 | CONF, SEC only | SAM/SAM2 + nnU-Net fusion; CineMA not mentioned in available text | Low |
| D8 | Iyer & Stough 2026, arXiv:2612.32263 | PP, ABS | Five architectures' EF errors correlated r 0.93-0.96 (echo); weaker in MRI | Agreement is not accuracy |
| D9 | Fournel 2021, Med Image Anal, doi:10.1016/j.media.2021.102213 | SEC only | Slice + volume QC | Not verified |

## E. Human and software variability (benchmarks for "acceptable" error)

| ID | Paper | Status / examined | Key verified content |
|---|---|---|---|
| E1 | Zange 2019, JCMR, doi:10.1186/s12968-019-0522-y | PR, FT | **Not inter-observer**: one reader, three software packages, LV only; intra-observer EF bias +- SD -0.2 +- 2.4 / -0.5 +- 2.7 / 0.5 +- 1.6 %; packages equivalent |
| E2 | Gnanappa 2018, Heart Lung Circ, doi:10.1016/j.hlc.2017.04.017 | PR, ABS | Repaired tetralogy, 2 expert observers: CV RVEDV 2.9%, RVESV 8%, RVEF 3.4%; possible typo in LoA; congenital core-lab, not a general benchmark |
| E3 | Bai 2018, JCMR, doi:10.1186/s12968-018-0471-x | PR, ABS | UKB: AI vs manual mean absolute difference LVEDV 6.1, LVESV 5.3, LVM 6.9 g, RVEDV 8.5, RVESV 7.2 ml |
| E4 | Bhuva 2019 (B3), Suinesiaputra 2015 (C5) | see above | Scan-rescan and multi-reader spread |

## Not retrieved / still to check
- Gionanidis Supp. Table S10 (Philips-specific RVEF MAE) and their STACOM 2026 "Silent failures of RVEF" paper (no DOI found).
- CineMA reference list: confirm Rescan = Bhuva 2019 data and Kaggle = 2015 Data Science Bowl.
- Which CineMA variant Jacob 2025 and Guo 2026 used.
- ~~M&Ms paper SOP text~~ resolved 2026-12-25 (quote verified; see the additions below). Still open: the full SOP documents of
  ACDC and M&Ms (only a quoted snippet of the ACDC SOP has been read).
- Huang 2026 LVNC: whether CineMA was included.

## Additions and corrections, 2026-12-25 (second pass, Phase A of the approved plan)

- **SV-Cine (A4), withdrawal checked on arXiv 2026-12-25:** https://arxiv.org/abs/2609.12997. v1 submitted 11 Sep 2026; page marks
  it withdrawn and carries the admin note "This version has been removed by arXiv administrators" because "the submitter did not
  have the rights to agree to the license at the time of submission". No withdrawal date shown; no PDF available. Excluded from
  all evidence and novelty statements; this note is kept as history.
- **Guo 2026 (A6), full reference:** Guo B, Zhang G, Zhou Y, Gu D, Han J, Xu W, Axel L, Metaxas D. "Does GPT-6.3 Astra End the Era
  of Task-Specific Models in Medical Imaging? An Empirical Study Across Multiple Tasks and Datasets." arXiv:2612.36356v1 (cs.CV),
  22 Dec 2026, doi:10.48550/arXiv.2612.36356 (arXiv DOI); preprint, not peer reviewed; no journal reference. CineMA cited as the
  2025 preprint (arXiv:2506.00679). Use: released checkpoints "without further training" (general statement for all baselines,
  Sec. 3.3); variant, seed, preprocessing not stated. Endpoints: Dice only. Table 6: ACDC, CineMA Dice 0.863 (mean; newly noted).
  Table 8: private cine cohort (14 patients, 380 volumes, all 20-30 phases; vendor, field strength and annotators not stated):
  RV 0.716, MYO 0.784, LV 0.898, mean 0.799.
- **CineMA supplement re-checked (Supp. Table 7):** numbers in A1 confirmed. Seeds: Methods "we trained the model three times using
  different random seeds"; "Metrics were calculated per trained model using predictions averaged across random seeds". For the
  per-dataset rows, the result is therefore that of seed-averaged predictions; **no per-seed results are published**. The pooled
  rows are "calculated across nine models". Noted: on Rescan, ACDC fine-tuned CineMA (34.58 ml) was worse than CineMA trained from
  random initialisation (24.29 ml) and nnU-Net (17.17 ml) on ACDC; so the ACDC result is not a CineMA-only effect.
- **Refined RV labels (B9):** released at https://gitlab.tudelft.nl/yidongzhao/rvot_seg (commit 24ab91d5, 22 Oct 2024; one zip,
  labelsTr 100 + labelsTs 50 patients, ED and ES). No licence file; README asks for citation. Derived from ACDC (CC BY-NC-SA 4.0).
- **Reconciliation:** (1) "convention inheritance" between CineMA families cannot rest on different written SOPs: ACDC, M&Ms and
  M&Ms-2 state the same SOP (M&Ms-2 adds long-axis-guided basal RV slice). Differences between families can still come from how
  the SOP was applied (annotators, centres, LAX guidance), population and scanners. The contrast that is a real convention contrast
  is ACDC/M&Ms SOP (no pulmonary artery, no infundibulum) vs SCMR 2020 (RV up to the pulmonary valve) and vs Zhao's refined RVOT
  labels. (2) Jacob 2025 (Dice LV 0.927 / RV 0.886) and Guo 2026 (ACDC mean 0.863) report different CineMA Dice on ACDC; neither
  states the variant, and averaging conventions differ: not comparable, not a contradiction to resolve.
- **Verified vs interpretation:** everything above with a URL/DOI and quoted text is verified from the primary source; statements
  about why families differ are interpretation.

