from ollama import Client
from pydantic import ValidationError
from config import OLLAMA_MODEL
from models import ProposedPlan, RobotActionPlan

SYSTEM_PROMPT = '''You extract robot actions from a user's request.
Return JSON matching the provided schema. Allowed robot actions: forward, backward, stop, left_foot_kick, right_foot_kick,
stand_four_legs, sit_dowm, go_prone, stand_two_legs, handshake, scrape_a_bow, nodding_motion, boxing, stretch_oneself,
pee, press_up, rotation_pitch, rotation_roll.
Preserve requested duration EXACTLY, even if too long: NEVER clamp, shorten, or silently fix.
For unsupported actions (turn, jump, dance, bark), keep the requested action name
so downstream validation can reject it. Do not invent actions or durations. Spelling mistakes in your instructions are intentional, do not correct them.
Forward and backward require a duration from 0.1 to 1.0 seconds; if unspecified, use null (validation will reject it).
Stop and named action groups take no duration; use null unless the user explicitly supplied one, which validation will reject.
If no actions can be extracted, return {"actions": []}.
Only extract instructions; do not claim the robot has moved.'''

def plan_from_text(message: str) -> RobotActionPlan:
    if not OLLAMA_MODEL:
        raise ValueError("OLLAMA_MODEL ontbreekt. Kopieer .env.example naar .env en vul de naam van een geïnstalleerd Ollama-model in.")
    response = Client().chat(
        model=OLLAMA_MODEL,
        messages=[{'role': 'system', 'content': SYSTEM_PROMPT},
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
