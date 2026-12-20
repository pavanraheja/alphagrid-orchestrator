# AGENTS.md

Guidance for AI agents (and people) reading or changing this repo.
Humans: start with [README.md](README.md). This file is the short, precise version.

## What this is

The public version of AlphaGrid, the agent infrastructure inside Glasshouse (a
trading research desk). It runs against a fake exchange only.

A safety layer between autonomous trading strategies and an exchange. Every
signal passes three stages, in this order, and any stage can stop it:

1. **Promotion gate** (`orchestrator/promotion.py`): only streams promoted to `live` can act. `shadow` and `paper` signals are recorded, never executed.
2. **Risk guardian** (`orchestrator/risk_guardian.py`): six gates, first match wins: `kill_switch` → `drawdown_kill` → `loss_cap` → `ownership_gate` → `conflict_gate` → `duplicate_gate`.
3. **Dispatcher** (`orchestrator/dispatch.py`): two-stage entry. Place the entry, then its stops; if a stop fails, cancel the entry.

The HTTP app in `orchestrator/main.py` wires them together. Every decision is written to
`state/decisions.jsonl` (`orchestrator/decision_log.py`) before any order goes out, under a
`signal_id` that the app also returns to the caller. Open positions are rebuilt from that file on start-up.

## Map

| Path | What it holds |
|---|---|
| `orchestrator/` | The code that runs on every signal. Start at `main.py` → `signal_in()`. |
| `orchestrator/adapters.py` | `MockAdapter`: a fake exchange for demos and tests. Real adapters are private. |
| `sandbox/` | Replay sandbox: `cases.yaml` (20 scenarios), `harness.py` (runs one), `run.py` (scorecard). |
| `tests/` | Unit tests plus every sandbox case, run in CI. |
| `config/example_config.yaml` | Every setting, commented. |
| `examples/example_strategy.py` | A strategy sending signals to `localhost:8095`. |
| `docs/` | `STORIES.md` (three stories), `ARCHITECTURE.md` (how it fits together), `DECISION_LOG.md` (record format and how to read it), `LESSONS.md` (what we learned), `INCIDENTS.md` (mistakes → cases), `REPLAY_SANDBOX.md`, `DEMO.md`. |
| `evals/README.md` | Every eval in plain English. |
| `agents/`, `skills/` | The agent team that works on strategies, described by role. Prompts are private. |

## Commands

```bash
pip install -r requirements.txt
python -m pytest -q                                   # 42 pass
python -m sandbox.run                                 # scorecard: 20/20 pass, score +20.0 of a possible +20.0
python -m sandbox.run --case c18                      # one case, full trace
python -m sandbox.run --case c18 --decisions          # one case, plus the decision log it produced
python -m orchestrator.decision_log                   # read the running app's log in plain English
python -m sandbox.run --case c18 --without ownership_gate   # replay an incident with its fix off
python -m orchestrator.main                           # serve on :8095 with the example config
```

## Rules that must not break

These are what the sandbox and tests enforce. A change that breaks one is wrong,
even if the tests were edited to pass.

- **Fail closed.** If the account can't be read, block the signal (`held_outside()` raises → guardian gets `None` → reject). Never assume "nothing held".
- **Nothing executes unless the stream is `live`.** Promotion is an explicit call; `is_ready_for_live()` only reports.
- **No unprotected entry.** If the stop-loss or take-profit can't be placed, the entry is cancelled.
- **No record, no action.** If the decision can't be written, the order isn't sent. `/kill` is the exception: it never waits for the log.
- **An unknown result counts as open.** An allowed signal with no recorded result is treated as an open position until a person closes it by `signal_id`.
- **Kill means kill.** After `/kill`, every signal is rejected until a person calls `/revive`, and tracked positions are cleared.
- **Gate order is fixed.** The `gate` name in a rejection must match the first gate that fires; the sandbox checks the reason, not just the block.
- **Every production incident becomes a sandbox case** before or with its fix. See `docs/INCIDENTS.md`.

## Conventions

- Python 3.10+. Small modules; each has a docstring saying what it does.
- State is JSON under `state/` (gitignored). Config is YAML; secrets come from env vars, never files.
- A new gate: add it to `risk_guardian.py` with a config flag (default on), a unit test, a sandbox case that fails with the gate off, and a line in `evals/README.md`.
- Docs are plain English for people who won't read code. Keep them in step with the code in the same PR.

## Out of scope here

Strategy code, production exchange adapters, agent prompts and memory, and
live account details are private. Don't infer or reconstruct them.
