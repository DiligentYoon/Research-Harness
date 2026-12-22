```json
{
  "schema": "discussion/1",
  "id": "<campaign>-<iteration>-r<k>",
  "iteration": "I<nnn>",
  "round": 1,
  "target_commit": "<40-hex>",
  "target_tree": "<40-hex>",
  "reviewer_family": "<family>",
  "interpretation": "<independent reading of the results>",
  "hypothesis_assessment": "supported | refuted | inconclusive | cannot-tell",
  "expected_vs_actual": "<where results differ from the recorded predictions, and why>",
  "alternative_explanations": ["<...>"],
  "proposals": [{"kind": "reward | algorithm | analysis | experiment", "text": "<what to try and what it would test>"}],
  "next_hypotheses": ["<falsifiable statement>"],
  "disagreements": ["<point and grounds>"],
  "evidence_used": ["<input names actually examined>"]
}
```

<Free-text reasoning: what you looked at and how you reached each point.>
