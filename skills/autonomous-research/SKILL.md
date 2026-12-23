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

## Campaign setup (before the researcher signs)
- **One sign-off.** Draft the approval with `draft_approval.py`. It also applies `sealed_entry`'s own argument rules to the command, rendered as at run time, and refuses a template that would fail at the first run. Then write one `install_campaign.py` invocation, which installs the approval and the grant together, into a small shell file for the researcher. The researcher reads the scope, types a name and `yes`, and runs nothing else. Never ask the researcher to edit JSON or copy a hash.
- **Operational path first.** The sandbox probe exercises the simulator, not the approved command. Before the request, compare the probe with the approved argv: entry script, slot values, working directory and environment. Name the differences. Make the campaign's first run a short feasibility run on the real path (`--max-s` or a small step count), so a path error costs minutes rather than a long training run.
- Campaign directory `~/.research-harness/<project>/campaigns/<C>/` with `iterations/ discussions/ analysis/ outcomes/` (`auto_launch.py` creates `runs/`, `ledger.jsonl` and `budget.jsonl`). Branch `auto/<C>/incumbent` at the approval's base commit.
- The project's analysis environment and tools are known from its `AGENTS.md` (TensorBoard reader, plotting, video, arrays). Missing library: ask the researcher before the campaign (L1).

Below, `AL` stands for `/usr/bin/python3 -I -S -B <harness>/scripts/auto_launch.py` and `CAMP` for `--grant <grant> --approval <approval> --campaign-dir <dir>`.

## First iteration
Unless contract §6 says otherwise, I001 runs the **baseline replicates** that the noise rule needs (contract seed count). Later effects are judged against this seed spread, never against a single baseline run. A candidate may run on fewer seeds than the baseline, down to one when the contract or a researcher amendment sets a single-seed design; then the baseline is also trained on that seed, so the candidate and the incumbent stay paired, and the noise band is the only guard (say so in the report).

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
   - **Who implements.** Make small changes (weights, configuration, a few lines) yourself. Delegate a Standard-size change (a new reward term or component, an analysis tool, a clear feature) to Codex through the `file-channel`. Give it a task on the iteration branch in its own checkout, and include the hypothesis, the editable prefixes and acceptance criteria fixed before coding. Accept it with `channel_accept.py accept`. Delegate only when Codex can commit in that checkout without a prompt; otherwise the researcher would have to act during the campaign, so implement it yourself. One code writer per checkout. A candidate inside the editable surface needs no code review gate (D-040 P8): the boundary check, the tests and the research discussion cover it.
   - Diagnostic logging is allowed there. If a diagnostic would need a frozen file, compute it after the run from logs or rollouts instead.
   - Run the project's CPU tests (project `AGENTS.md`), commit, then run `auto_launch.py check --commit <sha> ...`.
   - **Kinds of change.** `auto_launch.py check` sees paths only. When contract §6 or an amendment restricts the kind of change further, run the campaign's scope check on the candidate before every `AL run`. Examples: coefficients of existing terms only, parameters held fixed, probe-only factors. The check is a short script in the campaign directory that compares the candidate with its base.
   - If a check fails, fix it (it does not consume budget). If the iteration cannot be built, set `status: abandoned` and record why.
   - Set `status: built`.
3. **RUN.** For each planned run (seeds from the contract count, smoke first if the change is risky):
   `AL run CAMP --repo <repo> --commit <sha> --iteration I<n> --arm <name> --kind train|eval --seed <s> --split val [--max-s <s>] [--slot name=value ...]`
   - The run's scale and stop condition are yours: training length, early stopping, a short **feasibility study** (`--max-s`, or a small iteration count) before a long **full training**. There is no per-run cap; a run may use all that is left.
   - Before launching, compare the expected duration (written in DESIGN) with the remaining budget from `AL status`, and keep enough for the runs the iteration and the campaign still need (seeds, baseline replicates). A run that outruns the remaining budget is stopped (SIGTERM `kill_grace_s` before the budget ends): save checkpoints and metrics periodically so a stopped run still leaves evidence.
   - Only the measured time is charged once the run ends.
   - Start `AL wait` as a background command to be notified when the job ends. Set `status: running`.
   - Exit 3 (`gpu busy`): a harness job or another GPU process is running. Start `AL wait --gpu-idle` in the background and retry; never touch the other process. Exit 4: a normal end (go to Stop rules). Exit 1 or 2: a boundary stop.
   - **While the GPU runs, work on CPU only:** analyze earlier runs, write records, design or build the next iteration on its own branch. Never start another GPU process; D-031 checks go through `AL exec`.
