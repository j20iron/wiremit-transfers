from decimal import Decimal
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .db import get_connection
from .fees import calculate_fee

MIN_AMOUNT = Decimal("10")
MAX_AMOUNT = Decimal("1000")
STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}

app = FastAPI(title="Wiremit Transfers Service")


def error(status_code: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": message})


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    """Return 400 (not FastAPI's default 422) with a readable message."""
    parts = []
    for e in exc.errors():
        field = ".".join(str(p) for p in e["loc"] if p != "body")
        parts.append(f"{field}: {e['msg']}")
    return error(400, "Invalid input - " + "; ".join(parts))


class TransferIn(BaseModel):
    customerId: int
    recipientId: int
    amount: Decimal


def to_json(row: dict) -> dict:
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "amount": float(row["amount"]),
        "fee": float(row["fee"]),
        "total": float(row["total"]),
        "status": row["status"],
        "createdAt": row["created_at"].isoformat(),
    }


@app.get("/health")
def health():
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1")
    except Exception:
        return error(503, "Database unreachable")
    return {"status": "ok"}


@app.post("/transfers", status_code=201)
def create_transfer(body: TransferIn):
    if body.amount.as_tuple().exponent < -2:
        return error(400, "Invalid input - amount must have at most 2 decimal places")
    if not (MIN_AMOUNT <= body.amount <= MAX_AMOUNT):
        return error(400, "Invalid input - amount must be between 10 and 1000")

    with get_connection() as conn:
        customer = conn.execute(
            "SELECT id FROM customers WHERE id = %s", (body.customerId,)
        ).fetchone()
        if not customer:
            return error(400, f"Invalid input - customer {body.customerId} does not exist")

        recipient = conn.execute(
            "SELECT id FROM recipients WHERE id = %s AND customer_id = %s",
            (body.recipientId, body.customerId),
        ).fetchone()
        if not recipient:
            return error(
                400,
                f"Invalid input - recipient {body.recipientId} does not belong "
                f"to customer {body.customerId}",
            )

        fee = calculate_fee(body.amount)
        total = body.amount + fee
        row = conn.execute(
            """INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
               VALUES (%s, %s, %s, %s, %s, 'PENDING') RETURNING *""",
            (body.customerId, body.recipientId, body.amount, fee, total),
        ).fetchone()
    return to_json(row)


@app.get("/transfers/{transfer_id}")
def get_transfer(transfer_id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM transfers WHERE id = %s", (transfer_id,)
        ).fetchone()
    if not row:
        return error(404, f"Transfer {transfer_id} not found")
    return to_json(row)


@app.patch("/transfers/{transfer_id}/cancel")
def cancel_transfer(transfer_id: int):
    with get_connection() as conn:
        # One atomic UPDATE: only succeeds if still PENDING (safe against races)
        row = conn.execute(
            """UPDATE transfers SET status = 'CANCELLED'
               WHERE id = %s AND status = 'PENDING' RETURNING *""",
            (transfer_id,),
        ).fetchone()
        if row:
            return to_json(row)
        existing = conn.execute(
            "SELECT status FROM transfers WHERE id = %s", (transfer_id,)
        ).fetchone()
    if not existing:
        return error(404, f"Transfer {transfer_id} not found")
    return error(409, f"Only PENDING transfers can be cancelled (current status: {existing['status']})")


@app.get("/customers/{customer_id}/transfers")
def list_customer_transfers(customer_id: int, status: Optional[str] = None):
    if status is not None:
        status = status.upper()
        if status not in STATUSES:
            return error(400, f"Invalid input - status must be one of {sorted(STATUSES)}")

    with get_connection() as conn:
        if not conn.execute("SELECT 1 FROM customers WHERE id = %s", (customer_id,)).fetchone():
            return error(404, f"Customer {customer_id} not found")
        sql = "SELECT * FROM transfers WHERE customer_id = %s"
        params = [customer_id]
        if status:
            sql += " AND status = %s"
            params.append(status)
        sql += " ORDER BY created_at DESC, id DESC"
        rows = conn.execute(sql, params).fetchall()
    return [to_json(r) for r in rows]
