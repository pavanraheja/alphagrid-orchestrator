"""
Decision log: one permanent record of what was asked, what was decided, and what happened.

Every signal gets an id. Each thing that happens to it is one JSON line in
state/decisions.jsonl carrying that id:

    decision   what was asked, the result of every check, and the verdict
    execution  what the exchange did with it (only if it was allowed)
    close      how the position ended

The decision is written BEFORE the order goes out. If it can't be written, the
order isn't sent: no record, no action. An allowed decision with no execution
line therefore means the process stopped halfway, which is worth knowing.

Because the log holds every fill and every close, it is also how the app
remembers its open positions after a restart (sandbox case c16).

    python -m orchestrator.decision_log                 # the last 20 signals, in plain English
    python -m orchestrator.decision_log --id 3f9a1c2b   # one signal, start to finish
"""

import argparse
import json
import os
import threading
import uuid
from datetime import datetime, timezone

DEFAULT_PATH = "state/decisions.jsonl"


class DecisionLog:
    """Append-only. Lines are added, never edited or removed."""

    def __init__(self, path: str = DEFAULT_PATH):
        self._path = path
        self._lock = threading.Lock()

    @staticmethod
    def new_id() -> str:
        return uuid.uuid4().hex[:8]

    def record(self, event: str, **fields) -> None:
        """Write one line and make sure it reached the disk. Raises if it didn't."""
        line = json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           "event": event, **fields}, default=str)
        with self._lock:
            self._write(line)

    def _write(self, line: str) -> None:
        os.makedirs(os.path.dirname(self._path) or ".", exist_ok=True)
        torn = False  # a crash mid-write leaves half a line: don't glue the next record onto it
        if os.path.exists(self._path) and os.path.getsize(self._path):
            with open(self._path, "rb") as f:
                f.seek(-1, os.SEEK_END)
                torn = f.read(1) != b"\n"
        with open(self._path, "a") as f:
            f.write(("\n" if torn else "") + line + "\n")
            f.flush()
            os.fsync(f.fileno())

    def read(self) -> list:
        """Every record, oldest first. A half-written line is skipped."""
        if not os.path.exists(self._path):
            return []
        out = []
        with open(self._path) as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return out

    def open_positions(self) -> list:
        """What should still be open, rebuilt from the log.

        Only a definite end removes a position: the exchange refused it, it closed, or a
        kill confirmed it flat. An allowed signal with an unknown result, or none at all,
        counts as open. Assuming it isn't could double the position.
        """
        found = {}
        for r in self.read():
            if r["event"] == "decision" and r["verdict"] == "allowed":
                found[r["id"]] = {"primary_id": None, "signal_id": r["id"], "asset": r["asset"],
                                  "direction": r["direction"], "strategy": r["strategy"], "confirmed": False}
            elif r["event"] == "execution" and r["id"] in found:
                if r["result"] == "failed":
                    del found[r["id"]]
                else:
                    found[r["id"]].update(primary_id=r["primary_id"], confirmed=r["result"] == "filled")
            elif r["event"] == "close":
                found.pop(r["id"], None)
            elif r["event"] == "kill":
                for sid in r["closed"]:
                    found.pop(sid, None)
        return list(found.values())


def explain(records: list) -> list:
    """Turn records into plain-English lines, grouped so each signal reads start to finish."""
    by_id, order = {}, []
    for r in records:
        key = r.get("id") or f"_{len(order)}"
        if key not in by_id:
            by_id[key] = []
            order.append(key)
        by_id[key].append(r)

    out = []
    for key in order:
        group = by_id[key]
        for r in group:
            when = r["ts"][11:19]
            if r["event"] == "decision":
                out.append(f"{when}  [{r['id']}] {r['strategy']} asks: {r['direction']} {r['asset']}, size {r['size']}")
                for name, result in (r.get("checks") or {}).items():
                    out.append(f"            {name:<15} {result}")
                why = f": {r['reason']}" if r.get("reason") else ""
                out.append(f"          → {r['verdict'].upper()}{why}")
            elif r["event"] == "execution":
                out.append(f"{when}    exchange: {r['result']}" + (f" ({r['error']})" if r.get("error") else ""))
            elif r["event"] == "close":
                out.append(f"{when}    closed: {r['pnl_pct']:+.2f}%")
            else:
                out.append(f"{when}  {r['event'].upper()}" + (f": {r['reason']}" if r.get("reason") else ""))
                if r.get("still_open"):
                    out.append(f"          ! not confirmed closed: {', '.join(r['still_open'])}. Check the exchange")
        events = {r["event"] for r in group}
        if any(r.get("verdict") == "allowed" for r in group) and "execution" not in events:
            out.append("          ! allowed, but no result was recorded: check the exchange")
    # signals come from outside: show control characters instead of sending them to the terminal
    return ["".join(c if c.isprintable() else repr(c)[1:-1] for c in line) for line in out]


def main() -> None:
    ap = argparse.ArgumentParser(description="Read the decision log in plain English.")
    ap.add_argument("--path", default=DEFAULT_PATH)
    ap.add_argument("--id", help="show one signal, start to finish")
    ap.add_argument("--last", type=int, default=20, help="how many signals to show")
    args = ap.parse_args()

    records = DecisionLog(args.path).read()
    if args.id:
        records = [r for r in records if r.get("id") == args.id]
    else:
        ids = [r["id"] for r in records if r["event"] == "decision"][-args.last:]
        records = [r for r in records if "id" not in r or r["id"] in ids]
    print("\n".join(explain(records)) or "Nothing recorded yet.")


if __name__ == "__main__":
    main()
