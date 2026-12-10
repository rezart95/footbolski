"""Add the organiser token hash to events

Organiser actions (cancel, delete, set the price, split teams, move players on
the pitch, send reminders) used to be authorised by the organiser's name, which
anyone can type. New matches get a random token at creation; only its SHA-256 is
stored here and the browser that created the match keeps the token itself.

Nullable: matches created before this migration have no token and keep the
name check until they are over.

Revision ID: 0019_event_creator_token
Revises: 0018_event_total_cost
Create Date: 2026-12-10
"""

import sqlalchemy as sa
from alembic import op

revision = "0019_event_creator_token"
down_revision = "0018_event_total_cost"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("events", sa.Column("creator_token_hash", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("events", "creator_token_hash")
