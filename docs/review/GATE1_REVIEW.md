# Gate 1 review package: checker and launch wrapper (step 3.4)

Status: **awaiting human source review**. Not installed. Nothing here is root-owned yet, and no run has been launched.

## 1. Files under review

Code commit: `f16bb121ced3375e891af0faab42e0f247445003`. Read the exact reviewed bytes with `git show f16bb12:<path>`.

| Path | Lines | sha256 (file) | git blob |
|---|---|---|---|
| `scripts/contract_check.py` | 609 | `fd40a903d35705df42c141eeb911ba2ef311b7deebc7a51060716c92a403a5a9` | `a9f32a10404629eb502f49a38a6db707eacad952` |
| `scripts/research_launch.py` | 118 | `cb1536a8762af366a1663a2ef4141743d38d5bb05e01f2cede4aab1339410828` | `0cfdd3566d90e8ed6d309935a48e76f05c8e71df` |
| `tests/test_contract_check.py` | 486 | `4db58c2af50c5cc148d8908be8f10f48a08584efd36422d92b615fd59d4f6c1e` | `2ec886e9f76ea146fb7b79dbe066332a9bdc2f98` |
| `docs/PROTECTED_OPS.md` | 117 | `375cf24a9b5b402376fcf0c5578bd10d31e93fdde151138bcb1ca257ea28c715` | `25011f8dc7de8bc41a22b2c0fbcab26ff094f439` |

History: `0f42ea0` (first source) → `de06083` (Codex T010 fixes; Codex T011 said "ready for source review") → `3224a24` (T011 partials: precision, disjoint seeds, consume/release, builtin expansion) → `f16bb12` (finalization allowed after expiry). Changes after `de06083` are under Codex delta review T012 (section 7).

Only `contract_check.py` would become root-owned (PROTECTED_OPS §1). `research_launch.py` is installed beside it and imports it from its own directory. Both use the Python standard library only and run under `/usr/bin/python3 -I -S -B`.

## 2. Trust boundary

| Party | Can write | Cannot write |
|---|---|---|
| Human with `sudo` | `/usr/local/lib/research-harness/` (tools), `/var/lib/research-approvals/<P>/` (approval-N.json, budget.jsonl), `/var/lib/research-runs/<P>/<RUN>/src` (sealed snapshot) | — |
| User account (the lead agent, the human without sudo, run processes) | research repo and `.git`, run packet, staging dirs, `~/research-runs/` | any root-owned path above |
| Codex (bwrap sandbox) | its workspace only | everything else (tested: SETUP.md) |

Root is used **only to store files**, by the human, with fixed standard tools (`install`, `mkdir`, `cp`, `chown`, `chmod`, `tee -a`). The checker, the wrapper, and the experiment run as the ordinary user. Both tools exit if `euid == 0` (D-016). No agent-written code ever runs as root.

What the human approves in each record:
- **approval-N.json:** contract digest, base tree, frozen files, editable paths, exact argv template and slot regexes, env, environment, seeds per kind, budget, and expiry.
- **budget.jsonl:** append-only reserve, then consume or release lines.
- **sealed snapshot:** an exact git tree.

## 3. Execution flow

```
lead (user)                           human (user)                         human (sudo, store only)
-----------                           ------------                         -----------------------
draft_approval.py -> draft  ───────►  reviews CONTRACT + draft ─────────►  install approval-N.json (0644 root)
commits code; writes run packet ───►  contract_check export (user) ─────►  cp/chown/chmod -> sealed src
                                      contract_check check --phase reserve  (under flock)
                                        prints one ledger line ─────────►  tee -a budget.jsonl, tail verified
                                      research_launch.py (user)
                                        = check --phase launch, mkdir run dir (exclusive),
                                          launch.json, execve(approved argv, minimal env)
                                      after run: check --phase consume|release ─► tee -a (same lock)
```

`check()` is a single function, `contract_check.py:469–571`. Every phase does the following, in order:
1. Read the approval with no symlink in its path, owner root, not g/o-writable up to `/var/lib/research-approvals`, and from the store dir of its own project. Strict JSON, exact key set.
2. Read the run packet **once**, hash those bytes (`run_sha256`), and validate them. The returned spec holds only validated values. The launcher never re-reads the packet.
3. Check bindings: packet `approval_sha256` equals the approval bytes, project, `approved_by` (not empty and not `PENDING-HUMAN`), expiry (reserve and launch only), environment, env, seeds within the approved list for the declared kind, and argv equal to the template with only slots filled and each slot matching its regex.
4. Check the sealed snapshot:
   - It sits exactly at `/var/lib/research-runs/<P>/<RUN>/src`, with a trusted chain.
   - Walking it finds only root-owned regular files and dirs: no symlinks, no `.git`, no device files.
   - The recomputed git tree hash equals the packet `snapshot_tree`.
   - The verified commit object names that tree.
   - It is diffed against the approved `base_tree` (re-hashed). Every change is inside `editable` and no `frozen` file changes (sha256).
   - The contract file sha256 equals the approval.
