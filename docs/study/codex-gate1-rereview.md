# T013 — Re-review of the Gate 1 package

**Verdict — reject this revision of the package.** The checker now binds finalization to the full reservation and refuses interrupted ledger lines. The package still overstates the precision and append checks. The privileged copy also publishes files before their modes are checked or sanitized. Correct these points before presenting this revision for human sign-off.

Reviewer gpt-6.2-sol (Codex, GPT family), author Claude family, different-family review. Source delta `f16bb121ced3375e891af0faab42e0f247445003..1b3a82c0faa4eca2508531f88f1a2f34db1babb1`, target tree `d6cf8a8788eb0995384ddec0d6c91530b834ac61`. Package at `6bb2518b2354ef0d4128c59f1cdd060f5b6ccb51`, SHA-256 `9b8a0dd96e6e5167afb30ee1b27de2185265b53234d64f1a1f9a9ec910f7a4af`. The package's four source line counts, file hashes and blob IDs match the target. Below, package references are to `docs/review/GATE1_REVIEW.md`.

## A. T012 dispositions

| T012 finding | Disposition | Evidence |
|---|---|---|
| Accounting precision and overflow | PARTIAL | `scripts/contract_check.py:94–109,439` rejects sub-unit reserves and bounds finite floats, but accepts some off-grid values and still raises on very large integers. |
| Finalization binding and release amount | RESOLVED | `scripts/contract_check.py:555–592` shares the open-reservation predicate, copies the stored release amount and replays the candidate. `tests/test_contract_check.py:340–356` checks both mismatches and no-hours release. |
| Late settlement depends on retained inputs | ACCEPTED-LIMITATION | `docs/PROTECTED_OPS.md:64` and package line 172 specify retention and settlement before upgrades. Both late phase paths have tests. |
| Unterminated ledger and append durability | RESOLVED | `scripts/contract_check.py:540–544` rejects interrupted lines before append in all phases. `docs/PROTECTED_OPS.md:101,118` syncs the file and calls for reconciliation when the outcome is uncertain. Package lines 144 and 160 state the crash limit. |
| Launch versus release, expiry and uncertain launches | PARTIAL | Package line 159 states the open race and the expiry clock. `docs/PROTECTED_OPS.md:60–64` coordinates operators, but its absence-based release checklist is insufficient. |
| Finalize arguments and output guard | PARTIAL | `docs/PROTECTED_OPS.md:95–116` uses fixed text and distinct argument lists. Bash ignores the failed empty-output condition on the left of the AND list. |
| Exact task acceptance and evidence | ACCEPTED-LIMITATION | Package lines 97 and 140 clearly mark acceptance as procedural and describe the channel tests as separate. The packet comparison still has a timing gap, below. |
| Test count | RESOLVED | Package lines 105–112 match discovery. There are 48 checker/launcher, 35 channel and 8 experiment tests, totaling 91. |
| Privileged sealing and hash scope | PARTIAL | Package lines 157 and 167 acknowledge copy side effects and the Git projection. `docs/PROTECTED_OPS.md:85–89` still copies preserved modes into the final pathname before validation. |
| Reviewed inputs versus installed bytes | RESOLVED | `docs/PROTECTED_OPS.md:23–36,46–54` pins and compares digests on both sides of install and serializes approval issuance by policy. The example syntax needs correction. |
| D-012, hardware and external dependencies | PARTIAL | Package lines 99 and 102–103 correctly scope the command and human controls. Line 95 still says every Git object is rehashed and labels the mutable configuration requirement enforced. |
| Run claim and receipt-to-exec | PARTIAL | `scripts/research_launch.py:68–89,110–114` binds receipt and cwd after opening the fd. Package line 161 discloses per-root exclusivity and path-valued arguments. The claim-to-open gap remains. |
| Installation ownership, sandbox and ancestors | RESOLVED | Package lines 23 and 29–38 list both installed files and both sandbox profiles and state the trusted-ancestor precondition. |
| Anchors and production testing | RESOLVED | Package lines 34, 58–83 and 143 locate the relevant code and describe the production test as planned after Gate 2. Some individual descriptions still exceed their code or fixture, below. |
| Strength of test evidence | PARTIAL | Package lines 124–145 distinguish the resolver unit test, shell fixture and pending production validation. The suite does not actually exercise a successful shell release or the rename-to-cwd behavior it claims. |

