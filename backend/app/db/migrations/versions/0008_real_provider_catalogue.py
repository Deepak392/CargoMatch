"""Remove the retired demo catalogue and its dependent recommendation history."""

from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade():
    # Coordinate with catalogue ingestion. Shipment specifications are independent of a provider.
    op.execute('SELECT pg_advisory_xact_lock(20261129)')
    op.execute("""
        DELETE FROM transport_request
        WHERE provider_id LIKE 'PRV-S-%'
           OR run_id IN (SELECT run_id FROM recommendation_run WHERE mode = 'synthetic')
    """)
    op.execute("""
        DELETE FROM explanation_record
        WHERE run_id IN (SELECT run_id FROM recommendation_run WHERE mode = 'synthetic')
    """)
    op.execute("DELETE FROM recommendation_run WHERE mode = 'synthetic'")
    for table in ('provider_source', 'provider_cargo_support', 'provider_capability',
                  'provider_service_area', 'quote_availability', 'vehicle', 'service_document'):
        op.execute(f"""
            DELETE FROM {table} WHERE provider_id IN (
                SELECT provider_id FROM provider WHERE data_status = 'synthetic'
            )
        """)
    # Deleting service documents cascades to document_chunk.
    op.execute("DELETE FROM provider WHERE data_status = 'synthetic'")
    op.execute("DELETE FROM ingestion_job WHERE job_type = 'synthetic'")
    op.execute("DELETE FROM data_source WHERE source_type = 'synthetic'")
    op.create_check_constraint('ck_provider_real_only', 'provider', "provider_id LIKE 'PRV-R-%'")
    op.create_check_constraint('ck_recommendation_real_only', 'recommendation_run', "mode = 'real'")


def downgrade():
    # The old schema can be restored. Removed demo rows require a database backup.
    op.drop_constraint('ck_recommendation_real_only', 'recommendation_run', type_='check')
    op.drop_constraint('ck_provider_real_only', 'provider', type_='check')
