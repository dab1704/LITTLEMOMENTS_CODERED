from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.checkin.mother_session import issue_token
from backend.db import AdaptiveAnswer, DiaryEntry, Mother, create_tables, get_session, make_engine
from backend.main import app


@pytest.fixture
def history(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'history.db'}")
    create_tables(engine)
    with Session(engine) as db:
        db.add_all([Mother(id='history-a'), Mother(id='history-b')])
        db.commit()
        token_a = issue_token('history-a', db)
        token_b = issue_token('history-b', db)
        for mother, text, at in [
            ('history-a', 'before', datetime(2026, 12, 10, 18, 29)),
            ('history-a', 'first', datetime(2026, 12, 10, 18, 30)),
            ('history-a', 'last', datetime(2026, 12, 11, 18, 29)),
            ('history-a', 'after', datetime(2026, 12, 11, 18, 30)),
            ('history-b', 'private', datetime(2026, 12, 11, 12)),
        ]:
            db.add(DiaryEntry(mother_id=mother, text=text, level='ROUTINE', matched=[], created_at=at))
        answer = DiaryEntry(mother_id='history-a', text='check-in answer', level='ROUTINE', matched=[], created_at=datetime(2026, 12, 11, 12))
        db.add(answer)
        db.flush()
        db.add(AdaptiveAnswer(entry_id=answer.id, mother_id='history-a', topic='sleep', signal='neutral'))
        db.commit()
    def override():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[get_session] = override
    yield TestClient(app), token_a, token_b
    app.dependency_overrides.clear()
    engine.dispose()


def test_history_is_private_and_uses_half_open_local_day(history):
    client, token_a, token_b = history
    params = {'start': '2026-12-10T18:30:00Z', 'end': '2026-12-11T18:30:00Z'}
    assert client.get('/diary/entries', params=params).status_code == 401
    a = client.get('/diary/entries', params=params, headers={'Authorization': f'Bearer {token_a}'})
    assert a.status_code == 200
    assert [e['text'] for e in a.json()['entries']] == ['last', 'first']
    b = client.get('/diary/entries', params=params, headers={'Authorization': f'Bearer {token_b}'})
    assert [e['text'] for e in b.json()['entries']] == ['private']


def test_history_rejects_unbounded_or_naive_ranges(history):
    client, token, _ = history
    headers = {'Authorization': f'Bearer {token}'}
    assert client.get('/diary/entries', headers=headers, params={'start': '2026-12-10T00:00:00', 'end': '2026-12-11T00:00:00'}).status_code == 422
    assert client.get('/diary/entries', headers=headers, params={'start': '2026-12-10T00:00:00Z', 'end': '2026-12-12T00:00:00Z'}).status_code == 422
