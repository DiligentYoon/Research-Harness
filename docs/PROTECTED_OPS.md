# Protected operations (human-only; D-006, D-012, D-016)

Every command here is typed by the **human researcher**. Agents never run `sudo` (D-017 L2).
`sudo` is used only to **store** files with standard tools. Nothing from this repository ever executes as root: both scripts refuse to start when `euid == 0`.

Status: **awaiting human source review (step 3.4, gate 1).** Do not perform §1 until you have reviewed `scripts/contract_check.py`, `scripts/research_launch.py`, and `tests/test_contract_check.py`, and approved them.

## 1. One-time install (step 3.4, gate 2)
Run from the reviewed commit of this repository. Record the commit and digests in `docs/SETUP.md`.

```bash
cd ~/Repos/Research_harness
git status --porcelain                         # must print nothing
sha256sum scripts/contract_check.py scripts/research_launch.py   # compare with the reviewed values
sudo install -d -o root -g root -m 0755 /usr/local/lib/research-harness
sudo install -o root -g root -m 0644 scripts/contract_check.py scripts/research_launch.py /usr/local/lib/research-harness/
sudo install -d -o root -g root -m 0755 /var/lib/research-approvals /var/lib/research-runs
sha256sum /usr/local/lib/research-harness/*.py  # must equal the reviewed values
```

The scripts are mode 0644 and are never marked executable. They are always run as `/usr/bin/python3 -I -S -B <path>` by the ordinary user.

## 2. Per project: approval and budget ledger (step 3.5)
```bash
P=<project>                                     # e.g. toy
sudo install -d -o root -g root -m 0755 /var/lib/research-approvals/$P
sudo install -o root -g root -m 0644 approval.json /var/lib/research-approvals/$P/approval.json
sudo install -o root -g root -m 0644 /dev/null /var/lib/research-approvals/$P/budget.jsonl
```
A new approval version gets a new file name (e.g. `approval-2.json`). Never edit an approval in place; the run packet binds its sha256.

## 3. Per run: seal, reserve, launch (step 3.6; every simulator/GPU run, D-012)
The lead prepares `experiments/runs/<RUN>.json` (run/1) naming the commit. Then:

```bash
RUN=R001; P=<project>; REPO=<research repo>; A=/var/lib/research-approvals/$P
COMMIT=$(/usr/bin/python3 -I -S -c 'import json,sys; print(json.load(open(sys.argv[1]))["snapshot_commit"])' $REPO/experiments/runs/$RUN.json)
# (a) export as the user
mkdir -p ~/staging/$RUN && git -C $REPO archive $COMMIT | tar -x -C ~/staging/$RUN
find ~/staging/$RUN -type l | grep -q . && echo "SYMLINK FOUND: abort" && exit 1
# (b) seal: the one privileged copy
sudo install -d -o root -g root -m 0755 /var/lib/research-runs/$RUN
sudo cp -r --no-dereference ~/staging/$RUN /var/lib/research-runs/$RUN/src
sudo chown -R root:root /var/lib/research-runs/$RUN/src && sudo chmod -R a-w /var/lib/research-runs/$RUN/src
# (c) reserve: check + append under one lock
flock $A/budget.jsonl sh -c "/usr/bin/python3 -I -S -B /usr/local/lib/research-harness/contract_check.py \
  --phase reserve --approval $A/approval.json --run $REPO/experiments/runs/$RUN.json --budget $A/budget.jsonl \
  --snapshot /var/lib/research-runs/$RUN/src --repo $REPO | sudo tee -a $A/budget.jsonl"
# (d) launch as the user (re-checks, then execs; the pid is recorded in <run-dir>/launch.json)
/usr/bin/python3 -I -S -B /usr/local/lib/research-harness/research_launch.py \
  --approval $A/approval.json --run $REPO/experiments/runs/$RUN.json --budget $A/budget.jsonl \
  --snapshot /var/lib/research-runs/$RUN/src --repo $REPO --run-dir ~/research-runs/$P/$RUN
```

Note on (c): if the check rejects, `tee` receives no input and appends nothing. Exactly one line is appended per successful reservation (F-GATE-2c).

## 4. What these tools do and do not guarantee (V1)
- **They guarantee**, when used as above:
  - the launched argv matches the approved template;
  - the sealed code equals the packet's tree;
  - frozen files and the contract are unchanged;
  - edits are confined to the editable surface relative to `base_tree`;
  - the RUN ID is reserved exactly once within budget;
  - the environment *labels* match.
- **They do not guarantee:**
  - that nobody launches outside the wrapper (operator discipline; accepted residual risk);
  - that the environment labels are true (the interpreter's real versions are not probed);
  - that code imported from **outside** the snapshot is sealed. Packages installed in editable mode (e.g. Isaac Lab's `pip install -e`) resolve to the live checkout, not the sealed copy. The Isaac Lab adapter (step 3.10) must address this before Isaac Lab runs rely on sealing;
  - any isolation of the running experiment: it runs with the user's full privileges and network.
