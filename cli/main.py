from pydantic import ValidationError

import shared.runner as runner
from shared.planner import plan_from_text, explain_rejection


def main():
    print('MechDog AI CLI — type exit to quit')
    while True:
        message = input('\nInstruction: ').strip()
        if message.lower() in {'exit', 'quit'}:
            return
        if not message:
            continue
        try:
            plan = plan_from_text(message)
        except ValidationError as exc:
            print('REJECTED:', explain_rejection(exc))
            continue
        except Exception as exc:
            print('Planning unavailable:', exc)
            continue
        print('Proposed validated plan:', plan.model_dump_json(indent=2))
        if input('Execute? Type YES: ').strip() != 'YES':
            print('Cancelled')
            continue
        try:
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
