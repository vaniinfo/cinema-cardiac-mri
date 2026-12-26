# Rapid literature review: AI ventricular volumetry on cine MRI, and where our CineMA work fits

Date: 2026-12-25. Scope: a rapid (not systematic) review by one reviewer (AI assistant), from PubMed searches plus the CineMA
preprint's HTML full text. Most papers were judged from their abstracts only. Treat every "not found" as "not found in these
searches", not as "does not exist". Research prototype project; nothing here is clinically validated.

## 1. Question

Has anyone already (a) tested CineMA, unchanged, on routine clinical scans outside its training and test datasets, (b) compared
its volumes with clinical-report or expert values, especially for the right ventricle (RV) and the basal slices? What is already
known, so we do not claim something as new that is not?

## 2. How the search was done

PubMed (via the PubMed connector, 2026-12-25): "CineMA cardiac foundation model cine"; "CineMA[Title/Abstract]" with MR terms;
"foundation model cardiac magnetic resonance segmentation" (2024 on); "external validation deep learning cine cardiac MRI
segmentation ventricular volumes"; "multi-vendor multi-centre cardiac segmentation challenge"; "automated quality control cardiac
MRI segmentation deep learning"; "basal slice selection ventricular volume variability"; RV generalisability terms; plus citation
look-up of known landmark papers. Web: CineMA preprint (arXiv 2506.00679, HTML version). Not searched: Embase, Scopus, Google
Scholar forward citations, conference proceedings (MICCAI/STACOM), medRxiv. The published CineMA paper's full text could not be
retrieved (server error); its abstract was read via PubMed.

## 3. What the CineMA authors themselves showed

