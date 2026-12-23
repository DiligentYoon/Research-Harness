# Harness data schemas (v1)

Conventions:
- All machine-read records are **strict JSON** (D-015): UTF-8; duplicate keys rejected; `NaN`, `Infinity`, and `-Infinity` rejected; no comments.
- Validation is stdlib Python in the consumers; there is no JSON-Schema library, because that would be a dependency install (L1).
- Every record carries `"schema": "<kind>/<version>"`.
- Paths are **POSIX, relative, normalized**: no `..` segments, no leading `/`, no empty segments. Symlinks are rejected where files are hashed.
- Digests are lowercase hex SHA-256 of the exact file bytes. A tree digest is the git tree hash (`git rev-parse <commit>^{tree}`).
- Times are ISO-8601 with an offset.

Channel records (task, result) are Markdown files whose **first block** is a fenced ```json block holding the record. Free text may follow. The result's **last line** is the status line.

## task/1 (lead writes; issued copy in the lead store; delivered copy in the worker mailbox)

| Field | Type | Rule |
|---|---|---|
| schema | `"task/1"` | |
| id | string `T[0-9]{3,}` | Unique per project, never reused; retries get a new ID |
| parent | string or null | **Supersession only:** the task this one replaces (retry). Issuing a child closes the parent to submissions. Follow-ups to an accepted task use `parent: null` and cite the earlier task ID in `goal` |
| project | string `[a-z0-9][a-z0-9_-]*` | |
| owner | `"lead"` | Issuer |
| worker | string | Herdr agent name |
| checkout | string | Absolute path of the worker checkout (validated by the lead, not by the worker) |
| base_commit | 40-hex | Commit the work starts from |
| goal | string | |
| allowed_writes | list of path prefixes | Non-empty; relative, normalized |
| exclusions | list of path prefixes | Take precedence over `allowed_writes` |
| mandatory_checks | list of check | Each: `{"id": str, "argv": [str,...], "runs_in": "codex-sandbox" \| "human"}`; `argv[0]` is an absolute path or a bare command resolved inside the sandbox. Optional (D-035): `"parallel_safe": bool` (absent = false: the check runs alone), `"resources": [label,...]` (checks sharing a label never overlap, e.g. `gpu`, `port-8080`, `sim-domain-1`), `"timeout_s": int` 1..3600 (absent = 900) |
| research | object or null | `{"approval_sha256": hex, "budget": {...}}` for research tasks |
| issued_at | time | |
| tier | `"routine"` \| `"standard"` \| `"critical"` | Optional; absent = `standard`. Fixes the acceptance's `required_gates` (D-038) |

## result/1 (worker writes in its mailbox)

| Field | Type | Rule |
|---|---|---|
| schema | `"result/1"` | |
| id | string | Must equal an issued task ID |
| task_sha256 | hex | Digest of the task file **as issued** |
| submitted_commit | 40-hex or null | Null when the worker could not commit (candidate commit made by the lead) |
| submitted_tree | 40-hex | git tree of the submission |
| changed_paths | list of paths | As claimed by the worker; the lead recomputes and doesn't trust this |
| checks | list | Each: `{"id": str, "exit_code": int or null, "skipped_reason": str or null}`; exactly one of the two is non-null |
| evidence | list | Each: `{"path": relpath, "sha256": hex}` |
| runs | list of RUN IDs | |
| blockers | list of strings | |

Last line of the file: `STATUS: DONE`, `STATUS: BLOCKED — <reason>`, or `STATUS: NEEDS-INPUT — <question>`.

## acceptance/1 (lead writes, lead store only)

| Field | Type | Rule |
|---|---|---|
| schema | `"acceptance/1"` | |
| task_id, task_sha256 | | Issued digest |
| result_sha256 | hex | Exact result file bytes |
| target_commit, target_tree | 40-hex | What was re-run and reviewed |
| contract_sha256, approval_sha256 | hex or null | Required when the task has `research` |
| evidence | list `{path, sha256}` | Re-hashed by the lead |
| reruns | list | `{"id", "exit_code", "context": "codex-sandbox-workspace-write" \| "human"}` |
| review | object or null | `{"result_sha256", "author_families": [..], "reviewer_family", "relation": "different-family" \| "same-family" \| "unknown", "verdict": "approve" \| "reject"}` |
| tier, required_gates | string, list | The issued task's tier and the gates it needs: `["deterministic"]`, or for `critical` `["deterministic", "cross-family-review"]` (D-038). Records written before D-038 lack both and mean `["deterministic"]` |
| verdict | `"accepted"` | Only positive decisions use acceptance/1. It is the deterministic gate only: a task is final when every required gate passed; a Critical task needs completion/1 as well |
| reasons | list of strings | Empty |
| decided_at | time | |

## rejection/1 (lead writes, lead store `rejections/<TASK>.<time>.<random>.json`, never overwritten)
`{"schema": "rejection/1", "task_id": str, "reasons": [str], "decided_at": time}`. Reasons are short categories. Check output is never stored (D-013).

**Channel v1 limits (D-019):** `research` must be null, checks must be `codex-sandbox`, and `submitted_commit` is required.

**Staleness:** an acceptance is valid only while every bound digest still matches (task, result, target tree, contract/approval, evidence). Consumers re-check before relying on it (ARCHITECTURE §6).

## review/1 (reviewer writes; skill cross-model-review, D-034)

Markdown file whose first block is a ```json record; free text may follow. Template: `skills/cross-model-review/templates/review-result.md`.

