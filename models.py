"""Data contracts: permissive LLM proposal versus strict executable actions."""
from datetime import datetime, timezone
from typing import Literal, Annotated
from uuid import uuid4
from pydantic import BaseModel, Field, model_validator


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
    action: Literal["forward", "backward", "stop"] | Annotated[int, Field(ge=1, le=15, strict=True)]
    duration_s: float | None = Field(default=None, ge=0.1, le=3.0)

    @model_validator(mode="after")
    def validate_duration(self):
        if self.action == "stop" and self.duration_s is not None:
            raise ValueError("STOP must not have a duration")
        if self.action != "stop" and self.duration_s is None:
            raise ValueError("Movement requires a duration")
        return self


class RobotActionPlan(BaseModel):
    actions: list[RobotAction] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def validate_total_duration(self):
        total_seconds = sum(action.duration_s or 0 for action in self.actions)
        if total_seconds > 2.0:
            raise ValueError("Total movement duration exceeds 2 seconds")
        return self


class RobotCommand(BaseModel):
    command_id: str = Field(default_factory=new_command_id)
    robot_id: str
    action: Literal["forward", "backward", "stop"] | Annotated[int, Field(ge=1, le=15, strict=True)]
    duration_s: float | None = Field(default=None, ge=0.1, le=3.0)
    created_at: datetime = Field(default_factory=utc_now)


class RobotStatus(BaseModel):
    command_id: str
    robot_id: str
    status: Literal["acknowledged", "unknown", "failed", "rejected"]
    detail: str = ""
    created_at: datetime = Field(default_factory=utc_now)
