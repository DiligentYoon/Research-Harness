---
name: autonomous-research
description: Use when running an autonomous research campaign under an accepted D-040 autonomy grant - iterating hypothesis, experiment design, implementation, single-GPU runs, multimodal analysis, cross-model research discussion and decisions without per-iteration approval.
---

# Autonomous research loop (D-040; design `docs/AUTONOMOUS.md`)

Outside a campaign, use `experiment-loop` (Human-directed Mode).

You are a researcher, not a job runner. Each iteration must leave the campaign knowing more than before, whether the hypothesis held or not. Inside the grant you decide and continue; at a stop rule you report and stop. Precedence is unchanged (AGENTS.md): safety, then human instructions, then the approved contract, and so on. This skill never overrides a boundary.

## Preconditions (else `NEEDS-INPUT`)
- `research/CONTRACT.md` with §6 Autonomous campaign, committed. An `approval/1` and an `autonomy/1` grant for this campaign are installed root-owned (PROTECTED_OPS §2). `auto_launch.py check` passes on the base commit.
- F-AUTO-ISO-1 has passed for this project's simulator (sandbox probe).
- Campaign directory `~/.research-harness/<project>/campaigns/<C>/` with `iterations/ discussions/ analysis/ runs/ outcomes/`. Branch `auto/<C>` at the approval's base commit.

## First iteration
Unless contract §6 says otherwise, I001 runs the **baseline replicates** that the noise rule needs (contract seed count). Later effects are judged against this seed spread, never against a single run.

## One iteration (no approval needed inside the grant)
1. **DESIGN.** Copy `templates/ITERATION.md` to `iterations/I<n>.md` and set `status: designed`. Fill these sections *before any run*:
   - problem and insight so far;
   - hypothesis;
   - theoretical or physical rationale;
   - planned changes (code and configuration);
   - metrics: the primary metrics (fixed by the contract) and the diagnostic metrics you choose for this hypothesis;
   - analysis plan: which curves, time series, frames and comparisons;
   - predictions with explicit support and refute criteria.

   One hypothesis per iteration. Pick it from the earlier insights, open disagreements and discussion proposals.
2. **BUILD.**
   - Create branch `auto/<C>/I<n>` from the incumbent and change only files under the editable prefixes.
   - Diagnostic logging is allowed there. If a diagnostic would need a frozen file, compute it after the run from logs or rollouts instead.
   - Run the project's CPU tests (project `AGENTS.md`), commit, then run `auto_launch.py check --commit <sha> ...`.
   - If a check fails, fix it (it does not consume budget). If the iteration cannot be built, set `status: abandoned` and record why.
   - Set `status: built`.
3. **RUN.** For each planned run (seeds from the contract count, smoke first if the change is risky):
   `/usr/bin/python3 -I -S -B scripts/auto_launch.py run --grant <grant> --approval <approval> --repo <repo> --campaign-dir <dir> --commit <sha> --iteration I<n> --arm <name> --kind train|eval --seed <s> --split val --wall-s <s> [--slot name=value ...]`
   - Choose `wall_s` from the expected duration plus a margin. The reservation is `wall_s` + grace.
   - Start `auto_launch.py wait` as a background command to be notified when the job ends. Set `status: running`.
   - On `gpu busy`, wait and retry. On a budget refusal, go to Stop rules. Any other refusal is a boundary stop.
   - **While the GPU runs, work on CPU only:** analyze earlier runs, write records, design or build the next iteration on its own branch. Never start another GPU process, and never run D-031 checks outside `auto_launch.py`.
4. **COLLECT.**
   - For each finished RUN, read `finish.json` and write `outcomes/<RUN>.json` (`outcome/1`; primary metric on the validation split, value null unless the run exited 0).
   - Run `redact.py --check` on persisted records.
   - Set `status: analyzing`.
5. **ANALYZE.** Run the analyses your plan chose. Change the plan if the data demands it, and say why.
   - **Curves:** `scripts/tb_scalars.py summary <event dir> --tags <regex>` and `compare <incumbent run> <candidate run> ...`. Look at convergence, plateaus, instability and the diagnostic terms, not only the final value.
   - **Time series and physical quantities:** the project's rollout logs, analyzed with the `harness-analysis` env. Check physical plausibility: units, magnitudes, limits, contacts, timing.
   - **Video:** record in an `eval` run (budgeted), then turn the video into frame sheets.
     - Overview: `ffmpeg -loglevel error -i <video> -vf "fps=1,scale=480:-1,tile=4x2" -frames:v 1 analysis/I<n>/<RUN>-overview.png`.
     - Around an event at time t found in the time series: `ffmpeg -loglevel error -ss <t-1> -t 2 -i <video> -vf "fps=8,scale=480:-1,tile=4x4" -frames:v 1 analysis/I<n>/<RUN>-t<t>.png`.
     - Read the sheets yourself (Read). Neither model takes video directly.
   - **Comparison:** against the incumbent and the baseline, on the same seeds, inside the noise band.
   - **Explanation:** a physical or algorithmic cause that predicts something you could test.

   Write the results and draft analysis sections. Numbers come from records and tools, never typed from memory.