## B and C. Remaining findings

### BLOCKING — Stage contents reach the final directory before validation

`docs/PROTECTED_OPS.md:79–89`, `scripts/contract_check.py:308–326`, package lines 34, 71, 157 and 167. The operator's private stage is writable by their UID, and the final run parent is created without a restrictive mode. If the stage changes despite the pause, privileged copying preserves its modes in the final tree before the recursive chmod. The later snapshot refusal happens after publication. It cannot establish the package's root-execution guarantee over that interval. In addition, the chmod clears setuid, setgid and group/other write, while its comment claims it clears all special bits. The checker checks the three special bits only on regular files.

Keep privileged population under a root-only parent until validated. Copy with explicit safe modes and verify the allowed entry types and Git projection before exposing the tree. Retain the same-user exclusion during staging and distinguish post-copy rejection from prevention in the package.

### MAJOR — The shared conversion still rounds off-grid amounts

`scripts/contract_check.py:78–82,94–109,439,587,608,619`, package lines 77, 81, 100 and 181. The new minimum fixes the T012 zero-charge reservation. The same function still maps `0.0010000001` to one unit and allows `1e-10` actual hours as zero. A 401-digit JSON integer reaches `math.isfinite` before the bound and raises `OverflowError`, which the CLI does not catch. With an older completed row carrying a now-invalid amount, the new replay blocks all reservations for the project. Settling open runs does not address those rows.

Use bounded decimal parsing from the original tokens, or use a versioned integer-unit field. Check type and bounds before floating conversion if floats remain on any path. Preflight the whole existing ledger before an upgrade and define how to reconcile legacy rows. Test both sides of valid unit boundaries, very large integers and old ledger input.

### MAJOR — The empty-output guard continues into append

`docs/PROTECTED_OPS.md:96–103`, `tests/test_contract_check.py:457–479,499–506`, package lines 126–128 and 160. With Bash's `-e`, failure of the first command of an AND list does not exit. A successful producer returning an empty string reaches the append step. It writes a blank line and the tail check can succeed. An inert Bash probe of the exact guard confirmed that empty and one-line inputs continue, while a two-line input exits. The current checker prints a line on every successful write phase, so this is a failure of the documented guard against an unexpected producer result.

Make both tests separate terminating guards and use fixed tool paths or a fixed environment for the pipeline. Test empty, multiline and nonzero-exit producers with an unprivileged fixture. The extracted body and its one writer substitution are accurate, but the current tests replace the producer entry point with a shim and reconstruct the outer invocations.

### MAJOR — Packet comparison is separate from the packet reserve reads

`docs/PROTECTED_OPS.md:59–76,92–103`, `scripts/contract_check.py:484–487,565–569`, package lines 97 and 155–157. The human compares the packet hash, while the checker subsequently reads the mutable pathname without an expected hash. If a valid packet changes after the comparison, the reserve binds the changed bytes. Pinning its commit and tree alone does not pin its allowed slot values, declared seeds or requested hours.

Require the expected reviewed packet digest as an independent reserve input and compare it against the bytes captured by the checker, or reserve from a copy held stable through that read. Tie the lead's report to the accepted task and evidence and state when the operator must reconfirm current acceptance.

### MAJOR — The release checklist can free capacity for a completed run

`docs/PROTECTED_OPS.md:60–64,115–116`, `docs/DECISIONS.md:95`, package line 159. A completed process has no live PID, and the same-user receipt can be deleted or moved. The absence of both does not establish that the run never started. The checker has no durable launch marker, so the single-operator rule addresses concurrency but leaves this decision to the operator.

