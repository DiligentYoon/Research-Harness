# Dependency Inventory (Phase 3.0)

Status: **revision 3. Codex T007 found 2 BLOCKING, 3 MAJOR, 1 MINOR; T008 re-check: all RESOLVED after the M2/M3 corrections, no new BLOCKING, ready for the gate. Awaiting human approval.** Nothing listed here has been installed. Facts were gathered read-only on 2026-12-14. Package metadata comes from the PyPI JSON API and npm registry; skill contents come from the inspected pinned clones in `refs/`.

Scope rule: only what Phase 3 steps 3.1–3.10 demonstrably need. Anything else is DEFER, with its trigger.

## 1. Host baseline (already present; nothing to install)

| Item | Observed | Used by |
|---|---|---|
| `/usr/bin/python3` | 3.12.3 (system). stdlib incl. `json`, `hashlib`, `venv`; **no `ensurepip`**, so `python3 -m venv` would need the apt package `python3-venv`, a privileged change | Trusted path (`contract-check`, `research-launch`) via `/usr/bin/python3 -I -S`; K-Dense hypothesis-generation helpers (stdlib-only) |
| `python3` on PATH | → `~/Apps/miniconda3/envs/isaaclab/bin/python3` | **Must not be used by harness tools** (D-016) |
| git / tar / flock / sha256sum | 2.43.0 / GNU / util-linux 2.39.3 / coreutils | Channel validation, sealing, reservation lock, digests |
| Node / npx | v26.15.0 / 12.2.3 | Skills CLI (if used; §3) |
| conda | 26.9.4 (`~/Apps/miniconda3`); envs: base, isaaclab, risk_flow | Proposed host for the analysis env (§2) |
| Herdr / Claude Code / Codex CLI | 0.9.5 (Apache-2.0) / 2.1.346 (Anthropic commercial terms) / 0.177.4 (Apache-2.0) | L1 runtime; `codex sandbox` for acceptance re-runs (D-014) |

### Human-only storage tools (ARCHITECTURE §7, D-016) [T007 M2]
Debian package versions (`dpkg-query`, 2026-12-14). Executables are used by fixed absolute path, verified before use. sudo is used **only** by the human to store files. It is never used to run harness code or create packages.

| Tool (path) | Package / version | License | Role |
|---|---|---|---|
| `/usr/bin/sudo` | sudo 1.9.15p5-3ubuntu5.24.04.4 | ISC-style | Human elevation for storage only |
| `/usr/bin/install`, `/usr/bin/cp`, `/usr/bin/chown`, `/usr/bin/chmod`, `/usr/bin/tee`, `/usr/bin/sha256sum` | coreutils 9.4-3ubuntu6.3 | GPL-3.0+ | Root-owned installs, sealing (`cp --no-dereference`), modes, budget append, digests |
| `/usr/bin/tar` | tar 1.35+dfsg-3ubuntu0.5 | GPL-3.0+ | Unpack `git archive` into user staging |
| `/usr/bin/git` | git 1:2.43.0-1ubuntu7.5 | GPL-2.0 | Export, diff, tree hashes |
| `/usr/bin/flock` | util-linux 2.39.3-9ubuntu6.7 | MIT (`sys-utils/flock.c`, per `/usr/share/doc/util-linux/copyright` L119–121) | Serialize recheck + reservation |
| `/usr/bin/python3` | python3.12 3.12.3-1ubuntu0.18 | PSF-2.0 | Trusted path and stdlib tests (`unittest`), `-I -S -B` |

### Test runner for steps 3.1–3.6, 3.8, 3.10 [T007 M2]
- stdlib `unittest` under `/usr/bin/python3 -I -S -B`.
- Strict JSON fixtures.
- The CPU toy experiment (3.6) and the adapter boundary tests (3.10) use **stdlib only**; quaternion math is done in pure Python, with no simulator imports.
- **No new Python distribution is needed for these steps.**
| uv | **missing** | Not needed; installing it would execute a third-party installer, so DEFER |

### Isaac Lab research environment (read-only query; never modified)
These versions feed the `isaaclab-2.3.2` adapter's version guard (D-007), resolving REFERENCE_STUDY §6 open question 1.

| Component | Version |
|---|---|
| Isaac Lab (repo `~/Repos/IsaacLab`, `VERSION`) | 2.3.2 (ext `isaaclab` 0.54.2, `isaaclab_rl` 0.4.7, `isaaclab_tasks` 0.11.12) |
| Isaac Sim (`isaacsim`) | 5.1.0.0 |
| RSL-RL (`rsl-rl-lib`) | 3.1.2 |
| torch / numpy / sympy / scipy / gymnasium | 2.7.0+cu128 / 1.26.0 / 1.13.3 / 1.15.3 / 1.2.1 |
| GPU / driver | NVIDIA GeForce RTX 5080 / 580.196.07 |

