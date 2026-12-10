"""SQLite database tables, using SQLAlchemy."""
import os
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import DDL, JSON, CheckConstraint, ForeignKey, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

# demo mode uses its own file, so demo staff never reach the real database
DB_FILE = "mindmom_demo.db" if os.getenv("MINDMOM_DEMO") == "1" else "mindmom.db"
DEFAULT_URL = f"sqlite:///{Path(__file__).parent / DB_FILE}"


def now():
    """Current time in UTC (SQLite does not store the time zone)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Mother(Base):
    __tablename__ = "mothers"
    id: Mapped[str] = mapped_column(primary_key=True)
    discharge_date: Mapped[date | None]  # set at enrolment; day 0 of the schedule
    low_start: Mapped[bool] = mapped_column(default=False)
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


class VoiceMeasure(Base):
    """Voice v2 numbers for one clip. No audio and no file path is stored."""
    __tablename__ = "voice_measures"
    id: Mapped[int] = mapped_column(primary_key=True)
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    recorded_at: Mapped[datetime] = mapped_column(default=now)  # UTC
    duration_s: Mapped[float]
    usable: Mapped[bool]
    abstain_reason: Mapped[str | None]
    features: Mapped[dict | None] = mapped_column(JSON)
    z: Mapped[dict | None] = mapped_column(JSON)
    p_voice_concern: Mapped[float | None]
    engine: Mapped[str]


class AdaptiveAnswer(Base):
    """Which check-in topic a diary entry answered, and the signal it gave."""
    __tablename__ = "adaptive_answers"
    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("diary_entries.id"))
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    topic: Mapped[str]
    signal: Mapped[str]  # positive / neutral / concerning
    created_at: Mapped[datetime] = mapped_column(default=now)


class MotherSession(Base):
    __tablename__ = "mother_sessions"
    token_hash: Mapped[str] = mapped_column(primary_key=True)
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    created_at: Mapped[datetime] = mapped_column(default=now)


class Staff(Base):
    __tablename__ = "staff"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    role: Mapped[str]  # nurse / doctor / asha / on_call_phc
    pin_hash: Mapped[str]  # bcrypt; the PIN itself is never stored
    failed_logins: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None]


class StaffSession(Base):
    __tablename__ = "staff_sessions"
    token_hash: Mapped[str] = mapped_column(primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    created_at: Mapped[datetime] = mapped_column(default=now)


class EpdsResult(Base):
    __tablename__ = "epds_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    answers: Mapped[list] = mapped_column(JSON)
    lang: Mapped[str]
    provisional: Mapped[bool]  # True = answered on an unvalidated translation
    total: Mapped[int]
    item10_points: Mapped[int]
    flag: Mapped[bool]
    level: Mapped[str]
    note: Mapped[str | None]  # for the clinician only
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
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    # an alert comes from a diary entry OR an EPDS result
    entry_id: Mapped[int | None] = mapped_column(ForeignKey("diary_entries.id"))
    epds_id: Mapped[int | None] = mapped_column(ForeignKey("epds_results.id"))
    level: Mapped[str]
    status: Mapped[str] = mapped_column(default="open")
    acknowledged_by: Mapped[str | None]
    acknowledged_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=now)
    escalated_at: Mapped[datetime | None]
    outcome: Mapped[str | None]  # helped / referred_on / declined / lost_to_followup
    dismissed_by: Mapped[str | None]
    dismiss_reason: Mapped[str | None]


class AlertNote(Base):
    __tablename__ = "alert_notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id"))
    by: Mapped[str]
    note: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=now)


class OnCallListItem(Base):
    """An in-app list for on-call staff. NOT a real SMS or phone call."""
    __tablename__ = "on_call_list"
    id: Mapped[int] = mapped_column(primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id"))
    created_at: Mapped[datetime] = mapped_column(default=now)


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
    new_engine = create_engine(url, connect_args={"check_same_thread": False})
    # without this, "INSERT OR REPLACE" could overwrite an audit_log row
    event.listen(new_engine, "connect",
                 lambda connection, _: connection.execute("PRAGMA recursive_triggers = ON"))
    return new_engine


engine = make_engine()


def create_tables(target=engine):
    Base.metadata.create_all(target)


def get_session():
    """Give each request its own database session."""
    with Session(engine) as session:
        yield session
