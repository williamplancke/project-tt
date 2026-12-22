"""FastAPI chatbot. Single-user local demo; do not expose to the internet."""
import json
from html import escape
from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse
from pydantic import ValidationError
from shared.planner import plan_from_text, explain_rejection
from shared.proposal_store import save_proposal, take_proposal, cancel_proposal, EXECUTION_LOCK
from shared.runner import execute_plan

app = FastAPI(title="MechDog AI Chatbot")


def render_page(content: str):
    with open("web-app/templates/index.html", encoding="utf-8") as template_file:
        template = template_file.read()
    return HTMLResponse(template.replace("{{CONTENT}}", content))


def instruction_form():
    return ('<form action="/propose" method="post"><label for="message">Robotopdracht</label>'
            '<textarea id="message" name="message" maxlength="500" rows="3" required '
            'placeholder="Loop 0.5 seconden vooruit"></textarea>'
            '<button type="submit">Maak voorstel</button></form>')


def proposal_html(message: str, plan, token: str):
    return ('<h2>Voorstel — nog niet uitgevoerd</h2><p>' + escape(message) + '</p><pre>'
            + escape(plan.model_dump_json(indent=2)) + '</pre>'
            + '<form action="/execute" method="post"><input type="hidden" name="token" value="'
            + token + '"><button type="submit">Uitvoeren</button></form>'
            + '<form action="/cancel" method="post"><input type="hidden" name="token" value="'
            + token + '"><button type="submit" class="cancel">Annuleren</button></form>')


@app.get("/", response_class=HTMLResponse)
def home():
    return render_page(instruction_form())


@app.post("/propose", response_class=HTMLResponse)
def propose(message: str = Form(...)):
    if not message.strip() or len(message) > 500:
        return render_page('<p class="error">Ongeldige opdracht.</p>' + instruction_form())
    try:
        plan = plan_from_text(message)
    except ValidationError as error:
        return render_page('<p class="error">Afgewezen: ' + escape(explain_rejection(error))
                           + '</p>' + instruction_form())
    except Exception:
        return render_page('<p class="error">LLM niet beschikbaar. Controleer Ollama.</p>'
                           + instruction_form())
    token = save_proposal(plan)
    return render_page(proposal_html(message, plan, token))


@app.post("/cancel", response_class=HTMLResponse)
def cancel(token: str = Form(...)):
    cancel_proposal(token)
    return render_page('<p>Geannuleerd: niets verstuurd.</p>' + instruction_form())


@app.post("/execute", response_class=HTMLResponse)
def execute(token: str = Form(...)):
    plan = take_proposal(token)
    if plan is None:
        return render_page('<p class="error">Voorstel verlopen of al gebruikt.</p>'
                           + instruction_form())
    if not EXECUTION_LOCK.acquire(blocking=False):
        return render_page('<p class="error">Robot bezig; voorstel niet uitgevoerd.</p>'
                           + instruction_form())
    try:
        results = execute_plan(plan)
        output = escape(json.dumps(results, indent=2, ensure_ascii=False))
        return render_page('<h2>Robotstatus</h2><pre>' + output + '</pre>'
                           '<p>Een ACK is geen fysieke sensorverificatie.</p>' + instruction_form())
    except Exception:
        return render_page('<p class="error">Communicatie onzeker: controleer robot; niet opnieuw proberen.</p>'
                           + instruction_form())
    finally:
        EXECUTION_LOCK.release()
