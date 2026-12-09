"""Initial schema: store tables (from store_db/schema.sql) + app tables.

Revision ID: 0001
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

STORE = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE users (
  user_id TEXT PRIMARY KEY,
  role TEXT NOT NULL CHECK (role IN ('CUSTOMER','AGENT','ADMIN')),
  first_name TEXT NOT NULL, last_name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE, phone TEXT,
  address1 TEXT, address2 TEXT, city TEXT, state TEXT, pincode TEXT,
  upi_handle TEXT, created_at TIMESTAMPTZ NOT NULL,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE, demo_scenario TEXT,
  password_hash TEXT
);
CREATE TABLE products (
  product_id TEXT PRIMARY KEY, sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
  category TEXT NOT NULL, price_inr INTEGER NOT NULL CHECK (price_inr > 0),
  warranty_months INTEGER NOT NULL DEFAULT 0,
  returnable_change_of_mind BOOLEAN NOT NULL, source TEXT, demo_key TEXT
);
CREATE TABLE orders (
  order_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES users(user_id),
  status TEXT NOT NULL CHECK (status IN ('PLACED','PACKED','SHIPPED','DELIVERED','CANCELLED')),
  placed_at TIMESTAMPTZ NOT NULL, subtotal_inr INTEGER NOT NULL, shipping_fee_inr INTEGER NOT NULL,
  total_amount_inr INTEGER NOT NULL, currency TEXT NOT NULL DEFAULT 'INR',
  payment_mode TEXT NOT NULL CHECK (payment_mode IN ('PREPAID','COD')),
  shipping_city TEXT, shipping_state TEXT, shipping_pincode TEXT,
  promised_by DATE NOT NULL, delivered_at TIMESTAMPTZ, cancelled_at TIMESTAMPTZ, cancellation_reason TEXT,
  CHECK (total_amount_inr = subtotal_inr + shipping_fee_inr)
);
CREATE INDEX ix_orders_customer ON orders(customer_id);
CREATE TABLE order_items (
  order_item_id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES orders(order_id),
  product_id TEXT NOT NULL REFERENCES products(product_id), sku TEXT NOT NULL, name TEXT NOT NULL,
  category TEXT NOT NULL, unit_price_inr INTEGER NOT NULL, qty INTEGER NOT NULL CHECK (qty > 0),
  line_total_inr INTEGER NOT NULL, CHECK (line_total_inr = unit_price_inr * qty)
);
CREATE TABLE payments (
  payment_id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES orders(order_id),
  payment_sequential INTEGER NOT NULL,
  method TEXT NOT NULL CHECK (method IN ('UPI','COD','CREDIT_CARD','DEBIT_CARD','NET_BANKING','GIFT_CARD')),
  payment_method_id TEXT NOT NULL, amount_inr INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('CAPTURED','FAILED','PENDING','VOIDED')),
  provider_ref TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL, captured_at TIMESTAMPTZ
);
CREATE INDEX ix_payments_order ON payments(order_id);
CREATE TABLE shipments (
  shipment_id TEXT PRIMARY KEY, order_id TEXT NOT NULL UNIQUE REFERENCES orders(order_id),
  carrier TEXT, tracking_no TEXT,
  status TEXT NOT NULL CHECK (status IN ('NOT_SHIPPED','IN_TRANSIT','OUT_FOR_DELIVERY','DELIVERED')),
  shipped_at TIMESTAMPTZ, promised_by DATE NOT NULL, delivered_at TIMESTAMPTZ,
  last_scan_at TIMESTAMPTZ, last_scan_location TEXT
);
CREATE TABLE refunds (
  refund_id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES orders(order_id),
  order_item_id TEXT REFERENCES order_items(order_item_id),
  amount_inr INTEGER NOT NULL CHECK (amount_inr > 0), reason TEXT NOT NULL,
  method TEXT NOT NULL CHECK (method IN ('ORIGINAL_METHOD','BANK_TRANSFER','STORE_CREDIT','GIFT_CARD')),
  status TEXT NOT NULL CHECK (status IN ('PROPOSED','APPROVED','PROCESSING','COMPLETED','REJECTED')),
  created_by TEXT NOT NULL, idempotency_key TEXT NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL, completed_at TIMESTAMPTZ
);
-- R11 backstop: one live refund per order (order-level) or per item
CREATE UNIQUE INDEX ux_one_live_refund ON refunds (order_id, COALESCE(order_item_id, 'ORDER'))
  WHERE status IN ('PROPOSED','APPROVED','PROCESSING','COMPLETED');
CREATE TABLE prior_tickets (
  ticket_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES users(user_id),
  order_id TEXT REFERENCES orders(order_id), status TEXT NOT NULL, category TEXT, intent TEXT,
  created_at TIMESTAMPTZ NOT NULL, closed_at TIMESTAMPTZ, summary TEXT
);
"""

