"""Create domain tables for Trend Hunter Agent.

Revision ID: 20260517_0002
Revises: 20260517_0001
Create Date: 2026-05-17
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "20260517_0002"
down_revision: Union[str, None] = "20260517_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

EMBEDDING_DIM = 384


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("display_name", sa.String(100)),
        sa.Column("description", sa.Text()),
        sa.Column("config", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("name", name="uq_sources_name"),
    )

    op.create_table(
        "scrape_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subreddit", sa.String(100), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("posts_fetched", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("comments_fetched", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_scrape_jobs_status_created", "scrape_jobs", ["status", "created_at"])
    op.create_index("ix_scrape_jobs_subreddit", "scrape_jobs", ["subreddit"])

    op.create_table(
        "posts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scrape_job_id", postgresql.UUID(as_uuid=True)),
        sa.Column("external_id", sa.String(64), nullable=False),
        sa.Column("subreddit", sa.String(100), nullable=False),
        sa.Column("title", sa.Text()),
        sa.Column("body", sa.Text()),
        sa.Column("author", sa.String(100)),
        sa.Column("url", sa.Text()),
        sa.Column("score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("num_comments", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("scraped_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("posted_at", sa.DateTime(timezone=True)),
        sa.Column("raw", postgresql.JSONB()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scrape_job_id"], ["scrape_jobs.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("source_id", "external_id", name="uq_posts_source_external"),
    )
    op.create_index("ix_posts_subreddit_scraped", "posts", ["subreddit", "scraped_at"])
    op.create_index("ix_posts_source_scraped", "posts", ["source_id", "scraped_at"])

    op.create_table(
        "comments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_id", sa.String(64), nullable=False),
        sa.Column("body", sa.Text()),
        sa.Column("author", sa.String(100)),
        sa.Column("score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("posted_at", sa.DateTime(timezone=True)),
        sa.Column("raw", postgresql.JSONB()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("post_id", "external_id", name="uq_comments_post_external"),
    )
    op.create_index("ix_comments_post_score", "comments", ["post_id", "score"])

    op.create_table(
        "pain_points",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("subreddit", sa.String(100)),
        sa.Column("mention_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("severity_score", sa.Float()),
        sa.Column("evidence_post_ids", postgresql.ARRAY(postgresql.UUID(as_uuid=True))),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("embedding", Vector(EMBEDDING_DIM)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_pain_points_subreddit_mentions", "pain_points", ["subreddit", "mention_count"]
    )
    op.create_index(
        "ix_pain_points_label_subreddit", "pain_points", ["label", "subreddit"]
    )

    op.create_table(
        "opportunities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("pain_point_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("pitch", sa.Text()),
        sa.Column("target_user", sa.Text()),
        sa.Column("monetization_hint", sa.Text()),
        sa.Column("feasibility_score", sa.Float()),
        sa.Column("market_score", sa.Float()),
        sa.Column("overall_score", sa.Float()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["pain_point_id"], ["pain_points.id"], ondelete="CASCADE"
        ),
    )
    op.create_index("ix_opportunities_overall_score", "opportunities", ["overall_score"])
    op.create_index("ix_opportunities_pain_point", "opportunities", ["pain_point_id"])

    # Default data source for Reddit scraper (M3)
    op.execute(
        """
        INSERT INTO sources (id, name, display_name, description, config, is_active)
        VALUES (
            gen_random_uuid(),
            'reddit',
            'Reddit',
            'Reddit subreddit discussions via PRAW',
            '{}',
            true
        )
        ON CONFLICT (name) DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_table("opportunities")
    op.drop_table("pain_points")
    op.drop_table("comments")
    op.drop_table("posts")
    op.drop_table("scrape_jobs")
    op.drop_table("sources")
