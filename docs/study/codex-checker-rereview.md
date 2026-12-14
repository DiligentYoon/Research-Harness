# T011 · Step 3.4 re-review and experiment tools

GPT-family review of Claude-family commit `de060833fd614481ae4de81102c78be8e1d5cd4f`. **Present the protected sources for human review with the open items below. Hold installation and live use.** The experiment tools are not ready to certify scientific claims.

The requested suite with a fresh HARNESS_TEST_ROOT ran 79 tests, 74 passed. Five channel integration cases remained pending inside the nested sandbox (F-ACC-1, F-CH-2d, F-CH-3, F-ISO-1 and export-ignore). Suite exit 1. These environment failures are excluded from findings. No installation or protected operations performed.

Gate-1 source digests (SHA-256)

```text
694e312d7ebb4f5cb5c18c12d48210b7e2882eb6f7a66e393d6ead4b6e52eda6  scripts/contract_check.py
8de5bf24b942f800e53f7bdf2b99d01df1b4e451a159c2417119b46ae36afbfe  scripts/research_launch.py
ceee03fef28bd90d89aa394f3484427a84c1895bc16fbb44c7c6b2c1ec3c5ded  docs/PROTECTED_OPS.md
77fa4ea800778daf0c1d060f8c4de6590e99d855cab8bca91954555a655bf6e9  tests/test_contract_check.py
```

## A · T010 dispositions

H = scripts/channel_accept.py, C = scripts/contract_check.py, L = scripts/research_launch.py, P = docs/PROTECTED_OPS.md, G = tests/test_contract_check.py. RESOLVED includes accurately disclosed v1 limitations.

|T010 channel|Verdict|Evidence|
|---|---|---|
|B3|RESOLVED|H:361–380,553–557 checks HEAD, full index and working copy. Tests at tests/test_channel_accept.py:207–225 cover both staged cases.|
|B5|PARTIAL|H:139–154,444–445 checks components before creation. H:106–109 still separates parent validation from path open. Use directory-relative operations if concurrent mailbox mutation is in scope.|
|M3|PARTIAL|H:542–549 verifies target listing and both commit objects, but ignores the returned base tree ID. Rehash b_list against it as for the target.|
|M4|PARTIAL|H:192–195,521–522 validates time and refuses RUN links. H:560–566 still checks supplied evidence only. Require named deliverables through issued checks.|
|New MAJOR|RESOLVED|H:458–479 retries identical delivery and supersedes only after success. Interruption is tested at tests/test_channel_accept.py:226.|
|New MINOR|UNRESOLVED|H:461–465 still requires a null parent for an accepted predecessor. schemas/README.md:21 still allows follow-up parents. Document a separate non-superseding reference.|

|T010 protected tools|Verdict|Evidence|
|---|---|---|
|B1|RESOLVED|C:467–470,532 and L:52–55 use the one validated packet. G:422 tests replacement.|
|B2|RESOLVED|C:285–310,493–503 verifies protected location, modes, tree and commit. P:106 accurately leaves independent review to the lead.|
|B3|RESOLVED|C:533–548 binds the packet digest. L:56–65 prevents accidental reuse within one output root. P:103 discloses the user-controlled claim. No global one-start guarantee.|
|B4|PARTIAL|P:37–38,74–78 prevents accidental ledger reset and checks append under lock. P:84–90 still gives an invalid consume example outside the lock.|
|B5|PARTIAL|P:54–68 adds fresh staging and project namespacing. A mutable staging directory remains between export and privileged copy. Require exclusive human control during transfer and verify the protected copy before use.|
|M1|PARTIAL|C:370–373,452–456,489–491 checks declared kind and named seed slot. G:161–165 permits switching kind with the same executable. P:99 overstates semantic separation.|
|M2|PARTIAL|L:69–72 builds a minimal environment and P:104–105 discloses external imports. L:40–47 still expands builtins inside user slot values after matching. Expand only declared template positions.|
|M3|PARTIAL|C:408–431,474,520–547 checks ledger transitions, file identity and totals. C:96–97 rounds positive sub-milli-hour requests to zero. Require integer milli-hours or reject excess precision.|
|M4|PARTIAL|L:25–37,73–78,103–109 refuses root before local imports and records execution failure. Raw argv is persisted. P:4 should say before local imports, since C:553 checks at main entry.|
|M5|RESOLVED|C:231–282 exports verified blobs and rejects invalid encodings. G:316–343 covers Git parity and attributes.|
|M6|RESOLVED|P:107 states declared-time limits. C:524–537 charges the larger of actual and reserved. Clarify P:100 that an overage blocks only requests exceeding the remaining cap.|
|N1|RESOLVED|G:28–29 uses a rolling expiry.|
|N2|PARTIAL|P:43–46,54–57 selects a version. The outcome procedure still conflicts with exact packet-byte binding, as detailed below.|

