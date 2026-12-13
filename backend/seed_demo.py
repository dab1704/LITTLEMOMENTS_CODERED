"""DEMO DATA, SYNTHETIC. Creates demo staff and demo mothers.

Run in demo mode only (it uses a separate demo database):
    $env:MINDMOM_DEMO = "1"
    python -m backend.seed_demo
The PINs below are for the demo. Never use them for real staff.
"""
import json
import random
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend import config
from backend.auth import create_staff
from backend.checkin.mother_session import issue_token
from backend.db import (Alert, AlertNote, DiaryEntry, EpdsResult, Mother, Staff, TalkListen, VoiceMeasure, create_tables, engine,
                        now)
from backend.enrol import enrol_mother
from backend.loop import check_missed_days, raise_voice_alert
from backend.voice.v2.baseline import (FEATURES, baseline_stats, clip_features, compute_z, concern_p, concern_raw,
                                       signed_z)
from backend.voice.v2.fixtures import load_demo_fixture
from backend.voice_adapter import raise_with_note
from backend.voice_view import SOURCES, top_movers, voice_decision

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


# --- DEMO-ARC: one mother whose 40 days show the whole story ---

ARC_MOTHER = "DEMO-ARC"
ARC_DAYS = 40
ARC_SEED = 40                    # fixed, so every run makes the same numbers
DRIFT_FROM, DRIFT_TO = 15, 40    # both voice streams are steady until day 14, then drift down to day 40
# (pitch spread, pause share, speech rate, energy dB) for each stream: her own usual values
ARC_BASE = {"talk": (8.8, 0.22, 5.1, -31.0), "baby": (10.4, 0.17, 4.6, -29.0)}
# how far each feature has moved by day 40: pitch -%, pauses +%, rate -%, energy dB. Both show it clearly.
ARC_DRIFT = {"talk": (0.42, 0.90, 0.28, 6.5), "baby": (0.45, 0.95, 0.30, 7.0)}
# Talk: one clip a day from day 1 to day 40, with a few days missing (so she looks like a real person).
# Baby diary: every second day.
ARC_DAYS_OF = {"talk": [d for d in range(1, 41) if d not in (7, 12, 19, 26, 31, 36)], "baby": range(2, 41, 2)}
ARC_TOO_SHORT = {"baby": (12, 26)}                                   # clips under 15 s: abstained
ARC_EPDS = {7: 4, 14: 7, 28: 10, 40: 12}      # day: total score wanted. Never above 12, item 10 always 0.

ARC_EARLY = ["Home from hospital. Baby slept well and I had a long cup of tea.",
             "A visitor brought food. Feeling happy and a little sore.",
             "Baby fed well today. I took a short walk in the garden.",
             "Tired but good. My mother helped with the washing.",
             "We watched the rain together, baby and me. A calm afternoon.",
             "Sore, but each day is a little easier. Enjoyed the morning sun."]
ARC_MIDDLE = ["Baby was unsettled in the night, so I am tired today.",
              "Managed the shopping with the pram. Slept in short bits.",
              "A quiet day. I rested when baby rested.",
              "Feeling a bit slow today but baby fed well.",
              "Tired again. Made rice and dal, nothing fancy.",
              "Less energy than last week. Baby smiled at me though."]
ARC_LATE = ["Very tired today and a little flat. Baby fed and slept okay.",
            "Did not feel like talking much today. Stayed in with baby.",
            "Everything feels like a lot of effort. Slept badly again.",
            "A grey sort of day. I got the baby fed and changed.",
            "Tired in a heavy way. Skipped my walk today.",
            "Not much to say today. Quiet day, baby was fine.",
            "Feeling low on energy and not very hungry today.",
            "Found it hard to get going this morning. Baby was calm."]


def arc_moment(when, day):
    """A time on postpartum day `day` (day 40 is today). Never in the future."""
    if day >= ARC_DAYS:
        return when - timedelta(minutes=5)
    return datetime.combine(when.date() - timedelta(days=ARC_DAYS - day), time(10, 0)) + timedelta(minutes=(day * 37) % 480)


