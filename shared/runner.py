"""Execute a validated plan sequentially and stop on uncertain outcomes."""
from shared.config import config
from shared.messaging import send_action
from shared.models import RobotActionPlan

def execute_plan(plan: RobotActionPlan) -> list[dict]:
    results = []
    for action in plan.actions:
        status = send_action(action, robot_id=config.robot_id)
        results.append(status.model_dump(mode="json"))
        if status.status != "acknowledged":
            break
        
    return results
