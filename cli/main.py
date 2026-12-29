from pydantic import ValidationError

import shared.models as models
import shared.planner as planner
import shared.runner as runner
from shared.planner import plan_from_text, explain_rejection


def show_goal_status(action: str, status: models.RobotStatus) -> None:
    distance_mm = None
    upright = None
    if status.observations is not None:
        distance_mm = status.observations.distance_mm
        upright = status.observations.is_upright

    print(f'{action} | {status.status} | Distance (mm): {distance_mm} | Upright: {upright}')
    if status.detail:
        print(f'  {status.detail}')


def main():
    print('MechDog AI CLI — use /goal <instruction> for a goal or type exit to quit')
    while True:
        message = input('\nInstruction: ').strip()
        if message.lower() in {'exit', 'quit'}:
            return
        if not message:
            continue
        if message.lower() == '/goal':
            print('Provide a goal, for example /goal Walk to within 20 cm of the wall and sit down.')
            continue
        try:
            if message.lower().startswith('/goal '):
                plan = planner.goal_from_text(message.split(maxsplit=1)[1])
            else:
                plan = plan_from_text(message)
        except ValidationError as exc:
            print('REJECTED:', explain_rejection(exc))
            continue
        except Exception as exc:
            print('Planning unavailable:', exc)
            continue
        if plan is None:
            print('No goal generated. Check the instruction and Ollama availability.')
            continue
        print('Proposed validated plan:', plan.model_dump_json(indent=2))
        if isinstance(plan, models.Goal):
            print(f'The model will choose actions after each observation. Limit: {models.MAX_AMOUNT_OF_ACTIONS} actions including follow-up.')
        if input('Execute? Type YES: ').strip() != 'YES':
            print('Cancelled')
            continue
        try:
            if isinstance(plan, models.Goal):
                result = runner.execute_goal(plan, show_goal_status)
                print(f'Goal result: {result.value}')
                continue

            for action, status in runner.execute_actions(plan):
                distance_mm = None

                if status.observations is not None:
                    distance_mm = status.observations.distance_mm

                print(f'{action.action} | {status.status} | Distance (mm): {distance_mm}')
                if status.detail:
                    print(f'  {status.detail}')
        except Exception as exc:
            print('Communication error; execution may be unknown:', exc)

if __name__ == '__main__':
    main()
