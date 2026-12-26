# Third-party software, models and data

This repository contains only its own code and documentation. **It does not include or redistribute** CineMA's source code,
model weights, datasets, or third-party annotations. Each must be obtained from its official source under its own terms.
No licence has yet been chosen for this repository's own content (see README).

The terms below were recorded from the sources on the dates shown. They are a convenience summary, not legal advice:
check the current terms at the source before use.

## Model code and weights

| Item | Source | Terms | How this repository uses it |
|---|---|---|---|
| CineMA code | https://github.com/mathpluscode/CineMA, commit `c10daa1d93f0ea28d8b9ad9206b0f673d25805c1` | MIT License, copyright (c) 2025 Yunguan Fu (LICENSE file at that commit, checked 2026-12-26) | Cloned into `third_party/CineMA` by `scripts/setup_env.sh`; not committed; imported unchanged |
| CineMA weights (9 SAX segmentation checkpoints) | https://huggingface.co/mathpluscode/CineMA, revision `b1251ee50423bceeca84c080782fc3bc7756dea6` | As stated on the model card (MIT recorded 2026-12-25) | Downloaded at run time into `models/` (untracked); SHA-256 verified against `configs/seg_*_sax_*.yaml` |

Please cite the CineMA paper (README, section 12) when using CineMA.

## Datasets and annotations

| Item | Source | Terms | How this repository uses it |
|---|---|---|---|
| ACDC (Bernard et al., IEEE TMI 2018) | https://humanheart-project.creatis.insa-lyon.fr/database/ | CC BY-NC-SA 4.0; "free to use strictly only non-commercial scientific research purposes"; citation required (recorded 2026-11-29 from the source's licence terms) | Downloaded unchanged into `data/raw/` (untracked) by `scripts/fetch_acdc_testing.py`; only derived summary metrics appear in docs |
| Refined ACDC RV labels (Zhao et al., MICCAI 2024) | Authors' repository, gitlab.tudelft.nl/yidongzhao/rvot_seg (commit 24ab91d5) | **No licence file published** (checked 2026-12-25). Treat as all rights reserved: obtain from the authors' repository; do not redistribute | Kept untracked. **No results derived from them are published** until usage and publication permissions are clarified with the authors |
| M&Ms, M&Ms-2 | Official challenge websites | Not yet checked | Not used |
| CineMA bundled sample (`cinema/examples/data/acdc/sax_t.nii.gz`) | Inside the upstream repository | Distributed with CineMA; derived from ACDC (ACDC terms apply) | Read in place; not copied |

Derived figures that show ACDC images would be adaptations of the dataset and would fall under its ShareAlike,
non-commercial terms; none are committed.

## Python dependencies

Installed by `scripts/setup_env.sh` from public package indexes, never vendored. Main packages and their licences (PyMuPDF,
MONAI, torch, pydicom, python-docx, openpyxl and timm checked in the installed package metadata on 2026-12-26; the others as
generally published by their projects): PyTorch / torchvision (BSD-3-Clause), MONAI (Apache-2.0), NumPy, SciPy, pandas (BSD-3-Clause),
SimpleITK (Apache-2.0), pydicom (MIT), matplotlib (matplotlib licence, BSD-style), timm (Apache-2.0), safetensors and
huggingface-hub (Apache-2.0), imageio (BSD-2-Clause), python-docx (MIT), openpyxl (MIT). **PyMuPDF (`pymupdf`) is AGPL-3.0 or
commercial**: it is used only by `scripts/doctor_questions_docx.py` to add clickable tick boxes to a PDF, is installed
separately by each user, and is not distributed here. Full version list: `docs/environment-freeze.txt`.

## Published guidance quoted in documentation

`docs/measurement_rules.md` quotes short passages from the SCMR 2020 post-processing recommendations, the SCMR 2022 reporting
recommendations and the AHA 2002 segmentation statement, with citations, for commentary on our method. Before publishing a
paper or website based on these documents, confirm that each quotation is within the source's licence or fair-use limits.
