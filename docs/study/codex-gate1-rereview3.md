# T015 — Gate 1 re-review

**Verdict — correct the packet review procedure before presenting this revision for human source sign-off.** The two T014 sealing defects are resolved. The new packet precheck compares the digest and the task metadata in separate reads of a user-writable file, so it does not establish that the bytes later reserved carry the reviewed task and commit.

Reviewer gpt-6.2-sol (Codex, GPT family), author Claude family, different-family review. Source delta `532fca26c507d86c751115367fe5fb3dfc5c0daa..2211076ceec7276d8f4506121739dc74f2341243`, target tree `979dd8de341055fe0858199c16d7281b1f202ea9`. Package `docs/review/GATE1_REVIEW.md` at `323a020a78d3c38fa71c839bdd117c1d634bcc69`, SHA-256 `0aea13b41ea61af227ba4948ea62338400c54a86603c0883099520dfe81d74ca`. All four package inventory rows match the stated source commit. The additional T015 scope file, `scripts/draft_approval.py`, has 88 lines, SHA-256 `be6c61aadc5a29b5eb360c8c7ba463e9fd96ae6e6dff95046b60239dd354e690`, and blob `aab29836f69cf0ec7075e5a16e18ff5ee7fca4e1`.

## A. T014 dispositions

| T014 finding | Disposition | Evidence |
|---|---|---|
| Seal can publish after an unsuccessful type inspection | RESOLVED | The standalone assignment at `docs/PROTECTED_OPS.md:100` propagates the inspection status before any following step. An isolated probe with an empty-output failure exited with the injected status. |
| Directory mode normalization and snapshot root check | RESOLVED | `docs/PROTECTED_OPS.md:104–110` clears special bits and verifies the tree before publishing. `scripts/contract_check.py:337–342` explicitly checks the root. |
| Exceptional numeric tokens escape the launcher and reader | RESOLVED | `scripts/contract_check.py:82–90,528–533` maps numeric parse errors to refusals and checks the packet digest before decode. The draft CLI at `scripts/draft_approval.py:49–51,71` validates exact hours and emits a JSON number. |
| Failure to persist the exec error leaves the fd open | RESOLVED | `scripts/research_launch.py:119–132` emits the primary diagnostic and closes the fd when the receipt write fails. A startup diagnostic remains outside the cleanup scope, below. |
| Caller-supplied digests, command inputs and code citations | PARTIAL | Package lines 39–41, 65–92, 103–107 and 211–212 correct the capability labels, anchors and history. The new procedural metadata check still does not bind its comparison to the hashed bytes. |

## B. Remaining findings

### MAJOR — The metadata comparison does not use the bytes checked by SHA-256

`docs/PROTECTED_OPS.md:77–86,113–114`, `scripts/contract_check.py:528–533,565–568`, and `docs/review/GATE1_REVIEW.md:50–54,103,107,188`. The first process hashes the packet pathname. The second process reopens it to compare task, commit and tree. If that path changes between reads, the hash and field checks can pass on different packet versions. The later reserve correctly pins the supplied digest, but it receives no independent expected task or commit. Distinct commits can share the same tree, so the sealed tree check does not close the metadata gap. The operator's intended comparison can therefore pass while the hash identifies a different task or commit.

Read the packet bytes once for the operator check. Hash those bytes, parse the same buffer, and compare the task, commit and tree from it before export. Keep the existing expected digest on reserve and launch. Cover a mismatch where the packets share a tree, and describe the remaining human provenance requirement distinctly from byte equality.

### MINOR — Startup logging can still skip descriptor cleanup

`scripts/research_launch.py:112–119,131–132`, `docs/review/GATE1_REVIEW.md:194`. The launcher owns the directory fd as soon as `prepare()` returns. Its status print and stderr flush happen before the cleanup block. An injected flush error left a real directory fd open. A standalone CLI releases it on process exit, but an in-process caller can retain it.

Enter the cleanup scope immediately after `prepare()` succeeds. Put startup logging, cwd changes and exec under that scope. Preserve the current behavior that reports the exec failure before attempting its receipt.

### MINOR — Seal fixture reconstructs publication and does not isolate the failed gate

`tests/test_contract_check.py:541–552,598–602`, `docs/review/GATE1_REVIEW.md:153–156,170,176`. The current publish command in the test is equivalent to the documented command. The helper matches the start of that command and then inserts its own replacement line, so a future trailing operator or argument on the published line can be missed. In the failed-inspection fixture, removing the whole source also causes later traversal commands to fail. The assertion that RUN stays private does not establish that the *first* inspection aborted the block. The package already discloses that the historical type-gate mutation failed at extraction. Line 176 also says chown is exercised unprivileged, although the helper drops it entirely.

Extract the complete publish line and strip only the privilege prefix. Use stable boundaries outside the commands under test. Inject a failure at the first inspection with later commands configured to succeed, and separately exercise rejection by the final verification gate. State that chown is omitted and the expected owner is mapped to the test UID.

## C. Seal and package verification

The reviewed seal commands were evaluated without privilege. Project installation establishes the protected parent. Exclusive mkdir makes the new RUN private. Recursive cp copies the staged tree into that private directory with mode preservation and without dereferencing links. The first find accepts only files and directories and now distinguishes its exit status from its output. Chown runs after that gate, within the private tree. The three GNU chmod passes give directories and previously owner-executable files 0755 and other files 0644, explicitly clearing special bits. The final find groups the disallowed type, wrong owner and mode alternatives before applying print and quit. It checks type, owner and prohibited bits. The preceding chmod passes set the exact modes. The final chmod publishes the RUN only after both inspections and all mutations succeed.

In inert probes the first inspection propagated an injected exit 7 without continuing. The final predicate accepted a clean tree, reported an ownership mismatch and a symlink, and detected each of setuid, setgid, sticky, group-write and other-write. Five-digit chmod cleared setgid on the fixture root. The three Seal tests passed. The documented sequence keeps the scope of the remaining stage assumptions explicit.

The package's test inventory matches discovery. The requested suite found 106 cases, with 63 checker/launcher, 35 channel and 8 experiment tools. All 63 checker/launcher cases passed and 101 cases passed overall. The five failures were in the expected nested-sandbox channel cases and are excluded per T015. The adapter suite passed 10/10. All five Bash blocks passed syntax checks. The lead-host results and mutation history remain attributed to the lead. A separate fault-injection probe confirmed exit 127, both diagnostics and descriptor closure when exec and the error-receipt write fail together. The draft argument probe accepted 0.42 and refused both a sub-grid decimal spelling and exponent notation.

Gate-1 package accurate: NO
Ready for human source review: NO
