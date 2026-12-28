```json
{
  "schema": "discussion/1",
  "id": "<subject label>-r<k>",
  "iteration": "<subject label from the request>",
  "round": 1,
  "target_commit": "<40-hex>",
  "target_tree": "<40-hex>",
  "reviewer_family": "<family>",
  "interpretation": "<independent reading of the evidence>",
  "hypothesis_assessment": "supported | refuted | inconclusive | cannot-tell | not-applicable",
  "expected_vs_actual": "<where results differ from the recorded predictions, and why; or where a design or derivation departs from its claim>",
  "alternative_explanations": ["<...>"],
  "proposals": [{"kind": "reward | algorithm | analysis | experiment | math | direction", "text": "<what to try and what it would test>"}],
  "next_hypotheses": ["<falsifiable statement>"],
  "disagreements": ["<point and grounds>"],
  "evidence_used": ["<input names actually examined>"]
}
```

<Free-text reasoning: what you looked at and how you reached each point.>
