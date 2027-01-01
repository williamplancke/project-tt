import abc
import collections
import datetime as dt
import typing
import uuid
import enum

import pydantic

from shared.config import config

# TODO can't both retrieve from a single source of truth?
# Keep timed movement bounds in sync with esp32/main.py.
MIN_MOVEMENT_DURATION_S = 0.1
MAX_MOVEMENT_DURATION_S = 1.0
MAX_AMOUNT_OF_ACTIONS = 8
ALLOWED_TOTAL_DURATION = 10

class Action(str, enum.Enum):
    LEFT_FOOT_KICK = 'left_foot_kick'
    RIGHT_FOOT_KICK = 'right_foot_kick'
    STAND_FOUR_LEGS = 'stand_four_legs'
    SIT_DOWN = 'sit_dowm'
    GO_PRONE = 'go_prone'
    STAND_TWO_LEGS = 'stand_two_legs'
    HANDSHAKE = 'handshake'
    SCRAPE_A_BOW = 'scrape_a_bow'
    NODDING_MOTION = 'nodding_motion'
    BOXING = 'boxing'
    STRETCH_ONESELF = 'stretch_oneself'
    PEE = 'pee' # https://www.youtube.com/watch?v=tqsy9Wtr1qE :)
    PRESS_UP = 'press_up'
    ROTATION_PITCH = 'rotation_pitch'
    ROTATION_ROLL = 'rotation_roll'
    
class TimedAction(str, enum.Enum):
    FORWARD = 'forward'
    BACKWARD = 'backward'
    TURN_LEFT = 'turn_left'
    TURN_RIGHT = 'turn_right'

class ControlAction(str, enum.Enum):
    STOP = 'stop'
    
class RobotActionBase(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra='forbid')

class SimpleRobotAction(RobotActionBase):
    action: Action

class TimedRobotAction(RobotActionBase):
    action: TimedAction
    duration_s: float = pydantic.Field(ge=MIN_MOVEMENT_DURATION_S, le=MAX_MOVEMENT_DURATION_S)

class ControlRobotAction(RobotActionBase):
    action: ControlAction

RobotAction = SimpleRobotAction | TimedRobotAction | ControlRobotAction

def new_command_id() -> str:
    return str(uuid.uuid4())

def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)

class RobotActionPlan(pydantic.BaseModel):
    actions: list[RobotAction] = pydantic.Field(min_length=1, max_length=MAX_AMOUNT_OF_ACTIONS)

    @pydantic.model_validator(mode='after')
    def validate_total_duration(self):
        total_seconds = sum(
            action.duration_s for action in self.actions
            if isinstance(action, TimedRobotAction)
        )
        
        if total_seconds > ALLOWED_TOTAL_DURATION:
            raise ValueError(f'Total movement duration exceeds {ALLOWED_TOTAL_DURATION} seconds')
        
        return self

class GoalCondition(pydantic.BaseModel, extra='forbid'):
    observation: typing.Literal['distance_mm', 'is_upright']
    operator: typing.Literal['<=', '>=', '==']
    value: int | bool


class Goal(pydantic.BaseModel, abc.ABC, extra='forbid', json_schema_serialization_defaults_required=True):
    allowed_actions: typing.ClassVar[tuple[Action | TimedAction | ControlAction, ...] | None] = None
    examples: typing.ClassVar[tuple[tuple[str, dict], ...]] = ()
    follow_up_plan: RobotActionPlan | None = None

    @abc.abstractmethod
    def get_conditions(self) -> list[GoalCondition]:
        ...


class DistanceGoal(Goal):
    target_distance_mm: int = pydantic.Field(
        gt=0,
        strict=True,
        description='Required gap to the obstacle in millimetres. A distance to travel does not specify this gap.',
    )


