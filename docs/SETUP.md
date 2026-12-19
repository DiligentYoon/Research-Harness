# Setup and Environment Verification

Host verified on 2026-12-14. Repeat the verification on every new machine. Project frameworks (simulators, training libraries) are not harness prerequisites; each project pins and verifies its own.

## Verified environment

| Component | Version | Check |
|---|---|---|
| OS | Ubuntu 24.04.5 LTS | `cat /etc/os-release` |
| Herdr (client and server) | 0.9.5 (endpoint protocol 22, compatible) | `herdr status` |
| Claude Code | 2.1.346 | `claude --version` |
| Codex CLI | 0.177.4 (sandbox: workspace-write, approvals: on-request; UI footer shows model "GPT-6.3-Astra") | `codex --version` |
| bubblewrap | 0.9.0 (`/usr/bin/bwrap`) | `bwrap --version` |

The Herdr integrations for Claude Code and Codex are installed (`~/.codex/hooks.json`, `~/.codex/herdr-agent-state.sh`), so Herdr can track both agents' lifecycle state.

## Dependency: AppArmor profile for bubblewrap (Ubuntu 23.10+)

### Problem
Ubuntu 24.04 sets `kernel.apparmor_restrict_unprivileged_userns=1`. Unprofiled binaries cannot create unprivileged user namespaces. The Codex CLI Linux sandbox uses bubblewrap, which needs them, so **every Codex sandboxed command failed** before running:

```
bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted   # bwrap --unshare-net ...
bwrap: setting up uid map: Permission denied                    # bwrap ...
```

Codex also shows the startup warning "Codex's Linux sandbox uses bubblewrap and needs access to create user namespaces."

### Fix applied (human-approved, 2026-12-14)
The researcher installed the upstream AppArmor extra profile `/etc/apparmor.d/bwrap-userns-restrict` and loaded it. It is byte-identical (`cmp`) to `/usr/share/apparmor/extra-profiles/bwrap-userns-restrict`, which the `apparmor-profiles` package (4.0.1really4.0.1-0ubuntu0.24.04.9) ships. The copy in `/etc/apparmor.d/` is not owned by dpkg.

- Profile `bwrap` (attaches to `/usr/bin/bwrap`): `allow userns`, capabilities, and mount.
- Child processes are transitioned to the `unpriv_bwrap` profile with `audit deny capability`. Bubblewrap can therefore create its sandbox, but programs inside it get no capabilities, so bwrap cannot be used to bypass the user-namespace restriction.
- The global sysctl remains `kernel.apparmor_restrict_unprivileged_userns=1` (unchanged).

Install procedure (needs sudo, run by a human):

```bash
sudo apt install apparmor-profiles          # provides /usr/share/apparmor/extra-profiles/
# Review the profile first, then:
sudo install -m 644 /usr/share/apparmor/extra-profiles/bwrap-userns-restrict /etc/apparmor.d/
sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict
```

