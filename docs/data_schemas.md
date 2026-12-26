# Data schemas for the clinical-comparison workflow

The report-comparison scripts need three kinds of local input. None of them is in this repository. The folder `examples/`
holds fully synthetic versions (invented values, invented case keys Case91-Case94 / CASE_091-CASE_094) so the workflow can
be run and tested without clinical data. Regenerate them with `"$PY" -I examples/make_synthetic_examples.py`.

## 1. Local clinical configuration (JSON)

Location, in order of precedence: `--clinical-config <path>`; environment variable `CINEPIPE_CLINICAL_CONFIG`;
`private/local_config/clinical_config.json` (ignored by Git). Loaded by `cinepipe.local_config.load_clinical_config`.
Example: `examples/clinical_config.example.json`. Keys starting with `_` are comments.

| Key | Type | Used by | Meaning |
|---|---|---|---|
| `export` | string | `report_comparison.py` | Export folder name under `data/raw/` and `data/processed/` |
| `reports_file` | path | documentation | The report text file (passed with `--reports`) |
| `report_values_csv` | path | `clinical_eligibility.py` | Parsed report values (section 3) |
| `confirmed_linkage` | {report case: text} | all three | Report-to-scan matches confirmed by a person, with who/when |
| `exam_blockers` | {"CASE/series": [reasons]} | `clinical_eligibility.py` | Exam-level reasons a value cannot be primary |
| `multi_stack_patients` | [case] | `clinical_eligibility.py` | Exams with two candidate stacks (counted once, left out of summary 1) |
| `shared_report_exams` | [case] | `clinical_eligibility.py` | Exams sharing one report text (left out of summary 1) |
| `secondary_cases` | {case: reason} | `report_comparison_all.py` | Outside the primary set, fixed before any comparison |
| `report_exclusions` | [{report_case, ventricle, measure, reason}] | `report_comparison_all.py` | Report values excluded by a pre-set rule |
| `report_reading_notes` | {case number: [notes]} | `report_comparison.py` | Observations from reading report text (not arithmetic) |
| `case_mapping_note` | string | `report_comparison_all.py` | How report cases map to exams (manifest text) |
| `report_exclusion_rule_note` | string | `report_comparison_all.py` | Wording of the report-exclusion rule (manifest text) |
| `sheet_note` | string | `doctor_questions_docx.py` | Red note under the question-sheet title |
| `reader_cover_email` | string | `doctor_questions_docx.py` | Optional cover-email text written next to the sheet |

## 2. Clinical report text

Plain text, one block per report, each starting with a line `CaseNN` (optionally `3.CaseNN`). Only measurement lines and the
body-size line are parsed (`src/cinepipe/reports.py`); history, dates and free text are never extracted.

```
Case91
The indexed values were calculated based on a height of 180 cm and a weight of 80 kg for a BSA of 2.00 m2.
LV EDV = 150 ml
LV EDVi = 75 ml/m2
...
RV EF = 56 %
```

Recognised measures: `LV|RV` followed by `EDV, EDVi, ESV, ESVi, SV, EF, Mass, Massi, Mass indexed`. Weight in kg or lb.
Example: `examples/synthetic_reports.txt`.

## 3. Parsed report values (CSV)

Written by `scripts/report_comparison.py`; one row per report. Example: `examples/report_values.example.csv`.

`report_case, height_cm, weight_kg, weight_unit_printed, bsa_m2, contrast_given, lv_edv_ml, lv_edvi_ml_m2, lv_esv_ml,
lv_esvi_ml_m2, lv_sv_ml, lv_ef_percent, rv_edv_ml, rv_edvi_ml_m2, rv_esv_ml, rv_esvi_ml_m2, rv_sv_ml, rv_ef_percent, lv_mass_g,
lv_massi_g_m2, n_arithmetic_issues`. Empty cell = not recorded (never "normal"). Values are as printed; none corrected.

## 4. Model-versus-report comparison (CSV)

Written by `scripts/report_comparison_all.py` as `comparison_per_case.csv` (plus `summary_primary_cases.csv`), read by
`scripts/clinical_eligibility.py`. Example folder: `examples/comparison_example/`.

| Column | Meaning |
|---|---|
| `case`, `series`, `report_case` | Exam key, short-axis series number, report case |
| `case_set` | `primary` or `secondary` |
| `model` | `ACDC`, `M&Ms`, `M&Ms-2` (seed-0 checkpoints) |
| `ventricle`, `measure`, `unit` | `LV`/`RV`; `EDV`, `ESV`, `EF`, `Mass (exploratory)`; ml, %, g |
| `report`, `model_value`, `difference`, `difference_pct_of_report` | Report value, model value, model minus report |
| `status` | `included` or `excluded: <reason>` |
| `ed_frame`, `es_frame` | Frames chosen for that model and ventricle |
| `flags` | Model-side flags (coverage, stack) |

## 5. Try it on synthetic data

```bash
"$PY" -I scripts/clinical_eligibility.py --clinical-config examples/clinical_config.example.json \
    --comparison examples/comparison_example --out-root <an empty folder>
```

Expected: CASE_091 category A, CASE_092 category B (one inconsistent index), CASE_093 and CASE_094 category C. The same run is
an automated test (`tests/test_synthetic_workflow.py`).
