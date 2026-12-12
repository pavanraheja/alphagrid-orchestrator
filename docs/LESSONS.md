# What we learned

Glasshouse is a trading research desk. AlphaGrid is the agent infrastructure
inside it, and this repo is AlphaGrid's clean public version. These are the
lessons that shaped it.

## Running agents

| What went wrong | What we learned | What we do now |
|---|---|---|
| A retried order filled twice | "It timed out" doesn't mean "it didn't happen" | Two-stage entry, and a duplicate gate that blocks the second order |
| A strategy sold a position held by hand on the same account | An agent must know what it owns | The ownership gate. If the account can't be read, nothing executes |
| The kill switch closed positions, but the app still listed them | After a stop, the record has to match reality | The tracker is cleared on a kill, and a replayed case checks it |
| Open positions are forgotten after a restart | Show a known gap instead of hiding it | Still open here. It prints on every sandbox run |
| A size cap rejected every signal for two days, and nobody noticed | Silence looks the same as "nothing to do" | Every rejection sends an alert |

Full details, with what each one cost: [incident log](INCIDENTS.md).

## Testing strategies

| What went wrong | What we learned |
|---|---|
| An excellent backtest fell below break-even on real fills | Check that the test can't see the future, and only count fills the market would have given |
| A losing signal looked profitable when reversed, then lost money after costs | Test the reverse as its own idea, with costs |
| Paper trading left out fees, so results looked too good | Charge fees and slippage on paper too |
| A live launch failed on the exchange's minimum order size | Check order limits before going live |

The full procedure: [strategy test battery](../skills/strategy-test-battery/SKILL.md).

## The rules behind it

1. **Agents propose, a person approves, code enforces.** Safety never depends on
   an agent behaving well.
2. **When an incident can be replayed, it becomes a test.** A fixed mistake
   can't quietly come back.
3. **Start very small.** First real-money trades use the smallest practical size.
   Adding money is a separate decision with its own bar.
