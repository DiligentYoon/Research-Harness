# T030 — Stage A source review

Reviewed `ddb7890..c7567fe6b624ac2579c10d5a64f329e8bf8ed803`, tree `c670aa618e4551228e295a4fb8fe6acb61142939`, under D-027 rev 3. Reviewer gpt-6.2-sol (GPT), author Claude, different-family.

| T029 finding | Disposition | Evidence |
|---|---|---|
| Checked dependency versus imported dependency | PARTIAL | `scripts/sealed_entry.py:190–192,201–213` now binds the discovered `lib` from `<checkout>/src` to the verified checkout when `--dep` names only its assets directory. The launch still accepts any descendant as its required `--dep`, and `setdefault` preserves an existing binding without checking it against the verified checkout. The code still lacks an explicit binding between the dependency's approved import root and its required names. |
| Namespace spanning two approved roots | RESOLVED | `scripts/sealed_entry.py:270–275,293–299` handles an empty common-root list with `Refuse` and exit 3. `tests/test_sealed_entry.py:175–182` checks the diagnostic and absence of a traceback. |

**NEW MAJOR — Scanning non-import directories can refuse a valid launch.** `scripts/sealed_entry.py:207–216` treats every immediate directory of a checked checkout as an import root for name discovery. With the normal `--dep <checkout>/src` fixture, adding an inert `<checkout>/docs/json.py` changed exit 0 to exit 3 because the entry had already imported stdlib `json` at line 51. The documentation directory was outside the approved import roots. Limit name discovery to explicitly declared import roots tied to the verified checkout and check the required names there.

All 17 sealed-entry tests passed. The full suite passed 155 of 160, with five nested channel sandbox failures. The temporary documentation-file control reproduced the new refusal.

Ready for human incremental source review: NO
