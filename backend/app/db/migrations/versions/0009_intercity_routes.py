"""Add city reference data and source-backed, directed provider routes."""

from alembic import op
import sqlalchemy as sa

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'city',
        sa.Column('city_id', sa.Text(), primary_key=True),
        sa.Column('name', sa.Text(), nullable=False),
    )
    op.execute("INSERT INTO city (city_id, name) VALUES ('chennai', 'Chennai')")
    op.add_column('locality', sa.Column('city_id', sa.Text(), sa.ForeignKey('city.city_id', name='fk_locality_city')))
    op.execute("UPDATE locality SET city_id = 'chennai'")
    op.alter_column('locality', 'city_id', nullable=False)
    op.create_table(
        'provider_route',
        sa.Column('route_id', sa.Text(), primary_key=True),
        sa.Column('provider_id', sa.Text(), sa.ForeignKey('provider.provider_id'), nullable=False),
        sa.Column('origin_city_id', sa.Text(), sa.ForeignKey('city.city_id'), nullable=False),
        sa.Column('destination_city_id', sa.Text(), sa.ForeignKey('city.city_id'), nullable=False),
        sa.Column('scope', sa.Text(), nullable=False),
        sa.Column('cargo_code', sa.Text(), sa.ForeignKey('cargo_category.code')),
        sa.Column('source_id', sa.Text(), sa.ForeignKey('data_source.source_id'), nullable=False),
        sa.Column('data_status', sa.Text(), nullable=False),
        sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('origin_city_id <> destination_city_id', name='ck_provider_route_distinct_cities'),
        sa.CheckConstraint("data_status IN ('source_listed', 'provider_supplied', 'stale')", name='ck_provider_route_provenance'),
    )
    op.create_index('ix_provider_route_cities', 'provider_route', ['origin_city_id', 'destination_city_id', 'provider_id'])


def downgrade():
    op.drop_table('provider_route')
    op.drop_constraint('fk_locality_city', 'locality', type_='foreignkey')
    op.drop_column('locality', 'city_id')
    op.drop_table('city')
