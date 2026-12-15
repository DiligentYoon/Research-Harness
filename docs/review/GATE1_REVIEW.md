# Gate 1 review package: checker and launch wrapper (step 3.4)

Status: **awaiting human source review**. Not installed. Nothing here is root-owned yet, and no run has been launched.

## 1. Files under review

Code commit: `1b3a82c0faa4eca2508531f88f1a2f34db1babb1`. Read the exact reviewed bytes with `git show 1b3a82c:<path>`. **Record the two tool digests yourself.** PROTECTED_OPS §1 compares against the values you type, not against this checkout.

| Path | Lines | sha256 (file) | git blob |
|---|---|---|---|
| `scripts/contract_check.py` | 630 | `9b0957d12bd69bd28e021d264201238459c240ee82d12a6686b72ef79c0c2e90` | `07ecc88ba10dbeb629b0fc121206ed4825c1a32d` |
| `scripts/research_launch.py` | 121 | `7ec25e5029cb97c96ccd472cbe30a86e4f928e7ed2306a09701f6cb182719b3c` | `3a8f5125f8ffe9a28737dad1e1fe1ae78df9236f` |
| `tests/test_contract_check.py` | 586 | `ee1957f7884e3f8533e885d75b17aa13c290ae52846c98ec18733ba768f4df5d` | `da431c2d0c500a6869ce05c9928882cb8dd7bde0` |
| `docs/PROTECTED_OPS.md` | 140 | `633f64218d5e05405aeeaf7c15b3e8f74cac9ce700e68f0ea4bcdc412a5ef7fa` | `e4609c4c80d0ac358de30b5f75612076b9fd3c4b` |

History:
1. `0f42ea0`: first source.
2. `de06083`: Codex T010 fixes. Codex T011: "ready for source review".
3. `3224a24`: T011 partials.
4. `f16bb12`: finalization allowed after expiry.
5. `1b3a82c`: Codex T012 fixes (section 7). T013 re-reviews the code changes and this document.

**Both** Python files are installed root-owned, mode 0644 (PROTECTED_OPS §1). `research_launch.py` imports `contract_check.py` from its own directory. Both use the Python standard library only and run under `/usr/bin/python3 -I -S -B`.

## 2. Trust boundary

| Party | Can write | Cannot write |
|---|---|---|
| Human with `sudo` | `/usr/local/lib/research-harness/` (both tools), `/var/lib/research-approvals/<P>/` (approval-N.json, budget.jsonl), `/var/lib/research-runs/<P>/<RUN>/src` (sealed snapshot) | — |
| User account (the lead agent, the human without sudo, run processes) | research repo and `.git`, run packet, approval *draft*, staging dirs, `~/research-runs/` | any root-owned path above |
| Codex, interactive (bwrap, workspace-write) | its workspace, plus `/tmp` and `$TMPDIR` | everything else (SETUP.md) |
| Codex, lead re-runs (`codex sandbox` with `/tmp` and `$TMPDIR` excluded) | the fresh check directory only | everything else (SETUP.md) |

Root is used **only to store files**, by the human, with fixed standard tools (`install`, `mkdir`, `cp`, `chown`, `chmod`, `tee -a`). The checker, the wrapper, and the experiment run as the ordinary user. Both tools exit if `euid == 0` (checker `:598`, launcher `:26`). No agent-written code runs as root.

**Precondition, not checked by the tool:**
- `trusted_chain` (`:146`) refuses symlinks in every path component, but checks ownership and write bits only up to the store root.
- The ancestors `/`, `/usr`, `/usr/local`, `/usr/local/lib`, `/var` and `/var/lib` must be root-owned and not g/o-writable. PROTECTED_OPS §1 has the human check this at install.

## 3. Execution flow

