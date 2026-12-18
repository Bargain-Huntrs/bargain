"""Community thread reporting + comment moderation state.

Revision ID: 045
Revises: 044
Create Date: 2026-12-18

Production also receives this shape through the idempotent lazy DDL in
community.py because the Oracle boot path does not run alembic migrations.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "045"
down_revision = "044"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "deal_thread_comments",
        sa.Column("status", sa.String(20), nullable=False, server_default="published"),
    )
    op.create_index("ix_deal_thread_comments_status", "deal_thread_comments", ["status"])

    op.create_table(
        "deal_thread_reports",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "thread_id",
            UUID(as_uuid=True),
            sa.ForeignKey("deal_threads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "comment_id",
            UUID(as_uuid=True),
            sa.ForeignKey("deal_thread_comments.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("reporter_user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reporter_key", sa.String(255), nullable=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("reviewed_by", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_deal_thread_reports_thread", "deal_thread_reports", ["thread_id"])
    op.create_index("ix_deal_thread_reports_comment", "deal_thread_reports", ["comment_id"])
    op.create_index("ix_deal_thread_reports_reporter_user", "deal_thread_reports", ["reporter_user_id"])
    op.create_index("ix_deal_thread_reports_status", "deal_thread_reports", ["status"])
    op.create_index("ix_deal_thread_reports_created", "deal_thread_reports", ["created_at"])


def downgrade():
    op.drop_table("deal_thread_reports")
    op.drop_index("ix_deal_thread_comments_status", table_name="deal_thread_comments")
    op.drop_column("deal_thread_comments", "status")
