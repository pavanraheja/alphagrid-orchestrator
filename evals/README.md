# Evals

An **eval** here is a situation written down with its right answer *before*
anything runs, then graded on what actually happened. Not on what the code
said it would do, and not by someone eyeballing a log.

Four sets of evals, each judging a different thing:

| Eval set | What it judges | Size | When it runs |
|---|---|---|---|
| **Replay sandbox** | Does the orchestrator do the safe thing, end to end, in situations that happened in production? | 24 cases | Every push (CI) |
| **Unit tests** | Does each gate, on its own, block what it should? Can every signal be followed in the log? | 25 tests | Every push (CI) |
| **[Strategy test battery](../skills/strategy-test-battery/SKILL.md)** | Is a trading strategy's edge real before it gets money? | 8 steps, verdict PASS / KILL / FAIL | Before any strategy goes live |
| **[One agent or a team](agent-team.md)** | Do several agents review a proposal better than one? | 24 proposals, 216 reviews | When there's a reason to doubt the answer |

## The 24 replay cases, in plain English

**Today: all 24 pass.** That means safe in these 24 situations, not in every situation:
a suite that always passes has stopped teaching you anything, so the next useful case is the
next thing that goes wrong. Cases marked ★ came from a real production incident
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
| | c24 | If a kill can't close a position, it stays on the books and a person is told | Passes |
| **The exchange failing halfway** | c22 ★ | An order that timed out but filled is not sent again | Passes |
| | c12 | If the stop-loss can't be placed, the entry is cancelled | Passes |
| | c23 | If the stop fails and the cancel fails too, the position is tracked and a person is told | Passes |
| | c13 | If the exchange rejects the entry, nothing is left open | Passes |
| **Keeping a record** | c20 | If the decision can't be recorded, nothing executes, and the kill switch still works | Passes |
| **Restarts and recovery** | c14 | The kill switch stays on after a restart | Passes |
| | c15 | Reviving after a kill lets agents act again | Passes |
| | c11 | After a position closes, the same agent can enter again | Passes |
| | c17 ★ | After a kill and revive, old positions don't block new entries | Passes |
| | c21 | A kill after a restart still closes what was opened before it | Passes |
| | c16 | After a restart, a repeated signal doesn't double the position | Passes |

Every case is also checked against the [decision log](../docs/DECISION_LOG.md): each signal
must have one recorded decision that matches what the strategy was told, and every order the
exchange received must trace back to an allowed decision.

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

- **How the agents' real recommendations turn out.** [One test](agent-team.md) checks whether
  agents can judge a written proposal. A live proposal still isn't scored by an automated eval. The main agent checks its evidence and I approve
  anything with live money. Past recommendations can't be graded fairly, because
  few of them said in advance what should happen. So every proposal now carries a
  [written prediction](../agents/README.md#every-proposal-carries-a-prediction). Once
  enough have come due, they become the graded set.
- **A position that closes while the app isn't told.** If a stop fills at the exchange and
  nobody calls `/close`, the app still counts the position as open. It blocks a valid
  trade rather than doubling one, but it's still wrong until someone closes it.
- **Real exchange adapters.** They hold credentials and stay private. The evals
  run against a fake exchange that records every order and fails on demand.

## Where the details are

- How the sandbox works: [docs/REPLAY_SANDBOX.md](../docs/REPLAY_SANDBOX.md)
- Each case as written: [sandbox/cases.yaml](../sandbox/cases.yaml)
- Run them yourself: `python -m sandbox.run` (setup in the [README](../README.md#review-it-in-5-minutes))
