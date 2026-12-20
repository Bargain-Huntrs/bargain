"""Store-level deal watches + match-notification queue.

Revision ID: 049
Revises: 048
Create Date: 2026-12-29

NOTE: production alembic_version lags behind this chain — the authoritative
apply path is the idempotent `ensure_store_watch_schema` startup hook in
app/db/session.py (same pattern as ensure_price_drop_schema). This file
documents the schema for any env where alembic does run.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "049"
down_revision = "048"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "store_watches",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("retailer", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "retailer", name="uq_store_watches_user_retailer"),
    )
    op.create_index("ix_store_watches_user_id", "store_watches", ["user_id"])
    op.create_index("ix_store_watches_retailer", "store_watches", ["retailer"])

    op.create_table(
        "store_match_notifications",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("deal_id", UUID(as_uuid=True), sa.ForeignKey("arbitrage_deals.id"), nullable=False),
        sa.Column("watch_id", UUID(as_uuid=True), sa.ForeignKey("store_watches.id", ondelete="SET NULL"), nullable=True),
        sa.Column("retailer", sa.String(100), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending"),
        sa.Column("attempts", sa.Integer(), server_default="0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("sent_at", sa.DateTime()),
        sa.UniqueConstraint("user_id", "deal_id", name="uq_store_match_user_deal"),
    )
    op.create_index("ix_store_match_notifications_user_id", "store_match_notifications", ["user_id"])
    op.create_index("ix_store_match_notifications_deal_id", "store_match_notifications", ["deal_id"])
    op.create_index("ix_store_match_notifications_retailer", "store_match_notifications", ["retailer"])
    op.create_index("ix_store_match_notifications_status", "store_match_notifications", ["status"])


def downgrade():
    op.drop_table("store_match_notifications")
    op.drop_table("store_watches")
