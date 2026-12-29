import pydantic
import ollama

from shared.config import config
import shared.models as models

SYSTEM_PROMPT = f'''
    You extract robot actions from a user's abstract instruction.
    Return JSON matching the provided schema. 
    Allowed robot actions: {', '.join(action.value for action in models.Action)}.
    You will not receive the explicit instructions that need to be passed but rather some idea or intention.
    Provide actions that align with the spirit of instruction.
    Spelling mistakes in your instructions are intentional, do not correct them.
    Timed actions ({', '.join(action.value for action in models.TimedAction)}) 
    require a duration from {models.MIN_MOVEMENT_DURATION_S} to {models.MAX_MOVEMENT_DURATION_S} seconds; 
    choose a fitting duration within these bounds.
    Control actions ({', '.join(action.value for action in models.ControlAction)}) take no duration; use null.
    If you have absolutely no clue what actions can be applied to the instruction, return {{"actions": []}}.
    The maximum amount of actions you are allowed to propose within the sequence is {models.MAX_AMOUNT_OF_ACTIONS}.
    Only extract instructions; do not claim the robot has moved.
'''

def plan_from_text(message: str) -> models.RobotActionPlan | str:
    try:
        response = ollama.Client().chat(
            model=config.ollama_model,
            messages=[
                {'role': 'system', 'content': SYSTEM_PROMPT},
                {'role': 'user', 'content': message},
            ],
            format=models.RobotActionPlan.model_json_schema(),
            options={'temperature': 0},
            think=False,
        )        
    except ConnectionError:
        return 'Cannot connect to Ollama'
    except ollama.RequestError:
        return 'No model provided'
    except ollama.ResponseError:
        return 'Ollama could not fulfill the request'
    
    content = response.message.content
    
    if not content:
        return f'Empty model response (done_reason={response.done_reason})'
    
    try:
        return models.RobotActionPlan.model_validate_json(content)
    except pydantic.ValidationError as error:
        return '; '.join(item['msg'] for item in error.errors())
