import shared.planner as planner
import shared.runner as runner

def main():
    print('MechDog AI CLI — type exit to quit')
    
    try:
        while True:
            message = input('\nInstruction: ').strip()
            
            if message.lower() in ('exit', 'quit'):
                break
            
            if message != '':
                try:
                    plan = planner.plan_from_text(message)
                    
                    if isinstance(plan, str):
                        print('REJECTED:', plan)
                    else:
                        print('Proposed validated plan:', plan.model_dump_json(indent=2))
                        
                        if input('Execute? Type YES (case-sensitive): ').strip() == 'YES':
                            try:
                                for result in runner.execute_plan(plan):
                                    print(result)
                            # TODO catch specific cases to avoid trapping KeyboardInterrupt here
                            except Exception as exc:
                                print('Communication error; execution may be unknown:', exc)
                        else:
                            print('Cancelled')
                except Exception as exc:
                    print('Planning unavailable:', exc)
    except KeyboardInterrupt:
        pass

if __name__ == '__main__':
    main()
