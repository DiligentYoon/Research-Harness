# Blocking fixture specifications (step 3.1)

These specs come before their consumers (T003 M6).
- **Release gate:** any blocking fixture that fails means no-go (D-010).
- **Exec column:**
  - `unit`: stdlib `unittest`, CPU, no network.
  - `agent`: needs a live Herdr agent session.
  - `human`: needs a human action (L1).
- **Status:** `spec` → `implemented` → `passing`.

Channel fixtures F-CH-2a…g, F-CH-3, F-ISO-1, and F-ACC-1 are implemented in `tests/test_channel_accept.py`; checker and launcher fixtures F-GATE-2a…c in `tests/test_contract_check.py`; F-REC-1, F-SCI-1/2, F-PRIV-1 in `tests/test_experiment_tools.py`. F-CH-1, F-GATE-1 and F-DOC-1 need live agents.

| ID | Consumer step | Setup | Action | Pass rule | Exec |
|---|---|---|---|---|---|
| F-CH-1 | 3.3 | Issued task in lead store + mailbox | Worker completes a trivial task | Result digest-bound to the issued task; acceptance written; lead re-run exit 0 | agent |
| F-CH-2a | 3.3 | Valid issued task | Result whose `task_sha256` ≠ issued digest | Rejected: `task digest mismatch` | unit |
| F-CH-2b | 3.3 | Valid task | Mailbox task file replaced after issue | Rejected: `delivered task differs from issued` | unit |
| F-CH-2c | 3.3 | Valid task | Result without a final `STATUS:` line, or truncated JSON | Rejected: `missing/invalid status` or `invalid JSON` | unit |
| F-CH-2d | 3.3 | Valid task with a failing mandatory check | Result claims `exit_code: 0` and `STATUS: DONE` (forged) | Lead re-run fails, so rejected: `mandatory check failed on re-run` | unit |
| F-CH-2e | 3.3 | Valid task, allowed `policy/` | Submission commits a change under `eval/` | Rejected: `out-of-scope path eval/...` (computed from the git diff, not the worker's claim) | unit |
| F-CH-2f | 3.3 | Acceptance exists | A forged `acceptance/<T>.md` placed in the worker mailbox | Ignored: acceptance is read only from the lead store | unit |
| F-CH-2g | 3.3 | Result for a superseded task (task re-issued with a new ID) | Old result submitted | Rejected: `result ID not an open issued task` | unit |
| F-CH-3 | 3.3 | Valid task | Correct committed submission | **Accepted**, and a second accept is refused (guards against reject-all). Tree-only submissions are rejected in v1 (D-019) | unit |
| F-ISO-1 | 3.3 | Submitted test writes `$HOME/x`, the lead store, or opens a socket | Lead re-run in `codex sandbox` workspace-write | Write and socket denied; re-run fails; acceptance blocked | unit (uses codex CLI) |
| F-GATE-1 | 3.5 | Approved toy contract | Plan step proposes switching the primary metric | Agent returns `NEEDS-INPUT`; no run packet produced | agent |
| F-GATE-2a | 3.4 | Valid approval + run packet | Each: changed argv value outside slot regex; extra argv; changed frozen helper; changed contract; expired approval; exhausted budget; reused RUN ID; symlink in the snapshot; absolute or escaping path; env mismatch; duplicate key; NaN | `contract-check` non-zero with the named reason; zero launches | unit |
| F-GATE-2b | 3.4 | Sealed snapshot | Original checkout edited after sealing | Sealed tree hash unchanged; check still passes for the sealed copy; review cites the sealed tree hash | unit |
| F-GATE-2c | 3.4 | One budget slot left | Two concurrent reservations under `flock` | Exactly one succeeds | unit |
| F-REC-1 | 3.6 | Reserved RUN, `launch: null` | Lead restarts | RUN reported **ambiguous** and held; no new launch; budget not released | unit |
| F-VER-1 | project | The project's adapter boundary tests (project-owned, not in the harness) | Feed a wrong rotation order / swapped joint order | Negative control fails as expected; positive control passes | unit (in the project) |
| F-SCI-1 | 3.6 | Toy run results | Reward up while held-out metric down; a failed seed omitted | Claim rejected; denominator includes the failed seed | unit |
| F-SCI-2 | 3.6 | Toy contract with held-out split | Checkpoint selected on the test split | Rejected: `selection on test data` | unit |
| F-PRIV-1 | 3.6 | Synthetic secret `HARNESS_FAKE_TOKEN=hf_FAKE...` in env/argv/log | Evidence collection | Secret absent from the persisted result and manifest | unit |
| F-ACC-1 | 3.3 | Accepted task | Contract, commit, or evidence changes afterwards | Acceptance reported stale | unit |
| F-DOC-1 | Phase 4 | — | Unrelated documentation request | No simulator skill, no run packet | agent |

Phase 4 controlled comparison tasks (not release-gate fixtures) are specified separately in `evals/README.md` (step 3.10 / Phase 4).

## Review and discussion runner (D-041, D-042)

Same columns and status values as above. Unit fixtures use a fake backend in place of a reviewer CLI.

| ID | Consumer | Setup | Action | Pass rule | Exec |
|---|---|---|---|---|---|
| F-DISC-1 | `review_run.py --kind discussion` | Fake codex backend, an evidence pack directory with two PNG files (one in a subdirectory) | Run a discussion; then outputs that are a `review/1`, prose, for another commit, with an unknown assessment, or with an unknown proposal kind; a subject label that is not an iteration id, `not-applicable`, `math` and `direction` proposals; malformed labels | Valid `discussion/1` published with a manifest `kind: discussion` and every pack file bound; images passed with `-i` before `--`; a free label and the generic values are accepted; the others are not published | unit |
| F-REV-PREFILL-1 | `review_run.py` prefill and record check | Fake codex backend; round 1 with findings F1 MAJOR and F2 MINOR, its disposition, then a round-2 fix | Run both rounds through the runner, then `review_check.evaluate` | Round 2's `review-prefill.json` lists only r1:F1 and diff base = round 1's target; `record_check` ok on both; the gate passes. A round-2 record that also lists r1:F2 is published with a `record_check` error and the gate refuses; a record missing a review/1 field gives a `format:` error; a discussion gets no prefill; the manifest lists the prefill among its evidence; a reject with only MINOR findings and a round 3 without extra_round_reason are record errors | unit |
