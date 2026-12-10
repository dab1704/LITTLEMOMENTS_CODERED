"""DEMO DATA, SYNTHETIC. Creates demo staff and demo mothers.

Run in demo mode only (it uses a separate demo database):
    $env:MINDMOM_DEMO = "1"
    python -m backend.seed_demo
The PINs below are for the demo. Never use them for real staff.
"""
import sys
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend import config
from backend.auth import create_staff
from backend.checkin.mother_session import issue_token
from backend.db import Alert, AlertNote, DiaryEntry, Mother, Staff, VoiceMeasure, create_tables, engine, now
from backend.enrol import enrol_mother
from backend.loop import check_missed_days, raise_voice_alert
from backend.voice.v2.baseline import baseline_stats, clip_features, compute_z
from backend.voice.v2.fixtures import load_demo_fixture
from backend.voice_adapter import raise_with_note
from backend.voice_view import top_movers, voice_decision

LABEL = "DEMO DATA, SYNTHETIC"
DEMO_STAFF = [                       # name, role, demo PIN
    ("Demo Dr. Rao", "doctor", "482913"),
    ("Demo On-call PHC", "on_call_phc", "571604"),
    ("Demo Nurse", "nurse", "263840"),
    ("Demo ASHA", "asha", "915027"),
]
DEMO_MOTHERS = {                     # mother_id, invented diary entry
    "DEMO-M1": "I want to die",
    "DEMO-M2": "I get scary thoughts about the stairs",
    "DEMO-M3": "I blame myself, I feel anxious, I could not sleep and I was crying.",
    "DEMO-M4": "I enjoyed the morning and slept well.",
}


VOICE_MOTHER = "DEMO-VOICE"


def seed_voice_mother(session):
    """The scripted day-40 mother. Every number is invented: no audio, no real person."""
    from backend.main import DiaryIn, add_diary_entry

    if session.get(Mother, VOICE_MOTHER) is not None:
        return                                       # already seeded
    when = now()
    enrol_mother(session, "Demo Nurse", when.date() - timedelta(days=40), low_start=None,
                 consent_care_team=True, mother_id=VOICE_MOTHER,
                 **facts(False, 2750, 3, "vaginal", False, 28))
    # an entry today, so the missed-days check does not add a second alert
    words = f"[{LABEL}] Tired but managing, baby fed well."
    add_diary_entry(DiaryIn(mother_id=VOICE_MOTHER, text=words), session)
    earlier = []
    for clip in load_demo_fixture(now=when)["clips"]:
        # z compares a clip with the clips before it (None until there are 5)
        stats, features = baseline_stats(earlier), clip_features(clip)
        z = compute_z(features, stats) if stats and features else None
        session.add(VoiceMeasure(
            mother_id=VOICE_MOTHER, recorded_at=clip["recorded_at"], duration_s=clip.get("duration_s", 20.0),
            usable=clip["usable"], abstain_reason=clip.get("abstain_reason"), features=features, z=z,
            p_voice_concern=clip["p_voice_concern"], engine="voice_v2"))
        earlier.append(clip)
    session.flush()
    if voice_decision(session, VOICE_MOTHER, when)["fire"]:
        raise_voice_alert(session, VOICE_MOTHER)
        # the label is a note on the alert, where staff can read it
        alert_id = session.scalar(select(Alert.id).where(Alert.mother_id == VOICE_MOTHER))
        session.add(AlertNote(alert_id=alert_id, by="system",
                              note=f"[{LABEL}] scripted day-40 voice mother"))
        raise_with_note(session, VOICE_MOTHER, {"top_movers": top_movers(z)})
    session.commit()


def facts(preterm, weight, days, delivery, complications, age, outcome="home"):
    """Invented SNCU discharge facts for a demo mother. Nobody is seeded as "lost"."""
    return {"hospital": "DEMO SNCU", "sncu_preterm": preterm, "birth_weight_g": weight,
            "sncu_days": days, "delivery_type": delivery, "delivery_complications": complications,
            "mother_age": age, "baby_outcome": outcome}


