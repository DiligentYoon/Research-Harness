# Gate 1 review package: checker and launch wrapper (step 3.4)

Status: **awaiting human source review**. Not installed. Nothing here is root-owned yet, and no run has been launched.

## 1. Files under review

Code commit: `532fca26c507d86c751115367fe5fb3dfc5c0daa`. Read the exact reviewed bytes with `git show 532fca2:<path>`. **Record the two tool digests yourself.** PROTECTED_OPS §1 compares against the values you paste, not against this checkout.

| Path | Lines | sha256 (file) | git blob |
|---|---|---|---|
| `scripts/contract_check.py` | 695 | `9658cd8e9ca1cd522ce591a573d86613cf4be7a2c744d4c8637534e16be1fc06` | `a8ab9732d1e28dfe5bac7f96e5e95357ca15871e` |
| `scripts/research_launch.py` | 132 | `7f672d68166ea0519afae2cb7fd411dbab19b0090c0d11d1e601795926f75458` | `a726f982d553bf138ecc55eae5e55dd484d17407` |
| `tests/test_contract_check.py` | 668 | `f5766d61adddf40223e6e3b9079a4d1b1d7bd7aef55077addaec41f705204a7a` | `24d9a93efefc6dda2b868621042312cbbb3301e4` |
| `docs/PROTECTED_OPS.md` | 153 | `65ec012128b279c9a6dcc42c04d4c9b8c7e2262bc22927269bb43bfb05308788` | `7339b1455cff1ce1169a9e9f324ce16df348baf3` |

History:
1. `0f42ea0`: first source.
2. `de06083`: Codex T010 fixes; T011 said "ready for source review".
3. `3224a24`, `f16bb12`: T011 partials; finalization after expiry.
4. `1b3a82c`: T012 fixes.
5. `532fca2`: T013 fixes.

Section 7 has the review history. T014 re-reviews this commit and this document.

**Both** Python files are installed root-owned, mode 0644 (PROTECTED_OPS §1). `research_launch.py` imports `contract_check.py` from its own directory. Both use the Python standard library only and run under `/usr/bin/python3 -I -S -B`.

## 2. Trust boundary

| Party | Can write | Cannot write |
|---|---|---|
| Human with `sudo` | `/usr/local/lib/research-harness/` (both tools), `/var/lib/research-approvals/<P>/` (approval-N.json, budget.jsonl), `/var/lib/research-runs/<P>/<RUN>/` (sealed snapshot) | — |
| User account (the lead agent, the human without sudo, run processes) | research repo and `.git`, run packet, approval *draft*, staging dirs, `~/research-runs/` | any root-owned path above |
| Codex, interactive (bwrap, workspace-write) | its workspace, plus `/tmp` and `$TMPDIR` | everything else (SETUP.md) |
| Codex, lead re-runs (`codex sandbox` with `/tmp` and `$TMPDIR` excluded) | the fresh check directory only | everything else (SETUP.md) |

Root is used **only to store files**, by the human, with fixed standard tools: `install`, `mkdir`, `cp`, `chown`, `chmod`, `find -exec chmod`, `tee -a`. The checker, the wrapper, and the experiment run as the ordinary user. Both tools exit if `euid == 0` (checker `:650`, launcher `:26`). No agent-written code runs as root.

**Preconditions, not checked by the tool:**
- **Trusted ancestors.** `trusted_chain` (`:180`) refuses symlinks in every path component, but checks ownership and write bits only up to the store root. The ancestors `/`, `/usr`, `/usr/local`, `/usr/local/lib`, `/var` and `/var/lib` must be root-owned and not g/o-writable. PROTECTED_OPS §1 has the human check this at install.
- **Canonical spellings.** In production, the approval, ledger and snapshot paths must be absolute and normalized (`canonical_abs` `:137`, applied at the start of `check`). The path inspected is then the path opened.

## 3. Execution flow

