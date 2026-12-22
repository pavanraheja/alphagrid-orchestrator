# What we learned

Glasshouse is a trading research desk. AlphaGrid is the agent infrastructure
inside it, and this repo is AlphaGrid's clean public version. These are the
lessons that shaped it.

## Running agents

| What went wrong | What we learned | What we do now |
|---|---|---|
| A retried order filled twice | "It timed out" doesn't mean "it didn't happen" | No answer counts as "it may be open", so the retry is blocked as a duplicate |
| A strategy sold a position held by hand on the same account | An agent must know what it owns | The ownership gate. If the account can't be read, nothing executes |
| The kill switch closed positions, but the app still listed them | After a stop, the record has to match reality | The tracker is cleared on a kill, and a replayed case checks it |
| Open positions were forgotten after a restart | Show a known gap instead of hiding it, then fix it | Open positions are rebuilt from the decision log on start-up |
| This repo's README said audits need a record of every decision. The code didn't keep one | Test your own claims the way you test your code | One record per signal, written before the order. [No record, no action](DECISION_LOG.md) |
| I had a second agent argue against every proposal, without checking that it helped | More agents isn't automatically better. Test it against one | One agent reviews a proposal. [The test](../evals/agent-team.md) |
| A size cap rejected every signal for two days, and nobody noticed | Silence looks the same as "nothing to do" | Every rejection sends an alert |

Full details of the incidents, with what each one cost: [incident log](INCIDENTS.md). Three of them told as stories: [STORIES.md](STORIES.md).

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
3. **Say what should happen before it happens.** A proposal comes with a prediction, so it
   can be checked later instead of explained afterwards.
4. **Start very small.** First real-money trades use the smallest practical size.
   Adding money is a separate decision with its own bar.
