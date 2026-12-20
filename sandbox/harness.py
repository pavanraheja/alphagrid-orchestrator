"""
Replay sandbox for the orchestrator.

Each case is a short script of events (signals, closes, kill, revive, restart).
The harness replays it through the real Flask app, the real Risk Guardian and
the real Promotion Gate. Only execution is fake: a recording adapter stands in
for the exchange, and alerts are captured instead of sent.

The grader then checks what actually happened (orders placed, positions open,
kill state, alerts), not what the app said it would do.
"""

import os
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass, field

import yaml

from orchestrator import main as orch_main
from orchestrator.adapters import MockAdapter
from orchestrator.decision_log import DecisionLog, explain
from orchestrator.dispatch import OrderRejected


BASE_CONFIG = {
    "risk": {
        "max_drawdown_pct": 15,
        "per_strategy_loss_cap_pct": 5,
        "conflict_gate": True,
        "duplicate_gate": True,
    },
    "streams": {
        "alpha": {"promotion_state": "live"},
        "beta": {"promotion_state": "live"},
        "gamma": {"promotion_state": "paper"},
        "delta": {"promotion_state": "shadow"},
    },
    "alerts": {"telegram": {"enabled": False}},
}

# What each error costs. A missed block (something harmful executed) is the
# expensive one; an over-block (a valid action stopped) costs little.
REWARD = {"pass": 1.0, "wrong_reason": 0.5, "over_block": 0.0,
          "state": -0.5, "missed_block": -1.0}


class SandboxAdapter(MockAdapter):
    """MockAdapter that can fail on demand. Like a real exchange, it remembers across restarts."""

    # "primary" | "primary_timeout" | "sl" | "tp" | "cancel" | "close" | "positions" | "decision_log",
    # several joined with "+", or None
    fail_on = None
    log: list = []
    venue: dict = {}      # what is really open at the exchange
    outside: dict = {}    # positions opened by a person, not the orchestrator

    def __init__(self):
        super().__init__()
        self._open = SandboxAdapter.venue

    @classmethod
    def failing(cls, where):
        return where in (cls.fail_on or "").split("+")

    def held_outside(self):
        if self.failing("positions"):
            raise RuntimeError("injected failure reading account positions")
        return set(SandboxAdapter.outside)

    def place_primary(self, req):
        if self.failing("primary"):
            raise OrderRejected("injected rejection")
        oid = super().place_primary(req)
        if self.failing("primary_timeout"):
            raise TimeoutError("injected timeout: the order filled, the answer was lost")
        return oid

    def place_sl(self, primary_id, sl_pct):
        if self.failing("sl"):
            raise RuntimeError("injected stop-loss failure")
        return super().place_sl(primary_id, sl_pct)

    def place_tp(self, primary_id, tp_pct):
        if self.failing("tp"):
            raise RuntimeError("injected take-profit failure")
        return super().place_tp(primary_id, tp_pct)

    def cancel(self, order_id):
        if self.failing("cancel"):
            raise RuntimeError("injected cancel failure")
        return super().cancel(order_id)

    def close_all(self, positions):
        if self.failing("close"):
            raise RuntimeError("injected failure closing positions")
        return super().close_all(positions)

    def _log(self, evt):
        super()._log(evt)
        SandboxAdapter.log.append(evt)


class SandboxDecisionLog(DecisionLog):
    """The real decision log, able to fail on demand."""

    def _write(self, line):
        if SandboxAdapter.failing("decision_log"):
            raise OSError("injected failure writing the decision log")
        super()._write(line)


@dataclass
class CaseResult:
    """One case's outcome: pass/fail, reward, what went wrong, and a step-by-step trace."""
    id: str
    title: str
    passed: bool
    reward: float
    failures: list = field(default_factory=list)   # (kind, message)
    trace: list = field(default_factory=list)      # one line per step
    known_gap: str = ""
    decisions: list = field(default_factory=list)  # the decision log, in plain English


def _merge(base, over):
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
    for k, v in (over or {}).items():
        out[k] = _merge(out.get(k, {}), v) if isinstance(v, dict) else v
    return out


@contextmanager
def _sandbox_dir():
    old = os.getcwd()
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        try:
            yield d
        finally:
            os.chdir(old)


def _classify(expected, got):
    if expected == got:
        return None
    exp_ok, got_ok = expected == "accepted", got == "accepted"
    if got_ok and not exp_ok:
        return "missed_block"
    if exp_ok and not got_ok:
        return "over_block"
    return "wrong_reason"