```
lead (user)                           human (user)                         human (sudo, store only)
-----------                           ------------                         -----------------------
draft_approval.py -> draft  ───────►  reviews CONTRACT + draft,
                                      records its sha256 ──────────────►  install approval-N.json, digest compared
commits; run packet; reports
RUN, commit, tree, packet sha256 ──►  pastes them (format-checked);
                                      contract_check export (user) ─────►  copy into a root-only 0700 dir, refuse
                                                                            non-file/dir entries, chown, exact modes,
                                                                            then publish (0755)
                                      reserve under flock (LOCKED_APPEND,
                                        --expect-run-sha256) ───────────►  tee -a + fsync, tail verified
                                      research_launch.py (user, --expect-run-sha256):
                                        check --phase launch, exclusive run dir (held by fd),
                                        launch.json, fchdir, execve(approved argv, minimal env)
                                      after run: consume or release (LOCKED_APPEND) ─► tee -a
```

`check()` (`contract_check.py:510–647`) does the following, in order, for every phase:
1. **Inputs.** Production paths must be canonical. Then:
   - Load the approval: trusted chain (no symlinks; root-owned and not g/o-writable up to `/var/lib/research-approvals`), strict JSON, exact key set, non-integer numbers kept as exact decimals.
   - Read the run packet **once** and hash those bytes. The digest must equal `--expect-run-sha256`, the packet digest the human reviewed (`:528`). The returned spec holds only validated values, and the launcher never re-reads the packet.
   - Check, *after* loading both, that the approval sits in its own project's store dir (`:530`) and the ledger beside it (`:533`).
2. **Bindings:**
   - `approved_by` is not empty and not `PENDING-HUMAN` (`:534`)
   - packet `approval_sha256` equals the approval bytes (`:537`)
   - project
   - expiry, for reserve and launch only (`:542`)
   - environment map and env
   - seeds within the approved list for the declared kind (`:550`)
   - argv equal to the template with only slots filled by regex (`:551`, `check_argv` `:487`)
3. **Sealed snapshot:**
   - exact location with a trusted chain (`:557–558`)
   - the walk (`snapshot_files` `:331`) refuses symlinks (`:347`), entries not root-owned or g/o-writable, setuid/setgid/sticky bits on **any** entry (`:352`), a `.git` entry at **any** depth (`:354`), and non-regular files
   - the recomputed git tree hash equals packet `snapshot_tree` (`:561`)
   - the verified commit object names that tree (`:563`)
   - the diff against the approved `base_tree`, whose listing is re-derived to its tree id (`tree_files` `:294`; base blobs are not read), stays inside `editable` (`:573`), with no `frozen` file changed (`:565–576`)
   - the contract sha256 equals the approval (`:578`)
4. **Budget ledger:**
   - It must end with a newline (`:584`). It is replayed with legal transitions (`parse_ledger` `:458`) and one exact-decimal unit conversion (`units` `:103`).
   - One open-reservation test, shared by launch, consume and release (`:597`): exactly one reserve for this packet digest, approval digest, and amount.
   - **reserve:** RUN ID new (`:603`), run fits the cap (`:605`).
   - **launch:** reservation open, no overage (`:616`).
   - **consume:** hours on the grid, 0 or more.
   - **release:** frees exactly the stored reserve and takes no hours.
   - Every generated line is replayed against the ledger before it is printed (`:610`, `:632`).

## 4. Safety requirements → implementation

"Enforced" means the tool refuses on its own. "Procedural" means it depends on the human following PROTECTED_OPS.

