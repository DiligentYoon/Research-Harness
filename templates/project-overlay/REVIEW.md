# Review Rules — <PROJECT>

Project-specific invariants a reviewer must check. The harness reads this file from the reviewed commit; its rules belong to this project. Findings cite a rule as `[R-NN]`. Never renumber a rule; retire it instead.

The harness reads only the lines between the two marker comments below. Headings, lists, code and rule-like text anywhere else are prose for people and never count as rules. The marker text is reserved: keep each marker exactly as written, once, on its own line, and do not repeat or vary it anywhere else in this file, not even in prose or examples. Inside the region, every non-blank line is one rule with four non-empty fields separated by `|`: ID, scope, invariant, how to verify. A missing, repeated, changed or reversed marker, a malformed line, a repeated ID or an empty region makes the review gate refuse.

<!-- HARNESS-REVIEW-RULES-BEGIN -->
R-01 | <paths or components> | <INVARIANT> | <VERIFICATION COMMAND or what to read>

R-02 | <...> | <...> | <...>
<!-- HARNESS-REVIEW-RULES-END -->

## Notes
<Why each rule matters: the RISK SURFACE and the failure it prevents.>
