# T029 — Stage A re-review

Reviewed `7f81530..ddb7890f09d959af0ac6645cf9cc56ac9b0f61d2`, tree `d8f6bac36a89a8d65de3c12afba0f31f98b1169d`, under D-027 rev 3. Reviewer gpt-6.2-sol, GPT family. Author Claude family. Different-family review.

| T028 partial | Disposition | Evidence |
|---|---|---|
| Checked versus imported dependency | PARTIAL | `scripts/sealed_entry.py:184–194` rejects omission of every `--dep` for a checked checkout. The integrated fixture now creates a distinct commit (`tests/test_contract_check.py:928–936`). But any descendant satisfies the test. A command that names a checked checkout's asset directory as `--dep` can still resolve `lib` via `--allow` from a second checkout. A preflight binding then only preserves that wrong origin. Require the Stage A dependency's actual import root and validate its required module origins against the checked checkout. |
| Ordinary import origins | RESOLVED for the two cited gaps | `scripts/sealed_entry.py:77–97,258–266` discovers `__helper__` and binds a check-only name for later imports. `tests/test_sealed_entry.py:140–159` verifies both through competing finders. The new namespace edge case is below. |

**NEW MAJOR — A namespace spanning two approved roots aborts with an uncaught exception.** At `scripts/sealed_entry.py:258–265`, both locations of an unbound namespace can pass the per-location allowlist while no single root contains both. The new `max()` over common roots then raises `ValueError`, which `main()` at 287 does not catch. The earlier preflight accepted these approved portions. Define explicit behavior for this case. Either bind every approved portion and recheck at import time, or reject multi-root namespaces with `Refuse` and a clear diagnostic. Test a namespace with both portions approved. An in-memory path comparison confirmed the empty common-root case.

The suite ran 158 tests. 153 passed, with five nested sandbox channel failures. The reviewed script and test files match the target commit. No project or installed tools were changed.

Ready for human incremental source review: NO
