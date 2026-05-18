"""
Reddit ingestion service — transport → normalize → persist.

M3B-0: synchronous scrape inside async DB session; one commit on success.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.reddit import RedditTransport, create_reddit_transport
from app.core.exceptions import AppError
from app.models.post import Post
from app.models.scrape_job import ScrapeJob, ScrapeJobStatus
from app.repositories.comment import CommentRepository
from app.repositories.post import PostRepository
from app.repositories.scrape_job import ScrapeJobRepository
from app.repositories.source import SourceRepository
from app.schemas.comment import CommentCreate, CommentUpdate
from app.schemas.ingestion import IngestionResult, IngestionStats
from app.schemas.post import PostCreate, PostUpdate
from app.schemas.reddit import RedditNormalizedComment, RedditNormalizedPost, RedditSort
from app.schemas.scrape_job import ScrapeJobCreate, ScrapeJobUpdate
from app.scrapers.reddit import RedditScraper

logger = logging.getLogger(__name__)

REDDIT_SOURCE_NAME = "reddit"


class IngestionError(AppError):
    def __init__(self, message: str, *, cause: Exception | None = None) -> None:
        super().__init__(message, status_code=500, code="ingestion_error")
        self.cause = cause


def _normalized_post_to_create(
    normalized: RedditNormalizedPost,
    *,
    source_id: UUID,
    scrape_job_id: UUID,
) -> PostCreate:
    return PostCreate(
        source_id=source_id,
        scrape_job_id=scrape_job_id,
        external_id=normalized.external_id,
        subreddit=normalized.subreddit,
        title=normalized.title,
        body=normalized.body,
        author=normalized.author,
        url=normalized.url,
        score=normalized.score,
        num_comments=normalized.num_comments,
        scraped_at=normalized.scraped_at,
        posted_at=normalized.posted_at,
        normalized_text=normalized.normalized_text,
        language=normalized.language,
        engagement_score=normalized.engagement_score,
        processed_at=normalized.processed_at,
        raw=normalized.raw,
    )


def _normalized_post_to_update(normalized: RedditNormalizedPost) -> PostUpdate:
    return PostUpdate(
        title=normalized.title,
        body=normalized.body,
        score=normalized.score,
        num_comments=normalized.num_comments,
        normalized_text=normalized.normalized_text,
        language=normalized.language,
        engagement_score=normalized.engagement_score,
        processed_at=normalized.processed_at,
        raw=normalized.raw,
    )


def _normalized_comment_to_create(
    normalized: RedditNormalizedComment,
    *,
    post_id: UUID,
) -> CommentCreate:
    return CommentCreate(
        post_id=post_id,
        external_id=normalized.external_id,
        body=normalized.body,
        author=normalized.author,
        score=normalized.score,
        posted_at=normalized.posted_at,
        normalized_text=normalized.normalized_text,
        language=normalized.language,
        processed_at=normalized.processed_at,
        raw=normalized.raw,
    )


def _normalized_comment_to_update(normalized: RedditNormalizedComment) -> CommentUpdate:
    return CommentUpdate(
        body=normalized.body,
        score=normalized.score,
        normalized_text=normalized.normalized_text,
        language=normalized.language,
        processed_at=normalized.processed_at,
        raw=normalized.raw,
    )


class RedditIngestionService:
    """
    End-to-end Reddit ingestion for one subreddit listing.

    Transaction boundary: successful runs commit posts, comments, and job
    in a single database transaction. Failures roll back data writes and
    record a separate FAILED job row for audit.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        scraper: RedditScraper | None = None,
        transport: RedditTransport | None = None,
    ) -> None:
        self.session = session
        self.scraper = scraper or RedditScraper(transport=transport)
        self.sources = SourceRepository(session)
        self.jobs = ScrapeJobRepository(session)
        self.posts = PostRepository(session)
        self.comments = CommentRepository(session)

    async def ingest_subreddit(
        self,
        subreddit: str,
        *,
        source_name: str = REDDIT_SOURCE_NAME,
        limit: int = 25,
        sort: RedditSort = RedditSort.HOT,
        fetch_comments: bool = True,
        comments_per_post: int = 50,
    ) -> IngestionResult:
        sub = subreddit.removeprefix("r/").removeprefix("R/")
        logger.info(
            "Ingestion start r/%s limit=%s sort=%s transport=%s fetch_comments=%s",
            sub,
            limit,
            sort.value,
            self.scraper.transport_name,
            fetch_comments,
        )

        source = await self.sources.get_by_name(source_name)
        if source is None:
            raise IngestionError(f"Source '{source_name}' not found — run migrations/seed")

        job = await self.jobs.create(
            ScrapeJobCreate(
                source_id=source.id,
                subreddit=sub,
                status=ScrapeJobStatus.PENDING,
            )
        )
        await self.session.flush()
        logger.debug("ScrapeJob created id=%s status=pending", job.id)

        stats = IngestionStats()
        try:
            result = await self._run_ingestion(
                job=job,
                source_id=source.id,
                subreddit=sub,
                limit=limit,
                sort=sort,
                fetch_comments=fetch_comments,
                comments_per_post=comments_per_post,
                stats=stats,
            )
            await self.session.commit()
            logger.info(
                "Ingestion commit r/%s job=%s posts +%s ~%s comments +%s ~%s",
                sub,
                job.id,
                stats.posts_created,
                stats.posts_updated,
                stats.comments_created,
                stats.comments_updated,
            )
            return result
        except Exception as exc:
            await self.session.rollback()
            logger.exception("Ingestion failed r/%s job=%s: %s", sub, job.id, exc)
            await self._record_failed_job(
                source_id=source.id,
                subreddit=sub,
                error_message=str(exc),
                parent_job_id=job.id,
            )
            raise IngestionError(
                f"Ingestion failed for r/{sub}: {exc}",
                cause=exc,
            ) from exc

    async def _run_ingestion(
        self,
        *,
        job: ScrapeJob,
        source_id: UUID,
        subreddit: str,
        limit: int,
        sort: RedditSort,
        fetch_comments: bool,
        comments_per_post: int,
        stats: IngestionStats,
    ) -> IngestionResult:
        now = datetime.now(timezone.utc)
        await self.jobs.update(
            job.id,
            ScrapeJobUpdate(
                status=ScrapeJobStatus.RUNNING,
                started_at=now,
            ),
        )
        logger.debug("ScrapeJob id=%s status=running", job.id)

        normalized_posts = self.scraper.fetch_normalized_posts(
            subreddit, limit=limit, sort=sort
        )
        logger.debug("Fetched %s normalized posts for r/%s", len(normalized_posts), subreddit)

        for normalized in normalized_posts:
            post_row, created = await self.posts.upsert(
                _normalized_post_to_create(
                    normalized,
                    source_id=source_id,
                    scrape_job_id=job.id,
                ),
                _normalized_post_to_update(normalized),
            )
            if created:
                stats.posts_created += 1
                logger.debug("Post created external_id=%s db_id=%s", normalized.external_id, post_row.id)
            else:
                stats.posts_updated += 1
                logger.debug("Post updated external_id=%s db_id=%s", normalized.external_id, post_row.id)

            if fetch_comments:
                await self._ingest_comments_for_post(
                    normalized=normalized,
                    post_row=post_row,
                    subreddit=subreddit,
                    comments_per_post=comments_per_post,
                    stats=stats,
                )

        finished = datetime.now(timezone.utc)
        await self.jobs.update(
            job.id,
            ScrapeJobUpdate(
                status=ScrapeJobStatus.DONE,
                posts_fetched=stats.posts_created + stats.posts_updated,
                comments_fetched=stats.comments_created + stats.comments_updated,
                finished_at=finished,
            ),
        )
        logger.debug("ScrapeJob id=%s status=done", job.id)

        return IngestionResult(
            job_id=job.id,
            subreddit=subreddit,
            source_id=source_id,
            transport=self.scraper.transport_name,
            status=ScrapeJobStatus.DONE.value,
            stats=stats,
        )

    async def _ingest_comments_for_post(
        self,
        *,
        normalized: RedditNormalizedPost,
        post_row: Post,
        subreddit: str,
        comments_per_post: int,
        stats: IngestionStats,
    ) -> None:
        normalized_comments = self.scraper.fetch_normalized_comments(
            normalized.external_id,
            subreddit=subreddit,
            limit=comments_per_post,
        )
        logger.debug(
            "Fetched %s comments for post external_id=%s",
            len(normalized_comments),
            normalized.external_id,
        )

        for comment_norm in normalized_comments:
            comment_row, created = await self.comments.upsert(
                _normalized_comment_to_create(comment_norm, post_id=post_row.id),
                _normalized_comment_to_update(comment_norm),
            )
            if created:
                stats.comments_created += 1
                logger.debug(
                    "Comment created external_id=%s post_id=%s",
                    comment_norm.external_id,
                    post_row.id,
                )
            else:
                stats.comments_updated += 1
                logger.debug(
                    "Comment updated external_id=%s post_id=%s",
                    comment_norm.external_id,
                    post_row.id,
                )

    async def _record_failed_job(
        self,
        *,
        source_id: UUID,
        subreddit: str,
        error_message: str,
        parent_job_id: UUID,
    ) -> None:
        """Persist FAILED job after rollback so operators can inspect errors."""
        now = datetime.now(timezone.utc)
        failed = await self.jobs.create(
            ScrapeJobCreate(
                source_id=source_id,
                subreddit=subreddit,
                status=ScrapeJobStatus.FAILED,
            )
        )
        await self.jobs.update(
            failed.id,
            ScrapeJobUpdate(
                error_message=f"{error_message} (rolled back job {parent_job_id})",
                started_at=now,
                finished_at=now,
            ),
        )
        await self.session.commit()
        logger.debug("Recorded failed ScrapeJob id=%s for r/%s", failed.id, subreddit)


def create_ingestion_service(
    session: AsyncSession,
    *,
    transport: RedditTransport | None = None,
) -> RedditIngestionService:
    """Factory using configured Reddit transport unless overridden."""
    if transport is not None:
        return RedditIngestionService(session, transport=transport)
    return RedditIngestionService(session, transport=create_reddit_transport())
