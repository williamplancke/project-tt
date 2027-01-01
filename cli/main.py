import shared.emergency as emergency
import shared.models as models
import shared.planner as planner
import shared.runner as runner

def show_status(action: str, status: models.RobotStatus) -> None:
    distance_mm = None
    upright = None
    if status.observations is not None:
        distance_mm = status.observations.distance_mm
        upright = status.observations.is_upright

    line = f'{action} | {status.status.value} | Distance (mm): {distance_mm} | Upright: {upright}'
    if status.observations is not None and status.observations.heading_deg is not None: # For now only accesible for the IR_SIM robot mock
        line += f' | Heading: {status.observations.heading_deg}°'

    print(line)
    if status.detail:
        print(f'  {status.detail}')


def stop_robot() -> None:
    if emergency.emergency_stop():
        print('EMERGENCY STOP: confirmed by the robot')

        return

    print('EMERGENCY STOP sent, but the robot did not confirm it')


def execute(plan: models.RobotActionPlan | models.Goal) -> None:
    emergency.STOP_REQUESTED.clear()

    if isinstance(plan, models.Goal):
        result = runner.execute_goal(plan, show_status)
        print(f'Goal result: {result.value}')

        return

    for action, status in runner.execute_actions(plan):
        show_status(action.action.value, status)


def handle_instruction(message: str) -> None:
    if message.lower() == 'stop':
        stop_robot()

        return

    if message.lower() == '/goal':
        print('Provide a goal, for example /goal Walk to within 20 cm of the wall and sit down.')

        return

    if message.lower().startswith('/goal '):
        plan = planner.goal_from_text(message.split(maxsplit=1)[1])
    else:
        plan = planner.plan_from_text(message)

    if plan is None:
        print('No goal generated. Check the instruction and Ollama availability.')

        return

    if isinstance(plan, str):
        print('REJECTED:', plan)

        return

    print('Proposed validated plan:', plan.model_dump_json(indent=2))
    if isinstance(plan, models.Goal):
        print(f'The model will choose actions after each observation. Limit: {models.MAX_AMOUNT_OF_ACTIONS} actions including follow-up.')

    if input('Execute? Type YES (case-sensitive): ').strip() != 'YES':
        print('Cancelled')

        return

    print('Press ctrl + c for an emergency stop')

    try:
        execute(plan)
    except KeyboardInterrupt:
        stop_robot()

def main() -> None:
    print('MechDog Agent (stop for an emergency stop, ctrl + c to quit, /goal <instruction> for a goal)')

    try:
        while True:
            message = input('\nInstruction: ').strip()
            if message.lower() in {'exit', 'quit'}:
                return

            if message:
                handle_instruction(message)
    except KeyboardInterrupt:
        pass

if __name__ == '__main__':
    main()