APP = """
CREATE SEQUENCE ticket_seq START 5531;
CREATE SEQUENCE refund_seq START 8800;
CREATE TABLE tickets (
  ticket_id TEXT PRIMARY KEY DEFAULT 'T-' || nextval('ticket_seq'),
  customer_id TEXT NOT NULL REFERENCES users(user_id),
  order_id TEXT REFERENCES orders(order_id),
  status TEXT NOT NULL CHECK (status IN ('OPEN','ANALYZING','RESOLVED','PENDING_APPROVAL',
                                         'ESCALATED','IN_PROGRESS','REOPENED','CLOSED')),
  message TEXT NOT NULL,
  analysis JSONB, decision JSONB, citations JSONB,
  outcome TEXT, decision_rule TEXT, approver_role TEXT, execution TEXT,
  reply TEXT, assigned_to TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_tickets_status ON tickets(status);
CREATE TABLE messages (
  id BIGSERIAL PRIMARY KEY, ticket_id TEXT NOT NULL REFERENCES tickets(ticket_id),
  sender TEXT NOT NULL CHECK (sender IN ('CUSTOMER','AI','AGENT')),
  body TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE proposed_actions (
  id BIGSERIAL PRIMARY KEY, ticket_id TEXT NOT NULL REFERENCES tickets(ticket_id),
  order_id TEXT REFERENCES orders(order_id), order_item_id TEXT,
  action_type TEXT NOT NULL, amount_inr INTEGER NOT NULL DEFAULT 0, refund_method TEXT,
  status TEXT NOT NULL CHECK (status IN ('PROPOSED','QUEUED','EXECUTED','REJECTED')),
  execution_mode TEXT, decided_by TEXT, decided_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE vouchers (
  voucher_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES users(user_id),
  order_id TEXT NOT NULL UNIQUE REFERENCES orders(order_id),
  amount_inr INTEGER NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE policy_chunks (
  id BIGSERIAL PRIMARY KEY, slug TEXT NOT NULL, title TEXT NOT NULL, version INTEGER NOT NULL,
  category TEXT, section TEXT NOT NULL, body TEXT NOT NULL,
  effective_from DATE, effective_to DATE,
  tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', section || ' ' || body)) STORED,
  embedding VECTOR(384)          -- filled in Phase 4 (MiniLM); unused in this demo
);
CREATE INDEX ix_chunks_tsv ON policy_chunks USING GIN (tsv);

-- Append-only, hash-chained audit log
CREATE TABLE audit_log (
  id BIGSERIAL PRIMARY KEY, ts TIMESTAMPTZ NOT NULL DEFAULT now(),
  actor TEXT NOT NULL, ticket_id TEXT, event TEXT NOT NULL, payload JSONB NOT NULL,
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL
);
CREATE FUNCTION audit_block() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'audit_log is append-only'; END $$;
CREATE TRIGGER audit_no_update BEFORE UPDATE OR DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION audit_block();
"""


# A frozen copy of the seed data. The evaluation reads from here, so demo clicks
# (refunds, cancellations, vouchers) never change the 78-scenario results.
GOLDEN_TABLES = ["users", "products", "orders", "order_items", "payments", "shipments", "refunds",
                 "prior_tickets", "vouchers"]


def upgrade() -> None:
    """Create the store/application schema and isolated golden evaluation tables."""
    op.execute(STORE)
    op.execute(APP)
    op.execute("CREATE SCHEMA golden;")
    for t in GOLDEN_TABLES:
        op.execute(f"CREATE TABLE golden.{t} (LIKE public.{t} INCLUDING ALL);")


def downgrade() -> None:
    """Drop the application schema objects and the golden evaluation schema."""
    op.execute("""
    DROP TABLE IF EXISTS audit_log, policy_chunks, vouchers, proposed_actions, messages, tickets,
      prior_tickets, refunds, shipments, payments, order_items, orders, products, users CASCADE;
    DROP FUNCTION IF EXISTS audit_block; DROP SEQUENCE IF EXISTS ticket_seq, refund_seq;
    DROP SCHEMA IF EXISTS golden CASCADE;
    """)
