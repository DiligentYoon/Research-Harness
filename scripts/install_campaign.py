#!/usr/bin/python3 -ISB
"""연구자의 서명을 받아 캠페인 승인서와 자율 실행 허가서를 설치합니다."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def refuse_root():
    print("일반 사용자 계정에서 실행하세요.", file=sys.stderr)
    return 1


if __name__ == "__main__" and os.geteuid() == 0:
    sys.exit(refuse_root())

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auto_launch as auto
import contract_check as cc


def require_absent(path):
    if os.path.lexists(path):
        raise cc.Reject(f"대상 경로가 이미 존재합니다: {path}")


def privileged_install(src, dst):
    # The protected store has one issuing operator (PROTECTED_OPS §2).
    cc.trusted_chain(dst.parent, 0, Path("/"), "설치 경로")
    require_absent(dst)
    subprocess.run(["/usr/bin/sudo", "/usr/bin/install", "-o", "root", "-g", "root", "-m", "0644",
                    src, dst], check=True)


def privileged_init(project_dir):
    cc.trusted_chain(project_dir.parent, 0, Path("/"), "저장소")
    subprocess.run(["/usr/bin/sudo", "/usr/bin/mkdir", "-m", "0755", project_dir], check=True)
    privileged_install(Path("/dev/null"), project_dir / cc.LEDGER_NAME)


def arguments(argv):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("project", "approval-draft-sha256", "approval-name", "grant-name", "campaign",
                 "gpu-hours", "expires"):
        p.add_argument("--" + name, required=True)
    for name in ("run-from", "run-to", "runs", "kill-grace-s"):
        p.add_argument("--" + name, type=int, required=True)
    p.add_argument("--approval-draft", required=True, type=Path)
    p.add_argument("--previous-approval", type=Path)
    p.add_argument("--previous-approval-sha256")
    p.add_argument("--init-project", action="store_true")
    p.add_argument("--kinds", nargs="+", required=True)
    for name in ("slot", "rw-extra", "device-extra", "note"):
        p.add_argument("--" + name, action="extend", nargs="+", default=[])
    p.add_argument("--gpu-shared", action="store_true")
    p.add_argument("--store-root", type=Path, default=cc.APPROVAL_ROOT)
    p.add_argument("--copy-dir", type=Path, required=True)
    ns = p.parse_args(argv)
    if (ns.previous_approval is None) != (ns.previous_approval_sha256 is None):
        p.error("--previous-approval 및 --previous-approval-sha256 옵션은 함께 지정하세요.")
    return ns


def pinned_bytes(path, pin):
    data = path.read_bytes()
    if auto.sha(data) != pin:
        raise cc.Reject(f"SHA-256이 일치하지 않습니다: {path}")
    return data


def approval_record(data, path):
    record = cc.loads(data.decode("utf-8"))
    if not isinstance(record, dict):
        raise cc.Reject(f"승인서가 JSON 객체가 아닙니다: {path}")
    return record


def check_targets(ns):
    if not cc.PROJECT.fullmatch(ns.project):
        raise cc.Reject("프로젝트 이름이 올바르지 않습니다.")
    if not re.fullmatch(r"approval-[0-9]+\.json", ns.approval_name):
        raise cc.Reject("승인서 파일 이름은 approval-N.json 형식이어야 합니다.")
    if not re.fullmatch(r"autonomy-[0-9]+\.json", ns.grant_name):
        raise cc.Reject("허가서 파일 이름은 autonomy-N.json 형식이어야 합니다.")
    store = cc.canonical_abs(ns.store_root.absolute(), "저장소")
    project = store / ns.project
    if not store.is_dir() or store.resolve() != store:
        raise cc.Reject(f"저장소 경로를 확인하세요: {store}")
    if ns.init_project:
        require_absent(project)
    elif project.is_symlink() or not project.is_dir():
        raise cc.Reject(f"프로젝트 디렉터리가 필요합니다: {project}")
    require_absent(project / ns.approval_name)
    require_absent(project / ns.grant_name)
    require_absent(ns.copy_dir)
    if ns.copy_dir.resolve() in {project, project / ns.approval_name, project / ns.grant_name}:
        raise cc.Reject("사본 디렉터리와 설치 경로가 겹칩니다.")
    return project


def signed(record, name):
    return dict(record, approved_by=name, approved_at=auto.stamp())


def draft_grant(ns, approval_path, tmp):
    # Use the same builder, slot parsing, and number conversion as draft-grant.
    out = tmp / "grant.json"
    args = argparse.Namespace(**vars(ns), approval=approval_path, out=out)
    auto.cmd_draft_grant(args, auto.Config())
    return json.loads(out.read_bytes())


def show_diff(old, new):
    ignored = {"approved_by", "approved_at"}
    fields = (old.keys() | new.keys()) - ignored
    keys = sorted(k for k in fields if k not in old or k not in new or old[k] != new[k])
    print("이전 승인서와 다른 최상위 항목:", ", ".join(keys) or "없음")
    before, after = ({f["path"]: f["sha256"] for f in a["frozen"]} for a in (old, new))
    for path in sorted(before.keys() | after.keys()):
        if path not in before:
            print("동결 경로 추가:", path)
        elif path not in after:
            print("동결 경로 삭제:", path)
        elif before[path] != after[path]:
            print("동결 경로 해시 변경:", path)


def show_scope(ns, approval, previous, grant, project):
    print("승인서 설치 경로:", project / ns.approval_name)
    print("프로젝트:", approval["project"])
    print("기준 트리 (base_tree):", approval["base_tree"])
    print("계약 해시 (contract_sha256):", approval["contract_sha256"])
    print("동결 항목 수:", len(approval["frozen"]))
    print("편집 가능 경로:", json.dumps(approval["editable"], ensure_ascii=False))
    for kind, seeds in approval["seeds"].items():
        bounds = f"{min(seeds)}–{max(seeds)}" if seeds else "없음"
        print(f"{kind} 시드: {len(seeds)}개 (범위 {bounds})")
    budget = approval["budget"]
    print(f"승인 예산: 실행 {budget['runs']}회, GPU 시간 {budget['gpu_hours']}")
    print("승인 만료:", approval["expires"])
    print("실행 명령 (argv_template):", json.dumps(approval["command"]["argv_template"], ensure_ascii=False))
    print("환경 변수 이름:", ", ".join(sorted(approval["command"]["env"])) or "없음")
    if previous is not None:
        show_diff(previous, approval)
    for line in ns.note:
        print("메모:", line)
    print("자율 실행 허가서 설치 경로:", project / ns.grant_name)
    print("허가 범위 (승인서 해시와 서명은 최종 확인 후 확정):")
    print(json.dumps(grant, ensure_ascii=False, indent=2))
    print("하드웨어/로봇 조작 권한은 포함되지 않습니다.")


def write_install_verify(copy_dir, dst, record, *, init_project=False):
    data = auto.jbytes(record)
    src = copy_dir.absolute() / dst.name
    with src.open("xb") as f:
        f.write(data)
    if init_project:
        privileged_init(dst.parent)
    require_absent(dst)
    privileged_install(src, dst)
    digest = auto.sha(dst.read_bytes())
    if digest != auto.sha(data) or digest != auto.sha(src.read_bytes()):
        raise cc.Reject(f"설치 파일과 서명된 사본의 SHA-256을 확인할 수 없습니다: {dst}")
    return digest


def install_campaign(ns):
    draft = pinned_bytes(ns.approval_draft, ns.approval_draft_sha256)
    old = None
    if ns.previous_approval is not None:
        old = pinned_bytes(ns.previous_approval, ns.previous_approval_sha256)
    project = check_targets(ns)

    approval = approval_record(draft, ns.approval_draft)
    previous = approval_record(old, ns.previous_approval) if old is not None else None
    preview = signed(approval, "PENDING-HUMAN")
    cc.validate_approval(preview)
    if preview["project"] != ns.project:
        raise cc.Reject("승인서의 프로젝트가 설치 대상과 다릅니다.")
    # Validate exact decimal tokens first. Once the milli-hour grid and bounds
    # are known, the same bytes can round-trip through the standard JSON writer.
    budget = preview["budget"]
    hours = cc.units(budget["gpu_hours"], "승인 예산")
    preview = signed(json.loads(draft), "PENDING-HUMAN")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        placeholder = tmp / "approval.json"
        placeholder.write_bytes(auto.jbytes(preview))
        grant = draft_grant(ns, placeholder, tmp)
    grant["approval_sha256"] = "0" * 64
    auto.validate_grant(grant)
    if grant["budget"]["runs"] > budget["runs"] or cc.units(grant["budget"]["gpu_hours"], "허가 예산") > hours:
        raise cc.Reject("허가 예산이 승인 예산을 초과합니다.")
    if grant["slots"].keys() - preview["command"]["slots"].keys():
        raise cc.Reject("허가서에 승인 범위를 벗어난 슬롯 이름이 있습니다.")

    show_scope(ns, approval, previous, grant, project)
    name = input("승인자 이름: ").strip()
    if name in ("", "PENDING-HUMAN"):
        raise cc.Reject("승인자 이름을 입력해야 합니다.")
    if input("위 범위를 승인하고 두 파일을 설치하려면 yes를 입력하세요: ") != "yes":
        raise cc.Reject("최종 승인이 취소되었습니다.")

    approval = signed(preview, name)
    cc.validate_approval(approval)
    ns.copy_dir.mkdir(mode=0o700)
    a_path = project / ns.approval_name
    a_sha = write_install_verify(ns.copy_dir, a_path, approval, init_project=ns.init_project)
    try:
        with tempfile.TemporaryDirectory() as directory:
            grant = signed(draft_grant(ns, a_path, Path(directory)), name)
        auto.validate_grant(grant)
        if grant["approval_sha256"] != a_sha:
            raise cc.Reject("허가서와 설치된 승인서의 SHA-256이 다릅니다.")
        g_sha = write_install_verify(ns.copy_dir, project / ns.grant_name, grant)
    except (Exception, KeyboardInterrupt):
        print(f"설치된 승인서를 유지합니다: {a_path} (SHA-256 {a_sha})", file=sys.stderr)
        raise
    print(f"설치된 승인서 SHA-256: {a_sha}\n설치된 허가서 SHA-256: {g_sha}\n사본 디렉터리: {ns.copy_dir}")


def main(argv=None):
    if os.geteuid() == 0:
        return refuse_root()
    ns = arguments(argv)
    try:
        install_campaign(ns)
    except (cc.Reject, auto.Refused, OSError, subprocess.SubprocessError, EOFError, KeyboardInterrupt,
            ValueError, TypeError, KeyError, RecursionError, OverflowError) as exc:
        print(f"설치를 중단했습니다: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
