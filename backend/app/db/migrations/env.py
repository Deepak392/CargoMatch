from alembic import context
from app.db.session import engine
from app.db.base import metadata
import app.db.data_models  # register phase 2 tables
import app.db.shipment_models
import app.db.recommendation_models
import app.db.retrieval_models
import app.db.explanation_models
import app.db.request_models
import app.db.dispatch_models
if context.is_offline_mode():
    context.configure(url=engine.url, target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
