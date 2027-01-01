import shared.models as models


def evaluate_condition(condition: models.GoalCondition, observations: models.Observations) -> bool | None:
    match condition.observation:
        case 'is_upright':
            if observations.is_upright is None or condition.operator != '==' or not isinstance(condition.value, bool):
                return None

            return observations.is_upright == condition.value
        case 'distance_mm':
            distance_mm = observations.distance_mm
            if distance_mm is None or distance_mm < 0 or isinstance(condition.value, bool):
                return None
        case _:
            assert False

    match condition.operator:
        case '<=':
            return distance_mm <= condition.value
        case '>=':
            return distance_mm >= condition.value
        case '==':
            return distance_mm == condition.value
        case _:
            assert False


def is_goal_achieved(goal: models.AllowedGoal, observations: models.Observations | None) -> bool | None:
    if observations is None:
        return None

    achieved = True
    for condition in goal.get_conditions():
        result = evaluate_condition(condition, observations)
        if result is None:
            return None
        if not result:
            achieved = False

    return achieved
