"""Phase 5: document_chunk with pgvector embedding and HNSW cosine index. Defined inline (frozen)."""
from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')
    op.create_table(
        'document_chunk',
        sa.Column('chunk_id', sa.Text(), primary_key=True),
        sa.Column('document_id', sa.Text(), sa.ForeignKey('service_document.document_id', ondelete='CASCADE'), nullable=False),
        sa.Column('provider_id', sa.Text(), sa.ForeignKey('provider.provider_id', ondelete='CASCADE'), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('capabilities', sa.JSON(), nullable=False),
        sa.Column('cargo', sa.JSON(), nullable=False),
        sa.Column('document_type', sa.Text(), nullable=False),
        sa.Column('source_id', sa.Text(), sa.ForeignKey('data_source.source_id'), nullable=False),
        sa.Column('data_status', sa.Text(), nullable=False),
        sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('content_hash', sa.Text(), nullable=False),
        sa.Column('embedding_model', sa.Text()),
        sa.Column('embedded_at', sa.DateTime(timezone=True)),
    )
    op.execute('ALTER TABLE document_chunk ADD COLUMN embedding vector(384)')
    op.create_index('ix_document_chunk_provider_id', 'document_chunk', ['provider_id'])
    op.execute('CREATE INDEX ix_document_chunk_embedding_hnsw ON document_chunk USING hnsw (embedding vector_cosine_ops)')


def downgrade():
    op.execute('DROP INDEX IF EXISTS ix_document_chunk_embedding_hnsw')
    op.drop_index('ix_document_chunk_provider_id', table_name='document_chunk')
    op.drop_table('document_chunk')
