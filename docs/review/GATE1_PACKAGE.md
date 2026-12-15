# Gate 1 review package (step 3.4): manifest

Package commit: `f6176f0237d726ea68a015c8fbf993dc6b9b7e32` (2026-12-15). All five files are identical at this commit and at the repository HEAD when the package was built.

| File | Lines | SHA-256 | git blob |
|---|---|---|---|
| `scripts/contract_check.py` | 721 | `b039df635dfc08ac9e106ea74cbe41ba2ef812b5e4fe94325c6dc98225c8a048` | `82e6e9e7aa75f3673f454630e9a449b25672d3fe` |
| `scripts/research_launch.py` | 140 | `29360040b634d2523609bf4c06d825936d3088d2a69f1f998a24b19b64c5bb81` | `f4479c981590f4cf65dd674a234614ce961cf7f8` |
| `tests/test_contract_check.py` | 801 | `3f6addf68c5b1cd3ed794fcfcad1bca90799aec50a19c16ed2600b926f19159c` | `48900bf709c5c2109f840a6207dbe861cfbd322f` |
| `docs/PROTECTED_OPS.md` | 162 | `ab76d989f95d2fc77776d43059d0e1e7881a15a0ff103d233a7240fdeb95aa6d` | `e9da7627aec9632734d6482a270bcc635fad24fa` |
| `docs/review/GATE1_REVIEW.md` | 251 | `e41ba70d86022c8a65b348f73f7d6470ea5f82a4eb2d2c478d10ed0747d9bcfa` | `4ee56aaacad360724572198d56d7518bc9d610d2` |

- **Single archive:** `~/.research-harness/review/gate1-review-f6176f0.tar`, built with `git archive` of exactly these five paths at the package commit. SHA-256 `0724e4236e0cfe9f43d45db65f8d5217a9e9fbead5ea306c3b97744a8cfc8bcf`.
- **Independent verification:**

  ```bash
  cd ~/Repos/Research_harness
  git archive --format=tar --prefix=gate1-review-f6176f0/ f6176f0 scripts/contract_check.py scripts/research_launch.py \
      tests/test_contract_check.py docs/PROTECTED_OPS.md docs/review/GATE1_REVIEW.md | sha256sum   # = archive digest
  for f in scripts/contract_check.py scripts/research_launch.py tests/test_contract_check.py docs/PROTECTED_OPS.md docs/review/GATE1_REVIEW.md; do
    git show f6176f0:$f | sha256sum; done                                                          # = table above
  ```

- **Code identity:** `contract_check.py`, `research_launch.py` and `PROTECTED_OPS.md` are byte-identical to `5179585`, which Codex T016 reviewed ("Ready for human source review: YES").
- **After T016:** only the test file (`2bc132b`) and GATE1_REVIEW.md changed.
- **Codex T017** (`docs/study/codex-gate1-final.md`) independently reviewed those diffs: "Post-T016 fixes resolved: YES", "Ready for human source review: YES". Its one nonblocking diagram MINOR is fixed in `f6176f0`, a document-only change.
- **Status: gate 1 APPROVED by the human on 2026-12-15 (D-024)** for exactly the digests above. Gate 2 (human-run install, PROTECTED_OPS §1) may proceed with these sources only.

## Stage A re-review package (D-027 rev 3; awaiting human source review)
Package commit `ddb7890`. Gate-1 baseline for the installed tools: `f6176f0` (D-024 digests). The installed tools stay unchanged until the human approves this package and performs PROTECTED_OPS §1b.