| Field | Type | Rule |
|---|---|---|
| schema, id | `"review/1"`, string | |
| round | int ≥ 1 | Rounds are consecutive |
| previous | null or `{review_sha256, disposition_sha256}` | Null in round 1; later rounds bind the previous round's two files |
| extra_round_reason | string or null | Required from round 3 |
| target_commit, target_tree, diff_base | 40-hex | Round 1: diff base = the change base the lead names (`--change-base`). Later: the previous round's target (delta review) |
| bindings | object | `task_sha256`, `result_sha256`, `acceptance_sha256`, `contract_sha256`, `approval_sha256` (hex or null), `evidence` `[{path, sha256}]`. In the final round, evidence is re-hashed from the target tree; task, result and acceptance digests are compared with `--acceptance` (itself stale-checked); contract and approval with `--contract`/`--approval` or the acceptance; a digest nothing confirms refuses the gate |
| author_family, reviewer_family | strings `[a-z0-9][a-z0-9._-]*` | Family labels (`claude`, `gpt`, ...; `unknown` if not known). The gate requires both to equal what the round's review-run/1 manifest recorded |
| reviewer_model | string | Model as the reviewer reports it; observational (D-039 Level C). The gate takes the reviewer's family from the backend the lead selected, recorded in the manifest, and compares no model strings |
| dimensions | list | Distinct values of `implementation` (required), `research-integrity`, `math` |
| scope | object | `files_inspected` (non-empty), `commands_run`, `not_inspected` |
| intent | object | `intended_change`, `must_preserve` |
| project_rules | object | `{"path": "REVIEW.md" \| null, "sha256": hex \| null, "considered": ["R-01", ...]}`; must match the target tree |
| risk_surfaces | list | Distinct values of `interface`, `state`, `concurrency`, `timing`, `resource-lifetime`, `persistence`, `security`, `safety`, `hardware-command-path`, `research-integrity` |
| findings | list | `{"id": "F<n>", "severity": "BLOCKING" \| "MAJOR" \| "MINOR", "location", "rule": "R-<nn>" \| null, "invariant", "scenario", "evidence"}` |
| coverage | list | `{"criterion", "verifier": str \| null}`; null = not covered |
| prior_findings | list | Round ≥ 2: every BLOCKING/MAJOR finding of any earlier round not yet closed, `{"round", "id", "status": "resolved" \| "unresolved" \| "withdrawn"}`. `resolved` needs a reviewed tree that differs from the one the finding was made on; `withdrawn` is refused for a CONFIRMED finding; `unresolved` carries it to the next round. `review_run.py` lists these findings for the reviewer in `review-prefill.json` |
| reproduction | null or object | `{"quantity", "reported", "reproduced", "match": bool}`; the first three are non-empty strings; writing numbers with their unit (e.g. `"81,521 tokens"`) is recommended, not required |
| verdict | `"approve"` \| `"reject"` | `reject` only for a BLOCKING or MAJOR finding (new, or an earlier one still `unresolved`); MINOR findings alone give `approve` |

