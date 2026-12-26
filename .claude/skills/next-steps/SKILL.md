---
name: next-steps
description: Pull the latest changes on the working branch, then carry out the Approved tasks in NEXT_STEPS.md that are not blocked, following the session workflow in CLAUDE.md, and end with updated status files, tests, privacy check and a push to research-initialization.
disable-model-invocation: true
argument-hint: "[optional task ID, e.g. T-acdc-download]"
---

# Run the approved tasks in NEXT_STEPS.md

Follow `CLAUDE.md` (and `private/CLAUDE_PRIVATE.md` if present) throughout. This skill adds no new
permissions: it only carries out work the research lead has already approved.

If an argument is given (`$ARGUMENTS`), work only on that task ID. Otherwise consider all Approved tasks.

## 1. Sync

1. `git status`. If the working tree has uncommitted changes, stop and report them; do not stash or discard.
2. Make sure the branch is `research-initialization` (`git switch research-initialization` if not).
3. `git pull --ff-only origin research-initialization`. If it cannot fast-forward, stop and report. Never
   force, rebase pushed history, or merge into `main`.
4. Summarise what the pull brought in (`git log --oneline ORIG_HEAD..HEAD`, `git diff --stat ORIG_HEAD HEAD`).

## 2. Read the state

Read `STATUS.md`, `HANDOFF.md`, `NEXT_STEPS.md` and `docs/research_topics.md`, plus the private
companion documents if present.

## 3. Pick the tasks

Build a table of every row in the **Approved** section of `NEXT_STEPS.md` with: ID, what it needs,
blocker, and the decision you make:

- **Run** only if all are true:
  - the task is in the Approved section with an approval date;
  - its "Waiting on" blocker is cleared (check it, e.g. retry a download, confirm a lock file exists);
  - it needs no open decision from the "Open decisions" table;
  - it does not involve training or fine-tuning, new clinical data, viewing patient images not
    already agreed, sending anything to anyone, or uploading anything.
- **Skip** otherwise, and say exactly why.

Rules about approval:
- Proposed tasks are never run. A reviewer's recommendation (including ChatGPT's) is a proposal.
- If the pull added or changed an Approved entry, show the diff and ask the user to confirm the
  approval before running it.
- Approval for a task does not extend to new methods, extra datasets or variations beyond its text.

Before anything expensive (long GPU runs, large downloads), state why it is needed and the estimated
cost, and proceed only if the task text covers it.

## 4. Execute

For each task marked Run, one at a time:
1. Move it to **In progress** in `NEXT_STEPS.md`.
2. Follow the task's protocol and the scientific-reasoning rules in `CLAUDE.md`. New outputs go to a
   new timestamped folder in `runs/` with `manifest.json`; never overwrite earlier runs.
3. Stop the task and report, rather than improvise, if: a protocol stopping rule triggers, a check
   fails, the data differ from what the protocol assumes, or a decision not covered by the approval
   comes up. Record it as an open decision.
4. Inspect outputs for plausibility; a finished run is not evidence of accuracy.

If nothing can run, say so, try any blocker that can be retried safely (e.g. a download that failed
only because a server was down), and go straight to step 5.

## 5. Close out (always)

1. Update `NEXT_STEPS.md` (move tasks to Completed / back to Approved with the new blocker / Deferred;
   add new open decisions; never relabel a Proposed task as Approved), `STATUS.md`, `HANDOFF.md`
   and `automation/project_status.json`.
2. Public files hold only public-data findings. Clinical or restricted results go to the private
   documents; the public files may only say that such work exists or is withheld.
3. Run `"$PY" -m pytest -q` and `"$PY" -I scripts/privacy_check.py --all`. If either fails, fix or
   stop; do not commit.
4. `git add` only the intended files, run `"$PY" -I scripts/privacy_check.py --staged`, commit with a
   clear message, and `git push origin research-initialization` (no force). Never push to `main`.
5. Report to the user using the default response format in `CLAUDE.md`, plus: tasks run, skipped
   (with reasons) and stopped; decisions needed; tests and privacy-check results; commit hash.
