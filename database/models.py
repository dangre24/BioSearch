
from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from datetime import datetime, timezone

from sqlalchemy import String, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from database.connection import Base


class Publication(Base):

    __tablename__ = "publications"

    pmid: Mapped[str] = mapped_column(
        String(20),
        primary_key=True
    )

    title: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    authors: Mapped[str | None] = mapped_column(Text)

    journal: Mapped[str | None] = mapped_column(String(500))

    year: Mapped[str | None] = mapped_column(String(10))

    abstract: Mapped[str | None] = mapped_column(Text)

    doi: Mapped[str | None] = mapped_column(String(255))

    url: Mapped[str | None] = mapped_column(String(500))

    source: Mapped[str] = mapped_column(
        String(50),
        default="PubMed"
    )

    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

class SearchHistory(Base):

    __tablename__ = "search_history"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    query: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    max_results: Mapped[int] = mapped_column(Integer)

    results_count: Mapped[int] = mapped_column(Integer)

    new_publications: Mapped[int] = mapped_column(Integer)

    duplicates_skipped: Mapped[int] = mapped_column(Integer)

    source: Mapped[str] = mapped_column(
        String(50),
        default="PubMed"
    )

    searched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

class SearchPublication(Base):

    __tablename__ = "search_publications"

    search_id: Mapped[int] = mapped_column(
        ForeignKey("search_history.id"),
        primary_key=True
    )

    pmid: Mapped[str] = mapped_column(
        ForeignKey("publications.pmid"),
        primary_key=True
    )
class ResearchTopic(Base):
    """A reusable PubMed query, independent of past search results."""

    __tablename__ = "research_topics"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(100),
        unique=True
    )

    query: Mapped[str] = mapped_column(Text)

    max_results: Mapped[int] = mapped_column(
        Integer,
        default=20
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

class CollectionSchedule(Base):
    """One optional schedule for the entire local library, in UTC."""

    __tablename__ = "collection_schedule"
    id: Mapped[int] = mapped_column(primary_key=True)
    hours: Mapped[int]
    next_due: Mapped[datetime | None]
    last_check: Mapped[datetime | None]


class CollectionRun(Base):
    """Snapshot one topic attempt even if the topic is later removed."""

    __tablename__ = "collection_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    topic: Mapped[str]
    query: Mapped[str]
    mode: Mapped[str]
    started: Mapped[datetime]
    finished: Mapped[datetime | None]
    status: Mapped[str]
    search_id: Mapped[int | None]
    retrieved: Mapped[int] = mapped_column(default=0)
    added: Mapped[int] = mapped_column(default=0)
    skipped: Mapped[int] = mapped_column(default=0)
    detail: Mapped[str] = mapped_column(default="")
