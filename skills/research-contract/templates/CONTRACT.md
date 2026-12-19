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
