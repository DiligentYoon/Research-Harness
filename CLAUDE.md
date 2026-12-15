@AGENTS.md

# Claude Code specifics (lead)
- You are the `lead` Herdr agent. Load the `herdr` skill before controlling panes or agents.
- Codex cannot reach the Herdr socket from its sandbox. Delegate with `herdr agent prompt codex "Execute task <ID> ..."`, wait with a background `herdr agent wait codex` (no sleep loops), and read `.harness/channel/results/`.
- Keep issued tasks and acceptance records in the lead store `~/.research-harness/<project>/`, never in a worker checkout.
- Re-run worker checks only inside `codex sandbox -c sandbox_mode="workspace-write"` on a fresh clone (D-014). You have no OS sandbox, so never execute worker-submitted code directly.
- Stop at L1 gates. Present decisions to the researcher in Korean.
- Communication policy (AGENTS.md, D-020): every message to the human is in Korean, including status updates, questions, warnings, and approval requests. Technical identifiers, commands, and logs stay verbatim. Task briefs, code, docs, and commits stay in English.
