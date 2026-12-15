# T014 — Gate 1 re-review

**Verdict — return the package for correction before human source sign-off.** The run packet digest is now enforced by both CLIs, and the exact-decimal accounting and append guards work on valid inputs. Two errors remain in the privileged sealing recipe. A failed type inspection can be treated as success, and the directory mode command can preserve setgid despite the claimed normalization.

Reviewer gpt-6.2-sol (Codex, GPT family), author Claude family, different-family review. Reviewed source delta `1b3a82c0faa4eca2508531f88f1a2f34db1babb1..532fca26c507d86c751115367fe5fb3dfc5c0daa`, target tree `f1a27d478db2bced56a99f2160e11c1fd77b4716`. Reviewed package `docs/review/GATE1_REVIEW.md` at `d9f9ad508d82f3f26e0fb94b25ca59b0334cc99b`, SHA-256 `dadef1cda3b690d722a8ced54a0d7916e2fecddf01067d3a81adaa6a8bb7bd4c`. All four source line counts, SHA-256 digests and Git blob IDs in the package match the pinned source.

## A. Disposition of T013 findings

| T013 finding | Disposition | Evidence |
|---|---|---|
| Stage contents reach the final directory before validation | PARTIAL | `docs/PROTECTED_OPS.md:91–100` keeps the copy private during normalization, but the type gate can ignore errors and directory normalization can leave special bits. |
| Shared conversion rounds off-grid amounts | RESOLVED | `scripts/contract_check.py:82–134,637–640` preserves decimal tokens and checks type and bounds before scaling. `verify-ledger` at 673–680 replays stored rows before an upgrade. Exceptional token handling is a separate finding below. |
| Empty-output guard continues into append | RESOLVED | Separate guards and a fixed environment at `docs/PROTECTED_OPS.md:108–116` stop the bad producers tested at `tests/test_contract_check.py:539–546`. |
| Packet comparison is separate from the packet reserve reads | RESOLVED | Both CLIs require the expected digest and `scripts/contract_check.py:521–528` hashes and compares the same bytes it parses. |
| Release checklist can free capacity for a completed run | RESOLVED | `docs/PROTECTED_OPS.md:66,128–129` requires positive knowledge the launch block was never started and treats missing receipts or processes as supporting evidence only. |
| Path validation and I/O can resolve different paths | RESOLVED | `scripts/contract_check.py:137–143,515–519` rejects relative paths and parent traversal before the corresponding protected inputs are inspected and opened. Pathlib folds dot and redundant separators consistently. |
| Directory fd binds the opened directory, with a gap after mkdir | PARTIAL | Package lines 153 and 183 accurately describe the fixture and the remaining gap. `scripts/research_launch.py:122–126` can still leak the descriptor if the failure receipt cannot be written. |
| Substitution placeholders fail Bash syntax checks | RESOLVED | `docs/PROTECTED_OPS.md:24–26,52–53,77–80` uses shell-valid assignments and format guards. All five blocks passed `bash -n`. |
| Snapshot entry and metadata enforcement claims | PARTIAL | `scripts/contract_check.py:342–358` checks nested entries, including nested `.git`. The root of the walk misses the special-bit check, and the seal's exact-mode claim still fails. |
| Decision labels and location anchors | PARTIAL | Package lines 66 and 102–106 now scope approval loading, Git hashing, expiry and reuse more precisely. Remaining claims and anchors are listed below. |
| Test layer descriptions and release success | RESOLVED | Package lines 119–167 distinguish the helper, shim, process and syntax checks. A successful shell release now has its own fixture at `tests/test_contract_check.py:548–551`. |
| T012 historical finding count | RESOLVED | Package line 201 lists four MINOR findings, including the test-evidence item. |

## B. Remaining findings

### MAJOR — The seal can publish after an unsuccessful type inspection

`docs/PROTECTED_OPS.md:93–100`, package lines 51–53 and 179. The copy stays inside the root-only RUN directory during preparation. The type gate uses a command substitution inside a string comparison. If the privileged inspection exits unsuccessfully with no stdout, the comparison succeeds and the shell proceeds. A command-specific failure or transient traversal error could therefore leave the contents unclassified even if the remaining commands succeed. An inert Bash probe returned success and continued after a failed inspection with empty output.

Assign the inspection output in a separate command whose exit status is checked, then require empty output before proceeding. Test both an inspection failure with empty stdout and a successful inspection that reports an excluded type. Keep the RUN directory private after either failure.

### MAJOR — Directory mode normalization and the snapshot root check disagree with the package

`docs/PROTECTED_OPS.md:94–100,140`, `scripts/contract_check.py:331–358,554–559`, package lines 77 and 179. GNU chmod preserves a directory's setgid bit with operand `0755`. An unprivileged fixture with a setgid directory retained mode 02755 through same-owner chown and the exact documented directory normalization. With that directory as the walk root, `snapshot_files` accepted it because the special-bit rule only visits children. A setgid child would instead be published and then refused at reserve, leaving the sealed RUN path occupied.

