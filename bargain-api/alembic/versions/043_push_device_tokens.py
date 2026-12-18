"""Multi-device push notification token ledger.

Revision ID: 043
Revises: 042
Create Date: 2026-12-18
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "043"
down_revision = "042"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "push_device_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token", sa.String(500), nullable=False),
        sa.Column("platform", sa.String(40), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_push_device_tokens_user_id", "push_device_tokens", ["user_id"], if_not_exists=True)
    op.create_index("ix_push_device_tokens_token", "push_device_tokens", ["token"], unique=True, if_not_exists=True)

    # Backfill existing single-device registrations so active users do not
    # silently lose push delivery when the multi-device reader takes over.
    op.execute(
        """
        INSERT INTO push_device_tokens (id, user_id, token, platform, created_at, last_seen_at)
        SELECT gen_random_uuid(), id, fcm_token, 'legacy', NOW(), NOW()
        FROM users
        WHERE fcm_token IS NOT NULL AND BTRIM(fcm_token) <> ''
        ON CONFLICT (token) DO NOTHING
        """
    )


def downgrade():
    op.drop_index("ix_push_device_tokens_token", table_name="push_device_tokens")
    op.drop_index("ix_push_device_tokens_user_id", table_name="push_device_tokens")
    op.drop_table("push_device_tokens")
