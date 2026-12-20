"""
Flask app — orchestrator entry point.

Endpoints:
    POST /signal           — receive signal from upstream
    POST /close            — close a position
    POST /kill             — emergency: close all + halt
    POST /revive           — clear kill state (manual)
    GET  /status           — full system state
    GET  /decisions        — what was decided for each signal, and why
    GET  /api/live-readiness — Lab Framework: which streams cleared all gates
    GET  /api/risk-status   — Lab Framework: current risk state
"""

import logging
import os
import threading
from typing import Optional

import yaml
from flask import Flask, jsonify, request

from .risk_guardian import RiskGuardian, Signal
from .promotion import PromotionGate, StreamGates
from .dispatch import Dispatcher, ExecutionRequest
from .adapters import MockAdapter
from .alerts import TelegramAlerter
from .decision_log import DecisionLog


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
log = logging.getLogger("orchestrator")


def load_config(path: str = "config/example_config.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def build_app(config_path: Optional[str] = None) -> Flask:
    """Wire the promotion gate, risk guardian, dispatcher and alerts into one HTTP app."""
    cfg = load_config(config_path or os.environ.get("ORCH_CONFIG", "config/example_config.yaml"))

    risk = RiskGuardian(cfg.get("risk", {}))
    promo = PromotionGate()
    dispatcher = Dispatcher(MockAdapter())
    alerter = TelegramAlerter(**cfg.get("alerts", {}).get("telegram", {}))
    decisions = DecisionLog()

    def note(event: str, **fields) -> bool:
        """Write to the decision log. Never raises: the caller decides what a failed write means."""
        try:
            decisions.record(event, **fields)
            return True
        except Exception as e:
            log.error("decision log write failed: %s", e)
            alerter.alert_error("decision_log", f"could not record {event}: {e}")
            return False

    # register configured streams
    for name, stream_cfg in cfg.get("streams", {}).items():
        promo.register_stream(
            name,
            gates=StreamGates(**stream_cfg.get("gates", {})),
            initial_state=stream_cfg.get("promotion_state", "shadow"),
        )

    # Open positions, rebuilt from the decision log so a restart doesn't forget them (sandbox case c16)
    open_positions: list[dict] = decisions.open_positions()
    for p in open_positions:
        if not p["confirmed"]:
            alerter.alert_error("restart", f"{p['strategy']} {p['direction']} {p['asset']} ({p['signal_id']}) was sent "
                                           "but its result is unknown. Treated as open: check the exchange")

    # One order at a time, from the checks to the result: two identical signals arriving
    # together must not both pass the duplicate gate.
    one_at_a_time = threading.Lock()

    app = Flask(__name__)

    # -------------------------------------------------------------- /signal
    @app.post("/signal")
    def signal_in():
        """A strategy sends a signal: promotion gate, then risk guardian, then dispatcher."""
        data = request.get_json(force=True)
        sig = Signal(
            strategy=data["strategy"],
            asset=data["asset"],
            direction=data["direction"],
            size=float(data.get("size", 0)),
            metadata=data.get("metadata", {}),
        )
        signal_id = decisions.new_id()
        asked = {"id": signal_id, "strategy": sig.strategy, "asset": sig.asset,
                 "direction": sig.direction, "size": sig.size}

        # Promotion: only "live" streams can act on real resources
        if not promo.can_act(sig.strategy):
            reason = f"stream {sig.strategy} not promoted to live"
            note("decision", **asked, verdict="shadowed", reason=reason,
                 checks={"promotion_gate": "BLOCKED"})
            return jsonify({
                "status": "shadowed",
                "signal_id": signal_id,
                "reason": reason,
                "promotion_state": promo.state_of(sig.strategy),
            }), 200

        with one_at_a_time:
            return check_and_send(data, sig, signal_id, asked)

    def check_and_send(data: dict, sig: Signal, signal_id: str, asked: dict):
        """Risk guardian, then the decision log, then the order. Runs one signal at a time."""
        # Risk Guardian
        try:
            held = dispatcher.held_outside()
        except Exception as e:  # can't read the venue: block, don't guess (sandbox case c19)
            log.warning("held_outside failed: %s", e)
            held = None
        decision = risk.evaluate(sig, open_positions, held)
        recorded = note("decision", **asked,
                        verdict="allowed" if decision.allowed else "rejected",
                        gate=decision.gate, reason=decision.reason,
                        checks={"promotion_gate": "pass", **risk.trail(decision)})
        if not decision.allowed:
            alerter.alert_error("risk_guardian", f"{sig.strategy}/{sig.asset}: {decision.reason}")
            return jsonify({"status": "rejected", "signal_id": signal_id,
                            "gate": decision.gate, "reason": decision.reason}), 200
        if not recorded:  # no record, no action (sandbox case c20)
            return jsonify({"status": "rejected", "signal_id": signal_id, "gate": "decision_log",
                            "reason": "the decision could not be recorded"}), 200

        # Dispatch
        req = ExecutionRequest(
            asset=sig.asset,
            direction=sig.direction,
            size=sig.size,
            sl_pct=data.get("sl_pct"),
            tp_pct=data.get("tp_pct"),
            metadata={**(sig.metadata or {}), "signal_id": signal_id},
        )
        result = dispatcher.dispatch(req)
        note("execution", id=signal_id,
             result="filled" if result.accepted else "unknown" if result.unknown else "failed",
             primary_id=result.primary_id, sl_id=result.sl_id, tp_id=result.tp_id, error=result.error)
        if result.accepted or result.unknown:
            open_positions.append({
                "primary_id": result.primary_id,
                "signal_id": signal_id,
                "asset": sig.asset,
                "direction": sig.direction,
                "strategy": sig.strategy,
                "confirmed": result.accepted,
            })
        if result.unknown:
            alerter.alert_error("dispatcher", f"{sig.strategy} {sig.direction} {sig.asset} ({signal_id}): {result.error}. "
                                              "Treated as open: check the exchange")
            return jsonify({"status": "dispatch_unknown", "signal_id": signal_id, "error": result.error}), 502
        if not result.accepted:
            alerter.alert_error("dispatcher", result.error or "unknown")
            return jsonify({"status": "dispatch_failed", "signal_id": signal_id, "error": result.error}), 502

        alerter.alert_entry(data, result.primary_id)
        return jsonify({"status": "accepted",
                        "signal_id": signal_id,
                        "primary_id": result.primary_id,
                        "sl_id": result.sl_id,
                        "tp_id": result.tp_id}), 200

    # ---------------------------------------------------------------- /close
    @app.post("/close")
    def close():
        """A position closed: record its result for the guardian and the promotion gate.
        Name it by primary_id, or by signal_id if the order's result is unknown."""
        data = request.get_json(force=True)
        primary_id, signal_id = data.get("primary_id"), data.get("signal_id")
        pnl_pct = float(data.get("pnl_pct", 0))

        # mark closed
        for i, p in enumerate(open_positions):
            if (primary_id and p["primary_id"] == primary_id) or (signal_id and p["signal_id"] == signal_id):
                strategy = p["strategy"]
                asset = p["asset"]
                open_positions.pop(i)
                risk.record_outcome(strategy, pnl_pct)
                promo.record_trade(strategy, pnl_pct)
                note("close", id=p["signal_id"], primary_id=p["primary_id"], pnl_pct=pnl_pct)
                alerter.alert_close(strategy, asset, pnl_pct)
                return jsonify({"status": "closed"}), 200
        return jsonify({"status": "not_found"}), 404

    # ----------------------------------------------------------------- /kill
    @app.post("/kill")
    def kill():
        """Trip the kill switch and close everything at the venue."""
        data = request.get_json(silent=True) or {}
        reason = data.get("reason", "manual")
        risk.kill(reason)  # first, and without waiting: every later signal is now rejected
        waited = one_at_a_time.acquire(timeout=5)  # let an order in flight land, so it gets closed too
        try:
            tracked = list(open_positions)
            try:
                closed = dispatcher.kill_all(tracked)
            except Exception as e:
                log.error("kill_all failed: %s", e)
                closed = []
            # stop tracking only what is confirmed flat (sandbox cases c17, c24)
            open_positions[:] = [p for p in open_positions if p["signal_id"] not in closed]
            still_open = [p["signal_id"] for p in open_positions]
            # recorded after the kill: a broken log must never delay it
            note("kill", reason=reason, closed=closed, still_open=still_open)
        finally:
            if waited:
                one_at_a_time.release()
        alerter.alert_kill_switch(reason)
        if still_open:
            alerter.alert_error("kill", f"not confirmed closed: {', '.join(still_open)}. Check the exchange")
        return jsonify({"status": "killed", "closed": len(closed), "still_open": still_open, "reason": reason}), 200

    @app.post("/revive")
    def revive():
        """Reset the kill switch."""
        risk.revive()
        note("revive")
        return jsonify({"status": "revived"}), 200

    # --------------------------------------------------------------- /status
    @app.get("/status")
    def status():
        """Everything at once: guardian state, open positions, every stream."""
        return jsonify({
            "risk": risk.status(),
            "open_positions": open_positions,
            "streams": promo.all_streams(),
        })

    # ------------------------------------------------------------ /decisions
    @app.get("/decisions")
    def list_decisions():
        """The decision log, newest last. ?id= follows one signal; ?limit= caps the rows (default 100, at most 1000)."""
        rows = decisions.read()
        wanted = request.args.get("id")
        if wanted:
            rows = [r for r in rows if r.get("id") == wanted]
        return jsonify(rows[-min(1000, max(1, request.args.get("limit", 100, type=int))):])

    # --------------------------------------- /api/live-readiness (Lab Framework)
    @app.get("/api/live-readiness")
    def live_readiness():
        """For each stream: its state, its metrics, and whether it meets its gates."""
        report = {}
        for name, s in promo.all_streams().items():
            report[name] = {
                "promotion_state": s["promotion_state"],
                "ready_for_live": promo.is_ready_for_live(name),
                "metrics": s["metrics"],
                "gates": s["gates"],
            }
        return jsonify(report)

    # ------------------------------------------ /api/risk-status (Lab Framework)
    @app.get("/api/risk-status")
    def risk_status():
        """Which risk limits are breached right now, if any."""
        st = risk.status()
        breached = []
        if st["killed"]:
            breached.append("kill_switch")
        if st["account_pnl_pct"] <= -abs(cfg.get("risk", {}).get("max_drawdown_pct", 15)):
            breached.append("drawdown_kill")
        for strategy, loss in st["strategy_loss"].items():
            if loss <= -abs(cfg.get("risk", {}).get("per_strategy_loss_cap_pct", 5)):
                breached.append(f"loss_cap:{strategy}")
        return jsonify({
            "ok": len(breached) == 0,
            "breached": breached,
            "state": st,
        })

    return app


if __name__ == "__main__":
    app = build_app()
    # No login on these routes: local only unless HOST is set, and then put it behind something that has one
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8095)))
