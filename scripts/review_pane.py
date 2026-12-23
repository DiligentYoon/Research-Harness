#!/usr/bin/python3 -ISB
"""Best-effort Herdr display of a single Codex runner's existing public event stream."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import channel_accept as ca
import redact


def start(root, out, kind, rnd, evidence_dir):
    if os.environ.get("HERDR_ENV") != "1" or not os.environ.get("HERDR_PANE_ID"):
        return
    label = f"{kind.title()} · Round {rnd} · {out.name}"
    if kind == "discussion" and evidence_dir:
        label += f" · {Path(evidence_dir).name}"
    args = [sys.executable, "-I", "-S", "-B", __file__, "open", str(root), str(out), label, str(os.getpid())]
    # The helper owns all socket calls. It cannot hold the runner's lock, stdio or deadline open.
    subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def open_pane(root, out, label, pid):
    # Do not search the caller's PATH, which can include the candidate checkout.
    exe = shutil.which("herdr", path=f"{Path.home()}/.local/bin:/usr/local/bin:/usr/bin:/bin")
    if not exe:
        return
    command = shlex.join([sys.executable, "-I", "-S", "-B", __file__, "watch", root, out, label, pid])
    if not command.isprintable():  # pane run submits one line to an interactive shell
        return
    cwd = str(Path(__file__).resolve().parent.parent)

    def pane(*args):
        return subprocess.run([exe, "pane", *args], cwd=cwd, check=True, timeout=3,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout

    owner = os.environ["HERDR_PANE_ID"]
    layout = json.loads(pane("layout", "--pane", owner))["result"]["layout"]
    rect = next(p["rect"] for p in layout["panes"] if p["pane_id"] == owner)
    direction = "right" if rect["width"] >= 2 * rect["height"] else "down"
    split = json.loads(pane("split", "--pane", owner, "--direction", direction, "--cwd", cwd, "--no-focus"))
    target = split["result"]["pane"]["pane_id"]
    pane("run", target, command)


def display(value):
    if isinstance(value, str) and value:
        plain = "".join(c for c in value if c.isprintable() or c in "\n\t")
        print(redact.redact(plain), flush=True)


def show_event(line):
    try:
        event = json.loads(line)
    except (ValueError, RecursionError):
        return
    if not isinstance(event, dict):
        return
    phase = event.get("type")
    if phase == "error":
        display(event.get("message"))
    if phase not in ("item.started", "item.completed"):
        return
    item = event.get("item")
    if not isinstance(item, dict):
        return
    kind = item.get("type")
    if kind == "agent_message" and phase == "item.completed":
        display(item.get("text"))
    elif kind == "command_execution":
        display(f"[{phase}] {item.get('command', '')}")
        display(item.get("aggregated_output"))
        if item.get("exit_code") is not None:
            display(f"[exit {item['exit_code']}]")
    elif kind == "mcp_tool_call":
        display(f"[{phase}] {item.get('server', '')} / {item.get('tool', '')}")
        result = item.get("result")
        if isinstance(result, dict) and isinstance(result.get("content"), list):
            for block in result["content"]:
                if isinstance(block, dict) and block.get("type") == "text":
                    display(block.get("text"))


def running(root, pid):
    return root.is_dir() and Path(f"/proc/{pid}").exists()


def watch(root, out, label, pid):
    root, out = Path(root), Path(out)
    display(label)
    while running(root, pid):
        try:
            stream = (root / "events.jsonl").open("rb")
        except FileNotFoundError:
            time.sleep(0.1)
            continue
        # Keep this descriptor through unlink. Only parse complete JSON lines during the run.
        with stream:
            pending = b""
            while True:
                piece = stream.readline()
                if piece:
                    pending += piece
                    if pending.endswith(b"\n"):
                        show_event(pending)
                        pending = b""
                elif running(root, pid):
                    time.sleep(0.1)
                else:
                    for line in (pending + stream.read()).splitlines():
                        show_event(line)
                    break
        break
    # Also covers a fast run that was already cleaned up before the pane opened.
    try:
        manifest = json.loads(ca.read_nofollow(Path(str(out) + ".run.json"), "manifest"))
        if manifest["reviewer"]["workspace"] == str(root / "workspace"):
            data = ca.read_nofollow(out, "result")
            if ca.sha256(data) == manifest["review_sha256"]:
                display("게시된 최종 결과")
                display(data.decode("utf-8"))
                return
    except (ca.Reject, OSError, ValueError, KeyError, TypeError):
        pass
    display("종료 · 이 실행의 게시된 결과를 확인할 수 없습니다.")


if __name__ == "__main__":
    if sys.argv[1] == "open":
        open_pane(*sys.argv[2:])
    elif sys.argv[1] == "watch":
        watch(*sys.argv[2:])
