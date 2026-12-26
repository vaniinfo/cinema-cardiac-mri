# Blinded physician review of the clinical cases: proposed design (Phase I, DESIGN ONLY)

Draft 2026-12-25. Nothing has been generated or sent. Building the materials requires: (1) the user's approval of this design,
(2) permission to view the images of the remaining cases, (3) the reader's agreement, contacted by the user.
Research prototype; the review measures contour quality, it does not validate the model clinically.

## Purpose
Describe, per ventricle and region, what kinds of anatomical error the three CineMA families make on routine clinical exams, and
whether errors exist in cases whose EF agrees with the report (Phase H on clinical data). Not a test of which model is "best".

## Cases
- Preferred: **all examinations with a usable stack** (for exams with two candidate stacks, the one the lab names, or both if
  the lab cannot say, shown as separate exams). Reviewing all avoids selecting only obvious failures.
- If time forces sampling: stratify by the size of the LV EF difference from the report (smallest third, middle, largest third;
  family-averaged; computed before sampling) and draw two exams per stratum at random (seed recorded). Unconfirmed report
  links do not block review: the review judges contours against the images, not against the report.
- An examination already reviewed earlier is included again only as a repeat-reading check, labelled as such.

## What is shown
- Per exam: ED and ES; basal, mid-ventricular and apical levels. Basal = the two most basal model slices containing any label
  (they are where most errors arise); mid = middle labelled slice; apical = most apical labelled slice. The coverage page shows
  every slice to the end of the stack, including slices no model labelled.
- Outlines of the three families (seed 0) shown side by side as **A, B, C**; the letter-to-family mapping is randomised per exam
  (seed recorded, kept by the user, not in the reader's file). Same colours and line width for all three.
- Images are the model-input (RESAMPLED) images, labelled as such, plus the native slice nearest each model slice with its
  through-plane offset (mm) printed. Short cine loops of the basal level on request.
- Hidden from the reader: family names, seeds, all volumes, EF, mass, report values, model-report differences, earlier answers.

## Questions per picture (tick boxes, one picture per question, Word document; user preference 2026-11-29)
LV and RV asked separately, for each of A, B, C:
1. Contour quality: good / acceptable / poor / cannot judge.
2. Error type (tick all): none; includes atrium; misses outflow tract; includes outflow tract above the valve; includes great
   vessel; misses basal cavity; wall/papillary muscle in cavity; cavity in wall; trabeculation handling; apical over-/under-reach;
   other (write in).
3. Would you correct this outline before measuring? yes / no.
4. Would the correction change the volume noticeably? yes / no / unsure.
5. Is this slice above your basal limit for this ventricle at this phase? yes / no / unsure (asked separately for ED and ES).
6. Confidence: sure / fairly sure / unsure.

## Logistics
- Estimated time: about 10 pictures per exam (3 levels x 2 phases + coverage + 2-3 cine checks) x ~1 minute = 10-15 minutes per
  exam; a full set split into several sessions.
- A second reader on at least 4 exams (including two of the same exams) to estimate reader-to-reader spread; independent, blinded
  to the first reader.
- Answers recorded word for word (`scripts/record_doctor_response.py`), definite vs tentative kept apart; no contour, slice or
  volume changed from qualitative answers (CLAUDE.md).

## Analysis
Counts of error types by family, ventricle, level and phase; proportion "would correct"; within-exam comparison of families. Then,
unblinded by the analyst only, cross-tabulate against the report differences (accurate EF with "would correct" = Phase H clinical
example). Reader agreement as raw agreement and kappa where at least 4 shared exams. No claims of model superiority from a small pilot.