```
lead (user)                           human (user)                         human (sudo, store only)
-----------                           ------------                         -----------------------
draft_approval.py -> draft  ───────►  reviews CONTRACT + draft,
                                      records its sha256 ──────────────►  install approval-N.json, digest compared
commits; run packet; reports
RUN, commit, tree, packet sha256 ──►  compares packet digest and commit
                                      with the lead's report;
                                      contract_check export (user) ─────►  mkdir, cp, chown, chmod -> sealed src
                                      reserve under flock (LOCKED_APPEND) ►  tee -a + fsync, tail verified
                                      research_launch.py (user):
                                        check --phase launch, exclusive run dir (held by fd),
                                        launch.json, fchdir, execve(approved argv, minimal env)
                                      after run: consume or release (LOCKED_APPEND) ─► tee -a
```

`check()` (`contract_check.py:476–594`) does the following, in order, for every phase:
1. **Approval.** Checks the trusted chain (no symlinks; root-owned and not g/o-writable up to `/var/lib/research-approvals`) and that the approval sits in its own project's store dir (`:489`). Strict JSON and an exact key set.
2. **Run packet.** Reads it **once** and hashes those bytes (`run_sha256`). The returned spec holds only validated values, and the launcher never re-reads the packet.
3. **Bindings:**
   - packet `approval_sha256` equals the approval bytes (`:495`)
   - project
   - `approved_by` is not empty and not `PENDING-HUMAN` (`:493`)
   - expiry, for reserve and launch only (`:502`)
   - environment map and env
   - seeds within the approved list for the declared kind (`:509`)
   - argv equal to the template with only slots filled by regex (`:510`, `check_argv` `:453`)
4. **Sealed snapshot:**
   - exact location `/var/lib/research-runs/<P>/<RUN>/src` with a trusted chain (`:516–517`)
   - the walk accepts only root-owned regular files and dirs: no symlinks, no top-level `.git`, no device files, no setuid/setgid/sticky bits (`:313–324`)
   - the recomputed git tree hash equals packet `snapshot_tree` (`:520`)
   - the verified commit object names that tree (`:522`)
   - the diff against the re-hashed approved `base_tree` stays inside `editable` (`:532`), with no `frozen` file changed (`:524`)
   - the contract sha256 equals the approval (`:537`)
5. **Budget ledger:**
   - Trusted chain, beside the approval (`:492`). It must end with a newline (`:543`). It is replayed with legal transitions and one unit conversion (`units` `:98`, `parse_ledger` `:424`).
   - One shared open-reservation test, used by launch, consume and release (`:556`): exactly one reserve for this packet digest, approval digest, and amount.
   - **reserve:** RUN ID new, run fits the cap (`:560–564`).
   - **launch:** reservation open, no overage (`:571–575`).
   - **consume:** hours ≥ 0 on the milli-hour grid.
   - **release:** frees exactly the stored reserve and takes no hours.
   - Every generated line is replayed against the ledger before it is printed (`:569`, `:592`).

## 4. Safety requirements → implementation

"Enforced" means the tool refuses on its own. "Procedural" means it depends on the human following PROTECTED_OPS.

