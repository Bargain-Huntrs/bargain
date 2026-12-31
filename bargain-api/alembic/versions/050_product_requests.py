"""product_requests — Lens demand capture ("request this product").

Revision ID: 050
Revises: 049
Create Date: 2026-12-30

NOTE: follows the repo pattern — the authoritative apply path is the
idempotent ensure hook in app/db/session.py; this documents the schema.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "050"
down_revision = "049"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "product_requests",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("retailer", sa.String(40), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("normalized_title", sa.String(300), nullable=False),
        sa.Column("canonical_url", sa.Text()),
        sa.Column("price_seen", sa.Numeric(10, 2)),
        sa.Column("retailer_item_id", sa.String(80)),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "normalized_title", name="uq_product_request_user_title"),
    )
    op.create_index("ix_product_requests_user_id", "product_requests", ["user_id"])
    op.create_index("ix_product_requests_normalized_title", "product_requests", ["normalized_title"])
    op.create_index("ix_product_requests_created_at", "product_requests", ["created_at"])


def downgrade():
    op.drop_table("product_requests")
