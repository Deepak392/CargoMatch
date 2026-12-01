"""Phase 5: document chunks with pgvector embeddings (384-dim, all-MiniLM-L6-v2)."""
import sqlalchemy as s
from sqlalchemy.types import UserDefinedType

from app.db.base import metadata
from app.db import data_models  # noqa: F401  (FK targets)

EMBEDDING_DIM = 384


class Vector(UserDefinedType):
    cache_ok = True

    def __init__(self, dim):
        self.dim = dim

    def get_col_spec(self, **kw):
        return f'vector({self.dim})'


document_chunk = s.Table(
    'document_chunk', metadata,
    s.Column('chunk_id', s.Text, primary_key=True),                      # {document_id}#c{n}
    s.Column('document_id', s.Text, s.ForeignKey('service_document.document_id', ondelete='CASCADE'), nullable=False),
    s.Column('provider_id', s.Text, s.ForeignKey('provider.provider_id', ondelete='CASCADE'), nullable=False, index=True),
    s.Column('chunk_index', s.Integer, nullable=False),
    s.Column('text', s.Text, nullable=False),
    s.Column('capabilities', s.JSON, nullable=False),                    # curator tags for this passage
    s.Column('cargo', s.JSON, nullable=False),
    s.Column('document_type', s.Text, nullable=False),
    s.Column('source_id', s.Text, s.ForeignKey('data_source.source_id'), nullable=False),
    s.Column('data_status', s.Text, nullable=False),
    s.Column('observed_at', s.DateTime(timezone=True), nullable=False),
    s.Column('content_hash', s.Text, nullable=False),
    s.Column('embedding', Vector(EMBEDDING_DIM)),
    s.Column('embedding_model', s.Text),
    s.Column('embedded_at', s.DateTime(timezone=True)),
)
