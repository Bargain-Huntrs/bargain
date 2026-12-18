"""Composite index on alerts(user_id, created_at) for hot per-user queries.

Every per-user alert path (rate-limit count, ASIN dedupe, list views, unread
badge) filters on user_id and orders/scans by created_at. Without this index
each call seq-scans the whole alerts table — measured at hundreds of
thousands of scans/day in production.

Revision ID: 042
Revises: 041
Create Date: 2026-12-18
"""
from alembic import op

revision = "042"
down_revision = "041"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_alerts_user_created",
        "alerts",
        ["user_id", "created_at"],
        if_not_exists=True,
    )


def downgrade():
    op.drop_index("ix_alerts_user_created", table_name="alerts")