| File | SHA-256 at `ddb7890` | Change versus `f6176f0` |
|---|---|---|
| `scripts/contract_check.py` | `4f0e961418a4dea283ce2d1718bb69961f06ef0f3b6d78a8fcab5171966edb47` | gitlink entries in tree listings; `check_dependency`; snapshot equals the tree's blob entries; pin changes refused; dependency checks at export/reserve/launch |
| `scripts/research_launch.py` | `fb62778c5b51fc2614a994fb02989a6869de0e4ac7bf4e039a1070e326592f2b` | records `dependencies` in `launch.json`; passes `RESEARCH_DEPENDENCIES` to the command |
| `scripts/sealed_entry.py` | `8a474cd05e4d02a26909590653842779d7498d050698a49aa7fb325b49bd7f34` | new protected tool: runtime import policy and `imports.json` |
| `tests/test_contract_check.py` | `1dcd9efd45715e74cef0752fcddcf100391497e4c40bb82809e599f66204b94e` | `Dependency` class (11 tests, including integrated launch → entry) |
| `tests/test_sealed_entry.py` | `8cf8aee0dc9a205bfcdbabd07664e589e5b8cfeb063fd249fe76d5ed47777e4d` | new (14 tests) |
| `docs/PROTECTED_OPS.md` | `5e861560f8b014469b7372549de973c49254b071e7eae1dac8c883ec01e76cf8` | §1b upgrade block, approved-command form |

- **Review the diff:** `git diff f6176f0 ddb7890 -- scripts/contract_check.py scripts/research_launch.py scripts/sealed_entry.py docs/PROTECTED_OPS.md`. The policy is D-027 rev 3 in `docs/DECISIONS.md`.
- **Trust boundary:**
  - Unchanged: the main repo is sealed and verified, and nothing executes as root.
  - New: a gitlink dependency (AISL-RL) is trusted, NOT sealed. The checker verifies HEAD == gitlink and a clean checkout at export, reserve and launch (point-in-time). The entry binds imports to that checkout, to the snapshot, and to the approved roots.
- **Execution flow:**
  1. The human runs `export` (dependency must be at the gitlink and clean), seals, and runs `check reserve` (same dependency check, plus the pin must equal `base_tree`'s).
  2. `research_launch`: `check launch` (same dependency check), then `launch.json` with dependencies, then exec of the approved argv with `RESEARCH_DEPENDENCIES`.
  3. `sealed_entry`: preload check, `sys.path` filter, meta-path guard, `--check` resolution (not executed), and `imports.json`; then the script runs.
- **Tests:** 158/158 pass (`/usr/bin/python3 -I -S -B -m unittest discover -s tests -t .`), including the previous 132 regression tests.
  - Negative tests:
    - HEAD ≠ gitlink;
    - modified, deleted, mode-changed, staged, or untracked dependency files;
    - pin change, including inside an editable prefix and with an identical tree;
    - dependency files placed in the snapshot;
    - symlinked or missing checkout;
    - export from a dirty dependency;
    - an unverified checkout given as `--dep`, or the dependency supplied only via `--allow`;
    - preloaded module;
    - a finder supplying a bound, dunder, or check-only name from elsewhere;
    - namespace with an unapproved location;
    - extension-module name;
    - an original-only module;
    - bad environment or paths;
    - wrong cwd;
    - a create-only `imports.json`.
  - Real environment (CPU, no simulator):
    - `risk_flow` + scratch clone: `tasks` comes from the snapshot, `lib`/`wrapper` from the checked AISL-RL, `isaaclab` from `~/Repos/IsaacLab`; the original `~/Repos/Risk-Flow-Control/{src,AISL-RL/src}` entries are dropped; the unverified original AISL-RL is refused.
    - Read-only check of the original repo: refused, `HEAD 19f6cf2 ≠ gitlink f783517` (status unchanged).
- **Independent reviews (Codex, GPT family):**
  - T026 (design rev 2; superseded by the human decision);
  - T027 code review: reject, 2 BLOCKING and 4 MAJOR, all fixed;
  - T028 re-review: 4 RESOLVED, 2 PARTIAL, no new BLOCKING/MAJOR; both partials fixed after T028 and covered by tests that fail on the earlier code.
- **Known limitations:**
  - Dependencies, interpreter and Isaac Lab are not sealed and can change during a run.
  - The dependency check is point-in-time: a TOCTOU window exists between the checker's check and the import, and during the run.
  - Repo-local git `include` config is read (it runs no commands).
  - Direct file loaders, later `sys.path` edits, and child interpreters bypass the guard.
  - `imports.json` is same-user evidence.
  - Isaac Sim startup through the entry is UNVERIFIED until a human-run GPU smoke.
- **Status: awaiting human source review.**
