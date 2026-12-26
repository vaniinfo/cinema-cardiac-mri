# Public sample data

Phase 1 uses the 4D short-axis sample that ships inside the upstream repository:

    third_party/CineMA/cinema/examples/data/acdc/sax_t.nii.gz

It is read in place (no copy, no extra download). According to the upstream ACDC
preprocessing code it is an ACDC case resampled to 1 x 1 x 10 mm, cropped to 192 x 192
around the LV and stored as uint8. Which ACDC patient it is, and whether that patient was
in the training split of the ACDC-fine-tuned checkpoints, is not stated upstream.

The repository contains no reference segmentation masks for this sample
(`sax_ed.nii.gz` / `sax_es.nii.gz` are images, not labels).
