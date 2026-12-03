"""Track passenger departure-ready SMS delivery.

Revision ID: 9c4a6f2e8b1d
Revises: 4f9c2a7b1d6e
Create Date: 2026-12-02 10:10:00
"""
from alembic import op
import sqlalchemy as sa


revision = "9c4a6f2e8b1d"
down_revision = "4f9c2a7b1d6e"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("departure_sms_sent_at", sa.DateTime(timezone=True), nullable=True)
        )


def downgrade():
    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.drop_column("departure_sms_sent_at")
