# Gate 1 review package (step 3.4): manifest

Package commit: `f6176f0237d726ea68a015c8fbf993dc6b9b7e32` (2026-12-15). All five files are identical at this commit and at the repository HEAD when the package was built.

| File | Lines | SHA-256 | git blob |
|---|---|---|---|
| `scripts/contract_check.py` | 721 | `b039df635dfc08ac9e106ea74cbe41ba2ef812b5e4fe94325c6dc98225c8a048` | `82e6e9e7aa75f3673f454630e9a449b25672d3fe` |
| `scripts/research_launch.py` | 140 | `29360040b634d2523609bf4c06d825936d3088d2a69f1f998a24b19b64c5bb81` | `f4479c981590f4cf65dd674a234614ce961cf7f8` |
| `tests/test_contract_check.py` | 801 | `3f6addf68c5b1cd3ed794fcfcad1bca90799aec50a19c16ed2600b926f19159c` | `48900bf709c5c2109f840a6207dbe861cfbd322f` |
| `docs/PROTECTED_OPS.md` | 162 | `ab76d989f95d2fc77776d43059d0e1e7881a15a0ff103d233a7240fdeb95aa6d` | `e9da7627aec9632734d6482a270bcc635fad24fa` |
| `docs/review/GATE1_REVIEW.md` | 251 | `e41ba70d86022c8a65b348f73f7d6470ea5f82a4eb2d2c478d10ed0747d9bcfa` | `4ee56aaacad360724572198d56d7518bc9d610d2` |

- **Single archive:** `~/.research-harness/review/gate1-review-f6176f0.tar`, built with `git archive` of exactly these five paths at the package commit. SHA-256 `0724e4236e0cfe9f43d45db65f8d5217a9e9fbead5ea306c3b97744a8cfc8bcf`.
- **Independent verification:**

  ```bash
  cd ~/Repos/Research_harness
  git archive --format=tar --prefix=gate1-review-f6176f0/ f6176f0 scripts/contract_check.py scripts/research_launch.py \
      tests/test_contract_check.py docs/PROTECTED_OPS.md docs/review/GATE1_REVIEW.md | sha256sum   # = archive digest
  for f in scripts/contract_check.py scripts/research_launch.py tests/test_contract_check.py docs/PROTECTED_OPS.md docs/review/GATE1_REVIEW.md; do
    git show f6176f0:$f | sha256sum; done                                                          # = table above
  ```

- **Code identity:** `contract_check.py`, `research_launch.py` and `PROTECTED_OPS.md` are byte-identical to `5179585`, which Codex T016 reviewed ("Ready for human source review: YES").
- **After T016:** only the test file (`2bc132b`) and GATE1_REVIEW.md changed.
- **Codex T017** (`docs/study/codex-gate1-final.md`) independently reviewed those diffs: "Post-T016 fixes resolved: YES", "Ready for human source review: YES". Its one nonblocking diagram MINOR is fixed in `f6176f0`, a document-only change.
- **Status: gate 1 APPROVED by the human on 2026-12-15 (D-024)** for exactly the digests above. Gate 2 (human-run install, PROTECTED_OPS §1) may proceed with these sources only.

## Stage A incremental review package (D-027 rev 3; awaiting human source review)
- **Final archive:** `~/.research-harness/review/stageA-final.tar`, SHA-256 `2cc3e6a5c7b6474a367c9aae649b9b61730cbac88fdb51691d14ecc8d10baa6d` (27 entries). It adds Codex T031 (final diff review: YES, no BLOCKING/MAJOR) to the earlier `stageA-a4ce57c.tar`; the tools are identical. Start with its `INDEX.md`. It contains:
  - the full new sources and the installed v1.0 sources;
  - the diffs versus `f6176f0`;
  - the tests and the run log (161/161 OK);
  - Codex reviews T026–T030;
  - D-027;
  - PROTECTED_OPS (§1b is the replacement install);
  - `SHA256SUMS`.
- **Changed tools only:**
  - `contract_check.py`: `b039df63…a048` → `4f0e9614…db47`
  - `research_launch.py`: `29360040…bb81` → `fb62778c…2f2b`
  - `sealed_entry.py` (new): `32a815d1…31fe`
- Approvals, ledgers and sealed runs are kept. The toy ledger replays with the new checker (`verify-ledger`: ok, 4 runs, none open).
- Status: awaiting human incremental source review; then replacement install by the human (PROTECTED_OPS §1b).
