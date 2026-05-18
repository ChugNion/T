"""Add normalized content fields for ingestion pipeline.

Revision ID: 20260517_0003
Revises: 20260517_0002
Create Date: 2026-05-17

Adds columns to separate immutable raw payloads from derived fields used by
LLM and embedding pipelines (normalized_text, language, engagement_score).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260517_0003"
down_revision: Union[str, None] = "20260517_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("posts", sa.Column("normalized_text", sa.Text(), nullable=True))
    op.add_column("posts", sa.Column("language", sa.String(length=10), nullable=True))
    op.add_column("posts", sa.Column("engagement_score", sa.Float(), nullable=True))
    op.add_column(
        "posts",
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_posts_engagement_score", "posts", ["engagement_score"])

    op.add_column("comments", sa.Column("normalized_text", sa.Text(), nullable=True))
    op.add_column("comments", sa.Column("language", sa.String(length=10), nullable=True))
    op.add_column(
        "comments",
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("comments", "processed_at")
    op.drop_column("comments", "language")
    op.drop_column("comments", "normalized_text")

    op.drop_index("ix_posts_engagement_score", table_name="posts")
    op.drop_column("posts", "processed_at")
    op.drop_column("posts", "engagement_score")
    op.drop_column("posts", "language")
    op.drop_column("posts", "normalized_text")