5. Read the budget ledger (trusted chain, beside the approval) and parse it with legal transitions. Then check the phase:
   - **reserve:** the RUN ID is new and the run fits the cap.
   - **launch:** exactly one reserve exists for this exact packet and amount, with no overage.
   - **consume/release:** exactly one open reserve exists for this packet.

## 4. Safety decisions → implementation

| Requirement (source) | Implementation | Test(s) |
|---|---|---|
| Root-owned ≠ root-executed (human cond. 3, D-016) | `contract_check.py:575` and `research_launch.py:25` refuse euid 0. PROTECTED_OPS uses sudo only for install/mkdir/cp/chown/chmod/tee. | by inspection |
| Protected approval records (D-006) | `trusted_chain` `:142`, `read_trusted` `:163`, production store path check `:482`, ledger beside approval `:484` | `test_untrusted_approval_or_ledger_mode`, `test_ledger_must_be_canonical` |
| No symbolic links undermining verification (cond. 3) | lstat per path component `:147`; `O_NOFOLLOW` reads `:171`; snapshot walk refuses links `:309` | `test_symlink_in_snapshot` |
| No mutable dependencies or config (cond. 3, D-015) | stdlib only; `-I -S -B`; no config files; git with system/global config off, fsmonitor and hooks off, no replace objects, plumbing only; every object re-hashed `:193–274` | `test_tree_id_matches_git_for_tricky_layouts`, `test_export_ignores_archive_attributes` |
| Strict records (D-015) | duplicate keys and NaN/Inf rejected `:64–81`; exact key sets; bools are not ints | `test_duplicate_key_and_nonfinite`, `test_bool_reservation_rejected` |
| Bind to exact task, commit, contract, evidence (cond. 3) | packet carries task_id, snapshot_commit, snapshot_tree, approval_sha256; checks `:488`, `:510–528`; ledger lines carry run_sha256 + approval_sha256 | `test_commit_must_name_snapshot_tree`, `test_snapshot_tree_mismatch`, `test_contract_changed`, `test_reservation_bound_to_exact_packet` |
| No stale or reused records (cond. 3) | expiry `:494`; packet with launch/outcome refused `:414`; RUN ID reuse refused `:545`; launch needs exactly one open reserve `:554`; exclusive run dir `research_launch.py:67` | `test_approval_digest_mismatch_expiry_and_unsigned`, `test_reused_packet_with_launch_record`, `test_launch_requires_reservation` |
| No silent change of objective or evaluation (safety S-list, D-011) | frozen file sha256 and editable surface `:515–525`; contract digest `:527` | `test_frozen_helper_changed`, `test_change_outside_editable` |
| Seeds and budget not changed by agents (D-017 L1) | seeds within the approved per-kind list, train and eval lists disjoint; integer milli-hour budget; overage blocks | `test_seed_kind_separation`, `test_precision_and_disjoint_seeds`, `test_budget_runs_and_hours`, `test_overage_blocks_further_reservations` |
| Exactly the approved command (D-012) | argv equals template; slots by regex; builtins expanded only at template positions; env equals approved env with a deny list; minimal launch env | `test_extra_or_changed_argv`, `test_argv_slot_value_outside_regex`, `test_env_injection_denied`, `test_builtin_not_expanded_inside_slot_values`, `test_launch_execs_verified_argv_in_run_dir` |
| Human launches in V1 (D-012) | no agent-callable launch path. The wrapper is a CLI the human runs. | procedural |
| Hardware prohibited (S-list) | not in scope of any tool; approvals cover simulator/GPU commands only | procedural |

## 5. Test results (commit `f16bb12`, 2026-12-15)

`/usr/bin/python3 -I -S -B -m unittest discover -s tests -t .` → **Ran 83 tests, OK**. The adapter suite gives 10 OK.

