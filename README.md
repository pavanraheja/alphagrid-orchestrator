# alphagrid-orchestrator
[![tests](https://github.com/pavanraheja/alphagrid-orchestrator/actions/workflows/tests.yml/badge.svg)](https://github.com/pavanraheja/alphagrid-orchestrator/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](requirements.txt)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A production pattern for safely deploying autonomous decision systems that act on real-world resources.

> Built by Pavan Raheja, AI Product Manager in Dubai — **[see my work & get in touch → pavan.blog/work](https://www.pavan.blog/work?utm_source=github&utm_medium=readme&utm_campaign=alphagrid-orchestrator)**

When a decision system can move money, send messages, allocate compute, or trigger any irreversible side-effect, you need a layer between the decision engine and execution. Otherwise a model bug becomes a wallet bug, a prompt regression becomes a compliance incident, a deploy becomes an outage.

## Where this fits

```mermaid
flowchart TD
    G["Glasshouse<br/>a trading research desk"] --> A["AlphaGrid<br/>its agent infrastructure:<br/>agents propose, a person approves, gates enforce"]
    A --> R["This repo<br/>the clean public version,<br/>with a fake exchange"]
```

[Glasshouse](https://glasshousedesk.com) is the desk I built and run. AlphaGrid is the agent infrastructure inside it: I built and ran it in production to route signals from autonomous strategies to live execution. This repo is the public version of that design and of what it taught me. The original production service was retired in December 2026.

## In one minute, no code

| Read | What you'll learn |
|---|---|
| [**Architecture**](docs/ARCHITECTURE.md) | The three layers (a person decides, agents think, the orchestrator enforces), how one change flows through them, and why several agents instead of one |
| [**Agents**](agents/README.md) | The AI agents that propose changes, what each one does, and why none of them can move money on its own |
| [**Skills**](skills/README.md) | The written procedures those agents follow, like the test every strategy passes before it gets money |
| [**Three stories**](docs/STORIES.md) | What went wrong, what I decided and what changed, each in under a minute. Start here if you read one page |
| [**Evals**](evals/README.md) | The 24 situations checked on every push, in plain English, and how each result is scored |
| [**What we learned**](docs/LESSONS.md) | The lessons from running agents and testing strategies, on one page |
| [**Decision log**](docs/DECISION_LOG.md) | How to see why any signal was allowed or blocked, and what happened next |
| [**Incident log**](docs/INCIDENTS.md) | Every production mistake, what it cost, and what stops it now |
| [**AGENTS.md**](AGENTS.md) | If you point your own AI agent at this repo: a map, the commands, and the rules the code must never break |

## Review it in 5 minutes

No exchange, no keys, nothing real executes. Three commands:

```bash
git clone https://github.com/pavanraheja/alphagrid-orchestrator && cd alphagrid-orchestrator
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt pytest
python -m sandbox.run      # 24 scenarios, built from production failure modes, replayed through the real app
```

What you should see: a scorecard ending in `passed 24/24   known gaps 0   new failures 0`.
That means safe in these 24 situations, not in every situation. What isn't covered is listed
in [evals/README.md](evals/README.md#what-the-evals-dont-cover-yet).

To see why each signal in a scenario was allowed or blocked, add `--decisions`:

```bash
python -m sandbox.run --case c18 --decisions
```

Then, in this order:

1. [`sandbox/cases.yaml`](sandbox/cases.yaml): read 3–4 scenarios. Each is a real failure mode, written as signals in and the result that should come out.
2. [`orchestrator/risk_guardian.py`](orchestrator/risk_guardian.py): the six gates that block a harmful action before it reaches execution.
3. [`agents/README.md`](agents/README.md): the AI agent team that proposes strategy changes, and the rule that none of them can act on live money.
4. [`skills/README.md`](skills/README.md): the written procedures those agents follow, starting with the test every strategy passes before it gets money.

`pytest -q` runs the same scenarios plus the unit tests (CI runs them on every push).

Presenting it? [`docs/DEMO.md`](docs/DEMO.md) is a 7-minute script: what to open, what to run, what to say.

## Why this exists

Three things happen the moment you put an autonomous system in production:

1. **A small failure becomes an unbounded one.** The decision engine doesn't know its blast radius — it just emits signals. Without a guarded layer, one bad signal can blow through the day's risk budget.
2. **Promotion becomes ad-hoc.** Once you have more than one strategy, the question of "is this one ready for live?" stops having an obvious answer. People start eyeballing it. People are bad at this.
3. **Audits become impossible.** When something does go wrong, you need to know exactly which signal fired, which gate it passed, which gate it failed, and what executed. If that telemetry isn't built in from day one, the incident you need it for is already lost. (This repo missed it at first: [story 3](docs/STORIES.md).)

This pattern handles all three. It's small (one Flask service, about 1,000 lines), opinionated about safety, and deliberately boring.

## What's in here

```
alphagrid-orchestrator/
├── orchestrator/
│   ├── main.py            Flask app — signal endpoint, kill switch, status
│   ├── risk_guardian.py   Drawdown-kill, loss caps, conflict + duplicate guards
│   ├── promotion.py       Staged-promotion gate (shadow → paper → live)
│   ├── dispatch.py        Two-stage entry; execution adapter interface
│   ├── decision_log.py    One permanent record per signal: asked, checked, decided, done
│   ├── adapters.py        MockAdapter for demos and tests
│   └── alerts.py          Telegram alert dispatcher
├── examples/
│   └── example_strategy.py  Sample upstream signal producer
├── config/
│   └── example_config.yaml
├── sandbox/
│   ├── cases.yaml         24 replay scenarios, 5 from real incidents
│   ├── harness.py         Replays a case through the real app; fake exchange
│   └── run.py             Scorecard + step-by-step trace per failure
├── docs/
│   ├── STORIES.md         Three stories: what went wrong, what I decided, what changed
│   ├── DECISION_LOG.md    How to follow one signal from request to result
│   ├── REPLAY_SANDBOX.md  How the sandbox grades what actually happened
│   ├── ARCHITECTURE.md    Three layers, how agents connect, why several agents
│   ├── INCIDENTS.md       Every production mistake → the case that now guards it
│   └── DEMO.md            7-minute presenter script
├── evals/
│   └── README.md          Every eval in plain English: what's checked, how it's scored
├── agents/
│   ├── README.md          How the agent team is organised, and its rules
│   └── *.md               One page per agent: role, when it runs, what it returns
├── skills/
│   ├── README.md          What a skill is, which agent uses which
│   └── strategy-test-battery/SKILL.md
├── tests/
│   ├── test_risk_guardian.py
│   ├── test_decision_log.py
│   └── test_sandbox.py    Every replay case runs in CI
├── .github/workflows/tests.yml   CI: tests + sandbox scorecard on every push
├── AGENTS.md              For AI agents: map, commands, rules that must not break
├── requirements.txt
├── LICENSE                 MIT
└── README.md
```

## Where things are

| I want to see… | Open |
|---|---|
| The whole flow, one request at a time | [`orchestrator/main.py`](orchestrator/main.py): `/signal`, `/close`, `/kill`, `/revive` |
| How a signal gets blocked before harm | [`orchestrator/risk_guardian.py`](orchestrator/risk_guardian.py): six gates, in order |
| How an agent earns the right to act | [`orchestrator/promotion.py`](orchestrator/promotion.py): shadow → paper → live |
| How an entry stays safe if the exchange fails halfway | [`orchestrator/dispatch.py`](orchestrator/dispatch.py): two-stage entry, cancel on failure |
| The fake exchange used in demos and tests | [`orchestrator/adapters.py`](orchestrator/adapters.py) |
| Why one signal was allowed or blocked | [`docs/DECISION_LOG.md`](docs/DECISION_LOG.md) → [`orchestrator/decision_log.py`](orchestrator/decision_log.py) |
| Alerts | [`orchestrator/alerts.py`](orchestrator/alerts.py) |
| The replay sandbox: scenarios, grader, scorecard | [`docs/REPLAY_SANDBOX.md`](docs/REPLAY_SANDBOX.md) → [`sandbox/cases.yaml`](sandbox/cases.yaml) → [`sandbox/harness.py`](sandbox/harness.py) |
| Every production mistake and what now stops it | [`docs/INCIDENTS.md`](docs/INCIDENTS.md) |
| How to present this in 7 minutes | [`docs/DEMO.md`](docs/DEMO.md) |
| Tests | [`tests/test_risk_guardian.py`](tests/test_risk_guardian.py) (gates) · [`tests/test_decision_log.py`](tests/test_decision_log.py) (the record) · [`tests/test_sandbox.py`](tests/test_sandbox.py) (every replay case) |
| CI runs and the sandbox scorecard | [Actions](https://github.com/pavanraheja/alphagrid-orchestrator/actions/workflows/tests.yml) → latest run → summary |
| A sample upstream agent | [`examples/example_strategy.py`](examples/example_strategy.py) |
| Every eval in plain English, and how results are scored | [`evals/README.md`](evals/README.md) |
| The AI agents that work on strategies, and what they may and may not do | [`agents/README.md`](agents/README.md) |
| The procedures those agents follow (skills) | [`skills/README.md`](skills/README.md) → [`strategy-test-battery`](skills/strategy-test-battery/SKILL.md) |
| Every setting | [`config/example_config.yaml`](config/example_config.yaml) |

## The pattern in one diagram

```mermaid
flowchart LR
    S["Agents<br/>(one per strategy)"] -->|signal| P{"Promotion gate<br/>shadow → paper → live"}
    P -->|not live| SH["Observed only<br/>(never executes)"]
    P -->|live| R{"Risk guardian<br/>1 kill switch<br/>2 drawdown breaker<br/>3 per-agent loss cap<br/>4 ownership<br/>5 conflict<br/>6 duplicate"}
    R -->|any gate fails| RJ["Rejected + alert<br/>(with the gate's name)"]
    P & R -.->|every decision| L[("Decision log<br/>written before any order;<br/>no record, no action")]
    R -->|all pass| D["Dispatcher<br/>entry, then stop + target;<br/>cancel entry if they fail;<br/>no answer = treat as open"]
    D --> A["Execution adapter<br/>(fake exchange here;<br/>real venue in production)"]
    D -.->|result| L
    D --> AL["Alerts: entry, close, error"]
```

Every arrow above is replayed in the sandbox: each gate has a case that proves
it blocks what it should, and lets through what it should.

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

## Replay sandbox: every incident becomes a case

Unit tests check one gate at a time. The replay sandbox runs 24 scenarios
through the whole app (retried signals, two agents disagreeing, a
person and an agent on one account, kill and restart, an exchange that fails
halfway through an entry) against a fake exchange, and grades what actually
executed. A harmful action that gets through costs far more than a valid one
that gets blocked.

**When something goes wrong in production, it becomes a case.** The case is
written with what *should* have happened, fails for the same reason
production did, and then the fix makes it pass. It runs on every push from
then on, so a fixed mistake can't quietly come back.

```mermaid
flowchart LR
    A[Incident in production] --> B[Write it as a case] --> C[Watch it fail] --> D[Fix the code] --> E[All cases pass] --> F[Runs on every push]
```

See one incident before and after its fix:

```bash
python -m sandbox.run --case c18 --without ownership_gate   # before: an agent sells a person's position
python -m sandbox.run --case c18                            # after: blocked by the ownership gate
```

The full record of what went wrong, what it cost and what now stops it is in
[docs/INCIDENTS.md](docs/INCIDENTS.md). How the grader works:
[docs/REPLAY_SANDBOX.md](docs/REPLAY_SANDBOX.md).

## Configuration

`config/example_config.yaml` has every knob exposed:

```yaml
risk:
  max_drawdown_pct: 15        # account-level circuit breaker
  per_strategy_loss_cap_pct: 5
  ownership_gate: true        # never trade an asset the account holds outside the orchestrator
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
- **Hidden state.** Risk guardian state, promotion state, and every decision are stored on disk as they happen, and open positions are rebuilt from the decision log on start-up. If the process dies, recovery is straightforward.
- **A clever architecture.** This is one Flask service, a handful of small modules, and a few hundred lines of pattern code. The cleverness is in the discipline of what's gated, not in the code.

## What this isn't

- This is **not a trading bot.** It is an orchestration pattern. You can run trading strategies through it, content moderation, deployment automation, robotic control — anywhere autonomous decisions need a guarded path to action.
- This is **not the production version** of AlphaGrid. The production version has more execution adapters, more strategy hooks, and more telemetry. Those stay in a private repo because exposing them publicly is a security risk.
- This is **not a framework.** It's a pattern. Read it, adapt it, replace anything that doesn't fit your domain.

## Background

I built AlphaGrid in early 2026 to route signals from a portfolio of autonomous trading strategies into live execution. The first production run had a retry bug that double-filled an order. After fixing it, I extracted the safety pattern that should have prevented it in the first place. This repo is that pattern, generalised.

More context at [pavan.blog](https://pavan.blog) — see *Systems I've Shipped* on the [/work](https://pavan.blog/work) page.

## License

MIT. See [LICENSE](LICENSE).
