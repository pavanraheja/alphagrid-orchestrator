"""Every replay case must pass, except those marked known_gap (reported, not failing)."""

import os

import pytest

from sandbox.harness import load_cases, run_case

CASES = load_cases(os.path.join(os.path.dirname(__file__), "..", "sandbox", "cases.yaml"))


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_replay_case(case):
    r = run_case(case)
    detail = "\n".join(r.trace + [f"{k}: {m}" for k, m in r.failures])
    if case.get("known_gap"):
        if r.passed:
            pytest.fail(f"{case['id']} now passes: remove its known_gap note\n{detail}")
        pytest.xfail(case["known_gap"])
    assert r.passed, detail


def test_adapter_without_ownership_check_fails_closed():
    """An adapter that doesn't implement held_outside() must block, not allow."""
    from orchestrator.dispatch import Dispatcher, ExecutionAdapter

    class Bare(ExecutionAdapter):
        place_primary = place_sl = place_tp = cancel = close_all = lambda *a, **k: None

    with pytest.raises(NotImplementedError):
        Dispatcher(Bare()).held_outside()
