```json
{
  "schema": "iteration/1",
  "id": "I<nnn>",
  "campaign": "C<nnn>",
  "status": "designed",
  "motivated_by": [],
  "incumbent_commit": "<40-hex>",
  "candidate_branch": "auto/C<nnn>/I<nnn>",
  "candidate_commit": null,
  "runs": [],
  "metrics": {"primary": ["<from contract §6>"], "diagnostic": []},
  "verdict": null,
  "decision": null,
  "discussions": [],
  "decided_at": null
}
```

# I<nnn> — <short title>

<!-- Sections 1-7 are written BEFORE any run and are not rewritten afterwards.
     A later correction is added as a dated note under the section. -->

## 1. Problem and insight so far
<What the campaign currently knows (cite iterations), and the specific problem this iteration addresses.>

## 2. Hypothesis
<One falsifiable statement: direction and rough size of the effect, and on which metric.>

## 3. Rationale (theoretical or physical)
<Why it should hold: mechanism, derivation (link a math-verification ledger if any), physical argument.>

## 4. Changes
<Code and configuration changes (files under the editable prefixes) and training settings. The commit fills candidate_commit.
Run plan: feasibility study and/or full training, training length, expected duration per run and in total, against the remaining budget.>

## 5. Metrics
- Primary (contract §6, validation split): <names>
- Diagnostic (chosen for this hypothesis, and what each one shows): <name — what it shows>

## 6. Analysis plan
<Which curves, time series or physical quantities, video segments, and comparisons (incumbent, baseline) will test the hypothesis.>

## 7. Predictions and decision criteria
- If supported, expect: <observable outcomes, incl. diagnostics>
- If refuted, expect: <observable outcomes>
- Support criterion: <e.g. primary improves beyond the noise band on all seeds, and guardrails hold>
- Refute criterion: <...>
- Otherwise: inconclusive.

## 8. Runs
<RUN ids, arm, kind, seed, split, --max-s if any, expected vs measured duration, finish state. Failed and interrupted runs included.>

## 9. Results
<Values from outcome records and tool output only. Primary metrics vs incumbent and baseline, with seed spread.>

## 10. Analysis
<Curves, time series, frame sheets (paths), comparisons; the physical or algorithmic explanation.>

## 11. Discussion
<Discussion file(s); points of agreement; disagreements and how each was handled (overruled with reason / adopted / turned into a hypothesis). Or: not discussed, with the reason (replicates a discussed setup: the reused discussion; infrastructure failure; feasibility check only).>

## 12. Decision
- Verdict: supported | refuted | inconclusive | not-tested — <reason against §7>
- Candidate: adopt | reject | park — <reason, by the contract's adoption rule>

## 13. Insight and next step
<What was learned, even if refuted; the next hypothesis or open question.>
