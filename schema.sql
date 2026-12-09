-- Wiremit transfers service: schema + sample data (PostgreSQL)

DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS recipients;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    id          SERIAL PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL,
    email       VARCHAR(255) NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE recipients (
    id           SERIAL PRIMARY KEY,
    customer_id  INT          NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    full_name    VARCHAR(100) NOT NULL,
    phone        VARCHAR(20),
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    -- lets transfers prove a recipient belongs to the same customer
    UNIQUE (id, customer_id)
);

CREATE TABLE transfers (
    id           SERIAL PRIMARY KEY,
    customer_id  INT           NOT NULL REFERENCES customers(id),
    recipient_id INT           NOT NULL,
    amount       NUMERIC(10,2) NOT NULL CHECK (amount BETWEEN 10 AND 1000),
    fee          NUMERIC(10,2) NOT NULL CHECK (fee >= 2.00),
    total        NUMERIC(10,2) NOT NULL,
    status       VARCHAR(10)   NOT NULL DEFAULT 'PENDING'
                 CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    CONSTRAINT total_is_amount_plus_fee CHECK (total = amount + fee),
    -- recipient must belong to the same customer
    CONSTRAINT fk_recipient_owner FOREIGN KEY (recipient_id, customer_id)
        REFERENCES recipients (id, customer_id)
);

CREATE INDEX idx_transfers_customer_created ON transfers (customer_id, created_at DESC);
CREATE INDEX idx_transfers_status_created   ON transfers (status, created_at);

-- ---------- Sample data ----------

INSERT INTO customers (id, full_name, email) VALUES
    (1, 'Tendai Moyo',    'tendai.moyo@example.com'),
    (2, 'Rudo Chikwanha', 'rudo.chikwanha@example.com'),
    (3, 'Farai Ncube',    'farai.ncube@example.com'),
    (4, 'Nyasha Dube',    'nyasha.dube@example.com');  -- never sends a transfer

INSERT INTO recipients (id, customer_id, full_name, phone) VALUES
    (1, 1, 'Amai Moyo',       '+263770000001'),
    (2, 1, 'Tafara Moyo',     '+263770000002'),
    (3, 2, 'Chipo Chikwanha', '+263770000003'),
    (4, 3, 'Sipho Ncube',     '+263770000004'),
    (5, 2, 'Tinashe Banda',   '+263770000005');

-- fee = 3% of amount, minimum 2.00
INSERT INTO transfers (id, customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    (1,  1, 1,  100.00,  3.00,  103.00, 'PAID',      NOW() - INTERVAL '10 days'),
    (2,  1, 1,   50.00,  2.00,   52.00, 'PAID',      NOW() - INTERVAL '3 days'),
    (3,  1, 2,  250.00,  7.50,  257.50, 'PENDING',   NOW() - INTERVAL '3 hours'),
    (4,  1, 2,   20.00,  2.00,   22.00, 'PENDING',   NOW() - INTERVAL '10 minutes'),
    (5,  2, 3,  500.00, 15.00,  515.00, 'PAID',      NOW() - INTERVAL '2 days'),
    (6,  2, 3,   10.00,  2.00,   12.00, 'FAILED',    NOW() - INTERVAL '5 days'),
    (7,  2, 5,   75.00,  2.25,   77.25, 'PENDING',   NOW() - INTERVAL '26 hours'),
    (8,  3, 4, 1000.00, 30.00, 1030.00, 'PAID',      NOW() - INTERVAL '40 days'),
    (9,  3, 4,  300.00,  9.00,  309.00, 'CANCELLED', NOW() - INTERVAL '1 day'),
    (10, 3, 4,  150.00,  4.50,  154.50, 'PAID',      NOW() - INTERVAL '6 hours');

-- keep SERIAL sequences in step with the explicit ids above
SELECT setval('customers_id_seq',  (SELECT MAX(id) FROM customers));
SELECT setval('recipients_id_seq', (SELECT MAX(id) FROM recipients));
SELECT setval('transfers_id_seq',  (SELECT MAX(id) FROM transfers));
