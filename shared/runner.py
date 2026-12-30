"""Execute a validated plan sequentially and stop on uncertain outcomes."""
import collections.abc as abc

import shared.behaviours as behaviours
import shared.messaging as messaging
import shared.models as models


def execute_goal(goal: models.AllowedGoal, on_status: abc.Callable[[str, models.RobotStatus], None]) -> models.Decision:
    steps_remaining = models.MAX_AMOUNT_OF_ACTIONS
    if goal.follow_up_plan is not None:
        steps_remaining -= len(goal.follow_up_plan.actions)

    status = messaging.request_observations()
    on_status('observe', status)
    if status.observations is None:
        return models.Decision.ABORT

    memory = models.GoalMemory(starting_observations=status.observations)

    while status.status == models.StatusKind.ACKNOWLEDGED and status.observations is not None:
        decision = behaviours.decide_next_action(goal, status.observations, steps_remaining, memory)
        match decision:
            case models.Decision.ABORT:
                return models.Decision.ABORT
            case models.Decision.GOAL_REACHED:
                if goal.follow_up_plan is None:
                    return models.Decision.GOAL_REACHED

                return execute_follow_up(goal.follow_up_plan, on_status)
            case models.SimpleRobotAction() | models.TimedRobotAction() | models.ControlRobotAction():
                observations_before = status.observations
                status = messaging.send_action(decision)
                label = decision.action.value
                if isinstance(decision, models.TimedRobotAction):
                    label = f'{decision.action.value} {decision.duration_s} s'

                on_status(label, status)
                steps_remaining -= 1
                if status.status != models.StatusKind.ACKNOWLEDGED or decision.action == models.ControlAction.STOP:
                    return models.Decision.ABORT

                step = models.PreviousStep(observations_before=observations_before, action=decision)
                memory.recent_steps.append(step)
            case _:
                assert False

    return models.Decision.ABORT


def execute_follow_up(plan: models.RobotActionPlan, on_status: abc.Callable[[str, models.RobotStatus], None]) -> models.Decision:
    for action, status in execute_actions(plan):
        on_status(action.action.value, status)
        if status.status != models.StatusKind.ACKNOWLEDGED or status.observations is None or status.observations.is_upright is not True:
            return models.Decision.ABORT

    return models.Decision.GOAL_REACHED


def execute_actions(plan: models.RobotActionPlan) -> abc.Iterator[tuple[models.RobotAction, models.RobotStatus]]:
    for action in plan.actions:
        status = messaging.send_action(action)
        yield action, status

        if status.status != models.StatusKind.ACKNOWLEDGED:
            return


def execute_plan(plan: models.RobotActionPlan) -> list[models.RobotStatus]:
    results = []

    for _, status in execute_actions(plan):
        results.append(status)

    return results