def arc_features(rng, source, day):
    """Her four numbers on one day: steady, then drifting from day 20 (a fraction f of the full drift)."""
    pitch, pause, rate, energy = ARC_BASE[source]
    f = min(1.0, max(0.0, (day - DRIFT_FROM) / (DRIFT_TO - DRIFT_FROM)))
    d_pitch, d_pause, d_rate, d_energy = ARC_DRIFT[source]
    jitter = lambda: 1 + rng.uniform(-0.04, 0.04)
    return {"pitch_spread_st": round(pitch * (1 - d_pitch * f) * jitter(), 2),
            "pause_share": round(pause * (1 + d_pause * f) * jitter(), 3),
            "speech_rate": round(rate * (1 - d_rate * f) * jitter(), 2),
            "energy_db": round(energy - d_energy * f + rng.uniform(-0.8, 0.8), 1)}


def arc_answers(total):
    """EPDS answers that add up to `total` points, with item 10 (self-harm) at 0 points.

    The real scorer decides the level; this only picks the answers. Directions come from the form.
    """
    from backend.checkin.epds import load_items, score

    points = [0] * 10
    for i in range(total):
        points[i % 9] += 1                            # spread over items 1 to 9, never item 10
    answers = [p if item["direction"] == "forward" else 3 - p for p, item in zip(points, load_items(), strict=True)]
    assert score(answers)["total"] == total and score(answers)["item10_points"] == 0
    return answers


def seed_arc_mother(session):
    """DEMO-ARC: 40 days of fake voice numbers, diary entries and EPDS check-ins. No audio, no real person.

    Entries and EPDS go through the REAL safety gate and scorer; the voice monitor decides by itself
    whether to fire. Run twice, it changes nothing the second time.
    """
    from backend.main import DiaryIn, EpdsIn, add_diary_entry, submit_epds

    if session.get(Mother, ARC_MOTHER) is not None:
        return                                       # already seeded
    when = now()
    rng = random.Random(ARC_SEED)
    # a mother enrolled by a nurse WITH care-team consent. (A self-signed "community" mother gets no
    # alerts and staff cannot see her, so she could not show the story.)
    enrol_mother(session, "Demo Nurse", when.date() - timedelta(days=ARC_DAYS), low_start=None,
                 consent_care_team=True, mother_id=ARC_MOTHER, **facts(False, 3000, 2, "vaginal", False, 27))

    # voice numbers, one stream at a time: each clip is compared only with earlier clips of its own stream
    for source in SOURCES:
        earlier = []
        for day in ARC_DAYS_OF[source]:
            recorded = arc_moment(when, day)
            if day in ARC_TOO_SHORT.get(source, ()):
                session.add(VoiceMeasure(mother_id=ARC_MOTHER, recorded_at=recorded, duration_s=9.0, usable=False,
                                         abstain_reason="duration_under_15s", engine="voice_v2", source=source))
                continue
            clip = {"usable": True, "features": arc_features(rng, source, day)}
            stats = baseline_stats(earlier)            # None until she has 5 clips
            z = compute_z(clip["features"], stats) if stats else None
            p = round(concern_p(concern_raw(signed_z(z))), 3) if z else None
            session.add(VoiceMeasure(mother_id=ARC_MOTHER, recorded_at=recorded, duration_s=22.0, usable=True,
                                     features=clip["features"], z=z, p_voice_concern=p, engine="voice_v2", source=source))
            earlier.append({**clip, "p_voice_concern": p})
    session.flush()

    # about 30 diary entries (never one on day 40: the arc ends with the check-in), and the EPDS days
    days = sorted(rng.sample(range(1, 38), 28) + [38, 39])
    for day in sorted({*days, *ARC_EPDS}):
        moment = arc_moment(when, day)
        if day in days:
            group = ARC_EARLY if day < 14 else ARC_MIDDLE if day < 26 else ARC_LATE
            saved = add_diary_entry(DiaryIn(mother_id=ARC_MOTHER, text=f"[{LABEL}] {rng.choice(group)}"), session)
            session.get(DiaryEntry, saved["entry_id"]).created_at = moment
            assert saved["level"] != "EMERGENCY"
        if day in ARC_EPDS:
            result = submit_epds(EpdsIn(lang="en", answers=arc_answers(ARC_EPDS[day])), ARC_MOTHER, session)
            assert result["level"] != "EMERGENCY"
            session.get(EpdsResult, result["epds_id"]).created_at = moment
            for alert in session.scalars(select(Alert).where(Alert.epds_id == result["epds_id"])):
                alert.created_at = moment
    session.flush()

    # let the REAL monitor decide, stream by stream
    firing = [name for name in SOURCES if voice_decision(session, ARC_MOTHER, when, name)["fire"]]
    if firing:
        raise_voice_alert(session, ARC_MOTHER)
        alert_id = session.scalar(select(Alert.id).where(Alert.mother_id == ARC_MOTHER, Alert.kind == "voice"))
        if alert_id is not None:
            session.add(AlertNote(alert_id=alert_id, by="system", note=f"[{LABEL}] scripted 40-day arc"))
            last_z = session.scalars(select(VoiceMeasure.z).where(
                VoiceMeasure.mother_id == ARC_MOTHER, VoiceMeasure.z.is_not(None))
                .order_by(VoiceMeasure.recorded_at.desc())).first()
            raise_with_note(session, ARC_MOTHER, {"top_movers": top_movers(last_z)}, firing)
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


