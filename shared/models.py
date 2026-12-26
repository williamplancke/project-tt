import datetime as dt
import typing
import uuid
import enum

import pydantic

# TODO can't both retrieve from a single source of truth?
# Keep timed movement bounds in sync with esp32/main.py.
MIN_MOVEMENT_DURATION_S = 0.1
MAX_MOVEMENT_DURATION_S = 2.0
MAX_AMOUNT_OF_ACTIONS = 8
ALLOWED_TOTAL_DURATION = 10

class Action(str, enum.Enum):
    LEFT_FOOT_KICK = 'left_foot_kick'
    RIGHT_FOOT_KICK = 'right_foot_kick'
    STAND_FOUR_LEGS = 'stand_four_legs'
    SIT_DOWN = 'sit_dowm' # TODO typo
    GO_PRONE = 'go_prone'
    STAND_TWO_LEGS = 'stand_two_legs'
    HANDSHAKE = 'handshake'
    SCRAPE_A_BOW = 'scrape_a_bow'
    NODDING_MOTION = 'nodding_motion'
    BOXING = 'boxing'
    STRETCH_ONESELF = 'stretch_oneself' # TODO isn't it obious that the dog will stretch?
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

RobotAction = typing.Annotated[
    SimpleRobotAction | TimedRobotAction | ControlRobotAction,
    pydantic.Field(discriminator='action'),
]

# TODO check if this can't cause a collision
def new_command_id() -> str:
    return str(uuid.uuid4())

def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)

# TODO why don't we count time for other types of actions?
class RobotActionPlan(pydantic.BaseModel):
    actions: list[RobotAction] = pydantic.Field(min_length=1, max_length=MAX_AMOUNT_OF_ACTIONS)

    @pydantic.model_validator(mode='after')
    def validate_total_duration(self):
        total_seconds = sum(
            action.duration_s
            for action in self.actions
            if isinstance(action, TimedRobotAction)
        )
        
        if total_seconds > ALLOWED_TOTAL_DURATION:
            raise ValueError(f'Total movement duration exceeds {ALLOWED_TOTAL_DURATION} seconds')
        
        return self

class RobotCommand(pydantic.BaseModel):
    command_id: str = pydantic.Field(default_factory=new_command_id)
    robot_id: str
    action: RobotAction
    created_at: dt.datetime = pydantic.Field(default_factory=utc_now)

# TODO do we need to inherit str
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
    created_at: dt.datetime = pydantic.Field(default_factory=utc_now)
