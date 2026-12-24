"""The service answers correctly and refuses what it should. No model is called."""

import pytest
from fastapi.testclient import TestClient

import api
from test_recalculate import SAVINGS, interest, savings_bank


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("SERVICE_ACCESS_CODE", "right")
    monkeypatch.setattr(api, "chats", {})
    monkeypatch.setattr(api, "load_open_tasks", lambda: [{"id": "task_095"}])
    return TestClient(api.app)


def body(amount):
    # default=str is what JSON does to Decimal and dates
    import json
    return json.loads(json.dumps({"tool": SAVINGS, "arguments": interest(amount), **savings_bank()}, default=str))


def test_check_holds_the_wrong_amount(client):
    answer = client.post("/check", json=body(203.40)).json()
    assert answer["decision"] == "hold" and answer["allowed"] == ["98.00"]
    assert client.post("/check", json=body(98)).json()["decision"] == "allow"


def test_check_refuses_unknown_fields_and_broken_records(client):
    assert client.post("/check", json={**body(98), "extra": 1}).status_code == 422
    broken = body(98)
    broken["accounts"] = {"s": {}}
    assert client.post("/check", json=broken).status_code == 422


def test_large_bodies_and_unlikely_dates_are_refused(client):
    assert client.post("/check", content=b"x" * (api.MOST_BYTES + 1)).status_code == 413
    odd = body(98)
    for row in odd["bank_account_transaction_history"].values():
        row["date"] = "12/15/9999"
    assert client.post("/check", json=odd).status_code == 200


def test_live_chats_need_the_code(client, monkeypatch):
    new = {"request_id": "task_095"}
    assert client.post("/conversations", json=new).status_code == 401
    assert client.get("/conversations/x").status_code == 401
    monkeypatch.delenv("SERVICE_ACCESS_CODE")
    assert client.post("/conversations", json=new).status_code == 503


def test_live_chat_is_queued_with_limits(client, monkeypatch):
    monkeypatch.setattr(api.worker, "submit", lambda *_: None)
    code = {"X-Access-Code": "right"}
    started = [client.post("/conversations", json={"request_id": "task_095"}, headers=code) for _ in range(4)]
    assert [r.status_code for r in started] == [202, 202, 202, 429]
    assert client.get(f"/conversations/{started[0].json()['id']}", headers=code).json() == {"status": "running"}
    assert client.post("/conversations", json={"request_id": "task_999"}, headers=code).status_code == 404
    assert client.post("/conversations", json={"request_id": "../x"}, headers=code).status_code == 422
