## Research harness (appended section)
- Shared rules: see the Research Harness AGENTS.md (safety, D-017 permission levels, file channel).
- This project's contract: `research/CONTRACT.md`. Approval digests are in run packets. Changing anything frozen → NEEDS-INPUT.
- Isaac Lab is pinned to **v2.3.2**. Check `adapters/isaaclab-2.3.2/version_guard.py` before any run packet. Quaternions are WXYZ.
- Agents never launch simulator or GPU runs. The human launches via research-launch (D-012). No hardware, ever.
