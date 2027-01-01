# This is just...
import html
import json
import uuid

import fastapi as fa

import shared.emergency as emergency
import shared.proposal_store as ps
import shared.planner as planner
import shared.runner as runner

# TODO use Flask instead
app = fa.FastAPI(title='MechDog AI Chatbot')

def render_page(content: str):
    with open('gui/templates/index.html', encoding='utf-8') as template_file:
        template = template_file.read()
        
    return fa.responses.HTMLResponse(template.replace('{{CONTENT}}', content))

def instruction_form() -> str:
    return '''
        <form action="/propose" method="post">
            <label for="message">Robotopdracht</label>
            <textarea 
                id="message" 
                name="message" 
                maxlength="500" 
                rows="3" 
                required 
                placeholder="Loop 0.5 seconden vooruit"
            >
            </textarea>
            <button type="submit">Maak voorstel</button>
        </form>
        '''

def proposal_html(message: str, plan, token: str) -> str:
    return f'''
        <h2>Voorstel — nog niet uitgevoerd</h2><p>{html.escape(message)}</p>
        <pre>{html.escape(plan.model_dump_json(indent=2))}</pre>
        <form action="/execute" method="post">
            <input type="hidden" name="token" value="{token}">
            <button type="submit">Uitvoeren</button>
        </form>
        <form action="/cancel" method="post">
            <input type="hidden" name="token" value="{token}">
            <button type="submit" class="cancel">Annuleren</button>
        </form>
        '''

@app.get('/', response_class=fa.responses.HTMLResponse)
def home():
    return render_page(instruction_form())

@app.post('/propose', response_class=fa.responses.HTMLResponse)
def propose(message: str = fa.Form(...)):
    if not message.strip() or len(message) > 500:
        return render_page(f'<p class="error">Ongeldige opdracht.</p>{instruction_form()}')
    
    plan = planner.plan_from_text(message)
    
    if isinstance(plan, str):
        return render_page(
            f'''
            <p class="error">
                Afgewezen: {html.escape(plan)}
            </p>
            {instruction_form()}
            '''
        )
        
    token = ps.save_proposal(plan)
    
    return render_page(proposal_html(message, plan, str(token)))

@app.post('/cancel', response_class=fa.responses.HTMLResponse)
def cancel(token: str = fa.Form(...)):
    ps.cancel_proposal(uuid.UUID(token))
    
    return render_page(f'<p>Geannuleerd: niets verstuurd.</p>{instruction_form()}')

@app.post('/stop', response_class=fa.responses.HTMLResponse)
def stop():
    if emergency.emergency_stop():
        return render_page(f'<p>Noodstop: De hond bevestigt dat hij gestopt is.</p>{instruction_form()}')

    return render_page(
        f'<p class="error">Noodstop verstuurd, maar geen bevestiging van de hond.</p>{instruction_form()}'
    )

@app.post('/execute', response_class=fa.responses.HTMLResponse)
def execute(token: str = fa.Form(...)):
    plan = ps.take_proposal(uuid.UUID(token))
    
    if plan is None:
        return render_page(
            f'<p class="error">Voorstel verlopen of al gebruikt.</p>{instruction_form()}'
        )
        
    with ps.try_execution_lock() as acquired:
        if not acquired:
            return render_page(
                f'<p class="error">Robot bezig; voorstel niet uitgevoerd.</p>{instruction_form()}'
            )
    
        emergency.STOP_REQUESTED.clear()
        results = runner.execute_plan(plan)
        output = html.escape(json.dumps([status.model_dump(mode='json') for status in results], indent=2, ensure_ascii=False))
        
        return render_page(
            f'''
            <h2>Robotstatus</h2>
            <pre>{output}</pre>
            <p>Een ACK is geen fysieke sensorverificatie.</p>
            {instruction_form()}
            '''
        )
