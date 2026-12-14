# T005 · Revision 2 re-review

**Ready for the human approval gate? No.** GPT-family review of Claude-family design. All three original blockers remain partial. This assesses the design, without running reference code. A = ARCHITECTURE, I = IMPLEMENTATION_PLAN, R = REFERENCE_STUDY, D = DECISIONS.

## T003 dispositions

|ID|Verdict|Reason and remaining correction|
|---|---|---|
|B1|PARTIAL|A:103–128 moves authority out of the mailbox and adds scope checks. Also require result ID and task hash to match issuance, terminal DONE, explicit positive review when required, and bind the result digest. Reject stale results and negative reviews even when tests pass.|
|B2|PARTIAL|A:149–179 adds human launches and frozen helpers. A clean checkout remains mutable. Bind an approved base tree and actual launch inputs to a read-only snapshot, isolate outputs, and verify reviewed identity at launch. See V1.|
|B3|PARTIAL|Safety precedence and human operation improved. A:39–50, SETUP and the response map overgeneralize T004. Default IPv4 stream creation failed. Other families were not exhaustively tested. A home-path denial does not verify the future store. R:85 still omits /tmp. State observed scope and verify actual store and parent permissions at setup.|
|M1|RESOLVED|A:200–216,237–245 adds evaluation freezes, domain checks and a leakage fixture.|
|M2|RESOLVED|D-003, matrix C9 and A:191–193 attribute additions and override both unsafe fallbacks.|
|M3|PARTIAL|Matrix distinguishes v0/v1 and global/project evidence. R:21–31,41–47 still lack consistent classes or source pins and paths. Cite enforcement code for R:98 or mark it unverified.|
|M4|RESOLVED|A:247–250 and D-013 assign pre-storage redaction, restrict raw recordings and require synthetic testing.|
|M5|RESOLVED|D-005 and A:175–185 distinguish RUN from TASK, reserve before launch, capture identity and hold ambiguous starts. Budget validation remains under V1.|
|M6|RESOLVED|I:17–35 puts specifications first, adds executable CPU controls and separates the release gate from benchmarking.|
|M7|RESOLVED|I:17,26–27 adds dependency approval, restore and validator tests. A:209 removes premature merge.|
|N1|PARTIAL|Paths and D-002 pointer fixed. Reconcile R:55 with R:147 on MuJoCo skills and scope R:71 to the inspected sources.|
|N2|RESOLVED|README and PROGRESS mark review pending and distinguish UI identity from family.|
|N3|RESOLVED|A:61–77 separates code and mailbox writers, run facts, interpretations and index.|

## New revision 2 issues

- **V1 · BLOCKING — Checker inputs cannot support F-GATE-2.** A:161–176,260 gives the checker only approval and snapshot. The exact command is in a separate packet. Prior reservations, consumption and baseline for allowed edits are unspecified. Pass the resolved RUN packet and trusted budget state explicitly, serialize reservations and reject reused IDs. Bind the verified argument vector and environment to the human launch. A completed check cannot detect a later edit. Test immutable inputs or a fresh verification at execution.
- **V2 · BLOCKING — Lead reruns inherit lead authority.** A:39–40,71–72,125 requires the unsandboxed lead to run submitted checks. Even an issued test command may execute worker-authored code with write access to acceptance records. Use an isolated offline test context without lead-store writes, secrets, hardware or launch authority. Verify with a harmless denied-write fixture. For human-only checks require independent validation of human-run evidence instead of agent execution.
- **V3 · MAJOR — Bootstrap circularity.** I:7,17–20 requires v1 acceptance before the schemas and store exist. Use v0 plus manual digest-bound review for 3.0–3.3 and activate v1 after F-CH-1 through 3 pass.
- **V4 · MAJOR — Approval format unspecified for the parser.** A:86,94,150 and I:17,21 pair YAML with a standard-library Python checker. Choose strict JSON with duplicate-key rejection or explicitly approve and pin a safe YAML parser and its trusted runtime.
- **V5 · MINOR — Stale step references.** Change A:101 from 3.3 to 3.9 and AGENTS.md bootstrap finalization from 3.1 to 3.2 per I:19,26.

## Human decisions after remediation

Retain human-only simulator, GPU and budgeted launches. D-012's proposed lead-operated alternative would require a separate reviewed decision. Explicitly accept the operational burden of protected installation and manual launches, reliance on the operator following the checked packet, unverified device isolation, possible redaction misses and pending live simulator validation. Agent hardware operation remains prohibited. Re-review changed digests before approval.

## SHA-256 scope

```text
870afa812b310e4f21c91ef713bfd9ad0fa32b2f0cfd8a7b25868b46dcc41924  README.md
9c2e418724ef05fded8f6617d50fd795f04a7cb03f95864ca89d137c478bb5af  AGENTS.md
be4c61655714634f5be53b0e0364a707b32708c8c70efb62a920c5f72b71ba97  CLAUDE.md
0990ed21681c918c2d386296a074dc41219889c234de04790785106b861cc0ea  docs/REQUIREMENTS.md
7829f61e6a87b5c5f99750a5825d895180a242d553fde5d3fdca5d4861d4ac31  docs/REFERENCE_STUDY.md
36abed895c84095664149143d68a9612cb69116bc4755d559d68de0343aa8386  docs/COMPONENT_MATRIX.md
353368afc0718181c77e5f789061d7210680e3258ecf3b7ab281e4f3386a50d7  docs/ARCHITECTURE.md
de4d233caf519f81586836c2c501e721674249e04f5311382a2f5b5facb8d875  docs/IMPLEMENTATION_PLAN.md
78ee850dcbc955411af254c4f0bccf26d0e3098692d5a5cfaa349f481eeeea57  docs/DECISIONS.md
96bd80b43c16733da3541a1e700a44b84a1ba77a0ce29159d52971e0c3f6a55f  docs/PROGRESS.md
744f5077a111b88903026672810f8151f9f8cd8917e339468a9cbce56f8456d3  docs/SETUP.md
9c3ff8e90180df0bcc770e925a81a8fa66b867f0c44ab60428036c7834255cc3  docs/study/claude-t003-response.md
```
