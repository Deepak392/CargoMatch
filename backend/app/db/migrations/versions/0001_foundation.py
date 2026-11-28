from alembic import op
import sqlalchemy as sa
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table("data_source", sa.Column("source_id", sa.Text, primary_key=True), sa.Column("source_type", sa.Text, nullable=False), sa.Column("title", sa.Text, nullable=False), sa.Column("url", sa.Text), sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False), sa.Column("usage_basis", sa.Text, nullable=False))
    for name in ("cargo_category", "handling_capability", "vehicle_category"):
        extra = [sa.Column("in_scope", sa.Boolean, nullable=False)] if name == "cargo_category" else []
        op.create_table(name, sa.Column("code", sa.Text, primary_key=True), sa.Column("label", sa.Text, nullable=False), sa.Column("description", sa.Text), *extra)

def downgrade():
    for name in ("vehicle_category", "handling_capability", "cargo_category", "data_source"):
        op.drop_table(name)
    # Retain shared vector extension deliberately.
