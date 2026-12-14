# Protected operations (human-only; D-006, D-012, D-016)

Every command here is typed by the **human researcher**. Agents never run `sudo` (D-017 L2).
`sudo` is used only to **store** files, with fixed standard tools (`/usr/bin/install`, `/usr/bin/mkdir`, `/usr/bin/cp`, `/usr/bin/chown`, `/usr/bin/chmod`, `/usr/bin/tee`). **Nothing from this repository ever executes as root.** Both Python tools refuse to start when `euid == 0`, before importing anything else.

Status: **awaiting human source review (step 3.4, gate 1).** Do not perform §1 until you have reviewed and approved these files:
- `scripts/contract_check.py`
- `scripts/research_launch.py`
- `tests/test_contract_check.py`
- this file

Conventions for every block:
- Run blocks in `bash`. Each block starts with `set -euo pipefail`, so any failure stops it.
- Identifiers are validated before use, and variables are always quoted.
- `T=/usr/local/lib/research-harness` and `PY="/usr/bin/python3 -I -S -B"`.

## 1. One-time install (step 3.4, gate 2)
From a clean checkout of the reviewed commit:
```bash
set -euo pipefail
cd ~/Repos/Research_harness
test -z "$(git status --porcelain)"                                   # clean checkout
sha256sum scripts/contract_check.py scripts/research_launch.py        # compare with the reviewed digests
test ! -e /usr/local/lib/research-harness                             # first install only
sudo /usr/bin/install -d -o root -g root -m 0755 /usr/local/lib/research-harness
sudo /usr/bin/install -o root -g root -m 0644 scripts/contract_check.py scripts/research_launch.py /usr/local/lib/research-harness/
sudo /usr/bin/install -d -o root -g root -m 0755 /var/lib/research-approvals /var/lib/research-runs
sha256sum /usr/local/lib/research-harness/*.py                       # must equal the reviewed digests
```
The files are mode 0644 and are never executable. To upgrade, review the new digests, then repeat the two `install` lines for the files (overwrite is intended), and record the new digests in `docs/SETUP.md`.

## 2. Per project: approval versions and the ledger (step 3.5)
```bash
set -euo pipefail
P=toy; [[ "$P" =~ ^[a-z0-9][a-z0-9_-]*$ ]]
A=/var/lib/research-approvals/$P
sudo /usr/bin/mkdir "$A"                                              # fails if it exists
sudo /usr/bin/install -o root -g root -m 0644 /dev/null "$A/budget.jsonl"   # created once, never re-created
```
Each approval version is a new, never-edited file:
```bash
set -euo pipefail
V=approval-1.json; [[ "$V" =~ ^approval-[0-9]+\.json$ ]]
test ! -e "$A/$V"
sudo /usr/bin/install -o root -g root -m 0644 ~/approval.reviewed.json "$A/$V"
sha256sum "$A/$V"                                                     # this digest goes into run packets
```

## 3. Per run: export, seal, reserve, launch (step 3.6; every simulator/GPU run, D-012)
The lead prepares `experiments/runs/<RUN>.json` (`run/1`). Run these four blocks in order; stop on any error.

```bash
set -euo pipefail
P=toy; RUN=R001; V=approval-1.json; REPO=~/Repos/<research-repo>
[[ "$P" =~ ^[a-z0-9][a-z0-9_-]*$ && "$RUN" =~ ^R[0-9]{3,}$ ]]
T=/usr/local/lib/research-harness; PY="/usr/bin/python3 -I -S -B"; A=/var/lib/research-approvals/$P
PACKET="$REPO/experiments/runs/$RUN.json"
COMMIT=$($PY -c 'import json,sys; print(json.load(open(sys.argv[1]))["snapshot_commit"])' "$PACKET")

# (a) export as the user: fresh directory, verified git blobs, regular files only
STAGE=$(mktemp -d); $PY "$T/contract_check.py" export --repo "$REPO" --commit "$COMMIT" --dest "$STAGE/src"

# (b) seal: the only privileged copy (no symlinks can exist in the export; cp does not follow any)
sudo /usr/bin/mkdir -p "/var/lib/research-runs/$P"
sudo /usr/bin/mkdir "/var/lib/research-runs/$P/$RUN"                    # fails if the RUN was sealed before
sudo /usr/bin/cp -r --no-dereference --preserve=mode "$STAGE/src" "/var/lib/research-runs/$P/$RUN/src"
sudo /usr/bin/chown -R root:root "/var/lib/research-runs/$P/$RUN"
sudo /usr/bin/chmod -R go-w "/var/lib/research-runs/$P/$RUN"
rm -rf "$STAGE"
SNAP="/var/lib/research-runs/$P/$RUN/src"
ARGS=(--approval "$A/$V" --run "$PACKET" --budget "$A/budget.jsonl" --snapshot "$SNAP" --repo "$REPO")

# (c) reserve: check and append under one lock; any failure stops before or after the append
/usr/bin/flock "$A/budget.jsonl" /bin/bash -euo pipefail -c '
  line=$('"$PY"' "'"$T"'/contract_check.py" check --phase reserve "$@")
  [ "$(printf "%s\n" "$line" | wc -l)" -eq 1 ]
  printf "%s\n" "$line" | sudo /usr/bin/tee -a "'"$A"'/budget.jsonl" >/dev/null
  tail -n 1 "'"$A"'/budget.jsonl" | grep -qxF "$line"' _ "${ARGS[@]}"

# (d) launch as the user: re-checks, then execs the verified argv; pid in ~/research-runs/$P/$RUN/launch.json
$PY "$T/research_launch.py" "${ARGS[@]}"
```

After the run, the lead records the outcome in the experiment ledger. Actual GPU use is appended to the protected ledger by the human:

```bash
printf '%s\n' '{"schema":"budget/1","kind":"consume",...}' | sudo /usr/bin/tee -a "$A/budget.jsonl"
```

- Release (for a run that never started): a `release` line with the same `run_sha256` and amount.
- Repeating a reservation is refused (reused RUN ID).
- A sealed RUN directory is never reused.

## 4. What these tools do and do not guarantee (V1)
**Guaranteed**, when used as above (and covered by tests):
- the executed argv and environment are exactly the approved template and command env, filled with the validated packet's slot values;
- the sealed code equals the packet tree, and the packet commit names that tree (verified git objects);
- frozen files and the contract are unchanged, and edits stay inside the editable surface relative to `base_tree`;
- train/eval seeds are separated;
- the RUN is reserved exactly once for this exact packet (`run_sha256`) within the declared budget. Releases free only what was reserved, and recorded overages block further reservations.

**Not guaranteed:**
- That nobody launches outside the wrapper. This is operator discipline and an accepted residual risk. The launch claim directory is user-writable.
- That the environment *labels* are true. The interpreter's real versions are not probed.
- That code imported from **outside** the snapshot is sealed. Editable installs (e.g. Isaac Lab `pip install -e`) resolve to the live checkout. The Isaac Lab adapter (step 3.10) must address this before Isaac Lab runs rely on sealing.
- That the snapshot commit was independently reviewed. The lead's acceptance record (file channel) is checked by the lead before the packet is prepared; `contract_check` does not verify it.
- Actual GPU-time limits. Budgets cap *declared* time. A wall-clock limit belongs in the approved command (e.g. `/usr/bin/timeout` as `argv[0]`).
- Any isolation of the running experiment. It runs with the user's privileges and network.