## review-run/1 (`scripts/review_run.py`; published create-only at `<--out>.run.json` before the review itself; D-038, D-039)

What the runner launched and bound, not what the review says about itself. Bound fields are Level B evidence (D-039); `models`, `model_provider` and `session_log` are observational metadata (Level C) that the gate never compares.

| Field | Type | Rule |
|---|---|---|
| schema, round | `"review-run/1"`, int | |
| target_commit, target_tree | 40-hex | `--commit`, `--tree` |
| author_family | string | `--author-family`; the runner refuses a backend of the same family |
| reviewer | object | `{"backend": "codex" \| "claude", "provider": "openai" \| "anthropic", "family": "gpt" \| "claude", "executable", "requested_model": str \| null, "session_id", "fresh_session": true, "workspace": "<tmp>/review-run-<x>/workspace", "models": [..], "model_provider": str \| null, "session_log": null \| {"kind": "codex-rollout" \| "claude-transcript", "path", "sha256"}}`. Provider and family follow from the backend the lead selected; `executable` is the realpath of the absolute path the lead named; `models`, `model_provider` and `session_log` record what the CLI reported, when it did (observational) |
| inputs | object | sha256 of what the reviewer was given: `request_sha256`, `review_format_sha256`, `review_procedure_sha256`, `previous_review_sha256` and `previous_disposition_sha256` (null in round 1), `evidence` `[{name, sha256}]` |
| review_sha256 | hex | The published review file |
| exit_code | `0` | |
| started_at, finished_at | time | |

Binding (D-039 Level B): the runner checks `--commit`/`--tree`, starts a fresh reviewer process on a clean workspace of that commit (no resume; claude with a session id the runner generates and the invocation must report back), gives it the request and inputs named with their sha256 in the prompt, and takes the invocation's own output artifact (codex `-o`, claude's JSON `result`) as the authoritative review; it publishes only a `review/1` artifact from a reviewer that exited 0 in time with an observed session id. `review_check.py` checks the manifest's bindings (round, review file, target, families, previous records, a distinct session per round); it does not re-read provider transcripts. Intentionally not guaranteed, outside the V2 reviewer authority (D-039): reviewer filesystem visibility, provider-internal context turns and event order, provider and model identity, the last transcript message, and helper processes of the trusted CLI. One run publishes to an `--out` at a time (an exclusive `flock` on `<--out>.lock`, released by the kernel when the run's process ends); a review-run/1 manifest a stopped run left without its review is moved aside (`.orphan-<random>`) by the next run; anything else at that name refuses the run (a FIFO, device or directory at once, never waited on), and no `--out` may end in `.run.json` or `.lock`. The backend executable is named by absolute path (`--codex`, `--claude`, or `--backend B --exe`), never searched for; its realpath is what runs and what the manifest records. The reviewer's `PATH` is `/usr/bin:/bin`, never the caller's; `review_git.py` runs `/usr/bin/git` by path. The manifest and logs are written as the same user: evidence of what ran, not a signature.

## disposition/1 (lead writes after validating each finding)

| Field | Type | Rule |
|---|---|---|
| schema | `"disposition/1"` | |
| review_id, review_sha256 | string, hex | The exact review file |
| findings | list | One entry per finding: `{"id", "validation": "CONFIRMED" \| "FALSE" \| "UNVERIFIED", "evidence", "action": "fixed" \| "no-action" \| "limitation" \| "open", "note": str \| null}`. FALSE → no-action; CONFIRMED → fixed, open, or limitation (MINOR only); UNVERIFIED → open or limitation; a limitation needs a note |
| decided_at | time | |

