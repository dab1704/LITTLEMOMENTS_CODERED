"""Who is answering? Her own session token decides, never a typed mother_id.

Enrolment (backend/enrol.py, POST /staff/enrol) calls issue_token() and returns
the token once, for HER app only. A QR code is planned, not built. For testing:  python -m backend.checkin.mother_session MOTHER_ID
"""
import hashlib
import secrets
import sys

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.db import Mother, MotherSession, create_tables, engine, get_session

bearer = HTTPBearer(auto_error=False)


def fingerprint(token):
    """Only this hash is stored, so a copied database holds no usable tokens."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_token(mother_id, session):
    """Create a new session token for one mother."""
    if session.get(Mother, mother_id) is None:
        session.add(Mother(id=mother_id))
        session.flush()
    token = secrets.token_urlsafe(32)
    session.add(MotherSession(token_hash=fingerprint(token), mother_id=mother_id))
    session.commit()
    return token


def current_mother(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
):
    """The mother_id behind the "Authorization: Bearer <token>" header."""
    found = credentials and session.get(MotherSession, fingerprint(credentials.credentials))
    if not found:
        raise HTTPException(401, "Mother session required", {"WWW-Authenticate": "Bearer"})
    return found.mother_id


def require_her(token_mother, mother_id):
    """403 if the request names a mother other than the one the token belongs to."""
    if token_mother != mother_id:
        raise HTTPException(403, "This token belongs to another mother")


def her_own(mother_id: str, token_mother: str = Depends(current_mother)):
    """For routes with {mother_id} in the path: only her own token may use them."""
    require_her(token_mother, mother_id)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m backend.checkin.mother_session MOTHER_ID")
    create_tables()
    with Session(engine) as session:
        print(issue_token(sys.argv[1], session))
