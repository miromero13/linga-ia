"""Declarative SQLAlchemy model registry."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class imported by all future domain models."""


# Import model modules so Alembic can discover every mapped table.
from ..shared import models as shared_models  # noqa: E402,F401
from ..modules.auth import models as auth_models  # noqa: E402,F401
