---
name: research-discussion
description: Use when an independent cross-family reading would help a research judgement - interpreting experiment results, checking a hypothesis, an algorithm design or a derivation, or choosing a research direction. Advisory; never an acceptance gate.
---

# Research discussion (D-042)

A research discussion asks the other model family for its own reading of a research question. It supports the lead's judgement; it is not a code review and not a gate. `review_check.py` never consumes it (D-039 Level B/C), and no workflow requires one. The partner's procedure is `PARTNER.md`; the record format is `discussion/1` (`schemas/README.md`).

## When
- An experiment result bears on a hypothesis or a decision (`experiment-loop` step 8–10), and an independent reading of the raw evidence would help.
- An algorithm design, a reward or loss design, a derivation (`math-verification`) or an analysis method has a point the lead is unsure of.
- The next research direction is open, and the evidence so far could support more than one.

Do not discuss what the result cannot change: a replicate of a setup already discussed (reuse that discussion and say so), a run that failed for an infrastructure cause, or a feasibility check that decides nothing. Correctness of code is a `cross-model-review`, not a discussion.

## Evidence
- Put the evidence in one directory and pass it with `--evidence-dir`; every regular file under it is bound by sha256 (at most 300 files, 512 MiB; no symlinks). Single files go with `--evidence <file> <sha256>`.
- Write analysis outputs straight into that directory, so nothing is copied or renamed. Keep raw series (CSV, NPZ) next to their plots so the partner can check them. Keep exploratory output it does not need elsewhere.
- Images (`.png`, `.jpg`, `.jpeg`, `.webp`) are attached to the codex prompt with `-i`; the claude backend reads them from its inputs. Neither model takes video: turn video into frame sheets (`ffmpeg ... -vf "fps=1,scale=480:-1,tile=4x2" -frames:v 1 <sheet>.png`) and name the time of each frame.
- For a result, include what was written before the run (hypothesis, predictions, criteria) as its own file. For a design or derivation, include the design note or the derivation ledger. Put your draft interpretation in a separate file named to be read last (e.g. `90-lead-analysis.md`).
- Numbers come from records and tools, never typed from memory. Before the run, check every file the runner will send; `redact.py --check` takes file paths, not a directory (with no path it checks nothing):
  `find <evidence dir> -type f -print0 | xargs -0 -r /usr/bin/python3 -I -S -B <harness>/scripts/redact.py --check`
  A non-zero exit (a file that would be redacted, or an unreadable one) stops the run until the file is fixed.

## Split the analysis, not the conclusion
Give the partner a lens of its own in the request: for example, you take the decision metric and the learning trends, and the partner takes the physical behaviour, failure modes and anomalies in the time series and frames. Do not have both run the same analysis. On the point that decides the question, both still judge from the raw evidence.

## Run
Write the request from `templates/DISCUSSION-REQUEST.md`: the subject label, the context, the evidence list and the question, without your answer. Then (the `--out` directory must exist):
```
mkdir -p <store>/discussions
/usr/bin/python3 -I -S -B <harness>/scripts/review_run.py run --kind discussion --repo <repo> \
  --commit <40-hex> --tree <40-hex> --request <request.md> --out <store>/discussions/<label>.r1.md \
  --author-family claude --codex <abs native codex path> --evidence-dir <evidence dir>
```
The target is the commit the question is about (the candidate, the code under a design, or the current head for a direction question). Codex-led work is discussed with `--author-family gpt --claude <abs path>`. The runner gives the same guarantees as a review round (D-037, D-039): a fresh process on a clean copy of the exact commit, inputs bound by sha256, a create-only `discussion/1` with a `review-run/1` manifest carrying `"kind": "discussion"`. It runs in the foreground or in a Herdr pane like a review round.

Record the usage the runner reports with `usage_record.py` (stage `discussion-round-<k>`, D-036).

## After
- You do not need to agree. Record each disagreement and your reason where the decision is recorded (`experiments/decisions.md`, the EXP note, IMPL.md or the derivation ledger). A testable disagreement may become the next hypothesis.
- A round 2 is allowed only if you disagree on a point that would change the decision: give round 1 with `--previous-review <file> <sha256>` and `--round 2`, and state the point in the request. There is never a round 3.
- The decision stays the lead's, and at a research decision the human's (`NEEDS-INPUT`).