Set directory modes with syntax that explicitly clears special bits. Include `src` itself in the check, and require post-normalization verification before publishing. Cover the root directory and a nested directory in tests.

### MINOR — Exceptional numeric tokens escape the launcher and shared reader

`scripts/contract_check.py:82–88,521–528,681–686`, `scripts/research_launch.py:112–116`. Python can raise `decimal.InvalidOperation` while decoding an exponent outside Decimal's representable range, before `units()` can reject the value. A launch subprocess given such a synthetic packet exited 1 with a traceback. The checker CLI catches the arithmetic exception, but the shared reader and launcher do not normalize it. Python's integer-string limit can also raise a plain `ValueError` while decoding a long integer. The lead's draft and inventory scripts use the same reader (`scripts/draft_approval.py:46–48,74–79`, `scripts/vendor_skills.py:59`).

Convert numeric-decoding failures to the shared rejection type at the decoding boundary. Compare the supplied packet digest before decoding the read bytes. Add a launcher test for a numeric-decoding refusal. Separately, `draft_approval.py:70` still parses its hours as float before validation, so a value just off the grid can be rounded to a valid amount before the draft is emitted. Use the exact hours parser and normalize the validated amount to a JSON number at output if the same input guarantee is intended for draft authoring.

### MINOR — Failure to persist the exec error leaves the fd open

`scripts/research_launch.py:117–127`, package line 211. A receipt write can fail after the underlying exec failure. In a fault-injection check with a real prepared fd, making the error receipt write fail raised the secondary error and left the fd open. A one-shot CLI process eventually releases it at exit. An in-process caller retains it, and the operator loses the original failure diagnostic.

Close the fd with `finally` as soon as the main function takes ownership of it. Report the underlying exec or cwd error even if persisting the error receipt also fails.

## C. Package accuracy

### MINOR — Distinguish caller-supplied digests, command inputs and cited code

`docs/review/GATE1_REVIEW.md:38–40,62–66,83,100,102,104,200–201`, `docs/PROTECTED_OPS.md:62,76–81,103–104,146`. The CLIs enforce equality to the supplied packet digest. The Python `check()` helper allows trusted callers to omit it, and the checker has no evidence of who reviewed the supplied digest. The runbook exports the reported commit after checking its reported tree. It never compares the packet's commit or task field with that part of the report. Two commits can share a tree, so an inconsistent report can pass the implemented bytes and tree checks. The package also describes canonical paths under preconditions the tool does not check, although production checks them, and describes the ledger newline rule as unconditional even though the initial empty ledger is valid.

Describe digest provenance as procedural and distinguish it from CLI equality enforcement. Require the operator to compare packet task, commit and tree to the lead's acceptance report. Move canonical path validation under enforced checks, and qualify the newline requirement for nonempty ledgers. Cite `check()` at 510–634, the approval store predicate at 530–531 and the ledger predicate at 532–533. Label the Git row as constrained configuration, since the local config remains a mutable verification input. In the review history, attribute the `de06083` source readiness verdict to T011. T010 reviewed `0f42ea0`.

## Verification

The requested discovery run found 100 tests, matching the package's 57 checker/launcher, 35 channel and 8 experiment split. All 57 checker/launcher cases passed and 95 tests passed overall. The five failures were the expected nested-sandbox channel cases and are excluded from findings. The separate CPU adapter suite passed 10/10. All five documented Bash blocks passed syntax checks. The historical lead-host test and mutation runs remain attributed to the lead.

`hours_out()` converts only bounded integer milli-hour quantities to JSON-compatible integers or floats. All 2,052 sampled output values, including both endpoints and near-boundary values, round-tripped through the actual decimal loader and unit converter. Reserve and finalization serialize that output and replay it. The launcher builds receipts from validated strings, lists and native integers, so no Decimal reaches its serializer on valid paths. The ledger verifier outputs a count and list of open IDs. Draft fields read via the shared loader must be strings or structures of strings before serialization. The inventory verifier emits derived strings only, and channel acceptance uses its own parser.

The privileged commands were reviewed without running them. The install commands create protected parents, place the two tools and initialize or install the per-project ledger and approval. The operator checks independent digests on both sides of installation. In the seal, project creation precedes the exclusive 0700 RUN directory. Copy preserves modes and does not dereference links. The first find is the entry-type gate. Chown and the three chmod passes are intended to fix ownership and directory, executable-file and non-executable-file modes before the final chmod grants traversal. The two sealing findings identify where those gates fall short. The only privileged command inside the append body is tee, which runs after the checker succeeds and the output guards pass. Sync and read-back remain inside the same flock. The test reconstructs the outer shell and uses an unprivileged writer with the actual documented body.

Gate-1 package accurate: NO
Ready for human source review: NO
