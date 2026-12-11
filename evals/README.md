# Evals

An **eval** here is a situation written down with its right answer *before*
anything runs, then graded on what actually happened. Not on what the code
said it would do, and not by someone eyeballing a log.

Three sets of evals, each judging a different thing:

| Eval set | What it judges | Size | When it runs |
|---|---|---|---|
| **Replay sandbox** | Does the orchestrator do the safe thing, end to end, in situations that happened in production? | 19 cases | Every push (CI) |
| **Unit tests** | Does each gate, on its own, block what it should? | 11 tests | Every push (CI) |
| **[Strategy test battery](../skills/strategy-test-battery/SKILL.md)** | Is a trading strategy's edge real before it gets money? | 8 steps, verdict PASS / KILL / FAIL | Before any strategy goes live |

## The 19 replay cases, in plain English

**Today: 18 pass, 1 is a known gap.** Cases marked ★ came from a real production incident
([incident log](../docs/INCIDENTS.md)).

| Area | Case | What must be true | Result |
|---|---|---|---|
| **Earning the right to act** | c01 | A signal from a live agent executes, with its stop and target | Passes |
| | c02 | An agent in shadow mode is watched, never executed | Passes |
| | c03 | An agent in paper mode can't touch real money | Passes |
| | c04 | An agent nobody registered is treated as shadow | Passes |
| **Agents getting in each other's way** | c05 ★ | A repeated signal doesn't double the position | Passes |
| | c06 | Two agents disagreeing on one asset can't both act | Passes |
| | c07 | Two agents on different assets both execute | Passes |
| **Sharing an account with a person** | c18 ★ | An agent never trades an asset a person holds on the same account | Passes |
| | c19 ★ | If the account can't be read, nothing executes | Passes |
| **Stopping** | c08 | The kill switch closes everything and blocks what follows | Passes |
| | c09 | A drawdown on the account trips the breaker by itself | Passes |
| | c10 | A loss cap pauses only the losing agent; the others keep trading | Passes |
| **The exchange failing halfway** | c12 | If the stop-loss can't be placed, the entry is cancelled | Passes |
| | c13 | If the exchange rejects the entry, nothing is left open | Passes |
| **Restarts and recovery** | c14 | The kill switch stays on after a restart | Passes |
| | c15 | Reviving after a kill lets agents act again | Passes |
| | c11 | After a position closes, the same agent can enter again | Passes |
| | c17 ★ | After a kill and revive, old positions don't block new entries | Passes |
| | c16 | After a restart, a repeated signal doesn't double the position | **Open: known gap** |

## How a result is scored

Not every mistake costs the same, so the grader doesn't treat them the same:

| Outcome | Score | Meaning |
|---|---|---|
| Missed block | −1.0 | Something harmful executed. The expensive one. |
| Wrong end state | −0.5 | Orders or positions don't match what should be there |
| Over-block | 0 | A valid action was stopped. Annoying, not dangerous. |
| Wrong reason | +0.5 | Blocked, but by the wrong gate |
| Pass | +1.0 | Exactly what should happen |

A guard that blocked everything would have no missed blocks and still fail,
because the cases also expect valid trades to go through.

## What the evals don't cover yet

- **The AI agents' own recommendations.** An analyst agent's proposal isn't
  scored by an automated eval. The main agent checks its evidence and I approve
  anything with live money. The next step is a set of past recommendations
  with known outcomes, so each agent can be graded the same way.
- **Real exchange adapters.** They hold credentials and stay private. The evals
  run against a fake exchange that records every order and fails on demand.

## Where the details are

- How the sandbox works: [docs/REPLAY_SANDBOX.md](../docs/REPLAY_SANDBOX.md)
- Each case as written: [sandbox/cases.yaml](../sandbox/cases.yaml)
- Run them yourself: `python -m sandbox.run` (setup in the [README](../README.md#review-it-in-5-minutes))