class ApproachObstacleGoal(DistanceGoal):
    examples = (
        ('Walk to within 50 cm of the wall.', {'target_distance_mm': 500}),
        ('Approach the wall to 35 cm, then sit down.', {
            'target_distance_mm': 350,
            'follow_up_plan': {'actions': [{'action': Action.SIT_DOWN}]},
        }),
    )

    behaviour: typing.Literal['approach_obstacle'] = pydantic.Field(
        default='approach_obstacle',
        description='Approach a wall or obstacle until the measured distance is at most the requested clearance.',
    )

    def get_conditions(self) -> list[GoalCondition]:
        return [GoalCondition(observation='distance_mm', operator='<=', value=self.target_distance_mm)]


class MinimumClearanceGoal(DistanceGoal):
    def get_conditions(self) -> list[GoalCondition]:
        return [GoalCondition(observation='distance_mm', operator='>=', value=self.target_distance_mm)]


class RetreatFromObstacleGoal(MinimumClearanceGoal):
    allowed_actions = (TimedAction.BACKWARD,)
    examples = (('Back away until the wall is 50 cm away.', {'target_distance_mm': 500}),)
    behaviour: typing.Literal['retreat_from_obstacle'] = pydantic.Field(
        default='retreat_from_obstacle',
        description='Move backward until the distance to the obstacle ahead reaches the minimum clearance.',
    )


class FindClearPathGoal(MinimumClearanceGoal):
    allowed_actions = (TimedAction.TURN_LEFT, TimedAction.TURN_RIGHT)
    examples = (('Turn until there is 1 metre of open space ahead.', {'target_distance_mm': 1000}),)
    behaviour: typing.Literal['find_clear_path'] = pydantic.Field(
        default='find_clear_path',
        description='Turn in place until the forward range reaches the requested minimum. This does not navigate around obstacles.',
    )


AllowedGoal = ApproachObstacleGoal | RetreatFromObstacleGoal | FindClearPathGoal


class GoalProposal(pydantic.BaseModel, extra='forbid'):
    goal: AllowedGoal | None


class Decision(enum.Enum):
    GOAL_REACHED = 'goal_reached'
    ABORT = 'abort'

class Observations(pydantic.BaseModel):
    distance_mm: int | None = None
    is_upright: bool | None = None
    heading_deg: int | None = pydantic.Field(default=None, ge=0, lt=360)


class PreviousStep(pydantic.BaseModel):
    observations_before: Observations
    action: RobotAction


class GoalMemory(pydantic.BaseModel):
    starting_observations: Observations
    recent_steps: collections.deque[PreviousStep] = pydantic.Field(default_factory=lambda: collections.deque(maxlen=3))


class RobotCommand(pydantic.BaseModel):
    command_id: str = pydantic.Field(default_factory=new_command_id)
    created_at: dt.datetime = pydantic.Field(default_factory=utc_now)
    robot_id: str
    action: RobotAction | typing.Literal['observe']

    @pydantic.model_validator(mode='after')
    def validate_command(self):
        # This check will always succeed since we directly add the robot_id from config
        if self.robot_id != config.robot_id:
            raise ValueError('Wrong robot ID')

        if self.created_at.tzinfo is None:
            raise ValueError('Timestamp must include a timezone')

        now = dt.datetime.now(dt.timezone.utc)
        age = (now - self.created_at).total_seconds()

        if age > config.command_max_age_s:
            raise ValueError('Expired command')

        if self.created_at > now + dt.timedelta(seconds=config.max_clock_skew_s):
            raise ValueError('Future-dated command')

        return self

class StatusKind(str, enum.Enum):
    ACKNOWLEDGED = 'acknowledged'
    UNKNOWN = 'unknown'
    FAILED = 'failed'
    REJECTED = 'rejected'

class RobotStatus(pydantic.BaseModel):
    command_id: str
    robot_id: str
    status: StatusKind
    detail: str = ''
    observations: Observations | None = None
    created_at: dt.datetime = pydantic.Field(default_factory=utc_now)
