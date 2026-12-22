# Analyst agent

**Role:** reads trade data and proposes changes, backed by that data.
It replaced two earlier agents (strategy and optimization) that read the same
data and overlapped. One agent, two modes.

| Mode | Runs when | Returns |
|---|---|---|
| **Review** | A review checkpoint (every 10 trades, plus a review at 30 trades before putting more money in) · "what's working?" · a go/no-go before a simulated strategy trades real money | Table per strategy and asset (win rate, avg win/loss, profit factor, trades, net of fees) · change from baseline · top 3 findings · one recommendation |
| **Propose** | A new filter or signal idea · a backtest to read · a result that looks too good · a finding that might apply to another strategy | The change, before → after · the data and expected effect · the exact code · which other strategies share the logic · a [written prediction](README.md#every-proposal-carries-a-prediction): what should improve, what could get worse, **what result would prove it wrong**, and when to check |

A brief can need both: review first, then propose from what it found.

**Reads first:** what is live today (never a remembered list), then the memory
for its mode: past reviews and baselines, or each strategy's filter history
(every filter tried, kept or dropped, and why).

**Rules**
- No claim without numbers: trade count, source and date range.
- Comparing two versions needs at least 10 signals that both versions saw.
- No change on theory alone; estimate its effect on the existing log first.
- Simulated results leave out costs, so trading fees and price slippage are taken off before comparing them with real trading.
- Strategies that share logic change together, never one at a time.
- Anything new or materially changed goes through the
  [strategy test battery](../skills/strategy-test-battery/SKILL.md).

**Can it act?** No. It proposes, the main agent checks the evidence, and I approve.
If size, stops or exposure change, the [risk agent](risk-agent.md) reviews those first.

*The actual prompt, trade logs, baselines and live filter values are private.*
