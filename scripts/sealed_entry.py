#!/usr/bin/python3 -ISB
"""sealed-entry: run a research script from the sealed snapshot with checked import origins (D-027).

Used as the approved command of a protected run, under the project's own interpreter, after
research_launch (which sets RESEARCH_SNAPSHOT and RESEARCH_RUN_DIR):

  <env python> -I /usr/local/lib/research-harness/sealed_entry.py \\
      --src src --dep /abs/AISL-RL/src --allow /abs/IsaacLab \\
      --check isaaclab --check tasks --check lib -- src/tasks/<stage>/scripts/train.py <args...>

Policy (all of it comes from the human-approved argv; nothing is read from the repo):
  --src REL     snapshot-relative import root. Its top-level names must load from the snapshot.
  --dep DIR     approved external import root (a user-managed dependency, e.g. a submodule
                checkout checked by contract_check at its gitlink). Its top-level names must
                load from DIR.
  --allow DIR   other approved dependency location (e.g. an editable Isaac Lab tree). Modules
                may load from it; no names are bound to it.
  --check MOD   top-level module resolved (not executed) before the script runs; its origin must
                be approved, and its origin and distribution version are recorded. The guard keeps
                enforcing bound names when the script imports them later.
  --cwd-link REL  create <run_dir>/REL -> <snapshot>/REL, so research code that opens repo
                files by cwd-relative path reads the sealed copy while outputs stay in the run dir.

Before the script runs:
  1. RESEARCH_SNAPSHOT and RESEARCH_RUN_DIR must be absolute real directories.
  2. No name bound to --src or --dep may already be imported (e.g. by a site .pth line).
  3. sys.path keeps only entries inside the snapshot roots, the interpreter (sys.prefix /
     sys.base_prefix), --dep and --allow; everything else (such as the editable entry that points at
     the original research checkout) is dropped. The --src roots, then the script's directory, come first.
  4. A meta-path guard refuses a bound name that resolves outside its root.
  5. Each --check module must resolve to the snapshot, a --dep, an --allow root, or the interpreter.
  6. <run_dir>/imports.json is written create-only: interpreter, policy, final sys.path,
     dropped entries, and origin + version of each --check module.
Then the script runs as __main__ with sys.argv = [script, args...].

Limits (stated, not enforced here): dependencies and the interpreter are trusted, not sealed,
and can change on disk during a run; code that loads files directly, edits sys.path after
start, or starts another interpreter bypasses the guard; imports.json is same-user evidence.
Exit: 3 refused before the script started; otherwise the script's own exit status.
"""
import os
import sys

if os.geteuid() == 0:
    print("sealed-entry: refusing to run as root (D-016)", file=sys.stderr)
    sys.exit(2)

import importlib.abc  # noqa: E402
import importlib.machinery  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import runpy  # noqa: E402

REFUSED = 3


class Refuse(Exception):
    pass


def real_dir(p: str, what: str) -> str:
    if not p or not os.path.isabs(p):
        raise Refuse(f"{what} must be an absolute path: {p!r}")
    r = os.path.realpath(p)
    if not os.path.isdir(r):
        raise Refuse(f"{what} is not a directory: {p}")
    return r


def inside(path, root: str) -> bool:
    if not path:
        return False
    r = os.path.realpath(path)
    return r == root or r.startswith(root.rstrip("/") + "/")


def top_names(root: str) -> set:
    """Top-level import names a root provides: packages (with or without __init__), source,
    bytecode and extension modules (every suffix the import system accepts)."""
    names = set()
    suffixes = sorted(importlib.machinery.all_suffixes(), key=len, reverse=True)
    for e in os.listdir(root):
        if e.startswith(".") or e in ("__pycache__", "__init__.py") or e.endswith((".egg-info", ".dist-info")):
            continue
        full = os.path.join(root, e)
        if os.path.isdir(full):
            if e.isidentifier():
                names.add(e)
            continue
        for suf in suffixes:
            if e.endswith(suf):
                stem = e[:-len(suf)].split(".", 1)[0]  # "x.cpython-311-x86_64-linux-gnu.so" -> "x"
                if stem.isidentifier():
                    names.add(stem)
                break
    return names


def locations(spec) -> list:
    """Every place a spec can load from: its origin and, for packages, every search location."""
    locs = [spec.origin] if spec.origin and spec.origin not in ("built-in", "frozen", "namespace") else []
    return [os.path.realpath(x) for x in locs + list(spec.submodule_search_locations or [])]


