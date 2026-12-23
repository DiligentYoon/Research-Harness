# Protected operations (human-only; D-006, D-012, D-016)

Every command here is typed by the **human researcher**. Agents never run `sudo` (D-017 L2).
`sudo` is used only to **store** files, with fixed standard tools (`/usr/bin/install`, `/usr/bin/mkdir`, `/usr/bin/cp`, `/usr/bin/chown`, `/usr/bin/chmod`, `/usr/bin/tee`, `/usr/bin/find` with `-exec /usr/bin/chmod`). **Nothing from this repository ever executes as root.** Both Python tools refuse to run when `euid == 0`: `research_launch.py` before importing any local module, and `contract_check.py` at entry to `main`.

Status: installed by the human (§1 on 2026-12-15, §1b for D-027). Any change to `scripts/contract_check.py`, `scripts/research_launch.py` or `scripts/sealed_entry.py` needs a new human source review and a reinstall before it counts; until then the installed copies stay authoritative.

Conventions for every block:
- Run blocks in `bash`. Each block starts with `set -euo pipefail`, so any failure stops it.
- Identifiers are validated before use, and variables are always quoted.
- `T=/usr/local/lib/research-harness` and `PY="/usr/bin/python3 -I -S -B"`.

## 1. One-time install (step 3.4, gate 2)
From a clean checkout of the reviewed commit:
```bash
set -euo pipefail
cd "<harness checkout>"
test -z "$(git status --porcelain)"                                   # clean checkout
# the digests YOU recorded during your review of these exact files, typed or pasted, not read from this checkout:
REVIEWED_CC=""   # paste: sha256 of contract_check.py
REVIEWED_RL=""   # paste: sha256 of research_launch.py
[[ "$REVIEWED_CC" =~ ^[0-9a-f]{64}$ && "$REVIEWED_RL" =~ ^[0-9a-f]{64}$ ]]   # stops here if not filled in
echo "$REVIEWED_CC  scripts/contract_check.py" | sha256sum -c -
echo "$REVIEWED_RL  scripts/research_launch.py" | sha256sum -c -
# trusted ancestors: every directory above the install and store roots is root-owned and not g/o-writable
stat -c '%U %a %n' / /usr /usr/local /usr/local/lib /var /var/lib     # expect root and no group/other write
test ! -e /usr/local/lib/research-harness                             # first install only
sudo /usr/bin/install -d -o root -g root -m 0755 /usr/local/lib/research-harness
sudo /usr/bin/install -o root -g root -m 0644 scripts/contract_check.py scripts/research_launch.py /usr/local/lib/research-harness/
sudo /usr/bin/install -d -o root -g root -m 0755 /var/lib/research-approvals /var/lib/research-runs
echo "$REVIEWED_CC  /usr/local/lib/research-harness/contract_check.py" | sha256sum -c -
echo "$REVIEWED_RL  /usr/local/lib/research-harness/research_launch.py" | sha256sum -c -
```
Both files become root-owned, mode 0644, and are never executable. Nothing may invoke the installed tools until both digest checks pass, after a first install or an upgrade. To upgrade: first finalize open RUNs and replay each project's ledger with the **new** version (`$PY scripts/contract_check.py verify-ledger --budget "$A/budget.jsonl"` from the reviewed checkout must print `"ok": true`); then review the new digests and repeat the two `install` lines for the files (overwrite is intended), and record the new digests in `docs/SETUP.md`.