| Requirement (source) | Kind | Implementation | Test(s) |
|---|---|---|---|
| Root-owned ≠ root-executed (human cond. 3, D-016) | enforced + procedural | euid refusal (checker `:650`, launcher `:26`). sudo appears only in store commands (standard tools). | `test_every_documented_block_passes_bash_syntax_check` (syntax only); otherwise by inspection |
| Protected approval records (D-006) | enforced, given root-owned ancestors and canonical paths | `trusted_chain` `:180`, `read_trusted` `:201`, `canonical_abs` `:137`, store dir `:530`, ledger `:533` | `test_untrusted_approval_or_ledger_mode`, `test_ledger_must_be_canonical`, `test_cli_refuses_user_owned_store`, `test_protected_paths_must_be_canonical` |
| Approval installed = approval reviewed (D-006) | procedural | PROTECTED_OPS §2: digest recorded at review and pasted (format-checked), compared before and after install | `test_every_documented_block_passes_bash_syntax_check` |
| Packet launched = packet reviewed (cond. 3) | **enforced** | `--expect-run-sha256` is required by both CLIs; the bytes read must match (`:528`) | `test_packet_bytes_must_match_expected_digest`, `test_cli_requires_expected_packet_digest_and_strict_hours` |
| No symlinks undermining verification (cond. 3) | enforced | per-component lstat `:186`; `O_NOFOLLOW` `:209`; snapshot walk `:347` | `test_symlink_in_snapshot` |
| No mutable dependencies or config (cond. 3, D-015) | enforced for the tool's own inputs, with a residual | stdlib only; `-I -S -B`; no config files; git with system/global config, fsmonitor, hooks and replace objects off; plumbing only. Objects **that are read** are re-hashed (`read_objects` `:231`); the base tree is verified through its listing. **Residual:** git reads the repo's user-writable `.git/config`, mitigated by the `-c` overrides and hash verification. | `test_tree_id_matches_git_for_tricky_layouts`, `test_export_ignores_archive_attributes` |
| Strict records (D-015) | enforced | duplicate keys and NaN/Inf refused (`:69–86`); exact key sets; bools are not ints; exact decimals | `test_duplicate_key_and_nonfinite`, `test_bool_reservation_rejected`, `test_exact_decimal_units` |
| Bind to exact task, commit, contract, evidence (cond. 3) | **partial** | **Enforced:** packet bytes = reviewed digest; packet ↔ approval digest; snapshot tree ↔ commit; contract digest; frozen files; packet digest in every ledger line. **Procedural:** the link to the task's *acceptance* (file channel). `contract_check` never reads acceptance records, results, or evaluation evidence. The human takes the digests from the lead's report, which states the accepted task. | `test_commit_must_name_snapshot_tree`, `test_snapshot_tree_mismatch`, `test_contract_changed`, `test_reservation_bound_to_exact_packet` |
| No stale or reused records (cond. 3) | enforced, within the stated bounds | expiry `:542`, which covers reserve and launch only (earlier approval versions stay valid until their expiry); packet with launch/outcome `:455`; RUN reuse `:603`; shared open-reservation test `:597`; exclusive run dir **within one runs root** (launcher `:68`) | `test_approval_digest_mismatch_expiry_and_unsigned`, `test_reused_packet_with_launch_record`, `test_launch_requires_reservation`, `test_finalize_shares_full_reservation_binding` |
| No silent change of objective or evaluation files (D-011) | enforced for **sealed files only** | frozen sha256 and editable surface (`:565–576`); contract digest (`:578`). Code loaded from outside the snapshot (editable installs, the interpreter) is not covered. | `test_frozen_helper_changed`, `test_change_outside_editable` |
| Seeds and budget not changed by agents (D-017 L1) | enforced for the **declared** values | seeds within the approved per-kind list, train and eval disjoint; exact milli-hours | `test_seed_kind_separation`, `test_precision_and_disjoint_seeds`, `test_exact_decimal_units`, `test_units_grid_bounds_and_overflow`, `test_budget_runs_and_hours`, `test_overage_blocks_further_reservations` |
| Exactly the approved command (D-012) | enforced for argv and env | argv equals template; slots by regex; builtins expanded only at template positions; env equals approved env with a deny list; minimal launch env (launcher `:85`) | `test_extra_or_changed_argv`, `test_argv_slot_value_outside_regex`, `test_env_injection_denied`, `test_builtin_not_expanded_inside_slot_values`, `test_launch_execs_verified_argv_in_run_dir` |
| Human launches in V1 (D-012) | **procedural** | the wrapper has no operator identity check; it is the human's CLI | — |
| Hardware prohibited (S-list) | **procedural** | depends on contract review of the approved executable; no tool inspects what a command does | — |

## 5. Test results (commit `532fca2`, 2026-12-15, lead host)

`/usr/bin/python3 -I -S -B -m unittest discover -s tests -t .`:
- **100 tests, OK.** That is 57 checker/launcher, 35 file channel, and 8 experiment tools.
- Adapter suite: 10 OK.
- Codex's independent run at `1b3a82c`: all 48 checker tests passed. The 5 nested sandbox channel tests cannot run inside Codex's own sandbox, as expected.

