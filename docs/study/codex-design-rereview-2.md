# T006 · Revision 3 design re-review

**Ready for the human approval gate — YES, for staged Phase 3 work under human-only D-012.** This recommendation grants no installation, launch or deployment permission. Keep the separate approvals in the implementation plan. No new issue blocks presenting the design. Resolve the major items below before activating the affected component.

GPT-family reviewer, Claude-family author. Scope is the twelve digests below. This is a document review. Host results are reported evidence and Phase 3 controls remain unimplemented. A = ARCHITECTURE, I = IMPLEMENTATION_PLAN, R = REFERENCE_STUDY, C = COMPONENT_MATRIX.

## Open findings

|ID|Verdict|Basis and outstanding action|
|---|---|---|
|B1|RESOLVED|A:126–138 requires issued identity, DONE, scope and evidence checks, positive review when required and a separate result-bound verdict. Include the result ID explicitly in the 3.1 schema.|
|B2|RESOLVED|A:159–203 binds the base, dependencies, resolved run and separate read-only source to a human launch. Verify the exported tree against the reviewed tree before execution.|
|B3|PARTIAL|A:42 and SETUP narrow the socket observation, but A:49 still asserts all sockets blocked. Delete that inference. Mark robot connectivity unknown. T004 observed device names inside the sandbox only. Verify actual store protections in 3.3–3.4.|
|M3|PARTIAL|R:98 qualifies enforcement. R:21–31 still lacks consistent evidence labels and R:45–46 lacks pinned paths. Add source keys or label unverified claims.|
|N1|RESOLVED|R:55,71,147 now scope the searches correctly. Carry the same qualification into C:69.|
|V1|PARTIAL|A:171–196 supplies all four inputs and rejects reused IDs. One sudo invocation does not serialize concurrent reservations. Add a project-wide lock across recheck and durable reservation, with a two-request last-slot test before 3.4 installation.|
|V2|RESOLVED|A:130–135 and D-014 move reruns into a disposable sandbox and leave simulator evidence to humans. I:22 gates adoption on F-ISO-1. Its write probes do not establish read confidentiality.|
|V3|RESOLVED|I:13 explicitly uses v0 with manual review until channel and isolation fixtures pass.|
|V4|RESOLVED|A:160 and D-015 choose strict JSON with duplicate rejection. Include nonfinite-number rejection in parser tests.|
|V5|RESOLVED|AGENTS:3 and A:105 point to 3.2 and 3.9 respectively.|

## New findings

- **MAJOR · Privileged staging (A:190–196, I:23).** The wrapper handles a project-controlled archive and packet before dropping privileges. Specify a narrow privileged boundary before installation. Prepare repository exports without elevated privileges, validate contained regular-file paths and reviewed content in protected staging, and reserve under trusted paths only. Pin both executables. Test malformed input, read-only source, output separation and unprivileged execution in a disposable environment before human installation.
- **MAJOR · Commit prerequisite (A:119,131, I:48).** A tree-only submission cannot supply the fresh clone of a submitted commit when the lead waits until after acceptance to commit. Materialize a temporary candidate commit from the scoped submission before reruns, verify identical tree hashes and defer integration until acceptance. Exercise the no-worker-commit case in F-CH-3.
- **MINOR · Fixture outcome (A:286).** Split invalid inputs, which must be refused, from edits to the original checkout after sealing, which may leave a valid sealed run unaffected. Require the reviewed tree hash in the latter test.
- **MINOR · Revision labels.** README:5 still awaits T005. A:1, I:1 and the PROGRESS phase heading still say revision 2. Identify revision 3 and T006 consistently and distinguish proposed fixes from verified results.

## Risks requiring explicit human acceptance

1. Human launch discipline remains necessary. The wrapper cannot prevent a separate direct launch. Keep lead-operated runs out of this approval. Hardware stays human-only.
2. Privileged installation and protected budget recovery require operator review and maintenance. Ambiguous runs may hold budget until reconciled. A reservation alone does not cap actual GPU time.
3. The lead retains user-level authority. Sandbox probes cover specific operations. Device isolation, other sockets and confidentiality of readable files remain unverified. Use a secret-free test environment and keep private artifacts restricted. Redaction can miss sensitive content.
4. Skill restore, sandbox profile behavior and live Isaac Lab compatibility remain conditional on later tests. Failed blocking fixtures stop release. A pending live check leaves simulator readiness unverified.

## SHA-256 scope

```text
870afa812b310e4f21c91ef713bfd9ad0fa32b2f0cfd8a7b25868b46dcc41924  README.md
214894b05502803367076e1745b86a1f69ec58d0971014fe7c34f8d87917cadd  AGENTS.md
be4c61655714634f5be53b0e0364a707b32708c8c70efb62a920c5f72b71ba97  CLAUDE.md
0990ed21681c918c2d386296a074dc41219889c234de04790785106b861cc0ea  docs/REQUIREMENTS.md
d0058d449f7a160734b9ed682c2f292c43b214daa61eeb9cf0659e48e54b4790  docs/REFERENCE_STUDY.md
3ceda628d2242e469b7fbb4ca378a5658f7e64d44d03884e567047532c04a401  docs/COMPONENT_MATRIX.md
e3322d45c89d16067b9a0036bb309621473205682be9f1f025d6a5b4ebb5711e  docs/ARCHITECTURE.md
22c3060b1de987699e6e00bf5f3e7e21d912d2c6301276d299815bcd06a872a0  docs/IMPLEMENTATION_PLAN.md
827097aec6ca2fea9122000551ce6b39e231ea020bc46656a77c5e449f60b14d  docs/DECISIONS.md
732289f81df733592c2a7b514c1c02886f2cfc6e8e084fd003f3ad13d81444ad  docs/PROGRESS.md
66ba73349639d6d9882c28a47707880a34a4a3f3b2821f696873ec37926f1ba5  docs/SETUP.md
8d89d92291093e08ae56ff5f7a4a055fff20ed5af5534604bce4cef50f4d6f5b  docs/study/claude-t003-response.md
```