## 2. Proposed analysis environment (new; separate from Isaac Lab)

Purpose: needed **only** for:
- step 3.7 math-verification worked examples;
- the K-Dense `sympy` pilot.

It is never used for simulator code.

| Package | Pin | License | Why | Notes |
|---|---|---|---|---|
| python | constraint 3.12.* (exact build recorded at resolution) | PSF | Matches the system Python | |
| sympy | 1.14.0 | BSD-3-Clause | Exact symbolic checks (W3); the K-Dense skill targets 1.14.0 | The Isaac env has 1.13.3; it is not touched |
| mpmath | **1.3.0** | BSD-3-Clause | Required by sympy | sympy 1.14.0 requires `mpmath>=1.1,<1.4`. The resolver already enforces this; the explicit pin aids repeatability |
| numpy | constraint ≥1.26 (exact build recorded at resolution) | BSD-3-Clause | FD Jacobians, eigenvalues | |
| scipy | constraint ≥1.11 (exact build recorded at resolution) | BSD-3-Clause | `scipy.linalg.solve_discrete_lyapunov` for the `dlyap` residual example | Replaces python-control for v1 |

Creation procedure [T007 B1]. Creating an environment **installs packages, and conda can run package pre/post-link scripts** (conda 26.9.4 `core/link.py`). It is not "download only". Three separately scoped stages:
1. **Resolve (no install).** `conda create --dry-run --json -p <dedicated prefix> -c conda-forge --override-channels …` records the exact channel, platform, transitive builds, hashes, and licenses.
2. **Review.** Inspect the downloaded package archives for `pre-link`/`post-link`/`pre-unlink` scripts before linking. The human approves **that exact transaction**.
3. **Install and verify.** Install into a dedicated prefix (`~/.research-harness/envs/harness-analysis`; never base, isaaclab, or risk_flow). Verify `conda list --explicit --md5` against the approved transaction, and keep it as `envs/harness-analysis.lock.txt`.

Alternative (Codex, untested): a pip-free system `venv` populated with reviewed wheels via the installed base pip's `--target` option. It avoids apt and uv. Recorded for comparison and not exercised.

Rejected:
- `apt install python3-venv`: privileged change.
- uv: third-party installer script.

### Torch for the FD-vs-autograd example (3.7) [T007 B2]
Importing torch executes third-party code. "Read-only" is not enforced just by choosing an environment. Options (recommendation first):
- **(a) CPU-only torch in the analysis env.** Added to stage 1's dry run; resolved size, license (BSD-3-Clause), and dependencies reviewed before approval.
- **(b) Exception: run in the existing `isaaclab` env.**
  - Separately approved for 3.7 only.
  - Explicit interpreter path, CPU only (`CUDA_VISIBLE_DEVICES=""`), `PYTHONDONTWRITEBYTECODE=1`, isolated temporary caches, read-only research prefix and checkout.
  - Run under `codex sandbox` (workspace-write) as the write-boundary check.
- **(c) Pending.** Record the autograd check as pending until (a) or (b) is approved.

Trusted tools (checker, wrapper) always stay on `/usr/bin/python3 -I -S -B`.

## 3. Agent skills (text assets; installing ≠ permission to run their scripts)

| Skill | Source pin | License | Files with executable content | Runtime deps | Proposed |
|---|---|---|---|---|---|
| test-driven-development | obra/superpowers `522986dabe61` | MIT | none | — | Install (3.9) |
| systematic-debugging | same | MIT | `find-polluter.sh`, `condition-based-waiting-example.ts` (examples) | bash (scripts are not run without separate review) | Install (3.9) |
| verification-before-completion | same | MIT | none | — | Install |
| receiving-code-review | same | MIT | none | — | Install |
| using-git-worktrees | same | MIT | none | — | **ADAPT**: harness override note (D-003); install with override |
| writing-plans, requesting-code-review | same | MIT | none | — | Used as templates, not installed as auto-routed skills |
| K-Dense `sympy` | K-Dense-AI/scientific-agent-skills `157fc7be3a4b` | MIT (repo) / skill metadata points to SymPy's BSD license | none (Markdown references only) | sympy 1.14.0 (analysis env) | Pilot install (3.9) |
| K-Dense `hypothesis-generation` | same | MIT | 7 Python CLIs + `_common.py` under `scripts/` | **stdlib + sibling imports** (e.g. `validate_prediction_matrix.py` L11, L23) | Pilot install; helpers run only through an inspected runner (`/usr/bin/python3 -I -S -B` adding **only** the verified installed `scripts/` dir to `sys.path`), never from `refs/`. Fixture execution (valid + invalid, in `codex sandbox`) is approved first; reliance comes only after it passes. Bare `python3` examples in the skill text are overridden [T007 M1] |

