"""Cine videos that match the slices of the doctor question sheet. No model is run.

One video per slice used in `doctor_questions_docx.py` (middle, base, one above base, apex): the
nearby original scan slice without lines, next to the three models' model-grid outlines on the
resampled model-input image, for every frame of the cycle. Outlines only: no volumes, no EF.
Research prototype - not clinically validated.

    "$PY" -I scripts/question_videos.py --v2 runs/<v2 folder>
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import imageio.v2 as imageio  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from scipy import ndimage  # noqa: E402

import review_case as rc  # noqa: E402
from cinepipe.convert import Grid  # noqa: E402
from cinepipe.measure import LV, MYO, RV  # noqa: E402
from cinepipe.preprocess import native_to_model  # noqa: E402
from cinepipe.viz import LABEL_COLOURS  # noqa: E402

DISPLAY = {"acdc_sax_0": "ACDC model", "mnms_sax_0": "M&Ms model", "mnms2_sax_0": "M&Ms-2 model"}
PANEL = 520  # pixels per panel side
SLOW = 4.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v2", required=True, type=Path)
    args = ap.parse_args()
    v2 = args.v2 if args.v2.is_absolute() else ROOT / args.v2
    man = json.loads((v2 / "manifest.json").read_text())
    conv, case, series = man["conversion"], man["case"], man["series"]
    export = Path(conv["source"]).parts[2]
    grid = lambda g: Grid(tuple(g["origin"]), tuple(g["spacing"]), tuple(g["direction"]), tuple(g["size"]))  # noqa: E731
    native = grid(conv["native_grid"])
    image = rc.read_xyzt(ROOT / "data/processed" / export / case / f"S{series}" / "sax_native.nii.gz").astype(np.float32)
    nt = image.shape[-1]
    time_ms = np.array(conv["trigger_time_ms_mean_over_slices"], float)
    ph = json.loads((v2 / "review" / "phase_selection.json").read_text())
    ed, es = ph["reference_ed_phase"], ph["reference_es_phase"]
    models = list(man["models"])
    name = {n: DISPLAY.get(n, n) for n in models}
    G = {n: grid(man["models"][n]["model_grid"]) for n in models}
    A = {n: rc.read_xyzt(v2 / n / "mask_model_grid.nii.gz").astype(np.uint8) for n in models}
    MI = {n: native_to_model(image, native, G[n], False) for n in models}
    if not conv["slice_order_native"].startswith("apex"):
        raise SystemExit("this script assumes slice 0 is at the apical end")

    # same slice choices as the question sheet
    ci0 = man["models"][models[0]]["restoration"]["provenance_nearest_model_slice"][0]["source_index_continuous"]
    dz, dzm = native.spacing[2], G[models[0]].spacing[2]
    nz, nk = native.size[2], G[models[0]].size[2]
    scan_of = lambda k: int(np.clip(round((k - ci0) * dzm / dz), 0, nz - 1))  # noqa: E731
    lv_any = [any((A[n][:, :, k, t] == LV).any() for n in models for t in (ed, es)) for k in range(nk)]
    rv_any_ed = [any((A[n][:, :, k, ed] == RV).any() for n in models) for k in range(nk)]
    k_last_lv = max(k for k in range(nk) if lv_any[k])
    k_rv_top = max(k for k in range(nk) if rv_any_ed[k])
    k_apex = min(k for k in range(nk) if lv_any[k])
    full = [k for k in range(nk) if all((A[n][:, :, k, t] == LV).any() for n in models for t in (ed, es))]
    k_mid = full[len(full) // 2]
    centre_m = {n: np.argwhere(np.isin(A[n][..., ed], (LV, MYO)))[:, :2].mean(axis=0) for n in models}
    centre_s = np.argwhere(np.isin(rc.read_xyzt(v2 / models[0] / "mask_scan_grid_prob_restored.nii.gz")[..., ed], (LV, MYO)))[:, :2].mean(axis=0)

    out = ROOT / "runs" / f"{datetime.now():%Y%m%d_%H%M%S}_{case}_S{series}_question_videos"
    (out / "inspection").mkdir(parents=True)
    font, small = ImageFont.load_default(size=19), ImageFont.load_default(size=15)
    fps = 1000.0 / float(np.median(np.diff(time_ms))) / SLOW

    def render(img_xy, lab_xy, window, centre, spacing):
        hx, hy = int(round(rc.HALF_MM / spacing[0])), int(round(rc.HALF_MM / spacing[1]))
        cx, cy = int(round(centre[0])), int(round(centre[1]))
        pad = max(hx, hy)  # pad so every panel shows the same physical field of view
        img = np.pad(img_xy, pad, mode="constant", constant_values=window[0])[cx + pad - hx : cx + pad + hx, cy + pad - hy : cy + pad + hy]
        g = np.clip((img.T.astype(np.float32) - window[0]) / max(window[1] - window[0], 1e-6), 0, 1)
        base = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((PANEL, PANEL), Image.BICUBIC))
        rgb = np.stack([base] * 3, axis=-1).copy()
        if lab_xy is not None:
            lab = np.pad(lab_xy, pad)[cx + pad - hx : cx + pad + hx, cy + pad - hy : cy + pad + hy]
            lab = np.asarray(Image.fromarray(lab.T).resize((PANEL, PANEL), Image.NEAREST))
            for value in (RV, MYO, LV):
                msk = np.isin(lab, (LV, MYO)) if value == MYO else lab == value
                rgb[msk & ~ndimage.binary_erosion(msk, iterations=2)] = LABEL_COLOURS[value]
        return rgb

    def frame(panels, titles, head):
        sep = np.full((PANEL, 6, 3), 30, np.uint8)
        row = np.concatenate([x for p in panels for x in (p, sep)][:-1], axis=1)
        width = row.shape[1]
        top = Image.new("RGB", (width, 34 + 22 * (len(head) - 1)), (18, 18, 18))
        d = ImageDraw.Draw(top)
        d.text((10, 6), head[0], fill=(255, 255, 255), font=font)
        for i, line in enumerate(head[1:]):
            d.text((10, 34 + 22 * i), line, fill=(205, 205, 205), font=small)
        strip = Image.new("RGB", (width, 28), (18, 18, 18))
        d = ImageDraw.Draw(strip)
        for i, title in enumerate(titles):
            d.text((10 + i * (PANEL + 6), 4), title, fill=(255, 255, 255), font=small)
        fr = np.concatenate([np.asarray(top), np.asarray(strip), row], axis=0)
        return fr[: fr.shape[0] - fr.shape[0] % 2, : fr.shape[1] - fr.shape[1] % 2]

    mark = lambda t: "   <- END-DIASTOLE (fullest)" if t == ed else ("   <- END-SYSTOLE (most squeezed)" if t == es else "")  # noqa: E731
    videos = []
    for num, (k, place, questions) in enumerate(((k_mid, "middle of the heart", "Questions 1, 2"), (k_last_lv, "near the valves (base)", "Questions 3, 5"),
                                                 (k_rv_top, "one slice higher than the base", "Question 4"), (k_apex, "tip of the heart (apex)", "Question 6")), start=1):  # fmt: skip
        z = scan_of(k)
        win_s = np.percentile(image[:, :, z, :], [1.0, 99.5])
        win = {n: np.percentile(MI[n][:, :, k, :], [1.0, 99.5]) for n in models}
        titles = [f"Nearby original scan slice {z} (no lines)"] + [f"{name[n]}: resampled image + AI outline" for n in models]
        frames = []
        for t in range(nt):
            panels = [render(image[:, :, z, t], None, win_s, centre_s, native.spacing)]
            panels += [render(MI[n][:, :, k, t], A[n][:, :, k, t], win[n], centre_m[n], G[n].spacing) for n in models]
            frames.append(frame(panels, titles, [
                f"{case}   {place}   model slice {k} of 0-{nk - 1}   ({questions})   frame {t} of {nt - 1}{mark(t)}",
                "Green = LV blood, yellow = outer edge of LV wall, blue = RV blood. Resampled images are 10 mm slices blended from the 8 mm scan slices.",
                f"Unvalidated AI outlines. Not for clinical use. Played {SLOW:.0f}x slower than acquired; the cycle repeats three times."]))
        stem = f"video_{num}_{place.split(' (')[0].replace(' ', '_')}_model_slice_{k}"
        with imageio.get_writer(out / f"{stem}.mp4", fps=fps, codec="libx264", quality=8, macro_block_size=1) as wr:
            for _ in range(3):
                for fr in frames:
                    wr.append_data(fr)
        pick = sorted({0, 5, es, 20, ed})
        sheet = Image.fromarray(np.concatenate([frames[t] for t in pick], axis=0))
        sheet.resize((1300, int(sheet.height * 1300 / sheet.width)), Image.LANCZOS).save(out / "inspection" / f"{stem}_frames_{'_'.join(map(str, pick))}.png")
        videos.append({"file": f"{stem}.mp4", "model_slice": k, "original_scan_slice": z, "questions": questions})

    (out / "manifest.json").write_text(json.dumps({
        "created": datetime.now().isoformat(timespec="seconds"), "what": "cine videos matching the doctor question sheet slices (no model run; cached model-grid masks)",
        "command": "python scripts/question_videos.py --v2 " + v2.relative_to(ROOT).as_posix(), "case": case, "series": series, "source_v2_run": v2.relative_to(ROOT).as_posix(),
        "model_names_in_videos": name, "frames": {"end_diastole": ed, "end_systole": es, "count": nt}, "playback": {"fps": fps, "slowdown": SLOW, "cycles": 3, "timing": "scanner trigger times"},
        "videos": videos, "note": "Research prototype - not clinically validated. Outlines only; no volumes or EF.",
    }, indent=1))
    print(out.relative_to(ROOT).as_posix())
    for v in videos:
        print(" ", v["file"])


if __name__ == "__main__":
    main()
