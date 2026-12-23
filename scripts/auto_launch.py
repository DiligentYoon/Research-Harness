#!/usr/bin/python3 -ISB
"""auto_launch: launch the GPU jobs of an autonomous research campaign (D-040, docs/AUTONOMOUS.md).

Run by the lead, as the ordinary user, from the harness checkout (never as root):
  /usr/bin/python3 -I -S -B scripts/auto_launch.py <command> ...

  check   --grant G --approval A --campaign-dir D --repo R --commit C
          Grant, approval and candidate boundary checks; reserves nothing.
  run     --grant G --approval A --campaign-dir D --repo R --commit C --iteration I### --arm NAME
          --kind train|eval --seed N --split train|val [--max-s S] [--selected-on val]
          [--slot NAME=VALUE ...] [--runs-root DIR]
          Launch one job. Returns at once; a detached supervisor runs the job in the job sandbox.
          The job runs until it ends by itself, or until the campaign's remaining GPU budget (or the
          lead's optional --max-s for this run) is used up.
  status  --grant G --approval A --campaign-dir D [--runs-root DIR]
          Finalize RUNs a stopped supervisor left open (when no job runs), then print every RUN's
          state and the remaining budget.
  wait    [--gpu-idle]   Block until no harness GPU job runs (and, with --gpu-idle, no other compute
          process uses the GPU).
  exec    --rw DIR --wall-s S [--device PATH ...] -- ARGV...
          Run one command in the job sandbox in the foreground, holding the GPU lock, without a
          campaign (sandbox probes and D-031 verification; wall time at most 900 s).
  draft-grant --approval A --campaign C ... --out FILE
          Write an autonomy/1 DRAFT (approved_by PENDING-HUMAN) for the researcher to review.

Trust model (D-040 DC-A1): the lead is trusted. The checks keep a campaign inside what the
researcher approved against mistakes and drift; the job sandbox separates the job process from
hardware; the records keep every run traceable. Nothing here defends against a malicious lead.

One GPU job at a time on the host: `run` takes the host lock ~/.research-harness/gpu.lock (flock,
non-blocking) and hands it to the supervisor, which passes it on to the job: the lock stays held until
the supervisor and the job have both exited (bwrap runs with --die-with-parent and --as-pid-1, so the
sandbox also ends when either of them ends). Without grant.gpu_shared, `run` also refuses while any compute process is
listed by nvidia-smi; the harness never stops or alters a process it did not start.

The campaign directory is ~/.research-harness/<project>/campaigns/<C> (one ledger, one STOP per campaign).
Budget (campaign ledger <campaign-dir>/budget.jsonl, budget/1 lines, appended under flock): there is
no per-run time cap. Jobs run one at a time, so a run reserves the whole remaining GPU budget (or
--max-s + kill_grace_s if the lead set a shorter limit for this run); the limit L is that reservation in
seconds. SIGTERM goes to the job at L - kill_grace_s and SIGKILL at L - 1 s, so the grace period is
paid from the budget and the sandbox has a second to end inside it (kernel teardown past L cannot be
bounded from user space and is charged as measured). Consume = the measured wall time of
the job (from start to exit, sandbox setup included), rounded up to 0.001 h, never capped. Used = the
consumed time of every finished RUN plus the reservation of every open RUN; a released RUN uses
nothing. (Human-directed Mode charges the larger of reserved and declared time because a person
declares it; here the tool measures it.)

Exit codes: 0 done; 1 refused (a boundary: report and stop); 2 usage or input error;
3 gpu busy (wait and retry); 4 normal end (budget, RUN range, expiry, or the STOP file).
"""
from __future__ import annotations

import os
import sys

if os.geteuid() == 0:  # before importing anything from this directory
    print("refusing to run as root (D-016)", file=sys.stderr)
    sys.exit(2)

import argparse  # noqa: E402
import datetime as _dt  # noqa: E402
import fcntl  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import select  # noqa: E402
import pwd  # noqa: E402
import re  # noqa: E402
import signal  # noqa: E402
import socket  # noqa: E402
import stat  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contract_check as cc  # noqa: E402
import research_launch as rl  # noqa: E402  (resolve: builtin expansion of the approved template)

HEX64 = re.compile(r"[0-9a-f]{64}")
CAMPAIGN = re.compile(r"C[0-9]{3,}")
ITERATION = re.compile(r"I[0-9]{3,}")
ARM = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
GRANT_KEYS = {"schema", "project", "campaign", "approval_sha256", "run_ids", "budget", "kill_grace_s",
              "kinds", "slots", "sandbox", "gpu_shared", "expires", "approved_by", "approved_at"}
BWRAP = "/usr/bin/bwrap"
NVIDIA_SMI = "/usr/bin/nvidia-smi"
EXEC_MAX_WALL_S = 900  # D-031
MIN_RUN_S = 1  # a run must have at least this long before its SIGTERM
JOB_MARKER = "/run/research-harness-job"  # exists only inside a job sandbox's mount namespace
EXEC_GRACE_S = 10
KILL_MARGIN_S = 1.0  # SIGKILL goes out this long before the end of the reservation: time for the sandbox to end
POLL_S = 30
EXPIRY_MARGIN_S = 60  # no job starts this close to the grant's expiry, so a start never crosses it
GPU_DEVICES = ("/dev/dri/", "/dev/nvidia")  # the only device nodes a grant may add (DC-A3: hardware stays out)
MASKED = ("/run", "/tmp", "/var/tmp")  # fresh, empty tmpfs in the sandbox: hides host pathname sockets


class Refused(Exception):
    """A boundary: report and stop."""


class Busy(Exception):
    """The GPU is in use: wait and retry."""


class End(Exception):
    """A normal end of the campaign: budget, RUN range, expiry, or STOP."""


class Config:
    """Locations and host commands. Tests inject their own (trusted_uid = their uid, temporary roots)."""

    def __init__(self, trusted_uid=0, approval_root=cc.APPROVAL_ROOT, gpu_lock=None, nvidia_smi=NVIDIA_SMI,
                 now=None, campaigns_root=None):
        self.trusted_uid = trusted_uid
        self.campaigns_root = Path(campaigns_root) if campaigns_root else None  # None: the lead store's
        self.approval_root = Path(approval_root)
        self.gpu_lock = Path(gpu_lock) if gpu_lock else Path.home() / ".research-harness" / "gpu.lock"
        self.nvidia_smi = nvidia_smi
        self._now = now

    def now(self):
        return self._now or _dt.datetime.now().astimezone()


def stamp(t=None) -> str:
    return (t or _dt.datetime.now().astimezone()).isoformat(timespec="seconds")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def milli_hours(seconds: float) -> int:
    """Seconds -> integer milli-GPU-hours, rounded up (1 mh = 3.6 s)."""
    return max(0, math.ceil(seconds / 3.6))