Install mechanism, step 3.9 [T007 M3]:
- **(a) Recommended: copy mode.** Copy the reviewed directories from the pinned clone into project `.agents/skills/`, with relative symlinks in `.claude/skills/`. No third-party code executes. Before copying:
  - verify the full commit ID, and copy the **pinned git blobs** (`git archive <commit> -- <skill dir>`), or compare the actual copied bytes against `git ls-tree -r <commit>` blob hashes. `git ls-files -s` reports only the index and is not sufficient;
  - reject unexpected files and links;
  - preserve the upstream `LICENSE` (superpowers) / `LICENSE.md` (K-Dense) notices beside the copies;
  - record upstream and adapted hashes separately in `skills/INVENTORY.md`, and keep the using-git-worktrees override as an explicit separate file;
  - copied scripts stay inert until separately approved.

  Tests: clean restore from INVENTORY, discovery in both agents, excluded skills absent.
- **(b) Skills CLI** `npx skills@1.11.0` (MIT). Each `npx` run executes the npm package. Its capabilities (project scope, local source) are **deferred** unless separately approved. Plan 3.9's CLI verification is replaced by copy-mode verification.

The Superpowers full plugin and the Codex plugin are **not** installed (D-003).

## 4. Harness-owned code (to be written; human-reviewed before any privileged install, D-016)

| Item | Runtime | External deps |
|---|---|---|
| `scripts/contract-check`, `scripts/research-launch` | `/usr/bin/python3 -I -S` | none (stdlib: json, hashlib, os, pathlib, subprocess for `git`) |
| Channel validation, acceptance re-runs | git, sha256sum, `codex sandbox` | none new |

## 5. Deferred (no install in Phase 3)

| Item | Reason | Trigger |
|---|---|---|
| python-control 0.10.2 (BSD-3; dependency list illustrative: numpy, scipy, matplotlib) | scipy covers the v1 `dlyap` example | Need for control-design tooling beyond scipy |
| rliable 1.2.0 (Apache-2.0; dependency list illustrative: arch, seaborn, pandas, absl-py, numpy, scipy; recheck release metadata before activation) | Heavy; only needed when real multi-seed results are aggregated | First real evaluation in Phase 5 |
| K-Dense experimental-design / statistical-analysis / statistical-power | D-004 | A concrete study design needs them |
| uv | Third-party installer | — |
| Lean, Z3, MLflow, Inspect AI | D-009 | Measured need |

## 6. Approval requested (each a separate gate)
1. **Analysis env, stage 1 only:** run the `conda create --dry-run` resolution (sympy 1.14.0, mpmath 1.3.0, numpy, scipy, plus CPU torch if 2(a)) and review the resolved transaction. **Installation is a later, separate approval of that exact transaction.**
2. **Torch for 3.7:** choose (a) CPU torch in the analysis env, (b) a constrained one-time exception in the isaaclab env, or (c) pending.
3. **Skills (at 3.9):** copy-mode installation from the inspected pinned clones (§3), with K-Dense helper fixture execution approved separately.

No step in this inventory requires a privileged system change. The privileged storage of the checker and wrapper (step 3.4) follows human source review (D-016).

## 7. Stage 1 result: analysis env resolution (2026-12-14; dry run, nothing installed)
- Command and the exact resolved set (name, version, build, md5, sha256, license): `envs/harness-analysis.resolution.json`.
- **60 packages, 198 MB download**, conda-forge linux-64 only. The largest are libtorch (56 MB), pytorch (29 MB), python (23 MB), and scipy (18 MB).
- **No CUDA or NVIDIA packages.** PyTorch is `2.7.0 cpu_generic_py312_he264d8d_0`, with OpenBLAS via `nomkl`.
- Versions vs the research env (isaaclab):

  | Package | Analysis env | Research env |
  |---|---|---|
  | torch | 2.7.0 CPU | 2.7.0+cu128 (same version) |
  | python | 3.12.16 | 3.11 |
  | numpy | 2.5.5 | 1.26.0 |
  | scipy | 1.18.1 | 1.15.3 |
  | sympy | 1.14.0 | 1.13.3 |

  Numerical results from 3.7 examples are therefore not bit-identical to the research env. This is acceptable for verification oracles; note it when comparing.
- **Licenses:** mostly BSD-3 / MIT / Apache-2.0 / PSF. The GPL/LGPL entries are runtime libraries (gcc runtime, gmp/mpfr/mpc, readline, libgfortran) used as shared libraries; nothing is redistributed.
- **First attempt:** the unpinned `pytorch=2.7.0=cpu*` solve did not finish in 25 minutes and was stopped. The exact build pin solved in about 13 minutes.
- **Open before installation (stage 2, separate approval):** inspect the downloaded archives for `pre-link`/`post-link`/`pre-unlink` scripts. This needs a download-only fetch into the package cache. Then install into the dedicated prefix and verify `conda list --explicit --md5` against this file.