# fake, gentle "getting to know you" answers (age band, first baby, baby location, help at home)
CONTEXT_ANSWERS = {
    ARC_MOTHER: ("25_29", "no", "home", "partner"),
    VOICE_MOTHER: ("30_34", "yes", "sncu", "family"),      # baby in special care
    "DEMO-M3": ("18_24", "yes", "home", "friends"),
}


def seed_context_answers(session):
    """Fill the answers once. Only empty rows are touched, so running it twice changes nothing,
    and no alert, score or outcome is involved."""
    for mother_id, values in CONTEXT_ANSWERS.items():
        mother = session.get(Mother, mother_id)
        if mother is not None and mother.age_band is None and mother.first_baby is None \
                and mother.baby_location is None and mother.home_help is None:
            mother.age_band, mother.first_baby, mother.baby_location, mother.home_help = values
    session.commit()


# DEMO-REAL ("Day 40 story"): she gave birth 40 days ago. This seeds her diary and weekly check-ins only.
# Her voice NUMBERS come from data/demo_real_voice.json (made by tools/export_demo_voice.py; no audio).
# Without that file no voice is seeded, and tools/post_demo_clips.py can post the clips after seeding.
REAL_MOTHER = "DEMO-REAL"
REAL_VOICE_FILE = Path(__file__).parent / "data" / "demo_real_voice.json"
REAL_VOICE_NOTES = {4: 34, 8: 52, 12: 27, 15: 41, 19: 23, 23: 58, 27: 36, 31: 47, 35: 29, 38: 42}  # day -> seconds
REAL_VOICE_NOTE = "Voice note ({seconds} s)"            # a marker only: no audio, no transcript
REAL_EPDS = {7: 3, 14: 4, 21: 4, 28: 5, 35: 4}            # weekly check-ins: day -> total (all mild)
# short, mild, fake first-person notes: cheerful or neutral, nothing about harm or hopelessness
REAL_NOTES = [   # one per day, day 1 first. Short, mild, fake, plain English.
    "We are home. The house feels quiet and warm, and baby slept in her cot.",
    "Baby fed well all morning. My mother made soft rice for lunch.",
    "A tiring night, but baby settled by dawn. I had a long, slow breakfast.",
    "The midwife visited and said baby is gaining weight nicely.",
    "Sat by the window with a cup of tea while baby napped on me.",
    "My sister phoned and we talked for a long time. It was good to hear her voice.",
    "Baby looked at my face for a long while today. I could have stayed there all day.",
    "Slept in two long stretches last night. Feeling a bit more like myself.",
    "Visitors came after lunch, and they brought sweets. Baby was passed around happily.",
    "A calm, ordinary day. Washed the little clothes and hung them in the sun.",
    "Went outside for ten minutes and felt the fresh air on my face.",
    "Baby had a fussy evening, but my husband walked her around the room until she slept.",
    "Made dal for dinner for the first time since the birth. It tasted good.",
    "A quiet morning. I tidied the shelf where we keep baby things.",
    "The check-up went well. The nurse said everything looks normal for baby and for me.",
    "My mother-in-law came to help and we had a pleasant chat over tea.",
    "I fed baby, then rested when she rested. A gentle, slow day.",
    "Baby gave me her first real smile this morning. I laughed out loud.",
    "Not a lot happened today, which was nice. A walk, a nap, and baby fed on time.",
    "Slept better last night. I woke up feeling steady.",
    "We sat in the garden for a while. Baby watched the leaves move.",
    "My husband cooked dinner and I did nothing but hold the baby. Lovely.",
    "A busy morning with visitors, then a very quiet evening to make up for it.",
    "Baby is feeding well and her cheeks are getting round. I feel proud.",
    "Went to the market with my mother-in-law. It was good to be out among people.",
    "Played some old songs while baby napped. Hummed along without noticing.",
    "A normal day: feed, tea, nap, repeat. I do not mind it at all.",
    "Baby was fussy around noon but settled by evening. I stayed calm and she felt it.",
    "I am feeling okay today. Looking forward to the weekend with the family.",
    "We played on the mat and baby laughed at her own feet.",
    "Tired but content tonight. Baby sleeps longer stretches now.",
    "A neighbour dropped in with fruit. We talked about names for the naming ceremony.",
    "Baby held my finger today for quite a while. Small things feel big.",
    "Cooked a simple lunch and ate it sitting down, which felt like a win.",
    "A slow, cloudy day. Read a few pages of a book while baby slept.",
    "Baby rolled onto her side today. We both looked surprised.",
    "My friend visited and brought a little hat for baby. It looks very sweet on her.",
    "A good walk this morning, a bit longer than usual. My legs felt strong.",
    "Baby cooed back at me today when I talked to her. I could listen to it forever.",
    "Day forty. We are doing fine, and the house feels like ours now.",
]


