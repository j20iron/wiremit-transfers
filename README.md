# Wiremit Transfers Service (Graduate Trainee practical)

Transfers API: customers send USD to saved recipients. Fee = 3% of the amount,
minimum USD 2.00. Customer pays amount + fee. Amount must be 10-1,000.

**Stack:** Python 3.12, FastAPI, PostgreSQL 16, Docker, GitHub Actions.


 
## Where I focused and why
Backend. The role is about building and maintaining transfers and payments
APIs, so I put my time into making this one correct and safe:

- Money uses Decimal/NUMERIC, never floats.
- The database enforces the rules (CHECK constraints, and a composite foreign
  key so a recipient must belong to the transfer's customer).
- Cancelling is one atomic UPDATE ... WHERE status = 'PENDING', so two
  requests cannot both succeed.
- 32 automated tests run on every push through GitHub Actions, and the
  service starts with one command using Docker.
- Interactive API docs are available at /docs.

I did not build a web or mobile screen. I chose a smaller service that is
tested and that I can fully explain.
## Start the service
Requires Docker.

```bash
cp .env.example .env        # then set POSTGRES_PASSWORD in .env
docker compose up --build
```

API: http://localhost:8000 (interactive docs at `/docs`).
The database loads `schema.sql` (tables + sample data) on first start.
To reset the data: `docker compose down -v` then `docker compose up --build`.

### Try it
```bash
curl localhost:8000/health
curl -X POST localhost:8000/transfers -H "Content-Type: application/json" \
  -d '{"customerId":1,"recipientId":1,"amount":100}'          # 201, fee 3.00
curl -X POST localhost:8000/transfers -H "Content-Type: application/json" \
  -d '{"customerId":1,"recipientId":1,"amount":5}'            # 400
curl localhost:8000/transfers/1
curl -X PATCH localhost:8000/transfers/3/cancel               # 200 (PENDING)
curl -X PATCH localhost:8000/transfers/1/cancel               # 409 (PAID)
curl "localhost:8000/customers/1/transfers?status=PENDING"
```

### The three SQL queries
```bash
docker compose exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB' < queries.sql
```

## Run the tests
Tests use a real PostgreSQL and reload `schema.sql` before each test.

```bash
docker compose up -d db
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export POSTGRES_HOST=localhost POSTGRES_PASSWORD=<your .env password>   # Windows: set VAR=value
python -m pytest -v
```
CI (`.github/workflows/ci.yml`) runs the same tests on every push.

## Fee function fixes (Task 2)
The original had three bugs: `0.3` instead of `0.03` (30% not 3%); `fee == 2`
compares instead of assigning, so the minimum was never applied; and `round(fee)`
rounded to whole dollars. Rewritten with `Decimal`, `max(fee, 2.00)` and
rounding to cents (half up).

## Assumptions
- Unknown customer or recipient not owned by the customer on `POST /transfers`
  returns **400** (the brief says 400 for invalid input).
- Amounts allow at most 2 decimal places.
- Validation errors return 400 (not FastAPI's default 422) as `{"error": "..."}`.
- `GET /health` returns 503 when the database is unreachable.
- `GET /customers/{id}/transfers` returns 404 for an unknown customer, 400 for an invalid `status`.
- Query (b) counts PENDING and PAID transfers only (FAILED/CANCELLED moved no money).
- Sample-data dates are relative to `NOW()`.

## Not finished / what I would do next
- Connection pooling (a new connection per request is fine for v1, not for load).
- Database migrations (Alembic) instead of a single `schema.sql`.
- Authentication, idempotency keys on `POST /transfers`, pagination on the list endpoint.
- Status changes to PAID/FAILED via a payment provider webhook.
- Simple web page or Flutter screen using the API.