## 8. Stage 2a result: download-only and static inspection (2026-12-15; approved; nothing installed)
- **Download:** `curl --proto =https` fetched the exact 60 URLs from the dry-run resolution into `~/.research-harness/downloads/harness-analysis/files/` (189 MB). conda was not run, and no environment, prefix, or package-cache entry was created. The Isaac Lab env was not touched.
- **Integrity:** 60/60 match the recorded SHA-256 (`sha256sum -c SHA256SUMS`). Before downloading, every URL was checked to be under `https://conda.anaconda.org/conda-forge/{linux-64,noarch}/`, and its sha256 to equal `envs/harness-analysis.resolution.json`.
- **Method:** `scripts/inspect_conda_pkgs.py` reads archives in memory with `zipfile`/`tarfile` (`.conda` inner streams via `/usr/bin/zstd -dc`). It extracts nothing to disk and executes nothing.
- **Findings:**

  | Install-time mechanism | Found | What runs, side effects |
  |---|---|---|
  | `pre-link` / `post-link` / `pre-unlink` scripts | **none** in all 60 | — |
  | Activation scripts (`etc/conda/activate.d`, `deactivate.d`, `env_vars`) | **none** (gmp, gmpy2, and libopenblas ship only `etc/conda/test-files/`, which conda does not run) | — |
  | noarch: python (13 pkgs: filelock, fsspec, jinja2, mpmath, networkx, packaging, pip, pybind11, pybind11-global, setuptools, sympy, typing_extensions, wheel) | yes | **conda runs the new env's own `python -m compileall`** on their `.py` files. This is the only code that runs during install: CPython's byte-compiler from the package being installed, not package code. Writes `.pyc` files inside the prefix only. |
  | Entry points (pip, pip3, pybind11-config, isympy, wheel) | yes | conda writes small launcher scripts into `<prefix>/bin`. Nothing runs at install. |
  | Prefix replacement (`info/has_prefix`; 14 pkgs incl. python, pytorch, openssl) | yes | conda rewrites the placeholder path to the prefix in those files. A text/binary edit, no execution. |
  | `.pth` startup hook | 1: setuptools `distutils-precedence.pth` | Runs at **every start of this env's Python** (not at install). Enables setuptools' distutils shim unless `SETUPTOOLS_USE_DISTUTILS=stdlib`. Effect stays inside this env. |
  | Path traversal, absolute members, escaping symlinks, device files, setuid/setgid | **none** | — |

- **Correction:** the stage 1 record listed every package as `linux-64`. 19 are noarch (13 python and 6 generic). `envs/harness-analysis.resolution.json` was corrected from each package's `info/index.json`.
- **Assessment:** no package-supplied script runs at install. Code runs only in the noarch byte-compile step and the setuptools `.pth` at interpreter start, both confined to the new prefix.
- **Stage 2b (needs separate approval):** install from these verified local files, offline, into the dedicated prefix `~/.research-harness/envs/harness-analysis`. Proposed command, not run: `conda create --offline -p ~/.research-harness/envs/harness-analysis --file <explicit list of the 60 verified local files>`. Then verify with `conda list -p … --explicit --sha256` against the resolution record.

## 9. Stage 2b result: offline installation (2026-12-15; approved; done)
- **Inputs:** the 60 downloaded files only, re-verified (sha256 and md5) against `envs/harness-analysis.resolution.json`. The explicit list keeps the dry-run link order.
- **Command:** `env -i HOME PATH=/usr/bin:/bin CONDA_PKGS_DIRS=~/.research-harness/pkgs CONDA_OFFLINE=true ~/Apps/miniconda3/bin/conda create --offline --yes -p ~/.research-harness/envs/harness-analysis --file explicit.txt`. Exit 0.
  - No re-resolution and no download: an explicit list with local `file://` URLs.
  - The log's "Downloading and Extracting Packages" is conda's fixed phase label.
- **Inventory:** `conda list --explicit --md5` gives 60 packages, an exact match to the resolution record (name, version, build, md5), with no extras.
- **Isolation:** listings of base `conda-meta`, `isaaclab/conda-meta`, and both shared package caches were identical before and after. No root, no sandbox change.
- **Functional check** (`envs/check_harness_analysis.py`, under `env -i … python -I`): all pass.
  - python 3.12.16; numpy 2.5.5; scipy 1.18.1; sympy 1.14.0; torch 2.7.0.
  - numpy linear solve: ok.
  - scipy `solve_continuous_lyapunov`: residual ok, eig(P) = [0.191, 1.309] > 0.
  - sympy derivative: verified symbolically.
  - torch autograd Jacobian vs central finite differences: max error 7.0e-11.
  - `torch.version.cuda = None`: CPU-only build confirmed.

