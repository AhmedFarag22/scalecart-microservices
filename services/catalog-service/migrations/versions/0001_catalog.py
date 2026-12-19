from alembic import op
revision = "0001_catalog"
down_revision = None
branch_labels = None
depends_on = None
def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("""CREATE TABLE products (
    id UUID PRIMARY KEY, name VARCHAR(200) NOT NULL, description TEXT NOT NULL,
    category VARCHAR(100) NOT NULL, price NUMERIC(12,2) NOT NULL CHECK(price>0),
    image_url VARCHAR(1000), sold_count INTEGER NOT NULL DEFAULT 0 CHECK(sold_count>=0),
    active BOOLEAN NOT NULL DEFAULT true, created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
    op.execute("CREATE INDEX ix_products_category_price ON products(category,price,id) WHERE active")
    op.execute("CREATE INDEX ix_products_created ON products(created_at DESC,id) WHERE active")
    op.execute("CREATE INDEX ix_products_popular ON products(sold_count DESC,id) WHERE active")
    op.execute("CREATE INDEX ix_products_name_trgm ON products USING gin(name gin_trgm_ops) WHERE active")
    op.execute("CREATE TABLE processed_events (id UUID PRIMARY KEY, processed_at TIMESTAMPTZ DEFAULT now())")
def downgrade():
    op.execute("DROP TABLE processed_events")
    op.execute("DROP TABLE products")