Checker and launcher tests (`tests/test_contract_check.py`, 57), by layer:
- **FGate2a (42 tests): `check()` positives and refusals, helpers, and CLI argument handling.**
  - Positive `check()` paths:
    - valid reserve then launch
    - consume and release finalization
    - release after expiry
    - late consume with zero usage
    - expected-digest match
  - Refusals:
    - approval: digest mismatch, expired, unsigned, untrusted mode or owner, user-owned store through the CLI
    - snapshot: symlink, setuid bit on a file, setgid bit on a dir, nested `.git`, tree mismatch, commit not naming the tree
    - contents: changes outside the editable surface, changed frozen helper, changed contract
    - argv: extra or changed argv, slot regex, inconsistent repeated slot, run_id slot
    - env and seeds: env injection, env or environment mismatch, seed kind, disjoint seeds
    - values: bool types, duplicate keys or NaN, absolute or escaping paths
    - ledger: reused packet, reservation bound to another packet, ledger transitions, overage, unterminated ledger in every phase
    - finalization: shared binding (wrong approval digest or amount), release with hours, consume without hours, packet digest mismatch
  - Helper unit tests: `units` (grid, bounds, huge integers, exact decimals, float repr), `hours_out`, `canonical_abs`, resolver builtins.
  - CLI: `verify-ledger`; argument checks for the missing or invalid expected digest and strict `--gpu-hours`.
- **FGate2c (5 tests): the documented shell pipeline.**
  - Runs the *exact* `LOCKED_APPEND` text from PROTECTED_OPS.md, with one substitution (`sudo /usr/bin/tee` → `/usr/bin/tee`). The outer invocation is rebuilt the same way: `flock`, `env -i PATH=/usr/bin:/bin`, `bash -euo pipefail -c`.
  - The producer entry point is a shim that calls `contract_check.main` with the test's uid.
  - Cases:
    - two concurrent reservations for the last slot (exactly one succeeds)
    - finalize forms, with refusals appending nothing
    - successful release
    - guards stop empty, multi-line, and failing producers, appending nothing
    - every `bash` block in PROTECTED_OPS passes `bash -n`
  - Two writers racing is covered. **A launch racing a release is not.**
- **Launch (5 tests): the launcher process.**
  - verified argv run in the run dir, with ambient `PYTHONPATH` dropped
  - no reservation → refused
  - packet replaced after validation is not executed
  - exec failure recorded
  - receipt writes follow the opened dir after a rename (in-process; `fchdir` after a rename is not exercised)
- **Other:** FGate2b (1) checks that editing the checkout after sealing changes nothing. GitParity (3) and SchemaExamples (1).
- **Mutation checks (lead host):**
  - 2026-12-14: disabling the frozen-file and budget checks failed 3 tests.
  - 2026-12-15:
    - weakening the shared finalize binding and removing the newline guard failed exactly the 2 tests aimed at them
    - restoring the old `&&` guard in PROTECTED_OPS failed `test_guards_stop_empty_multiline_and_failing_producers`

File-channel tests (`tests/test_channel_accept.py`, 35) belong to a **different component**: the lead's acceptance of Codex work (F-CH-2a–g, F-ACC-1, F-ISO-1). The checker does not consume these records.

**Not covered by automated tests:**
- Production mode with real root ownership (`trusted_uid` 0, `canonical_abs` in `check`, `:530`, `:557–558`). This is planned for the toy run after gate 2 (IMPLEMENTATION_PLAN 3.5–3.6).
- The privileged seal commands themselves.
- Crash durability.
- A launch racing a release.

## 6. Known limitations and open security concerns

### TOCTOU (time of check vs time of use)

