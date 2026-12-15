"""List and read (never execute) conda package archives. Usage: inspect_pkgs.py <files-dir> <out.json>"""
import io, json, re, subprocess, sys, tarfile, zipfile
from pathlib import Path

def members(path):
    """yield (component, TarInfo, bytes-or-None) for interesting files"""
    def walk(tf, comp):
        for m in tf:
            data = None
            if m.isfile() and interesting(m.name):
                data = tf.extractfile(m).read()
            yield comp, m, data
    if path.suffix == ".conda":
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith(".tar.zst"):
                    raw = subprocess.run(["/usr/bin/zstd", "-dc"], input=z.read(n), capture_output=True, check=True).stdout
                    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
                        yield from walk(tf, n.split("-")[0])
    else:
        with tarfile.open(path, "r:bz2") as tf:
            yield from walk(tf, "tar.bz2")

LINKRE = re.compile(r"(^|/)\.[^/]+-(pre-link|post-link|pre-unlink)\.(sh|bat)$")
def interesting(n):
    return bool(LINKRE.search(n)) or n in ("info/link.json", "info/has_prefix", "info/index.json", "info/about.json", "info/paths.json") \
        or n.startswith("etc/conda/") or n.endswith(".pth")

out = {}
for p in sorted(Path(sys.argv[1]).iterdir()):
    rec = {"link_scripts": {}, "activation": {}, "pth": {}, "has_prefix": 0, "noarch": None, "entry_points": [],
           "bad_members": [], "n_files": 0, "special": []}
    for comp, m, data in members(p):
        n = m.name
        if n.startswith("/") or ".." in n.split("/"):
            rec["bad_members"].append(n)
        if m.issym() and (m.linkname.startswith("/") or ".." in m.linkname.split("/")):
            rec["special"].append(f"symlink {n} -> {m.linkname}")
        if m.ischr() or m.isblk() or m.isfifo() or m.isdev():
            rec["special"].append(f"device {n}")
        if m.isfile():
            rec["n_files"] += 1
            if m.mode & 0o6000:
                rec["special"].append(f"setuid/gid {n} {oct(m.mode)}")
        if data is None:
            continue
        t = data.decode("utf-8", "replace")
        if LINKRE.search(n):
            rec["link_scripts"][n] = t
        elif n.startswith("etc/conda/"):
            rec["activation"][n] = t
        elif n.endswith(".pth"):
            rec["pth"][n] = t
        elif n == "info/has_prefix":
            rec["has_prefix"] = len([l for l in t.splitlines() if l.strip()])
        elif n == "info/index.json":
            j = json.loads(t); rec["noarch"] = j.get("noarch"); rec["name"] = j["name"]; rec["subdir"] = j.get("subdir")
        elif n == "info/link.json":
            j = json.loads(t); rec["entry_points"] = j.get("noarch", {}).get("entry_points", [])
    out[p.name] = rec
json.dump(out, open(sys.argv[2], "w"), indent=1)
for k, r in out.items():
    flags = [f for f in ("link_scripts", "activation", "pth", "entry_points", "bad_members", "special") if r[f]]
    if flags or r["noarch"]:
        print(k, "noarch=" + str(r["noarch"]), {f: (list(r[f]) if isinstance(r[f], dict) else r[f]) for f in flags})
print("total pkgs", len(out), "with has_prefix:", sum(1 for r in out.values() if r["has_prefix"]))
