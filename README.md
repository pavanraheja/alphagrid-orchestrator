# alphagrid-orchestrator
[![tests](https://github.com/pavanraheja/alphagrid-orchestrator/actions/workflows/tests.yml/badge.svg)](https://github.com/pavanraheja/alphagrid-orchestrator/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](requirements.txt)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**A safety layer for AI agents that can move money.** Agents propose, a person approves, code enforces, and every decision is written down before anything executes.

**Short on time? [The whole system on one page](docs/OVERVIEW.md)**: the product, agents, skills, evals, incidents and lessons, connected.

> Built by Pavan Raheja, AI Product Manager in Dubai. **[See my work and get in touch](https://www.pavan.blog/work?utm_source=github&utm_medium=readme&utm_campaign=alphagrid-orchestrator)**

## Why it exists

Once an agent can act on its own, one bad decision can cost real money before anyone notices. When something goes wrong, you need to know which signal fired, which check stopped it, and what executed.

[Glasshouse](https://glasshousedesk.com) is my trading research desk, and it is live. AlphaGrid is one part of how it's built: the agents, and the safety layer between their decisions and the exchange. Around it sit the strategies, the tests that decide which ones go live, and the public site.

This repo is the clean public version of AlphaGrid, for review and demos. It runs against a fake exchange only.

## Three stories

| What went wrong | What I decided |
|---|---|
| An agent sold a position I held by hand | It checks who owns what before every trade. If it can't tell, it doesn't trade |
| An order timed out, was sent again, and filled twice | No answer means "it may be open", so the retry is blocked and a person is told |
| This README promised an audit trail the code didn't keep | No record, no action |

Each takes under a minute to read: **[the three stories](docs/STORIES.md)**.

## The pattern in one diagram

```mermaid
flowchart LR
    S["Agents<br/>(one per strategy)"] -->|signal| P{"Promotion gate<br/>shadow → paper → live"}
    P -->|not live| SH["Observed only<br/>(never executes)"]
    P -->|live| R{"Risk guardian<br/>1 kill switch<br/>2 drawdown breaker<br/>3 per-agent loss cap<br/>4 ownership<br/>5 conflict<br/>6 duplicate"}
    P & R -.->|every decision| L[("Decision log<br/>written before any order;<br/>no record, no action")]
    R -->|any gate fails| RJ["Rejected + alert<br/>(with the gate's name)"]
    R -->|all pass| D["Dispatcher<br/>entry, then stop + target;<br/>cancel entry if they fail;<br/>no answer = treat as open"]
    D -.->|result| L
    D --> A["Execution adapter<br/>(fake exchange here;<br/>real venue in production)"]
```

## Review it in 5 minutes

No exchange, no keys, nothing real executes.

```bash
git clone https://github.com/pavanraheja/alphagrid-orchestrator && cd alphagrid-orchestrator
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m sandbox.run                                       # every scenario, with a scorecard
python -m sandbox.run --case c18 --without ownership_gate   # an agent sells a person's position
python -m sandbox.run --case c18 --decisions                # the same case with the fix, and why it was blocked
```

The first command ends in `passed 24/24`. Five of those scenarios come from real incidents, and all of them run on every code change. It means safe in these 24 situations, not in every one: [what isn't covered](evals/README.md#what-the-evals-dont-cover-yet).

## Go deeper

| I want to see… | Open |
|---|---|
| Everything below, connected on one page | [Overview](docs/OVERVIEW.md) |
| Who thinks, who decides, what enforces, and why several agents | [Architecture](docs/ARCHITECTURE.md) |
| Whether a team of agents beats one, tested | [One agent or a team](evals/agent-team.md) |
| Every production mistake and what stops it now | [Incident log](docs/INCIDENTS.md) |
| How it's tested and scored | [Evals](evals/README.md) |
| Why any signal was allowed or blocked | [Decision log](docs/DECISION_LOG.md) |
| The AI agents and the procedures they follow | [Agents](agents/README.md) · [Skills](skills/README.md) |
| What running this taught me | [Lessons](docs/LESSONS.md) |
| The code, starting where a signal arrives | [`orchestrator/main.py`](orchestrator/main.py) |
| A 7-minute walkthrough | [Demo script](docs/DEMO.md) |
| A map for your own AI agent | [AGENTS.md](AGENTS.md) |

## What it isn't

- **Not a trading bot.** The same pattern fits payments, deployments, or anything an agent does that's hard to undo.
- **Not the production code.** Strategies, exchange connections and agent prompts stay private.
- **Not a framework.** It's about 1,000 lines. Read it and take what fits.

MIT licensed. See [LICENSE](LICENSE).
