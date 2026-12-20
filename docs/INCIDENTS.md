# Incident log

Every mistake that reached production, plus one the sandbox caught first: what it cost, and what now stops it
from happening again. If a mistake can be replayed, it becomes a case in
[`sandbox/cases.yaml`](../sandbox/cases.yaml) and runs on every push, so a
fixed mistake can't quietly come back.

```mermaid
flowchart LR
    A["Something goes wrong<br/>in production"] --> B["Write it as a case:<br/>what should have happened"]
    B --> C["Run it: it fails<br/>for the same reason"]
    C --> D["Fix the code"]
    D --> E["Run every case:<br/>new one passes,<br/>old ones still pass"]
    E --> F["CI runs it<br/>on every push"]
    F -.->|next incident| A
```

## The log

| # | What happened | Cost | Case | What stops it now | Status |
|---|---|---|---|---|---|
| 1 | A timed-out entry was retried while the first order was still live. The order filled twice. | Double the intended position | [c05](../sandbox/cases.yaml), [c22](../sandbox/cases.yaml) | No answer from the exchange counts as "it may be open" in [`dispatch.py`](../orchestrator/dispatch.py), so the duplicate gate blocks the retry. c22, the timeout itself, was added in December 2026: until then only the simple retry was covered | Fixed |
| 2 | A strategy and I both held the same asset on one account. The strategy's exit sold **my** position and booked the proceeds as strategy profit. | A position I hadn't decided to sell, and a strategy record that looked better than it was | [c18](../sandbox/cases.yaml), [c19](../sandbox/cases.yaml) | Ownership gate in [`risk_guardian.py`](../orchestrator/risk_guardian.py): an agent may not trade an asset the account holds outside the orchestrator, and if the account can't be read, nothing executes | Fixed |
| 3 | The kill switch closed positions at the exchange, but the app kept listing them. After a revive, valid entries were blocked as duplicates. | Missed trades after every kill | [c17](../sandbox/cases.yaml) | Tracker cleared on kill in [`main.py`](../orchestrator/main.py) | Fixed |
| 4 | Open positions were tracked in memory. After a restart, a retried signal couldn't see a position still open at the exchange. Found while building the sandbox, before it cost anything. | Possible double position after a restart | [c16](../sandbox/cases.yaml) | Open positions are rebuilt from the [decision log](DECISION_LOG.md) on start-up. An order whose result was never recorded counts as open and sends an alert | Fixed |
| 5 | A size cap rejected every signal from one strategy for two days. It went unnoticed for two days. | A two-day test that tested nothing | Not a case: this pattern has no size cap | Here, every rejection sends an alert ([`main.py`](../orchestrator/main.py)), so a run of rejections is visible the same day | Covered |

## How to read it

- **Cost decides priority.** A harmful action that went through (rows 1, 2), or could (row 4),
  is fixed before a valid action that was blocked (rows 3, 5). The sandbox
  scores them the same way: a missed block is −1.0, an over-block is 0.
- **A fix isn't done until it has a case.** The case proves the fix works and
  raises the alarm if it ever stops working.
- **Known gaps stay visible.** Row 4 was printed on every sandbox run until it was
  fixed. No replay case is failing today. What isn't covered is listed in
  [evals](../evals/README.md#what-the-evals-dont-cover-yet).

To see why any single signal was allowed or blocked: [decision log](DECISION_LOG.md).

Mistakes in *testing strategies* (look-ahead in a backtest, fills the market
would never give, fees left out of paper trading) are a different kind. They
are recorded as lessons in the
[strategy test battery](../skills/strategy-test-battery/SKILL.md), which every
strategy passes before it gets money.
