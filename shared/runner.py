"""Execute a validated plan sequentially and stop on uncertain outcomes."""
import collections.abc as abc

import shared.config as settings
import shared.messaging as messaging
import shared.models as models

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