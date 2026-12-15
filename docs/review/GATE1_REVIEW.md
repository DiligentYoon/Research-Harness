# Gate 1 review package: checker and launch wrapper (step 3.4)

Status: **awaiting human source review**. Not installed. Nothing here is root-owned yet, and no run has been launched.

## 1. Files under review

Code commit: `2bc132b8d5a2c6ee79424b55742984504acd249b`. Read the exact bytes with `git show 2bc132b:<path>`. The two tools and PROTECTED_OPS are byte-identical to `5179585`, the commit Codex T016 reviewed; only the test file changed after it. **Record the two tool digests yourself.** PROTECTED_OPS §1 compares against the values you paste, not against this checkout.

| Path | Lines | sha256 (file) | git blob |
|---|---|---|---|
| `scripts/contract_check.py` | 721 | `b039df635dfc08ac9e106ea74cbe41ba2ef812b5e4fe94325c6dc98225c8a048` | `82e6e9e7aa75f3673f454630e9a449b25672d3fe` |
| `scripts/research_launch.py` | 140 | `29360040b634d2523609bf4c06d825936d3088d2a69f1f998a24b19b64c5bb81` | `f4479c981590f4cf65dd674a234614ce961cf7f8` |
| `tests/test_contract_check.py` | 801 | `3f6addf68c5b1cd3ed794fcfcad1bca90799aec50a19c16ed2600b926f19159c` | `48900bf709c5c2109f840a6207dbe861cfbd322f` |
| `docs/PROTECTED_OPS.md` | 162 | `ab76d989f95d2fc77776d43059d0e1e7881a15a0ff103d233a7240fdeb95aa6d` | `e9da7627aec9632734d6482a270bcc635fad24fa` |

History:
1. `0f42ea0`: first source (Codex T010 reviewed it).
2. `de06083`: T010 fixes (T011 said "ready for source review").
3. `3224a24`, `f16bb12`: T011 partials; finalization after expiry.
4. `1b3a82c`: T012 fixes.
5. `532fca2`: T013 fixes.
6. `2211076`: T014 fixes.
7. `5179585`: T015 fixes (Codex T016: ready for human source review).
8. `2bc132b`: test-only follow-up to T016.

Section 7 has the review history.

**Both** Python files are installed root-owned, mode 0644 (PROTECTED_OPS §1). `research_launch.py` imports `contract_check.py` from its own directory. Both use the Python standard library only and run under `/usr/bin/python3 -I -S -B`.

## 2. Trust boundary

| Party | Can write | Cannot write |
|---|---|---|
| Human with `sudo` | `/usr/local/lib/research-harness/` (both tools), `/var/lib/research-approvals/<P>/` (approval-N.json, budget.jsonl), `/var/lib/research-runs/<P>/<RUN>/` (sealed snapshot) | — |
| User account (the lead agent, the human without sudo, run processes) | research repo and `.git`, run packet, approval *draft*, staging dirs, `~/research-runs/` | any root-owned path above |
| Codex, interactive (bwrap, workspace-write) | its workspace, plus `/tmp` and `$TMPDIR` | everything else (SETUP.md) |
| Codex, lead re-runs (`codex sandbox` with `/tmp` and `$TMPDIR` excluded) | the fresh check directory only | everything else (SETUP.md) |

Root is used **only to store files**, by the human, with fixed standard tools: `install`, `mkdir`, `cp`, `chown`, `chmod`, `find -exec chmod`, `tee -a`. The checker, the wrapper, and the experiment run as the ordinary user. Both tools exit if `euid == 0` (checker `:673`, launcher `:26`). No agent-written code runs as root.

**Precondition, not checked by the tool:** trusted ancestors. `trusted_chain` (`:182`) refuses symlinks in every path component, but checks ownership and write bits only up to the store root. The ancestors `/`, `/usr`, `/usr/local`, `/usr/local/lib`, `/var` and `/var/lib` must be root-owned and not g/o-writable. PROTECTED_OPS §1 has the human check this at install.

**Enforced in production:** canonical spellings. The approval, ledger and snapshot paths must be absolute and normalized (`canonical_abs` `:139`, at the start of `check`), so the path inspected is the path opened.

## 3. Execution flow