class Guard(importlib.abc.MetaPathFinder):
    """Bound names (from --src / --dep) may only resolve inside their root."""

    def __init__(self, bound: dict):
        self.bound = bound  # top-level name -> root

    def find_spec(self, name, path, target=None):
        root = self.bound.get(name.split(".")[0])
        if root is None:
            return None
        for f in sys.meta_path:
            if f is self or not hasattr(f, "find_spec"):
                continue
            spec = f.find_spec(name, path, target)
            if spec is None:
                continue
            locs = locations(spec)
            if not locs or not all(inside(x, root) for x in locs):
                raise ImportError(f"sealed-entry: {name} resolves outside its approved root {root}: {locs}")
            return spec
        raise ModuleNotFoundError(f"sealed-entry: {name} not found under its approved root {root}", name=name)


def provenance(name: str, root, snap: str, deps_by_root: dict) -> dict:
    """Where a checked module's identity comes from: the sealed snapshot, a checked dependency's
    gitlink, or installed distribution metadata (no import). Unknown values are labeled."""
    if root is not None and inside(root, snap):
        return {"source": "snapshot"}
    for d, rec in deps_by_root.items():
        if root is not None and inside(root, d):
            return {"source": "dependency", "path": rec["path"], "gitlink": rec["gitlink"]}
    try:
        from importlib import metadata
        dists = metadata.packages_distributions().get(name) or []
        return {"source": "distribution",
                "distributions": {d: metadata.version(d) for d in sorted(set(dists))} or "unknown"}
    except Exception:
        return {"source": "unknown"}


def parse(argv):
    if "--" not in argv:
        raise Refuse("usage: options -- SCRIPT [ARGS...]")
    i = argv.index("--")
    opts, rest = argv[:i], argv[i + 1:]
    if not rest:
        raise Refuse("no script given")
    ns = {"--src": [], "--dep": [], "--allow": [], "--check": [], "--cwd-link": []}
    it = iter(opts)
    for k in it:
        if k not in ns:
            raise Refuse(f"unknown option {k}")
        try:
            ns[k].append(next(it))
        except StopIteration:
            raise Refuse(f"{k} needs a value") from None
    return ns, rest


def relpath(r: str, what: str) -> str:
    if not r or os.path.isabs(r) or ".." in r.split("/") or "\0" in r:
        raise Refuse(f"{what} must be a relative path inside the snapshot: {r!r}")
    return r