6. **DISCUSS** (once per iteration that has run results).
   - Write the request from `templates/DISCUSSION-REQUEST.md`. Run:
     `/usr/bin/python3 -I -S -B scripts/review_run.py run --kind discussion --repo <repo> --commit <candidate> --tree <tree> --request <req> --out discussions/I<n>.r1.md --author-family claude --codex <abs codex path> --evidence <iteration.md> <sha> --evidence <summary> <sha> --evidence <sheet.png> <sha> --evidence <campaign-digest.md> <sha>`
   - A round 2 is allowed only if you disagree on a point that would change the decision. There is never a round 3. Respect contract §6's campaign cap.
   - You do not need to agree. Record each disagreement. If it is testable, it may become the next hypothesis.
   - Record usage with `usage_record.py` (stage `discussion-round-<k>`).
7. **DECIDE.** Fill the iteration's decision fields and set `status: decided`.
   - **Verdict:** `supported`, `refuted`, `inconclusive` (inside the noise band, or the criteria are not met either way) or `not-tested` (the runs could not test it). Judge against the criteria written in DESIGN, not criteria made up afterwards.
   - **Decision:** `adopt` only by contract §6's adoption rule on the primary metrics, with the guardrails holding. Otherwise `reject` or `park`.
   - **Reasons:** cite the evidence and the discussion, including where you overruled it.
   - **Insight:** always. A refuted hypothesis is a result.
   - **Next:** the next hypothesis or the open question.
   - On `adopt`, fast-forward `auto/<C>` to the candidate. Branches are never deleted.
8. **Stop rules** (after every decision and every budget refusal). If none fired, start the next iteration.

## Stop rules
- **Normal end:**
  - the next planned run does not fit the budget (try a shorter run only if it still tests the hypothesis);
  - the grant or approval expires, or the contract deadline passes;
  - `max_iterations` is reached;
  - `k` consecutive infrastructure failures (crash, launch failure, interrupted; not refuted hypotheses);
  - the stagnation rule, if the contract set one;
  - `<campaign dir>/STOP` exists (finish the current run, start no new one).
- **Boundary stop:**
  - continuing would need a change to a primary metric, the evaluator, a frozen file, seeds, the split, the budget or a safety limit;
  - continuing would need the test split or hardware;
  - `auto_launch.py` refuses for any reason other than `gpu busy` or budget;
  - a state you cannot classify.
- **At either end:**
  - run one campaign-level discussion (`--kind discussion`, iteration `campaign`);
  - run `exp_audit.py --auto-ledger <dir>/budget.jsonl --plan <dir>/ledger.jsonl --packets <dir>/runs --outcomes <dir>/outcomes --runs-root <runs-root>/<project> ...` on the campaign claim;
  - write `REPORT.md` from `templates/REPORT.md`;
  - copy the campaign directory into the target repo `experiments/auto/<C>/` in one records commit on a local branch;
  - end with `NEEDS-INPUT — campaign <C> ended (<reason>); report at ...`.

## Resume (new or restarted session)
1. `auto_launch.py status --campaign-dir <dir>`: remaining budget, and each RUN's state (`live`, `finished`, `interrupted`, `unlaunched`). The tool finalizes the last two.
2. Read the iteration records in order and find the latest one not at `decided` or `abandoned`. Continue from its `status`:
   - `designed` → BUILD;
   - `built` → RUN;
   - `running` → wait or COLLECT;
   - `analyzing` → ANALYZE or DISCUSS, depending on whether a discussion file exists.
3. Check the branch heads against the records. A RUN that was interrupted counts as a failed run. If you rerun it, use a new RUN with the reason recorded.

## Never
- Touch the held-out test split, hardware, the robot network, `sudo`, the protected store, or the researcher's GPU processes.
- Change a primary metric, the evaluator, frozen files, seeds, the split or the budget. That is a boundary stop.
- Run a GPU job outside `auto_launch.py`, or two GPU jobs at once.
- Delete or hide a run, a candidate, or a failed iteration. Never report a subset of seeds, or a best-of-N without saying N.
