-- PostgreSQL schema for the simulated store (matches data/*.csv column order).
-- Load:  psql $DATABASE_URL -f schema.sql   (run from the store_db folder)
-- Your Alembic models can mirror this; the partial unique index is the DB-level R11 backstop.

BEGIN;

CREATE TABLE users (
  user_id        TEXT PRIMARY KEY,
  role           TEXT NOT NULL CHECK (role IN ('CUSTOMER','AGENT','ADMIN')),
  first_name     TEXT NOT NULL,
  last_name      TEXT NOT NULL,
  email          TEXT NOT NULL UNIQUE,
  phone          TEXT,
  address1       TEXT, address2 TEXT, city TEXT, state TEXT, pincode TEXT,
  upi_handle     TEXT,
  created_at     TIMESTAMPTZ NOT NULL,
  is_demo        BOOLEAN NOT NULL DEFAULT FALSE,
  demo_scenario  TEXT
  -- password_hash is added by the app seeder (bcrypt), not stored in the CSV
);

CREATE TABLE products (
  product_id     TEXT PRIMARY KEY,
  sku            TEXT NOT NULL UNIQUE,
  name           TEXT NOT NULL,
  category       TEXT NOT NULL,
  price_inr      INTEGER NOT NULL CHECK (price_inr > 0),
  warranty_months INTEGER NOT NULL DEFAULT 0,
  returnable_change_of_mind BOOLEAN NOT NULL,
  source         TEXT,
  demo_key       TEXT
);

CREATE TABLE orders (
  order_id       TEXT PRIMARY KEY,
  customer_id    TEXT NOT NULL REFERENCES users(user_id),
  status         TEXT NOT NULL CHECK (status IN ('PLACED','PACKED','SHIPPED','DELIVERED','CANCELLED')),
  placed_at      TIMESTAMPTZ NOT NULL,
  subtotal_inr   INTEGER NOT NULL,
  shipping_fee_inr INTEGER NOT NULL,
  total_amount_inr INTEGER NOT NULL,
  currency       TEXT NOT NULL DEFAULT 'INR',
  payment_mode   TEXT NOT NULL CHECK (payment_mode IN ('PREPAID','COD')),
  shipping_city  TEXT, shipping_state TEXT, shipping_pincode TEXT,
  promised_by    DATE NOT NULL,
  delivered_at   TIMESTAMPTZ,
  cancelled_at   TIMESTAMPTZ,
  cancellation_reason TEXT,
  CHECK (total_amount_inr = subtotal_inr + shipping_fee_inr)
);
CREATE INDEX ix_orders_customer ON orders(customer_id);

CREATE TABLE order_items (
  order_item_id  TEXT PRIMARY KEY,
  order_id       TEXT NOT NULL REFERENCES orders(order_id),
  product_id     TEXT NOT NULL REFERENCES products(product_id),
  sku            TEXT NOT NULL,
  name           TEXT NOT NULL,
  category       TEXT NOT NULL,
  unit_price_inr INTEGER NOT NULL,
  qty            INTEGER NOT NULL CHECK (qty > 0),
  line_total_inr INTEGER NOT NULL,
  CHECK (line_total_inr = unit_price_inr * qty)
);

CREATE TABLE payments (
  payment_id     TEXT PRIMARY KEY,
  order_id       TEXT NOT NULL REFERENCES orders(order_id),
  payment_sequential INTEGER NOT NULL,
  method         TEXT NOT NULL CHECK (method IN ('UPI','COD','CREDIT_CARD','DEBIT_CARD','NET_BANKING','GIFT_CARD')),
  payment_method_id TEXT NOT NULL,
  amount_inr     INTEGER NOT NULL,
  status         TEXT NOT NULL CHECK (status IN ('CAPTURED','FAILED','PENDING','VOIDED')),
  provider_ref   TEXT NOT NULL,
  created_at     TIMESTAMPTZ NOT NULL,
  captured_at    TIMESTAMPTZ
);
CREATE INDEX ix_payments_order ON payments(order_id);

CREATE TABLE shipments (
  shipment_id    TEXT PRIMARY KEY,
  order_id       TEXT NOT NULL UNIQUE REFERENCES orders(order_id),
  carrier        TEXT,
  tracking_no    TEXT,
  status         TEXT NOT NULL CHECK (status IN ('NOT_SHIPPED','IN_TRANSIT','OUT_FOR_DELIVERY','DELIVERED')),
  shipped_at     TIMESTAMPTZ,
  promised_by    DATE NOT NULL,
  delivered_at   TIMESTAMPTZ,
  last_scan_at   TIMESTAMPTZ,
  last_scan_location TEXT
);

CREATE TABLE refunds (
  refund_id      TEXT PRIMARY KEY,
  order_id       TEXT NOT NULL REFERENCES orders(order_id),
  order_item_id  TEXT REFERENCES order_items(order_item_id),
  amount_inr     INTEGER NOT NULL CHECK (amount_inr > 0),
  reason         TEXT NOT NULL,
  method         TEXT NOT NULL CHECK (method IN ('ORIGINAL_METHOD','BANK_TRANSFER','STORE_CREDIT','GIFT_CARD')),
  status         TEXT NOT NULL CHECK (status IN ('PROPOSED','APPROVED','PROCESSING','COMPLETED','REJECTED')),
  created_by     TEXT NOT NULL,
  idempotency_key TEXT NOT NULL UNIQUE,
  created_at     TIMESTAMPTZ NOT NULL,
  completed_at   TIMESTAMPTZ
);
-- R11 backstop: one live refund per order (order-level) or per item
CREATE UNIQUE INDEX ux_one_live_refund
  ON refunds (order_id, COALESCE(order_item_id, 'ORDER'))
  WHERE status IN ('PROPOSED','APPROVED','PROCESSING','COMPLETED');

CREATE TABLE prior_tickets (
  ticket_id      TEXT PRIMARY KEY,
  customer_id    TEXT NOT NULL REFERENCES users(user_id),
  order_id       TEXT REFERENCES orders(order_id),
  status         TEXT NOT NULL,
  category       TEXT, intent TEXT,
  created_at     TIMESTAMPTZ NOT NULL,
  closed_at      TIMESTAMPTZ,
  summary        TEXT
);

-- Load CSVs (empty strings -> NULL)
\copy users         FROM 'data/users.csv'         WITH (FORMAT csv, HEADER true, NULL '')
\copy products      FROM 'data/products.csv'      WITH (FORMAT csv, HEADER true, NULL '')
\copy orders        FROM 'data/orders.csv'        WITH (FORMAT csv, HEADER true, NULL '')
\copy order_items   FROM 'data/order_items.csv'   WITH (FORMAT csv, HEADER true, NULL '')
\copy payments      FROM 'data/payments.csv'      WITH (FORMAT csv, HEADER true, NULL '')
\copy shipments     FROM 'data/shipments.csv'     WITH (FORMAT csv, HEADER true, NULL '')
\copy refunds       FROM 'data/refunds.csv'       WITH (FORMAT csv, HEADER true, NULL '')
\copy prior_tickets FROM 'data/prior_tickets.csv' WITH (FORMAT csv, HEADER true, NULL '')

COMMIT;
