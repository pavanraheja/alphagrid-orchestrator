# Strategy agent

**Role:** evaluates strategy changes and new ideas, backed by data.

**Runs when:** a new filter or signal idea comes up · a backtest needs reading ·
a result looks too good · a finding on one strategy might apply to another.

**Reads first:** its memory file, which holds each strategy's history: every
filter tried, kept or dropped, and the data behind the decision.

**Returns:**
- **Change:** the exact parameter, before → after
- **Data:** trade count, source, expected effect on win rate and profit factor
- **Code:** the exact edit
- **Mirror required:** yes/no, and which other strategies share the logic

**Rules**
- No change on theory alone. Every recommendation cites its trade count.
- A/B conclusions need at least 10 paired signals.
- Estimate the effect on the existing trade log before anything goes live.
- Strategies that share logic are changed together, never one at a time.
- Anything new or materially changed goes through the
  [strategy test battery](../skills/strategy-test-battery/SKILL.md) first.

**Can it act?** No. It proposes; the main agent verifies and I approve.

*The actual prompt, the live filter values and strategy file paths are on my Mac.*