- Published: Fu et al., Communications Medicine 2026 ([doi:10.1038/s43856-026-01636-0](https://doi.org/10.1038/s43856-026-01636-0)).
  Abstract: pre-trained on 15 million cine images from 74,916 studies; evaluated on eight datasets; "approaches nnUNet performance in
  ventricle segmentation and ejection fraction estimation while achieving higher consistency across repeated scans".
  The earlier preprint wording was stronger ("consistently outperformed" CNNs); the peer-reviewed claim is "approaches".
- Preprint full text (arXiv 2506.00679, HTML):
  - Pre-training data: UK Biobank only ("pre-trained exclusively on cine CMR images from the UK Biobank").
  - Short-axis segmentation: fine-tuned and tested on held-out test splits of ACDC, M&Ms and M&Ms-2 (the same public datasets
    the checkpoints we use were fine-tuned on). No segmentation test on an unseen hospital or vendor was described.
  - Reported average errors on those test splits: volume 7.0 ml (LV), 10.4 ml (RV); EF 3.33 points (LV), 5.49 points (RV).
  - Out-of-distribution tests were LV EF only: Kaggle (440 scans; reference labels from the Kaggle test split, origin not
    described) and a scan-rescan set (206 scans; consistency, not accuracy). External LV EF mean absolute error 4.83 points.
  - No external test of RV volumes or RV EF, and no analysis of basal slices, was reported. Stated limitations include UK Biobank-only
    pre-training and computational cost; basal slices, RV-specific limits and prospective validation are not discussed.
- Independent use of CineMA found: one paper used CineMA's backbone to build a classifier separating hypertrophic cardiomyopathy
  from phenocopies (Guo et al., Magn Reson Imaging 2027, [doi:10.1016/j.mri.2026.110780](https://doi.org/10.1016/j.mri.2026.110780)).
  That is a different task (diagnosis, retrained), not a test of its volumes.

**Gap (as far as these searches show):** no independent study testing CineMA's released segmentation checkpoints, unchanged, on
routine clinical scans from another hospital or vendor, with RV volumes compared against clinical or expert values.

**Correction, same day (after checking a second, AI-assisted literature search).** My first pass missed independent uses of CineMA's weights:
- Jacob et al., JCMR 2025 ([doi:10.1016/j.jocmr.2025.101967](https://doi.org/10.1016/j.jocmr.2025.101967)) benchmarked their own
  foundation model against CineMA, using CineMA's publicly released fine-tuned SAX segmentation weights (per a web-search summary
  of the full text; the full text could not be opened here, so datasets and numbers are unverified).
- Cunge, "SV-Cine" (arXiv 2609.12997, Sep 2026) adapted CineMA for single-ventricle congenital heart disease. **This preprint has
  been withdrawn** (arXiv: the submitter "did not have the rights to agree to the license"). Do not cite it as evidence. A
  web-search summary said a released "CineMA MnM2" baseline had median RV Dice 0.00 in that population; unverified.
So "CineMA has never been independently tested" is false. The narrower gap stands: no study found that compares all three released
dataset-specific variants, unchanged, on the same routine adult clinical cohort against clinical-report values, LV and RV.
Also: Philips scanners are represented in the public fine-tuning data (M&Ms and M&Ms-2 are multi-vendor), so "never tested on
Philips" would be false too.

## 4. What is already well established (so not novel for us)

- Automated deep-learning volumetry can approach human inter-observer variability on large single-source data: UK Biobank,
  mean absolute difference 6.1 ml LV EDV, 8.5 ml RV EDV (Bai et al., JCMR 2018,
  [doi:10.1186/s12968-018-0471-x](https://doi.org/10.1186/s12968-018-0471-x)).
- Public challenge datasets and their messages: ACDC, "best methods faithfully reproduce the expert analysis" but failure scenarios
  remain (Bernard et al., IEEE TMI 2018, [doi:10.1109/TMI.2018.2837502](https://doi.org/10.1109/TMI.2018.2837502)); M&Ms,
  generalisation across centres and vendors is the open problem (Campello et al., IEEE TMI 2021,
  [doi:10.1109/TMI.2021.3090082](https://doi.org/10.1109/TMI.2021.3090082)); M&Ms-2, RV segmentation is challenging because of its
  "highly complex shape and ill-defined borders" (Martin-Isla et al., IEEE JBHI 2023,
  [doi:10.1109/JBHI.2023.3267857](https://doi.org/10.1109/JBHI.2023.3267857)).
- Training on varied vendors and centres improves external LV results (Tao et al., Radiology 2019,
  [doi:10.1148/radiol.2018180513](https://doi.org/10.1148/radiol.2018180513)).
- Basal and apical slice choice matters: SCMR post-processing recommendations (Schulz-Menger et al., JCMR 2020,
  [doi:10.1186/s12968-020-00610-6](https://doi.org/10.1186/s12968-020-00610-6)); an automated base-to-apex slice-range step
  changed deep-learning segmentation results on M&Ms-2 data (Priya et al., Acad Radiol 2024,
  [doi:10.1016/j.acra.2023.07.008](https://doi.org/10.1016/j.acra.2023.07.008)); human operators vary, and training reduces it
  (Karamitsos et al., JCMR 2007, [doi:10.1080/10976640701545073](https://doi.org/10.1080/10976640701545073)); common variations in
  practice change cvi42-based reference values (Farrant et al., Int J Cardiovasc Imaging 2025,
  [doi:10.1007/s10554-025-03370-5](https://doi.org/10.1007/s10554-025-03370-5)).
- Automatic quality control (QC) for segmentation exists: per-case quality prediction in UK Biobank (Robinson et al., JCMR 2019,
  [doi:10.1186/s12968-019-0523-x](https://doi.org/10.1186/s12968-019-0523-x)); a full pipeline with pre- and post-analysis QC
  (Ruijsink et al., JACC CVI 2020, [doi:10.1016/j.jcmg.2019.05.030](https://doi.org/10.1016/j.jcmg.2019.05.030)); nnU-Net with
  statistical and visual QC on 29,908 NAKO participants (Full et al., JCMR 2026,
  [doi:10.1016/j.jocmr.2025.101958](https://doi.org/10.1016/j.jocmr.2025.101958)).
- Other cardiac MRI foundation models exist: a DINO-trained ViT fine-tuned for nine CMR tasks (Jacob et al., JCMR 2025,
  [doi:10.1016/j.jocmr.2025.101967](https://doi.org/10.1016/j.jocmr.2025.101967)); a cine-adapted Segment Anything model tested on
  unseen datasets (Chen et al., JCMR 2025, [doi:10.1016/j.jocmr.2025.101909](https://doi.org/10.1016/j.jocmr.2025.101909)).

## 5. What this means for our project

Plausibly new (to be confirmed by a wider search; see the correction in section 3):
1. A head-to-head test of CineMA's three released dataset-specific short-axis checkpoints, unchanged, on the same routine
   clinical cohort from an independent institution, with LV and RV compared against clinical-report values, and failures reported
   case by case. Not "first independent test of CineMA" (Jacob 2025 used its weights).
2. Linking a reader's slice-level findings (basal slices) to the volume differences against the report.

Not new on their own (cite, don't claim): that deep learning approaches human variability; that the RV and the base are hardest;
that automatic QC flags are useful; that vendor/centre shift matters. Our contribution would be testing these known issues on a
new foundation model in an independent setting.

Honest limits: a small local clinical set is a pilot, not a validation study; report values are not contours; case-to-report
mappings must be confirmed by a person. A journal would expect expert contours or a larger, blinded reference.

## 6. Next steps (good tasks for a volunteer)

1. Read the published CineMA paper's full text and supplement; check what changed from the preprint (datasets, external tests).
2. Forward-citation search on the CineMA paper (Google Scholar "cited by"), plus medRxiv/arXiv for 2025-2026.
3. Search for external validations of other foundation or nnU-Net models on Philips clinical data with RV volumes.
4. Read the full texts of Priya 2024, Farrant 2025 and Full 2026 for how they handled basal slices and QC.
5. Keep a table: paper, model, data source/vendor, reference standard, LV/RV errors, base handling.

**Superseded for detail (2026-12-25, reassessment):** the verified source-by-source inventory is
`docs/literature_evidence_inventory.md`; use it rather than this first-pass review for citations and numbers.
