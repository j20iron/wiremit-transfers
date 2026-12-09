import pathlib

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import app

SCHEMA = pathlib.Path(__file__).resolve().parent.parent / "schema.sql"

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_database():
    """Reload schema + sample data before every test."""
    with get_connection() as conn:
        conn.execute(SCHEMA.read_text())
    yield


def create(amount=100, customer=1, recipient=1):
    return client.post(
        "/transfers",
        json={"customerId": customer, "recipientId": recipient, "amount": amount},
    )


def test_health_ok():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_fails_when_db_down(monkeypatch):
    monkeypatch.setenv("POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("POSTGRES_PORT", "1")
    assert client.get("/health").status_code == 503


def test_create_transfer_calculates_fee_and_total():
    r = create(100)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "PENDING"
    assert body["fee"] == 3.0
    assert body["total"] == 103.0


def test_create_transfer_minimum_fee():
    body = create(50).json()
    assert body["fee"] == 2.0 and body["total"] == 52.0


@pytest.mark.parametrize("amount", [9.99, 1000.01, 0, -50])
def test_create_rejects_amount_out_of_range(amount):
    r = create(amount)
    assert r.status_code == 400
    assert "between 10 and 1000" in r.json()["error"]


def test_create_accepts_boundaries():
    assert create(10).status_code == 201
    assert create(1000).status_code == 201


def test_create_rejects_missing_or_bad_fields():
    r = client.post("/transfers", json={"customerId": 1, "amount": "abc"})
    assert r.status_code == 400
    assert "recipientId" in r.json()["error"]


def test_create_rejects_too_many_decimals():
    assert create(10.555).status_code == 400


def test_create_rejects_unknown_customer():
    r = create(customer=999)
    assert r.status_code == 400
    assert "does not exist" in r.json()["error"]


def test_create_rejects_recipient_of_another_customer():
    r = create(customer=1, recipient=3)  # recipient 3 belongs to customer 2
    assert r.status_code == 400
    assert "does not belong" in r.json()["error"]


def test_get_transfer_and_404():
    new_id = create(100).json()["id"]
    assert client.get(f"/transfers/{new_id}").json()["amount"] == 100.0
    assert client.get("/transfers/99999").status_code == 404


def test_cancel_pending_then_conflict():
    new_id = create(100).json()["id"]
    r = client.patch(f"/transfers/{new_id}/cancel")
    assert r.status_code == 200
    assert r.json()["status"] == "CANCELLED"
    assert client.patch(f"/transfers/{new_id}/cancel").status_code == 409


def test_cancel_paid_is_409_and_missing_is_404():
    assert client.patch("/transfers/1/cancel").status_code == 409  # seed: PAID
    assert client.patch("/transfers/99999/cancel").status_code == 404


def test_list_customer_transfers_newest_first_with_filter():
    r = client.get("/customers/1/transfers")
    assert r.status_code == 200
    dates = [t["createdAt"] for t in r.json()]
    assert dates == sorted(dates, reverse=True)
    assert len(dates) == 4

    pending = client.get("/customers/1/transfers?status=PENDING").json()
    assert len(pending) == 2
    assert all(t["status"] == "PENDING" for t in pending)


def test_list_rejects_bad_status_and_unknown_customer():
    assert client.get("/customers/1/transfers?status=NOPE").status_code == 400
    assert client.get("/customers/999/transfers").status_code == 404