| Requirement (source) | Kind | Implementation | Test(s) |
|---|---|---|---|
| Root-owned ≠ root-executed (human cond. 3, D-016) | enforced + procedural | euid refusal (checker `:598`, launcher `:26`). sudo appears only in store commands. | by inspection |
| Protected approval records (D-006) | enforced (given root-owned ancestors) | `trusted_chain` `:146`, `read_trusted` `:167`, store path `:489`, ledger beside approval `:492` | `test_untrusted_approval_or_ledger_mode`, `test_ledger_must_be_canonical`, `test_cli_refuses_user_owned_store` |
| Approval installed = approval reviewed (D-006) | procedural | PROTECTED_OPS §2: digest recorded at review, compared before and after install | — |
| No symlinks undermining verification (cond. 3) | enforced | per-component lstat `:152`; `O_NOFOLLOW` `:175`; snapshot walk `:313` | `test_symlink_in_snapshot` |
| No mutable dependencies or config (cond. 3, D-015) | enforced, with one residual | stdlib only; `-I -S -B`; no config files; git with system/global config, fsmonitor, hooks and replace objects off; plumbing only; every object re-hashed (`:197–278`). **Residual:** git still reads the repo's local `.git/config` (user-writable), mitigated by the `-c` overrides and hash verification. | `test_tree_id_matches_git_for_tricky_layouts`, `test_export_ignores_archive_attributes` |
| Strict records (D-015) | enforced | duplicate keys and NaN/Inf refused (`:65–82`); exact key sets; bools are not ints | `test_duplicate_key_and_nonfinite`, `test_bool_reservation_rejected` |
| Bind to exact task, commit, contract, evidence (cond. 3) | **partial** | **Enforced:** packet ↔ approval digest, snapshot tree ↔ commit, contract digest, frozen files, run_sha256 in every ledger line. **Procedural:** the link to the task's *acceptance* (file channel). `contract_check` never reads acceptance records, results, or evaluation evidence; the human compares the packet commit and digest with the lead's report (PROTECTED_OPS §3). | `test_commit_must_name_snapshot_tree`, `test_snapshot_tree_mismatch`, `test_contract_changed`, `test_reservation_bound_to_exact_packet` |
| No stale or reused records (cond. 3) | enforced | expiry `:502`; packet with launch/outcome `:421`; RUN reuse `:562`; shared open-reservation test `:556`; exclusive run dir within the runs root (launcher `:68`) | `test_approval_digest_mismatch_expiry_and_unsigned`, `test_reused_packet_with_launch_record`, `test_launch_requires_reservation`, `test_finalize_shares_full_reservation_binding` |
| No silent change of objective or evaluation files (D-011) | enforced for **sealed files only** | frozen sha256 and editable surface (`:524–532`); contract digest (`:537`). Code loaded from outside the snapshot (editable installs, the interpreter) is not covered. | `test_frozen_helper_changed`, `test_change_outside_editable` |
| Seeds and budget not changed by agents (D-017 L1) | enforced for the **declared** values | seeds within the approved per-kind list, train and eval disjoint; integer milli-hours on one grid; overage blocks | `test_seed_kind_separation`, `test_precision_and_disjoint_seeds`, `test_units_grid_bounds_and_overflow`, `test_budget_runs_and_hours`, `test_overage_blocks_further_reservations` |
| Exactly the approved command (D-012) | enforced for argv and env | argv equals template; slots by regex; builtins expanded only at template positions; env equals approved env with a deny list; minimal launch env (launcher `:76`) | `test_extra_or_changed_argv`, `test_argv_slot_value_outside_regex`, `test_env_injection_denied`, `test_builtin_not_expanded_inside_slot_values`, `test_launch_execs_verified_argv_in_run_dir` |
| Human launches in V1 (D-012) | **procedural** | the wrapper has no operator identity check; it is the human's CLI | — |
| Hardware prohibited (S-list) | **procedural** | depends on contract review of the approved executable; no tool inspects what a command does | — |

## 5. Test results (commit `1b3a82c`, 2026-12-15, lead host)

`/usr/bin/python3 -I -S -B -m unittest discover -s tests -t .`:
- **91 tests, OK.** That is 48 checker/launcher, 35 file channel, and 8 experiment tools.
- Adapter suite: 10 OK.
- Codex's independent run at `f16bb12`: 83 discovered. All checker tests passed. The 5 nested sandbox channel tests fail inside Codex's own sandbox, which T012 expected.