def prepare(argv, environ=os.environ):
    ns, rest = parse(argv)
    snap = real_dir(environ.get("RESEARCH_SNAPSHOT", ""), "RESEARCH_SNAPSHOT")
    run_dir = real_dir(environ.get("RESEARCH_RUN_DIR", ""), "RESEARCH_RUN_DIR")
    srcs = [real_dir(os.path.join(snap, relpath(s, "--src")), "--src") for s in ns["--src"]]
    for s in srcs:
        if not inside(s, snap):
            raise Refuse(f"--src escapes the snapshot: {s}")
    deps = [real_dir(d, "--dep") for d in ns["--dep"]]
    try:  # the dependency checkouts contract_check verified for this launch (set by research_launch)
        checked_deps = json.loads(environ.get("RESEARCH_DEPENDENCIES", "[]"))
        checked_deps = [d for d in checked_deps if d.get("clean") is True and isinstance(d.get("checkout"), str)]
    except (ValueError, AttributeError, TypeError):
        raise Refuse("RESEARCH_DEPENDENCIES is not valid") from None
    deps_by_root = {}
    for d in deps:
        hit = [c for c in checked_deps if inside(d, os.path.realpath(c["checkout"]))]
        if not hit:
            raise Refuse(f"--dep {d} is not inside a dependency checkout verified for this run")
        deps_by_root[d] = hit[0]
    for c in checked_deps:  # a verified dependency is imported only through a --dep bound to its checkout
        if not any(inside(d, os.path.realpath(c["checkout"])) for d in deps):
            raise Refuse(f"dependency {c.get('path')} was verified for this run but no --dep names its checkout")
    allows = [real_dir(d, "--allow") for d in ns["--allow"]]
    for d in deps + allows:
        if inside(d, snap) or inside(snap, d):
            raise Refuse(f"dependency root overlaps the snapshot: {d}")
    script = os.path.realpath(os.path.join(snap, relpath(rest[0], "script")))
    if not inside(script, snap) or not os.path.isfile(script):
        raise Refuse(f"script is not a file inside the snapshot: {rest[0]}")

    bound = {}
    for root in srcs + deps + [os.path.dirname(script)]:
        for n in top_names(root):
            if n in bound and bound[n] != root:
                raise Refuse(f"import name {n} provided by two roots: {bound[n]}, {root}")
            bound[n] = root
    for c in checked_deps:  # names a verified checkout provides (its root and src-style subdirs) stay bound to it,
        croot = os.path.realpath(c["checkout"])  # so no other copy of the dependency can supply them
        subs = [croot] + [os.path.join(croot, e) for e in sorted(os.listdir(croot))
                          if not e.startswith(".") and os.path.isdir(os.path.join(croot, e))]
        for sub in subs:
            for n in top_names(sub):
                bound.setdefault(n, croot)
    pre = sorted(n for n in bound if n in sys.modules)
    if pre:
        raise Refuse(f"research modules already imported before the entry ran: {pre}")

    interp = [os.path.realpath(sys.prefix), os.path.realpath(sys.base_prefix)]
    keep_roots = [snap] + deps + allows + interp
    kept, dropped = [], []
    for p in sys.path:
        (kept if p and any(inside(p, r) for r in keep_roots) else dropped).append(p)
    head = srcs + [os.path.dirname(script)]
    for d in deps:  # approved dependency roots stay importable even if no .pth names them
        if d not in kept:
            kept.append(d)
    sys.path[:] = head + [p for p in kept if p not in head]
    sys.meta_path.insert(0, Guard(bound))
    importlib.invalidate_caches()

    # the run directory research_launch created is the cwd it handed over: same inode
    dfd = os.open(run_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        a, b = os.fstat(dfd), os.stat(".")
        if (a.st_dev, a.st_ino) != (b.st_dev, b.st_ino):
            raise Refuse("RESEARCH_RUN_DIR is not the current working directory")
        return _finish(ns, rest, snap, srcs, deps, allows, script, bound, dropped, deps_by_root, dfd, environ)
    finally:
        os.close(dfd)


def _finish(ns, rest, snap, srcs, deps, allows, script, bound, dropped, deps_by_root, dfd, environ):
    interp = [os.path.realpath(sys.prefix), os.path.realpath(sys.base_prefix)]
    for link in ns["--cwd-link"]:
        rel = relpath(link, "--cwd-link")
        if "/" in rel:
            raise Refuse(f"--cwd-link takes one top-level name: {rel}")
        target = os.path.join(snap, rel)
        if not os.path.exists(target):
            raise Refuse(f"--cwd-link target missing in the snapshot: {rel}")
        os.symlink(target, rel, dir_fd=dfd)

    checked = {}
    allowed_origins = [snap] + deps + allows + interp
    for name in ns["--check"]:  # resolved, not executed: Isaac Lab modules need the app started first
        if not name.isidentifier():
            raise Refuse(f"--check takes a top-level module name: {name!r}")
        try:
            spec = importlib.util.find_spec(name)
        except ImportError as e:
            raise Refuse(f"--check {name}: {e}") from None
        if spec is None:
            raise Refuse(f"--check {name}: not found")
        locs = locations(spec)
        if not locs or not all(any(inside(x, r) for r in allowed_origins) for x in locs):
            raise Refuse(f"--check {name}: resolves to an unapproved location: {locs}")
        root = bound.get(name)
        if root is not None and not all(inside(x, root) for x in locs):
            raise Refuse(f"--check {name}: resolves to {locs}, expected under {root}")
        if root is None:  # bind a check-only name to the approved root it resolved to, for later imports too
            common = [r for r in allowed_origins if all(inside(x, r) for x in locs)]
            if not common:
                raise Refuse(f"--check {name}: a namespace spanning several approved roots is not supported: {locs}")
            root = max(common, key=len)
            bound[name] = root
        checked[name] = dict(origin=locs[0], locations=locs, **provenance(name, root, snap, deps_by_root))

    record = {"schema": "imports/1", "run_id": environ.get("RESEARCH_RUN_ID"), "snapshot": snap,
              "executable": sys.executable, "prefix": sys.prefix, "python": sys.version.split()[0],
              "flags": {"isolated": sys.flags.isolated, "no_site": sys.flags.no_site},
              "policy": {"src": ns["--src"], "dep": deps, "allow": allows, "cwd_link": ns["--cwd-link"]},
              "dependencies": list(deps_by_root.values()),
              "script": os.path.relpath(script, snap), "sys_path": list(sys.path), "dropped": dropped,
              "modules": checked}
    fd = os.open("imports.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dfd)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(record, indent=2) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return script, rest[1:]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        script, args = prepare(argv)
    except (Refuse, OSError) as e:
        print(f"sealed-entry: REFUSED: {e}", file=sys.stderr)
        return REFUSED
    sys.argv[:] = [script] + args
    runpy.run_path(script, run_name="__main__")
    return 0


if __name__ == "__main__":
    sys.exit(main())