4. **COLLECT.**
   - For each finished RUN, read `finish.json` and write `outcomes/<RUN>.json` (`outcome/1`; primary metric on the validation split, value null unless the run exited 0).
   - Run `redact.py --check` on persisted records.
   - Set `status: analyzing`.
5. **ANALYZE.** Run the analyses your plan chose, in the **project's environment with the project's tools** (its TensorBoard reader, plotting library, and any analysis or visualization scripts it has). Put the short scripts you write in `analysis/` of the campaign directory, never in the harness or a candidate commit. Change the plan if the data demands it, and say why.
   - **Curves:** read the run's TensorBoard logs (job directory) with the project's TensorBoard library; plot the decision metric and the diagnostic terms for the candidate against the incumbent and the baseline, all seeds; write per-tag summaries (last, best, slope over the final window, plateau, instability) as CSV beside the plots. Look at the plots yourself (Read). Judge convergence, plateaus, instability and the diagnostic terms, not only the final value.
   - **Time series and physical quantities:** the project's rollout logs, analyzed and plotted in the project environment. Check physical plausibility: units, magnitudes, limits, contacts, timing.
   - **Video:** record in an `eval` run (budgeted) if the training run does not record, then turn the video into frame sheets.
     - Overview: `ffmpeg -loglevel error -i <video> -vf "fps=1,scale=480:-1,tile=4x2" -frames:v 1 analysis/I<n>/<RUN>-overview.png`.
     - Around an event at time t found in the time series: `ffmpeg -loglevel error -ss <t-1> -t 2 -i <video> -vf "fps=8,scale=480:-1,tile=4x4" -frames:v 1 analysis/I<n>/<RUN>-t<t>.png`.
     - Read the sheets yourself (Read). Neither model takes video directly.
   - **Comparison:** against the incumbent and the baseline, on the same seeds, inside the noise band.
   - **Explanation:** a physical or algorithmic cause that predicts something you could test.

   Write the results and draft analysis sections. Numbers come from records and tools, never typed from memory.
6. **DISCUSS** (proportional to what the result can change).
   - Discuss when the runs bear on the hypothesis. Always discuss an iteration that would adopt a candidate or change the campaign's direction.
   - Do not discuss, and write the reason in section 11, when the evidence replicates a setup already discussed (list that discussion in `discussions` and reuse it), when every run failed for an infrastructure cause (`not-tested`), or when the runs were a feasibility check that decides no verdict.
   - **The pack is the analysis directory** `analysis/I<n>/`: write the analysis outputs there under the names in `DISCUSSION.md` from the start, so nothing is copied or renamed. Add only what the analysis did not produce: `00-prereg.md` (sections 1–7 of the iteration record, verbatim), `50-diff.patch` (`git diff <incumbent> <candidate>`), `60-campaign-digest.md` (a few lines: earlier verdicts, insights, open disagreements), `90-lead-analysis.md` (your draft, read last). `10-metrics.json` is the metrics table your analysis script writes, for the candidate and the incumbent or baseline on the same seeds. Keep raw series (CSV, NPZ) next to their plots so the partner can check them; keep exploratory output it does not need outside the pack (`analysis/scratch/I<n>/`; `--evidence-dir` takes every file under `analysis/I<n>/`). Images are attached to the prompt, so include the ones the hypothesis needs, not every plot. Run `redact.py --check` on the pack.
   - **Split the analysis, not the conclusion.** Give the partner a lens of its own in the request: for example, you take the decision metric, the success rates and the learning trends, and the partner takes the physical behaviour, failure modes and anomalies in the time series and frames. Do not have both run the same analysis. On the point that decides the verdict, both still judge from the raw evidence.
   - Write the request from `templates/DISCUSSION-REQUEST.md` (what to discuss, without your answer). Run:
     `/usr/bin/python3 -I -S -B <harness>/scripts/review_run.py run --kind discussion --repo <repo> --commit <candidate> --tree <tree> --request <req> --out discussions/I<n>.r1.md --author-family claude --codex <abs native codex path> --evidence-dir analysis/I<n>`
   - A round 2 is allowed only if you disagree on a point that would change the decision. There is never a round 3. Respect contract §6's campaign cap.
   - You do not need to agree. Record each disagreement. If it is testable, it may become the next hypothesis.
   - Record usage with `usage_record.py` (stage `discussion-round-<k>`).