# ------------------------------------------------------------------ records
def validate_grant(g) -> None:
    cc.keys(g, GRANT_KEYS, "grant")
    if g["schema"] != "autonomy/1" or not isinstance(g["project"], str) or not cc.PROJECT.fullmatch(g["project"]):
        raise Refused("grant: schema/project invalid")
    if not isinstance(g["campaign"], str) or not CAMPAIGN.fullmatch(g["campaign"]):
        raise Refused("grant: campaign must match C[0-9]{3,}")
    if not isinstance(g["approval_sha256"], str) or not HEX64.fullmatch(g["approval_sha256"]):
        raise Refused("grant: approval_sha256 invalid")
    cc.keys(g["run_ids"], {"from", "to"}, "grant run_ids")
    lo, hi = g["run_ids"]["from"], g["run_ids"]["to"]
    if not (cc.is_int(lo) and cc.is_int(hi) and 1 <= lo <= hi):
        raise Refused("grant: run_ids must be integers with 1 <= from <= to")
    cc.keys(g["budget"], {"runs", "gpu_hours"}, "grant budget")
    if not cc.is_int(g["budget"]["runs"]) or g["budget"]["runs"] < 1:
        raise Refused("grant: budget.runs must be an integer >= 1")
    cc.units(g["budget"]["gpu_hours"], "grant budget")
    if not cc.is_int(g["kill_grace_s"]) or not 5 <= g["kill_grace_s"] <= 600:
        raise Refused("grant: kill_grace_s must be an integer in 5..600")
    if not isinstance(g["kinds"], list) or not g["kinds"] or len(set(g["kinds"])) != len(g["kinds"]) \
            or not set(g["kinds"]) <= {"train", "eval"}:
        raise Refused("grant: kinds must be a non-empty subset of train, eval")
    if not isinstance(g["slots"], dict):
        raise Refused("grant: slots must be an object")
    for name, rx in g["slots"].items():
        try:
            re.compile(rx)
        except (re.error, TypeError):
            raise Refused(f"grant: slot {name} regex invalid") from None
    cc.keys(g["sandbox"], {"rw_extra", "devices_extra"}, "grant sandbox")
    for key, prefix in (("rw_extra", "/"), ("devices_extra", "/dev/")):
        paths = g["sandbox"][key]
        if not isinstance(paths, list) or not all(isinstance(p, str) and p.startswith(prefix)
                                                  and os.path.normpath(p) == p for p in paths):
            raise Refused(f"grant: sandbox.{key} must list normalized absolute paths under {prefix}")
    if not all(p.startswith(GPU_DEVICES) for p in g["sandbox"]["devices_extra"]):
        raise Refused("grant: sandbox.devices_extra may list only GPU and render nodes "
                      f"({', '.join(d + '...' for d in GPU_DEVICES)}): no other hardware reaches a job")
    if any(under_masked(p) for p in g["sandbox"]["rw_extra"]):
        raise Refused(f"grant: sandbox.rw_extra may not lie under {', '.join(MASKED)} (masked in the sandbox)")
    if not isinstance(g["gpu_shared"], bool):
        raise Refused("grant: gpu_shared must be true or false")
    if not isinstance(g["approved_by"], str):
        raise Refused("grant: approved_by must be a string")
    cc.parse_time(g["expires"], "grant expires")
    cc.parse_time(g["approved_at"], "grant approved_at")


def read_json_trusted(p: Path, cfg: Config, what: str):
    production = cfg.trusted_uid == 0
    if production:
        p = cc.canonical_abs(p, what)
    data = cc.read_trusted(p, cfg.trusted_uid, cfg.approval_root if production else None, what)
    return data, cc.loads(data.decode("utf-8"))


def used(per: dict, a_sha: str) -> tuple[int, int]:
    """(runs, milli-hours) used: a finished RUN counts its measured time, an open RUN its reservation,
    a released RUN nothing."""
    runs = mh = 0
    for seq in per.values():
        if seq[0]["approval_sha256"] != a_sha or seq[-1]["kind"] == "release":
            continue
        runs += 1
        mh += seq[-1]["units"]
    return runs, mh


def load(ns, cfg: Config, for_launch: bool) -> dict:
    """Grant and approval as the researcher installed them, and the campaign they define."""
    a_path, g_path = Path(os.path.abspath(ns.approval)), Path(os.path.abspath(ns.grant))
    abytes, approval = read_json_trusted(a_path, cfg, "approval")
    cc.validate_approval(approval)
    gbytes, grant = read_json_trusted(g_path, cfg, "grant")
    validate_grant(grant)
    a_sha, g_sha = sha(abytes), sha(gbytes)
    store = a_path.parent
    if g_path.parent != store:
        raise Refused("the grant must be beside its approval in the approval store")
    if cfg.trusted_uid == 0 and store != cfg.approval_root / approval["project"]:
        raise Refused("the approval is not in the protected approval store for its project")
    if grant["project"] != approval["project"]:
        raise Refused("grant and approval name different projects")
    if grant["approval_sha256"] != a_sha:
        raise Refused("the grant is bound to another approval")
    for what, rec in (("approval", approval), ("grant", grant)):
        if rec["approved_by"].strip() in ("", "PENDING-HUMAN"):
            raise Refused(f"{what} not signed off by the human (approved_by)")
    if grant["budget"]["runs"] > approval["budget"]["runs"] or \
            cc.units(grant["budget"]["gpu_hours"], "grant") > cc.units(approval["budget"]["gpu_hours"], "approval"):
        raise Refused("the grant budget exceeds the approval budget")
    unknown = set(grant["slots"]) - set(approval["command"]["slots"])
    if unknown:
        raise Refused(f"the grant narrows slots the approval does not have: {sorted(unknown)}")
    protected = store / cc.LEDGER_NAME
    if os.path.lexists(protected):  # one approval, one mode
        text = cc.read_trusted(protected, cfg.trusted_uid, cfg.approval_root if cfg.trusted_uid == 0 else None,
                               "protected ledger").decode("utf-8")
        if any(seq[0]["approval_sha256"] == a_sha for seq in cc.parse_ledger(text).values()):
            raise Refused("this approval has runs in the Human-directed ledger; an approval serves one mode")
    camp = Path(os.path.abspath(ns.campaign_dir))
    root = cfg.campaigns_root or Path.home() / ".research-harness" / approval["project"] / "campaigns"
    if camp.name != grant["campaign"] or os.path.realpath(camp) != os.path.join(os.path.realpath(root), camp.name):
        raise Refused(f"the campaign directory must be {root / grant['campaign']}: one directory, one ledger "
                      "and one STOP file per campaign")
    expires = min(cc.parse_time(approval["expires"], "approval expires"),
                  cc.parse_time(grant["expires"], "grant expires"))
    if for_launch:
        if (expires - cfg.now()).total_seconds() <= EXPIRY_MARGIN_S:
            raise End(f"the grant or its approval has expired (or expires within {EXPIRY_MARGIN_S} s)")
        if (camp / "STOP").exists():
            raise End("the researcher's STOP file is present")
    return {"approval": approval, "grant": grant, "a_sha": a_sha, "g_sha": g_sha, "camp": camp,
            "project": approval["project"], "expires": expires}


