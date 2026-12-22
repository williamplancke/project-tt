from pydantic import ValidationError
from shared.planner import plan_from_text, explain_rejection
from shared.runner import execute_plan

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
            for result in execute_plan(plan):
                print(result)
        except Exception as exc:
            print('Communication error; execution may be unknown:', exc)

if __name__ == '__main__':
    main()
