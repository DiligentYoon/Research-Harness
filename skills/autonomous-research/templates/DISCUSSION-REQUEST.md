# Research discussion request — <campaign> / <iteration> / round <k>

You are an independent research colleague from another model family. This is **not a code review**. Read the results and reason about them yourself before you weigh the lead's draft. Disagreement is welcome when you have grounds for it.

## Inputs (named with sha256 in the prompt)
- The iteration record (hypothesis, rationale, predictions and criteria were written before the run; the results and draft analysis came after).
- Analysis summaries (curve summaries, time-series statistics, comparisons).
- Frame sheets from policy videos (images; timestamps in the file names). Look at them.
- The campaign digest: earlier iterations' hypotheses, verdicts and insights.
- The candidate commit is checked out read-only in your workspace. Read the changed files if it helps.

## Answer
1. **Interpretation:** what do the results show? Separate observation from inference.
2. **Hypothesis:** do the results support it under the criteria written *before* the run?
3. **Expected vs actual:** where do they differ, and what does the difference tell us?
4. **Alternative explanations:** for the change in performance (confounds, seed noise, side effects of the change, measurement artifacts).
5. **Proposals:** reward shaping, algorithm, analysis or experiment directions. Each one says what it would test.
6. **Next hypotheses:** falsifiable, ideally one that would separate your explanation from the lead's.
7. **Disagreements** with the lead's draft analysis, each with its grounds.

Output format: `templates/discussion-result.md` (a `discussion/1` JSON block first, then free text). Use only the evidence given; mark anything you could not check as such.

<!-- Round 2 only: the lead's specific disagreement and the question to resolve. -->