def seed_real_voice(session, when):
    """Her 40 days of voice numbers from the saved file, dated back from today. No file: nothing happens.

    The monitor decides by itself whether to fire, exactly as it did when the clips were posted.
    """
    if not REAL_VOICE_FILE.exists():
        return
    earlier, z = [], None
    for row in sorted(json.loads(REAL_VOICE_FILE.read_text(encoding="utf-8")), key=lambda r: -r["days_ago"]):
        features = {name: row[name] for name in FEATURES}
        stats = baseline_stats(earlier)                # None until she has 5 clips
        z = compute_z(features, stats) if stats else None
        session.add(VoiceMeasure(
            mother_id=REAL_MOTHER, recorded_at=arc_moment(when, ARC_DAYS - row["days_ago"]),
            duration_s=22.0, usable=True, features=features, z=z,      # the real length is not saved in the file
            p_voice_concern=row["p_voice_concern"], engine="voice_v2", source="talk"))
        earlier.append({"usable": True, "features": features, "p_voice_concern": row["p_voice_concern"]})
    session.flush()
    if voice_decision(session, REAL_MOTHER, when, "talk")["fire"]:
        raise_voice_alert(session, REAL_MOTHER)
        alert_id = session.scalar(select(Alert.id).where(Alert.mother_id == REAL_MOTHER, Alert.kind == "voice"))
        session.add(AlertNote(alert_id=alert_id, by="system", note=f"[{LABEL}] saved 40-day voice numbers"))
        raise_with_note(session, REAL_MOTHER, {"top_movers": top_movers(z)})


