import sqlalchemy as s
from app.db.base import metadata
shipment=s.Table('shipment_request',metadata,s.Column('shipment_id',s.Text,primary_key=True),s.Column('created_at',s.DateTime(timezone=True),nullable=False),s.Column('result',s.JSON,nullable=False))
