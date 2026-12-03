from sqlalchemy import Column, DateTime, func


class TimestampMixin:
    """Adds created_at / updated_at columns, both set by the database."""
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())
