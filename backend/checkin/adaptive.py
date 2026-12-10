"""Find which topics her diary covered, and ask gently about the rest.

This is NOT the validated EPDS and its score is not a validated score.
"""
from datetime import timedelta
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import AdaptiveAnswer, DiaryEntry, Mother, engine, now
from backend.safety.gate import check_text, normalise

TOPICS_FILE = Path(__file__).parent / "topics.yaml"
TOPICS = yaml.safe_load(TOPICS_FILE.read_text(encoding="utf-8"))["topics"]
SELF_HARM = "thoughts of self-harm"
LABEL = "tracking score, not a validated score"
# if an entry has both, the one further right wins
SIGNALS = ["positive", "neutral", "concerning"]
NEGATIONS = {"not", "no", "never", "cant", "dont", "didnt", "isnt", "wasnt"}


def find(phrase, text):
    """Return None if the phrase is absent, else the word just before it."""
    # English letters must match whole words ("sad" is not in "saddle").
    # Other scripts may carry endings, so only the start has to match.
    wanted = f" {phrase} " if phrase.isascii() else f" {phrase}"
    padded = f" {text} "
    at = padded.find(wanted)
    if at == -1:
        return None
    before = padded[:at].split()
    return before[-1] if before else ""


def keyword_read_themes(text):
    """Return {topic name: signal} for one diary entry, using keywords."""
    clean = normalise(text)
    found = {}
    for topic in TOPICS:
        for signal in SIGNALS:
            for phrase in topic[signal]:
                before = find(normalise(phrase), clean)
                if before is None:
                    continue
                # "not happy" must not count as a good sign
                real = "concerning" if signal == "positive" and before in NEGATIONS else signal
                found[topic["name"]] = stronger(found.get(topic["name"]), real)
    # the safety gate knows many more self-harm wordings than topics.yaml
    if check_text(text)["level"] == "EMERGENCY":
        found[SELF_HARM] = "concerning"
    return found


def read_themes(text):
    """HOOK: an AI theme reader (Gemini) can replace or add to this later.

    It must return {topic name: signal}. Keep the keyword results and only
    let the AI raise a signal, never lower it. Send it de-identified text only.
    """
    return keyword_read_themes(text)


def stronger(old, new):
    return new if old is None else max(old, new, key=SIGNALS.index)


def answer_signal(topic, answer):
    """The signal one check-in answer gives for the topic that was asked."""
    if topic == SELF_HARM:
        # same strictness as EPDS item 10: only a clear "never" is calm
        calm = isinstance(answer, str) and answer.strip().rstrip(".!").lower() == "never"
        return "positive" if calm else "concerning"
    return keyword_read_themes(str(answer)).get(topic, "neutral")


def covered_topics(mother_id, days=7, session=None):
    """Topics her diary touched recently: {topic name: signal}."""
    if session is None:
        with Session(engine) as new_session:
            return covered_topics(mother_id, days, new_session)
    texts = session.scalars(
        select(DiaryEntry.text).where(
            DiaryEntry.mother_id == mother_id,
            DiaryEntry.created_at >= now() - timedelta(days=days),
        )
    )
    covered = {}
    for text in texts:
        for topic, signal in read_themes(text).items():
            covered[topic] = stronger(covered.get(topic), signal)
    # a topic she answered directly counts, even if no keyword matched
    answers = session.scalars(select(AdaptiveAnswer).where(
        AdaptiveAnswer.mother_id == mother_id,
        AdaptiveAnswer.created_at >= now() - timedelta(days=days),
    ))
    for row in answers:
        covered[row.topic] = stronger(covered.get(row.topic), row.signal)
    return covered


def next_questions(mother_id, days=7, session=None):
    """Questions for topics not covered. Self-harm is ALWAYS included."""
    if session is None:
        with Session(engine) as new_session:
            return next_questions(mother_id, days, new_session)
    covered = covered_topics(mother_id, days, session)
    mother = session.get(Mother, mother_id)
    bereaved = mother is not None and mother.bereavement
    return [
        {"topic": t["name"], "question": t["question"], "direct": t.get("direct", False)}
        for t in TOPICS
        if t.get("direct") or (t["name"] not in covered and not (bereaved and t.get("baby")))
    ]


def tracking_score(mother_id, days=7, session=None):
    """How many of the 10 topics show a concerning signal."""
    covered = covered_topics(mother_id, days, session)
    score = sum(signal == "concerning" for signal in covered.values())
    return {"tracking_score": score, "label": LABEL}
