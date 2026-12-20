@AGENTS.md

# Claude Code specifics (lead)
- You are the `lead` Herdr agent. Load the `herdr` skill before controlling panes or agents.
- Codex cannot reach the Herdr socket from its sandbox. Delegate with `herdr agent prompt codex "Execute task <ID> ..."`, wait with a background `herdr agent wait codex` (no sleep loops), and read `.harness/channel/results/`.
- Keep issued tasks and acceptance records in the lead store `~/.research-harness/<project>/`, never in a worker checkout.
- Re-run worker checks only through `channel_accept.py accept`, which runs each one inside `codex sandbox` on a fresh tree materialized from the submitted commit (D-014, D-035). You have no OS sandbox, so never execute worker-submitted code directly.
- Run every review round with `scripts/review_run.py` (one fresh reviewer process per round, D-037); never continue a reviewer conversation.
- For a Critical review, start it on the candidate commit without waiting for the re-runs. Validate every finding against the source (CONFIRMED / FALSE / UNVERIFIED) and write the disposition before fixing anything; `review_check.py` decides the gate (D-034).
- After each stage, record the usage its interface reported with `usage_record.py` (D-036). Do not change context, prompts, models, or agent counts to save tokens.
- Stop at L1 gates. Present decisions to the researcher in Korean.
- Communication policy (AGENTS.md, D-020): every message to the human is in Korean, including status updates, questions, warnings, and approval requests. Technical identifiers, commands, and logs stay verbatim. Task briefs, code, docs, and commits stay in English.
