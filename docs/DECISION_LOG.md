# Decision log

For any signal, this answers four questions: **what was asked, what was checked,
what was decided, and what happened next.**

```mermaid
flowchart LR
    S["Signal arrives<br/>gets an id"] --> C["Checks run<br/>promotion gate,<br/>then six risk gates"]
    C --> W["Decision written<br/>to disk"]
    W -->|blocked| STOP["Stop.<br/>Nothing is sent"]
    W -->|allowed| O["Order sent"] --> R["Result written"] --> X["Close written"]
    W -.->|"can't write"| NO["Stop.<br/>No record, no action"]
```

## What it looks like

One command replays a real incident and prints the log it left behind. This is the first of
its three signals:

```bash
python -m sandbox.run --case c18 --decisions
```

```
09:30:53  [6ff6b8b4] alpha asks: short ETH, size 1.0
            promotion_gate  pass
            kill_switch     pass
            drawdown_kill   pass
            loss_cap        pass
            ownership_gate  BLOCKED
            conflict_gate   not reached
            duplicate_gate  not reached
          → REJECTED: ETH is held outside the orchestrator
```

Read it top to bottom. An agent asked to sell ETH. It had the right to act, and no
limits were breached. Then the ownership check found that a person already held ETH
on that account, so the signal stopped there.

## Three rules

1. **Written before the order, not after.** If the decision can't be saved, the order
   isn't sent (sandbox case c20). The kill switch is the exception: stopping never
   waits for paperwork.
2. **Lines are added, never edited.** A correction is a new line.
3. **An unknown result counts as open.** If an order times out, or the app stops before
   hearing back, nobody knows whether it filled. The app treats the position as open,
   sends an alert, and waits for a person to check the exchange (cases c22, c23).
   Guessing wrong the other way could double a position.

## It also fixed a restart bug

The app used to keep its open positions in memory and lose them on a restart, so a
repeated signal could double a position. The log already holds every fill and every
close, so the app now rebuilds its positions from it (sandbox case c16).

## Reading it

| You want | Do this |
|---|---|
| The last 20 signals, in plain English | `python -m orchestrator.decision_log` |
| One signal, start to finish | `python -m orchestrator.decision_log --id <signal_id>` |
| The same over HTTP, as JSON | `GET /decisions` or `GET /decisions?id=<signal_id>` |
| The log a sandbox case produced | `python -m sandbox.run --case c18 --decisions` |

The first three read the running app's log. Sandbox runs use their own and don't add to it.

The `signal_id` is also in the app's reply to the strategy, so both sides can refer
to the same decision.

## For AI agents and developers

`state/decisions.jsonl`, one JSON object per line, oldest first. Every line has `ts`
(UTC) and `event`.

| `event` | Fields | Written |
|---|---|---|
| `decision` | `id`, `strategy`, `asset`, `direction`, `size`, `verdict` (`allowed` / `rejected` / `shadowed`), `gate`, `reason`, `checks` | Before any order |
| `execution` | `id`, `result` (`filled` / `failed` / `unknown`), `primary_id`, `sl_id`, `tp_id`, `error` | After the exchange answers |
| `close` | `id`, `primary_id`, `pnl_pct` | When a position closes |
| `kill` | `reason`, `closed` and `still_open` (lists of signal ids) | After the exchange has been told to close |
| `revive` | none | When a person lifts the kill switch |

In `checks`, each gate is `pass`, `BLOCKED`, `not reached` (an earlier gate had already
stopped it) or `off` (switched off in the config). Code:
[`orchestrator/decision_log.py`](../orchestrator/decision_log.py).

## What it doesn't do

- It has no login. The app only listens on your own machine unless you set `HOST`; before
  exposing it, put it behind something that checks who is asking.
- It doesn't rotate or compress the file. At a few signals a day that's fine. A busy
  system would move old lines to a database.
- It records what the orchestrator decided, not how a strategy or an AI agent came up
  with the signal.