## review-gate/1 (`scripts/review_check.py`; printed, and kept create-only in the lead store `reviews/<subject>.r<n>.<time>.<random>.json` with `--store`)
`{"schema", "gate": "pass" | "refused", "reasons", "target_commit", "target_tree", "rounds", "relation", "author_family", "reviewer_family", "reviews": [{id, round, review_sha256, disposition_sha256, run_sha256, request_sha256, backend, session_id, models, verdict, findings}], "findings": {total, confirmed, false, unverified}, "required_gates", "subject", "task_id", "task_sha256", "acceptance_sha256", "decided_at"}`: `subject` is `--subject` (or null); `task_id`, `task_sha256` and `acceptance_sha256` name the task and acceptance the decision was made for (null without `--acceptance`); the printed decision adds `completion` (null, or `{path, written}`). Families come from the manifests. A malformed or unbound input gives `gate: refused` with one reason.

## completion/1 (`scripts/review_check.py`; lead store `completion/<TASK>.json`, create-only; D-038)
`{"schema": "completion/1", "task_id", "tier", "required_gates", "target_commit", "target_tree", "task_sha256", "result_sha256", "acceptance_sha256", "review_gate": {"record": "reviews/<file>", "record_sha256", "rounds", "relation", "author_family", "reviewer_family", "reviews": [{review_sha256, disposition_sha256, run_sha256, request_sha256}]}, "decided_at"}`. Written only when the review gate passed with `--acceptance` of a task whose `required_gates` include `cross-family-review`, with `--store` that acceptance's store and `--subject` its task, `--change-base` the issued task's `base_commit` (the review covers the whole accepted change), and a final round that binds the task and result digests: every required gate passed for one commit and tree. `completion/<TASK>.json` is the only record that makes a Critical task final. `channel_accept.py stale` reports `final` only when the acceptance carries the gates its issued task's tier requires; the issued task is present and still has the acceptance's `task_sha256`; the completion binds this task id, task and result digests, the current acceptance, commit and tree; and the stored review-gate record it names is unchanged, passed, a different-family review of that commit and tree, and was made for this same subject, task id, task digest and acceptance digest. A decision for another task is never used, whatever commit it names.

## usage/1 (`scripts/usage_record.py record`; lead store `usage/<subject>.<stage>.<time>.<random>.json`, create-only; D-036)

| Field | Type | Rule |
|---|---|---|
| schema | `"usage/1"` | |
| subject, stage, actor | strings | Subject = task or review ID; stage e.g. `implementation`, `review-round-1`, `review-round-2`, `rerun`, `other` |
| provider, source | string or null, string | `codex-rollout` (openai), `claude-transcript` / `claude-print-json` (anthropic), `none` (no model) |
| tier | `routine` \| `standard` \| `critical` \| null | |
| window | object | `{"since", "until", "wall_seconds"}`; entries count when since ≤ timestamp < until |
| usage_available, reason | bool, string or null | False with a reason when the source is unreadable, empty in the window, malformed, or `none` ("LLM usage: none") |
| responses, models | int, list | Model responses summed; models as reported |
| input_tokens | int or null | Every input token read, cached or not (Anthropic: input + cache read + cache creation, listed in `derived`) |
| cached_input_tokens, cache_write_input_tokens | int or null | Cache reads; cache writes |
| output_tokens, reasoning_output_tokens | int or null | Reasoning as reported (Anthropic: `output_tokens_details.thinking_tokens`) |
| total_tokens | int or null | As reported (OpenAI) or input + output (Anthropic, listed in `derived`) |
| reported | object | Sums of the provider's own fields under its own names |
| derived | list | Fields computed by addition from reported fields; nothing is ever estimated |
| recorded_at | time | |

A field missing from any entry in the window is null. A malformed entry makes the whole record unavailable with all counts null.

## approval/1 (human writes; root-owned store; read by contract-check)