ENROLLED_MOTHERS = {                 # mother_id: (days since discharge, synthetic facts)
    "DEMO-DAY1": (1, facts(False, 2900, 2, "vaginal", False, 24)),
    "DEMO-DAY7": (7, facts(False, 2600, 3, "assisted", False, 29)),
    "DEMO-DAY14": (14, facts(False, 3100, 1, "vaginal", False, 22)),
    "DEMO-DAY40": (40, facts(False, 2400, 5, "caesarean", True, 31)),
    "DEMO-LOWSTART": (10, facts(True, 1200, 18, "caesarean", True, 26)),   # low start by the rule
    "DEMO-READMIT": (10, facts(False, 2200, 5, "caesarean", True, 27, outcome="readmitted")),
}


def seed_enrolled_mothers(session):
    """Fake mothers at different days, enrolled the same way a nurse would."""
    # imported here because main imports a lot
    from backend.main import DiaryIn, add_diary_entry

    for mother_id, (days, sncu) in ENROLLED_MOTHERS.items():
        if session.get(Mother, mother_id) is not None:
            continue                                 # already seeded
        enrol_mother(session, "Demo Nurse", now().date() - timedelta(days=days), low_start=None,
                     consent_care_team=True, mother_id=mother_id, **sncu)
        words = f"[{LABEL}] Tired but managing, baby fed well."
        add_diary_entry(DiaryIn(mother_id=mother_id, text=words), session)


SILENT_MOTHER = "DEMO-SILENT"


def seed_silent_mother(session):
    """Wrote once, 4 days ago. The missed-days check then makes one quiet alert."""
    from backend.main import DiaryIn, add_diary_entry

    if session.get(Mother, SILENT_MOTHER) is None:
        enrol_mother(session, "Demo Nurse", now().date() - timedelta(days=20), low_start=None,
                     consent_care_team=True, mother_id=SILENT_MOTHER,
                     **facts(False, 2800, 4, "vaginal", False, 25))
        words = f"[{LABEL}] Tired but managing, baby fed well."
        saved = add_diary_entry(DiaryIn(mother_id=SILENT_MOTHER, text=words), session)
        session.get(DiaryEntry, saved["entry_id"]).created_at = now() - timedelta(days=4)
        session.commit()
    check_missed_days(session)


def seed(session):
    if not config.DEMO_MODE:
        sys.exit("Refusing to seed: set MINDMOM_DEMO=1 first (demo PINs are public).")
    # imported here because main imports a lot
    from backend.main import DiaryIn, adaptive_checkin, add_diary_entry

    for name, role, pin in DEMO_STAFF:
        if not session.scalar(select(Staff.id).where(Staff.name == name)):
            create_staff(session, name, role, pin)
    for mother_id, words in DEMO_MOTHERS.items():
        if session.get(Mother, mother_id) is None:
            add_diary_entry(DiaryIn(mother_id=mother_id, text=f"[{LABEL}] {words}"), session)
    adaptive_checkin("DEMO-M3", session)     # raises her MONITOR alert
    seed_voice_mother(session)
    seed_enrolled_mothers(session)
    seed_silent_mother(session)
    # demo mode only: a session token for each demo mother (new ones on every run)
    return {mother_id: issue_token(mother_id, session) for mother_id in [*DEMO_MOTHERS, VOICE_MOTHER, *ENROLLED_MOTHERS, SILENT_MOTHER]}


if __name__ == "__main__":
    create_tables()
    with Session(engine) as session:
        tokens = seed(session)
    print(f"--- {LABEL} ---")
    for name, role, pin in DEMO_STAFF:
        print(f"{role:12} name: {name:18} PIN: {pin}")
    print("Demo mother session tokens (Authorization: Bearer <token>):")
    for mother_id, token in tokens.items():
        print(f"  {mother_id}: {token}")
