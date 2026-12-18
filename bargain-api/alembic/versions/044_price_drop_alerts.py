"""Price-drop alerts: deal_watches + price_drop_notifications + user toggle.

Revision ID: 044
Revises: 043
Create Date: 2026-12-29

NOTE: production alembic_version lags behind this chain — the authoritative
apply path is the idempotent `ensure_price_drop_schema` startup hook in
app/db/session.py (same pattern as ensure_privacy_schema). This file
documents the schema for any env where alembic does run.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "044"
down_revision = "043"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "deal_watches",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("deal_id", UUID(as_uuid=True), sa.ForeignKey("arbitrage_deals.id"), nullable=False),
        sa.Column("target_price", sa.Numeric(10, 2)),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "deal_id", name="uq_deal_watches_user_deal"),
    )
    op.create_index("ix_deal_watches_user_id", "deal_watches", ["user_id"])
    op.create_index("ix_deal_watches_deal_id", "deal_watches", ["deal_id"])

    op.create_table(
        "price_drop_notifications",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("deal_id", UUID(as_uuid=True), sa.ForeignKey("arbitrage_deals.id"), nullable=False),
        sa.Column("watch_id", UUID(as_uuid=True), sa.ForeignKey("deal_watches.id", ondelete="SET NULL"), nullable=True),
        sa.Column("old_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("new_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending"),
        sa.Column("attempts", sa.Integer(), server_default="0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("sent_at", sa.DateTime()),
    )
    op.create_index("ix_price_drop_notifications_status", "price_drop_notifications", ["status"])
    op.create_index("ix_price_drop_notifications_user_id", "price_drop_notifications", ["user_id"])
    op.create_index("ix_price_drop_notifications_deal_id", "price_drop_notifications", ["deal_id"])

    op.add_column(
        "users",
        sa.Column("price_drop_alerts_enabled", sa.Boolean(), server_default="true", nullable=False),
    )


def downgrade():
    op.drop_column("users", "price_drop_alerts_enabled")
    op.drop_table("price_drop_notifications")
    op.drop_table("deal_watches")