| Field | Type | Rule |
|---|---|---|
| schema | `"approval/1"` | |
| project | string | |
| contract_path, contract_sha256 | relpath, hex | |
| base_tree | 40-hex | The editable-surface diff is computed against this tree |
| frozen | list | `{"path": relpath, "sha256": hex}`, file entries only (directories are expanded to files when the approval is drafted) |
| editable | list of path prefixes | |
| command | object | `{"argv_template": [str,...], "slots": {"<name>": "<full-match regex>"}, "env": {"NAME": "value"}}`. `{name}` placeholders are allowed only as entire argv elements; the builtins `{snapshot}` / `{run_dir}` only as one leading prefix. A slot used twice must have one value. Slot `seed` must equal the packet's single seed; slot `run_id` must equal the RUN ID. `env` is the **exact** environment added at launch; loader and interpreter variables are refused |
| environment | object | Exact string values (e.g. `"simulator": "1.0.0"`); compared to the run packet |
| seeds | object | `{"train": [int], "eval": [int]}` |
| budget | object | `{"runs": int, "gpu_hours": number}` |
| expires | time | |
| approved_by, approved_at | string, time | |

## run/1 (run packet + manifest; lead prepares; the launch fills `launch`)

| Field | Type | Rule |
|---|---|---|
| schema | `"run/1"` | |
| run_id | string `R[0-9]{3,}` | Never reused (checked against the budget ledger) |
| task_id | string | |
| project | string | |
| kind | `"train"` \| `"eval"` | Seeds must come from the approval's list of this kind |
| approval_sha256 | hex | |
| snapshot_commit, snapshot_tree | 40-hex | |
| argv | list of strings | Must match the approval template with valid slot values |
| env | object of strings | Must equal the approval's `command.env` exactly |
| environment | object | Must equal approval `environment` |
| seeds | list of ints | Subset of approval seeds |
| reservation | object | `{"runs": 1, "gpu_hours": number}` |
| launch | object or null | `{"pid": int, "host": str, "started_at": time}` |
| outcome | object or null | `{"exit_code": int, "run_dir": str, "artifacts": [{path, sha256}]}` |

## budget/1 (root-owned append-only JSONL ledger; one object per line)

`{"schema": "budget/1", "kind": "reserve" | "consume" | "release", "run_id": str, "approval_sha256": hex, "run_sha256": hex, "runs": 1, "gpu_hours": number >= 0, "at": time}`

Rules:
- Per RUN: exactly one `reserve`, then at most one `consume` (actual use) **or** `release` (never started; same amount).
- Every line repeats the reservation's `approval_sha256` and `run_sha256` (the sha256 of the exact run packet bytes).
- Used = Σ over non-released runs of max(reserved, consumed), in integer milli-GPU-hours. An overage therefore blocks further reservations.

## launch/1 (written by research-launch, create-only, in `~/research-runs/<project>/<RUN>/`)
`launch.json`:
`{"schema": "launch/1", "state": "exec", "run_id", "task_id", "run_sha256", "approval_sha256", "snapshot_commit", "snapshot_tree", "dependencies", "argv", "env_names", "pid", "host", "started_at"}`
`dependencies` (D-027): one `{"path", "checkout", "gitlink", "head", "clean": true}` per gitlink in the snapshot commit, as checked at launch; `[]` without submodules.

`imports.json` (written create-only by `sealed_entry.py` before the research script starts): `{"schema": "imports/1", "run_id", "snapshot", "executable", "prefix", "python", "flags", "policy", "dependencies", "script", "sys_path", "dropped", "modules"}`. Each `modules` entry has `origin`, `locations` and a provenance `source`: `snapshot`, `dependency` (with `path`, `gitlink`), `distribution` (with `distributions` name→version or `"unknown"`), or `unknown`. Same-user evidence, not independent enforcement.

`launch_failed.json` (exec failed): `{"schema": "launch/1", "state": "exec-failed", "error"}`.

The run packet itself is never modified, including its `launch` and `outcome` fields: they stay null in the packet, which is bound by its digest. What happened is recorded separately.

## plan/1 (experiment ledger line, `experiments/ledger.jsonl`; one per RUN, append-only)
`{"schema": "plan/1", "run_id", "arm", "kind": "train"|"eval", "seed": int, "split": "train"|"val"|"test", "selected_on": null|"val", "run_sha256"}`.
Identity never changes: a second line for the same RUN is refused. Status is derived from evidence by `exp_audit.py`, not written.

## outcome/1 (`experiments/outcomes/<RUN>.json`; collected after the run)
`{"schema": "outcome/1", "run_id", "run_sha256", "exit_code": int, "metric": str, "value": number|null, "artifacts": [{"path": relpath under the run dir, "sha256"}]}`.
`value` is null unless the run succeeded. Every artifact must exist under the run dir with that digest.

