# DRAFT, NOT SENT: permission request for the refined ACDC RV labels (task T29, 2026-12-26)

> **Status: draft for the research lead only. It has not been sent.** Sending it, choosing the recipient and adding the sender's
> details need the lead's approval (open decision D-refined-labels-permission). Placeholders in [brackets] must be filled in by
> the lead.
> Recipient: the corresponding author of Zhao et al., MICCAI 2024 (doi:10.1007/978-3-031-72114-4_40), or the maintainer of
> `gitlab.tudelft.nl/yidongzhao/rvot_seg`. Use the contact route given in the paper or the repository. We have not verified any
> contact address, and none is given here.

---

**Subject:** Permission to use and report results with your refined ACDC right-ventricle labels (rvot_seg)

Dear [corresponding author],

We are a small non-commercial research group [group / institution, to be filled in by the lead]. We are evaluating publicly
released cardiac MRI segmentation models (CineMA) on the ACDC test set. One question we study is how the choice of reference
convention for the basal right ventricle changes right-ventricular volume and ejection-fraction errors. Your refined labels,
released at `gitlab.tudelft.nl/yidongzhao/rvot_seg` (commit 24ab91d5), are the only public resource we know of for this
comparison.

The repository does not include a licence file, so we have not published any result that uses the labels. We would be grateful
for your answers to three questions:

1. May we use the refined labels as a second reference for the ACDC test patients in non-commercial research?
2. May we publish aggregate results computed with them (for example, mean errors and how a ranking of models changes between
   the original and the refined labels)? We would cite your MICCAI 2024 paper. We would not redistribute the labels themselves.
3. Is there a licence, or preferred citation or acknowledgement wording, that we should use?

We would also welcome any guidance on how the labels should be used. For example, are there patients or slices they were not
intended to cover?

Thank you for making this resource available.

Kind regards,
[Name, role, institution: to be filled in by the lead]
[Contact address: to be filled in by the lead; not to be committed to this public repository]

---

## Notes for the lead (not part of the message)

- Until written permission arrives, every result computed with the refined labels stays withheld. This includes the T-rv-convention
  pilot already run on 10 patients.
- Do not attach results. The message names only the public repository, the commit and the paper.
- If permission is granted, record its exact scope (use / publication / redistribution) in the decision log before using it.
- The ACDC data themselves remain under CC BY-NC-SA 4.0 (Bernard et al. 2018). The refined labels need their own permission.
