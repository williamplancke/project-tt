import shared.messaging as messaging
from shared.config import config
import shared.models as models

def execute_plan(plan: models.RobotActionPlan) -> list[models.RobotStatus]:
    results = []

    for action in plan.actions:
        status = messaging.send_action(action, robot_id=config.robot_id)
        results.append(status)

        if status.status != models.StatusKind.ACKNOWLEDGED:
            break
        
    return results