## 1b. Upgrade for D-027 (Stage A: gitlink dependencies, `sealed_entry.py`)
After the incremental gate-1 review of `contract_check.py`, `research_launch.py` and the new `sealed_entry.py` (only these three files change; approvals, ledgers and sealed runs under `/var/lib` are kept as they are). First replay every project's ledger with the new checkout, as the ordinary user:
`/usr/bin/python3 -I -S -B scripts/contract_check.py verify-ledger --budget /var/lib/research-approvals/<project>/budget.jsonl` must print `"ok": true`. Then:
```bash
set -euo pipefail
cd "<harness checkout>"
test -z "$(git status --porcelain)"
REVIEWED_CC=""   # paste: sha256 of contract_check.py (new review)
REVIEWED_RL=""   # paste: sha256 of research_launch.py (new review)
REVIEWED_SE=""   # paste: sha256 of sealed_entry.py (new review)
[[ "$REVIEWED_CC" =~ ^[0-9a-f]{64}$ && "$REVIEWED_RL" =~ ^[0-9a-f]{64}$ && "$REVIEWED_SE" =~ ^[0-9a-f]{64}$ ]]
echo "$REVIEWED_CC  scripts/contract_check.py" | sha256sum -c -
echo "$REVIEWED_RL  scripts/research_launch.py" | sha256sum -c -
echo "$REVIEWED_SE  scripts/sealed_entry.py" | sha256sum -c -
sudo /usr/bin/install -o root -g root -m 0644 scripts/contract_check.py scripts/research_launch.py scripts/sealed_entry.py /usr/local/lib/research-harness/
echo "$REVIEWED_CC  /usr/local/lib/research-harness/contract_check.py" | sha256sum -c -
echo "$REVIEWED_RL  /usr/local/lib/research-harness/research_launch.py" | sha256sum -c -
echo "$REVIEWED_SE  /usr/local/lib/research-harness/sealed_entry.py" | sha256sum -c -
```
For a project with a gitlink dependency, the approved command runs the research script through the installed entry (D-027), for example:
`["<env python>", "-I", "/usr/local/lib/research-harness/sealed_entry.py", "--src", "src", "--dep", "<repo>/<dependency>/src", "--allow", "<framework checkout>", "--check", "<framework package>", "--check", "<project package>", "--cwd-link", "src", "--", "src/<path>/train.py", ...]`.
When reviewing such an approval, check two rules. The entry enforces only part of them: it binds `--dep` to the verified checkout and requires `--dep` to provide import names. It cannot recognize another copy of the dependency under `--allow`.
- `--dep` is the gitlink dependency's own import root inside the repo (e.g. `<repo>/<dependency>/src`).
- `--allow` lists only non-gitlink dependencies (e.g. an editable framework checkout), never another copy of the gitlink dependency.
Before export, reserve and launch, the dependency checkout must be at the main repo's gitlink and clean. Aligning it is the researcher's job; the tools never pull, update or commit.

## 2. Per project: approval versions and the ledger (step 3.5)
```bash
set -euo pipefail
P=toy; [[ "$P" =~ ^[a-z0-9][a-z0-9_-]*$ ]]
A=/var/lib/research-approvals/$P
sudo /usr/bin/mkdir "$A"                                              # fails if it exists
sudo /usr/bin/install -o root -g root -m 0644 /dev/null "$A/budget.jsonl"   # created once, never re-created
```
Each approval version is a new, never-edited file. Record the digest of the draft **when you review it**; the draft file stays user-writable until it is installed. One operator issues approvals; there is no concurrent issuance.
```bash
set -euo pipefail
V=approval-1.json; [[ "$V" =~ ^approval-[0-9]+\.json$ ]]
REVIEWED_A=""   # paste: sha256 you recorded when you reviewed the draft
[[ "$REVIEWED_A" =~ ^[0-9a-f]{64}$ ]]
echo "$REVIEWED_A  $HOME/approval.reviewed.json" | sha256sum -c -
test ! -e "$A/$V"
sudo /usr/bin/install -o root -g root -m 0644 ~/approval.reviewed.json "$A/$V"
echo "$REVIEWED_A  $A/$V" | sha256sum -c -                            # this digest goes into run packets
```
Installing a new version does **not** revoke an earlier unexpired one. Budgets are counted per approval digest, so each version has its own cap. To withdraw a version, let it expire or ask for a superseding procedure; never edit or delete it.

