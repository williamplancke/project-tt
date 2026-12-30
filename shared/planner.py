import dataclasses
import json
import typing

import httpx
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
    Control actions ({', '.join(action.value for action in models.ControlAction)}) take no duration. Omit duration_s for all non-timed actions.
    If you have absolutely no clue what actions can be applied to the instruction, return {{"actions": []}}.
    The maximum amount of actions you are allowed to propose within the sequence is {models.MAX_AMOUNT_OF_ACTIONS}.
    Only extract instructions; do not claim the robot has moved.
'''

ACTION_ADAPTER = pydantic.TypeAdapter(models.RobotAction)

GOAL_SCHEMA = models.GoalProposal.model_json_schema(mode='serialization')

def goal_prompt() -> str:
    instructions = ['''Extract one supported goal. Convert quantities to the required units.
        Return {"goal": null} if the goal, required values or requested actions are unclear or unsupported.
        Use null for follow_up_plan unless the user explicitly requests actions after the goal.
        One requested follow-up means exactly one action. Preserve order and stop after the last requested action.
        Never add actions to reach the goal, reset posture, or fill the action limit.
        Omit duration_s for non-timed actions.''']

    for goal_type in typing.get_args(models.AllowedGoal) or (models.AllowedGoal,):
        for name, field in goal_type.model_fields.items():
            if field.description:
                instructions.append(f'{name}: {field.description}')

        for message, values in goal_type.examples:
            proposal = models.GoalProposal(goal=goal_type.model_validate(values))
            instructions.append(f'{message}\n{proposal.model_dump_json()}')

    return '\n'.join(instructions)


GOAL_PROMPT = goal_prompt()

NEXT_ACTION_PROMPT = f'''Choose one action that makes progress towards the goal using the current observations.
If allowed_actions is present, choose only one of those actions or stop.
Compare current observations with starting_observations for overall progress. Each recent_steps entry shows the observation before an action, oldest first.
Compare consecutive readings and the current observation to estimate the effect of each action.
Avoid repeating a sequence that returns you to the same situation without progress.
Return a single JSON action matching the schema. You will receive new observations after each action.
Reach the target within steps_remaining. Choose the duration based on observed progress and the risk of overshooting.
For {', '.join(action.value for action in models.TimedAction)}, choose a duration_s between {models.MIN_MOVEMENT_DURATION_S} and {models.MAX_MOVEMENT_DURATION_S} seconds.
For all other actions, omit duration_s. Choose stop if you cannot make safe progress.'''


@dataclasses.dataclass(frozen=True)
class RequestError:
    message: str


def request_json(prompt: str, message: str, schema: dict, *, timeout: float | None = 30) -> str | RequestError:
    messages = [
        {'role': 'system', 'content': prompt},
        {'role': 'user', 'content': message},
    ]

    with ollama.Client(timeout=timeout) as client:
        try:
            response = client.chat(
                model=config.ollama_model,
                messages=messages,
                format=schema,
                options={'temperature': 0},
                think=False,
            )
        except (ConnectionError, httpx.RequestError):
            return RequestError('Cannot connect to Ollama')
        except ollama.RequestError:
            return RequestError('No model provided')
        except ollama.ResponseError:
            return RequestError('Ollama could not fulfill the request')

    content = response.message.content
    if not content:
        return RequestError(f'Empty model response (done_reason={response.done_reason})')

    return content


def plan_from_text(message: str) -> models.RobotActionPlan | str:
    content = request_json(SYSTEM_PROMPT, message, models.RobotActionPlan.model_json_schema(), timeout=None)
    if isinstance(content, RequestError):
        return content.message

    try:
        return models.RobotActionPlan.model_validate_json(content)
    except pydantic.ValidationError as error:
        return '; '.join(item['msg'] for item in error.errors())


def goal_from_text(message: str) -> models.AllowedGoal | None:
    content = request_json(GOAL_PROMPT, message, GOAL_SCHEMA)
    if isinstance(content, RequestError):
        return None

    try:
        proposal = models.GoalProposal.model_validate_json(content, strict=True, extra='forbid')
    except pydantic.ValidationError:
        return None

    return proposal.goal


def request_action(goal: models.AllowedGoal, observations: models.Observations, steps_remaining: int, memory: models.GoalMemory | None = None) -> models.RobotAction | None:
    context = {
        'goal': goal.model_dump(exclude={'follow_up_plan'}),
        'observations': observations.model_dump(exclude_none=True),
        'steps_remaining': steps_remaining,
    }
    if goal.allowed_actions is not None:
        context['allowed_actions'] = goal.allowed_actions

    if memory is not None:
        context.update(memory.model_dump(mode='json', exclude_none=True))

    content = request_json(NEXT_ACTION_PROMPT, json.dumps(context), ACTION_ADAPTER.json_schema())
    if isinstance(content, RequestError):
        return None

    try:
        return ACTION_ADAPTER.validate_json(content, strict=True)
    except pydantic.ValidationError:
        return None