Examples: `schemas/examples/{valid,invalid}/`. Every invalid example states the rule it violates in its filename.

## Autonomous mode records (D-040; `docs/AUTONOMOUS.md`)

These records are used only by Autonomous Research Mode. Human-directed records keep their formats. Autonomous mode reuses `approval/1`, `run/1`, `budget/1`, `launch/1`, `plan/1` and `outcome/1` with the location and field notes below.

### autonomy/1 (human writes; root-owned, beside the approval in `/var/lib/research-approvals/<project>/autonomy-<n>.json`)

| Field | Type | Rule |
|---|---|---|
| schema | `"autonomy/1"` | |
| project | string | Equals the approval's project |
| campaign | string `C[0-9]{3,}` | Unique per project |
| approval_sha256 | hex | The approval this grant extends, in the same store directory. That approval must have no line in the protected ledger (one approval, one mode) |
| run_ids | `{"from": int, "to": int}` | Inclusive range of RUN numbers (`R<from>`…`R<to>`, ≥ 3 digits). Must not overlap another grant of the project |
| budget | `{"runs": int ≥ 1, "gpu_hours": number}` | Each ≤ the approval's budget. GPU-hours are job wall time |
| kill_grace_s | int 5…600 | Time between TERM and KILL, paid from the budget: a run gets SIGTERM `kill_grace_s` before its reservation ends. There is no per-run time cap; a run reserves the remaining budget (or the lead's `--max-s` + grace) |
| kinds | non-empty subset of `["train", "eval"]` | Run kinds the lead may launch |
| slots | object `{name: regex}` | Narrowing only: each name is a slot of the approval's template, and a value must full-match both regexes. Used, for example, to exclude held-out test evaluation |
| sandbox | `{"rw_extra": [abs path], "devices_extra": [abs path under /dev]}` | Extra writable paths (e.g. a framework cache; never under `/run`, `/tmp` or `/var/tmp`, which are masked in the sandbox) and extra device nodes, only under `/dev/dri/` or `/dev/nvidia` and resolving to a DRM or NVIDIA character device (e.g. a render node). The network namespace cannot be relaxed |
| gpu_shared | bool | false: refuse to launch while any other compute process uses the GPU |
| expires | time | The effective expiry is the earlier of this and the approval's |
| approved_by, approved_at | string, time | As in `approval/1` (`approved_by` not empty or `PENDING-HUMAN`) |

### Campaign ledger (`budget/1`, user-owned)
Location: `~/.research-harness/<project>/campaigns/<C>/budget.jsonl`. Written only by `auto_launch.py` under `flock`; never typed by hand. The lines and transitions are exactly `budget/1`. `approval_sha256` is the approval's digest. A reservation is `wall_s + kill_grace_s` hours rounded up to 0.001. `consume` is the supervisor's measured wall time (≤ the reservation). `release` appears only for a RUN whose job was never started (`unlaunched`, or stopped by `STOP` before the job started). **Used** differs from Human-directed Mode, where a person declares the time: a consumed RUN counts its consumed (measured) time, an open RUN its reservation, a released RUN nothing.

### run/1, plan/1, launch/1 in autonomous mode
- `run/1` packets and `plan/1` lines are generated by `auto_launch.py run` into the campaign directory (`runs/<RUN>.json`, `ledger.jsonl`). `task_id` holds the iteration id `I[0-9]{3,}`. Packets stay immutable.
- `launch/1` (`<runs-root>/<project>/<RUN>/launch.json`) carries two extra fields: `"mode": "auto"` and `"grant_sha256"`. The job's writable directory is `<RUN>/job` (`RESEARCH_RUN_DIR`) and its read-only export is `<RUN>/src` (`RESEARCH_SNAPSHOT`). Outcome artifact paths are relative to `<RUN>/` (e.g. `job/...`).

### finish/1 (`<runs-root>/<project>/<RUN>/finish.json`, create-only)
`{"schema": "finish/1", "run_id", "run_sha256", "state": "exited" | "timeout" | "sandbox-failed" | "interrupted", "exit_code": int | null, "wall_s": number | null, "started_at": time | null, "ended_at": time | null}`, plus `finalized_at` for `interrupted`.
- The supervisor writes it when the job ends. `exit_code` is the sandbox's exit status (a job ended by signal n shows 128 + n). `timeout` means the run's limit L ended the job (the remaining budget or `--max-s` + grace: SIGTERM at L − `kill_grace_s`, SIGKILL at L − 1 s). `sandbox-failed` means the sandbox never started the job.
- `interrupted` is written later by `auto_launch.py` when it finds a launched RUN whose supervisor is gone (`exit_code`, `wall_s` and `ended_at` null, `started_at` from `launch.json`; consumed from that start until the finalization, at most the reservation).
- `exp_audit.py --auto-ledger` requires `finish.json` for every launched RUN and counts every state except `exited` with exit code 0 as a failed run (value null, an outcome value for it blocks), in every denominator. A seed may repeat within an arm (a rerun is a new RUN; every attempt counts).

### iteration/1 (lead writes; `<campaign dir>/iterations/I<n>.md`)
A Markdown file whose first block is a fenced ```json record. The required sections follow (template `skills/autonomous-research/templates/ITERATION.md`).

| Field | Type | Rule |
|---|---|---|
| schema, id, campaign | `"iteration/1"`, `I[0-9]{3,}`, `C[0-9]{3,}` | |
| status | `designed` \| `built` \| `running` \| `analyzing` \| `decided` \| `abandoned` | Updated by the lead as the iteration advances; used for resume |
| motivated_by | list of iteration ids | Earlier iterations whose insight or disagreement led to this one |
| incumbent_commit | 40-hex | The candidate was branched from this commit |
| candidate_branch, candidate_commit | string, 40-hex or null | `auto/<C>/I<n>` |
| runs | list of RUN ids | Every RUN of this iteration, failed ones included |
| metrics | `{"primary": [name], "diagnostic": [name]}` | Primary names equal contract §6. Diagnostic names are free |
| verdict | null \| `supported` \| `refuted` \| `inconclusive` \| `not-tested` | Hypothesis verdict against the criteria written before the run. `not-tested`: the runs could not test it (e.g. a crash) |
| decision | null \| `adopt` \| `reject` \| `park` | Candidate decision. `adopt` makes it the incumbent. `park` keeps it for later combination |
| discussions | list `{path, sha256}` | The `discussion/1` files used, an earlier iteration's included when it is reused; empty when the iteration was not discussed (section 11 gives the reason) |
| decided_at | time or null | |

### discussion/1 (`review_run.py --kind discussion`; `<campaign dir>/discussions/I<n>.r<k>.md`)
A Markdown file whose first block is a fenced ```json record with exactly the fields below. The runner publishes it with a `review-run/1` manifest that carries `"kind": "discussion"` and, as `inputs`, `request_sha256`, `format_sha256`, `procedure_sha256`, `previous_round_sha256` and the evidence list. `review_check.py` never consumes discussions: they are advisory (D-039 Level B/C).

| Field | Type | Rule |
|---|---|---|
| schema, id, iteration, round | `"discussion/1"`, string, `I[0-9]{3,}` or `"campaign"`, 1 or 2 | Round 2 only on a decision-relevant disagreement |
| target_commit, target_tree | 40-hex | Equal the runner's `--commit` and `--tree` |
| reviewer_family | string | As in `review/1`; the manifest is authoritative |
| interpretation | string | Independent reading of the results |
| hypothesis_assessment | `supported` \| `refuted` \| `inconclusive` \| `cannot-tell` | |
| expected_vs_actual | string | Where the results differ from the recorded predictions, and why |
| alternative_explanations | list of strings | |
| proposals | list `{"kind": "reward" \| "algorithm" \| "analysis" \| "experiment", "text"}` | |
| next_hypotheses | list of strings | Each falsifiable |
| disagreements | list of strings | Points where the reviewer disagrees with the lead's draft analysis |
| evidence_used | list of strings | Input names the reviewer actually examined (frame sheets included) |
