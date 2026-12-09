---
name: strategy-test-battery
description: Test a trading strategy before it gets money: pre-registered criteria, look-ahead check against the live signal code, executable entries, realistic fills and costs, multiple-testing correction, then forward paper. Use when asked "is this edge real?", "can this go live?", when someone shares a trader's claim, or when a paper or live result diverges from its backtest.
---

# Strategy test battery

Most strategy ideas die here, and that's the point: each one is killed by its
own pre-set criteria rather than by opinion. Of 60+ ideas assessed, 4 were promoted.

## Steps

1. **Pre-register before any result.** Write down the hypothesis, universe,
   entry and exit, costs, and the PASS and KILL criteria. Later changes are
   dated amendments and count as extra trials.
2. **Look-ahead check.** Replay the *live* signal code bar by bar over a recent
   window and compare its signal rate with the backtest's. A gap of more than 2×
   means the backtest is seeing the future until proven otherwise. Watch for
   libraries that confirm a pattern using later bars.
3. **Executable entry.** Decide only with information that exists at that
   moment. A value read at a bar's close cannot trigger a fill inside that bar.
   Backtest exactly the order the executor will place.
4. **Realistic fills.** Resolve fills on a finer timeframe. A bar that touches a
   price level is not a fill at that level.
5. **Real costs.** Fees per leg, slippage by liquidity, funding. Express cost as a
   share of the stop distance to see what it does to each trade.
6. **Both directions.** Never assume a losing signal works in reverse. Simulate
   the reverse; costs apply both ways.
7. **Robustness.** Out-of-sample results after costs, consistency across years,
   both long and short, results without the top contributors, capacity at the
   target size, maximum drawdown, a Sharpe ratio deflated for the number of
   trials, and controls (random entries, shuffled labels, the best simple factor).
8. **Forward paper** with real fills and fees, against a pre-set gate (minimum
   days, minimum trades, minimum result after costs). Then the smallest live size
   the exchange accepts, only with approval, and the orchestrator's promotion gate.

## Before calling it finished

- A verdict of PASS, KILL or FAIL against the pre-registered criteria, with the numbers.
- The result recorded in the research scorecard, whatever the verdict.

## Lessons that shaped these steps

- A strategy with an excellent backtest fell below break-even on real fills.
  Most of the gap was look-ahead in the signal and fills the market would never
  have given. Step 2 and step 4 exist because of it.
- A factor that looked strongly profitable when reversed was negative after costs.
  Step 6 exists because of it.
- Paper trading that modelled no fees overstated results. Step 5 applies to paper too.
- A live launch failed on the exchange's minimum order size. Step 8 checks it first.
- Viral trading claims usually didn't survive a comparison with simply holding
  the benchmark. Test that before anything else.

*The scripts, data and research scorecard are on my Mac.*
