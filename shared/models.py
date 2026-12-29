"""Data contracts: permissive LLM proposal versus strict executable actions."""
import abc
import enum
from datetime import datetime, timezone
from typing import Literal, get_args
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator

ActionGroup = Literal[
    'left_foot_kick', 'right_foot_kick', 'stand_four_legs', 'sit_dowm', 'go_prone',
    'stand_two_legs', 'handshake', 'scrape_a_bow', 'nodding_motion', 'boxing',
    'stretch_oneself', 'pee', 'press_up', 'rotation_pitch', 'rotation_roll',
]
TimedMovement = Literal['forward', 'backward', 'turn_left', 'turn_right']
ActionName = Literal[TimedMovement, 'stop', ActionGroup]

ACTION_GROUPS = get_args(ActionGroup)
TIMED_MOVEMENTS = get_args(TimedMovement)
ALLOWED_ACTIONS = get_args(ActionName)
# Keep timed movement bounds in sync with esp32/main.py.
MIN_MOVEMENT_DURATION_S = 0.1
MAX_MOVEMENT_DURATION_S = 2.0
MAX_STEP_DURATION_S = 1.0
MAX_AMOUNT_OF_ACTIONS = 8
ALLOWED_TOTAL_DURATION = 10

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
    action: ActionName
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


class StepAction(RobotAction, extra='forbid', strict=True):
    duration_s: float | None = Field(default=None, ge=MIN_MOVEMENT_DURATION_S, le=MAX_STEP_DURATION_S)


class RobotActionPlan(BaseModel):
    actions: list[RobotAction] = Field(min_length=1, max_length=MAX_AMOUNT_OF_ACTIONS)

    @model_validator(mode="after")
    def validate_total_duration(self):
        total_seconds = sum(action.duration_s or 0 for action in self.actions)
        if total_seconds > ALLOWED_TOTAL_DURATION:
            raise ValueError(f"Total movement duration exceeds {ALLOWED_TOTAL_DURATION} seconds")
        return self


class GoalCondition(BaseModel, extra='forbid'):
    observation: Literal['distance_mm', 'is_upright']
    operator: Literal['<=', '>=', '==']
    value: int | bool


class Goal(BaseModel, abc.ABC, extra='forbid', json_schema_serialization_defaults_required=True):
    follow_up_plan: RobotActionPlan | None = None

    @model_validator(mode='after')
    def validate_follow_up(self) -> 'Goal':
        if self.follow_up_plan is None:
            return self

        for action in self.follow_up_plan.actions:
            if action.duration_s is not None and action.duration_s > MAX_STEP_DURATION_S:
                raise ValueError(f'Follow-up movements cannot exceed {MAX_STEP_DURATION_S} seconds')

        return self

    @abc.abstractmethod
    def get_conditions(self) -> list[GoalCondition]:
        ...


class ApproachObstacleGoal(Goal):
    behaviour: Literal['approach_obstacle'] = 'approach_obstacle'
    target_distance_mm: int = Field(gt=0, strict=True)

    def get_conditions(self) -> list[GoalCondition]:
        return [GoalCondition(observation='distance_mm', operator='<=', value=self.target_distance_mm)]


AllowedGoal = ApproachObstacleGoal


class GoalProposal(BaseModel, extra='forbid'):
    goal: AllowedGoal | None


class Decision(enum.Enum):
    GOAL_REACHED = 'goal_reached'
    ABORT = 'abort'

class RobotCommand(BaseModel):
    command_id: str = Field(default_factory=new_command_id)
    robot_id: str
    action: Literal[ActionName, 'observe']
    duration_s: float | None = Field(
        default=None, ge=MIN_MOVEMENT_DURATION_S, le=MAX_MOVEMENT_DURATION_S,
    )
    created_at: datetime = Field(default_factory=utc_now)


class Observations(BaseModel):
    distance_mm: int | None = None
    is_upright: bool | None = None


class PreviousStep(BaseModel):
    observations_before: Observations
    action: RobotAction


class GoalMemory(BaseModel):
    starting_observations: Observations
    previous_step: PreviousStep | None = None


class RobotStatus(BaseModel):
    command_id: str
    robot_id: str
    status: Literal["acknowledged", "unknown", "failed", "rejected"]
    detail: str = ""
    observations: Observations | None = None
    created_at: datetime = Field(default_factory=utc_now)