def check_candidate(ctx: dict, repo: Path, commit: str, deps: bool) -> tuple[str, dict, list]:
    """The approved boundary on verified git objects: frozen files, the contract, the editable surface and
    dependency gitlinks versus the approval's base tree."""
    approval = ctx["approval"]
    tree = cc.commit_tree(repo, commit)
    files = cc.tree_files(repo, tree, gitlinks=True)
    base = cc.tree_files(repo, approval["base_tree"], gitlinks=True)
    frozen = {f["path"]: f["sha256"] for f in approval["frozen"]}
    cp = approval["contract_path"]
    for path in list(frozen) + [cp]:
        if path not in files or files[path][0] == cc.GITLINK:
            raise Refused(f"{'contract' if path == cp else 'frozen file'} missing: {path}")
    blobs = cc.read_objects(repo, [files[p][1].hex() for p in list(frozen) + [cp]], "blob")
    for path, digest in frozen.items():
        if sha(blobs[files[path][1].hex()]) != digest:
            raise Refused(f"frozen file changed: {path}")
    if sha(blobs[files[cp][1].hex()]) != approval["contract_sha256"]:
        raise Refused("contract digest mismatch")
    for p in sorted(p for p in set(files) | set(base) if files.get(p) != base.get(p)):
        if cc.GITLINK in (files.get(p, ("",))[0], base.get(p, ("",))[0]):
            raise Refused(f"dependency gitlink added, removed or changed versus the approved base: {p}")
        if not cc.under(p, approval["editable"]):
            raise Refused(f"change outside editable surface: {p}")
        if p in frozen:
            raise Refused(f"frozen file changed: {p}")
    checked = [cc.check_dependency(repo, p, v[1].hex()) for p, v in sorted(files.items())
               if v[0] == cc.GITLINK] if deps else []
    return tree, files, checked


def build_argv(ctx: dict, ns, run_id: str) -> list[str]:
    """The packet argv: the approved template with its slots filled (builtins stay as template elements)."""
    approval, grant = ctx["approval"], ctx["grant"]
    tpl = approval["command"]["argv_template"]
    named = [cc.SLOT.fullmatch(t).group(1) for t in tpl if cc.SLOT.fullmatch(t) and t not in cc.BUILTIN]
    values = {}
    for item in ns.slot or []:
        name, sep, value = item.partition("=")
        if not sep or name in values:
            raise Refused(f"--slot {item!r}: give NAME=VALUE once per slot")
        values[name] = value
    for name, value in (("run_id", run_id), ("seed", str(ns.seed)), ("split", ns.split)):
        if name in named:
            if name in values and values[name] != value:
                raise Refused(f"--slot {name} is set by the tool and must not differ ({value})")
            values[name] = value
    if set(values) - set(named):
        raise Refused(f"slots not in the approved template: {sorted(set(values) - set(named))}")
    if set(named) - set(values):
        raise Refused(f"slots without a value: {sorted(set(named) - set(values))}")
    for name, rx in grant["slots"].items():
        if name in values and not re.fullmatch(rx, values[name], flags=re.ASCII):
            raise Refused(f"slot {name} value {values[name]!r} is outside the grant ({rx})")
    out = []
    for t in tpl:
        m = cc.SLOT.fullmatch(t)
        out.append(values[m.group(1)] if m and t not in cc.BUILTIN else t)
    return out