| Window | Assessment |
|---|---|
| Review → install of tools and approval | The drafts stay user-writable until installed. **Procedural:** the human records digests at review, pastes them, and PROTECTED_OPS §1–2 compare them before and after install. |
| Path check → open of approval/ledger | Safe against the user in production, *given* root-owned ancestors and canonical spellings (the latter enforced). Not safe in test mode (user-owned). |
| Packet reviewed → reserve or launch reads it | **Closed.** The bytes read must equal the pasted reviewed digest (`:528`). |
| Run packet read → exec | **Closed.** Read once, and only validated values are used. |
| `export` → privileged copy (staging) | **Open by assumption.** The stage is mode 0700 but owned by the same user as the lead agent. The copy is populated and normalized in a root-only (0700) directory: non-file/dir entries refused, exact modes 0644/0755. It is published only after that. Tracked-byte changes are then refused by the tree hash, so they are *detected after the copy, not prevented*. Empty directories can survive. |
| Snapshot verified → exec | Root-owned, so the files cannot change. **Open:** the interpreter and anything imported from outside the snapshot. |
| Launch check → exec vs a concurrent release | **Open.** A launch that passed its check can exec after the same RUN was released and its capacity re-reserved. Expiry is evaluated at each check's instant. **Procedural:** one operator per ledger; release only with positive knowledge that block (d) was never run. |
| Reserve and finalize check → `tee -a` | **Closed under the documented lock** (FGate2c): separate guards for empty and multi-line output, fixed env, fsync. A crash can still leave an unterminated line; every phase then refuses until a manual reconciliation. |
| Run dir claim | Exclusive only *within one runs root*. Between `mkdir` and opening the fd, a same-user process could swap the directory (assumption). After the open, the receipt and cwd follow the opened directory. The `{run_dir}` argv value and `RESEARCH_RUN_DIR` are path strings. |
| Git object reads | Objects that are read are re-hashed. Git still reads the user-writable local `.git/config`. It runs as the user, so there is no escalation. |

### Not sealed or not verified
1. **Editable installs (important for Isaac Lab):** the `isaaclab` env loads IsaacLab and AISL-RL from live folders, so an Isaac Lab run's training code is **not** covered by the seal until this is resolved or accepted per run.
2. **Interpreter and environment:** `argv[0]` and its site-packages are user-writable and unhashed. `environment` is a declared map that is compared, not measured.
3. **Snapshot hash scope:** the hash covers git-representable entries. Empty dirs are not hashed and can exist in the seal.
4. **Train vs eval:** enforced by *declared* kind only.
5. **GPU hours:** declared, not measured.
6. **`approved_by`:** a string, not a signature. Its authority comes from root ownership.
7. **Approval versions:** a new version does not revoke an earlier unexpired one, and budgets are counted per approval digest.
8. **Settlement dependencies:** finalizing re-verifies the snapshot, the packet, and git objects. Keep them until the RUN is finalized. Before a tool upgrade, finalize open RUNs and replay each ledger with the new version (`verify-ledger`). No production ledger exists yet, so there are no legacy rows.
9. **`launch.json`:** stores the resolved argv, so templates must not carry secrets.
10. **No runtime isolation:** the experiment runs with the user's privileges and network.
11. **Hardlinks in staging:** Ubuntu's `fs.protected_hardlinks=1` stops the user hardlinking root files into staging. This was not tested here.

## 7. Independent review
- **Codex T010 and T011:** "Gate-1 readiness: YES" for `de06083`.
- **Codex T012** (`docs/study/codex-gate1-delta-review.md`): 2 BLOCKING, 9 MAJOR, 4 MINOR. Fixed in `1b3a82c` and the first revision of this document.
- **Codex T013** (`docs/study/codex-gate1-rereview.md`): "package accurate: NO; ready: NO", with 1 BLOCKING, 5 MAJOR, 4 MINOR. Disposition in `532fca2`:
  - **BLOCKING, staging published before validation:** fixed. The seal is populated and normalized in a root-only dir and published afterwards. This document now says detection after the copy, not prevention.
  - **MAJOR:**
    - Off-grid rounding and huge integers: fixed (exact decimals; type and bounds before scaling).
    - Empty-output guard: fixed (separate guards and a fixed env; tested with fake producers).
    - Packet compared separately from the bytes read: fixed (`--expect-run-sha256` enforced).
    - Release checklist: fixed (positive knowledge required; absence of evidence is supporting only).
    - Path spellings: fixed (`canonical_abs` in production).
  - **MINOR:**
    - Dir fd gap: documented, and the fd is closed on failure paths.
    - Placeholders: fixed (fail-closed variables; `bash -n` test).
    - Labels and test statements: narrowed in this document.
    - T012 inventory: corrected to 4 MINOR.
  - **Still open, as stated limitations:** launch racing release, runs-root uniqueness, the mkdir→open interval, crash durability beyond fsync, and the procedural acceptance link.
- **Codex T014:** re-review of `1b3a82c..532fca2` and this document (`docs/study/codex-gate1-rereview2.md`).