Rejection of invalid, stale, or tampered records:
- **Checker and launcher (`tests/test_contract_check.py`, 39 tests):**
  - F-GATE-2a, 29 negative or binding cases:
    - digest mismatch, expired approval, unsigned approval
    - untrusted mode or owner
    - symlink in snapshot, snapshot tree mismatch, commit not naming the tree
    - changes outside the editable surface, changed frozen helper, changed contract
    - extra or changed argv, slot regex, inconsistent repeated slot, run_id slot
    - env injection, env or environment mismatch, seed kind, disjoint seeds, precision
    - bool types, duplicate keys or NaN, absolute or escaping paths
    - reused packet, reservation bound to a different packet, ledger transitions, overage
    - finalize-once, finalize after expiry
  - F-GATE-2b: editing the original checkout after sealing changes nothing.
  - F-GATE-2c: two concurrent reservations for the last slot through the documented `flock` pipeline → exactly one succeeds.
  - Launch:
    - a packet replaced after validation is not executed
    - exec failure is recorded
    - no reservation → refused
- **File-channel acceptance records (`tests/test_channel_accept.py`, 35 tests):** these cover a separate component, included because condition 3 asks about acceptance records:
  - forged acceptance in the mailbox ignored (F-CH-2f)
  - superseded task (2g)
  - task digest mismatch (2a), task replaced after delivery (2b)
  - forged DONE with a failing check (2d)
  - out-of-scope commit (2e)
  - acceptance goes stale when the target moves (F-ACC-1)
  - rejection records never overwrite
  - sandbox escape (F-ISO-1)
- **Mutation check (earlier, 2026-12-14):** disabling the frozen-file and budget checks made the expected 3 tests fail, so the tests detect those regressions.

Not covered by automated tests: production mode with real root ownership (uid 0). Tests run `check()` with `trusted_uid` = the test user. The root-owned path logic (`:474`, `:482`, `:506–508`) is exercised only in gate 2's toy run.

## 6. Known limitations and open security concerns

### TOCTOU (time of check vs time of use)

| Window | Assessment |
|---|---|
| Path check (`trusted_chain`) → open of approval/ledger | Safe against the user in production: every ancestor is root-owned and not g/o-writable, so no unprivileged party can swap a component. **Not safe** in test mode (user-owned). |
| Run packet read → exec | Closed: read once, hashed, and only validated values are used (`test_packet_replaced_after_validation_is_not_executed`). |
| Snapshot verified → exec | Root-owned and read-only to the user, so the files cannot change. **Open:** anything the run imports *outside* the snapshot (see "Not sealed"). |
| `export` → `sudo cp` (staging dir) | **Open by assumption.** The staging dir is user-writable, and the lead agent runs as the same user. A change there is caught afterwards (sealed tree hash re-verified → refuse), so the result is fail-closed, not undetected. PROTECTED_OPS §3(b): run export and seal back to back. |
| `reserve` check → `tee -a` | Closed only under the documented `flock` wrapper (F-GATE-2c). A human appending without the lock could double-reserve. |
| Launch check → `mkdir` run dir | The run dir is user-owned. Deleting it allows a relaunch of the same reserved RUN. This prevents accidents, not a determined operator. |
| Git object reads | Objects are re-hashed, so a lying object DB is detected. Git still reads the repo's local `.git/config`, which is user-writable. It is mitigated by `-c` overrides and plumbing-only commands, and runs as the user (no escalation). |

### Not sealed or not verified
1. **Editable installs (important for Isaac Lab):** the `isaaclab` env loads IsaacLab and AISL-RL from live folders, not from the sealed snapshot. An Isaac Lab run's training code is therefore **not** covered by the seal until this is solved or accepted per run.
2. **Interpreter and environment:** `argv[0]` (e.g. a conda python) and its site-packages are user-writable and not hashed. The `environment` field is a declared string map that is compared, not measured.
3. **Train vs eval:** the checker enforces seeds by the *declared* kind. It cannot tell whether a command actually trains or evaluates. Bind this in the contract, e.g. with separate scripts in the template.
4. **GPU hours:** declared, not measured; `consume` records what the human enters.
5. **`approved_by`:** a string, not a signature. Its authority comes only from root ownership of the file.
6. **`launch.json`:** stores the resolved argv. Templates must not carry secrets (PROTECTED_OPS §4).
7. **No runtime isolation:** the experiment runs with the user's privileges and network.
8. **Hardlinks or special files in staging:** `cp --no-dereference` copies, then `snapshot_files` refuses anything but regular files and dirs. Ubuntu's `fs.protected_hardlinks=1` stops the user hardlinking root files into staging. This was not tested here.

## 7. Independent review
- Codex T010 (first review) and T011 (re-review, verdict "Gate-1 readiness: YES" for `de06083`).
- T012 (delta `de06083..f16bb12` plus the accuracy of this document): see `docs/study/codex-gate1-delta-review.md` when complete.
