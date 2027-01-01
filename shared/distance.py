import math
import typing

import shared.models as models

SPEED_M_PER_S = {
    'forward': 0.15,
    'backward': 0.15,
}

def distance_to_actions(
    direction: typing.Literal['forward', 'backward'],
    distance_m: float,
) -> list[models.TimedRobotAction] | None:
    total_s = round(distance_m / SPEED_M_PER_S[direction], 2)

    if not models.MIN_MOVEMENT_DURATION_S <= total_s <= models.ALLOWED_TOTAL_DURATION:
        return None

    steps = math.ceil(total_s / models.MAX_MOVEMENT_DURATION_S)

    if steps > models.MAX_AMOUNT_OF_ACTIONS:
        return None

    duration_s = round(total_s / steps, 2)

    action = models.TimedAction(direction)

    return [models.TimedRobotAction(action=action, duration_s=duration_s) for _ in range(steps)]
