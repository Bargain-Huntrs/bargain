"""BOLO match alerts: bolo_match_notifications queue table.

Revision ID: 048
Revises: 047
Create Date: 2026-12-19

NOTE: production alembic_version lags behind this chain — the authoritative
apply path is the idempotent `ensure_bolo_schema` startup hook in
app/db/session.py (same pattern as ensure_price_drop_schema). This file
documents the schema for any env where alembic does run.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "048"
down_revision = "047"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "bolo_match_notifications",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("deal_id", UUID(as_uuid=True), sa.ForeignKey("arbitrage_deals.id"), nullable=False),
        sa.Column("item_id", UUID(as_uuid=True), sa.ForeignKey("user_list_items.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(20), server_default="pending"),
        sa.Column("attempts", sa.Integer(), server_default="0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("sent_at", sa.DateTime()),
    )
    op.create_index("ix_bolo_match_notifications_user_id", "bolo_match_notifications", ["user_id"])
    op.create_index("ix_bolo_match_notifications_deal_id", "bolo_match_notifications", ["deal_id"])
    op.create_index("ix_bolo_match_notifications_status", "bolo_match_notifications", ["status"])


def downgrade():
    op.drop_table("bolo_match_notifications")
