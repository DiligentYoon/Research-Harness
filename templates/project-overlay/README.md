# Project overlay template

Placeholder files a target repository may copy. The harness reads whatever of them exists; none is required, and nothing here carries real project values. Replace every `<...>` placeholder; delete what the project does not need.

```
AGENTS.section.md   appended to the project's AGENTS.md: commands, pins, environments, invariants, hardware boundary
REVIEW.md           project review rules R-NN, read by cross-model-review from the reviewed commit (D-034)
research/           CONTRACT.md, decisions.md (research work only; skill research-contract)
experiments/        runs/, ledger.jsonl, outcomes/ (research work only; skill experiment-loop)
```

Framework-specific knowledge (version guards, convention and boundary tests with positive and negative controls) lives in the project's own adapter directory and tests, e.g. `adapters/<FRAMEWORK>-<VERSION>/`. The harness defines only the expectation (ARCHITECTURE §10): a guard that blocks on a version mismatch, and CPU tests that fail on a wrong convention.

Editable installs and submodules: code imported from a live checkout is not sealed. A project resolves this before its formal runs rely on sealing (D-023, D-027).
