# T003 · Independent design review

**Verdict — revise before human approval.** GPT-family Codex reviewed the Claude-family lead’s design. Relation supplied by the task, different-family. This is a design review only. No implementation or reference code was run. Findings below count once each. Cross-references in the coverage table identify the applicable finding.

A = ARCHITECTURE, M = COMPONENT_MATRIX, D = DECISIONS, I = IMPLEMENTATION_PLAN, R = REFERENCE_STUDY. Numbers after filenames refer to lines in the snapshots below. Requirements coverage means design coverage, with runtime verification still pending.

## 1. Requirements coverage

|IDs|Coverage and gaps|
|---|---|
|R-M1, R-M2, R-M3|A §§1–3 and M classify reuse and keep human direction and Herdr. Gate limitations B1–B3.|
|R-A1, R-A2, R-A3, R-A4, R-A5|A §§2,5, SETUP:60–78 and PROGRESS:4–12 cover roles, transport, bootstrap exchange and independence. Re-test new checkouts before dispatch. Authority gap B1.|
|R-D1, R-D2, R-D3, R-D4, R-D5, R-D6, R-D7, R-D8, R-D9, R-D10|A §§4,6 and D-005/007 cover modeling, PyTorch checks, provenance, overlays and Isaac pin. Robotics variants, MARL, learned safety, MuJoCo and transfer lack acceptance examples (M1).|
|C1, C2, C3, C4|M:15–25 classifies context, skills, briefs and dispatch. Scope and loading need checks (M2, M7).|
|C5, C6, C7, C8, C9|M:26–36 and W1–W4 cover methods. Review authority and worktree fallback need correction (B1, M2).|
|C10, C11, C12, C13|M:37–49 covers controls, recovery, contracts and runs. Enforcement and recovery gaps B2, B3, M4, M5.|
|C14, C15, C16, C17|M:50–57 and A §9 cover evaluation, memory, approvals and fixtures. Scientific freeze and fixture timing need work (M1, M6).|
|P1, P2, P3, P4, P5, P6, P7, P8, P9|Reuse, role-based transport, project separation and no extra scheduler are appropriate. Treat named clients as deployment bindings. Evidence and traceability gaps M3, M5.|
|S1, S2, S3, S4|AGENTS safety rules and I:6 protect existing repos and untrusted inputs in principle. Execution order, redaction and staging need explicit controls (M4, M7).|
|S5, S6, S7, S8|AGENTS, A:137–186 and D-011 specify integrity, hardware prohibition and human gates. B1–B3 concern whether these can be relied on.|
|R-Doc1, R-Doc2, R-Doc3, R-Doc4, R-Doc5|All requested documents present. Language policy, unresolved questions and persistent channel decision covered. Citation and status defects M3, N1–N3.|

**M1 · MAJOR — Domain and evaluation acceptance criteria.** R:71,101 recognizes termination, critic leakage and single-agent conversion, but A:137–163 and I:19–23 do not require those tests. R:148 leaves transfer open. Add optional overlay checks for frames, units, joint order and action scaling across humanoid, legged and wheel-legged assets, MARL agent masks and actor information boundaries, termination versus truncation, learned safety constraint violations and matched Isaac/MuJoCo recorded observations. Require offline evidence and human-only hardware handoff. Freeze checkpoint selection, held-out split, exclusions, CI method, seed count and decision rule before tuning. Include one negative fixture for leakage or selection on test data. Keep algorithms in projects.

## 2. Fidelity to the exchange

D-001, D-004, D-005, D-007 and D-009–010 broadly preserve my recommendations. I did change my T001 positions on native artifacts and immediate checking in T002. D-008's human exception is consistent with T002. D-002 omits the live job and manifest linkage (M5). D-006 retains the timing recommendation but drops the trusted snapshot and fallback to human launch (B2).

**M2 · MAJOR — Distinguish the lead's allowlist additions.** D:47–55 implies adoption of my selection. T002 §A proposed three skills. Receiving review and worktrees are lead additions. M:18,35 calls worktrees ADOPT unchanged. At [Superpowers 522986dabe61](https://github.com/obra/superpowers/blob/522986dabe61/skills/using-git-worktrees/SKILL.md#L108), lines 108 and 122 prescribe a gitignore commit and in-place fallback after denial. These conflict with bounded writes and W1 isolation. Attribute the additions, classify worktrees ADAPT, and let only the lead assign an isolated checkout. If unavailable, stop or explicitly serialize in a verified clean checkout. No implicit commits. Test denied creation and scope preservation.

