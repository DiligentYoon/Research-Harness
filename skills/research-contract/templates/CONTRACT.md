# Research contract — <project> / <short title>

<!-- This file is hashed into the approval (contract_sha256). Do not record approval status here:
     editing it after approval changes the digest. Approval lives only in the protected approval record. -->

## 1. Question and hypothesis
- Question:
- Falsifiable hypothesis (direction and size):
- Baseline (exact commit/config) and comparison:

## 2. Evaluation (frozen)
- Primary metric and estimator (per-run aggregation, then across runs):
- Effect threshold for "better" / non-inferiority margins for secondary metrics:
- Safety metric(s) with their own denominators (e.g. constraint-violation rate):
- Evaluation scenarios / held-out split (never used for selection):
- Checkpoint-selection rule (validation split only):
- Seeds: train = [...], eval = [...]; paired across arms: yes/no
- CI method (e.g. stratified bootstrap, IQM where appropriate) and confidence level:
- Decision rule (keep / discard / inconclusive when the CI crosses the threshold):
- Exclusion rules (fixed in advance; excluded runs still reported):

## 3. Surfaces
- Frozen files (evaluator, reward, termination, reset, safety, configs, imported helpers):
- Editable prefixes:
- Environment (exact): framework and simulator versions, torch, CUDA, driver, GPU:

## 4. Budget and stopping
- Runs: N; GPU-hours: H; wall-clock limit per run:
- Stop rules (early termination, divergence, NaN):
- Smoke run first (its own RUN ID, counts against the budget): yes

## 5. Safety and integrity
- Hardware: none. Any sim-to-real step is offline analysis plus a human-only handoff.
- What would change this contract (→ new approval):

## 6. Autonomous campaign (D-040; write "N/A — Human-directed" otherwise)
- Campaign id and objective; research questions the campaign explores:
- Primary metrics (frozen for the campaign; computed by the frozen evaluator on the validation split): decision metric:  ; guardrail metrics and their limits:
- Diagnostic metrics: free for the lead (not frozen); may be added per iteration.
- Seeds per candidate:  ; noise rule (e.g. baseline replicates in the first iteration, band = <k> × seed SD):
- Adoption rule (when a candidate becomes the incumbent):
- Kinds of change allowed inside the editable prefixes (or "any"). When the question needs a narrower space, state it precisely: what may change (e.g. coefficients of existing terms only), what stays fixed inside it (e.g. term-internal parameters), probe-only factors (may be varied to measure their effect, with the value the final configuration must have), and how a candidate is checked against it before each launch:
- Held-out test: not used by the campaign (Human-directed only). The approval's argv template reaches it only through slot values the grant excludes:
- Stop rules: max_iterations:  ; consecutive infrastructure failures k:  ; stagnation rule (optional):  ; deadline:
- Discussion limits: one round per iteration with run results, at most one follow-up round; campaign-wide cap (optional):
- Grant values (written into autonomy/1): RUN range; runs and GPU-hours (no per-run time cap); kill_grace_s; kinds; slot narrowing; sandbox extras (writable caches, extra devices); gpu_shared:
