# Does a team of agents review better than one?

**No, not on this test.** One agent got all 24 proposals right, and so did the team.
The team used 4.5 times the tokens and took almost four times as long. So reviewing a
written proposal is now one agent's job.

## The question

I had a separate risk agent argue against every proposal, on the idea that a second
agent catches what the first one misses. I'd never measured it. When asked
"why not just one agent?", I had a reason but no evidence.

## The test

Three setups, with the same model, cases and rules:

| Setup | How it works |
|---|---|
| **A. One agent** | Reads the case and decides |
| **B. One agent, second look** | Reviews, argues against itself, then decides |
| **C. Team** | An analyst reviews, a separate risk agent argues against it, a main agent decides |

B and C both take three steps. So a gap between them would point to the agents being
separate, not to extra steps.

- **24 trading proposals:** 12 flawed, 12 sound. 7 are real, 12 adapted from real
  lessons, 5 made up to test a point. I approved the right answers before anything ran.
- **Bold and cautious proposals on both sides,** so rejecting everything would score badly.
- **Each setup reviewed each case three times:** 216 reviews.
- **No hints:** no memory, tools or project files, only the case and the rules.
- **Pass rule written first:** the team had to miss at least 2 fewer flawed proposals
  than B, and wrongly reject at most 1 more sound one.
- **Locked before the first run:** cases, answers, prompts and pass rule.

## The result

| | A. One agent | B. Second look | C. Team |
|---|---|---|---|
| Flawed proposals missed (of 12) | 0 | 0 | 0 |
| Sound proposals wrongly rejected (of 12) | 0 | 0 | 0 |
| Cases where the three runs disagreed | 0 | 0 | 0 |
| Right verdict, but not for the expected reason (of 36) | 3 | 2 | 3 |
| Tokens per review, in and out | 2,360 | 10,855 | 10,644 |
| Seconds per review | 11 | 34 | 41 |

**The team fails the pass rule.** Once B missed nothing, the team couldn't pass: there was
nothing left to improve.

All eight "expected reason" misses are on one case. Every run spotted the expected problem in
its working, but gave a different valid reason in its final answer. A model graded the reasons,
and it was inconsistent here: it passed one of the nine near-identical answers.

## What changed

- **Reviewing a proposal:** the main agent, in one pass. The analyst still writes it.
- **The risk agent** keeps its own job: position size, stops and exposure. It no longer
  argues against every proposal by default.
- **Unchanged:** the evidence is still checked, I still approve anything with live money,
  and code still enforces the limits.

## What this doesn't show

- **The cases may have been too easy.** With no mistakes to fix, the team had no room to
  do better. Harder cases could separate the setups.
- **24 cases is a small set.** All correct here doesn't mean always correct.
- **The evidence was already written down.** In real work an agent also has to find it.
  This test says nothing about that, or about work that splits into parallel jobs.
- **The same model family wrote the cases, took the test and graded the reasons.** I approved the answers,
  but outside cases would be a stronger check.
- **It tested the structure,** not my exact production prompts, which hold past decisions.

**Next:** when a real review gets something wrong, that proposal joins the set. If one agent
starts missing cases, the team gets another test.

The cases and prompts stay private because they contain strategy details.
