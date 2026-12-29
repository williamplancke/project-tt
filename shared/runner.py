"""Execute a validated plan sequentially and stop on uncertain outcomes."""
import collections.abc as abc

import shared.behaviours as behaviours
import shared.config as settings
import shared.messaging as messaging
import shared.models as models


def execute_goal(goal: models.AllowedGoal, on_status: abc.Callable[[str, models.RobotStatus], None]) -> models.Decision:
    steps_remaining = models.MAX_AMOUNT_OF_ACTIONS
    if goal.follow_up_plan is not None:
        steps_remaining -= len(goal.follow_up_plan.actions)

    status = messaging.request_observations(settings.config.robot_id)
    on_status('observe', status)
    if status.observations is None:
        return models.Decision.ABORT

    memory = models.GoalMemory(starting_observations=status.observations)

    while status.status == 'acknowledged' and status.observations is not None:
        decision = behaviours.decide_next_action(goal, status.observations, steps_remaining, memory)
        match decision:
            case models.Decision.ABORT:
                return models.Decision.ABORT
            case models.Decision.GOAL_REACHED:
                if goal.follow_up_plan is None:
                    return models.Decision.GOAL_REACHED

                return execute_follow_up(goal.follow_up_plan, on_status)
            case models.RobotAction():
                observations_before = status.observations
                status = messaging.send_action(decision, robot_id=settings.config.robot_id)
                label = decision.action
                if decision.duration_s is not None:
                    label = f'{decision.action} {decision.duration_s} s'

                on_status(label, status)
                steps_remaining -= 1
                if status.status != 'acknowledged' or decision.action == 'stop':
                    return models.Decision.ABORT

                memory.previous_step = models.PreviousStep(observations_before=observations_before, action=decision)
            case _:
                assert False

    return models.Decision.ABORT


def execute_follow_up(plan: models.RobotActionPlan, on_status: abc.Callable[[str, models.RobotStatus], None]) -> models.Decision:
    for action, status in execute_actions(plan):
        on_status(action.action, status)
        if status.status != 'acknowledged' or status.observations is None or status.observations.is_upright is not True:
            return models.Decision.ABORT

    return models.Decision.GOAL_REACHED


def execute_actions(plan: models.RobotActionPlan) -> abc.Iterator[tuple[models.RobotAction, models.RobotStatus]]:
    for action in plan.actions:
        status = messaging.send_action(action, robot_id=settings.config.robot_id)
        yield action, status

        if status.status != 'acknowledged':
            return


def execute_plan(plan: models.RobotActionPlan) -> list[dict]:
    results = []

    for _, status in execute_actions(plan):
        results.append(status.model_dump(mode='json'))

    return results