# ------------------------------------------------------------------ files and locks
def write_new(path: Path, data: bytes, mode=0o444) -> None:
    """Create-only and complete: written and synced under a temporary name, then linked to path, so path
    either does not exist or holds all of data (an interrupted write never leaves a partial record)."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{os.urandom(4).hex()}")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)  # FileExistsError if path exists: create-only
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def jbytes(obj) -> bytes:
    return (json.dumps(obj, indent=2) + "\n").encode()


class Appender:
    """An append-only JSONL file held under an exclusive flock: read, decide, append, fsync."""

    def __init__(self, path: Path):
        self.fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o644)
        fcntl.flock(self.fd, fcntl.LOCK_EX)

    def text(self) -> str:
        os.lseek(self.fd, 0, os.SEEK_SET)
        chunks = []
        while True:
            b = os.read(self.fd, 1 << 20)
            if not b:
                break
            chunks.append(b)
        t = b"".join(chunks).decode("utf-8")
        if t and not t.endswith("\n"):
            raise Refused("a campaign record file does not end with a newline (interrupted append?)")
        return t

    def append(self, line: str) -> None:
        os.write(self.fd, (line + "\n").encode())
        os.fsync(self.fd)

    def close(self):
        os.close(self.fd)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def ledger_line(kind, run_id, a_sha, r_sha, units_) -> str:
    return json.dumps({"schema": "budget/1", "kind": kind, "run_id": run_id, "approval_sha256": a_sha,
                       "run_sha256": r_sha, "runs": 1, "gpu_hours": cc.hours_out(units_), "at": stamp()},
                      separators=(",", ":"))


def live_jobs() -> list[str]:
    """Pids of this user's processes that belong to a harness job: those whose mount namespace holds
    JOB_MARKER, which only the job sandbox creates (under the masked /run, which the host's /run never
    holds). A child inherits the mount namespace whatever environment or descriptors it keeps, so this
    finds a job whose supervisor is gone or that closed its lock fd, in any campaign or exec. Every
    thread is checked, since a thread may outlive its group leader."""
    found, me = [], os.getuid()
    for entry in os.listdir("/proc"):
        if not entry.isdigit() or int(entry) == os.getpid():
            continue
        try:
            if os.stat(f"/proc/{entry}").st_uid != me:
                continue
            tasks = os.listdir(f"/proc/{entry}/task")  # a thread can outlive its group leader
        except OSError:
            continue
        if any(os.path.isdir(f"/proc/{entry}/task/{tid}/root{JOB_MARKER}") for tid in tasks):
            found.append(entry)
    return found


def gpu_lock(cfg: Config, block=False):
    """The host GPU lock (an fd holding an exclusive flock), or Busy. The lock is free only when no supervisor
    holds it and no process of an earlier harness job is still alive (a job that closed its inherited lock
    fd, or whose supervisor died); with block, wait for both."""
    cfg.gpu_lock.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(cfg.gpu_lock, os.O_RDONLY | os.O_CREAT | os.O_NOFOLLOW, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if block else fcntl.LOCK_NB))
    except BlockingIOError:
        os.close(fd)
        raise Busy("gpu busy: a harness GPU job is running") from None
    while (left := live_jobs()):
        if not block:
            os.close(fd)
            raise Busy(f"gpu busy: an earlier harness job is still ending ({', '.join(left[:3])})")
        time.sleep(1)
    return fd


def foreign_gpu_processes(cfg: Config) -> list[str]:
    """Compute processes nvidia-smi lists. None of them is ours: we hold the lock, so no harness job runs."""
    if not os.path.exists(cfg.nvidia_smi):
        if any(Path("/dev").glob("nvidia[0-9]*")):
            raise Refused(f"{cfg.nvidia_smi} is missing on a GPU host: cannot verify that no other process uses the GPU")
        return []
    r = subprocess.run([cfg.nvidia_smi, "--query-compute-apps=pid,process_name", "--format=csv,noheader"],
                       capture_output=True, text=True, timeout=60, check=False)
    if r.returncode != 0:
        raise Refused(f"cannot query the GPU with nvidia-smi (exit {r.returncode})")
    return [line.strip() for line in r.stdout.splitlines() if line.strip()]


# ------------------------------------------------------------------ the job sandbox
def sandbox_argv(job_dir: str, rw_extra, devices_extra, env: dict, info_fd: int, argv: list[str]) -> list[str]:
    """The fixed job sandbox (DC-A3): new network namespace (loopback only) and other namespaces, read-only
    root, a minimal /dev plus the GPU device nodes and grant-listed extras, a writable job directory and
    grant-listed paths, a cleared environment. /run, /tmp and /var/tmp are fresh (empty but for the job marker), so host services
    listening on pathname sockets there (session buses, middleware daemons) are out of reach; abstract
    sockets are already behind the network namespace. Options come from here and the grant, never from
    the lead."""
    a = [BWRAP, "--unshare-all", "--die-with-parent", "--as-pid-1",
         "--ro-bind", "/", "/", "--proc", "/proc", "--dev", "/dev"]
    for m in MASKED:
        a += ["--tmpfs", m]
    a += ["--dir", JOB_MARKER]  # every process of the job shares this mount namespace, whatever its env or fds
    for d in sorted(str(p) for p in Path("/dev").glob("nvidia*")):
        if os.path.exists(d):
            a += ["--dev-bind", d, d]
    for d, real in devices_extra:  # (path, resolved node) pairs from gpu_devices(): the node is what is bound
        a += ["--dev-bind", real, d]
    for p in [job_dir, *rw_extra]:
        a += ["--bind", p, p]
    a += ["--clearenv"]
    for k, v in sorted(env.items()):
        a += ["--setenv", k, v]
    return a + ["--chdir", job_dir, "--info-fd", str(info_fd), "--", *argv]


def gpu_majors() -> set:
    """Character-device major numbers the kernel registers for DRM and NVIDIA drivers (/proc/devices)."""
    majors, section = set(), None
    with open("/proc/devices") as f:
        for line in f:
            if line.strip().endswith("devices:"):
                section = line.split()[0]
                continue
            parts = line.split()
            if section == "Character" and len(parts) == 2 and (parts[1] == "drm" or parts[1].startswith("nvidia")):
                majors.add(int(parts[0]))
    return majors


def gpu_devices(paths, prefixes=GPU_DEVICES, majors=None) -> list:
    """(path, resolved node) for each existing grant device: it must resolve, through any links, to a character
    device under a GPU prefix whose major number belongs to a DRM or NVIDIA driver. Missing paths are skipped
    (the job sees no such device)."""
    majors = gpu_majors() if majors is None else majors
    out = []
    for d in paths:
        if not os.path.lexists(d):
            continue
        real = os.path.realpath(d)
        try:
            st = os.stat(real)
            gpu = stat.S_ISCHR(st.st_mode) and os.major(st.st_rdev) in majors
        except OSError:
            gpu = False
        if not real.startswith(prefixes) or not gpu:
            raise Refused(f"device {d} resolves to {real}, not a DRM or NVIDIA character device")
        out.append((d, real))
    return out


def under_masked(path: str) -> bool:
    """True if the path, as spelled or as resolved through links, lies under a tree masked in the sandbox."""
    return any(p == m or p.startswith(m + "/") for p in (path, os.path.realpath(path)) for m in MASKED)


def pid_namespace(pid: int):
    try:
        return os.stat(f"/proc/{pid}/ns/pid").st_ino
    except OSError:
        return None


def signal_group(pgid: int, sig) -> None:
    try:
        os.killpg(pgid, sig)
    except ProcessLookupError:
        pass


def run_sandboxed(argv, env, job_dir, rw_extra, devices_extra, wall_s, grace_s, log_path, lock_fd=None,
                  not_after=None) -> dict:
    """Run argv in the sandbox under the wall-time limit, on absolute deadlines from the start: SIGTERM to the
    job at wall_s, SIGKILL at wall_s + grace_s - KILL_MARGIN_S (sandbox setup counts). Signals go through a
    pidfd of the job, opened and then checked to be in the pid namespace bwrap reported, so they never
    reach a recycled pid. The job is the namespace's first process; the kernel ends every other process of
    the namespace before the first one exits, so waiting for it on the pidfd means the whole sandbox has
    ended before the time is measured. The GPU lock (lock_fd) is also inherited by the job. Returns the finish fields (state exited | timeout |
    sandbox-failed, exit code, measured wall time, unrounded). devices_extra holds gpu_devices() pairs. If
    not_after (the grant's expiry) has passed at the last moment before the sandbox is created, nothing starts:
    sandbox-failed with no wall time."""
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)  # an inherited SIG_IGN would let the kernel reap bwrap early
    r, w = os.pipe()
    started = stamp()
    t0 = time.monotonic()
    term_at, kill_at = t0 + wall_s, t0 + max(wall_s, wall_s + grace_s - KILL_MARGIN_S)
    keep = (w,) if lock_fd is None else (w, lock_fd)
    argv_sb = sandbox_argv(job_dir, rw_extra, devices_extra, env, w, argv)
    with open(log_path, "ab") as log:
        # everything is prepared: the expiry check is the last step before the spawn itself (the fork and exec
        # of bwrap, the gap any check before an exec leaves)
        if not_after is not None and _dt.datetime.now().astimezone() >= not_after:
            os.close(r)
            os.close(w)
            return {"state": "sandbox-failed", "exit_code": None, "wall_s": 0.0, "started_at": started,
                    "ended_at": stamp()}
        p = subprocess.Popen(argv_sb, stdin=subprocess.DEVNULL,
                             stdout=log, stderr=log, pass_fds=keep, start_new_session=True)
    os.close(w)
    bw = os.pidfd_open(p.pid)  # bwrap's exit is observed here without reaping it: until p.wait() reaps it, its
    # pid (and so its process group id) cannot be reused, so every group signal below reaches only this sandbox
    info = b""
    while not info.rstrip().endswith(b"}"):  # the child's pid, once the sandbox is set up; EOF: setup failed
        ready, _, _ = select.select([r], [], [], max(0.0, term_at - time.monotonic()))
        chunk = os.read(r, 4096) if ready else b""
        if not chunk:
            break
        info += chunk
    os.close(r)
    pidfd = None
    try:
        meta = json.loads(info)
        child, ns_inode = meta["child-pid"], meta["pid-namespace"]
        pidfd = os.pidfd_open(child)
        if pid_namespace(child) != ns_inode:  # exited and recycled before the open: not our job
            os.close(pidfd)
            pidfd = None
    except (ValueError, KeyError, TypeError, ProcessLookupError):
        pass
    timed_out = False
    try:
        for sig, at in ((None, term_at), (signal.SIGTERM, kill_at), (signal.SIGKILL, None)):
            if sig is not None:
                timed_out = True
                if pidfd is not None:
                    try:
                        signal.pidfd_send_signal(pidfd, sig)
                    except ProcessLookupError:
                        pass
                if pidfd is None or sig == signal.SIGKILL:
                    signal_group(p.pid, sig)  # bwrap and its setup child (bwrap leads its own process group)
            ready, _, _ = select.select([bw], [], [], None if at is None else max(0.0, at - time.monotonic()))
            if ready:
                break
        if pidfd is None:  # no job pidfd (the sandbox never reported, or bwrap ended first): leave no setup child
            signal_group(p.pid, signal.SIGKILL)  # bwrap is not reaped yet, so the group id is still its own
        code = p.wait()
        if pidfd is not None:  # bwrap may have been killed first: wait for the namespace's first process itself
            select.select([pidfd], [], [])
    finally:
        if pidfd is not None:
            os.close(pidfd)
        os.close(bw)
    wall = time.monotonic() - t0
    state = "sandbox-failed" if not info else "timeout" if timed_out else "exited"
    return {"state": state, "exit_code": code, "wall_s": wall, "started_at": started, "ended_at": stamp()}


def job_env(approval: dict, run_id: str, job_dir: str, src: str, deps: list) -> dict:
    user = pwd.getpwuid(os.getuid())
    env = {"PATH": "/usr/bin:/bin", "HOME": user.pw_dir, "USER": user.pw_name, "LANG": "C.UTF-8",
           "TMPDIR": "/tmp", "XDG_CACHE_HOME": os.path.join(job_dir, ".cache")}
    env.update(approval["command"]["env"])
    env.update({"RESEARCH_RUN_ID": run_id, "RESEARCH_RUN_DIR": job_dir, "RESEARCH_SNAPSHOT": src,
                "RESEARCH_DEPENDENCIES": json.dumps(deps, separators=(",", ":"))})
    return env


def make_read_only(root: Path) -> None:
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        for name in filenames:
            p = os.path.join(dirpath, name)
            os.chmod(p, 0o555 if os.stat(p).st_mode & 0o100 else 0o444)
        os.chmod(dirpath, 0o555)


# ------------------------------------------------------------------ finalization and status
def interrupted_units(started, finalized, reserved: int) -> int:
    """Charge of an interrupted run: from its start to its finalization, at most the reservation (the full
    reservation if either time is missing)."""
    try:
        elapsed = (cc.parse_time(finalized, "finalized_at") - cc.parse_time(started, "started_at")).total_seconds()
    except (ValueError, TypeError, cc.Reject):
        return reserved
    # both times are stamped to whole seconds: one second more never charges less than the true elapsed time
    return min(reserved, milli_hours(max(0.0, elapsed) + 1))


def finalize_open(ctx: dict, runs_dir: Path) -> list[str]:
    """With the GPU lock held (so no supervisor is alive), finish what a stopped run left open:
    launched without finish.json -> interrupted, consumed from the job's start until now (the job ended with
    its supervisor, at the latest now), at most the reservation; finish.json without its
    consume -> consume the measured time; reserved without launch.json -> release (never started)."""
    done = []
    with Appender(ctx["camp"] / "budget.jsonl") as led:
        per = cc.parse_ledger(led.text())
        for rid, seq in sorted(per.items()):
            if len(seq) != 1:
                continue
            res = seq[0]
            rdir = runs_dir / rid
            fin_p, launch_p = rdir / "finish.json", rdir / "launch.json"
            if fin_p.exists():
                fin = cc.loads(cc.read_plain(fin_p, "finish.json").decode("utf-8"))
                if not isinstance(fin, dict) or fin.get("run_id") != rid or fin.get("run_sha256") != res["run_sha256"]:
                    raise Refused(f"{rid}: finish.json is not bound to its reservation")
                wall = fin.get("wall_s")
                if wall is not None:
                    units_ = milli_hours(float(wall))
                else:  # interrupted: from its start to the recorded finalization, at most the reservation
                    units_ = interrupted_units(fin.get("started_at"), fin.get("finalized_at"), res["units"])
                led.append(ledger_line("consume", rid, res["approval_sha256"], res["run_sha256"], units_))
                done.append(f"{rid}: consume recorded from finish.json")
            elif launch_p.exists():
                started = cc.loads(cc.read_plain(launch_p, "launch.json").decode("utf-8")).get("started_at")
                finalized = stamp()
                units_ = interrupted_units(started, finalized, res["units"])
                write_new(fin_p, jbytes({"schema": "finish/1", "run_id": rid, "run_sha256": res["run_sha256"],
                                         "state": "interrupted", "exit_code": None, "wall_s": None,
                                         "started_at": started, "ended_at": None, "finalized_at": finalized}))
                led.append(ledger_line("consume", rid, res["approval_sha256"], res["run_sha256"], units_))
                done.append(f"{rid}: interrupted (supervisor gone); consumed from its start until now")
            else:
                led.append(ledger_line("release", rid, res["approval_sha256"], res["run_sha256"], res["units"]))
                done.append(f"{rid}: never started; released")
    return done


def status_report(ctx: dict, runs_dir: Path, live: bool) -> dict:
    led = ctx["camp"] / "budget.jsonl"
    text = cc.read_plain(led, "campaign ledger").decode("utf-8") if led.exists() else ""
    per = cc.parse_ledger(text)
    runs = []
    for rid, seq in sorted(per.items()):
        rdir = runs_dir / rid
        fin = None
        if (rdir / "finish.json").exists():
            fin = json.loads(cc.read_plain(rdir / "finish.json", "finish.json").decode("utf-8"))
        if seq[-1]["kind"] == "release":
            state = "released"
        elif fin is not None:
            state = "interrupted" if fin["state"] == "interrupted" else "finished"
        elif live and (rdir / "launch.json").exists():
            state = "live"
        else:
            state = "open"
        runs.append({"run_id": rid, "state": state, "finish": fin and {k: fin.get(k) for k in
                                                                       ("state", "exit_code", "wall_s")},
                     "reserved_gpu_hours": cc.hours_out(seq[0]["units"]),
                     "consumed_gpu_hours": cc.hours_out(seq[1]["units"]) if len(seq) == 2 and
                     seq[1]["kind"] == "consume" else None})
    u_runs, u_mh = used(per, ctx["a_sha"])
    cap_runs, cap_mh = ctx["grant"]["budget"]["runs"], cc.units(ctx["grant"]["budget"]["gpu_hours"], "grant")
    return {"campaign": ctx["grant"]["campaign"], "runs": runs, "gpu_job_running": live,
            "budget": {"runs_used": u_runs, "runs_cap": cap_runs, "gpu_hours_used": cc.hours_out(u_mh),
                       "gpu_hours_cap": cc.hours_out(cap_mh), "gpu_hours_left": cc.hours_out(max(0, cap_mh - u_mh))},
            "stop_file": (ctx["camp"] / "STOP").exists(),
            "expires": min(ctx["approval"]["expires"], ctx["grant"]["expires"],
                           key=lambda s: cc.parse_time(s, "expires"))}


# ------------------------------------------------------------------ commands
DEFAULT_RUNS_ROOT = "~/research-runs"


def runs_dir_of(ns, ctx: dict) -> Path:
    """The campaign's run directory root. The first run pins it in <campaign>/runs_root; later calls use the
    pinned root, and a different --runs-root is refused (so recovery never looks in the wrong place)."""
    pin = ctx["camp"] / "runs_root"
    given = Path(os.path.abspath(os.path.expanduser(ns.runs_root))) if ns.runs_root else None
    if pin.exists():
        text = cc.read_plain(pin, "runs_root").decode("utf-8")
        if text.startswith("{"):
            rec = cc.loads(text)
            if not isinstance(rec, dict) or not isinstance(rec.get("runs_root"), str):
                raise Refused(f"{pin} is malformed")
            root = Path(rec["runs_root"])
        else:  # the earlier plain form: the path and one newline
            root = Path(text[:-1] if text.endswith("\n") else text)
        if given is not None and given != root:
            raise Refused(f"this campaign's runs root is {root}; --runs-root {given} differs")
    else:
        root = given or Path(os.path.abspath(os.path.expanduser(DEFAULT_RUNS_ROOT)))
        if under_masked(str(root)):
            raise Refused(f"the runs root may not lie under {', '.join(MASKED)} (masked in the job sandbox)")
        ctx["camp"].mkdir(parents=True, exist_ok=True)
        write_new(pin, jbytes({"runs_root": str(root)}), mode=0o644)
    d = root / ctx["project"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def cmd_check(ns, cfg: Config) -> dict:
    ctx = load(ns, cfg, for_launch=True)
    tree, _, deps = check_candidate(ctx, Path(os.path.abspath(ns.repo)), ns.commit, deps=True)
    return {"ok": True, "commit": ns.commit, "tree": tree, "dependencies": deps, "grant_sha256": ctx["g_sha"]}


def next_run_id(ctx: dict, per: dict, runs_dir: Path) -> str:
    g = ctx["grant"]["run_ids"]
    for n in range(g["from"], g["to"] + 1):
        rid = f"R{n:03d}"
        if rid not in per and not os.path.lexists(runs_dir / rid) and \
                not os.path.lexists(ctx["camp"] / "runs" / f"{rid}.json"):
            return rid
    raise End("the grant's RUN range is used up")


def cmd_run(ns, cfg: Config) -> dict:
    if not ITERATION.fullmatch(ns.iteration) or not ARM.fullmatch(ns.arm):
        raise Refused("--iteration must match I[0-9]{3,} and --arm a simple name")
    if ns.split == "test":
        raise Refused("autonomous campaigns never use the held-out test split (Human-directed only)")
    lock = gpu_lock(cfg)  # handed to the supervisor on success
    try:
        return launch(ns, cfg, lock)
    finally:
        os.close(lock)  # the supervisor keeps its own copy of the locked open file


def launch(ns, cfg: Config, lock: int) -> dict:
    ctx = load(ns, cfg, for_launch=True)
    approval, grant = ctx["approval"], ctx["grant"]
    if not ctx["grant"]["gpu_shared"]:
        others = foreign_gpu_processes(cfg)
        if others:
            raise Busy(f"gpu busy: other compute processes use the GPU ({len(others)}); "
                       "the harness never stops them")
    camp = ctx["camp"]
    for d in (camp, camp / "runs"):
        d.mkdir(exist_ok=True)
    runs_dir = runs_dir_of(ns, ctx)
    finalized = finalize_open(ctx, runs_dir)
    if ns.kind not in grant["kinds"]:
        raise Refused(f"kind {ns.kind} is not allowed by the grant")
    if ns.seed not in approval["seeds"][ns.kind]:
        raise Refused(f"seed {ns.seed} is not in the approved {ns.kind} seed list")
    if ns.max_s is not None and not (math.isfinite(ns.max_s) and ns.max_s >= 1):
        raise Refused("--max-s must be a finite number of seconds >= 1")
    grace = grant["kill_grace_s"]
    repo = Path(os.path.abspath(ns.repo))
    tree, files, deps = check_candidate(ctx, repo, ns.commit, deps=True)
    gpu_devices(grant["sandbox"]["devices_extra"])
    with Appender(camp / "budget.jsonl") as led:
        per = cc.parse_ledger(led.text())
        u_runs, u_mh = used(per, ctx["a_sha"])
        cap_mh = cc.units(grant["budget"]["gpu_hours"], "grant")
        left = max(0, cap_mh - u_mh)  # integer milli-GPU-hours: the whole remaining budget
        res_units, limit_s = left, left * 3.6
        if ns.max_s is not None and ns.max_s + grace < limit_s:
            res_units, limit_s = min(left, milli_hours(ns.max_s + grace)), ns.max_s + grace
        if u_runs + 1 > grant["budget"]["runs"] or limit_s - grace < MIN_RUN_S:
            raise End(f"budget exhausted: {u_runs}/{grant['budget']['runs']} runs, "
                      f"{cc.hours_out(u_mh)}/{cc.hours_out(cap_mh)} GPU-h used; a run needs at least "
                      f"{MIN_RUN_S} s plus the {grace} s kill grace")
        rid = next_run_id(ctx, per, runs_dir)
        packet = {"schema": "run/1", "run_id": rid, "task_id": ns.iteration, "project": ctx["project"],
                  "kind": ns.kind, "approval_sha256": ctx["a_sha"], "snapshot_commit": ns.commit,
                  "snapshot_tree": tree, "argv": build_argv(ctx, ns, rid), "env": dict(approval["command"]["env"]),
                  "environment": dict(approval["environment"]), "seeds": [ns.seed],
                  "reservation": {"runs": 1, "gpu_hours": cc.hours_out(res_units)}, "launch": None, "outcome": None}
        cc.check_argv(approval, packet)
        rdir = runs_dir / rid
        os.mkdir(rdir, 0o755)  # the claim: one RUN, one directory
        src, job = rdir / "src", rdir / "job"
        cc.export_commit(repo, ns.commit, src)
        if cc.snapshot_files(src, None) != {p: v for p, v in files.items() if v[0] != cc.GITLINK}:
            raise Refused("the export does not re-hash to the candidate tree")
        make_read_only(src)
        os.mkdir(job, 0o755)
        if (camp / "STOP").exists():  # checked again after the export, right before anything is reserved
            raise End("the researcher's STOP file is present")
        pbytes = jbytes(packet)
        r_sha = sha(pbytes)
        write_new(camp / "runs" / f"{rid}.json", pbytes)
        with Appender(camp / "ledger.jsonl") as plan:
            plan.text()
            plan.append(json.dumps({"schema": "plan/1", "run_id": rid, "arm": ns.arm, "kind": ns.kind,
                                    "seed": ns.seed, "split": ns.split, "selected_on": ns.selected_on,
                                    "run_sha256": r_sha}, separators=(",", ":")))
        led.append(ledger_line("reserve", rid, ctx["a_sha"], r_sha, res_units))
    argv = rl.resolve(packet["argv"], approval["command"]["argv_template"], str(src), str(job))
    if not argv[0].startswith("/"):
        raise Refused("resolved argv[0] must be absolute")
    spec = {"run_id": rid, "task_id": ns.iteration, "run_sha256": r_sha, "approval_sha256": ctx["a_sha"],
            "grant_sha256": ctx["g_sha"], "snapshot_commit": ns.commit, "snapshot_tree": tree, "dependencies": deps,
            "argv": argv, "env": job_env(approval, rid, str(job), str(src), deps), "job_dir": str(job),
            "rw_extra": grant["sandbox"]["rw_extra"], "devices_extra": grant["sandbox"]["devices_extra"],
            "term_after_s": limit_s - grace, "kill_grace_s": grace, "max_s": ns.max_s, "reservation_units": res_units,
            "ledger": str(camp / "budget.jsonl"), "expires": ctx["expires"].isoformat()}
    write_new(rdir / "supervisor.json", jbytes(spec))
    with open(rdir / "supervisor.log", "ab") as log:
        sup = subprocess.Popen([sys.executable, "-I", "-S", "-B", os.path.abspath(__file__), "_supervise",
                                str(rdir), "--lock-fd", str(lock)], stdin=subprocess.DEVNULL, stdout=log,
                               stderr=log, pass_fds=(lock,), start_new_session=True, cwd=str(rdir))
    return {"run_id": rid, "run_dir": str(rdir), "supervisor_pid": sup.pid, "run_sha256": r_sha,
            "reserved_gpu_hours": cc.hours_out(res_units), "sigterm_after_s": round(limit_s - grace, 3),
            "finalized": finalized}


def supervise(rdir: Path, lock_fd: int) -> int:
    """The detached supervisor: holds the GPU lock (lock_fd) until its job has exited."""
    spec = json.loads((rdir / "supervisor.json").read_text())
    expires = _dt.datetime.fromisoformat(spec["expires"])
    expired = (expires - _dt.datetime.now().astimezone()).total_seconds() <= EXPIRY_MARGIN_S
    try:
        devices = gpu_devices(spec["devices_extra"])  # checked again before anything says the job started
    except Refused as e:
        print(f"not started: {e}", file=sys.stderr)
        devices = None
    if expired or devices is None or (Path(spec["ledger"]).parent / "STOP").exists():  # last moment before start
        with Appender(Path(spec["ledger"])) as led:
            per = cc.parse_ledger(led.text())
            if len(per.get(spec["run_id"], [])) == 1:
                led.append(ledger_line("release", spec["run_id"], spec["approval_sha256"], spec["run_sha256"],
                                       spec["reservation_units"]))
        os.close(lock_fd)
        return 0
    write_new(rdir / "launch.json", jbytes({
        "schema": "launch/1", "state": "exec", "mode": "auto", "run_id": spec["run_id"], "task_id": spec["task_id"],
        "run_sha256": spec["run_sha256"], "approval_sha256": spec["approval_sha256"],
        "grant_sha256": spec["grant_sha256"], "snapshot_commit": spec["snapshot_commit"],
        "snapshot_tree": spec["snapshot_tree"], "dependencies": spec["dependencies"], "argv": spec["argv"],
        "env_names": sorted(spec["env"]), "pid": os.getpid(), "host": socket.gethostname(), "started_at": stamp()}),
        mode=0o644)
    fin = run_sandboxed(spec["argv"], spec["env"], spec["job_dir"], spec["rw_extra"], devices,
                        spec["term_after_s"], spec["kill_grace_s"], rdir / "output.log", lock_fd=lock_fd,
                        not_after=expires)
    write_new(rdir / "finish.json", jbytes({"schema": "finish/1", "run_id": spec["run_id"],
                                            "run_sha256": spec["run_sha256"], **fin}))
    with Appender(Path(spec["ledger"])) as led:
        per = cc.parse_ledger(led.text())
        seq = per.get(spec["run_id"], [])
        if len(seq) == 1:
            led.append(ledger_line("consume", spec["run_id"], spec["approval_sha256"], spec["run_sha256"],
                                   milli_hours(fin["wall_s"])))  # measured, never capped
    os.close(lock_fd)
    return 0


def cmd_status(ns, cfg: Config) -> dict:
    ctx = load(ns, cfg, for_launch=False)
    runs_dir = runs_dir_of(ns, ctx)
    finalized = []
    try:
        lock = gpu_lock(cfg)
    except Busy:
        live = True
    else:
        live = False
        try:
            if (ctx["camp"] / "budget.jsonl").exists():
                finalized = finalize_open(ctx, runs_dir)
        except Busy:
            live = True  # a job whose supervisor is gone is still ending
        finally:
            os.close(lock)
    return dict(status_report(ctx, runs_dir, live), finalized=finalized)


def cmd_wait(ns, cfg: Config) -> dict:
    t0 = time.monotonic()
    os.close(gpu_lock(cfg, block=True))
    while ns.gpu_idle and foreign_gpu_processes(cfg):
        time.sleep(POLL_S)
    return {"gpu_free": True, "waited_s": round(time.monotonic() - t0, 1)}


def cmd_exec(ns, cfg: Config) -> dict:
    if not 1 <= ns.wall_s <= EXEC_MAX_WALL_S:
        raise Refused(f"--wall-s must be 1..{EXEC_MAX_WALL_S} (D-031)")
    argv = ns.argv[1:] if ns.argv[:1] == ["--"] else ns.argv
    if not argv or not argv[0].startswith("/"):
        raise Refused("give an absolute command after --")
    rw = Path(os.path.abspath(ns.rw))
    rw.mkdir(parents=True, exist_ok=False)  # a unique output directory per run (D-031)
    lock = gpu_lock(cfg)
    try:
        others = foreign_gpu_processes(cfg)
        if others and not ns.gpu_shared:
            raise Busy(f"gpu busy: other compute processes use the GPU ({len(others)})")
        env = job_env({"command": {"env": dict(kv.split("=", 1) for kv in ns.env or [])}}, "exec", str(rw), "", [])
        fin = run_sandboxed(argv, env, str(rw), [], gpu_devices(ns.device or []), ns.wall_s, EXEC_GRACE_S, rw / "output.log",
                            lock_fd=lock)
    finally:
        os.close(lock)
    return dict(fin, output=str(rw / "output.log"))


def cmd_draft_grant(ns, cfg: Config) -> dict:
    abytes = cc.read_plain(Path(os.path.abspath(ns.approval)), "approval")
    approval = cc.loads(abytes.decode("utf-8"))
    cc.validate_approval(approval)
    slots = {}
    for item in ns.slot or []:
        name, sep, rx = item.partition("=")
        if not sep:
            raise Refused(f"--slot {item!r}: give NAME=REGEX")
        slots[name] = rx
    grant = {"schema": "autonomy/1", "project": approval["project"], "campaign": ns.campaign,
             "approval_sha256": sha(abytes), "run_ids": {"from": ns.run_from, "to": ns.run_to},
             "budget": {"runs": ns.runs, "gpu_hours": float(ns.gpu_hours) if "." in ns.gpu_hours else int(ns.gpu_hours)},
             "kill_grace_s": ns.kill_grace_s, "kinds": ns.kinds, "slots": slots,
             "sandbox": {"rw_extra": ns.rw_extra or [], "devices_extra": ns.device_extra or []},
             "gpu_shared": ns.gpu_shared, "expires": ns.expires, "approved_by": "PENDING-HUMAN",
             "approved_at": stamp()}
    validate_grant(cc.loads(json.dumps(grant)))
    data = jbytes(grant)
    write_new(Path(ns.out), data, mode=0o644)
    return {"draft": os.path.abspath(ns.out), "sha256": sha(data),
            "next": "the researcher reviews it, sets approved_by, and installs it beside the approval "
                    "(docs/PROTECTED_OPS.md section 2b)"}


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def campaign(p):
        for k in ("--grant", "--approval", "--campaign-dir"):
            p.add_argument(k, required=True)
        p.add_argument("--runs-root", help=f"default {DEFAULT_RUNS_ROOT}; pinned by the campaign's first run")

    c = sub.add_parser("check")
    campaign(c)
    c.add_argument("--repo", required=True)
    c.add_argument("--commit", required=True, type=cc.commit_arg)
    r = sub.add_parser("run")
    campaign(r)
    r.add_argument("--repo", required=True)
    r.add_argument("--commit", required=True, type=cc.commit_arg)
    r.add_argument("--iteration", required=True)
    r.add_argument("--arm", required=True)
    r.add_argument("--kind", required=True, choices=["train", "eval"])
    r.add_argument("--seed", required=True, type=int)
    r.add_argument("--split", required=True, choices=["train", "val", "test"])
    r.add_argument("--selected-on", choices=["val"], default=None)
    r.add_argument("--max-s", type=float, default=None,
                   help="optional limit for this run (e.g. a feasibility study); default: the remaining budget")
    r.add_argument("--slot", action="append", metavar="NAME=VALUE")
    s = sub.add_parser("status")
    campaign(s)
    w = sub.add_parser("wait")
    w.add_argument("--gpu-idle", action="store_true")
    e = sub.add_parser("exec")
    e.add_argument("--rw", required=True)
    e.add_argument("--wall-s", required=True, type=int)
    e.add_argument("--device", action="append")
    e.add_argument("--env", action="append", metavar="NAME=VALUE")
    e.add_argument("--gpu-shared", action="store_true")
    e.add_argument("argv", nargs=argparse.REMAINDER)
    d = sub.add_parser("draft-grant")
    d.add_argument("--approval", required=True)
    d.add_argument("--campaign", required=True)
    d.add_argument("--run-from", required=True, type=int)
    d.add_argument("--run-to", required=True, type=int)
    d.add_argument("--runs", required=True, type=int)
    d.add_argument("--gpu-hours", required=True)
    d.add_argument("--kill-grace-s", type=int, default=30)
    d.add_argument("--kinds", nargs="+", default=["train", "eval"])
    d.add_argument("--slot", action="append", metavar="NAME=REGEX")
    d.add_argument("--rw-extra", action="append")
    d.add_argument("--device-extra", action="append")
    d.add_argument("--gpu-shared", action="store_true")
    d.add_argument("--expires", required=True)
    d.add_argument("--out", required=True)
    sp = sub.add_parser("_supervise")
    sp.add_argument("run_dir")
    sp.add_argument("--lock-fd", required=True, type=int)
    return ap


COMMANDS = {"check": cmd_check, "run": cmd_run, "status": cmd_status, "wait": cmd_wait, "exec": cmd_exec,
            "draft-grant": cmd_draft_grant}


def main(argv=None, cfg: Config | None = None) -> int:
    ns = parser().parse_args(argv)
    if ns.cmd == "_supervise":
        return supervise(Path(ns.run_dir), ns.lock_fd)
    cfg = cfg or Config()
    try:
        out = COMMANDS[ns.cmd](ns, cfg)
    except Busy as e:
        print(json.dumps({"busy": str(e)}), file=sys.stderr)
        return 3
    except End as e:
        print(json.dumps({"end": str(e)}), file=sys.stderr)
        return 4
    except (Refused, cc.Reject) as e:
        print(json.dumps({"refused": str(e)}), file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError, ValueError, ArithmeticError) as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
