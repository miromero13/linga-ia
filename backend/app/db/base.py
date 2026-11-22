"""Declarative SQLAlchemy model registry."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class imported by all future domain models."""
