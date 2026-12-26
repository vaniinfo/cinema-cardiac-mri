# DRAFT, NOT SENT: request to the ACDC data owners (task T29, 2026-12-26)

> **Status: draft for the research lead only. It has not been sent.** Sending it, choosing the recipient and adding the sender's
> details need the lead's approval (open decision D-acdc-source). Placeholders in [brackets] must be filled in by the lead.
> Recipient: the ACDC organisers at CREATIS (Université de Lyon), using the contact route given on the official challenge site.
> We have not verified any contact address, and none is given here.

---

**Subject:** Access to the ACDC test set: the official download server has been unreachable since 25 December 2026

Dear ACDC organisers,

We are a small non-commercial research group [group / institution, to be filled in by the lead]. We are evaluating publicly
released cardiac MRI segmentation models (CineMA; Fu et al., arXiv 2506.00679) on the ACDC test set. We do no training on ACDC. We report
results only in aggregate, with the citation your terms require (Bernard et al., IEEE TMI 2018). We do not redistribute the data.

We downloaded the archives of 10 test patients from the official Girder server
(`humanheart-project.creatis.insa-lyon.fr/database`) on 29 November 2026. We now need the other 40 test patients for a
pre-registered evaluation. The server and the challenge information pages have not responded on repeated attempts:
- once on 25 December 2026;
- six times on 26 December 2026, between 09:09 and 09:36 (local time).

We would be grateful if you could tell us:

1. Is the outage known, and when is the server expected to return?
2. If the server will be unavailable for some time, is there another official route to the unchanged test-set archives? For
   example, a mirror you maintain or a direct transfer.
3. Is a checksum list (for example SHA-256) of the official test-set archives available? We would use it to confirm that any
   copy we obtain is the unchanged release. For the 10 archives we already hold, we can send our SHA-256 values for comparison.

We will use the data only as the licence allows (CC BY-NC-SA 4.0, non-commercial scientific research). We will cite Bernard et al.
2018 in any publication.

Thank you for creating and maintaining this dataset.

Kind regards,
[Name, role, institution: to be filled in by the lead]
[Contact address: to be filled in by the lead; not to be committed to this public repository]

---

## Notes for the lead (not part of the message)

- The send decision is D-acdc-source.
  - The alternatives in `docs/acdc_access.md` are: wait for the server; contact the owners (this draft); or approve a named
    mirror after a licence and integrity check.
  - T08 stays paused whatever is decided here.
- Do not attach data, results or patient identifiers. The message gives only dates, the server name and the licence terms.
- If the owners send files, check before any use:
  - the 10 pilot archives must be byte-identical to the ones we hold;
  - the other 40 must match any checksum list the owners provide.
  - Unpack only into a new folder (T14).
