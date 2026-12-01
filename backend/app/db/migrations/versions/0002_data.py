from alembic import op
from app.db.data_models import NEW
revision='0002'
down_revision='0001'
branch_labels=None
depends_on=None

def upgrade():
    for table in NEW: table.create(op.get_bind())

def downgrade():
    for table in reversed(NEW): table.drop(op.get_bind())
