"""
Dispatcher — two-stage entry; routes to an ExecutionAdapter.

The two-stage pattern (place primary, then place protective orders separately)
exists because retry-safe single-call entry has bug classes that two-stage
doesn't. Specifically: a transient timeout on a combined call can lead to
double-fills if the retry races the original. Splitting the calls and tracking
each independently eliminates that.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class ExecutionRequest:
    """What to place: the entry, plus optional stop-loss and take-profit in percent."""
    asset: str
    direction: str
    size: float
    sl_pct: Optional[float] = None
    tp_pct: Optional[float] = None
    metadata: Optional[dict] = None


class OrderRejected(Exception):
    """The exchange said no, so nothing is open. Adapters raise this only when they are sure."""


@dataclass
class ExecutionResult:
    """What happened: accepted with order ids, or not accepted with the error.
    unknown=True: the order may be open at the exchange (a timeout, or a cancel that failed)."""
    accepted: bool
    unknown: bool = False
    primary_id: Optional[str] = None
    sl_id: Optional[str] = None
    tp_id: Optional[str] = None
    error: Optional[str] = None


class ExecutionAdapter(ABC):
    """
    Abstract execution surface. Production adapters (Binance, webhooks, etc.)
    live elsewhere; the orchestrator only knows about this interface.
    """

    @abstractmethod
    def place_primary(self, req: ExecutionRequest) -> str:
        """Return primary order id. Raise OrderRejected if the exchange definitely refused it;
        any other error (a timeout, a dropped connection) is treated as "it may have filled".
        metadata.signal_id is unique per signal: send it as the client order id, so the
        order can be found again even if its answer was lost."""

    @abstractmethod
    def place_sl(self, primary_id: str, sl_pct: float) -> str:
        """Place stop-loss order keyed off the primary."""

    @abstractmethod
    def place_tp(self, primary_id: str, tp_pct: float) -> str:
        """Place take-profit order keyed off the primary."""

    @abstractmethod
    def cancel(self, order_id: str) -> bool: ...

    @abstractmethod
    def close_all(self, positions: list) -> list:
        """Emergency-close these positions (each has signal_id and primary_id; primary_id is
        None if the order's answer was lost). Return the signal_ids now confirmed flat.
        Must never touch positions it was not given (see held_outside)."""

    def held_outside(self) -> set:
        """Assets the account holds that this orchestrator did not open
        (a person's own trades, another system's positions). Production adapters
        compare the venue's positions with the orders they placed. Raise if the
        venue can't be read: the orchestrator then blocks the signal.
        Not implemented = not checked, so the default blocks too (fails closed)."""
        raise NotImplementedError("adapter does not report positions held outside")


class Dispatcher:
    """
    Two-stage entry routing to an injected ExecutionAdapter.

    Stage 1: place primary order.
    Stage 2: place SL and TP orders (independently, can be retried).
    If stage 2 fails, primary is cancelled to avoid orphan positions.
    If the outcome can't be known, the result says so and the caller treats it as open.
    """

    def __init__(self, adapter: ExecutionAdapter):
        self._adapter = adapter

    def dispatch(self, req: ExecutionRequest) -> ExecutionResult:
        """Two-stage entry: place the entry, then its stops. If a stop fails, cancel the entry so nothing is left unprotected."""
        try:
            primary_id = self._adapter.place_primary(req)
        except OrderRejected as e:
            return ExecutionResult(False, error=f"primary failed: {e}")
        except Exception as e:  # no answer is not a no: it may have filled (sandbox case c22)
            return ExecutionResult(False, unknown=True, error=f"no answer for the entry: {e}")

        sl_id = tp_id = None
        try:
            if req.sl_pct is not None:
                sl_id = self._adapter.place_sl(primary_id, req.sl_pct)
            if req.tp_pct is not None:
                tp_id = self._adapter.place_tp(primary_id, req.tp_pct)
        except Exception as e:
            # Stage 2 failed — cancel primary to avoid orphan.
            try:
                cancelled = self._adapter.cancel(primary_id)
            except Exception:
                cancelled = False
            if not cancelled:  # open and unprotected (sandbox case c23)
                return ExecutionResult(False, unknown=True, primary_id=primary_id,
                                       error=f"stage-2 failed and the entry could not be cancelled: {e}")
            return ExecutionResult(False, primary_id=primary_id,
                                   error=f"stage-2 failed, primary cancelled: {e}")

        return ExecutionResult(True, primary_id=primary_id, sl_id=sl_id, tp_id=tp_id)

    def held_outside(self) -> set:
        """Assets held on the account outside the orchestrator. Raises if it can't tell."""
        return self._adapter.held_outside()

    def kill_all(self, positions: list) -> list:
        """Emergency: close these positions now. Returns the signal_ids confirmed flat."""
        return self._adapter.close_all(positions)
