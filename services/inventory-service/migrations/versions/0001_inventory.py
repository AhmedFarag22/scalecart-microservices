from alembic import op
revision = "0001_inventory"
down_revision = None
branch_labels = None
depends_on = None
def upgrade():
    op.execute("""CREATE TABLE inventory (
    product_id UUID PRIMARY KEY, available_quantity INTEGER NOT NULL DEFAULT 0 CHECK(available_quantity>=0),
    reserved_quantity INTEGER NOT NULL DEFAULT 0 CHECK(reserved_quantity>=0),
    sold_quantity INTEGER NOT NULL DEFAULT 0 CHECK(sold_quantity>=0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE stock_reservations (
    id UUID PRIMARY KEY, order_id UUID NOT NULL, product_id UUID NOT NULL REFERENCES inventory(product_id),
    quantity INTEGER NOT NULL CHECK(quantity>0),
    status VARCHAR(20) NOT NULL CHECK(status IN ('RESERVED','CONFIRMED','RELEASED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(), UNIQUE(order_id,product_id))""")
    op.execute("CREATE INDEX ix_inventory_available ON inventory(available_quantity)")
    op.execute("CREATE TABLE stock_batches (order_id UUID PRIMARY KEY, request_hash VARCHAR(64) NOT NULL, status VARCHAR(20) NOT NULL CHECK(status IN ('RESERVED','CONFIRMED','RELEASED')))")
def downgrade():
    op.execute("DROP TABLE stock_batches")
    op.execute("DROP TABLE stock_reservations")
    op.execute("DROP TABLE inventory")
