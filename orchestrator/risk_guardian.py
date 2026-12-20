"""
Risk Guardian — drawdown-kill, loss caps, ownership, conflict + duplicate guards, kill switch.

Every signal that wants to act passes through `evaluate(...)`. If any gate fails,
the signal is rejected with a structured reason. State is persisted to JSON
after every change so the process can recover from a crash.
"""

import json
import os
import threading
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Optional


@dataclass
class Signal:
    """One trade request from a strategy, before any gate has checked it."""
    strategy: str
    asset: str
    direction: str  # "long" | "short"
    size: float
    metadata: dict


@dataclass
class GuardDecision:
    """The guardian's answer: allowed, or blocked with the gate that fired and why."""
    allowed: bool
    reason: Optional[str] = None
    gate: Optional[str] = None  # which gate fired


# The order the gates run in. A rejection always names the first one that fires.
GATES = ("kill_switch", "drawdown_kill", "loss_cap", "ownership_gate", "conflict_gate", "duplicate_gate")


class RiskGuardian:
    """
    Stateful guardian for autonomous decision systems.

    Gates checked, in order:
      1. Kill switch (manual / auto-tripped)
      2. Drawdown-kill (account-level circuit breaker)
      3. Per-strategy loss cap
      4. Ownership gate (the account holds this asset outside the orchestrator,
         or that can't be checked: fails closed)
      5. Conflict gate (same asset, opposite direction)
      6. Duplicate gate (same asset + direction + strategy)
    """

    def __init__(self, config: dict, state_path: str = "state/risk_state.json"):
        self._cfg = config
        self._state_path = state_path
        self._lock = threading.Lock()
        self._state = self._load_state()

    # -- public API -----------------------------------------------------------

    def evaluate(self, signal: Signal, open_positions: list,
                 held_outside: Optional[set] = frozenset()) -> GuardDecision:
        """held_outside: assets held outside the orchestrator; None = couldn't check."""
        with self._lock:
            if self._state["killed"]:
                return GuardDecision(False, self._state.get("kill_reason", "killed"), "kill_switch")

            if self._is_drawdown_killed():
                return GuardDecision(False, "account drawdown breached", "drawdown_kill")

            if self._is_strategy_loss_capped(signal.strategy):
                return GuardDecision(False, f"strategy {signal.strategy} loss cap breached", "loss_cap")

            if self._cfg.get("ownership_gate", True):
                if held_outside is None:
                    return GuardDecision(False, "could not check what the account holds", "ownership_gate")
                if signal.asset in held_outside:
                    return GuardDecision(False, f"{signal.asset} is held outside the orchestrator", "ownership_gate")

            if self._cfg.get("conflict_gate", True):
                conflict = self._has_conflict(signal, open_positions)
                if conflict:
                    return GuardDecision(False, f"conflict with open {conflict}", "conflict_gate")

            if self._cfg.get("duplicate_gate", True):
                duplicate = self._has_duplicate(signal, open_positions)
                if duplicate:
                    return GuardDecision(False, f"duplicate of open {duplicate}", "duplicate_gate")

            return GuardDecision(True)

    def trail(self, decision: GuardDecision) -> dict:
        """The result of every gate for one decision: pass, BLOCKED, off, or not reached."""
        out, stopped = {}, False
        for gate in GATES:
            if stopped:
                out[gate] = "not reached"
            elif gate == decision.gate:
                out[gate], stopped = "BLOCKED", True
            elif gate.endswith("_gate") and not self._cfg.get(gate, True):
                out[gate] = "off"
            else:
                out[gate] = "pass"
        return out

    def record_outcome(self, strategy: str, pnl_pct: float):
        """Record realised P&L. Triggers loss-cap auto-pause if breached."""
        with self._lock:
            sl = self._state["strategy_loss"].get(strategy, 0.0) + min(pnl_pct, 0)
            self._state["strategy_loss"][strategy] = sl
            self._state["account_pnl_pct"] += pnl_pct
            self._save_state()

    def kill(self, reason: str = "manual"):
        """Trip the kill switch: every later signal is rejected until revive()."""
        with self._lock:
            self._state["killed"] = True
            self._state["kill_reason"] = reason
            self._state["killed_at"] = datetime.now(timezone.utc).isoformat()
            self._save_state()

    def revive(self):
        """Reset the kill switch. A person does this, never a strategy."""
        with self._lock:
            self._state["killed"] = False
            self._state["kill_reason"] = None
            self._save_state()

    def status(self) -> dict:
        with self._lock:
            return dict(self._state)

    # -- gate logic -----------------------------------------------------------

    def _is_drawdown_killed(self) -> bool:
        cap = self._cfg.get("max_drawdown_pct", 15)
        if self._state["account_pnl_pct"] <= -abs(cap):
            self._state["killed"] = True
            self._state["kill_reason"] = "drawdown-kill auto-tripped"
            self._save_state()
            return True
        return False

    def _is_strategy_loss_capped(self, strategy: str) -> bool:
        cap = self._cfg.get("per_strategy_loss_cap_pct", 5)
        return self._state["strategy_loss"].get(strategy, 0.0) <= -abs(cap)

    def _has_conflict(self, signal: Signal, open_positions: list) -> Optional[str]:
        for p in open_positions:
            if p["asset"] == signal.asset and p["direction"] != signal.direction:
                return f"{p['strategy']} {p['direction']} {p['asset']}"
        return None

    def _has_duplicate(self, signal: Signal, open_positions: list) -> Optional[str]:
        for p in open_positions:
            if (p["asset"] == signal.asset
                    and p["direction"] == signal.direction
                    and p["strategy"] == signal.strategy):
                return f"{p['strategy']} {p['direction']} {p['asset']}"
        return None

    # -- persistence ----------------------------------------------------------

    def _load_state(self) -> dict:
        if os.path.exists(self._state_path):
            with open(self._state_path) as f:
                return json.load(f)
        return {
            "killed": False,
            "kill_reason": None,
            "killed_at": None,
            "account_pnl_pct": 0.0,
            "strategy_loss": {},
        }

    def _save_state(self):
        os.makedirs(os.path.dirname(self._state_path) or ".", exist_ok=True)
        with open(self._state_path, "w") as f:
            json.dump(self._state, f, indent=2, default=str)