## 3. Correctness and consistency

**M3 · MAJOR — Evidence labels exceed the cited evidence.** R:21–31 lacks systematic per-row classes. R:41–47 omits several revisions or paths. T001 web history entries were cached observations separate from moving source links. M:17,23 marks project-scope installation and v1 as proven although the host lock is global and T000–T002 used bootstrap v0. D:29 claims session proof where R:91 calls restore documented. R:98 provides no enforcement code citation. D:133 describes future gate tests as verification. Add source URL, actual revision, path and class per claim or explicit evidence key. Distinguish source instructions, observed global configuration, untested integration and runtime results. Mark unsupported behavior pending a pinned check. The Skills CLI lock identifies installed skills, not the installer revision.

**N1 · MINOR — Correct paths and factual scope.** R:24,27,30,40 should use clone-relative `skills/subagent-driven-development/references/resuming.md`, `enpire/env/docs/source_provenance.yaml`, `ai_scientist/perform_llm_review.py`, and `mujoco_playground/tasks/agentic/tabletop_v0/AGENT_PROMPT.md` respectively. AI-Scientist-v2 README:26 gives a container as an example of a controlled sandbox. R:55 conflicts with M:66 about MuJoCo skills. R:71 and R:147 should limit absence claims to inspected sources. R:137 should cite D-002 for channel hardening. Preserve the local WXYZ and seed citations, which check out.

**N2 · MINOR — Status and identity.** README:5 and PROGRESS:14–26 say phase 2 is complete while T003 is pending. PROGRESS:5 gives a model suffix I cannot substantiate from this session. Mark review and remediation pending, cite trusted session metadata for exact model or record GPT family only, and require a fresh digest-bound review after revisions.

## 4. Safety and integrity

**B1 · BLOCKING — Worker-writable acceptance and insufficient evidence.** A:93–112 places the original task and apparently the acceptance record in the worker mailbox. A:195–200 uses record presence for recovery. A worker could replace task and digest together or create an apparent acceptance. Clean Git status can coexist with committed changes outside scope. Exit codes being present does not establish success. **Fix** — Retain the issued task digest, base and acceptance in lead-controlled storage outside worker writes. Compare base to submitted tree plus staged, unstaged, untracked and relevant ignored inputs. Validate normalized allowed roots and evidence hashes. Require successful mandatory checks independently verified on the submitted snapshot. Missing, skipped or failing required checks block acceptance. Bind task, outputs, review digest, author families and verdict. Only a matching positive decision closes the task. Test forged acceptance, changed brief, committed out-of-scope edits and stale evidence.

**B2 · BLOCKING — Approval does not identify the actual launch.** D:83–92 and A:137–147 specify a frozen list but no trusted checker location, immutable launch input, resolved command comparison or expiry rule. Writing the manifest after checking leaves actual arguments unbound. An approved evaluator file can still load a changed helper or configuration. A smoke run can also change state before training. **Fix** — Specify a machine-readable approval payload binding project, contract, frozen dependencies, editable paths, command/config constraints, environment, authorization lifetime and budget. Keep checker and approved digest beyond agent modification. Validate the resolved attempt against a sealed snapshot immediately before each smoke, training and evaluation launch. Use that same snapshot for review. Fail closed on drift, missing or expired authority. Until exclusive compute access is demonstrated, keep real budgeted launches human-operated and label automated checks advisory. Test changed arguments, imported helpers, changed checker and post-check edits. Require zero unauthorized starts.

**B3 · BLOCKING — Unsupported isolation and ambiguous hard limits.** A:178–186, D:84–85, M:35, R:85 and README:17 overstate protection. This session also permits temporary writes. SETUP:64–70 observed one denied home path, DNS failure and socket denial. Those probes establish neither absence of devices nor inability to install local packages. A proposed Claude permission template cannot establish a protected approval directory. D:125–131 and AGENTS place human instruction above safety despite S7's unconditional prohibition. **Fix** — State S1–S8 constraints explicitly, with hardware always human-operated. Document measured writable roots, distinguish client policy from OS restrictions, and verify approval storage cannot be modified by either agent. For real runs require an isolated execution environment with no hardware access and no worker launch authority. Use non-actuating configuration checks and inert fixtures. If unverified, restrict agents to offline work.

