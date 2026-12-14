
import uuid

from datetime import datetime, timezone

from sqlalchemy import (
    String,
    DateTime,
    Float,
    ForeignKey
)

from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class RoutingLog(Base):
    __tablename__ = "routing_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id"),
        nullable=False
    )

    target_agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agents.id"),
        nullable=False
    )

    vector_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0
    )

    rerank_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="NOTIFIED"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
