# alphagrid-orchestrator
[![tests](https://github.com/pavanraheja/alphagrid-orchestrator/actions/workflows/tests.yml/badge.svg)](https://github.com/pavanraheja/alphagrid-orchestrator/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](requirements.txt)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A production pattern for safely deploying autonomous decision systems that act on real-world resources.

> Built by Pavan Raheja, AI Product Manager in Dubai — **[see my work & get in touch → pavan.blog/work](https://www.pavan.blog/work?utm_source=github&utm_medium=readme&utm_campaign=alphagrid-orchestrator)**

When a decision system can move money, send messages, allocate compute, or trigger any irreversible side-effect, you need a layer between the decision engine and execution. Otherwise a model bug becomes a wallet bug, a prompt regression becomes a compliance incident, a deploy becomes an outage.

This is the orchestration layer pattern I extracted from AlphaGrid — the production system I built and ran to route signals from autonomous trading systems to live execution.

## Review it in 5 minutes

No exchange, no keys, nothing real executes. Three commands:

```bash
git clone https://github.com/pavanraheja/alphagrid-orchestrator && cd alphagrid-orchestrator
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt pytest
python -m sandbox.run      # 17 production scenarios replayed through the real app
```

What you should see: a scorecard ending in `passed 16/17   known gaps 1   new failures 0`.
The one known gap is printed step by step on purpose (positions held in memory are
lost on restart, so a retried signal after a restart can double a position). It stays
visible until it's fixed, rather than being hidden from the score.

Then, in this order:

1. [`sandbox/cases.yaml`](sandbox/cases.yaml): read 3–4 scenarios. Each is a real failure mode, written as signals in and the result that should come out.
2. [`orchestrator/risk_guardian.py`](orchestrator/risk_guardian.py): the five gates that block a harmful action before it reaches execution.
3. [`agents/README.md`](agents/README.md): the AI agent team that proposes strategy changes, and the rule that none of them can act on live money.
4. [`skills/README.md`](skills/README.md): the written procedures those agents follow, starting with the test every strategy passes before it gets money.

`pytest -q` runs the same scenarios plus the unit tests (CI runs them on every push).

## Why this exists

Three things happen the moment you put an autonomous system in production:

1. **A small failure becomes an unbounded one.** The decision engine doesn't know its blast radius — it just emits signals. Without a guarded layer, one bad signal can blow through the day's risk budget.
2. **Promotion becomes ad-hoc.** Once you have more than one strategy, the question of "is this one ready for live?" stops having an obvious answer. People start eyeballing it. People are bad at this.
3. **Audits become impossible.** When something does go wrong, you need to know exactly which signal fired, which gate it passed, which gate it failed, and what executed. If that telemetry isn't built in from day one, you don't get to add it after the incident.

This pattern handles all three. It's small (one Flask service, ~300 lines of pattern code), opinionated about safety, and deliberately boring.

## What's in here

```
alphagrid-orchestrator/
├── orchestrator/
│   ├── main.py            Flask app — signal endpoint, kill switch, status
│   ├── risk_guardian.py   Drawdown-kill, loss caps, conflict + duplicate guards
│   ├── promotion.py       Staged-promotion gate (shadow → paper → live)
│   ├── dispatch.py        Two-stage entry; execution adapter interface
│   ├── adapters.py        MockAdapter for demos and tests
│   └── alerts.py          Telegram alert dispatcher
├── examples/
│   └── example_strategy.py  Sample upstream signal producer
├── config/
│   └── example_config.yaml
├── sandbox/
│   ├── cases.yaml         17 replayed production scenarios
│   ├── harness.py         Replays a case through the real app; fake exchange
│   └── run.py             Scorecard + step-by-step trace per failure
├── docs/
│   └── REPLAY_SANDBOX.md  How the sandbox grades what actually happened
├── agents/
│   ├── README.md          How the agent team is organised, and its rules
│   └── *.md               One page per agent: role, when it runs, what it returns
├── skills/
│   ├── README.md          What a skill is, which agent uses which
│   └── strategy-test-battery/SKILL.md
├── tests/
│   ├── test_risk_guardian.py
│   └── test_sandbox.py    Every replay case runs in CI
├── .github/workflows/tests.yml   CI: tests + sandbox scorecard on every push
├── requirements.txt
├── LICENSE                 MIT
└── README.md
```

## Where things are

| I want to see… | Open |
|---|---|
| The whole flow, one request at a time | [`orchestrator/main.py`](orchestrator/main.py): `/signal`, `/close`, `/kill`, `/revive` |
| How a signal gets blocked before harm | [`orchestrator/risk_guardian.py`](orchestrator/risk_guardian.py): five gates, in order |
| How an agent earns the right to act | [`orchestrator/promotion.py`](orchestrator/promotion.py): shadow → paper → live |
| How an entry stays safe if the exchange fails halfway | [`orchestrator/dispatch.py`](orchestrator/dispatch.py): two-stage entry, cancel on failure |
| The fake exchange used in demos and tests | [`orchestrator/adapters.py`](orchestrator/adapters.py) |
| Alerts | [`orchestrator/alerts.py`](orchestrator/alerts.py) |
| The replay sandbox: scenarios, grader, scorecard | [`docs/REPLAY_SANDBOX.md`](docs/REPLAY_SANDBOX.md) → [`sandbox/cases.yaml`](sandbox/cases.yaml) → [`sandbox/harness.py`](sandbox/harness.py) |
| Tests | [`tests/test_risk_guardian.py`](tests/test_risk_guardian.py) (gates) · [`tests/test_sandbox.py`](tests/test_sandbox.py) (every replay case) |
| CI runs and the sandbox scorecard | [Actions](https://github.com/pavanraheja/alphagrid-orchestrator/actions/workflows/tests.yml) → latest run → summary |
| A sample upstream agent | [`examples/example_strategy.py`](examples/example_strategy.py) |
| The AI agents that work on strategies, and what they may and may not do | [`agents/README.md`](agents/README.md) |
| The procedures those agents follow (skills) | [`skills/README.md`](skills/README.md) → [`strategy-test-battery`](skills/strategy-test-battery/SKILL.md) |
| Every setting | [`config/example_config.yaml`](config/example_config.yaml) |

## The pattern in one diagram

```
  Upstream                    Orchestrator                     Execution
  decision    ──signal──▶    ┌──────────────────────┐    ──▶   adapter
  systems                    │ Risk Guardian         │          (Mock here;
                             │ ─ drawdown-kill       │           Binance,
  (one per                   │ ─ loss caps           │           webhook,
  strategy)                  │ ─ conflict gate       │           wallet,
                             │ ─ duplicate gate      │           etc., in
                             │ ─ kill switch         │           production)
                             │                       │
                             │ Promotion Gate        │
                             │ ─ shadow → paper      │
                             │ ─ paper → live        │
                             │                       │
                             │ Dispatcher            │
                             │ ─ two-stage entry     │
                             │ ─ retry-safe          │
                             └──────────┬────────────┘
                                        │
                             ┌──────────▼────────────┐
                             │ Telegram alerts on    │
                             │ entry / close / error │
                             └───────────────────────┘
```

## Quick start

```bash
git clone https://github.com/pavanraheja/alphagrid-orchestrator
cd alphagrid-orchestrator
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run the orchestrator (uses MockAdapter — no real execution)
python -m orchestrator.main

# In another terminal: send a sample signal
python examples/example_strategy.py
```

## Replay sandbox

Unit tests check one gate at a time. The replay sandbox runs 17 production
scenarios through the whole app (retried signals, two agents disagreeing, kill
and restart, an exchange that fails halfway through an entry) against a fake
exchange, and grades what actually executed. A harmful action that gets
through costs far more than a valid one that gets blocked.

```bash
python -m sandbox.run
```

It has already found two gaps: one fixed (closed positions blocked re-entry
after a kill), one kept visible as a known gap (positions held in memory are
lost on restart). See [docs/REPLAY_SANDBOX.md](docs/REPLAY_SANDBOX.md).

## Configuration

`config/example_config.yaml` has every knob exposed:

```yaml
risk:
  max_drawdown_pct: 15        # account-level circuit breaker
  per_strategy_loss_cap_pct: 5
  conflict_gate: true         # block opposite-direction same-asset trades
  duplicate_gate: true        # block re-entry for same asset+direction+strategy

streams:
  example_strategy:
    enabled: false            # default off — must promote explicitly
    capital: 100
    max_concurrent: 2
    promotion_state: shadow   # shadow | paper | live
    gates:
      min_trades: 15
      min_wr_pct: 50
      min_pf: 1.5

alerts:
  telegram:
    enabled: false
    bot_token_env: TELEGRAM_BOT_TOKEN
    chat_id_env: TELEGRAM_CHAT_ID
```

## Said no to

- **Manual promotion overrides.** Every promotion is gate-driven. If someone wants to skip a gate, they edit the config and the change is logged — there is no command to bypass.
- **Execution adapter coupling.** The orchestrator does not know about Binance, your wallet, or your message queue. It speaks to an `ExecutionAdapter` interface. The reference implementation is `MockAdapter`. Production adapters are out of scope for this repo (and stay private for security).
- **Hidden state.** Risk guardian state, promotion state, and outcome history are stored in JSON on disk after every change. If the process dies, recovery is straightforward.
- **A clever architecture.** This is one Flask service, a handful of small modules, and a few hundred lines of pattern code. The cleverness is in the discipline of what's gated, not in the code.

## What this isn't

- This is **not a trading bot.** It is an orchestration pattern. You can run trading strategies through it, content moderation, deployment automation, robotic control — anywhere autonomous decisions need a guarded path to action.
- This is **not the production version** of AlphaGrid. The production version has more execution adapters, more strategy hooks, and more telemetry. Those stay in a private repo because exposing them publicly is a security risk for the running system.
- This is **not a framework.** It's a pattern. Read it, adapt it, replace anything that doesn't fit your domain.

## Background

I built AlphaGrid in early 2026 to route signals from a portfolio of autonomous trading strategies into live execution. The first production run had a retry bug that double-filled an order. After fixing it, I extracted the safety pattern that should have prevented it in the first place. This repo is that pattern, generalised.

More context at [pavan.blog](https://pavan.blog) — see *Systems I've Shipped* on the [/work](https://pavan.blog/work) page.

## License

MIT. See [LICENSE](LICENSE).
