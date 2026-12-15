# T016 — Gate 1 re-review

**Ready for human source review.** The three T015 defects are resolved. The packet checker now compares the digest, task and commit against one captured packet, the launcher closes its directory descriptor if startup logging fails, and the seal fixture exercises the complete publication command. The package has minor diagram and citation errors. These do not block source review.

Reviewer gpt-6.2-sol (Codex, GPT family), author Claude family, different-family review. Source delta `2211076ceec7276d8f4506121739dc74f2341243..5179585bd1128ee977b97fda332add6ac088dbd8`, target tree `09e4f1b2ae69423f5d8be86ee19288a120e9c3ea`. Reviewed `docs/review/GATE1_REVIEW.md` at `156c45b64c81c1f818ed03f82fe452873b0d0808`, package SHA-256 `a8f2a75d72d5a984ced10d3588306f9056154312db2e15f8e5c27adb80917c08`. The package's four inventory rows match the source commit's line counts, SHA-256 values and Git blobs.

## A. T015 dispositions

| T015 finding | Disposition | Evidence |
|---|---|---|
| Metadata comparison might use bytes different from the digest check | RESOLVED | `scripts/contract_check.py:529–539` checks the digest and decodes the same retained bytes before comparing task and commit. `docs/PROTECTED_OPS.md:82–85,112–113` removes the separate packet read and supplies all three expected values. |
| Startup logging could skip descriptor cleanup | RESOLVED | `scripts/research_launch.py:120–135` includes the status print and flush in the cleanup scope. An injected flush failure returned 127, closed the descriptor and did not call `fchdir`. |
| Seal fixture reconstructed publication and missed first-gate behavior | RESOLVED | `tests/test_contract_check.py:565–576,630–647` extracts the complete publish line and injects the first and final probe outcomes separately. The package correctly discloses the omitted chown. Reverting to the old inline test in the unprivileged fixture produced an assertion failure with no extraction error. |

## B and C. Findings

### MINOR — Force normalization to change a mode in the final-gate test

`tests/test_contract_check.py:586–590,639–647`, `docs/review/GATE1_REVIEW.md:159`. The final gate fixture proves publication stops when the verification probe reports an entry. Its 0644 assertion does not always prove that normalization ran first. On a host with umask 022, the file can already start at 0644, so the assertion can pass even if its chmod step is skipped. Set the file to 0666 before the probe, as the first-gate test does, and assert that it reaches 0644 while the RUN directory stays private.

### MINOR — The execution diagram and launcher anchors lag the source

`docs/review/GATE1_REVIEW.md:58–61,109,112`, `scripts/contract_check.py:684–687`, `scripts/research_launch.py:69,86–88,110–112`. The flow diagram lists only the expected digest for reserve and launch. An operator following those callouts would omit two required arguments and hit argparse, though §3 of PROTECTED_OPS and the decision table already give the complete inputs. The exclusive mkdir cite points to the preceding containment refusal, and the launch environment cite points to the user lookup. Show all three expected arguments or refer to the shared argument array. Move the citations to launcher line 69 and lines 86–88.

## Verification

Both user-facing CLIs require the digest, task and commit and use the shared argument validators. The checker compares them for each packet-check phase, including finalization. Export and ledger verification use their own subcommands and do not need these fields. PROTECTED_OPS still checks that the supplied commit names the reported tree before export. The later checker verifies the commit object and sealed tree against the decoded packet. The package correctly distinguishes equality to supplied inputs from the operator's responsibility for their provenance.

The twin-commit test first accepts the original packet, then confirms the distinct commit on the identical tree is accepted when expected and refused when the original commit is expected, even with the twin packet's matching digest. A separate launcher check with a valid reservation confirmed that either wrong expected field produces a refusal before any run directory is created. The four Seal tests run the intended unprivileged command slice, with an exit-status injection at the first inspection and an output injection at the final gate.

The requested run found 108 tests, matching the reported split of 65 checker/launcher, 35 channel and 8 experiment tools. All 65 checker/launcher tests passed and 103 tests passed overall. The five failures were the nested-sandbox channel cases excluded by T016. The CPU adapter suite passed 10/10, and all five Bash blocks passed syntax checks. The reported lead-host suite remains attributed to the lead.

Gate-1 package accurate: NO
Ready for human source review: YES
