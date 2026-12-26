# ACDC access options, provenance and outstanding permissions (task T19, 2026-12-26)

Desk research only. Nothing was downloaded and no retry loop was run (T08 stays paused by the lead's decision of 2026-12-26).
Choosing any route other than the official one is an open decision for the research lead (D-acdc-source).

## What we hold now, and where it came from

| Item | Source | Integrity record | Licence / terms |
|---|---|---|---|
| 10 pilot test patients (unchanged zips) | Official ACDC Girder server, `database/testing`, fetched 2026-11-29 | sha256 of each zip computed at every run (`input_verification` in run manifests); unpacked inputs verified file by file against the zips (T14) | CC BY-NC-SA 4.0; "strictly only non-commercial scientific research purposes"; mandatory citation of Bernard et al., IEEE TMI 2018 |
| `Info.cfg` of all 50 test patients | Same server, same day | Local copy; used only to apply the pre-registered selection rule | As above |
| Refined RV labels (Zhao 2024) | `gitlab.tudelft.nl/yidongzhao/rvot_seg` @24ab91d5 | File sha256 recorded by the lock code | **No licence file published**; use and publication permission unclear (D-refined-labels-permission). Results withheld. |
| Remaining 40 test patients | Not held | - | - |

The ACDC training set (patients 001-100) was never downloaded. The CineMA ACDC checkpoints were trained on it.

## Access routes considered

| Route | Status 2026-12-26 | Usable for the locked benchmark? |
|---|---|---|
| **Official server**: `humanheart-project.creatis.insa-lyon.fr/database` (Girder API; folder id given in CineMA's ACDC README) | Unreachable 2026-12-25 and on 6 attempts on 2026-12-26 09:09-09:36 (T08 log). The challenge information site on the same institution's servers (`www.creatis.insa-lyon.fr/Challenge/acdc/`) also timed out on one page read at about 12:35. | **Yes; the only route the protocol currently names.** Wait for it to return. |
| **Contact the data owners** (CREATIS, Université de Lyon; organisers listed on the challenge site and in Bernard et al. 2018) to report the outage or ask for another official route | Not done: contacting anyone needs the lead's approval | Yes, if the files they provide are the official release; integrity can be checked against the 10 pilot zips we already hold (same release, byte-identical members expected) |
| **Kaggle re-upload** (`kaggle.com/datasets/ipythonx/automated-cardiac-diagnosis`, uploader states it was downloaded from the official site) | Not verified: the page did not render for our reader; a search summary reports its licence field as "Open Database, Contents: (c) Original Authors", which does not match the official CC BY-NC-SA 4.0 terms | **Not without approval.** Unofficial mirror; provenance not verifiable; licence label inconsistent with the source. If ever approved, its pilot-patient members would have to be byte-identical to our official pilot zips, and that would still not prove the other 40 are unaltered. |
| **CineMA's preprocessed copy** (`huggingface.co/datasets/mathpluscode/ACDC`, CC BY-NC-SA 4.0) | Page read only | **No.** The page says images were resampled to 1 x 1 x 10 mm and "center cropped at the left ventricle mask center". Cropping from the expert mask feeds reference information into the model input, and the masks are resampled, not original. Our protocol needs native images and original masks. |
| Other processed derivatives (e.g. combined ACDC + M&Ms-2 sets on Hugging Face) | Seen in search results only | No, for the same reasons (processed, unofficial). |

## Provenance requirements for any future cohort data (for protocol v0.3)

1. Source named and approved before download; official server preferred.
2. Each patient archive kept unchanged; sha256 recorded at download (`SHA256SUMS.txt`) and fixed in the lock.
3. Unpacked inputs verified against those archives before inference, or freshly extracted into a new folder and verified (T14).
4. Licence and citation recorded with the data (`SOURCE*.md`); CC BY-NC-SA 4.0 allows non-commercial research use with
   attribution and share-alike; we do not redistribute the data.
5. No mixing of sources within the locked cohort without a recorded decision.

## Outstanding permissions and decisions

- **D-acdc-source**: wait for the official server, or approve contacting the owners, or approve a named alternative after a
  licence and integrity check.
- **D-refined-labels-permission**: no licence file is published with the refined RV labels; ask the authors before using them in
  any published result.
- Using the pilot zips for the geometry pilot (T10) is within the existing ACDC terms (non-commercial research, cited).

Sources consulted: CineMA ACDC README (pinned upstream commit, `cinema/data/acdc/README.md`); the Hugging Face dataset card for
`mathpluscode/ACDC`; web search results for ACDC mirrors (Kaggle page content not readable by our tool, so its licence field is
reported as unverified).
