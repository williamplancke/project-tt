import shared.planner as planner
import shared.runner as runner

def main():
    print('MechDog Agent (type exit to quit)')
    
    try:
        while True:
            if (message := input('\nInstruction: ').strip()) != '':
                plan_or_error = planner.plan_from_text(message)
                
                if isinstance(plan_or_error, str):
                    error = plan_or_error
                    print('REJECTED:', error)
                else:
                    plan = plan_or_error
                    print('Proposed validated plan:', plan.model_dump_json(indent=2))
                    
                    if input('Execute? Type YES (case-sensitive): ').strip() == 'YES':
                        for result in runner.execute_plan(plan):
                            print(result)
                    else:
                        print('Cancelled')
    except KeyboardInterrupt:
        pass

if __name__ == '__main__':
    main()
