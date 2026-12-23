"""Small in-memory approval store for a single-user teaching demo."""
from datetime import datetime, timedelta, timezone
from threading import Lock
from uuid import uuid4
from shared.config import config

PROPOSALS = {}
PROPOSALS_LOCK = Lock()
EXECUTION_LOCK = Lock()

def save_proposal(plan):
    token = str(uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=config.proposal_lifetime_s)
    
    with PROPOSALS_LOCK:
        PROPOSALS.clear()  # One pending proposal in this single-user demo.
        PROPOSALS[token] = (plan, expires_at)
    
    return token

def take_proposal(token):
    with PROPOSALS_LOCK:
        item = PROPOSALS.pop(token, None)
    if item is None or item[1] < datetime.now(timezone.utc):
        return None
    return item[0]

def cancel_proposal(token):
    with PROPOSALS_LOCK:
        PROPOSALS.pop(token, None)
