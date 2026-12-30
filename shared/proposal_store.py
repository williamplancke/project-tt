import datetime as dt
import dataclasses
import contextlib
import threading
import uuid

from shared.config import config
import shared.models as models

@dataclasses.dataclass
class Proposal():
    plan: models.RobotActionPlan
    datetime: dt.datetime

proposals: dict[uuid.UUID, Proposal] = {}

proposals_lock = threading.Lock()
execution_lock = threading.Lock()

@contextlib.contextmanager
def try_execution_lock():
    acquired = execution_lock.acquire(blocking=False)
    
    try:
        yield acquired
    finally:
        if acquired:
            execution_lock.release()

def save_proposal(plan: models.RobotActionPlan) -> uuid.UUID:
    token = uuid.uuid4()
    expires_at = dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=config.proposal_lifetime_s)
    
    with proposals_lock:
        proposals.clear()  # One pending proposal in this single-user demo.
        proposals[token] = Proposal(plan, expires_at)
    
    return token

def take_proposal(token: uuid.UUID) -> models.RobotActionPlan | None:
    with proposals_lock:
        item = proposals.pop(token, None)
        
    if item is None or item.datetime < dt.datetime.now(dt.timezone.utc):
        return None
    
    return item.plan

def cancel_proposal(token: uuid.UUID):
    with proposals_lock:
        proposals.pop(token, None)
