"""
ORM models — import all models so Alembic sees Base.metadata.
"""

from app.db.base import Base
from app.models.comment import Comment
from app.models.opportunity import Opportunity
from app.models.pain_point import PainPoint, EMBEDDING_DIMENSION
from app.models.post import Post
from app.models.scrape_job import ScrapeJob, ScrapeJobStatus
from app.models.source import Source

__all__ = [
    "Base",
    "Source",
    "ScrapeJob",
    "ScrapeJobStatus",
    "Post",
    "Comment",
    "PainPoint",
    "Opportunity",
    "EMBEDDING_DIMENSION",
]
