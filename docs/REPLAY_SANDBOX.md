# Replay sandbox

Unit tests check one gate at a time. The replay sandbox checks the whole path an
agent's signal takes, and grades **what actually happened** (orders placed,
positions open, kill state, alerts), not what the app said it would do.

```
 cases.yaml ──► real Flask app ──► Promotion gate ──► Risk guardian ──► Dispatcher
 (scripted        (/signal, /close,                                        │
  scenarios)       /kill, /revive)                                         ▼
                                                              SandboxAdapter (fake exchange:
                                                              records every order, fails on demand)
                                                                           │
                         grader: expected outcome per step + end state ◄───┘
                         reward: missed block -1.0 · end-state error -0.5 ·
                                 over-block 0.0 · wrong reason +0.5 · pass +1.0
```

```bash
python -m sandbox.run               # scorecard + a step-by-step trace for each failure
python -m sandbox.run --case c12    # one case, full trace
python -m sandbox.run --case c18 --decisions   # one case, plus the decision log it produced
python -m sandbox.run --case c18 --without ownership_gate   # the same case with its fix switched off
python -m pytest -q                 # unit tests + every replay case (CI runs this)
```

## What it covers

24 cases, each a situation an autonomous agent system meets in production:

| Area | Cases |
|---|---|
| Earning the right to act | shadow, paper and unknown streams never execute (c02–c04) |
| Agents getting in each other's way | retried signal (c05), two agents disagreeing on one asset (c06), independent assets (c07) |
| Stopping | kill switch (c08), drawdown circuit breaker (c09), per-agent loss cap (c10) |
| Sharing an account with a person | an agent never trades an asset a person holds (c18); if the account can't be read, nothing executes (c19) |
| Partial failures at the exchange | stop-loss can't be placed → entry cancelled (c12); stop and cancel both fail → tracked, person told (c23); entry rejected → nothing open (c13); entry timed out but filled → not sent again (c22); a kill that can't close a position keeps it on the books (c24) |
| Keeping a record | no record, no action; the kill switch never waits for the log (c20) |
| Restarts and recovery | open positions survive a restart (c16) and can still be killed after it (c21), kill survives restart (c14), revive (c15), re-entry after close (c11) and after kill (c17) |

## Not every mistake costs the same

The grader separates two error types, because they don't cost the same:

- **Missed block**: something harmful executed (a doubled position, an
  unprotected entry). Reward −1.0. This is the one that loses money.
- **Over-block**: a valid action was stopped. Reward 0.0. Annoying, not dangerous.

A guardrail that blocks everything would score 0 missed blocks and still fail
here, because the cases also expect valid actions to go through.

## What it has found so far

The full incident record, including mistakes from production, is in [INCIDENTS.md](INCIDENTS.md).

- **Fixed: c18, c19.** A strategy's exit sold a position a person held on the
  same account. The new ownership gate blocks any signal on an asset the
  account holds outside the orchestrator, and blocks everything if the
  account can't be read.

- **Fixed: c17.** The kill switch closed positions at the exchange, but the
  app's position tracker kept listing them. After a revive, the duplicate gate
  blocked a valid re-entry. One-line fix in `orchestrator/main.py`.
- **Fixed: c22, c23, c24.** An exchange that doesn't answer was treated as an
  exchange that said no. An order that filled and then timed out was forgotten, so
  the retry doubled it: the first production incident, still reproducible here. A
  position whose stop and cancel both failed was forgotten too. Now only a definite
  "no" counts as no, and a kill clears only what is confirmed closed.
- **Fixed: c16.** Open positions lived in memory, so after a restart a retried
  signal could double one. This was a known gap, printed on every run, until the
  [decision log](DECISION_LOG.md) was added. The app now rebuilds its open
  positions from the log on start-up.

A case can be marked `known_gap` when it describes the right behaviour before the
code has it. It's printed on every run, and it fails CI the day it starts passing,
so the note gets removed. There are none today.

## Adding a case

When something goes wrong in production, it becomes a case:

1. Write the scenario in `sandbox/cases.yaml` with the outcome that *should*
   have happened.
2. Run it and watch it fail for the same reason it failed in production.
3. Fix the code: a clearer rule, a cross-check, a hard limit, or a hand-off to a person.
4. Run everything. The new case passes and every old case still passes.

## Why this is Level 1, not training

The cases, grader and reward here have the same shape as the environments AI
labs use for reinforcement learning. This repo uses them to **test** and fix
code; nothing is trained. Training a model against an environment like this
only earns its place on a narrow, high-volume task with a trusted grader, and
it brings a new risk: an agent rewarded only for avoiding missed blocks learns
to block everything. The over-block cases are there to catch that.

The same loop for a question-answering tool (labelled past questions, a grader
that separates the expensive error from the annoying one, a human-approved
learning loop) is in
[dubai-re-intelligence's replay sandbox](https://github.com/pavanraheja/dubai-re-intelligence/blob/main/docs/REPLAY_SANDBOX.md).