## 2b. Per autonomous campaign: the grant (D-040, `docs/AUTONOMOUS.md`)
An autonomous campaign needs an approval installed as above, used for nothing else, and an `autonomy/1` grant beside it. The lead prints a draft with `scripts/auto_launch.py draft-grant` (`approved_by` is `PENDING-HUMAN`). Review it against contract §6: campaign id, the approval digest, the RUN range, runs and GPU-hours (each at most the approval's; there is no per-run time cap, a run may use what is left), `kill_grace_s`, kinds, the slot narrowing (held-out test must be unreachable), sandbox extras (writable caches, extra device nodes such as a render node), `gpu_shared` and expiry. Set `approved_by` to your name, then record the digest of the edited file.
```bash
set -euo pipefail
P=toy; [[ "$P" =~ ^[a-z0-9][a-z0-9_-]*$ ]]
A=/var/lib/research-approvals/$P
G=autonomy-1.json; [[ "$G" =~ ^autonomy-[0-9]+\.json$ ]]
REVIEWED_G=""   # paste: sha256 you recorded after reviewing and signing the draft
[[ "$REVIEWED_G" =~ ^[0-9a-f]{64}$ ]]
echo "$REVIEWED_G  $HOME/grant.reviewed.json" | sha256sum -c -
test ! -e "$A/$G"
sudo /usr/bin/install -o root -g root -m 0644 ~/grant.reviewed.json "$A/$G"
echo "$REVIEWED_G  $A/$G" | sha256sum -c -
```
**One sign-off (D-041, preferred).** The lead instead prepares one `scripts/install_campaign.py` invocation in a small shell file. It names the reviewed approval draft with its sha256, the approval and grant file names, the grant parameters, and optionally the previous approval with its sha256 for a diff. You run it as the ordinary user (`bash <file>`). It checks every pin and refuses existing targets. It validates the approval and the grant with the same validators as above before it asks anything. It then shows the scope, including the diff from the previous approval, and asks your name and a final `yes`. Finally it signs, installs both files root-owned with `sudo /usr/bin/install`, and verifies the installed digests and the binding. It never overwrites or deletes and grants no standing sudo. `--init-project` also creates the project directory and an empty ledger, as in §2. The manual blocks above remain valid.

Nothing else is installed for a campaign: the campaign ledger and records live in the lead store, and `auto_launch.py` runs from the harness checkout as the ordinary user. To stop a campaign early, create `<campaign dir>/STOP` (the running job finishes; no new job starts).

## 3. Per run: export, seal, reserve, launch (step 3.6; every simulator/GPU run, D-012)
The lead prepares `experiments/runs/<RUN>.json` (`run/1`) and states its RUN, commit, tree and packet sha256 in its report. **Operator rules:**
- One human operator handles a given project's ledger at a time: reserve, launch and finalize are never interleaved by two people.
- Stop agents from writing the staging dir (no lead turn in progress) from (a) to (b).
- Approval expiry is evaluated at the instant of each check, so a launch check that passes just before expiry may still exec.
- Release a RUN only when **you know** you never ran the launch command for it (block (d) was never started). The absence of `launch.json` or of a process is supporting evidence only: a finished run has no process, and the receipt is user-writable. In any doubt, consume (actual hours, possibly 0) or leave the reservation open and reconcile it.
- Keep the approval, the packet bytes and the repo's git objects until the RUN is finalized. Finalize open RUNs before upgrading the tools.

Run these four blocks in order; stop on any error.

```bash
set -euo pipefail
P=toy; RUN=R001; V=approval-1.json; REPO="<absolute path of the research repo>"   # the research repo of this project
[[ "$P" =~ ^[a-z0-9][a-z0-9_-]*$ && "$RUN" =~ ^R[0-9]{3,}$ ]]
T=/usr/local/lib/research-harness; PY="/usr/bin/python3 -I -S -B"; A=/var/lib/research-approvals/$P
PACKET="$REPO/experiments/runs/$RUN.json"
# from the lead's report, which names the ACCEPTED task (check its acceptance record id in the report)
TASK=""      # paste: task id, e.g. T201
RUN_SHA=""   # paste: packet sha256 (the checker refuses any other bytes)
COMMIT=""    # paste: snapshot_commit
TREE=""      # paste: snapshot_tree
[[ "$TASK" =~ ^T[0-9]{3,}$ && "$RUN_SHA" =~ ^[0-9a-f]{64}$ && "$COMMIT" =~ ^[0-9a-f]{40}$ && "$TREE" =~ ^[0-9a-f]{40}$ ]]
[ "$(/usr/bin/git -C "$REPO" rev-parse "$COMMIT^{tree}")" = "$TREE" ]
# The checker reads the packet ONCE and requires, from those same bytes: digest = RUN_SHA,
# task_id = TASK, snapshot_commit = COMMIT; it also verifies that COMMIT names the sealed tree.

# (a) export as the user: fresh directory, verified git blobs, regular files only
STAGE=$(mktemp -d)   # mode 0700, owned by you
$PY "$T/contract_check.py" export --repo "$REPO" --commit "$COMMIT" --dest "$STAGE/src"

# (b) seal: the only privileged copy. ASSUMPTION: nothing else writes $STAGE between (a) and (b)
#     (run (a)-(b) back to back; stop agents meanwhile). The copy is populated and normalized inside
#     a root-only (0700) directory and published only after that. Step (c) then verifies the tree
#     hash and commit binding; a mismatch is refused (detected after the copy, not prevented).
R="/var/lib/research-runs/$P/$RUN"
sudo /usr/bin/install -d -o root -g root -m 0755 "/var/lib/research-runs/$P"
sudo /usr/bin/mkdir -m 0700 "$R"                                        # root-only; fails if the RUN was sealed before
sudo /usr/bin/cp -r --no-dereference --preserve=mode "$STAGE/src" "$R/src"
BAD=$(sudo /usr/bin/find "$R/src" ! -type f ! -type d -print -quit)     # a failed find stops the block here
[ -z "$BAD" ]                                                           # only regular files and dirs
sudo /usr/bin/chown -R root:root "$R/src"
# five-digit modes: GNU chmod keeps a directory's setgid bit for "0755" but clears it for "00755"
sudo /usr/bin/find "$R/src" -type d -exec /usr/bin/chmod 00755 {} +
sudo /usr/bin/find "$R/src" -type f -perm -u=x -exec /usr/bin/chmod 00755 {} +
sudo /usr/bin/find "$R/src" -type f ! -perm -u=x -exec /usr/bin/chmod 00644 {} +
# verify before publishing: nothing but root-owned files/dirs, no special bits, no group/other write
BAD=$(sudo /usr/bin/find "$R/src" \( \( ! -type f ! -type d \) -o ! -user root -o -perm /7022 \) -print -quit)
[ -z "$BAD" ]
sudo /usr/bin/chmod 00755 "$R"                                          # publish: root-owned, read-only, exact modes
rm -rf "$STAGE"
SNAP="$R/src"
ARGS=(--approval "$A/$V" --run "$PACKET" --budget "$A/budget.jsonl" --snapshot "$SNAP" --repo "$REPO"
      --expect-run-sha256 "$RUN_SHA" --expect-task "$TASK" --expect-commit "$COMMIT")

# (c) reserve: check and append under one lock; any failure stops before or after the append
# LOCKED_APPEND is a fixed program text; every variable reaches it only as a positional argument.
LOCKED_APPEND='
  T=$1 LEDGER=$2; shift 2
  line=$(/usr/bin/python3 -I -S -B "$T/contract_check.py" check "$@")
  [ -n "$line" ]                                                      # separate guards: each one stops the block
  [ "$(printf "%s\n" "$line" | wc -l)" -eq 1 ]
  printf "%s\n" "$line" | sudo /usr/bin/tee -a "$LEDGER" >/dev/null
  /usr/bin/sync "$LEDGER"                                             # fsync the ledger file (read access suffices)
  tail -n 1 "$LEDGER" | grep -qxF "$line"'
/usr/bin/flock "$A/budget.jsonl" /usr/bin/env -i PATH=/usr/bin:/bin /bin/bash -euo pipefail -c "$LOCKED_APPEND" _ "$T" "$A/budget.jsonl" --phase reserve "${ARGS[@]}"

# (d) launch as the user: re-checks, then execs the verified argv; pid in ~/research-runs/$P/$RUN/launch.json
$PY "$T/research_launch.py" "${ARGS[@]}"
```

After the run, finalize the reservation **under the same lock, with a generated line** (never type a ledger line by hand):

```bash
# in the same shell as §3 (ARGS, A, T, LOCKED_APPEND set). Use exactly one of:
# consume: the run started; record actual GPU-hours (0 or more, at most 3 decimals)
/usr/bin/flock "$A/budget.jsonl" /usr/bin/env -i PATH=/usr/bin:/bin /bin/bash -euo pipefail -c "$LOCKED_APPEND" _ "$T" "$A/budget.jsonl" --phase consume --gpu-hours 0.42 "${ARGS[@]}"
# release: you know block (d) was never run for this RUN; frees exactly the reservation
/usr/bin/flock "$A/budget.jsonl" /usr/bin/env -i PATH=/usr/bin:/bin /bin/bash -euo pipefail -c "$LOCKED_APPEND" _ "$T" "$A/budget.jsonl" --phase release "${ARGS[@]}"
```
If an append fails or its outcome is uncertain, do not retry blindly. Inspect the last line of the ledger first. The checker refuses every phase while the ledger does not end with a newline; repairing it is a manual reconciliation: record what you changed and why with the target repository's experiment records.

- Each RUN is finalized at most once (a second consume or release is refused).
- Repeating a reservation is refused (reused RUN ID).
- A sealed RUN directory is never reused.

## 4. What these tools do and do not guarantee (V1)
**Guaranteed**, when used as above (and covered by tests):
- the executed argv and environment are exactly the approved template and command env, with only the template's declared slots filled (validated by regex). Builtins are expanded only where the template declares them;
- the sealed code equals the packet tree, and the packet commit names that tree (verified git objects). The hash covers the entries git represents: regular files with their owner-execute bit. Empty directories are not hashed and may exist in the seal. The seal sets every file to exactly 0644/0755 and every dir to 0755; the checker refuses links, special files, setuid/setgid/sticky bits on any entry, and a `.git` entry at any depth;
- frozen files and the contract are unchanged, and edits stay inside the editable surface relative to `base_tree`;
- the approval's train and eval seed lists are disjoint, and a run uses only seeds of its **declared** kind. Whether a given command actually trains or evaluates is not verified; bind it in the contract, e.g. by separate scripts in the template;
- the RUN is reserved exactly once for this exact packet (`run_sha256`) within the declared budget. Releases free only what was reserved. A recorded overage counts as used, so it blocks any request that exceeds the remaining cap.

**Not guaranteed:**
- That the sealed commit is the task's accepted commit. `contract_check` does not read file-channel acceptance records. The human compares the packet's commit and digest with the lead's report (§3), so this link is **procedural** in V1.
- That a reserved RUN launches only once project-wide. The claim directory is exclusive only within one runs root (default `~/research-runs`); use the default.
- That nobody launches outside the wrapper. This is operator discipline and an accepted residual risk. The launch claim directory is user-writable.
- That the environment *labels* are true. The interpreter's real versions are not probed.
- That code imported from **outside** the snapshot is sealed. Editable installs (`pip install -e`) resolve to the live checkout. A project must address this (D-027: trusted, recorded dependencies) before its runs rely on sealing.
- Actual GPU-time limits. Budgets cap *declared* time. A wall-clock limit belongs in the approved command (e.g. `/usr/bin/timeout` as `argv[0]`).
- Any isolation of the running experiment. It runs with the user's privileges and network.
- Secret-free argv. `launch.json` records the resolved argv. Approved templates must not carry secrets (pass them through files the run reads, not arguments).
