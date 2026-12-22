# A 7-minute walkthrough

A script for showing this live: what to open, what to run, what to say.
Everything runs locally against a fake exchange. Nothing touches real money.

## Before you start

```bash
cd alphagrid-orchestrator && source .venv/bin/activate
python -m sandbox.run > /dev/null && echo ready     # warm-up; should print "ready"
```

Have open: this repo's README on GitHub, a terminal at the repo root, and
[`sandbox/cases.yaml`](../sandbox/cases.yaml) in an editor.

## The one-line version

> When an AI agent can move money, the risk that matters is the one bad
> action that executes. This repo is the layer that
> stops that action, and the record that proves it does.

## The seven minutes

| Time | Show | Say |
|---|---|---|
| 0:00 | README → **The pattern** diagram | Agents propose. Nothing they send reaches the exchange without passing the promotion gate and six risk gates. Every decision is written down before anything executes. |
| 0:45 | Terminal: `python -m sandbox.run` | 24 situations, five of them from real incidents, replayed through the real app. It grades what actually executed, not what the app said. All 24 pass, which means safe in these 24 situations, not in every one. |
| 1:30 | [`docs/INCIDENTS.md`](INCIDENTS.md) → row 2 | A real incident: a strategy's exit sold my own position on the same account and counted it as strategy profit. Every incident that can be replayed becomes a case. Watch. |
| 2:00 | `python -m sandbox.run --case c18 --without ownership_gate` | This is the system before the fix. A person holds ETH, an agent sends a sell on ETH, and it goes through: a **missed block**, the expensive kind of error. |
| 2:30 | `python -m sandbox.run --case c18 --decisions` | Same scenario with the fix. Both ETH signals are blocked, and the log shows which check stopped them and which ones were never reached. The BTC trade still goes through. |
| 3:30 | [`docs/STORIES.md`](STORIES.md) → story 3 | I had an agent check this repo against its own README. The README promised an audit trail that didn't exist. Adding it also closed a known gap. |
| 4:15 | `python -m sandbox.run --case c16` | The proof: the app restarts, the same signal arrives again, and it's blocked, because positions are rebuilt from the log. |
| 4:45 | [`evals/README.md`](../evals/README.md) → **How a result is scored** | A harmful action that gets through scores −1. A valid action that gets blocked scores 0. A guard that blocks everything would still fail, because the cases expect valid trades to go through. |
| 5:15 | [`agents/README.md`](../agents/README.md) → team diagram, then the prediction table | Agents propose strategy changes, and each proposal says in advance what would prove it wrong. I approve anything with live money. I also tested a team against one agent. One agent did just as well, so I simplified. |
| 6:00 | [`skills/strategy-test-battery`](../skills/strategy-test-battery/SKILL.md) | Before a strategy gets money it passes this test. Of 60+ ideas, 4 were promoted. |
| 6:30 | [`evals/README.md`](../evals/README.md) → **What the evals don't cover yet** | What's next: grading the agents themselves, using the predictions they now have to write down. |

## Common questions

**"Is this the production code?"** It's the pattern extracted from it. Exchange
adapters, strategy code and sizing stay private because they hold credentials and
the edge itself. The gates and the incident loop are the same; the sandbox and fake exchange were built for this repo.

**"Why not just one agent?"** For reviewing a proposal, it is one now. I tested one agent
against a team on 24 proposals. Both got all 24 right, and the team cost 4.5 times the
tokens. The cases may have been too easy, so real misses will join the set. See
[the test](../evals/agent-team.md).

**"Why not just test each gate?"** Unit tests do (`tests/test_risk_guardian.py`).
The incidents happened *between* components: a retry racing an order, a kill
that the tracker didn't see, two owners of one account. Only a replay of the
whole path catches those.

**"Is this reinforcement learning?"** It has the same shape (cases, grader,
reward), but it's used to test and fix code, not to train a model. Training
against it would teach an agent to block everything; the over-block cases are
there to catch that. See [REPLAY_SANDBOX.md](REPLAY_SANDBOX.md).

**"Does it apply outside trading?"** Anywhere an agent can take an action that's
hard to undo: payments, sending messages, deploys, changing records. Replace
the adapter; keep the gates and the incident loop.

**"What would you do differently?"** Keep the decision log from day one. It's a small
file, and it answers "why did that happen?" and "what's open?" at once. I'd also give
every account a single owner, so ownership never has to be checked.

**"How do you know why something happened?"** Every signal has an id. The log shows what
was asked, the result of each check, the verdict, and what the exchange did. See
[DECISION_LOG.md](DECISION_LOG.md).

**"Why not use a tracing product?"** At this size a text file does the job and anyone can
open it. With many services or AI model calls to follow, I'd move the same records
into a tracing tool.
