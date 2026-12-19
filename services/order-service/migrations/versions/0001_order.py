from alembic import op
revision = "0001_order"
down_revision = None
branch_labels = None
depends_on = None
def upgrade():
    op.execute("""CREATE TABLE orders (
    id UUID PRIMARY KEY, user_id UUID NOT NULL, idempotency_key VARCHAR(100) NOT NULL,
    request_hash VARCHAR(64) NOT NULL, status VARCHAR(20) NOT NULL CHECK(status IN ('PENDING','PROCESSING','CONFIRMED','FAILED')),
    total_amount NUMERIC(18,2) NOT NULL CHECK(total_amount>=0), created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    fulfillment_status VARCHAR(20) NOT NULL DEFAULT 'UNFULFILLED' CHECK(fulfillment_status IN ('UNFULFILLED','PACKED','SHIPPED','DELIVERED')),
    attempts INTEGER NOT NULL DEFAULT 0, next_attempt TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_token UUID, lease_until TIMESTAMPTZ, failure_reason TEXT,
    UNIQUE(user_id,idempotency_key))""")
    op.execute("CREATE INDEX ix_orders_user_created ON orders(user_id,created_at DESC,id)")
    op.execute("CREATE INDEX ix_orders_pending ON orders(next_attempt,created_at) WHERE status IN ('PENDING','PROCESSING')")
    op.execute("CREATE INDEX ix_orders_status_created ON orders(status,created_at DESC)")
    op.execute("""CREATE TABLE order_items (
    id UUID PRIMARY KEY, order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id UUID NOT NULL, product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity>0), unit_price NUMERIC(12,2) NOT NULL CHECK(unit_price>0),
    UNIQUE(order_id,product_id))""")
    op.execute("""CREATE TABLE outbox_events (
    id UUID PRIMARY KEY, event_type VARCHAR(100) NOT NULL, payload JSONB NOT NULL,
    published BOOLEAN NOT NULL DEFAULT false, attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt TIMESTAMPTZ NOT NULL DEFAULT now(), created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
    op.execute("CREATE INDEX ix_outbox_pending ON outbox_events(next_attempt,created_at) WHERE NOT published")
def downgrade():
    op.execute("DROP TABLE outbox_events")
    op.execute("DROP TABLE order_items")
    op.execute("DROP TABLE orders")
