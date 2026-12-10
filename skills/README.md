# Skills

A **skill** is a written procedure an agent loads when a task comes up that
has happened before. An agent page in [`../agents`](../agents/README.md) says
*who* does the work and what they may do. A skill says *how* that kind of work
is done, step by step, including the checks that must pass before it counts
as finished.

Skills exist because the same mistakes kept coming back when a procedure lived
only in someone's head (or in a prompt that was rewritten every time). Each
step in a skill is there because skipping it once cost something: the
"Lessons" section of each skill says what.

## How a skill is used

```
 task comes in ("is this edge real?")
   → main agent picks the agent  (strategy agent)
   → the agent loads the skill    (strategy test battery)
   → follows its steps, returns a verdict with numbers
   → main agent checks the verdict against the skill's "before calling it finished" list
   → I approve anything that touches live money
```

A skill is a plain Markdown file with a short header (`name`, and a
`description` that says when to use it), so any agent runtime that reads
files can use it. These were written for Claude Code.

## Skills in this repo

| Skill | Used by | What it decides |
|---|---|---|
| [Strategy test battery](strategy-test-battery/SKILL.md) | [Strategy agent](../agents/strategy-agent.md), [Validation tester](../agents/validation-tester.md) | Whether a strategy gets money: PASS / KILL / FAIL against criteria set before any result |

## Skills that stay on my Mac

These are described, not published: they contain server addresses, account
details or strategy values.

| Skill | What it does | Can it act? |
|---|---|---|
| Live status | Lists every open live position and what protects it (stop, target, kill state), across accounts and executors | No: read-only |
| Lab status | One report on the research lab: paper positions, recent verdicts, strategies close to graduating, anomalies | No: read-only |
| Audit | Single-screen health table of every server, service, scheduled job and backup | No: read-only |
| Deploy | The mandatory deploy sequence: back up the target, copy, restart, verify the first outcome | Yes, only when I run it by hand; an agent cannot trigger it |
| Daily | Sweeps live state and open items, produces a ranked list split into "agent can do now" and "waiting on me" | Proposes; acts only with approval |

The public strategy test battery is the same procedure as the private one,
with file paths, fee numbers and scripts removed.