7. **DECIDE.** Fill the iteration's decision fields and set `status: decided`.
   - **Verdict:** `supported`, `refuted`, `inconclusive` (inside the noise band, or the criteria are not met either way) or `not-tested` (the runs could not test it). Judge against the criteria written in DESIGN, not criteria made up afterwards.
   - **Decision:** `adopt` only by contract §6's adoption rule on the primary metrics, with the guardrails holding. Otherwise `reject` or `park`.
   - **Reasons:** cite the evidence and the discussion, including where you overruled it.
   - **Insight:** always. A refuted hypothesis is a result.
   - **Next:** the next hypothesis or the open question.
   - On `adopt`, fast-forward `auto/<C>/incumbent` to the candidate. Branches are never deleted.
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
  - continuing would need a change to a primary metric, the evaluator, a frozen file, seeds, the split, the budget or a safety limit, unless it is a researcher amendment inside the approval (below);
  - continuing would need the test split or hardware;
  - `auto_launch.py` refuses for any reason other than `gpu busy` or budget;
  - a state you cannot classify.
- **At either end:**
  - run one campaign-level discussion (`--kind discussion`, iteration `campaign`) when the claim spans iterations (an adopted candidate, or two or more discussed candidate iterations); otherwise reuse the last iteration's discussion and say so in the report;
  - run `exp_audit.py --auto-ledger <dir>/budget.jsonl --plan <dir>/ledger.jsonl --packets <dir>/runs --outcomes <dir>/outcomes --runs-root <runs-root>/<project> --eval-split val ...` on the campaign claim (`--seeds` applies to every arm in `--arms`: when arms ran on different seed sets, such as a 3-seed baseline and single-seed candidates, audit them in one call per seed set);
  - write `REPORT.md` from `templates/REPORT.md`;
  - copy the campaign directory into the target repo `experiments/auto/<C>/` in one records commit on a local branch;
  - end with `NEEDS-INPUT — campaign <C> ended (<reason>); report at ...`.

## Resume (new or restarted session)
1. `AL status CAMP`: remaining budget, and each RUN's state (`live`, `finished`, `interrupted`, `released`). When no job runs, the tool first finalizes what a stopped supervisor left open (launched → `interrupted`, never started → `released`).
2. Read the iteration records in order and find the latest one not at `decided` or `abandoned`. Continue from its `status`:
   - `designed` → BUILD;
   - `built` → RUN;
   - `running` → wait or COLLECT;
   - `analyzing` → ANALYZE or DISCUSS, depending on whether a discussion file exists.
3. Check the branch heads against the records. A RUN that was interrupted counts as a failed run. If you rerun it, use a new RUN with the reason recorded.

## Researcher amendments
The researcher may change the design during a campaign (for example the number of seeds per run) without a new approval, if the change stays inside the installed approval and grant: seeds from the approval's seed list, the approved split, budget, frozen files and evaluator. Before the next run, record it in `<campaign dir>/AMENDMENTS.md`: the date, the instruction verbatim, the contract rules it replaces, and its limitations. Follow it from then on, and list it in `REPORT.md`. A change outside the approval (a frozen file, the evaluator, a metric, the split, the budget) still needs a new approval.
- **Narrowing the kind of change** (for example "only coefficients of the existing terms, no new terms") is an amendment.
  - Write the allowed changes as a rule a script can check, and add the scope check (BUILD).
  - An iteration already built or running outside the new scope is abandoned. Stop its run if it is still live, and record why. A stopped run is not an infrastructure failure.
  - Earlier iterations stay valid if they fit the new scope.
- **Probe-only factors.** The researcher may allow a factor to be varied to measure its effect while fixing its final value. A candidate with that factor away from its final value is never adopted: its result is evidence only, and the next adoptable candidate returns the factor to its final value.
- **Identity refactors.** A refactor the researcher allows, such as splitting a shared parameter into per-group ones with the shared value as the default, does not change the measured behaviour.
  - Commit it on its own and confirm it with the project's baseline-equality tests.
  - Use it as the base for later candidates and for the scope check.
  - The incumbent keeps its measured commit.

## Never
- Touch the held-out test split, hardware, the robot network, `sudo`, the protected store, or the researcher's GPU processes (never signal a process the harness did not start).
- Change a primary metric, the evaluator, frozen files, seeds, the split or the budget on your own. That is a boundary stop (a researcher amendment inside the approval is not).
- Run a GPU job outside `auto_launch.py`, or two GPU jobs at once.
- Delete or hide a run, a candidate, or a failed iteration. Never report a subset of seeds, or a best-of-N without saying N.