Checker and launcher tests (`tests/test_contract_check.py`, 48), by layer:
- **Function level, `check()` (FGate2a, 36 tests):**
  - 1 positive control: `test_valid_reserve_then_launch`.
  - 35 refusal or binding cases:
    - approval: digest mismatch, expired approval, unsigned approval, untrusted mode or owner, user-owned store through the CLI (`test_cli_refuses_user_owned_store`)
    - snapshot: symlink, setuid bit, tree mismatch, commit not naming the tree
    - contents: changes outside the editable surface, changed frozen helper, changed contract
    - argv: extra or changed argv, slot regex, inconsistent repeated slot, run_id slot
    - env and seeds: env injection, env or environment mismatch, seed kind, disjoint seeds
    - values: precision (grid, minimum, bounds, overflow), bool types, duplicate keys or NaN, absolute or escaping paths
    - ledger: reused packet, reservation bound to a different packet, ledger transitions, overage, unterminated ledger in every phase
    - finalization: once only, shared binding (wrong approval digest or amount), release amount and no hours, late consume, zero usage, release after expiry
  - Resolver unit test: builtins are not expanded in slot values. This calls `resolve` directly.
- **Documented shell pipeline (FGate2c, 2 tests):**
  - The test runs the *exact* `LOCKED_APPEND` text taken from PROTECTED_OPS.md, with only `sudo /usr/bin/tee` replaced by `/usr/bin/tee`.
  - Two concurrent reservations for the last slot: exactly one succeeds, and the ledger stays newline-terminated.
  - Both finalize forms work. Refusals append nothing, and a second finalization is refused.
- **Launcher process (Launch, 5 tests):**
  - verified argv run in the run dir, with ambient `PYTHONPATH` dropped
  - no reservation → refused
  - packet replaced after validation is not executed
  - exec failure recorded
  - receipt and cwd follow the created dir after a rename
- **Other:** FGate2b (1) checks that editing the checkout after sealing changes nothing. GitParity (3) and SchemaExamples (1).
- **Mutation checks:**
  - 2026-12-14: disabling the frozen-file and budget checks failed 3 tests.
  - 2026-12-15: weakening the shared finalize binding and removing the newline guard failed exactly `test_finalize_shares_full_reservation_binding` and `test_unterminated_ledger_refused_for_every_phase`.

File-channel acceptance records (`tests/test_channel_accept.py`, 35) belong to a **different component**: the lead's acceptance of Codex work. They show forged, superseded, replaced, out-of-scope, and stale acceptance being refused (F-CH-2a–g, F-ACC-1, F-ISO-1). As section 4 states, the checker does not consume these records.

**Not covered by automated tests:**
- Production mode with real root ownership (`trusted_uid` 0; `:489`, `:516–517`). This is planned for the toy run (IMPLEMENTATION_PLAN step 3.5–3.6, after gate 2).
- Crash durability of the append.
- Concurrent mixed terminal operations, i.e. a launch racing a release.

## 6. Known limitations and open security concerns

### TOCTOU (time of check vs time of use)

| Window | Assessment |
|---|---|
| Review → install of tools and approval | The drafts stay user-writable until installed. **Mitigated procedurally:** the human records digests at review, and PROTECTED_OPS §1–2 compare them before and after install. |
| Path check → open of approval/ledger | Safe against the user in production, *given* root-owned ancestors (install precondition). Not safe in test mode (user-owned). |
| Run packet read → exec | **Closed.** Read once, hashed, and only validated values are used (`test_packet_replaced_after_validation_is_not_executed`). |
| Packet prepared → reserve | The packet is user-writable until its digest is bound into the reserve line. **Procedural:** the human compares its sha256 and commit with the lead's report (§3). |
| `export` → `sudo cp` (staging) | **Open by assumption.** The stage is mode 0700 but owned by the same user as the lead agent. Tracked-byte changes are caught afterwards (sealed tree hash → refuse), so they fail closed. Copy side effects are not undone. The PROTECTED_OPS operator rules stop agents in between. |
| Snapshot verified → exec | Root-owned, so the files cannot change. **Open:** the interpreter and anything imported from outside the snapshot (see "Not sealed"), which can change between the check and exec, or during the run. |
| Launch check → exec vs a concurrent release | **Open.** A launch that passed its check can still exec after the same RUN was released and its capacity re-reserved. Expiry is evaluated at the instant of each check, so a check just before expiry can still exec. **Procedural:** one operator per ledger; release only after confirming the run never started. |
| Reserve and finalize check → `tee -a` | **Closed under the documented lock** (FGate2c). The pipeline refuses an empty or multi-line output and fsyncs. A crash can still leave an unterminated line; every phase then refuses until a manual reconciliation. |
| Run dir claim | Exclusive only *within one runs root*. A different `--runs-root` gives the same reservation a new claim. Receipt and cwd are bound by a directory fd, but the `{run_dir}` argv value and `RESEARCH_RUN_DIR` are path strings. |
| Git object reads | Objects are re-hashed, so a lying object DB is detected. Git still reads the user-writable local `.git/config`. It runs as the user, so there is no escalation. |