**Before protected use.** P:87 includes literal ellipsis in an append command. Copying it would corrupt the ledger. Replace it with a validated complete record and require the same lock for every append, including releases. Test malformed and concurrent finalization without privileges. P:54 needs a valid quoted example repository path. P:63–68 should document staging stability as an assumption. P:96–100 should limit guarantees to validated template slots, declared run kind and recorded totals. Require disjoint train/eval sets and bind each kind to its approved command before claiming held-out isolation. The stated limits on operator discipline, actual environment versions, external imports, separate review, physical GPU time and user-level process isolation are otherwise candid.

## B · Experiment tools and skills

The following findings apply to steps 3.5–3.6. I reproduced the value, omitted-arm, split and redaction cases in memory with synthetic inputs. No real experiment was run.

1. **BLOCKING · F-SCI-1 accepts unsupported numbers.** scripts/exp_audit.py:68–94 compares counts and IDs only for claim-supplied arms. With tests/test_experiment_tools.py:29–46, dropping the new arm from arms returned no reasons. So did changing base values to [0,0] and new values to [1,1], including a score for a crash. Bind the required arms, metric and planned seeds to the approved study. Compare each value by RUN ID to verified evidence, including null outcomes. Reject missing arms, duplicate seeds, invalid numbers and mismatched keys. Test worsened held-out performance explicitly. Keep statistical and claim review separate from structural validation.
2. **BLOCKING · F-REC-1 cannot establish reservation completeness.** scripts/exp_audit.py:53–65,75–80,97–108 reads no protected ledger or launch receipts. A reserved RUN still marked planned disappears from the denominator. A later planned row can also erase a crash. tests/test_experiment_tools.py:62–66 supplies already classified states. Reconcile reservations, releases, packet hashes, launch and failure receipts before auditing. Hold unmatched reservations and reject terminal-state regressions or changed arm/seed identity. Test restart before receipt creation and verify zero retries and releases.
3. **MAJOR · F-SCI-2 conflates selection and evaluation.** scripts/exp_audit.py:90–93 rejected a validation-selected checkpoint evaluated on test data. The ledger template explicitly permits this. Validate split enums, separate training from evaluation, reject training or selection on test and accept an authorized held-out evaluation. Add positive and negative controls to tests/test_experiment_tools.py:57–60.
4. **MAJOR · F-PRIV-1 stops at filter output.** scripts/redact.py:22–29,41–52 left a synthetic JSON api_key value intact and leaked the suffix of a quoted multiword CLI password. L:73–78 persists raw argv before the skill's collection step. tests/test_experiment_tools.py:75–94 never inspects a persisted launch record. Reject secrets in approved arguments, keep sensitive values out of manifests, filter structured fields before serialization and test actual saved artifacts. Preserve restricted originals separately. A best-effort filter cannot certify absence.
5. **MAJOR · Outcome collection breaks packet provenance.** skills/experiment-loop/SKILL.md:14–23 directs updates to outcome while C:467–470,543–545 binds exact original bytes. L:73–78 records intent before exec, so receipt presence alone cannot establish launch. Keep the reserved packet immutable, link a separate outcome by digest, reconcile launch_failed.json and observed job state, and verify artifact hashes. Align the JSONL ledger and decision paths with ARCHITECTURE §§4,8. The ledger should index facts derived from evidence.
6. **MAJOR · Documented commands fail.** skills/research-contract/SKILL.md:13 omits required --project (scripts/draft_approval.py:61–63). skills/experiment-loop/SKILL.md:20 omits required --primary-metric (scripts/exp_audit.py:99–102). The advertised --manifests-root at line 5 is absent from the parser. Correct the examples and run them in fixture tests using the contract-derived metric.
7. **MAJOR · Draft identity and test coverage.** scripts/draft_approval.py:27–44 resolves the requested revision twice. A moving HEAD can mix two trees. Resolve once to a full commit and use C:206–215,248–266 for verified enumeration. tests/test_experiment_tools.py:98–123 checks the draft marker and overlap only. Exercise actual refusal of the unsigned draft and a valid reviewed toy approval. Keep approval status outside the hashed contract to avoid changing the digest after approval (skills/research-contract/templates/CONTRACT.md:3).
8. **MAJOR · Workflow routing.** skills/file-channel/SKILL.md:10–22,30–31 needs an explicit branch for manual research acceptance under D-019. Do not recast research-critical work as ordinary engineering. skills/experiment-loop/SKILL.md:11–24 omits W3 when applicable, paired per-run evaluation, interval-based decisions and independent reconstruction of a number required by ARCHITECTURE:261–271. Add those gates and require a hold when evidence is missing.

The source-review gate is an opportunity for the human to examine these limits. Approval to install, append to protected storage or launch remains separate. Recheck changed digests before installation.

Gate-1 readiness: YES
