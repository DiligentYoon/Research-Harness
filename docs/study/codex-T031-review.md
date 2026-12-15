# T031 — Stage A source review

Reviewed `c7567fe..a4ce57c1a26e2b360239a4feb7769ce74797b597`, tree `031656803928f2f193436b08c373c02e41085af2`, under D-027 rev 3. Reviewer gpt-6.2-sol (GPT), author Claude, different-family.

**T030 MAJOR — RESOLVED.** `scripts/sealed_entry.py:185–194,203–211` confines dependency name discovery to the declared `--dep` roots, which must belong to a verified checkout. The `docs/json.py` control outside those roots now exits 0 (`tests/test_sealed_entry.py:177–181`).

**New findings.** No BLOCKING or MAJOR regression or violation of the protected-tool safety rules in the reviewed diff. The entry rejects a declared root with no importable top-level names (`scripts/sealed_entry.py:185–194`). The approval reviewer verifies the actual import root and keeps gitlink dependencies out of `--allow` (`docs/PROTECTED_OPS.md:61–63`).

All 18 sealed-entry tests passed. The full suite passed 156 of 161, with the same five nested channel sandbox failures as T030.

Ready for human incremental source review: YES
