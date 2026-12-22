# The agent team behind AlphaGrid

This repo is the public part of AlphaGrid: the layer between autonomous
strategies and execution. This folder shows the **agents that work on those
strategies**: who they are, how they're organised, when each one runs and
what it's allowed to do.

Their prompts, configs and scripts **live on my Mac, not here**. They contain
strategy parameters, account sizing, server details and credentials. Each
page below describes the agent's role, when it runs, what it returns and its
rules, without those values.

> **Why several agents instead of one, and how they connect:** see
> [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md). Short version: one agent
> by default; a specialist only for focused memory, a different job, parallel
> work, or a narrow read-only job. [I tested a team against one agent](../evals/agent-team.md).

## How the team is organised

```mermaid
flowchart TB
    ME["Me<br/>approve anything with live money"] <--> MAIN["Main agent<br/>brief · verify · decide"]
    MAIN --> AN["Analyst agent<br/>review · propose"]
    MAIN --> RA["Risk agent<br/>size · stops · exposure"]
    MAIN --> VT["Validation tester<br/>does it work"]
    MA["Manager agent<br/>all projects · read-only"] -.-> MAIN
    VT --- SK["skill: strategy test battery"]
    MAIN -->|approved changes only| ORCH["Orchestrator (this repo)<br/>promotion gate · risk guardian · dispatcher"]
    STR["Strategies"] -->|signal| ORCH --> EX["Exchange"]
```

- **The main agent** is the Claude Code session I work in. It writes the
  brief, hands work to a sub-agent, checks what comes back, and makes the
  change only after I approve anything with live money involved.
- **Sub-agents** are specialists. Each keeps its own memory file of past
  decisions and the data behind them, reads it at the start of every task, and
  adds to it at the end. They return findings; they never act on live systems.
- **The orchestrator** in this repo is the last line: even an approved strategy
  can only act once promoted to live, and every signal passes the risk guardian.

## The agents

| Agent | What it does | When it runs | What it returns | Can it act? |
|---|---|---|---|---|
| [Analyst agent](analyst-agent.md) | Reads trade data (review mode) and proposes changes (propose mode) | Review checkpoints; a new idea, a filter change, a result that looks too good | Review: table, change from baseline, top 3 findings. Propose: the change, its data, what would prove it wrong | No: proposes |
| [Risk agent](risk-agent.md) | Sizing, stops, drawdown and exposure reviews | Before scaling, after a loss streak, before a new strategy goes live | Go / no-go with numbers, three reasons at most | No: proposes |
| [Validation tester](validation-tester.md) | Runs unit, integration, edge-case and fit-for-purpose tests | Before anything ships, after significant changes | Pass / fail per test, what broke, severity | No: reports |
| [Manager agent](manager-agent.md) | Health check across all projects and automations | On request, and when anything is overdue | Broken · due · housekeeping · pulse · up to 3 improvements | No: read-only |
| [Strategy test battery](../skills/strategy-test-battery/SKILL.md) (skill) | The method every strategy passes before it gets money | Any "is this edge real?" question | PASS / KILL / FAIL against pre-registered criteria | — |

## How one task flows

```
 brief (goal, context, done-looks-like, what to avoid, how to check)
   → sub-agent reads its memory
   → returns findings with evidence
   → main agent verifies the evidence itself
   → I approve if live money is involved
   → change made · sub-agent memory updated
```

## Rules the whole team follows

1. **Propose, verify, then act.** No sub-agent output drives a live-money or
   irreversible action until the main agent has checked it and I've approved it.
2. **Data before opinion.** Every recommendation cites the trade count and
   source. No change on theory alone.
3. **One agent for sequential work.** Deploy → restart → verify, migrations and
   anything touching money run in one agent, never in parallel. Independent
   analysis (one strategy each, several framings of a hard decision) can fan out.
4. **Hard calls get several views.** For a large risk or capital decision: two or three
   independent framings plus one agent arguing against, then I decide.
5. **New strategies start in shadow.** Nothing goes live without passing the test
   battery and the orchestrator's promotion gate.

## Every proposal carries a prediction

Agents, like people, are good at explaining a result after they've seen it. So
the analyst agent writes down what it expects *before* anything changes:

| Field | Example (made up) |
|---|---|
| **Change** | Skip entries in the hour after a major news release |
| **Should improve** | Average result per trade, after costs |
| **Could get worse** | Fewer trades, so a slower review |
| **Wrong if** | No improvement after 30 trades |
| **Check on** | A trade count or a date, set now |

On the check date the main agent marks it **right** or **wrong**, with no "partly",
and records it, whichever way it went. Each failed prediction is kept: it stops the
same idea being proposed again, and the whole list becomes the test that grades the agent.

## Scheduled agents and watchdogs

Some agents run on a schedule instead of on request: nightly reviews, a
weekly strategic review, and watchdogs that check every few minutes that the
expected work is happening (signals produced, trades flowing, no repeated
errors), not just that a process is alive. They alert by Telegram. Their
schedules and scripts are on my Mac.

## What's public and what's on my Mac

| Part | Where |
|---|---|
| Orchestrator: risk guardian, promotion gate, dispatcher, alerts | **Public**, this repo ([`orchestrator/`](../orchestrator)) |
| Replay sandbox and tests | **Public**, this repo ([`sandbox/`](../sandbox), [`tests/`](../tests)) |
| How the agent team is organised, each agent's role and rules | **Public**, this folder |
| The strategy test method | **Public**, [`skills/strategy-test-battery`](../skills/strategy-test-battery/SKILL.md) |
| What a skill is, and the private skills described by role | **Public**, [`skills/README.md`](../skills/README.md) |
| The record of every decision | **Public** as code and format, [`docs/DECISION_LOG.md`](../docs/DECISION_LOG.md) |
| Every eval in plain English | **Public**, [`evals/README.md`](../evals/README.md) |
| Agent prompts and memory files | On my Mac: they hold strategy parameters and past results |
| Strategy code, production exchange adapters | On my Mac: credentials and the edge itself |
| Scheduled runners and watchdog scripts | On my Mac: server and alert configuration |

The same approach for a question-answering product (agents in code, rules for
other AI agents in `AGENTS.md`, a skill) is public in
[dubai-re-intelligence](https://github.com/pavanraheja/dubai-re-intelligence).
