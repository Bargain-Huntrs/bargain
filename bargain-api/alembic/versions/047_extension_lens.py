"""Reseller extension (Lens) tables + auth_sessions extension metadata.

Revision ID: 047
Revises: 046
Create Date: 2026-12-29

The Oracle production boot path also creates these additive tables/columns
through ``ensure_extension_schema()`` because migrations are not
authoritative there.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "047"
down_revision = "046"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "extension_products",
        sa.Column("product_key", sa.String(255), primary_key=True),
        sa.Column("retailer", sa.String(50), nullable=False),
        sa.Column("retailer_item_id", sa.String(120), nullable=True),
        sa.Column("upc", sa.String(32), nullable=True),
        sa.Column("gtin", sa.String(32), nullable=True),
        sa.Column("mpn", sa.String(120), nullable=True),
        sa.Column("model", sa.String(120), nullable=True),
        sa.Column("brand", sa.String(160), nullable=True),
        sa.Column("title", sa.String(600), nullable=False),
        sa.Column("normalized_title", sa.String(600), nullable=True),
        sa.Column("category_hints", sa.JSON(), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("extractor_versions", sa.JSON(), nullable=True),
    )
    op.create_index("ix_extension_products_retailer", "extension_products", ["retailer"])
    op.create_index("ix_extension_products_retailer_item_id", "extension_products", ["retailer_item_id"])
    op.create_index("ix_extension_products_upc", "extension_products", ["upc"])

    op.create_table(
        "comp_snapshots",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("marketplace", sa.String(30), nullable=False),
        sa.Column("query_hash", sa.String(64), nullable=False),
        sa.Column("query_text", sa.String(600), nullable=False),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("stats", sa.JSON(), nullable=True),
        sa.Column("sample_comps", sa.JSON(), nullable=True),
        sa.Column("negative", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_comp_snapshots_query_hash", "comp_snapshots", ["query_hash"], unique=True)
    op.create_index("ix_comp_snapshots_expires_at", "comp_snapshots", ["expires_at"])

    op.create_table(
        "product_comp_links",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("product_key", sa.String(255), sa.ForeignKey("extension_products.product_key"), nullable=False),
        sa.Column("comp_snapshot_id", UUID(as_uuid=True), sa.ForeignKey("comp_snapshots.id"), nullable=False),
        sa.Column("match_method", sa.String(40), nullable=False),
        sa.Column("match_confidence", sa.Float(), nullable=False),
        sa.Column("query_used", sa.String(600), nullable=True),
        sa.Column("features", sa.JSON(), nullable=True),
        sa.Column("corrected_by_user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_product_comp_links_product_key", "product_comp_links", ["product_key"])

    op.create_table(
        "extension_analyses",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("product_key", sa.String(255), nullable=False),
        sa.Column("input", sa.JSON(), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("saved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_extension_analyses_user_id", "extension_analyses", ["user_id"])
    op.create_index("ix_extension_analyses_product_key", "extension_analyses", ["product_key"])
    op.create_index("ix_extension_analyses_created_at", "extension_analyses", ["created_at"])

    op.create_table(
        "extension_usage_counters",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("period_start", sa.DateTime(), nullable=False),
        sa.Column("fresh_lookups", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("corrections", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("user_id", "period_start", name="uq_extension_usage_user_period"),
    )
    op.create_index("ix_extension_usage_counters_user_id", "extension_usage_counters", ["user_id"])

    op.create_table(
        "extension_pairing_tokens",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("device_label", sa.String(160), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("claimed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_extension_pairing_tokens_user_id", "extension_pairing_tokens", ["user_id"])
    op.create_index("ix_extension_pairing_tokens_token_hash", "extension_pairing_tokens", ["token_hash"], unique=True)

    op.add_column("auth_sessions", sa.Column("client_type", sa.String(20), nullable=True))
    op.add_column("auth_sessions", sa.Column("device_label", sa.String(160), nullable=True))
    op.add_column("auth_sessions", sa.Column("generation", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("auth_sessions", "generation")
    op.drop_column("auth_sessions", "device_label")
    op.drop_column("auth_sessions", "client_type")
    op.drop_table("extension_pairing_tokens")
    op.drop_table("extension_usage_counters")
    op.drop_table("extension_analyses")
    op.drop_table("product_comp_links")
    op.drop_table("comp_snapshots")
    op.drop_table("extension_products")
