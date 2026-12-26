# Independent evaluation of the CineMA foundation model for cardiac cine MRI

**Research prototype. Not clinically validated. Not approved for diagnostic or clinical use.**

This repository contains the code, protocols and public-data experiments of an independent research project that evaluates
the released short-axis segmentation models of [CineMA](https://github.com/mathpluscode/CineMA), a foundation model for cine
cardiac MRI developed by Fu et al. (2026). We did not develop CineMA. We use its released weights unchanged and study how
they behave, where their measurements go wrong, and why.

---

## 1. Motivation

Cine cardiac MRI is the reference imaging method for measuring the size and pumping function of the heart's two main
chambers. A cardiologist or radiologist outlines the left ventricle (LV), right ventricle (RV) and LV muscle (myocardium) on
a stack of short-axis slices at the fullest point of the heartbeat (end-diastole, ED) and the emptiest point (end-systole,
ES). From these outlines come:

- **end-diastolic and end-systolic volume (EDV, ESV)**: how much blood the chamber holds when full and when emptied;
- **stroke volume (SV = EDV - ESV)**: how much it pumps per beat;
- **ejection fraction (EF = 100 x SV / EDV)**: the share of blood pumped out per beat;
- **LV mass**: myocardial volume x 1.05 g/ml.

Manual outlining is slow and varies between readers, especially at the top of the heart near the valves (the "base") and
for the RV. AI models can draw these outlines in seconds. Foundation models such as CineMA are pre-trained on very large
image collections and then fine-tuned for specific tasks, and are released publicly. Before anyone relies on such a model,
we need independent evidence of how it behaves on data it was not developed on, for the LV and the RV, and of the
anatomical reasons behind its errors.

## 2. Research questions

| | Question |
|---|---|
| RQ1 | How closely do the three released CineMA short-axis models agree with clinically reported LV and RV measurements when applied without further training to independent routine examinations? |
| RQ2 | Where do the disagreements come from: basal-slice inclusion, RV outflow tract, ED/ES frame choice, apical slices, or slice-spacing resampling? |
| RQ3 | Can disagreement between models and simple coverage flags identify unreliable results? (deferred until enough cases exist) |
| RQ4 | How much do measurements change because the model works on a 10 mm slice grid while clinical stacks are often thinner? |
| RQ5 | How often do accurate-looking EF values hide anatomically wrong outlines (errors that cancel)? |
| T10 | How much do each model family's RV errors, and the family ranking, change when the RV reference changes from the original ACDC masks to RVOT-inclusive refined masks? (The three training datasets share one written annotation SOP, so this measures reference sensitivity, not learned conventions.) |

Details, novelty reasoning and claims we deliberately avoid: [docs/research_topics.md](docs/research_topics.md),
[docs/novelty_matrix.md](docs/novelty_matrix.md).

## 3. CineMA: model overview

- **Architecture and pre-training** (from the authors' code and paper): a convolutional vision-transformer backbone
  (`ConvViT` in the upstream code) pre-trained by masked-autoencoder self-supervision on UK Biobank cine MRI (74,916
  studies), then fine-tuned for downstream tasks (Fu et al., 2026).
- **Segmentation task used here:** short-axis (SAX) segmentation into 4 labels: 0 background, 1 RV, 2 myocardium, 3 LV.
  Input: one 3D frame at a time, resampled to 1.0 x 1.0 x 10.0 mm, 192 x 192 x 16 voxels, per-frame min-max intensity scaling.
- **Three fine-tuning datasets, nine released checkpoints.** The authors fine-tuned the SAX segmentation model separately on
  three public datasets, each with three random seeds:

| Family | Fine-tuning dataset | Checkpoints |
|---|---|---|
| ACDC | ACDC challenge (Bernard et al., 2018): 150 patients, one centre, Siemens 1.5/3 T | `acdc_sax_0`, `acdc_sax_1`, `acdc_sax_2` |
| M&Ms | M&Ms challenge (Campello et al., 2021): multi-centre, multi-vendor | `mnms_sax_0`, `mnms_sax_1`, `mnms_sax_2` |
| M&Ms-2 | M&Ms-2 challenge (Martin-Isla et al., 2023): multi-centre, multi-vendor | `mnms2_sax_0`, `mnms2_sax_1`, `mnms2_sax_2` |

- **Provenance controls in this repository:** weights are downloaded from Hugging Face `mathpluscode/CineMA` at a pinned
  revision and verified by SHA-256 before use (`configs/seg_*_sax_*.yaml`); a mismatch aborts. Weights are **not** stored in
  this repository.
- **Known limits of the published evaluation** (verified in the paper and supplement): the external test reported LV
  volumes and EF only, mostly pooled across all nine checkpoints. RV and mass on external data were not reported.

## 4. Biventricular segmentation and functional measurements

`src/cinepipe` converts a short-axis cine stack, segments every cardiac phase with a chosen checkpoint and measures:

- LV and RV EDV, ESV, SV and EF, **separately**; LV mass (exploratory);
- ED and ES chosen per model and ventricle as the frames of largest and smallest cavity volume, recorded with the result;
- volumes integrated on the grid the mask lives on (the model's 1 x 1 x 10 mm grid), using geometry verified from DICOM;
- flags instead of whole-heart values when a stack is incomplete, inconsistent or the outline reaches the end of the stack.

It also produces synchronized original-cine and overlay videos and short, picture-based question sheets for clinician
review. Segmentation-derived EF is kept separate from CineMA's direct EF regression (not used here). Regional wall-motion or
strain analysis is **not** provided: regional correspondence has not been established.

## 5. Research workflow

```
 public data (ACDC)                      local clinical data (never leaves the research machine)
       |                                         |
 download + verify licence/hash          DICOM inventory (header only, identifiers hashed)
       |                                         |
 nine pinned checkpoints  ------------>  convert SAX stack with verified geometry
       |                                         |
 segment all phases (model grid 1x1x10 mm, no training, no fine-tuning)
       |                                         |
 metrics vs expert masks:                volumes / EF vs clinical report values (numerical agreement only)
 Dice, surface distance,                 reference categories A/B/C; eligibility rules
 EF and volume errors,                   blinded physician slice review (designed, not started)
 RV reference sensitivity (orig. vs refined)     |
       |                                         |
       +----------->  error attribution: base, RV outflow tract, phase choice, resampling  <-----+
```

Every run writes a new timestamped folder with a `manifest.json` (model revision, checkpoint hash, preprocessing,
parameters, inputs, outputs). Earlier runs are never overwritten.

## 6. Public datasets and how to obtain them

Datasets are **not** redistributed here. Obtain them from the official sources and respect their terms.

| Dataset | Use here | Official source | Terms (as stated by the source; check before use) |
|---|---|---|---|
| ACDC | Test patients 101-150 (held out from all three families by the authors' split code) | Human Heart Project database, University of Lyon (https://humanheart-project.creatis.insa-lyon.fr/database/) | CC BY-NC-SA 4.0, non-commercial scientific research only, citation required |
| ACDC refined RV labels | Alternative, RVOT-inclusive RV reference (Zhao et al., 2024) | Authors' repository (gitlab.tudelft.nl/yidongzhao/rvot_seg) | No licence file published: obtain from the authors' repository; do not redistribute |
| CineMA weights | Inference only | https://huggingface.co/mathpluscode/CineMA | As stated on the model card |
| M&Ms, M&Ms-2 | Not used yet | Official challenge websites | To be checked before use |

`scripts/fetch_acdc_testing.py` downloads the ACDC test patients unchanged and records SHA-256 checksums.

## 7. Repository structure

```
automation/     sanitized machine-readable project status and a checkpoint-report template (for external research tools)
configs/        checkpoint configs (pinned revision + SHA-256), dependency constraints
docs/           methodology, measurement rules, literature evidence, protocols, data schemas
examples/       synthetic example inputs (invented values) and their generator
scripts/        reproducible command-line steps (setup, inference, measurement, review, benchmarks, privacy check)
src/cinepipe/   library: DICOM inventory, conversion, preprocessing, segmentation, measurement, benchmark metrics
tests/          unit and end-to-end tests on synthetic data only
.githooks/      pre-commit privacy and secret check
data/ models/ runs/   placeholders only; data, weights and outputs are never committed
```

Not in the repository: `third_party/CineMA` (cloned at a pinned commit by the setup script), datasets, model weights, run
outputs, and a local-only `private/` layer that holds clinical information.

## 8. Installation and reproducibility

Tested on Windows 11 with Git Bash, Python 3.11, an NVIDIA RTX 3090 (24 GB). Requires `uv`; no Conda.

```bash
git clone https://github.com/vaniinfo/cinema-cardiac-mri.git
cd cinema-cardiac-mri
bash scripts/setup_env.sh        # creates .venv (Python 3.11), clones CineMA at the pinned commit, installs pinned deps
source scripts/env.sh            # sets PY, HF_HOME and caches inside the project
"$PY" -m pytest -q               # tests run on synthetic data; no private files needed
git config core.hooksPath .githooks   # enable the privacy pre-commit check
"$PY" scripts/run_phase1_sample.py    # one checkpoint on CineMA's bundled public sample
```

Public-data benchmark (after obtaining ACDC):

```bash
"$PY" -I scripts/public_reference_pilot.py
"$PY" -I scripts/public_benchmark.py --set pilot --reproduce runs/<ACDC pilot run>
"$PY" -I scripts/summarise_benchmark.py --run runs/<public_benchmark run>
```

The full 50-patient benchmark (`--set locked`) is refused by the code until its protocol
([docs/protocol_public_benchmark.md](docs/protocol_public_benchmark.md)) is approved and locked by hash.

Scripts that compare with clinical reports read a local configuration file; to try them without clinical data, use the
synthetic examples: see [docs/data_schemas.md](docs/data_schemas.md).

Step-by-step guide for external researchers (requirements, weights, datasets, reproducing each experiment, using your own
data, known installation issues): [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

## 9. Research status

**Completed**
- Installation and reproduction on CineMA's bundled sample.
- DICOM inventory, conversion, segmentation, measurement and video pipeline with geometry checks (synthetic-geometry tests).
- Guideline audit of our measurement code against SCMR and AHA recommendations ([docs/measurement_rules.md](docs/measurement_rules.md)).
- Ten-patient ACDC technical pilot with three checkpoints ([docs/public_reference_validation.md](docs/public_reference_validation.md)).
- Literature verification against primary sources ([docs/literature_evidence_inventory.md](docs/literature_evidence_inventory.md)).
- Nine-checkpoint pilot benchmark on the same ten ACDC patients against the original ACDC labels (exploratory). A comparison
  against the refined RV labels of Zhao et al. was also run; its results are withheld until usage permissions are clarified.
- Label-only geometry round trip (no model) on ACDC stacks and synthetic phantoms.

**Planned (not yet done)**
- Full 50-patient ACDC benchmark with all nine checkpoints under a locked protocol (blocked: data server unreachable).
- RV reference-sensitivity experiment at full size; controlled geometry experiments with the model (design revised, awaiting approval).
- Blinded physician review of model outlines (design only: [docs/physician_review_design.md](docs/physician_review_design.md)).
- Independent clinical evaluation (research objective): agreement with clinical report values and blinded expert review on
  routine examinations, analysed locally. No clinical data or results are published in this repository.

Current state and pending decisions: [STATUS.md](STATUS.md).

## 10. Limitations

- Public-data results come from ten ACDC patients; ACDC is in-domain for the ACDC family. These are implementation checks
  and hypotheses, not performance estimates.
- Agreement between checkpoints is not accuracy: they share an architecture and pre-training and can fail the same way.
- Clinical report values are a numerical reference, not contours; agreement with them is not contour accuracy.
- The model's 10 mm slice grid differs from many clinical stacks; restoring outlines to thinner slices is approximate.
- No basal-slice rule is imposed: published guidance states there is no consensus.
- No result in this repository is a clinical measurement or should be compared with normal ranges.

## 11. Clinical data privacy

- Patient images, reports, patient-level results, physician feedback and correspondence never enter this repository and
  are never uploaded to hosted demos, APIs or external services. They stay on the research machine in untracked folders.
- Code never prints or stores patient identifiers, dates or DICOM UIDs (UIDs are hashed); frames are grouped by geometry
  and timing, never by file name; raw data folders are read-only.
- Clinical linkage and exclusion rules are read from a local configuration file, not written into the code.
- `scripts/privacy_check.py` (run by the pre-commit hook) blocks restricted folders and file types, secrets, e-mail
  addresses, DICOM UIDs, absolute local paths and project-specific terms held in a local deny list.

## 12. Attribution and references

CineMA is the work of its authors. Please cite their paper when using it:

```bibtex
@article{fu2026development,
  title={Development and validation of a versatile foundation model for cine cardiac magnetic resonance image analysis},
  author={Fu, Yunguan and Bai, Wenjia and Yi, Weixi and Manisty, Charlotte and Bhuva, Anish N and Treibel, Thomas A and Moon, James C and Clarkson, Matthew J and Davies, Rhodri Huw and Hu, Yipeng},
  journal={Communications Medicine},
  year={2026},
  doi={10.1038/s43856-026-01636-0}
}
```

- CineMA code: https://github.com/mathpluscode/CineMA (MIT License, copyright Yunguan Fu). Weights:
  https://huggingface.co/mathpluscode/CineMA. Preprint: arXiv:2506.00679.
- ACDC: Bernard O, et al. IEEE Trans Med Imaging 2018. doi:10.1109/TMI.2018.2837502.
- M&Ms: Campello VM, et al. IEEE Trans Med Imaging 2021. doi:10.1109/TMI.2021.3090082.
- M&Ms-2: Martin-Isla C, et al. IEEE J Biomed Health Inform 2023. doi:10.1109/JBHI.2023.3267857.
- Refined ACDC RV labels: Zhao Y, et al. MICCAI 2024. doi:10.1007/978-3-031-72114-4_40.
- Post-processing and reporting guidance: SCMR 2020 post-processing recommendations and SCMR 2022 reporting
  recommendations (full references in [docs/measurement_rules.md](docs/measurement_rules.md)).
- Further sources: [docs/literature_evidence_inventory.md](docs/literature_evidence_inventory.md).

## Licence

No licence has been chosen yet for this repository's own code and documentation; until one is added, all rights are
reserved by the authors. Third-party code, model weights, datasets and annotations are not included and remain under their own
terms: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Do not redistribute them.
