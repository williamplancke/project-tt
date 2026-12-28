from ollama import Client
from pydantic import ValidationError
from shared.config import config
from shared.models import (
    ALLOWED_ACTIONS, MAX_MOVEMENT_DURATION_S, MIN_MOVEMENT_DURATION_S, TIMED_MOVEMENTS,
    MAX_AMOUNT_OF_ACTIONS, ProposedPlan, RobotActionPlan, ACTION_GROUPS,
    MAX_GUARDED_DURATION_S, MAX_STOP_DISTANCE_MM, MIN_STOP_DISTANCE_MM,
)

DISTANCE_STOP_RULE = f'''For forward movement with an explicit obstacle stop distance, set stop_distance_mm to that distance in millimeters ({MIN_STOP_DISTANCE_MM}–{MAX_STOP_DISTANCE_MM}) and use a duration of at most {MAX_GUARDED_DURATION_S} seconds. This is a maximum runtime, not a guarantee of reaching the threshold. For other actions, use null. If the requested stop condition is vague or unsupported, do not replace it with unguarded movement; return {{"actions": []}}.'''

SYSTEM_PROMPT = f'''You extract robot actions from a user's request.
Return JSON matching the provided schema. Allowed robot actions: {', '.join(ALLOWED_ACTIONS)}.
Preserve requested duration EXACTLY, even if too long: NEVER clamp, shorten, or silently fix.
Map explicit left and right turns to turn_left and turn_right (e.g. "turn left" and "turn right").
If a turn has no direction, keep it as turn so validation rejects it; do not guess.
For unsupported actions (jump, dance, bark), keep the requested action name
so downstream validation can reject it. Do not invent actions or durations. Spelling mistakes in your instructions are intentional, do not correct them.
Timed movements ({', '.join(TIMED_MOVEMENTS)}) require a duration from {MIN_MOVEMENT_DURATION_S} to {MAX_MOVEMENT_DURATION_S} seconds; if unspecified, use null (validation will reject it).
Stop and named action groups take no duration; use null unless the user explicitly supplied one, which validation will reject.
{DISTANCE_STOP_RULE}
If no actions can be extracted, return {{"actions": []}}.
Only extract instructions; do not claim the robot has moved.'''

AGENT_SYSTEM_PROMPT = f'''You extract robot actions from a user's abstract instruction.
Return JSON matching the provided schema. Allowed robot actions: {', '.join(ALLOWED_ACTIONS)}.
You will not receive the explicit instructions that need to be passed but rather some idea or intention.
Provide actions that align with the spirit of instruction.
Spelling mistakes in your instructions are intentional, do not correct them.
Timed movements ({', '.join(TIMED_MOVEMENTS)}) require a duration from {MIN_MOVEMENT_DURATION_S} to {MAX_MOVEMENT_DURATION_S} seconds; choose a fitting duration within these bounds.
Stop and named action groups ({', '.join(ACTION_GROUPS)}) take no duration; use null.
{DISTANCE_STOP_RULE}
If you have absolutely no clue what actions can be applied to the instruction, return {{"actions": []}}.
The maximum amount of actions you are allowed to propose within the sequence is {MAX_AMOUNT_OF_ACTIONS}.
Only extract instructions; do not claim the robot has moved.'''

def plan_from_text(message: str) -> RobotActionPlan:
    response = Client().chat(
        model=config.ollama_model,
        messages=[{'role': 'system', 'content': AGENT_SYSTEM_PROMPT},
                  {'role': 'user', 'content': message}],
        format=ProposedPlan.model_json_schema(),
        options={'temperature': 0},
        think=False,
    )
    
    proposed = ProposedPlan.model_validate_json(response.message.content)
    # Separate extraction from strict executable validation.
    return RobotActionPlan.model_validate(proposed.model_dump())

def explain_rejection(error: ValidationError) -> str:
    return '; '.join(item['msg'] for item in error.errors())
