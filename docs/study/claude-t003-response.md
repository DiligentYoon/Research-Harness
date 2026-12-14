# Lead response to T003 (design review of revision 1)

All 13 findings were accepted. Revision 2 changes:

| Finding | Fix (where) |
|---|---|
| B1 worker-writable acceptance | Issued task copy and acceptance moved to the lead store `~/.research-harness/<project>/` (Codex can't write: T004 c). Lead re-runs mandatory checks on the submitted snapshot. Full change-set scope check. Only a matching positive record closes a task. (ARCH §4, §6; D-002) |
| B2 approval ≠ actual launch | Machine-readable approval payload (frozen incl. imported helpers, command template, env, seeds, budget, expiry). Root-owned checker and payload. Sealed snapshot checked before each smoke, train, and eval launch. v1 launches human-operated; agent checks advisory. (ARCH §7; D-006, D-012) |
| B3 overstated isolation; precedence | Measured trust-boundary table (T004: /tmp writable, no sockets, devices untested; Claude Code has no OS sandbox). Root ownership protects approvals from both agents. Safety S1–S8 above human instruction; S7 absolute. (ARCH §2; D-011; AGENTS.md; SETUP) |
| M1 domain/eval acceptance | Domain check catalog (ARCH §9). Contract freezes checkpoint selection, split, exclusions, CI method, seed count, decision rule. F-SCI-2. |
| M2 allowlist attribution, worktrees | Additions attributed. using-git-worktrees → ADAPT (L108/L122 overridden). The lead assigns checkouts; a denial means STOP or explicit serialization. (D-003; MATRIX C9) |
| M3 evidence labels | MATRIX rows relabelled (Skills CLI global P / project E; channel v0 P / v1 E; Herdr session restore U). |
| M4 privacy | Redaction at evidence collection (D-013); removed from contract-check. F-PRIV-1. |
| M5 restart and budget | RUN ≠ TASK; reservation before launch; job identity captured immediately; ambiguous RUN held for the human; F-REC-1 extended. (D-005; ARCH §7) |
| M6 ordering | Schemas and fixture specs first (3.1); CPU-executable boundary tests with controls (3.10); F-CH-3 (no reject-all); release gate separate from benchmark. |
| M7 dependencies, W2 scope | Step 3.0 dependency inventory with human approval; 3.9 adds restore, exclusion, and validator fixtures; W2 uses W1 through acceptance only; approval points listed per step. |
| N1 paths | Fixed in REFERENCE_STUDY. |
| N2 status, identity | README/PROGRESS mark re-review pending; model recorded as GPT family + UI-reported name. |
| N3 duplicate records | Storage map with one owner per kind of fact (ARCH §4). |

## Revision 3 (response to T005)
| Finding | Fix |
|---|---|
| B1 partial | Accept rule 0: result ID/task digest match, terminal DONE, stale rejection; explicit positive review required; result digest bound in the acceptance record. |
| B2 partial / V1 | Checker takes approval + run packet + root-owned budget state + snapshot; `base_tree` in the approval; reused RUN IDs rejected; root-owned `research-launch` creates a sealed read-only copy, checks, reserves (one sudo), then execs the verified argv. |
| B3 partial | Socket claims scoped to the tested IPv4 TCP case; `/tmp` added to REFERENCE_STUDY; store and parent permissions verified at install (step 3.4). |
| M3 partial | OpenResearch enforcement claim → UNSUPPORTED (no code found). |
| N1 partial | MuJoCo statements scoped to the inspected files; Lyapunov absence scoped to inspected sources. |
| V2 | Acceptance re-runs in `codex sandbox -c sandbox_mode="workspace-write"` on a fresh clone (PROVEN: `$HOME` read-only, socket EPERM). Simulator checks human-run; the lead validates evidence. D-014, F-ISO-1. |
| V3 | Steps 3.0–3.3 use v0 + manual digest-bound review; v1 mandatory after F-CH-1…3 and F-ISO-1. |
| V4 | Strict JSON with duplicate-key rejection in the trusted path (D-015). |
| V5 | Step references fixed (3.9; AGENTS 3.2). |
