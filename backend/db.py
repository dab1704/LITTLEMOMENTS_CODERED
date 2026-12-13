"""SQLite database tables, using SQLAlchemy."""
import os
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import DDL, JSON, CheckConstraint, ForeignKey, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

# demo mode uses its own file, so demo staff never reach the real database
DB_FILE = "mindmom_demo.db" if os.getenv("MINDMOM_DEMO") == "1" else "mindmom.db"
DEFAULT_URL = f"sqlite:///{Path(__file__).parent / DB_FILE}"


COMMUNITY = "community"     # Mother.cohort for mothers who signed up by themselves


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
    consent_care_team: Mapped[bool] = mapped_column(default=False)
    consent_keep_recordings: Mapped[bool] = mapped_column(default=False)  # recorded only, not used yet
    consent_training_use: Mapped[bool] = mapped_column(default=False)     # recorded only, not used yet
    consented_at: Mapped[datetime | None]
    enrolled_by: Mapped[str | None]  # staff name
    # SNCU discharge facts, all optional
    hospital: Mapped[str | None]
    sncu_preterm: Mapped[bool | None]
    birth_weight_g: Mapped[int | None]
    sncu_days: Mapped[int | None]
    delivery_type: Mapped[str | None]  # vaginal / caesarean / assisted
    delivery_complications: Mapped[bool | None]
    mother_age: Mapped[int | None]
    baby_outcome: Mapped[str | None]  # home / readmitted / lost
    bereavement: Mapped[bool] = mapped_column(default=False)  # set when the baby is recorded as lost
    cohort: Mapped[str | None]  # "community" = signed up by herself; empty = the SNCU / nurse route
    # optional answers from the welcome screens. Context only: nothing reads them for safety.
    home_help: Mapped[str | None]
    sleep_last_night: Mapped[str | None]
    # "getting to know you" answers: a band, never an exact age. Context only, never read for safety.
    age_band: Mapped[str | None]
    first_baby: Mapped[str | None]      # yes / no
    baby_location: Mapped[str | None]   # home / hospital / sncu
    # her FIRST name, only if she switched "Show my first name on my record" on. Never used by any safety code.
    first_name: Mapped[str | None]


class DiaryEntry(Base):
    __tablename__ = "diary_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    text: Mapped[str]
    level: Mapped[str]
    matched: Mapped[list] = mapped_column(JSON)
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
    # "talk" = the Talk screen, "baby" = a copy of a "Talking to baby" message. Empty counts as "talk".
    source: Mapped[str | None] = mapped_column(default="talk")


class TalkListen(Base):
    """What the Talk screen's speech step left behind: allowed metadata only.

    NO transcript is ever stored here (the STORE_TRANSCRIPT switch is deliberately not used), and no audio.
    """
    __tablename__ = "talk_listens"
    id: Mapped[int] = mapped_column(primary_key=True)
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    created_at: Mapped[datetime] = mapped_column(default=now)
    source: Mapped[str]                      # always "talk"
    heard: Mapped[bool]                      # did speech recognition give usable text
    intent: Mapped[str | None]               # topic label (tired, worried...), only after the safety gate
    gate_level: Mapped[str | None]           # the safety gate's level for her words


class LinkCode(Base):
    """A one-time code that links her phone. Only the hash is stored."""
    __tablename__ = "link_codes"
    code_hash: Mapped[str] = mapped_column(primary_key=True)
    mother_id: Mapped[str] = mapped_column(ForeignKey("mothers.id"))
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]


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
    kind: Mapped[str | None]  # "voice" / "missed_days" / "bereavement"; empty for diary and EPDS
    stale: Mapped[bool] = mapped_column(default=False)  # a hint to review; it never closes anything
    stale_at: Mapped[datetime | None]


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


# columns added after the first databases were made (create_all never adds columns)
NEW_COLUMNS = {"mothers": {
    "consent_care_team": "BOOLEAN NOT NULL DEFAULT 0",
    "consent_keep_recordings": "BOOLEAN NOT NULL DEFAULT 0",
    "consent_training_use": "BOOLEAN NOT NULL DEFAULT 0",
    "consented_at": "DATETIME",
    "enrolled_by": "VARCHAR",
    "hospital": "VARCHAR",
    "sncu_preterm": "BOOLEAN",
    "birth_weight_g": "INTEGER",
    "sncu_days": "INTEGER",
    "delivery_type": "VARCHAR",
    "delivery_complications": "BOOLEAN",
    "mother_age": "INTEGER",
    "baby_outcome": "VARCHAR",
    "bereavement": "BOOLEAN NOT NULL DEFAULT 0",
    "cohort": "VARCHAR",
    "home_help": "VARCHAR",
    "sleep_last_night": "VARCHAR",
    "age_band": "VARCHAR",
    "first_baby": "VARCHAR",
    "baby_location": "VARCHAR",
    "first_name": "VARCHAR",
}, "alerts": {
    "kind": "VARCHAR",
    "stale": "BOOLEAN NOT NULL DEFAULT 0",
    "stale_at": "DATETIME",
}, "voice_measures": {
    "source": "VARCHAR DEFAULT 'talk'",
}}


def ensure_columns(target):
    """Add any missing column to old tables. Safe to run again."""
    with target.begin() as connection:
        for table, columns in NEW_COLUMNS.items():
            have = {row[1] for row in connection.exec_driver_sql(f"PRAGMA table_info({table})")}
            for name, kind in columns.items():
                if name not in have:
                    connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")


def create_tables(target=engine):
    Base.metadata.create_all(target)
    ensure_columns(target)


def get_session():
    """Give each request its own database session."""
    with Session(engine) as session:
        yield session
