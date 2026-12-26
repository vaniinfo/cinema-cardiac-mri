"""Export the measurements of one finished case run to an Excel workbook.

Reads an existing run folder (masks, summary, per-phase volumes), adds exploratory derived
measurements (cinepipe.derived) and writes a NEW timestamped run folder. The source run is
not modified. Research prototype - not clinically validated.

    "$PY" -I scripts/export_measurements_xlsx.py --run runs/<case run folder>
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import SimpleITK as sitk  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from cinepipe import DISCLAIMER  # noqa: E402
from cinepipe.derived import (  # noqa: E402
    SECTOR_NAMES,
    cardiac_output_l_min,
    lv_dimensions,
    lv_mass_g,
    peak_rates_ml_s,
    regional_wall_thickening,
)
from cinepipe.measure import MYO, volumes_ml  # noqa: E402

EXISTING = "Produced by the pipeline run"
NEW = "New, exploratory (not compared with any reference)"
HEAD_FILL = PatternFill("solid", fgColor="DDE6F0")
SECTION_FILL = PatternFill("solid", fgColor="F1F1F1")


def r(v, nd=1):
    return None if v is None else round(float(v), nd)


def style_sheet(ws, widths: list[int], header_row: int = 1) -> None:
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for c in ws[header_row]:
        c.font, c.fill = Font(bold=True), HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
    for row in ws.iter_rows(min_row=header_row + 1):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path, help="existing case run folder")
    args = ap.parse_args()
    src = args.run if args.run.is_absolute() else ROOT / args.run
    manifest = json.loads((src / "manifest.json").read_text())
    case, series = manifest["case"], manifest["series"]
    conv = manifest["conversion"]
    grid = conv["native_grid"]
    spacing, direction = tuple(grid["spacing"]), tuple(grid["direction"])
    time_ms = np.array(conv["trigger_time_ms_mean_over_slices"], float)
    hr_list = conv.get("heart_rate_bpm") or []
    hr = float(hr_list[0]) if len(hr_list) == 1 else None
    models = list(manifest["models"])

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = ROOT / "runs" / f"{stamp}_{case}_S{series}_measurements"
    out.mkdir(parents=True)
    logging.basicConfig(filename=out / "run.log", level=logging.INFO, format="%(asctime)s %(message)s")
    log = logging.getLogger("export")
    log.info("%s", DISCLAIMER)
    log.info("source run: %s", src.relative_to(ROOT).as_posix())

    per_model: dict[str, dict] = {}
    for m in models:
        summary = json.loads((src / m / "summary.json").read_text())
        labels = np.transpose(sitk.GetArrayFromImage(sitk.ReadImage(str(src / m / "mask_native.nii.gz"))))
        if labels.shape != (*grid["size"], conv["n_phases"]):
            raise SystemExit(f"{m}: mask shape {labels.shape} does not match the native grid; refusing to continue")
        vols = volumes_ml(labels, spacing)
        f = summary["function"]
        if abs(vols["lv"][f["lv"]["ed_phase"]] - f["lv"]["edv_ml"]) > 0.01:
            raise SystemExit(f"{m}: LV EDV recomputed from the mask differs from the stored summary; refusing to continue")
        ed, es = f["lv"]["ed_phase"], f["lv"]["es_phase"]
        rows, notes = regional_wall_thickening(labels, spacing, direction, ed, es)
        d = {
            "summary": summary, "vols": vols, "ed": ed, "es": es,
            "mass_ed_g": lv_mass_g(vols["myo"][ed]), "mass_es_g": lv_mass_g(vols["myo"][es]),
            "co_l_min": cardiac_output_l_min(f["lv"]["sv_ml"], hr) if hr else None,
            "rates": peak_rates_ml_s(vols["lv"], time_ms),
            "dim_ed": lv_dimensions(labels[..., ed], spacing), "dim_es": lv_dimensions(labels[..., es], spacing),
            "wall_rows": rows, "wall_notes": notes,
            "myo_slices_ed": int((labels[..., ed] == MYO).any(axis=(0, 1)).sum()),
        }  # fmt: skip
        # The model works on 10 mm slices; mapped back to thinner native slices, two neighbours can
        # receive the same outline. Such slices are not independent measurements.
        dup = [z for z in range(1, labels.shape[2])
               if labels[:, :, z, ed].any() and np.array_equal(labels[:, :, z, ed], labels[:, :, z - 1, ed])]  # fmt: skip
        d["duplicate_slices"] = dup
        for x in rows:
            x["copy_of_previous_slice"] = x["slice"] in dup
        ok = [x for x in rows if x["thickening_percent"] is not None]
        d["wall_n_reported"], d["wall_n_total"] = len(ok), len(rows)
        d["wall_ed_mean"] = float(np.mean([x["ed_thickness_mm"] for x in ok])) if ok else None
        d["wall_es_mean"] = float(np.mean([x["es_thickness_mm"] for x in ok])) if ok else None
        d["wall_thickening_median"] = float(np.median([x["thickening_percent"] for x in ok])) if ok else None
        per_model[m] = d
        log.info("%s: %d of %d slice-sectors reported for wall thickening", m, len(ok), len(rows))

    wb = Workbook()
    # ---------------------------------------------------------------- Read me
    ws = wb.active
    ws.title = "Read me"
    readme = [
        ("Cardiac cine MRI measurements - research estimates",),
        (DISCLAIMER,),
        ("",),
        ("Case key", case),
        ("Series", f"{series} (short-axis cine, {conv['n_slices']} slices x {conv['n_phases']} time frames)"),
        ("Scanner", conv["scanner"]),
        ("Source run", src.relative_to(ROOT).as_posix()),
        ("Workbook created", datetime.now().strftime("%Y-%m-%d %H:%M")),
        ("Models", ", ".join(models) + " (CineMA short-axis segmentation; same network, three training datasets)"),
        ("",),
        ("How to read this workbook",),
        ("Summary", "One row per measurement, one column per model. The 'Status' column says whether the value came from the original pipeline run or was newly derived for this workbook."),
        ("Volume curves", "Volume of each structure at each of the time frames, per model."),
        ("Wall thickness", "Left ventricle wall thickness per slice and per 60-degree sector, when full and when emptied, and the percent thickening."),
        ("Flags", "Automatic warnings raised by the pipeline for each model."),
        ("",),
        ("Cautions",),
        ("1", "No expert has reviewed these outlines. No reference measurements exist for this case, so accuracy is unknown."),
        ("2", "Agreement between the three models is not evidence of correctness. They share the same design and pretraining."),
        ("3", "Right ventricle values are NOT reliable: the models disagree on the slices near the valves."),
        ("4", "The 'new, exploratory' measurements were added on top of the existing outlines. Their code is tested on synthetic shapes only."),
        ("5", "Frames other than the fullest and emptiest are less certain; the models were (as far as we know) trained on those two moments only. This affects the volume curves and the ejection/filling rates."),
        ("6", "Sector names (anterior, inferior, ...) rely on an assumed patient orientation and on the right ventricle position. They have not been checked by a clinician. True AHA segments use the right ventricle insertion points, which are not detected here."),
        ("7", "Wall thickening compares the same slice position at two times. The heart moves along its length during the beat, so the tissue in a slice is not exactly the same at both times."),
        ("8", "Values are not indexed to body size: height and weight are not in the export."),
        ("9", "Do not compare these values with clinical normal ranges or use them for any clinical decision."),
        ("10", "The model works on 10 mm slices and the scan has thinner slices. After mapping back, some neighbouring slices carry an identical outline (marked in the 'Wall thickness' sheet). These rows are copies, not independent measurements."),
        ("",),
        ("Terms",),
        ("ED / EDV", "End-diastole: the moment the ventricle is fullest. EDV is its blood volume then."),
        ("ES / ESV", "End-systole: the moment the ventricle is emptiest. ESV is its blood volume then."),
        ("SV", "Stroke volume = EDV - ESV, the blood pumped per beat."),
        ("EF", "Ejection fraction = 100 x (EDV - ESV) / EDV, the share of blood pumped out per beat."),
        ("LV / RV", "Left ventricle / right ventricle."),
        ("Slice numbering", "Slice 0 is at the tip of the heart (apex); the highest number is nearest the valves (base). Time frames are numbered from 0."),
    ]
    for row in readme:
        ws.append(list(row))
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"].font = Font(bold=True, color="B00020")
    for cell in ("A11", "A17", "A29"):
        ws[cell].font = Font(bold=True)
    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 120
    for row in ws.iter_rows(min_row=3):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")

    # ---------------------------------------------------------------- Summary
    ws = wb.create_sheet("Summary")
    ws.append(["Measurement", "Unit", *models, "Status", "How it is calculated / caution"])

    def section(title: str) -> None:
        ws.append([title])
        ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
        for i in range(1, 5 + len(models)):
            ws.cell(row=ws.max_row, column=i).fill = SECTION_FILL

    def line(name, unit, fn, status, note, nd=1):
        ws.append([name, unit, *[(v if isinstance(v, (str, int)) or v is None else r(v, nd)) for v in (fn(per_model[m]) for m in models)], status, note])

    fn_ = lambda key, field: (lambda d: d["summary"]["function"][key][field])  # noqa: E731
    sens = lambda variant: (lambda d: d["summary"]["sensitivity"][variant]["lv"]["ef_percent"])  # noqa: E731

    section("Left ventricle (LV) - outlines looked plausible at ED and ES on slices 1-8; not expert-reviewed")
    line("LV end-diastolic volume (EDV)", "ml", fn_("lv", "edv_ml"), EXISTING, "Labelled pixels x pixel area x slice spacing, summed over slices, at the fullest frame.")
    line("LV end-systolic volume (ESV)", "ml", fn_("lv", "esv_ml"), EXISTING, "Same, at the emptiest frame.")
    line("LV stroke volume (SV)", "ml", fn_("lv", "sv_ml"), EXISTING, "EDV - ESV.")
    line("LV ejection fraction (EF)", "%", fn_("lv", "ef_percent"), EXISTING, "100 x (EDV - ESV) / EDV. Calculated from the outlines; not CineMA's direct EF model.")
    line("LV ED time frame", "frame", fn_("lv", "ed_phase"), EXISTING, "Frame with the largest LV volume (frames numbered from 0).")
    line("LV ES time frame", "frame", fn_("lv", "es_phase"), EXISTING, "Frame with the smallest LV volume.")
    line("Time of LV ES after the scanner trigger", "ms", lambda d: time_ms[d["es"]], EXISTING, "Scanner trigger time, averaged over slices.", 0)
    line("LV EF, sensitivity: no through-plane resampling", "%", sens("native_slices_no_z_resampling"), EXISTING, "Same model run on the native scan slices directly instead of resampling to 10 mm. Shows how much the method choice moves EF.")
    line("LV EF, sensitivity: slice order reversed", "%", sens("slice_order_reversed"), EXISTING, "Same model with slices fed in the opposite order.")

    section("Right ventricle (RV) - NOT reliable yet: models disagree near the valves")
    line("RV end-diastolic volume (EDV)", "ml", fn_("rv", "edv_ml"), EXISTING, "As for the LV. A single slice near the valves can change this considerably.")
    line("RV end-systolic volume (ESV)", "ml", fn_("rv", "esv_ml"), EXISTING, "")
    line("RV stroke volume (SV)", "ml", fn_("rv", "sv_ml"), EXISTING, "")
    line("RV ejection fraction (EF)", "%", fn_("rv", "ef_percent"), EXISTING, "Do not quote.")
    line("RV ED time frame", "frame", fn_("rv", "ed_phase"), EXISTING, "Chosen separately from the LV.")
    line("RV ES time frame", "frame", fn_("rv", "es_phase"), EXISTING, "")

    section("LV muscle (myocardium)")
    line("Myocardial volume at LV ED", "ml", lambda d: d["summary"]["function"]["myo_ml_at_lv_ed"], EXISTING, "Volume of the labelled muscle wall. Whether the small muscles inside the cavity count as muscle depends on each model's training convention (not verified).")
    line("LV mass at ED", "g", lambda d: d["mass_ed_g"], NEW, "Myocardial volume x 1.05 g/ml.")
    line("LV mass at ES", "g", lambda d: d["mass_es_g"], NEW, "Consistency check: muscle mass should not change during the beat. A large ED-ES difference points to outline or slice-coverage problems.")
    line("Mean wall thickness at ED (reported sectors)", "mm", lambda d: d["wall_ed_mean"], NEW, "Mean over the slice-sectors that could be measured at both ED and ES. Radial measurement; see 'Wall thickness' sheet.")
    line("Mean wall thickness at ES (reported sectors)", "mm", lambda d: d["wall_es_mean"], NEW, "")
    line("Median wall thickening (reported sectors)", "%", lambda d: d["wall_thickening_median"], NEW, "100 x (ES - ED) / ED per sector, median over reported sectors. Descriptive only; not a wall-motion assessment.", 0)
    line("Slice-sectors reported / total", "count", lambda d: f"{d['wall_n_reported']} / {d['wall_n_total']}", NEW, "A sector is left empty when the muscle ring is open or missing at ED or ES.")

    section("Pump output and timing")
    line("Heart rate recorded by the scanner", "beats/min", lambda d: hr, EXISTING, "From the scan header; one value for the series. Not measured from the images.", 0)
    line("Cardiac output", "l/min", lambda d: d["co_l_min"], NEW, "LV stroke volume x heart rate / 1000. Inherits the uncertainty of both.", 2)
    line("Peak ejection rate", "ml/s", lambda d: d["rates"]["peak_ejection_rate_ml_s"], NEW, "Fastest fall of the LV volume curve. Uses in-between frames, which are less certain, and amplifies frame-to-frame noise.", 0)
    line("Peak filling rate", "ml/s", lambda d: d["rates"]["peak_filling_rate_ml_s"], NEW, "Fastest rise of the LV volume curve. Same caution.", 0)

    section("LV size and shape (coarse)")
    line("Largest LV cavity diameter at ED", "mm", lambda d: d["dim_ed"]["max_equiv_diameter_mm"], NEW, "Diameter of a circle with the same area as the largest cavity slice. Not the same as a clinical caliper diameter.")
    line("Largest LV cavity diameter at ES", "mm", lambda d: d["dim_es"]["max_equiv_diameter_mm"], NEW, "")
    line("LV cavity length at ED", "mm", lambda d: d["dim_ed"]["long_axis_extent_mm"], NEW, f"Number of labelled slices x {spacing[2]:.0f} mm. Resolution is one slice ({spacing[2]:.0f} mm); long-axis views would be needed for a real length.", 0)
    line("LV cavity length at ES", "mm", lambda d: d["dim_es"]["long_axis_extent_mm"], NEW, "", 0)
    line("LV sphericity index at ED", "ratio", lambda d: d["dim_ed"]["sphericity_index"], NEW, "EDV / volume of a sphere whose diameter is the cavity length. Very coarse because of the length resolution.", 2)

    section("Not available")
    line("Volumes and mass indexed to body size", "ml/m2, g/m2", lambda d: "not available", "Cannot be calculated", "Height and weight are not in the export.")
    line("Strain, atrial size, valve function, flow, tissue characterisation", "", lambda d: "not available", "Not produced by this pipeline", "Need other models or other scan types.")
    style_sheet(ws, [46, 12, *[14] * len(models), 30, 90])

    # ---------------------------------------------------------------- Volume curves
    ws = wb.create_sheet("Volume curves")
    ws.append(["Time frame", "Trigger time (ms)", *[f"{s} ml - {m}" for m in models for s in ("LV", "RV", "Muscle")], "Note"])
    for t in range(len(time_ms)):
        vals = [r(per_model[m]["vols"][k][t]) for m in models for k in ("lv", "rv", "myo")]
        tags = [f"LV {tag} ({m})" for m in models for tag, key in (("ED", "ed"), ("ES", "es")) if per_model[m][key] == t]
        ws.append([t, r(time_ms[t]), *vals, "; ".join(tags)])
    style_sheet(ws, [11, 16, *[16] * (3 * len(models)), 60])

    # ---------------------------------------------------------------- Wall thickness
    ws = wb.create_sheet("Wall thickness")
    ws.append(["Model", "Slice (0 = apex)", "Sector", "Thickness at ED (mm)", "Thickness at ES (mm)", "Thickening (%)",
               "Share of sector measurable at ED", "Share measurable at ES", "Septum direction borrowed from other slices",
               "Outline identical to previous slice at ED (copy)"])  # fmt: skip
    for m in models:
        for x in per_model[m]["wall_rows"]:
            ws.append([m, x["slice"], x["sector"], r(x["ed_thickness_mm"]), r(x["es_thickness_mm"]), r(x["thickening_percent"], 0),
                       r(x["ed_valid_fraction"], 2), r(x["es_valid_fraction"], 2), "yes" if x["septal_dir_from_other_slices"] else "",
                       "yes" if x["copy_of_previous_slice"] else ""])  # fmt: skip
    style_sheet(ws, [14, 12, 16, 14, 14, 14, 18, 18, 22, 22])

    # ---------------------------------------------------------------- Flags
    ws = wb.create_sheet("Flags")
    ws.append(["Model", "Source", "Warning"])
    for m in models:
        for f in per_model[m]["summary"]["flags"]:
            ws.append([m, "pipeline run", f])
        if per_model[m]["duplicate_slices"]:
            ws.append([m, "resampling", f"Slices {per_model[m]['duplicate_slices']} carry the same outline as the slice before them at ED "
                       "(10 mm model slices mapped back to thinner scan slices); their wall-thickness rows are copies."])  # fmt: skip
        for n in per_model[m]["wall_notes"]:
            ws.append([m, "wall thickness", n])
    style_sheet(ws, [14, 16, 120])

    xlsx = out / f"measurements_{case}_S{series}.xlsx"
    wb.save(xlsx)
    (out / "manifest.json").write_text(json.dumps({
        "disclaimer": DISCLAIMER,
        "created": datetime.now().isoformat(timespec="seconds"),
        "command": "python scripts/export_measurements_xlsx.py --run " + src.relative_to(ROOT).as_posix(),
        "case": case, "series": series,
        "source_run": src.relative_to(ROOT).as_posix(),
        "source_models": {m: manifest["models"][m]["checkpoint"] for m in models},
        "inputs": "mask_native.nii.gz, summary.json per model; native grid and trigger times from the source manifest",
        "derived_methods": "src/cinepipe/derived.py (exploratory; tested on synthetic geometry only)",
        "outputs": [xlsx.name, "derived_summary.csv"],
        "duplicate_slices_at_ed": {m: per_model[m]["duplicate_slices"] for m in models},
        "wall_thickening_sectors_reported": {m: [per_model[m]["wall_n_reported"], per_model[m]["wall_n_total"]] for m in models},
    }, indent=1))  # fmt: skip
    with (out / "derived_summary.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        for row in wb["Summary"].iter_rows(values_only=True):
            w.writerow(["" if v is None else v for v in row])
    log.info("wrote %s", xlsx.relative_to(ROOT).as_posix())
    print(xlsx.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