**M4 · MAJOR — Privacy and approval handling lack a verification step.** M:40 assigns redaction to contract-check, but D:86–90 and I:17 omit it. D:71 and I:15 retain command lines and transcripts. A preflight cannot sanitize future logs. Define allowed public fields and redact before persistence or handoff, including free text, CLI values and paths. Keep sensitive raw artifacts restricted and exclude private recordings by default. Test with synthetic secrets. Assign output checks to evidence collection and drop the unsupported checker promise.

**M5 · MAJOR — Restart can lose the running job or budget.** D:76–79 records PID only after completion, while A:199 expects it during recovery. A:145–147 has no durable reservation or crash-window rule. D-002 equates task and attempt IDs even though one task can include smoke and multiple seeds. Persist unique run IDs linked to the task, reservation and launch intent before submission. Capture job identity and start time immediately on launch. Reconcile unknown submissions by unique run name and host. Hold ambiguous cases for human review. Never reclaim spend or retry on missing PID alone. Include manifest links in results. Extend F-REC-1 to interruption between submit and ID persistence.

## 5. Minimality and missing essentials

**N3 · MINOR — Reduce duplicate records and clarify ownership.** A:3,51–56 describes four research skills plus a fifth coordination skill. A:40 conflicts with lead mailbox writes in a worker checkout. M:54, A:82–84,138,153 and D:43 overlap on scientific decisions. Specify one code writer plus named mailbox writers. Keep the file protocol and templates together, the manifest authoritative for run facts, decisions.md for interpretation and the ledger as an index. Let EXP notes link to those records. Avoid a separate channel installer or service. No P9 violation found.

## 6. Implementation feasibility and order

**M6 · MAJOR — Required fixtures and schemas arrive too late.** I:16–24 uses fixtures before 3.10 defines them, builds the checker before its input schema, and supplies only an adapter skeleton before Phase 4 requires executable F-VER-1. Phase 5 fills the adapter later. Define the approval schema and each negative fixture before its consumer. Provide a minimal executable CPU boundary test with positive and negative controls in 3.9, then separately gate installed-environment verification. Make unavailable live checks explicitly pending. Include the D-006 modified-command and expired-approval tests. Define no-go on any failed blocking fixture, including a harness that rejects every valid task. Keep benchmark results separate from release gates.

**M7 · MAJOR — Bootstrap dependencies and workflow scope.** I:20 needs scientific packages before the installation review in 3.8. I:22 verifies discovery but omits D-004 validator fixtures and M:17 restore testing. I:26 names a 3.9 approval absent from its row. W2:140 calls all of W1 including a human merge before experiment evidence. Add an early dependency inventory and separate human approval for any new third-party execution, verify isolated analysis imports, clean restore, allowlist exclusion and valid/invalid helpers before reliance. Specify what 3.9 approval covers. Use W1 through review only inside W2 and leave merge for a separate human decision after evaluation.

## Reviewed snapshots

The verdict applies only to these SHA-256 values. Any change requires revalidation.

```text
04b12d36f80e94f6d9fa6df4c052c5aaf849cc9b7f3d1431164a0de99232682b  README.md
de739946d97656d96b333f931c7faedc19c415e84e050ba0e02b7010c2d02a21  AGENTS.md
be4c61655714634f5be53b0e0364a707b32708c8c70efb62a920c5f72b71ba97  CLAUDE.md
0990ed21681c918c2d386296a074dc41219889c234de04790785106b861cc0ea  docs/REQUIREMENTS.md
bb2b72614682313de194dfd4940851cf5aa91a29b9da8b1f69c79f1e102b0295  docs/REFERENCE_STUDY.md
1a466377731cefe0f170b129e94b7cc7168c705aab8da2f1cda8a483b0f0bc37  docs/COMPONENT_MATRIX.md
b656a1a65a031fae27d1136f4a7abe384d7c5f97ce9ef3cc5fc50644539aebf5  docs/ARCHITECTURE.md
7c8eff54d5786140beb62fb585e6c905998963b81b60aae56f5212053c829371  docs/IMPLEMENTATION_PLAN.md
9c7428bb0032b0e3a50edbb9e221637bea25940092f34dd62fa56d1fa6b7e6dc  docs/DECISIONS.md
eb5f20e088738e4bb02d905d439a224f4dc59a9b089a18862fd1004224efa06f  docs/PROGRESS.md
3310e33493c11a50001483a91ab3d67f0776025aa85d3c058cb754dc4d67628f  docs/SETUP.md
```
