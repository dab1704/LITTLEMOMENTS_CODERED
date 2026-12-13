"""GET /staff/mothers/{mother_id}/context: what she chose to share while getting to know the app.

Read only, plain text, no audio, no paths, no scores. Nothing here is read by the safety gate, EPDS
scoring, alert levels, the voice monitor or the queue order. It does not change her screening result.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.auth import current_staff
from backend.db import COMMUNITY, Mother, get_session, now as utc_now
from backend.loop import sncu_context
from backend.postpartum import days_postpartum
from backend.talk_topics import talk_topics
from backend.voice_trend import may_see

router = APIRouter()

# stored value -> the words staff read. A blank or "Prefer not to say" is simply never stored.
FIELDS = [
    ("age_band", "Age", {"under_18": "under 18", "18_24": "18 to 24", "25_29": "25 to 29",
                         "30_34": "30 to 34", "35_plus": "35 or older"}),
    ("first_baby", "First baby", {"yes": "yes", "no": "no"}),
    ("baby_location", "Baby", {"home": "at home", "hospital": "still in hospital",
                               "sncu": "in special care (SNCU)"}),
    ("home_help", "Help at home", {"partner": "her partner", "family": "her family",
                                   "friends": "friends or neighbours", "alone": "mostly on her own"}),
]


@router.get("/staff/mothers/{mother_id}/context", dependencies=[Depends(current_staff)])
def mother_context(mother_id: str, session: Session = Depends(get_session)):
    mother = session.get(Mother, mother_id)
    if not may_see(mother):
        raise HTTPException(404, "Mother not found")      # same answer as voice-trend
    shared = []
    for column, label, words in FIELDS:
        value = getattr(mother, column)
        if value in words:                                 # unknown or empty values are left out
            shared.append({"field": column, "label": label, "value": value, "text": f"{label}: {words[value]}",
                           "self_reported": True})
    return {
        **({"first_name": mother.first_name} if mother.first_name else {}),     # only if she chose to show it
        "mother_id": mother_id,
        "self_joined": mother.cohort == COMMUNITY,      # not linked to a care team
        "talk_topics": talk_topics(session, mother_id),      # counts only, for staff
        "shared_by_her": shared,
        # from her discharge date on the enrolment record, so NOT something she typed in
        "days_since_delivery": days_postpartum(mother, utc_now().date()),
        # entered by staff at enrolment, kept apart and never mixed with her own answers
        "entered_by_staff": sncu_context(mother),
    }
