import shared.goals as goals
import shared.models as models
import shared.planner as planner


def decide_next_action(goal: models.AllowedGoal, observations: models.Observations | None, steps_remaining: int = models.MAX_AMOUNT_OF_ACTIONS, memory: models.GoalMemory | None = None) -> models.RobotAction | models.Decision:
    if observations is None or observations.is_upright is not True:
        return models.Decision.ABORT

    match goals.is_goal_achieved(goal, observations):
        case True:
            return models.Decision.GOAL_REACHED
        case False:
            if steps_remaining <= 0:
                return models.Decision.ABORT

            action = planner.request_action(goal, observations, steps_remaining, memory)
            if action is None:
                return models.Decision.ABORT

            if action.action == models.ControlAction.STOP:
                return action

            if goal.allowed_actions is not None and action.action not in goal.allowed_actions:
                return models.Decision.ABORT

            return action
        case None:
            return models.Decision.ABORT
        case _:
            assert False
