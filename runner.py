"""Execute a validated plan sequentially and stop on uncertain outcomes."""
from config import ROBOT_ID
from messaging import send_action
from models import RobotActionPlan


def execute_plan(plan: RobotActionPlan) -> list[dict]:
    results = []
    for action in plan.actions:
        status = send_action(action, robot_id=ROBOT_ID)
        results.append(status.model_dump(mode="json"))
        if status.status != "acknowledged":
            break
    return results
