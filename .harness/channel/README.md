# File channel (bootstrap protocol v0)

Purpose: task/result handoff between Herdr-managed agents when the callee's
sandbox cannot reach the Herdr socket (Codex workspace-write sandbox blocks
AF_UNIX connect to ~/.config/herdr/herdr.sock).

- Lead writes `tasks/<ID>.md` (brief), then wakes the worker with
  `herdr agent prompt <worker> "Execute task <ID>: read .harness/channel/tasks/<ID>.md" --wait`.
- Worker writes `results/<ID>.md`. Its last line MUST be one of:
  `STATUS: DONE` | `STATUS: BLOCKED — <reason>` | `STATUS: NEEDS-INPUT — <question>`.
- Worker-initiated handoff: worker writes `requests/<RID>.md` and ends its turn
  with the line `REQUEST <RID>`. Lead detects it after `herdr agent wait`.
- Herdr lifecycle (idle/done) = submission/turn signal only. The result file is
  the only acceptance evidence. Never resend a task after a timeout without
  first reading the worker pane and the results directory.