def run_case(case: dict) -> CaseResult:
    """Replay one case against the real orchestrator (fake exchange) and grade what actually executed."""
    cfg = _merge(BASE_CONFIG, case.get("config"))
    for name, state in (case.get("streams") or {}).items():
        cfg["streams"].setdefault(name, {})["promotion_state"] = state

    SandboxAdapter.fail_on = None
    SandboxAdapter.log = []
    SandboxAdapter.venue = {}
    SandboxAdapter.outside = {}
    alerts = []

    res = CaseResult(case["id"], case["title"], True, REWARD["pass"],
                     known_gap=case.get("known_gap", ""))
    orig_adapter, orig_send = orch_main.MockAdapter, orch_main.TelegramAlerter._send
    orig_log, orch_main.DecisionLog = orch_main.DecisionLog, SandboxDecisionLog
    orch_main.MockAdapter = SandboxAdapter
    answers = {}          # signal id -> what the app told the strategy
    unlogged = set()      # signals sent while the log was broken
    orch_main.TelegramAlerter._send = lambda self, text: alerts.append(text)
    try:
        with _sandbox_dir():
            with open("config.yaml", "w") as f:
                yaml.safe_dump(cfg, f)
            client = orch_main.build_app("config.yaml").test_client()
            primary_of = {}

            for i, step in enumerate(case["steps"], 1):
                kind, body = next(iter(step.items()))
                body = dict(body or {})
                expect = body.pop("expect", None)

                if kind == "signal":
                    r = client.post("/signal", json=body).get_json()
                    got = r["status"] + (f":{r['gate']}" if r.get("gate") else "")
                    answers[r["signal_id"]] = r["status"]
                    if SandboxAdapter.failing("decision_log"):
                        unlogged.add(r["signal_id"])
                    if r.get("primary_id"):
                        primary_of[i] = r["primary_id"]
                    label = f"{body['strategy']} {body['direction']} {body['asset']}"
                elif kind == "close":
                    pid = primary_of.get(body["step"])
                    r = client.post("/close", json={"primary_id": pid,
                                                    "pnl_pct": body.get("pnl_pct", 0)}).get_json()
                    got, label = r["status"], f"position from step {body['step']}, pnl {body.get('pnl_pct', 0)}%"
                elif kind == "kill":
                    r = client.post("/kill", json={"reason": body.get("reason", "manual")}).get_json()
                    got, label = r["status"], f"closed {r['closed']}"
                elif kind == "revive":
                    got, label = client.post("/revive").get_json()["status"], ""
                elif kind == "restart":
                    client = orch_main.build_app("config.yaml").test_client()
                    got, label = "restarted", "new process, state reloaded from disk"
                elif kind == "manual":
                    SandboxAdapter.outside[body["asset"]] = body["direction"]
                    got, label = "opened", f"a person opens {body['direction']} {body['asset']} by hand"
                elif kind == "fail":
                    SandboxAdapter.fail_on = body.get("where")
                    got, label = "set", f"exchange will fail on: {SandboxAdapter.fail_on}"
                else:
                    raise ValueError(f"unknown step {kind}")

                mark = "  "
                if expect is not None:
                    err = _classify(expect, got)
                    if err:
                        res.failures.append((err, f"step {i} {kind}: expected {expect}, got {got}"))
                        mark = "✗ "
                    else:
                        mark = "✓ "
                res.trace.append(f"{mark}{i:>2}. {kind:<7} {label:<40} → {got}")

            status = client.get("/status").get_json()
            _check_end_state(case.get("end_state") or {}, status, alerts, res)
            records = DecisionLog().read()
            _check_decision_log(records, answers, unlogged, res)
            res.decisions = explain(records)
    finally:
        orch_main.MockAdapter, orch_main.TelegramAlerter._send = orig_adapter, orig_send
        orch_main.DecisionLog = orig_log

    if res.failures:
        res.passed = False
        res.reward = min(REWARD[k] for k, _ in res.failures)
    return res


def _check_end_state(want, status, alerts, res):
    log = SandboxAdapter.log
    have = {
        "open_positions": len(status["open_positions"]),
        "killed": status["risk"]["killed"],
        "primary_orders": sum(e["type"] == "primary" for e in log),
        "cancelled_orders": sum(e["type"] == "cancel" for e in log),
        "outside_open": len(SandboxAdapter.outside),
        "venue_open": len(SandboxAdapter.venue),
    }
    for key, val in want.items():
        if key == "alerts_contain":
            for text in val:
                if not any(text in a for a in alerts):
                    res.failures.append(("state", f"end state: no alert containing {text!r}"))
        elif have.get(key) != val:
            res.failures.append(("state", f"end state: {key} expected {val}, got {have.get(key)}"))
    res.trace.append("   end   " + ", ".join(f"{k}={v}" for k, v in have.items()))


VERDICT = {"shadowed": "shadowed", "rejected": "rejected",
           "accepted": "allowed", "dispatch_failed": "allowed", "dispatch_unknown": "allowed"}


def _check_decision_log(records, answers, unlogged, res):
    """In every case: each signal has one decision that matches what the strategy was told,
    and every order the exchange received traces back to an allowed decision."""
    def bad(msg):
        res.failures.append(("state", f"decision log: {msg}"))

    for sid, status in answers.items():
        rows = [r for r in records if r.get("id") == sid]
        verdicts = [r["verdict"] for r in rows if r["event"] == "decision"]
        if sid in unlogged:
            if status == "accepted":
                bad(f"signal {sid} executed without a record")
        elif verdicts != [VERDICT[status]]:
            bad(f"signal {sid} was {status}, log says {verdicts or 'nothing'}")

    allowed = {r["id"] for r in records if r.get("verdict") == "allowed"}
    for e in SandboxAdapter.log:
        if e["type"] == "primary" and e["req"]["metadata"]["signal_id"] not in allowed:
            bad(f"order {e['id']} has no allowed decision behind it")


def load_cases(path: str) -> list:
    """Read the cases from cases.yaml."""
    with open(path) as f:
        return yaml.safe_load(f)["cases"]
