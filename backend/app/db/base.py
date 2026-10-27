"""
SQLAlchemy 2.x Declarative Base and Model Registration.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Root base class for all SQLAlchemy ORM models.
    """
    pass
