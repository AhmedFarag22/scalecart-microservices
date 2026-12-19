from alembic import op
revision = "0001_auth"
down_revision = None
branch_labels = None
depends_on = None
def upgrade():
    op.execute("""CREATE TABLE users (
    id UUID PRIMARY KEY, name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE, password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK(role IN ('customer','admin')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
    op.execute("CREATE INDEX ix_users_created ON users(created_at DESC, id)")
def downgrade():
    op.execute("DROP TABLE users")
