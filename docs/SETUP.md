# Setup and Environment Verification

Host verified on 2026-12-14. Repeat the verification on every new machine.

## Verified environment

| Component | Version | Check |
|---|---|---|
| OS | Ubuntu 24.04.5 LTS | `cat /etc/os-release` |
| Herdr (client and server) | 0.9.5 (endpoint protocol 22, compatible) | `herdr status` |
| Claude Code | 2.1.346 | `claude --version` |
| Codex CLI | 0.177.4 (sandbox: workspace-write, approvals: on-request; UI footer shows model "GPT-6.3-Astra") | `codex --version` |
| bubblewrap | 0.9.0 (`/usr/bin/bwrap`) | `bwrap --version` |
| Isaac Lab (research env, **do not upgrade**) | v2.3.2 (`~/Repos/IsaacLab`) | `git -C ~/Repos/IsaacLab describe --tags` |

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

Consequence: Codex cannot call Herdr. Lead-to-Codex delegation uses Herdr (`agent prompt --wait`). Codex-to-lead results and requests use the workspace file channel (`.harness/channel/`, see `docs/ARCHITECTURE.md`). The T000 round trip was verified: the task-file sha256 matched and request R000 was delivered.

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

`codex sandbox -c sandbox_mode="workspace-write"` (lead-side isolated re-runs, 2026-12-14):
- cwd writable;
- `$HOME` read-only (lead store protected);
- `/tmp` read-only;
- `socket.socket()` → EPERM.

In the default (read-only) mode, the cwd is also read-only. The `-c` override is marked deprecated; Phase 3 moves it to a `config.toml` profile.

The socket result is scoped: the default IPv4 TCP socket was tested; other families were not exhaustively tested.

Trust boundary summary (see ARCHITECTURE §2):
- **Codex:** writes only its cwd and `/tmp` (OS-enforced). Herdr socket and IPv4 socket creation are denied.
- **Claude Code:** has no OS sandbox; permission rules are client policy. It cannot `sudo` without the human's password (`sudo -n true` → "a password is required").
- **Root-owned paths:** writable only by the human. They hold contract approvals (`/var/lib/research-approvals/`) and the trusted checker (`/usr/local/lib/research-harness/`), both created in Phase 3 with human `sudo` (D-006).

## Re-verification checklist (new machine or after an OS upgrade)
1. `herdr status` reports `endpoint_compatible: yes`.
2. `bwrap --unshare-net --ro-bind / / true` exits 0.
3. In a Codex pane: `ls` succeeds, and writing outside the workspace fails.
4. Channel round trip: run task T000 (`.harness/channel/tasks/T000.md`) and compare the sha256.