Rollback: `sudo apparmor_parser -R /etc/apparmor.d/bwrap-userns-restrict && sudo rm /etc/apparmor.d/bwrap-userns-restrict` (Codex's sandbox stops working again).

Rejected alternatives:
- Running Codex with `--sandbox danger-full-access` or `--dangerously-bypass-approvals-and-sandbox`. This violates the no-bypass rule.
- Setting the sysctl to 0. It is system-wide and weakens every binary.

### Verification (2026-12-14)
Host:

```
$ bwrap --unshare-net --ro-bind / / true && echo BWRAP_OK     -> BWRAP_OK
$ bwrap --ro-bind / / true && echo BWRAP_PLAIN_OK             -> BWRAP_PLAIN_OK
```

Inside the Codex sandbox (workspace-write, no escalation):

| Probe | Exit | Result |
|---|---|---|
| `ls refs` | 0 | OK, workspace readable |
| `head -1 refs/superpowers/README.md` | 0 | OK |
| `touch .harness_probe && rm .harness_probe` | 0 | OK, workspace writable |
| `touch ~/codex_outside_probe` | 1 | Read-only file system (**isolation holds**) |
| `curl https://github.com` | 6 | Could not resolve host (**network blocked in shell**) |
| `herdr agent list` | 1 | `PermissionDenied` (**Herdr socket unreachable from sandbox**) |
| `herdr agent prompt lead '...'` | 1 | `PermissionDenied` |

Consequence: Codex cannot call Herdr. Lead-to-Codex delegation uses Herdr (`agent prompt --wait`). Codex-to-lead results and requests use the workspace file channel (`.harness/channel/`, see `docs/ARCHITECTURE.md`). A bootstrap round trip was verified on 2026-12-14: the task-file sha256 matched and a worker request was delivered.

## Writable roots, sockets, and devices (T004, 2026-12-14)

| Probe (inside the Codex sandbox) | Exit | Result |
|---|---|---|
| `touch /tmp/t004 && rm /tmp/t004` | 0 | `/tmp` **is writable** |
| `touch /var/tmp/t004` | 1 | Read-only file system |
| `touch ~/.research-approvals-probe` | 1 | Read-only file system (`$HOME` outside cwd protected) |
| `ls /dev/ttyUSB* /dev/ttyACM* /dev/video*` | — | None exist on this host, so **device isolation is untested** |
| `python3 -c "socket.socket()"` | 1 | `PermissionError: [Errno 1]`: **default IPv4 TCP socket creation fails** (other families not exhaustively tested) |
| `git worktree list` | 0 | Readable |
| `$CODEX_SANDBOX_NETWORK_DISABLED` | — | `1` |

`codex sandbox` for lead-side isolated re-runs (D-014). **Corrected 2026-12-14 during step 3.3:** an earlier note recorded `/tmp` as read-only. That was wrong for workspace-write: `/tmp` and `$TMPDIR` are writable roots by default. The harness therefore always runs:

```
codex sandbox -c sandbox_mode="workspace-write" \
  -c sandbox_workspace_write.exclude_slash_tmp=true \
  -c sandbox_workspace_write.exclude_tmpdir_env_var=true -- <argv>
```

With the cwd under `~/.research-harness/<project>/reruns/`, the probes (`env -i`, Python `-ISB`) give:

| Probe | Without exclusions | With exclusions (harness) |
|---|---|---|
| Write the cwd | allowed | allowed |
| Write `/tmp/...` | **allowed** | denied (EROFS) |
| Write `$HOME/...`, `/var/tmp/...` | denied | denied |
| Create `AF_INET` TCP/UDP, `AF_INET6` | EPERM | EPERM |
| Create `AF_UNIX` | allowed | allowed |
| Connect to the Herdr sockets (`herdr.sock`, `herdr.sock.agent`, `herdr-client.sock`), the D-Bus session bus, and the snapd session socket | — | EPERM |

Other notes:
- In the default (read-only) mode, the cwd is also read-only.
- The `-c` override is marked deprecated.
- Untested: device nodes (no serial or video devices on this host), read access (the sandbox can **read** most of `$HOME`, so secrets readable by the user are readable by checks; network egress is denied, but checks can write what they read into their own workdir), and abstract-namespace Unix sockets.
- Regression fixture: F-ISO-1 (`tests/test_channel_accept.py`).

The socket result is scoped: the default IPv4 TCP socket was tested; other families were not exhaustively tested.

Trust boundary summary (see ARCHITECTURE §2):
- **Codex (interactive agent):** writes only its cwd and `/tmp` (OS-enforced). Herdr socket and IPv4 socket creation are denied.
- **Lead re-runs (`codex sandbox` with exclusions):** write only the per-run workdir. IP sockets are denied and the tested Unix-socket connects are denied.
- **Claude Code:** has no OS sandbox; permission rules are client policy. It cannot `sudo` without the human's password (`sudo -n true` → "a password is required").
- **Root-owned paths:** writable only by the human. They hold contract approvals (`/var/lib/research-approvals/`) and the trusted checker (`/usr/local/lib/research-harness/`), both created in Phase 3 with human `sudo` (D-006).

## Re-verification checklist (new machine or after an OS upgrade)
1. `herdr status` reports `endpoint_compatible: yes`.
2. `bwrap --unshare-net --ro-bind / / true` exits 0.
3. In a Codex pane: `ls` succeeds, and writing outside the workspace fails.
4. Channel round trip: issue a trivial task with `scripts/channel_accept.py issue`, let the worker answer it, and accept it (skill `file-channel`).

## CLI status lines (D-021; applied 2026-12-15 with human approval)
**Backup** of the previous configs, with SHA-256 in `SHA256SUMS`: `~/.research-harness/backups/statusline-20261215/` holds `claude-settings.json` and `codex-config.toml`. To restore, copy them back.

**Claude Code** (2.1.347):
- **Change:** `~/.claude/settings.json` changes only `statusLine.command` → `$HOME/.claude/statusline.sh`. The `SessionStart` Herdr hook, model, and theme are unchanged.
- **Script:** `~/.claude/statusline.sh`, with a copy in `templates/claude-statusline.sh`. It makes one `/usr/bin/jq` call on the JSON Claude Code passes in. No network, polling, or `refreshInterval`.
- **Output:** `Opus 5.5·medium │ ctx 346k/1M 34% │ ac 87% │ used 5h 29% 7d 12%` (verified in the live lead pane).
  - `ctx A/B P%`: tokens now in the context (`total_input_tokens`) over the **full** window (`context_window_size`); P = A×100/B, the same denominator for count and percentage.
  - `ac Q%`: Claude Code's `used_percentage`, measured against the **auto-compact window** (compaction at 100%). On the verification screen, 34% of the full window was 87% of the auto-compact window.
  - `used 5h/7d`: account rate-limit **usage** (consumed, not remaining). Shown only when Claude Code provides `rate_limits` (subscription accounts, after the first response).
  - Session cost is not shown (human decision). Claude Code has no native cumulative session-token field, so none is shown.

**Codex** (codex-cli 0.177.4):
- **Change:** `~/.codex/config.toml` changes only `[tui] status_line` → `["model-with-reasoning", "context-used", "context-window-size", "used-tokens", "five-hour-limit", "weekly-limit"]`. Herdr `hooks.json` and the hook trust state are unchanged.
- **Verified** in a temporary Codex session in a separate Herdr pane, which was closed afterwards. The working `codex` session was left alone and picks this up at its next start.
  - before the first turn: `GPT-6.2-Sol high · Context 0% used · 5h 29% left · weekly 81% left`
  - after one turn: `GPT-6.2-Sol high · Context 1% used · 475K window · 4.29K used · 5h 29% left · weekly 81% left`
- **Reading it:**
  - The window size and `used` tokens appear only after the first response.
  - Codex labels its limits as **remaining** ("left"), the opposite of Claude Code's `used`. Both labels are explicit on screen.
  - In a 79-column pane the line wraps to two rows.
  - `used-tokens` is **cumulative session tokens**. After resuming the long-running worker session it showed `Context 43% used · 475K window · 759K used`, and 759K exceeds the window.
- **Applying to a running session:** Codex reads `config.toml` only at start. On 2026-12-15 the idle worker was exited (Ctrl+C) and restarted in the same pane with its history kept: `herdr agent start codex --kind codex --pane <pane> -- resume <SESSION_ID>`. Codex prints the id on exit; use the explicit id, not `--last`, because `--last` may pick a newer side session. Sandbox defaults come from `config.toml`, so they are unchanged.
- **Claude Code** picks up `statusLine` changes without a restart (verified live). If a restart is ever needed, `claude --resume <id>` (or `/resume`) keeps the conversation.

## Analysis environment `harness-analysis` (D-018; installed 2026-12-15 with human approval)
- **Prefix:** `~/.research-harness/envs/harness-analysis` (Python 3.12.16, CPU-only PyTorch 2.7.0). Package cache: `~/.research-harness/pkgs`. Base and the existing project envs and package caches were verified unchanged.
- **Run tools** with `env -i HOME=$HOME PATH=/usr/bin:/bin ~/.research-harness/envs/harness-analysis/bin/python -I <script>`. Never activate it inside a project environment's shell.
- **Verification:** `envs/check_harness_analysis.py` (all checks pass). The exact resolved package set with hashes and licenses is `envs/harness-analysis.resolution.json`.

## Protected tools: gate 2 install (2026-12-15; human-run; verified by the lead)
- **The human ran** `docs/PROTECTED_OPS.md` §1 with the gate-1 digests (D-024).
- **The lead verified independently**, read-only and with no sudo:
  - `/usr/local/lib/research-harness/` is `root:root 755`. It holds `contract_check.py` and `research_launch.py`, both `root:root 644` regular files and not executable.
  - The sha256 values are `b039df63…a048` and `29360040…bb81`, equal to D-024, and both files are byte-identical to the reviewed `scripts/`.
  - `/var/lib/research-approvals` and `/var/lib/research-runs` are `root:root 755` and empty.
  - Every ancestor (`/`, `/usr`, `/usr/local`, `/usr/local/lib`, `/var`, `/var/lib`) is `root:root 755`.
  - `find … \( -type l -o -perm /7022 -o ! -user root \)` over the three roots found nothing: no links, no special bits, no group/other write, no non-root owner.
- **Never executed as root.** Both tools run only as the ordinary user (they refuse euid 0).

## Protected tools: current install (D-027 upgrade, human-run)
Installed under `/usr/local/lib/research-harness/` (root-owned, mode 644) and byte-identical to `scripts/`:
- `contract_check.py` sha256 `4f0e961418a4dea283ce2d1718bb69961f06ef0f3b6d78a8fcab5171966edb47`
- `research_launch.py` sha256 `fb62778c5b51fc2614a994fb02989a6869de0e4ac7bf4e039a1070e326592f2b`
- `sealed_entry.py` sha256 `32a815d1197cec4ec4f393e3707ea93e40c053ed2055eeb25aad3631ba1f31fe`

Check before relying on them: `sha256sum /usr/local/lib/research-harness/*.py scripts/{contract_check,research_launch,sealed_entry}.py`.
