# Three stories

Each one takes under a minute to read: what happened, what I decided, what changed,
and how to see it for yourself. No code needed.

## 1. The agent that sold my position

**What happened.** I held an asset by hand on the same account a strategy was trading.
When the strategy exited, it sold my position too, and booked the money as its own profit.

**Why it mattered.** I lost a position I hadn't decided to sell. And the strategy's record
looked better than it was, which is worse, because that record decides whether it gets
more money.

**What I decided.** The easy fix was a rule: "don't trade by hand on that account". But
rules like that depend on someone remembering. I made the system check who owns what
before every trade, and block the trade if it can't tell.

**What changed.** An agent can't touch an asset it didn't open. The incident is replayed
on every code change.

**See it.** `python -m sandbox.run --case c18 --without ownership_gate` shows it going
wrong. Remove `--without ownership_gate` and it's blocked.

## 2. The order that filled twice

**What happened.** In the first production run, an order timed out, so the system sent it
again. The first one had gone through. I ended up with twice the position I wanted.

**Why it mattered.** Nothing was broken in the usual sense. Every part did what it was
told. The mistake was believing that "no answer" means "it didn't happen".

**What I decided.** Treat a repeated signal as a risk, not a convenience. Better to miss a
valid trade than to double a position, because the two mistakes don't cost the same.

**What changed.** If the exchange doesn't answer, the order counts as open, the retry is
blocked, and I get an alert to check. This repo's first test only covered a simple
retry. A later review replayed the timeout itself and the order still doubled, so that is
now fixed and tested too.

**See it.** `python -m sandbox.run --case c22`

## 3. The audit trail that wasn't there

**What happened.** This repo's README says you must be able to tell which signal fired,
which check stopped it, and what executed. In December 2026 I had an AI agent test that claim
against the code: send four signals, then look for the record. There wasn't one. Rejections sent
an alert, and then the detail was gone.

**Why it mattered.** The tests were passing. None of them was asking this question,
so nothing would have shown the gap until the day I needed the answer.

**What I decided.** I looked at tracing products and chose a plain text file, because
at this size anyone can open it. The harder choice was what to do when the record can't
be written. I chose **no record, no action**. The kill switch is the one exception:
stopping never waits for the record.

**What changed.** Every signal now has an id and a full record. It also closed a
known gap: the app used to forget its open positions after a restart, and
now it rebuilds them from the log.

**See it.** `python -m sandbox.run --case c18 --decisions`, then
`python -m sandbox.run --case c16`

## What the three have in common

None of them was a wrong prediction by a model. Each was a gap between parts that
worked on their own: an agent and a person, a timeout and a retry, a promise and the code.

That's why the safety here doesn't depend on the agents being right. **Agents propose,
a person approves, code enforces, and everything is written down.**

The full list: [incident log](INCIDENTS.md) · [what we learned](LESSONS.md) ·
[7-minute demo script](DEMO.md)
