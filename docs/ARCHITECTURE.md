# Architecture: who thinks, who decides, what enforces

The system has three layers. Each one answers a different question, and each
can stop a change the layer above it let through.

```mermaid
flowchart TB
    subgraph L1["1 · Decide: a person"]
        ME["Me<br/>approve anything that touches live money"]
    end
    subgraph L2["2 · Think: the agent team (proposes, never acts)"]
        MAIN["Main agent<br/>writes the brief · checks evidence · decides"]
        AN["Analyst agent<br/>review the log · propose a change"]
        RA["Risk agent<br/>size, stops, exposure"]
        VT["Validation tester<br/>does it work as built"]
        MA["Manager agent<br/>health of everything · read-only"]
        MAIN --> AN & RA & VT
        MA -.-> MAIN
    end
    subgraph L3["3 · Enforce: the orchestrator (this repo, runs on every signal)"]
        PG["Promotion gate<br/>shadow → paper → live"]
        RG["Risk guardian<br/>6 gates"]
        DP["Dispatcher<br/>two-stage entry"]
        LOG[("Decision log<br/>every signal, every check")]
        PG --> RG --> DP
        PG & RG & DP -.-> LOG
    end
    ME <--> MAIN
    MAIN -->|approved change| PG
    STRAT["Strategies<br/>(send signals)"] -->|every signal| PG
    DP --> EX["Exchange"]

    classDef person fill:#14213D,color:#F6F5F1,stroke:#14213D
    classDef agent fill:#E8EFFC,color:#14213D,stroke:#2459C2
    classDef guard fill:#FBEADC,color:#14213D,stroke:#B4520F
    class ME person
    class MAIN,AN,RA,VT,MA agent
    class PG,RG,DP,LOG guard
```

| Layer | Question it answers | Runs when | Can it move money? |
|---|---|---|---|
| **1 · Me** | Should we do this at all? | Any change with live money | Only by approving |
| **2 · Agent team** | What should change, and is the evidence real? | When there's a question: a new idea, a review, a loss streak | **No.** It proposes and reports |
| **3 · Orchestrator** | Is *this signal*, right now, safe to execute? | Every signal, in milliseconds | Yes, but only through the gates |

**The key point:** safety does not depend on the agents behaving. An agent can
be wrong, and a person can approve something wrong. The orchestrator still
checks every signal, whoever approved the strategy that sent it. And it writes
down every decision before acting on it, so "why did that happen?" has an
answer: see the [decision log](DECISION_LOG.md).

## What each agent does

| Agent | Its one job | Returns | Remembers |
|---|---|---|---|
| **Main agent** | Turns a question into a brief, hands it to the right specialist, checks the evidence itself | A decision for me, with the evidence | Everything, through the shared memory index |
| **Analyst agent** | Reads the trade log (review) and proposes changes (propose) | Review: table, change from baseline, top 3 findings. Propose: the change, its data, what would prove it wrong | Past reviews and baselines; every filter tried per strategy, kept or dropped, and why |
| **Risk agent** | Recommends sizing, stops, drawdown and exposure limits | Go / no-go with numbers, three reasons at most | Sizing rules, past risk events and their fixes |
| **Validation tester** | Tests that something works as built, before it ships | Pass / fail per test, severity | Failure patterns from past test runs |
| **Manager agent** | Looks across all projects for anything broken or overdue | Broken · due · housekeeping · up to 3 improvements | The registry of every automation |

Each agent's full page is in [`agents/`](../agents/README.md).

## How one change flows through them

A new filter idea for a strategy, from question to live:

```mermaid
sequenceDiagram
    actor Me
    participant Main as Main agent
    participant AN as Analyst agent
    participant RA as Risk agent
    participant VT as Validation tester
    participant Orch as Orchestrator
    Me->>Main: "Should we add this filter?"
    Main->>AN: brief + that strategy's filter history
    AN-->>Main: change, before → after, data, written prediction
    opt only if size, stops or exposure change
        Main->>RA: how much, with what stop?
        RA-->>Main: go / no-go, with numbers
    end
    Main->>VT: test the change (strategy test battery)
    VT-->>Main: pass / fail per test
    Main->>Main: checks the evidence itself
    Main->>Me: recommendation + evidence
    Me->>Main: approve
    Main->>Orch: deploy in shadow
    Note over Orch: shadow → paper → live, only when its numbers clear the gate
    Orch->>Orch: six gates on every signal, from then on
    Main->>AN: on the check date: was the prediction right?
```

Two things connect the agents, and neither is the agents talking to each other:

- **The main agent.** Specialists never hand work to each other directly.
  Every hand-off goes through the main agent, which checks what came back
  before passing it on. One agent's mistake doesn't flow unchecked into the next.
- **Memory files.** Each specialist reads its own memory before a task and
  adds to it after. That's how they get better over time without retraining.

Where the other pieces plug in:

- **[Skills](../skills/README.md)** are the procedures an agent follows for a
  recurring task. The strategy test battery is the one the validation tester runs above.
- **[Evals](../evals/README.md)** check the orchestrator on every push, so
  layer 3 is proven, not assumed.
- **[Incidents](INCIDENTS.md)** become new evals, so layer 3 gets stricter
  every time something goes wrong.

## Why several agents, not one?

One agent could do all of this, and for small questions it does: the main
agent answers directly without a specialist. Separate agents earn their
place in four situations:

1. **Focused memory.** Each specialist loads only its own history: one
   strategy's filter record, or past risk events. One agent loading everything
   would have more to read and more chances to apply the wrong strategy's lesson.
2. **A different job.** The risk agent answers its own question: how much, with
   what stop, and how much exposure in total. That isn't a second opinion on
   someone else's review.
3. **Parallel work that splits cleanly.** Reviewing five strategies is five
   independent jobs. Separate agents run them at once, and the main agent
   reconciles the totals.
4. **A clear boundary on what each may do.** The manager agent is read-only
   across every project. Giving it one narrow job keeps that easy to check.

**What didn't earn its place: a second agent to argue against every proposal.** I
tested it on 24 proposals. One agent got all 24 right, and so did the team, at 4.5
times the tokens. Reviewing a proposal is now one agent's job.
[The test and its limits](../evals/agent-team.md).

## When it stays one agent

Splitting work has a cost: more hand-offs, more places to lose detail. So the
default is one agent, and some work is never split:

| Work | Agents | Why |
|---|---|---|
| A simple question or lookup | One | Nothing to gain from splitting |
| Deploy → restart → verify | One, never in parallel | Each step depends on the last; parallel agents here make things worse |
| Anything touching live money | One, plus my approval | Sequential and hard to undo |
| Reviewing one proposal | One | In my test, a team did no better and cost 4.5 times the tokens |
| Reviewing several strategies | Several, one per strategy | Independent, and the totals get checked centrally |
| A large risk or capital decision | 2–3 independent views + 1 challenger | Mistakes cost most here. This follows the research below; my own test covered only the review of written proposals |

This rule comes from published research on scaling agent systems
(arXiv 2512.08296): what decides whether several agents help is how well the
split matches the task, not how many agents there are.

## What we simplified

- **Strategy + optimization became one analyst agent** (December 2026). Both
  read the same trade data and their briefs overlapped. The analyst now has
  two modes, review and propose, and reads the notes both old agents kept.
- **The risk agent no longer argues against every proposal** (December 2026).
  [A test](../evals/agent-team.md) showed no gain from it.
- **What stays separate, and why:** the risk agent, for sizing and exposure, and
  the manager agent (read-only health checks).
- **The validation tester stays general-purpose.** Its trading-specific steps
  live in a written checklist, the [strategy test battery](../skills/strategy-test-battery/SKILL.md).
