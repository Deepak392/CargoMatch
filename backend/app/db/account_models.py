import sqlalchemy as s

from app.db.base import metadata

account = s.Table(
    'user_account', metadata,
    s.Column('google_subject', s.Text, primary_key=True),
    s.Column('email', s.Text, nullable=False),
    s.Column('name', s.Text, nullable=False),
)

account_state = s.Table(
    'account_state', metadata,
    s.Column('key', s.Text, primary_key=True),
    s.Column('value', s.Text, nullable=False),
    s.Column('expires_at', s.DateTime(timezone=True), nullable=False, index=True),
)
