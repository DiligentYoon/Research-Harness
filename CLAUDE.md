@AGENTS.md

# Claude Code specifics
- You are the `lead` Herdr agent. Load the `herdr` skill before controlling panes or agents.
- Codex cannot reach the Herdr socket from its sandbox. Delegate with `herdr agent prompt codex "Execute task <ID> ..."` and collect results from `.harness/channel/results/`.
- Use a background `herdr agent wait codex` instead of sleep loops.
- Stop at human gates. Present decisions to the researcher in Korean.
