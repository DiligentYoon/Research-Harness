#!/usr/bin/python3 -ISB
"""vendor_skills: copy reviewed third-party skill directories from a pinned git commit (D-018, step 3.9).

Copies **verified git blobs** (not working-tree files) of <subdir> at <commit> into <dest>/<name>,
plus the repository's license file, and prints one INVENTORY JSON line. Executes nothing it copies.

  vendor_skills.py --clone refs/superpowers --commit <40-hex> --subdir skills/tdd --license LICENSE \
      --dest skills/vendor/superpowers
  vendor_skills.py verify --inventory skills/INVENTORY.jsonl --root .
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contract_check as cc  # noqa: E402


def vendor(clone: Path, commit: str, subdir: str, license_path: str, dest: Path) -> dict:
    cc.relpath(subdir, "subdir")
    tree = cc.commit_tree(clone, commit)
    files = cc.tree_files(clone, tree)
    pre = subdir.rstrip("/") + "/"
    chosen = {p[len(pre):]: v for p, v in files.items() if p.startswith(pre)}
    if not chosen:
        raise cc.Reject(f"{subdir} not in {commit}")
    if license_path not in files:
        raise cc.Reject(f"license {license_path} not in {commit}")
    blobs = cc.read_objects(clone, [v[1].hex() for v in chosen.values()] + [files[license_path][1].hex()], "blob")
    out = dest / Path(subdir).name
    os.makedirs(dest, exist_ok=True)
    os.mkdir(out)  # never overwrite an existing vendored copy
    entries = []
    for rel, (mode, oid) in sorted(chosen.items()):
        t = out / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)  # never executable
        with os.fdopen(fd, "wb") as f:
            f.write(blobs[oid.hex()])
        entries.append({"path": rel, "sha256": hashlib.sha256(blobs[oid.hex()]).hexdigest()})
    lic_name = "UPSTREAM-" + Path(license_path).name
    fd = os.open(out / lic_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "wb") as f:
        f.write(blobs[files[license_path][1].hex()])
    entries.append({"path": lic_name, "sha256": hashlib.sha256(blobs[files[license_path][1].hex()]).hexdigest()})
    folder = hashlib.sha256("".join(f"{e['path']}\0{e['sha256']}\n" for e in entries).encode()).hexdigest()
    return {"name": Path(subdir).name, "dest": str(out), "source_commit": commit, "subdir": subdir,
            "license": license_path, "files": entries, "folder_sha256": folder, "modified": False}


def verify(inventory: Path, root: Path) -> list[str]:
    problems = []
    for line in inventory.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = cc.loads(line)
        d = root / rec["dest"]
        listed = {e["path"] for e in rec["files"]}
        actual = {str(p.relative_to(d)) for p in d.rglob("*") if p.is_file() or p.is_symlink()}
        if actual != listed:
            problems.append(f"{rec['dest']}: file set differs: {sorted(actual ^ listed)}")
        for e in rec["files"]:
            p = d / e["path"]
            if p.is_symlink() or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != e["sha256"]:
                problems.append(f"{rec['dest']}/{e['path']}: hash mismatch")
    return problems


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["verify"]:
        ap = argparse.ArgumentParser()
        ap.add_argument("--inventory", required=True)
        ap.add_argument("--root", default=".")
        ns = ap.parse_args(argv[1:])
        problems = verify(Path(ns.inventory), Path(ns.root))
        print(json.dumps({"ok": not problems, "problems": problems}, indent=2))
        return 1 if problems else 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--clone", "--commit", "--subdir", "--license", "--dest"):
        ap.add_argument(k, required=True)
    ns = ap.parse_args(argv)
    try:
        rec = vendor(Path(ns.clone), ns.commit, ns.subdir, ns.license, Path(ns.dest))
    except (cc.Reject, OSError) as e:
        print(f"vendor_skills: {e}", file=sys.stderr)
        return 1
    print(json.dumps(rec, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
