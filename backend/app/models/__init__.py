"""
ORM models package.

Domain models (Post, PainPoint, etc.) are added in M2.
Alembic imports this package so new models register on Base.metadata.
"""

from app.db.base import Base

__all__ = ["Base"]