Require positive operator knowledge that launch was never attempted or independent evidence that it never started. Retain an uncertain reservation for reconciliation. Describe the checks on PID and receipt as supporting evidence.

### MAJOR — Path validation and I/O can resolve different paths

`scripts/contract_check.py:146–175,488–492,513–518`, package lines 37, 94 and 154. The trust and location checks normalize paths lexically, but later reads and the snapshot walk can use the supplied spelling. If an input uses parent traversal through a symbolic component, the kernel can resolve that spelling differently from the canonical string inspected by the checker. The documented paths are canonical, but the CLI accepts other spellings and the package states a general enforcement guarantee.

Reject traversal syntax at the protected-path boundary and use the same validated path for I/O. Add a defensive test covering alternative spellings, then state any remaining trusted-ancestor assumptions.

### MINOR — Directory fd binds the directory opened, with a gap after mkdir

`scripts/research_launch.py:64–85,103–116`, `tests/test_contract_check.py:537–552`, package lines 53, 134 and 161. A rename after open leaves descriptor-relative receipts and cwd tied to the opened directory. A same-user replacement between mkdir and open can select a different directory. The fixture renames after `prepare()` and verifies a second receipt write, but it never exercises `fchdir`. The descriptor is also left open on a failed exec or an error after open, which matters for an in-process caller.

Document the mkdir-to-open interval and the remaining same-user assumption. Test cwd in a subprocess after the rename and close the fd on failure paths. Use a protected claim if identity across the entire interval must be enforced.

### MINOR — Substitution placeholders fail Bash syntax checks

`docs/PROTECTED_OPS.md:24,50,75`. Each of the three code blocks fails `bash -n` as shown because the unquoted angle brackets are shell syntax. Although the values clearly need operator input, Bash may execute earlier lines in a pasted block before it reaches the syntax error.

Use syntactically valid placeholders with explicit format checks, or read the recorded values into variables and validate them before use. Check the completed blocks with `bash -n` before quoting them as commands.

### MINOR — Narrow the remaining enforcement labels and test statements

- Package lines 71 and 167 imply that the snapshot walk rejects all special bits and any top-level `.git`, and that the seal normalizes unrepresented metadata. `scripts/contract_check.py:317–324` checks special bits on files and the top-level `.git` name on directories. Empty directories and remaining mode differences can survive the seal. State these scopes explicitly.
- Package lines 95 and 98 use stronger labels than the implementation. `scripts/contract_check.py:197–278` rehashes the objects it reads and rederives the base tree hash from its listing rather than reading and rehashing all base blobs. The local Git config remains an input. Expiry covers reserve and launch only, earlier approval versions remain valid until expiry, and the claim is per output root. State each of these bounds in the corresponding decision row. At package line 59, distinguish approval loading from the store-directory check, which occurs after packet loading (`scripts/contract_check.py:481–492)). Cite 501 for the expiry condition and 524–534 for the frozen-file checks.
- Package lines 113–128 and 145 misclassify several cases. FGate2a contains direct helper and CLI tests as well as positive terminal cases, so its 36 tests are not one positive plus 35 refusal or binding cases. At `tests/test_contract_check.py:499–506`, consume succeeds, and release is exercised only for refusal. A successful release path in the shell could regress while this fixture stays green. Add a separate reserve and successful release, describe the fixture layers precisely, and distinguish launch racing release from two terminal writers racing each other.
- Package line 180 reports three T012 MINOR findings. T012 contains four, including the test-evidence item below its tables. Correct the historical inventory to 2 BLOCKING, 9 MAJOR and 4 MINOR.

## Verification

The requested suite discovered 91 tests. All 48 checker/launcher tests passed, and 86 tests passed overall. The five failures were in nested sandbox channel fixtures, with the nested launcher unavailable. They are excluded from findings as specified in T013. The independent CPU adapter suite passed all 10 tests. The package's lead-host suite result and historical mutation runs are reported evidence. This review also reproduced the source inventory, budget conversion behavior and Bash guard behavior using unprivileged checks.

Gate-1 package accurate: NO
Ready for human source review: NO