def seed_real_mother(session):
    """Enrol DEMO-REAL on day 0 = 40 days ago, with care-team consent, so staff can see her.

    A diary note every one of the 40 days, plus 10 voice-note markers, all through the real safety gate, and five weekly
    check-ins (days 7, 14, 21, 28, 35) through the real scorer. All fake, all mild. Then her saved voice numbers,
    if the file is there. Run twice: nothing changes.
    """
    from backend.main import DiaryIn, EpdsIn, add_diary_entry, submit_epds

    if session.get(Mother, REAL_MOTHER) is not None:
        return
    when = now()
    enrol_mother(session, "Demo Nurse", when.date() - timedelta(days=ARC_DAYS), low_start=None,
                 consent_care_team=True, mother_id=REAL_MOTHER, **facts(False, 2900, 2, "vaginal", False, 27))
    for day in range(1, ARC_DAYS + 1):
        moment = arc_moment(when, day)
        saved = add_diary_entry(DiaryIn(mother_id=REAL_MOTHER, text=REAL_NOTES[day - 1]), session)
        assert saved["level"] == "ROUTINE"                # the real gate must see nothing worrying
        session.get(DiaryEntry, saved["entry_id"]).created_at = moment
        if day in REAL_VOICE_NOTES:                       # a marker entry a little earlier the same day
            marker = add_diary_entry(DiaryIn(mother_id=REAL_MOTHER, text=REAL_VOICE_NOTE.format(
                seconds=REAL_VOICE_NOTES[day])), session)
            session.get(DiaryEntry, marker["entry_id"]).created_at = moment - timedelta(minutes=20)
        if day in REAL_EPDS:
            result = submit_epds(EpdsIn(lang="en", answers=arc_answers(REAL_EPDS[day])), REAL_MOTHER, session)
            assert result["level"] == "ROUTINE"
            session.get(EpdsResult, result["epds_id"]).created_at = moment
    seed_real_voice(session, when)
    session.commit()


# invented first names (no real people) for the demo mothers, with "show my first name" switched on
DEMO_FIRST_NAMES = {
    "DEMO-M1": "Rani", "DEMO-M2": "Tara", "DEMO-M3": "Nila", "DEMO-M4": "Sahana",
    "DEMO-VOICE": "Veda", "DEMO-DAY1": "Kiran", "DEMO-DAY7": "Mitra", "DEMO-DAY14": "Lata",
    "DEMO-DAY40": "Gowri", "DEMO-LOWSTART": "Isha", "DEMO-READMIT": "Padma", "DEMO-SILENT": "Uma",
    "DEMO-ARC": "Ananya", "DEMO-REAL": "Meera",
}


def seed_first_names(session):
    """Give each demo mother her invented first name. A name she already chose is never overwritten."""
    for mother_id, first_name in DEMO_FIRST_NAMES.items():
        mother = session.get(Mother, mother_id)
        if mother is not None and mother.first_name is None:
            mother.first_name = first_name
    session.commit()


# DEMO-REAL's Talk topics: (days ago, hour, topic label, heard). More worried, tired and alone toward the end.
REAL_TALKS = [(13, 9, "positive", True), (12, 10, "neutral", True), (11, 9, "tired", True), (10, 11, "positive", True),
              (9, 10, None, False), (8, 9, "baby_feeding", True), (7, 10, "tired", True), (5, 9, "worried", True),
              (4, 11, "tired", True), (3, 10, "alone", True), (2, 9, "worried", True), (1, 10, "worried", True),
              (0, 8, "alone", True)]


def seed_real_talks(session):
    """About a dozen Talk rows for DEMO-REAL: a topic label only, never any words. Run twice: nothing changes."""
    if session.get(Mother, REAL_MOTHER) is None or session.scalar(
            select(TalkListen.id).where(TalkListen.mother_id == REAL_MOTHER).limit(1)):
        return
    when = now()
    for days_ago, hour, topic, heard in REAL_TALKS:
        moment = datetime.combine(when.date() - timedelta(days=days_ago), time(hour, 0))
        session.add(TalkListen(mother_id=REAL_MOTHER, created_at=min(moment, when - timedelta(minutes=1)),
                               source="talk", heard=heard, intent=topic, gate_level="ROUTINE" if heard else None))
    session.commit()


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
    seed_arc_mother(session)
    seed_real_mother(session)
    seed_real_talks(session)
    seed_context_answers(session)
    seed_first_names(session)
    # demo mode only: a session token for each demo mother (new ones on every run)
    return {mother_id: issue_token(mother_id, session) for mother_id in [*DEMO_MOTHERS, VOICE_MOTHER, *ENROLLED_MOTHERS, SILENT_MOTHER, ARC_MOTHER, REAL_MOTHER]}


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
