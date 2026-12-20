"""The decision log: every signal can be followed from request to result."""

import threading
import time

import pytest
import yaml

from orchestrator import main as orch_main
from orchestrator.decision_log import DecisionLog, explain
from sandbox.harness import BASE_CONFIG, run_case


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.yaml").write_text(yaml.safe_dump(BASE_CONFIG))
    return orch_main.build_app("config.yaml").test_client()


def send(client, **kw):
    body = {"strategy": "alpha", "asset": "BTC", "direction": "long", "size": 1, **kw}
    return client.post("/signal", json=body).get_json()


def test_one_id_follows_a_signal_to_its_close(client):
    r = send(client, sl_pct=2)
    client.post("/close", json={"primary_id": r["primary_id"], "pnl_pct": 1.5})
    rows = client.get(f"/decisions?id={r['signal_id']}").get_json()
    assert [x["event"] for x in rows] == ["decision", "execution", "close"]
    assert rows[1]["primary_id"] == r["primary_id"]
    assert rows[2]["pnl_pct"] == 1.5


def test_a_rejection_shows_every_check_up_to_the_one_that_fired(client):
    send(client)
    r = send(client, strategy="beta", direction="short")
    checks = client.get(f"/decisions?id={r['signal_id']}").get_json()[0]["checks"]
    assert checks["ownership_gate"] == "pass"
    assert checks["conflict_gate"] == "BLOCKED"
    assert checks["duplicate_gate"] == "not reached"


def test_a_shadow_signal_is_recorded_too(client):
    r = send(client, strategy="delta")
    assert client.get(f"/decisions?id={r['signal_id']}").get_json()[0]["verdict"] == "shadowed"


def test_the_decision_is_on_disk_before_the_order_goes_out(client, monkeypatch):
    seen = []
    real = orch_main.Dispatcher.dispatch

    def spy(self, req):
        seen.extend(DecisionLog().read())
        return real(self, req)

    monkeypatch.setattr(orch_main.Dispatcher, "dispatch", spy)
    send(client)
    assert [x["verdict"] for x in seen] == ["allowed"]


def test_the_log_survives_a_restart(client):
    r = send(client)
    again = orch_main.build_app("config.yaml").test_client()
    assert again.get(f"/decisions?id={r['signal_id']}").get_json()


def test_an_allowed_signal_with_no_result_is_flagged():
    text = "\n".join(explain([{"ts": "2026-01-01T00:00:00+00:00", "event": "decision", "id": "x", "strategy": "alpha",
                               "asset": "BTC", "direction": "long", "size": 1, "verdict": "allowed"}]))
    assert "no result was recorded" in text


def test_the_sandbox_catches_an_order_with_no_decision_behind_it(monkeypatch):
    """Proves the check in the harness works: drop the decision record, and the order is untraceable."""
    from sandbox import harness
    real = harness.SandboxDecisionLog.record
    monkeypatch.setattr(harness.SandboxDecisionLog, "record",
                        lambda self, event, **f: None if event == "decision" else real(self, event, **f))
    r = run_case({"id": "x", "title": "x", "steps": [
        {"signal": {"strategy": "alpha", "asset": "BTC", "direction": "long", "size": 1}}]})
    assert any("no allowed decision" in m for _, m in r.failures)


def restart():
    return orch_main.build_app("config.yaml").test_client()


def open_now(client):
    return client.get("/status").get_json()["open_positions"]


def test_a_restart_remembers_open_positions_and_forgets_closed_ones(client):
    kept = send(client)
    gone = send(client, asset="ETH")
    client.post("/close", json={"primary_id": gone["primary_id"]})
    assert [p["primary_id"] for p in open_now(restart())] == [kept["primary_id"]]


def test_a_restart_after_a_kill_remembers_nothing(client):
    send(client)
    client.post("/kill")
    assert open_now(restart()) == []


def test_an_order_with_no_recorded_result_counts_as_open_until_a_person_clears_it(client, monkeypatch):
    real, alerts = DecisionLog.record, []
    monkeypatch.setattr(orch_main.TelegramAlerter, "_send", lambda self, text: alerts.append(text))
    with monkeypatch.context() as m:  # the process dies between sending the order and recording the result
        m.setattr(DecisionLog, "record", lambda self, event, **f: None if event == "execution" else real(self, event, **f))
        sid = send(client)["signal_id"]
    client = restart()
    assert any("check the exchange" in a for a in alerts)
    assert send(client)["gate"] == "duplicate_gate"
    assert client.post("/close", json={"signal_id": sid}).get_json()["status"] == "closed"
    assert send(client)["status"] == "accepted"


def test_a_half_written_line_does_not_break_the_log(client):
    first = send(client)
    with open("state/decisions.jsonl", "a") as f:
        f.write('{"ts": "2026-01-01T00')  # crash mid-write
    second = send(restart(), asset="ETH")
    assert {p["signal_id"] for p in open_now(restart())} == {first["signal_id"], second["signal_id"]}


def test_two_identical_signals_at_the_same_moment_place_one_order(client, monkeypatch):
    real = orch_main.Dispatcher.dispatch

    def slow(self, req):
        time.sleep(0.1)  # hold the gap between the check and the order open
        return real(self, req)

    monkeypatch.setattr(orch_main.Dispatcher, "dispatch", slow)
    app, results = client.application, []
    threads = [threading.Thread(target=lambda: results.append(send(app.test_client())["status"])) for _ in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == ["accepted", "rejected"]


def test_a_kill_closes_an_order_that_was_in_flight(client, monkeypatch):
    real, sending = orch_main.Dispatcher.dispatch, threading.Event()

    def slow(self, req):
        sending.set()
        time.sleep(0.1)
        return real(self, req)

    monkeypatch.setattr(orch_main.Dispatcher, "dispatch", slow)
    app = client.application
    t = threading.Thread(target=lambda: send(app.test_client()))
    t.start()
    sending.wait()
    assert client.post("/kill").get_json()["closed"] == 1
    t.join()
    assert open_now(client) == [] and open_now(restart()) == []


def test_control_characters_are_shown_not_sent_to_the_terminal(client):
    send(client, strategy="x\x1b[2J")
    assert "\x1b" not in "\n".join(explain(DecisionLog().read()))