### Not sealed or not verified
1. **Editable installs (important for Isaac Lab):** the `isaaclab` env loads IsaacLab and AISL-RL from live folders. An Isaac Lab run's training code is therefore **not** covered by the seal until this is resolved or accepted per run.
2. **Interpreter and environment:** `argv[0]` (e.g. a conda python) and its site-packages are user-writable and unhashed. `environment` is a declared map that is compared, not measured.
3. **Snapshot hash scope:** the hash covers git-representable entries (regular files with the owner-execute bit). Empty dirs and other mode bits are not hashed. The seal command normalizes them (`chmod u-s,g-s,go-w`).
4. **Train vs eval:** the checker enforces seeds by *declared* kind only.
5. **GPU hours:** declared, not measured. `consume` records what the human enters.
6. **`approved_by`:** a string, not a signature. Its authority comes only from root ownership of the file.
7. **Approval versions:** installing a new version does not revoke an earlier unexpired one, and budgets are counted per approval digest.
8. **Settlement dependencies:** finalizing re-verifies the snapshot, the packet and git objects. Losing any of them strands an open reservation. PROTECTED_OPS keeps them until the RUN is finalized and settles before tool upgrades.
9. **`launch.json`:** stores the resolved argv, so templates must not carry secrets.
10. **No runtime isolation:** the experiment runs with the user's privileges and network.
11. **Hardlinks in staging:** Ubuntu's `fs.protected_hardlinks=1` stops the user hardlinking root files into staging. This was not tested here.

## 7. Independent review
- **Codex T010:** first review.
- **Codex T011:** re-review; verdict "Gate-1 readiness: YES" for `de06083`.
- **Codex T012** (`docs/study/codex-gate1-delta-review.md`): delta `de06083..f16bb12` and the first version of this document. Verdict "package accurate: NO", with 2 BLOCKING, 9 MAJOR and 3 MINOR findings. Disposition:
  - **Fixed in code (`1b3a82c`):** precision and overflow; shared finalize binding; unterminated ledger; release amount; setuid bits; receipt and cwd by fd.
  - **Fixed in procedure (PROTECTED_OPS):** fixed `LOCKED_APPEND` with positional arguments; nonempty check and fsync; digests pinned at review; operator rules (single operator, release only if never started, retention, expiry instant); ancestor check.
  - **Fixed in this document:**
    - BLOCKING 1: the acceptance link is now marked **partial/procedural**.
    - BLOCKING 2: the test count is now 48, and the evidence is labelled by layer.
    - Overstated claims narrowed: sealing, D-012, hardware, and the mapping rows.
    - Line anchors updated, and both sandbox profiles listed.
  - **Left open, as limitations:** the launch-vs-release race (procedural), runs-root uniqueness, settlement dependencies, and crash durability beyond fsync.
- **Codex T013:** re-review of `f16bb12..1b3a82c` and this document. See `docs/study/codex-gate1-rereview.md` when complete.
