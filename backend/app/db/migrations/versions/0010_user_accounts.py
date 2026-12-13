"""Google accounts and ownership of new account activity."""
from alembic import op
import sqlalchemy as sa

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'user_account',
        sa.Column('google_subject', sa.Text, primary_key=True),
        sa.Column('email', sa.Text, nullable=False),
        sa.Column('name', sa.Text, nullable=False),
    )
    for table in ('shipment_request', 'transport_request'):
        op.add_column(table, sa.Column('owner_id', sa.Text,
                      sa.ForeignKey('user_account.google_subject', name=f'fk_{table}_owner')))
        op.create_index(f'ix_{table}_owner_created', table, ['owner_id', 'created_at'])


def downgrade():
    for table in ('transport_request', 'shipment_request'):
        op.drop_index(f'ix_{table}_owner_created', table_name=table)
        op.drop_constraint(f'fk_{table}_owner', table, type_='foreignkey')
        op.drop_column(table, 'owner_id')
    op.drop_table('user_account')
