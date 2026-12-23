---
name: file-channel
description: Use when delegating a task between the lead and a worker agent through the harness file channel, writing a task or result record, or accepting/rejecting a worker submission. Covers protocol v1 (D-002, D-019).
---

# File channel v1

The channel is the **only** record of delegated work. Herdr status is a wake-up signal, never evidence.

## Lead
0. **Worker checkout (once per worker, D-041).** A worker commits its own work without a pane prompt only through project rules in its checkout:
   - create the checkout as its own git worktree on a worker branch;
   - copy `codex-worker.rules` (this directory) to `<checkout>/.codex/rules/worker.rules`, and keep `/.codex/` in the repository's `.git/info/exclude` so it is never committed;
   - add `[projects."<checkout>"] trust_level = "trusted"` to `~/.codex/config.toml` (project rules load only for a trusted project);
   - start the worker with that checkout as its working directory, in a pane of its own: `herdr pane split ... --cwd <checkout> --no-focus`, then `herdr agent start <name> --kind codex --pane <id>`.

   The rules allow only `git add` and `git commit`. Codex's workspace-write sandbox keeps `.git` and `.codex` read-only, so the worker cannot change the rules or the repository's hooks or config. `git push` and everything else keep their prompts. Reviewers never run in a worker checkout: `review_run.py` uses a fresh workspace, so the rules do not reach them.
1. Write a `task/1` record (`schemas/README.md`) as a Markdown file whose first block is a ```json fence. In v1: `research: null`, every check has `runs_in: "codex-sandbox"`, and checks are argv lists that run from the repo root of a materialized tree (no `.git`).
   - Mark a check `"parallel_safe": true` only if it touches nothing outside its own tree except shared resources named in `"resources"`: a GPU, a fixed port, a simulator or network domain, a file outside the tree, a device. It must never read another check's tree (the sandbox does not isolate reads between concurrent checks). Checks that share a label never overlap, so two GPU checks labelled `gpu` run one after the other while unrelated checks run beside them. Mark nothing you are unsure about; unmarked checks run alone, one at a time, as before (D-035). `"timeout_s"` (default 900, at most 3600) bounds each re-run.
   - Hardware is never a check.
   - Set `"tier"` (`routine`, `standard`, `critical`; absent = `standard`). A Critical task's acceptance is the deterministic gate only; it becomes final through the review gate (`cross-model-review` §6, D-038).
2. Issue it, which copies it to the lead store (outside the worker checkout) and the mailbox:
   `/usr/bin/python3 -I -S -B scripts/channel_accept.py issue --store ~/.research-harness/<project> --mailbox <checkout>/.harness/channel <task.md>`
3. Prompt the worker: `herdr agent prompt <worker> "Execute task <ID>: read .harness/channel/tasks/<ID>.md and follow it exactly."`. Then wait in the background (`herdr agent wait <worker>`), and confirm it is `working` before trusting a `done`.
4. Accept:
   `... channel_accept.py accept --store ... --mailbox ... --checkout <checkout> --task-id <ID>`
   - Every mandatory check is re-run in the Codex sandbox, each on its own fresh tree materialized from the submitted commit. Parallel-safe checks run concurrently; all checks run even after one exits non-zero. An infrastructure error (I/O, thread start) cancels the checks not yet started, waits for the running ones, and rejects.
   - Exit 0 means accepted, and `acceptance/<ID>.json` is written in the store.
   - Exit 1 means rejected, and `rejections/` gets a new record.

   Never accept by reading the result yourself.
5. Before relying on an old acceptance: `... channel_accept.py stale ... --current-commit <sha>`. Any reason means stale. Rely on the task as done only when it also reports `final: true` (`pending_gates` lists what is missing).
6. On a timeout, inspect the pane and the mailbox first. A retry is a **new** task ID with `parent` set; this supersedes the old ID.

## Worker
- Write only inside `allowed_writes`, never under `exclusions`. **Commit** your work. The checkout must equal that commit when you finish (no stray untracked files outside the mailbox).
- Run every mandatory check yourself and report its real exit code. A skipped check means the status is not `DONE`.
- Write `results/<ID>.md` (`result/1`) with `task_sha256` equal to the sha256 of the delivered task file, and `submitted_commit`/`submitted_tree` from `git rev-parse`. The last line is `STATUS: DONE`, `STATUS: BLOCKED — <why>`, or `STATUS: NEEDS-INPUT — <question>`.
- For a question to the lead, write `requests/<RID>.md` and end your turn with `REQUEST <RID>`.

## Not supported in v1 (manual acceptance, ARCHITECTURE §6)
Research tasks, human-run checks (simulator/GPU), uncommitted submissions, checks needing git metadata, submodules, and symlinks.

**Research-critical work is never recast as an engineering task** to fit v1. This covers anything that touches a frozen surface, a metric, an evaluator, a run, or a claim. Route it instead:
1. Engineering parts that touch no frozen surface (e.g. a helper with unit tests) may go through v1 as usual.
2. The research part uses manual acceptance (ARCHITECTURE §6):
   - the lead reviews the diff against the approved contract and the frozen-file digests;
   - checks run via the `experiment-loop` audit;
   - a cross-family review is done (`cross-model-review`), its findings validated, and `review_check.py --require research-integrity` passes, with the contract and approval checked through `--contract` and `--approval` and the evidence digests bound;
   - the lead records the decision, with the digests, in the lead store.
   - It closes **only** on a positive, current review verdict bound to the same snapshot commit, tree, contract digest, and evidence digests, as in §6 acceptance. A verdict on another snapshot, or a stale one, does not count.
3. Missing evidence → hold with `NEEDS-INPUT`. Never accept on the worker's word.
