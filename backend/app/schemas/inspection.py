"""
Inspection API response schemas (M3C).

Design principles
-----------------
* ORM models never leave the repository layer. These Pydantic schemas
  are the only types that cross into the API/route layer.
* `from_orm` class methods on each schema own the ORM → DTO mapping.
  Routes never access ORM fields directly.
* model_config = ConfigDict(from_attributes=True) enables reading from
  SQLAlchemy ORM instances (replaces orm_mode=True in Pydantic v1).
* No nested ORM objects in list responses — only flat fields.
  Detail responses (PostDetailResponse) include nested comments.
* PaginatedResponse[T] is generic and reusable for all future list
  endpoints. total is intentionally absent from list responses — see
  cursor pagination notes in ARCHITECTURE.md.
* duration_seconds uses @computed_field so it participates in
  serialisation automatically without model_post_init hacks.
* comments uses Field(default_factory=list) to avoid the mutable
  default pitfall where a single list instance is shared across all
  PostDetailResponse instances.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Shared pagination envelope
# ---------------------------------------------------------------------------


class PaginatedResponse(BaseModel, Generic[T]):
    """
    Standard list envelope for offset-paginated endpoints.

    total is intentionally omitted:
      - Avoids a COUNT(*) on every list request.
      - Prepares for cursor pagination migration in Phase 2.
        (cursor APIs have no cheap total count)
      - Clients detect last page via: len(items) < limit

    When total IS needed (e.g. /stats), use PaginatedResponseWithTotal.
    """

    items: list[T]
    limit: int
    offset: int


class PaginatedResponseWithTotal(PaginatedResponse[T], Generic[T]):
    """Extended envelope where total count is explicitly computed."""

    total: int


# ---------------------------------------------------------------------------
# Source
# ---------------------------------------------------------------------------


class SourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    created_at: datetime


# ---------------------------------------------------------------------------
# ScrapeJob
# ---------------------------------------------------------------------------


class ScrapeJobResponse(BaseModel):
    """
    Flat ScrapeJob row for list and detail responses.

    duration_seconds uses @computed_field (Pydantic v2):
      - Declared as a @property with @computed_field decorator.
      - Automatically included in model serialization (model.model_dump(),
        model_json_schema(), FastAPI response).
      - No model_post_init, no object.__setattr__ hacks.
      - Returns None when the job has not started or not finished yet.

    SQL emitted by ScrapeJobRepository.list():
        SELECT scrape_jobs.id, source_id, subreddit, status,
               posts_fetched, comments_fetched, error_message,
               started_at, finished_at, created_at
        FROM scrape_jobs
        ORDER BY created_at DESC
        LIMIT :limit OFFSET :offset;

    Index used: ix_scrape_jobs_status_created (status, created_at DESC)
    — covers the ORDER BY and optional WHERE status filter.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: UUID
    subreddit: str | None
    status: str
    posts_fetched: int
    comments_fetched: int
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def duration_seconds(self) -> float | None:
        """
        Wall-clock duration of the scrape job.
        Computed at serialization time — never stored in DB.
        None when job is pending, running, or started_at is missing.
        """
        if self.started_at and self.finished_at:
            return (self.finished_at - self.started_at).total_seconds()
        return None


class ScrapeJobDetailResponse(ScrapeJobResponse):
    """
    Single-job detail view.
    Inherits all ScrapeJobResponse fields including computed duration_seconds.
    Named separately so route signatures are explicit about intent.
    """
    pass


# ---------------------------------------------------------------------------
# Comment
# ---------------------------------------------------------------------------


class CommentResponse(BaseModel):
    """
    Flat comment row — only used nested inside PostDetailResponse.
    No standalone comment list endpoint in M3C (comments are always
    accessed via their parent post).

    raw is intentionally excluded: it's an internal audit field,
    not for API consumers.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    external_id: str
    body: str | None
    author: str | None
    score: int
    posted_at: datetime | None
    normalized_text: str | None
    language: str | None


# ---------------------------------------------------------------------------
# Post
# ---------------------------------------------------------------------------


class PostResponse(BaseModel):
    """
    Flat post row for list responses. No nested comments.

    Deliberately excludes:
      - normalized_text: can be large (full post text); present in detail only
      - raw: internal audit JSONB, never exposed to API consumers

    SQL emitted by PostRepository.list_by_subreddit():
        SELECT id, source_id, external_id, subreddit, title, body,
               author, url, score, num_comments, engagement_score,
               language, scraped_at, posted_at
        FROM posts
        WHERE subreddit = :subreddit
        ORDER BY scraped_at DESC        -- or score DESC / engagement_score DESC
        LIMIT :limit OFFSET :offset;

    Index: ix_posts_subreddit_scraped (subreddit, scraped_at DESC)
      - WHERE subreddit = :sub  →  index range scan on leading column
      - ORDER BY scraped_at DESC  →  covered by index; no sort step
      - Result: index scan only, O(limit) rows touched
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: UUID
    external_id: str
    subreddit: str | None
    title: str
    body: str | None
    author: str | None
    url: str | None
    score: int
    num_comments: int
    engagement_score: float | None
    language: str | None
    scraped_at: datetime | None
    posted_at: datetime | None


class PostDetailResponse(PostResponse):
    """
    Single post with normalized_text and embedded comments.

    comments uses Field(default_factory=list) — NOT a bare [] default.

    Why this matters:
      Python evaluates default argument expressions once at class
      definition time. `comments: list[CommentResponse] = []` would
      share ONE list object across ALL PostDetailResponse instances.
      Appending to one instance's list would corrupt other instances.
      Field(default_factory=list) calls list() fresh for each instance.

      Pydantic v2 raises a warning for mutable defaults; this makes
      the intent explicit and silences the warning.

    SQL emitted by PostRepository.get_with_comments():
        SELECT posts.*, comments.*
        FROM posts
        LEFT OUTER JOIN comments ON comments.post_id = posts.id
        WHERE posts.id = :post_id;

        -- followed by: result.unique().scalar_one_or_none()
        -- .unique() deduplicates the post row (one row per comment
        --  in the JOIN result), collecting comments into post.comments

    Index: PK on posts.id (point lookup) +
           FK index on comments.post_id (JOIN condition)
    Query complexity: O(1) post lookup + O(k) comment rows where k
    is the comment count for that post.
    """

    normalized_text: str | None = None
    comments: list[CommentResponse] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Subreddit
# ---------------------------------------------------------------------------


class SubredditStats(BaseModel):
    """
    Per-subreddit aggregate — not an ORM entity.
    Constructed from raw dict projections returned by
    PostRepository.subreddit_stats() GROUP BY query.

    last_job_status is populated by InspectionService after a
    bounded per-subreddit job lookup (see service docstring for
    the window-function migration path when subreddit count grows).
    """

    subreddit: str
    post_count: int
    avg_engagement: float | None
    last_scraped_at: datetime | None
    last_job_status: str | None = None


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------


class IngestionHealthStats(BaseModel):
    """
    Operational health snapshot for the ingestion pipeline.
    Admin/ops-oriented — not shaped for end-user dashboard display.
    """

    total_posts: int
    total_comments: int
    total_jobs: int
    jobs_by_status: dict[str, int]
    subreddits_tracked: int
    recent_failures: list[ScrapeJobResponse]


class SystemStatsResponse(BaseModel):
    """
    Top-level /stats response.
    Namespaced sections (ingestion, ai, opportunities) allow Phase 2+
    stats to be added without breaking existing consumers.
    """

    ingestion: IngestionHealthStats
    # Phase 2: ai_extraction: ExtractionStats
    # Phase 3: opportunities: OpportunityStats