```
lead (user)                           human (user)                         human (sudo, store only)
-----------                           ------------                         -----------------------
draft_approval.py -> draft  ───────►  reviews CONTRACT + draft,
                                      records its sha256 ──────────────►  install approval-N.json, digest compared
commits; run packet; reports
TASK, RUN, commit, tree, packet
sha256 (accepted task named) ──────►  pastes them (format-checked);
                                      checks COMMIT names TREE;
                                      contract_check export (user) ─────►  copy into a root-only 0700 dir; type gate;
                                                                            chown; five-digit exact modes; verify
                                                                            (types, owner, special bits); publish
                                      reserve under flock (LOCKED_APPEND, ARGS incl.
                                        --expect-run-sha256, --expect-task,
                                        --expect-commit) ───────────────►  tee -a + fsync, tail verified
                                      research_launch.py (user, same ARGS):
                                        check --phase launch, exclusive run dir (held by fd),
                                        launch.json, fchdir, execve(approved argv, minimal env)
                                      after run: consume or release (LOCKED_APPEND) ─► tee -a
```

`check()` (`contract_check.py:515–645`) does the following, in order, for every phase:
1. **Inputs.** Production paths must be canonical. Then:
   - Load the approval: trusted chain (no symlinks; root-owned and not g/o-writable up to `/var/lib/research-approvals`), strict JSON, exact key set, non-integer numbers kept as exact decimals.
   - Read the run packet **once** and hash those bytes. Before decoding them, the digest must equal `--expect-run-sha256` (`:532`). From the same decoded bytes, `task_id` must equal `--expect-task` (`:537`) and `snapshot_commit` must equal `--expect-commit` (`:539`). Two commits can share a tree, so the tree checks alone would not bind the commit. The CLIs require all three arguments; the in-process `check()` helper accepts their omission for trusted callers. The checker enforces *equality to the supplied values*; their *provenance* (that they come from the lead's report of an accepted task) is procedural. The returned spec holds only validated values, and the launcher never re-reads the packet. Numeric decoding errors are refusals (`loads` `:82`).
   - Check, *after* loading both, that the approval sits in its own project's store dir (`:541–542`) and the ledger beside it (`:543–544`).
2. **Bindings:**
   - `approved_by` is not empty and not `PENDING-HUMAN` (`:545`)
   - packet `approval_sha256` equals the approval bytes (`:548`)
   - project
   - expiry, for reserve and launch only (`:554`)
   - environment map and env
   - seeds within the approved list for the declared kind (`:561`)
   - argv equal to the template with only slots filled by regex (`:562`, `check_argv` `:492`)
3. **Sealed snapshot:**
   - exact location with a trusted chain (`:568–569`)
   - the walk (`snapshot_files` `:333`) checks the root itself for owner, mode and special bits (`:342`), then refuses symlinks (`:352`), entries not root-owned or g/o-writable, setuid/setgid/sticky bits on any entry (`:357`), a `.git` entry at any depth (`:359`), and non-regular files
   - the recomputed git tree hash equals packet `snapshot_tree` (`:572`)
   - the verified commit object names that tree (`:574`)
   - the diff against the approved `base_tree`, whose listing is re-derived to its tree id (`tree_files` `:296`; base blobs are not read), stays inside `editable` (`:584`), with no `frozen` file changed (`:576–587`)
   - the contract sha256 equals the approval (`:589`)
4. **Budget ledger:**
   - A nonempty ledger must end with a newline (`:595`); the initial empty ledger is valid. It is replayed with legal transitions (`parse_ledger` `:463`) and one exact-decimal unit conversion (`units` `:105`).
   - One open-reservation test, shared by launch, consume and release (`:608`): exactly one reserve for this packet digest, approval digest, and amount.
   - **reserve:** RUN ID new (`:614`), run fits the cap (`:616`).
   - **launch:** reservation open, no overage (`:627`).
   - **consume:** hours on the grid, 0 or more.
   - **release:** frees exactly the stored reserve and takes no hours.
   - Every generated line is replayed against the ledger before it is printed (`:621`, `:643`).

## 4. Safety requirements → implementation

"Enforced" means the tool refuses on its own. "Procedural" means it depends on the human following PROTECTED_OPS.

| Requirement (source) | Kind | Implementation | Test(s) |
|---|---|---|---|
| Root-owned ≠ root-executed (human cond. 3, D-016) | enforced + procedural | euid refusal (checker `:673`, launcher `:26`). sudo appears only in store commands (standard tools). | `test_every_documented_block_passes_bash_syntax_check` (syntax only); otherwise by inspection |
| Protected approval records (D-006) | enforced, given root-owned ancestors and canonical paths | `trusted_chain` `:182`, `read_trusted` `:203`, `canonical_abs` `:139`, store dir `:541–542`, ledger `:543–544` | `test_untrusted_approval_or_ledger_mode`, `test_ledger_must_be_canonical`, `test_cli_refuses_user_owned_store`, `test_protected_paths_must_be_canonical` |
| Approval installed = approval reviewed (D-006) | procedural | PROTECTED_OPS §2: digest recorded at review and pasted (format-checked), compared before and after install | `test_every_documented_block_passes_bash_syntax_check` |
| Packet launched = packet reviewed (cond. 3) | **enforced equality** to the supplied digest, task and commit; **procedural** provenance of those values | Both CLIs require `--expect-run-sha256`, `--expect-task` and `--expect-commit`. The digest is checked before decoding (`:532`), and task and commit are checked from the same bytes (`:537`, `:539`). The human pastes them from the lead's report (PROTECTED_OPS §3). | `test_packet_bytes_must_match_expected_digest`, `test_task_and_commit_bound_from_the_same_bytes`, `test_cli_requires_expected_packet_digest_and_strict_hours` |
| No symlinks undermining verification (cond. 3) | enforced | per-component lstat `:188`; `O_NOFOLLOW` `:211`; snapshot walk `:342`, `:352` | `test_symlink_in_snapshot` |
| No mutable dependencies or config (cond. 3, D-015) | enforced for the tool's own code and config; **constrained** for git (the local `.git/config` remains a mutable input) | stdlib only; `-I -S -B`; no config files; git with system/global config, fsmonitor, hooks and replace objects off; plumbing only. Objects **that are read** are re-hashed (`read_objects` `:233`); the base tree is verified through its listing. **Residual:** git reads the repo's user-writable `.git/config`, mitigated by the `-c` overrides and hash verification. | `test_tree_id_matches_git_for_tricky_layouts`, `test_export_ignores_archive_attributes` |
| Strict records (D-015) | enforced | duplicate keys, NaN/Inf and undecodable numbers refused (`:69–90`); exact key sets; bools are not ints; exact decimals | `test_duplicate_key_and_nonfinite`, `test_bool_reservation_rejected`, `test_exact_decimal_units`, `test_exceptional_numeric_tokens_are_rejections` |
| Bind to exact task, commit, contract, evidence (cond. 3) | **partial** | **Enforced:** packet bytes = reviewed digest; packet ↔ approval digest; snapshot tree ↔ commit; contract digest; frozen files; packet digest in every ledger line. **Procedural:** the link to the task's *acceptance* (file channel). `contract_check` never reads acceptance records, results, or evaluation evidence. The human takes task, packet digest, commit and tree from the lead's report, which names the accepted task. The checker then requires the packet bytes to carry exactly that digest, task and commit. | `test_commit_must_name_snapshot_tree`, `test_snapshot_tree_mismatch`, `test_contract_changed`, `test_reservation_bound_to_exact_packet` |
| No stale or reused records (cond. 3) | enforced, within the stated bounds | expiry `:554`, which covers reserve and launch only (earlier approval versions stay valid until their expiry); packet with launch/outcome `:460`; RUN reuse `:614`; shared open-reservation test `:608`; exclusive run dir **within one runs root** (launcher `:69`) | `test_approval_digest_mismatch_expiry_and_unsigned`, `test_reused_packet_with_launch_record`, `test_launch_requires_reservation`, `test_finalize_shares_full_reservation_binding` |
| No silent change of objective or evaluation files (D-011) | enforced for **sealed files only** | frozen sha256 and editable surface (`:576–587`); contract digest (`:589`). Code loaded from outside the snapshot (editable installs, the interpreter) is not covered. | `test_frozen_helper_changed`, `test_change_outside_editable` |
| Seeds and budget not changed by agents (D-017 L1) | enforced for the **declared** values | seeds within the approved per-kind list, train and eval disjoint; exact milli-hours | `test_seed_kind_separation`, `test_precision_and_disjoint_seeds`, `test_exact_decimal_units`, `test_units_grid_bounds_and_overflow`, `test_budget_runs_and_hours`, `test_overage_blocks_further_reservations` |
| Exactly the approved command (D-012) | enforced for argv and env | argv equals template; slots by regex; builtins expanded only at template positions; env equals approved env with a deny list; minimal launch env (launcher `:86–88`) | `test_extra_or_changed_argv`, `test_argv_slot_value_outside_regex`, `test_env_injection_denied`, `test_builtin_not_expanded_inside_slot_values`, `test_launch_execs_verified_argv_in_run_dir` |
| Human launches in V1 (D-012) | **procedural** | the wrapper has no operator identity check; it is the human's CLI | — |
| Hardware prohibited (S-list) | **procedural** | depends on contract review of the approved executable; no tool inspects what a command does | — |

## 5. Test results (commit `5179585`, 2026-12-15, lead host)

`/usr/bin/python3 -I -S -B -m unittest discover -s tests -t .`:
- **108 tests, OK.** That is 65 checker/launcher, 35 file channel, and 8 experiment tools.
- Adapter suite: 10 OK.
- Codex's independent run at `2211076`: all 63 checker tests passed. The 5 nested sandbox channel tests cannot run inside Codex's own sandbox, as expected.

Checker and launcher tests (`tests/test_contract_check.py`, 65), by layer:
- **FGate2a (46 tests): `check()` positives and refusals, helpers, and CLI argument handling.**
  - Positive `check()` paths:
    - valid reserve then launch
    - consume and release finalization
    - release after expiry
    - late consume with zero usage
    - expected-digest match
  - Refusals:
    - approval: digest mismatch, expired, unsigned, untrusted mode or owner, user-owned store through the CLI
    - snapshot: symlink, setuid bit on a file, setgid bit on a dir and on the snapshot root, nested `.git`, tree mismatch, commit not naming the tree
    - contents: changes outside the editable surface, changed frozen helper, changed contract
    - argv: extra or changed argv, slot regex, inconsistent repeated slot, run_id slot
    - env and seeds: env injection, env or environment mismatch, seed kind, disjoint seeds
    - values: bool types, duplicate keys or NaN, absolute or escaping paths
    - ledger: reused packet, reservation bound to another packet, ledger transitions, overage, unterminated ledger in every phase
    - finalization: shared binding (wrong approval digest or amount), release with hours, consume without hours
    - packet digest mismatch, checked before decoding (undecodable bytes with a wrong digest report the digest)
    - packet task or commit differing from the expected values, including a twin commit with the same tree
    - numeric tokens that cannot be decoded (out-of-range exponents, over-long integers)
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
- **Seal (4 tests): the documented seal lines.** These run every PROTECTED_OPS §3(b) line between the `cp` line and `rm -rf "$STAGE"`, including the complete publish line, on an unprivileged fixture. Substitutions: `sudo ` removed, `-user root` mapped to the test user. The chown line is **omitted**, so root ownership is not exercised.
  - setgid root and nested dirs, a setuid file, and a group-writable file are normalized to exact modes, and the checker's walk then accepts the result
  - a symlink or FIFO stops the block before publishing (the RUN dir stays 0700)
  - only the *first* `find` fails (no output, exit 7): the block exits 7, and later chmods never ran
  - only the *final* verification `find` reports an entry: normalization ran, but publishing did not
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
    - restoring `chmod 0755` for directories failed `test_normalizes_special_bits_including_root_and_publishes`
    - restoring the inline type gate: at `2211076` the Seal tests errored on a missing anchor. At `5179585` it fails `test_failed_first_inspection_stops_the_block_there` on behavior.

File-channel tests (`tests/test_channel_accept.py`, 35) belong to a **different component**: the lead's acceptance of Codex work (F-CH-2a–g, F-ACC-1, F-ISO-1). The checker does not consume these records.

**Not covered by automated tests:**
- Production mode with real root ownership (`trusted_uid` 0, `canonical_abs` in `check`, `:541–542`, `:568–569`). This is planned for the toy run after gate 2 (IMPLEMENTATION_PLAN 3.5–3.6).
- The seal as root: `chown` is omitted in the fixture, and root ownership is mapped to the test user.
- Crash durability.
- A launch racing a release.

## 6. Known limitations and open security concerns

### TOCTOU (time of check vs time of use)

| Window | Assessment |
|---|---|
| Review → install of tools and approval | The drafts stay user-writable until installed. **Procedural:** the human records digests at review, pastes them, and PROTECTED_OPS §1–2 compare them before and after install. |
| Path check → open of approval/ledger | Safe against the user in production, *given* root-owned ancestors and canonical spellings (the latter enforced). Not safe in test mode (user-owned). |
| Packet reviewed → reserve or launch reads it | **Closed** for bytes: they must equal the pasted digest (`:532`). The digest's provenance is procedural. |
| Run packet read → exec | **Closed.** Read once, and only validated values are used. |
| `export` → privileged copy (staging) | **Open by assumption.** The stage is mode 0700 but owned by the same user as the lead agent. The copy is populated and normalized in a root-only (0700) directory. In order: a type gate whose failure stops the block, chown, exact five-digit modes, then a verification of types, owner, special bits and g/o write. It is published only after that. Tracked-byte changes are then refused by the tree hash, so they are *detected after the copy, not prevented*. Empty directories can survive. |
| Snapshot verified → exec | Root-owned, so the files cannot change. **Open:** the interpreter and anything imported from outside the snapshot. |
| Launch check → exec vs a concurrent release | **Open.** A launch that passed its check can exec after the same RUN was released and its capacity re-reserved. Expiry is evaluated at each check's instant. **Procedural:** one operator per ledger; release only with positive knowledge that block (d) was never run. |
| Reserve and finalize check → `tee -a` | **Closed under the documented lock** (FGate2c): separate guards for empty and multi-line output, fixed env, fsync. The initial ledger is empty; any nonempty ledger must end with a newline. A crash can still leave an unterminated line; every phase then refuses until a manual reconciliation. |
| Run dir claim | Exclusive only *within one runs root*. Between `mkdir` and opening the fd, a same-user process could swap the directory (assumption). After the open, the receipt and cwd follow the opened directory. The fd is owned by a cleanup scope that also covers startup logging, and is closed if exec does not replace the process. The `{run_dir}` argv value and `RESEARCH_RUN_DIR` are path strings. |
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
- **Codex T010:** reviewed `0f42ea0`.
- **Codex T011:** "Gate-1 readiness: YES" for `de06083`.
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
- **Codex T014** (`docs/study/codex-gate1-rereview2.md`): "package accurate: NO; ready: NO", with 2 MAJOR and 3 MINOR. It marked 7 T013 findings resolved and 5 partial. Disposition in `2211076`:
  - **MAJOR, a failed type inspection could continue:** fixed. The output is assigned separately and a failing find stops the block (Seal test).
  - **MAJOR, `chmod 0755` keeps a directory's setgid bit, and the root was not checked:** fixed. Five-digit modes, a verification find before publishing, and a root check in `snapshot_files`. I confirmed both GNU behaviors on this host.
  - **MINOR, numeric decoding errors:** now refusals, and the digest is compared before decoding. `draft_approval` uses the exact hours parser.
  - **MINOR, fd and error receipt:** the fd is closed in `finally`, and the exec error is reported first.
  - **MINOR, package wording:** this document now separates digest equality (enforced) from provenance (procedural), adds the packet task/commit/tree comparison, moves canonical paths to enforced, qualifies the newline rule, relabels the git row, and fixes anchors and the T010/T011 attribution.
- **Codex T015** (`docs/study/codex-gate1-rereview3.md`): both T014 seal fixes verified, with inert probes. "package accurate: NO; ready: NO", with 1 MAJOR and 2 MINOR. Disposition in `5179585`:
  - **MAJOR, packet metadata compared in a separate read:** fixed. The checker binds task and commit from the same bytes as the digest, and the separate shell read was removed. Tested with a twin commit that has the same tree.
  - **MINOR, startup logging outside the fd cleanup:** fixed.
  - **MINOR, Seal fixture:** fixed. The complete publish line is extracted between stable boundaries, first-gate and final-gate failures are injected separately, and this document states that chown is omitted.
- **Codex T016** (`docs/study/codex-gate1-rereview4.md`): all three T015 findings RESOLVED. **"Ready for human source review: YES"**. "Package accurate: NO" because of 2 MINOR items, both fixed after T016 and not re-reviewed by Codex:
  - The final-gate Seal test now starts the file at 0666, so reaching 0644 proves normalization ran. This changes `tests/test_contract_check.py` only.
  - The diagram shows all three expected arguments, and the launcher anchors are corrected (`:69`, `:86–88`). This changes this document only.

  The two tool sources are unchanged since `5179585`, the commit T016 reviewed.
- **Codex T017** (`docs/study/codex-gate1-final.md`): final independent review of the two post-T016 diffs (`5179585..2bc132b` tests; `156c45b..5df86a0` this document). **"Post-T016 fixes resolved: YES"** and **"Ready for human source review: YES"**.
  - It confirmed the tools and PROTECTED_OPS are byte-identical from `5179585` to `5df86a0`.
  - Its in-memory negative control showed the final-gate test fails if normalization is skipped.
  - One nonblocking MINOR: the diagram abbreviated two flags as `-task`/`-commit`. It is now expanded to the exact flag names, a document-only change.
