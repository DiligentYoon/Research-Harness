# T028 — Stage A re-review

Reviewed `8e445f4..7f81530e2a64d3907e1b7df92005b5bd529f12e6`, tree `927b8c7605eda3ef04e635bf83fb41bca5df4e84`, under D-027 rev 3. Reviewer gpt-6.2-sol, GPT family. Author Claude family. Different-family review.

| T027 finding | Disposition | Evidence |
|---|---|---|
| BLOCKING — checked versus imported dependency | PARTIAL | `contract_check.py:389`, `research_launch.py:88–93` and `sealed_entry.py:179–194` now bind each explicit `--dep` to a checked checkout. The integrated test at `tests/test_contract_check.py:928–966` covers a different checkout of the same commit. It clones the unchanged original fixture and does not create a different commit as its docstring claims. The policy still permits a command to omit the AISL-RL `--dep` and list another AISL-RL source as `--allow`. In that case `--check lib` can accept the latter origin without any matching gitlink. Require the Stage A command to bind its AISL-RL import root to the checked checkout and reserve `--allow` for the other approved dependencies. |
| BLOCKING — editable prefix permits a gitlink change | RESOLVED | `contract_check.py:667–674` rejects changed, added and removed gitlinks before considering editable paths. `tests/test_contract_check.py:884–895` tests an editable dependency path and identical-tree replacement commit together. |
| MAJOR — ordinary import origin checks | PARTIAL | `sealed_entry.py:77–125,197–218,244–259` adds suffix and script-directory binding, checks every namespace location and raises for unresolved bound names. It still skips importable names beginning with two underscores at line 82. For example, a sealed `__helper__.py` is unbound and a competing finder can supply the same name elsewhere during an ordinary import. Also, a check-only name receives only preflight validation if unbound. Bind importable names consistently and test a competing finder with a previously omitted name. |
| MAJOR — dependency path coverage | RESOLVED | `contract_check.py:327–336` checks ancestors from the filesystem root. Lines 364–389 compare tracked content and explicitly state the point-in-time stability assumption allowed by rev 3. |
| MAJOR — run-directory setup can diverge from cwd | RESOLVED | `sealed_entry.py:221–241,268–279` compares cwd and run-directory identity, restricts the link to one component and uses the same directory descriptor for the link and imports record. Tests at `tests/test_sealed_entry.py:125–133` cover a different cwd and nested link input. |
| MAJOR — entry installation and version mapping | RESOLVED | `docs/PROTECTED_OPS.md:40–60` pins all three tools. `sealed_entry.py:128–144,253–267` labels snapshot/dependency provenance or distribution metadata and reports unknown when needed. `schemas/README.md:119–126` records both shapes. |

No separate new BLOCKING or MAJOR defect found. The two partials above are residual T027 findings. The requested scope remains the trusted user-managed dependency model. No project code or installed tools were changed.

The stdlib suite ran 155 tests. 150 passed, and the five failures were nested sandbox channel cases.
