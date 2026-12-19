# Harness data schemas (v1)

Step 3.1 (IMPLEMENTATION_PLAN).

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
| mandatory_checks | list of check | Each: `{"id": str, "argv": [str,...], "runs_in": "codex-sandbox" \| "human"}`; `argv[0]` is an absolute path or a bare command resolved inside the sandbox |
| research | object or null | `{"approval_sha256": hex, "budget": {...}}` for research tasks |
| issued_at | time | |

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
| verdict | `"accepted"` | Only positive decisions use acceptance/1 |
| reasons | list of strings | Empty |
| decided_at | time | |

## rejection/1 (lead writes, lead store `rejections/<TASK>.<time>.<random>.json`, never overwritten)
`{"schema": "rejection/1", "task_id": str, "reasons": [str], "decided_at": time}`. Reasons are short categories. Check output is never stored (D-013).

**Channel v1 limits (D-019):** `research` must be null, checks must be `codex-sandbox`, and `submitted_commit` is required.

**Staleness:** an acceptance is valid only while every bound digest still matches (task, result, target tree, contract/approval, evidence). Consumers re-check before relying on it (ARCHITECTURE §6).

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
| environment | object | Exact string values (e.g. `"simulator": "2.3.2"`); compared to the run packet |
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
