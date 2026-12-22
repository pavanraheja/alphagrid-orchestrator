# The whole system on one page

**In one sentence:** AlphaGrid lets AI agents work on live trading strategies
without being trusted to be right: agents propose, a person approves, code
enforces, and every decision is written down before anything executes.

Read the first two sections for the story (2 minutes). Every section after that
answers one kind of question and links to the full detail.

| If you have… | Read |
|---|---|
| 2 minutes | [1. The product](#1-the-product) and [2. How it fits together](#2-how-it-fits-together) |
| 5 minutes | Add [6. What went wrong](#6-what-went-wrong-and-what-stops-it-now) and [8. Decisions](#8-the-decisions-behind-it) |
| A question | [9. Questions you might ask](#9-questions-you-might-ask) |
| To see it run | [Demo script](DEMO.md), 7 minutes, no keys needed |

---

## 1. The product

**The problem.** Once an agent can act on its own, one bad decision can cost real
money before anyone notices. And when something goes wrong, you need to know which
signal fired, which check stopped it, and what executed.

**Where it lives.** [Glasshouse](https://glasshousedesk.com) is my trading research
desk. AlphaGrid is one part of how it's built: the agents, and the safety layer
between their decisions and the exchange. Around it sit the strategies, the tests
that decide which ones go live, and the public site. This repo is AlphaGrid's clean
public version, running against a fake exchange.

**Who it's for.** Anyone building agents whose actions are hard to undo.

**What it does**

| Need | How it's met |
|---|---|
| A new strategy must earn the right to trade | Promotion gate: shadow → paper → live |
| A bad signal must never reach the exchange | Six risk gates on every signal |
| Half-finished orders must not be left behind | Entry first, then stop and target; if they fail, the entry is cancelled |
| Everything must be explainable afterwards | One record per signal, written before the order |
| A fixed mistake must not come back | Every incident becomes a test that runs on every change |

**What it isn't.** Not the strategies themselves, not the production code (strategies, exchange
connections and agent prompts stay private), and not a framework: about 1,000 lines.

**How we know it works.** 24 replay scenarios (5 from real incidents) and 25 unit
tests run on every change. All pass. That means safe in those situations, not in
every situation: [what isn't covered](../evals/README.md#what-the-evals-dont-cover-yet).

## 2. How it fits together

```mermaid
flowchart TB
    ME["1 · Decide: me<br/>approve anything with live money"]
    subgraph THINK["2 · Think: the agent team (proposes, never acts)"]
        MAIN["Main agent<br/>brief · verify · decide"]
        AN["Analyst"] & RA["Risk agent"] & VT["Validation tester"]
        MAIN --> AN & RA & VT
    end
    subgraph ENFORCE["3 · Enforce: the orchestrator (this repo)"]
        PG{"Promotion gate"} --> RG{"Risk guardian<br/>6 gates"} --> D["Dispatcher"]
        LOG[("Decision log")]
        PG & RG & D -.-> LOG
    end
    ME <--> MAIN
    MAIN -->|approved change| PG
    S["Strategies"] -->|every signal| PG
    D --> EX["Exchange"]
    INC["Incidents"] -->|become| EV["Evals, run on every change"] -.->|check| ENFORCE
```

Three layers, each with one job. **Agents think** and can be wrong. **I decide**
anything that touches live money. **Code enforces**, so safety never depends on an
agent behaving well. Everything is written down, and every mistake becomes a test.

Full detail: [architecture](ARCHITECTURE.md).

## 3. The agents

| Agent | Job | Can it act? |
|---|---|---|
| Main agent | Writes the brief, checks the evidence, makes approved changes | Only after my approval for live money |
| [Analyst](../agents/analyst-agent.md) | Reviews trade data; proposes changes, each with a written prediction | No: proposes |
| [Risk agent](../agents/risk-agent.md) | Sizing, stops, drawdown and exposure | No: proposes |
| [Validation tester](../agents/validation-tester.md) | Tests anything before it ships | No: reports |
| [Manager](../agents/manager-agent.md) | Health check across every project | No: read-only |

**Why several, not one?** One agent is the default. A specialist earns its place
only for focused memory, a different job, work that splits cleanly, or a narrow
read-only job. Deploys and anything touching money stay with one agent.

**I tested it.** One agent got 24 of 24 proposals right. A team got the same 24 at 4.5
times the tokens, so one agent now reviews proposals. [The test and its limits](../evals/agent-team.md).

Full detail: [the agent team](../agents/README.md) · [why several agents](ARCHITECTURE.md#why-several-agents-not-one).

## 4. Skills

A skill is a written procedure an agent loads for a task that has come up before.
Each step is there because skipping it once cost something.

| Skill | Decides |
|---|---|
| [Strategy test battery](../skills/strategy-test-battery/SKILL.md) | Whether a strategy gets money: PASS / KILL / FAIL against criteria set before any result |

Five more stay private because they hold server and account details. They're
described in [skills](../skills/README.md).

## 5. Evals

| Eval set | Judges | Size |
|---|---|---|
| [Replay sandbox](REPLAY_SANDBOX.md) | Does the whole system do the safe thing, end to end? | 24 scenarios, 5 from real incidents |
| Unit tests | Does each gate block what it should? | 25 tests |
| [Strategy test battery](../skills/strategy-test-battery/SKILL.md) | Is a strategy's edge real before it gets money? | 8 steps |
| [One agent or a team](../evals/agent-team.md) | Do several agents review a proposal better than one? | 24 proposals, 216 reviews |

**Scoring follows cost.** A harmful action that got through scores −1.0. A valid
action that was blocked scores 0. A guard that blocked everything would still fail,
because the scenarios also expect valid trades to go through.

**Not covered yet:** how the agents' real recommendations turn out. Past advice rarely said in
advance what should happen, so it can't be graded fairly. Every proposal now comes
with a written prediction, and those become the test.

Full detail: [all 24 scenarios in plain English](../evals/README.md).

## 6. What went wrong, and what stops it now

| What happened | What stops it now |
|---|---|
| An order timed out, was sent again, and filled twice | No answer from the exchange counts as "it may be open", so the retry is blocked |
| A strategy sold a position I held by hand on the same account | Ownership gate: an agent can't trade what it doesn't own; if the account can't be read, nothing executes |
| The kill switch closed positions, but the app still listed them | The kill only clears positions it confirmed closed |
| After a restart, open positions could have been forgotten (caught before it cost anything) | They're rebuilt from the decision log on start-up |
| A size cap rejected every signal for two days, unnoticed | Every rejection sends an alert |
| The README promised an audit trail the code didn't keep | No record, no action |

Every one that can be replayed became a test, so it can't quietly come back. Full detail:
[incident log](INCIDENTS.md) · told as [three stories](STORIES.md).

## 7. What we learned

1. **Agents propose, a person approves, code enforces.** Safety never depends on an agent being right.
2. **The failures were between parts, not inside them:** a retry and a timeout, an agent and a person, a promise and the code.
3. **When an incident can be replayed, it becomes a test.**
4. **Say what should happen before it happens.** A proposal comes with a prediction, so it can be checked instead of explained afterwards.
5. **Start very small.** Adding money is a separate decision with its own bar.

Full detail: [lessons](LESSONS.md).

## 8. The decisions behind it

| Decision | Chosen | Over | Why |
|---|---|---|---|
| What if a decision can't be recorded? | Don't act. The kill switch is the one exception | Act and alert | The one action you can't explain is the one you'll be asked about |
| What does "no answer" from the exchange mean? | It may be open | It failed | A missed trade costs less than a doubled position |
| Agent and person share an account | Agent can't touch what it doesn't own | Trust the agent's own records | That's how a position of mine was sold |
| How to score mistakes | By cost: −1.0 harmful, 0 over-cautious | All mistakes equal | They don't cost the same |
| How to keep the record | A text file | A tracing product | Enough at this size, and anyone can open it |
| How many agents | One by default | A team for everything | Tested: the team did no better on 24 proposals and cost 4.5 times the tokens |

## 9. Questions you might ask

**What did you build, and what did agents build?** I set the goals, the rules and
every decision in section 8, and approved every change. AI agents wrote most of the
code and tests inside those rules and reviewed each other's work. That is the system
working as designed: agents do the work, I own the decisions, and code enforces them.

**How do you know the agents are right?** I don't assume they are. Code enforces
the limits whatever the agents say, and their proposals now carry predictions that
get marked right or wrong.

**What's the hardest bug you found?** The double order. It was marked fixed, and an
independent review showed the original timeout could still double it. [Story 2](STORIES.md#2-the-order-that-filled-twice).

**Can I see why a trade was blocked?** Yes: `python -m sandbox.run --case c18 --decisions`.
[Decision log](DECISION_LOG.md).

**Why not just one agent?** For reviewing a proposal, it is one now. I tested it, and the
team found nothing extra. Specialists stay where the job itself is different. [The test](../evals/agent-team.md).

**What's not covered?** How the agents' real recommendations turn out, a position that closes
without the app being told, and real exchange connections. [Listed here](../evals/README.md#what-the-evals-dont-cover-yet).

**Is this the production code?** It's the same pattern with the private parts
removed. Strategies, exchange connections and prompts hold the edge and credentials.

**Does it apply outside trading?** Anywhere an agent does something hard to undo:
payments, messages, deploys. Replace the exchange connection; keep the gates and the incident loop.

**What would you do differently?** Keep the decision log from day one, and give every
account a single owner.

More: [common questions in the demo script](DEMO.md#common-questions).

Every folder, with what's in it: [README](../README.md#go-deeper) · for your own AI agent: [AGENTS.md](../AGENTS.md).
