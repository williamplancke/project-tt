"""Data contracts: permissive LLM proposal versus strict executable actions."""
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4
from pydantic import BaseModel, Field, model_validator

ACTION_GROUPS = (
    "left_foot_kick", "right_foot_kick", "stand_four_legs", "sit_dowm", "go_prone",
    "stand_two_legs", "handshake", "scrape_a_bow", "nodding_motion", "boxing",
    "stretch_oneself", "pee", "press_up", "rotation_pitch", "rotation_roll",
)
TIMED_MOVEMENTS = ("forward", "backward", "turn_left", "turn_right")
ALLOWED_ACTIONS = (*TIMED_MOVEMENTS, "stop", *ACTION_GROUPS)
# Keep timed movement bounds in sync with esp32/main.py.
MIN_MOVEMENT_DURATION_S = 0.1
MAX_MOVEMENT_DURATION_S = 2.0
MAX_AMOUNT_OF_ACTIONS = 8
ALLOWED_TOTAL_DURATION = 10

ActionName = Literal[*ALLOWED_ACTIONS]  # type: ignore


def new_command_id() -> str:
    return str(uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ProposedAction(BaseModel):
    action: str
    duration_s: float | None = None


class ProposedPlan(BaseModel):
    actions: list[ProposedAction]


class RobotAction(BaseModel):
    action: ActionName # type: ignore
    duration_s: float | None = Field(
        default=None, ge=MIN_MOVEMENT_DURATION_S, le=MAX_MOVEMENT_DURATION_S,
    )

    @model_validator(mode="after")
    def validate_duration(self):
        if self.action == "stop" and self.duration_s is not None:
            raise ValueError("STOP must not have a duration")
        if self.action in ACTION_GROUPS and self.duration_s is not None:
            raise ValueError("Action groups must not have a duration")
        if self.action in TIMED_MOVEMENTS and self.duration_s is None:
            raise ValueError("Movement requires a duration")
        return self


class RobotActionPlan(BaseModel):
    actions: list[RobotAction] = Field(min_length=1, max_length=MAX_AMOUNT_OF_ACTIONS)

    @model_validator(mode="after")
    def validate_total_duration(self):
        total_seconds = sum(action.duration_s or 0 for action in self.actions)
        if total_seconds > ALLOWED_TOTAL_DURATION:
            raise ValueError(f"Total movement duration exceeds {ALLOWED_TOTAL_DURATION} seconds")
        return self


class RobotCommand(BaseModel):
    command_id: str = Field(default_factory=new_command_id)
    robot_id: str
    action: ActionName # type: ignore
    duration_s: float | None = Field(
        default=None, ge=MIN_MOVEMENT_DURATION_S, le=MAX_MOVEMENT_DURATION_S,
    )
    created_at: datetime = Field(default_factory=utc_now)


class RobotStatus(BaseModel):
    command_id: str
    robot_id: str
    status: Literal["acknowledged", "unknown", "failed", "rejected"]
    detail: str = ""
    created_at: datetime = Field(default_factory=utc_now)
