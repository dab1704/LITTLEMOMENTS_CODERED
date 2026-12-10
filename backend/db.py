"""SQLite database tables, using SQLAlchemy."""
import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import DDL, JSON, CheckConstraint, ForeignKey, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

DEFAULT_URL = f"sqlite:///{Path(__file__).parent / 'mindmom.db'}"


def now():
    """Current time in UTC (SQLite does not store the time zone)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Mother(Base):
    __tablename__ = "mothers"
    id: Mapped[str] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=now)


class DiaryEntry(Base):
    __tablename__ = "diary_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    text: Mapped[str]
    level: Mapped[str]
    matched: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=now)


class VoiceClip(Base):
    """Only NUMBERS about a voice clip. The audio itself is never stored."""
    __tablename__ = "voice_clips"
    id: Mapped[int] = mapped_column(primary_key=True)
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    duration_s: Mapped[float]
    voiced_fraction: Mapped[float]
    pitch_spread_semitones: Mapped[float | None]
    ok: Mapped[bool]
    comparison: Mapped[str | None]  # building_baseline / normal / low
    created_at: Mapped[datetime] = mapped_column(default=now)


class Alert(Base):
    __tablename__ = "alerts"
    # the database itself refuses to close an alert without a name
    __table_args__ = (
        CheckConstraint(
            "status = 'open' OR length(trim(coalesce(acknowledged_by, ''))) > 0",
            name="closed_alert_needs_a_name",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("diary_entries.id"))
    level: Mapped[str]
    status: Mapped[str] = mapped_column(default="open")
    acknowledged_by: Mapped[str | None]
    acknowledged_at: Mapped[datetime | None]


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    who: Mapped[str]
    what: Mapped[str]
    when: Mapped[datetime] = mapped_column(default=now)


# audit_log is append-only: SQLite blocks any change or removal of its rows
for action in ("UPDATE", "DELETE"):
    event.listen(
        AuditLog.__table__,
        "after_create",
        DDL(
            f"CREATE TRIGGER audit_log_no_{action.lower()} BEFORE {action} ON audit_log "
            "BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END"
        ),
    )


def make_engine(url=None):
    url = url or os.getenv("MINDMOM_DB", DEFAULT_URL)
    return create_engine(url, connect_args={"check_same_thread": False})


engine = make_engine()


def create_tables(target=engine):
    Base.metadata.create_all(target)


def get_session():
    """Give each request its own database session."""
    with Session(engine) as session:
        yield session
