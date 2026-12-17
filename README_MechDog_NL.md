# MechDog AI Workshop — installatie en demo starten

Met deze handleiding start je de MechDog-demo op je eigen laptop. **Begin altijd met MockRobot:** je hebt dan geen fysieke robot nodig.

## 1. Wat ga je starten?

```text
Jouw opdracht → AI-app (Ollama + Pydantic) → LavinMQ command queue
                                              ↓
                                          MockRobot
                                              ↓
                              LavinMQ status queue → AI-app
```

De AI-app vertaalt je tekst naar een gecontroleerd actieplan. **Er gebeurt niets zonder jouw expliciete bevestiging.** Later kun je `MockRobot` vervangen door `robot_bridge.py`, die via UDP met de ESP32 communiceert.

De twee queues zijn `mechdog.01.commands` en `mechdog.01.status`. LavinMQ gebruikt hiervoor de ingebouwde default exchange.

## 2. Wat heb je nodig?

- **Python 3.12** (met `py` beschikbaar in PowerShell)
- **VS Code** en een terminal (Windows PowerShell)
- **Docker Desktop**, gestart en werkend
- **Ollama**, geïnstalleerd en actief
- De map met de democode, waaronder `requirements.txt`, `docker-compose.yml`, `chatbot.py`, `mock_robot.py` en `templates/`

Open de **projectmap met de Python-bestanden** in VS Code. Voer de commando's hieronder uit in die map, niet in de bovenliggende map van een ZIP-bestand.

Controleer eventueel:

```powershell
py -3.12 --version
docker --version
ollama --version
```

Als een commando niet wordt herkend, installeer of start dan eerst het betreffende programma.

## 3. Python-omgeving voorbereiden (eenmalig)

Open een PowerShell-terminal in VS Code:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Je terminal toont normaal `(.venv)` voor de prompt. Krijg je een foutmelding over het uitvoeren van scripts? Gebruik dan voor deze PowerShell-sessie:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Alternatief: gebruik rechtstreeks `.\.venv\Scripts\python.exe` zonder te activeren.

**De volgende keer** hoef je de omgeving niet opnieuw aan te maken: activeer alleen `.venv` opnieuw.

## 4. Ollama voorbereiden en zelf een model kiezen

Zorg dat Ollama draait. **Je mag zelf kiezen welk Ollama-model je gebruikt**, zolang het model geschikt is om gestructureerde JSON volgens een schema te genereren. Kies een model dat je laptop vlot kan uitvoeren. Niet elk model volgt het gevraagde JSON-schema even betrouwbaar.

Bekijk welke modellen al geïnstalleerd zijn:

```powershell
ollama list
```

Heb je nog geen geschikt model? Download een model naar keuze (vervang `<modelnaam>` door de echte modelnaam uit de Ollama-modelbibliotheek):

```powershell
ollama pull <modelnaam>
```

Kopieer vervolgens in de projectmap het configuratievoorbeeld naar `.env`:

```powershell
Copy-Item .env.example .env
```

Open `.env` en vul bij `OLLAMA_MODEL` de **exacte naam van een geïnstalleerd model** in, inclusief tag. Bijvoorbeeld:

```dotenv
OLLAMA_MODEL=qwen3:4b
```

Dit is alleen een voorbeeld: kies gerust een ander model dat op jouw laptop werkt. Controleer de beschikbare namen met `ollama list`.

De applicatie leest `.env` automatisch bij het opstarten. Je hoeft dus **geen variabele per terminal in te stellen** en je hoeft `config.py` niet te wijzigen. Na een wijziging in `.env` moet je de chatbot of CLI opnieuw starten. Een reeds ingestelde systeem- of terminalvariabele met dezelfde naam krijgt voorrang op `.env`.

Als Ollama niet actief is, start de Ollama-app of voer (waar nodig) `ollama serve` uit in een aparte terminal.

## 5. LavinMQ starten

Zorg dat Docker Desktop draait. Start vanuit de projectmap:

```powershell
docker compose up -d
```

Controleer:

```powershell
docker compose ps
```

Open de beheerinterface: **http://localhost:15672** (standaard lokaal inloggen met: `guest` / `guest`). AMQP zelf gebruikt poort **5672**.

> Draait er al een LavinMQ-container op deze poorten? Gebruik die bestaande broker. Start niet een tweede container op dezelfde poorten.

De queues hoeven niet vooraf handmatig aangemaakt te worden; de Python-code zorgt daarvoor bij het verbinden.

## 6. Snelle controle van de Python-code

In de geactiveerde virtuele omgeving:

```powershell
python -m pytest -q
```

Dit controleert onder andere de validatieregels. **Geslaagde tests betekenen niet automatisch dat Ollama, LavinMQ of de echte robot bereikbaar zijn.**

## 7. Eerste demo: zonder echte robot

Open **twee terminals** in VS Code. Activeer in beide terminals je virtuele omgeving:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Terminal 1 — MockRobot

```powershell
python mock_robot.py
```

Laat deze terminal open. Je ziet een melding dat MockRobot gestart is en wacht op berichten.

### Terminal 2 — terminalapplicatie (CLI)

Het gekozen Ollama-model wordt automatisch uit `.env` gelezen. Start eerst de terminalapplicatie:

```powershell
python ai_cli.py
```

Voer als eerste opdracht in:

> Walk forward for 0.5 seconds

1. Bekijk het voorgestelde JSON-actieplan. Controleer of de actie en duur correct zijn.
2. Typ **exact `YES`** om het plan uit te voeren. Bevestig niet als het voorstel niet klopt.
3. Bekijk de status in de terminal en de uitvoer in de MockRobot-terminal.
4. Typ `exit` om de CLI af te sluiten.

**Verwacht resultaat:** MockRobot verwerkt het commando en de CLI toont een status zoals `acknowledged`. Er beweegt nog geen fysieke robot.

### Alternatief — webchatbot

Wil je liever een browserinterface gebruiken? Sluit eerst de CLI af met `exit` en start in terminal 2:

```powershell
uvicorn chatbot:app --host 127.0.0.1 --port 8000 --workers 1
```

Open **http://127.0.0.1:8000** in je browser en probeer dezelfde opdracht:

> Walk forward for 0.5 seconds

1. Klik op **Maak voorstel**.
2. Controleer het voorgestelde JSON-actieplan.
3. Klik op **Uitvoeren** om te bevestigen, of **Annuleren** om niets te versturen.
4. Bekijk de status op de webpagina en de uitvoer in de MockRobot-terminal.

Stop de chatbot met `Ctrl+C`.

**Start de CLI en chatbot niet tegelijkertijd:** beide zouden berichten uit dezelfde statusqueue kunnen lezen.

## 8. Testopdrachten

| Opdracht | Wat wil je onderzoeken? |
|---|---|
| `Walk forward for 0.5 seconds` | Geldige enkele actie |
| `Move forward for 0.5 seconds and backward for 0.5 seconds` | Twee opeenvolgende acties |
| `Walk forward for 10 seconds` | Ongeldige duur: afwijzen, niet inkorten |
| `Turn left for 0.5 seconds` | Niet-ondersteunde actie |
| `Walk forward` | Ontbrekende duur |

**Let op:** de LLM interpreteert tekst probabilistisch. Controleer daarom altijd het voorgestelde plan. Een numeriek geldig maar verkeerd geïnterpreteerd plan wordt niet noodzakelijk door Pydantic herkend.

### Een fout simuleren (optioneel)

Stop MockRobot met `Ctrl+C` en start hem opnieuw in terminal 1:

```powershell
$env:MOCK_MODE = 'failed'
python mock_robot.py
```

Test een opdracht. Probeer daarna de timeoutmodus:

```powershell
# Stop MockRobot eerst met Ctrl+C
$env:MOCK_MODE = 'timeout'
python mock_robot.py
```

Bij een ontbrekend statusbericht meldt de app een onzekere uitkomst (`unknown`). **Probeer een onzekere robotbeweging nooit automatisch opnieuw.** Zet de mock na de tests terug naar normaal:

```powershell
# Stop MockRobot eerst met Ctrl+C
$env:MOCK_MODE = 'ok'
python mock_robot.py
```

## 9. Verbinden met de echte MechDog 

Doe dit pas nadat de mockdemo werkt en de docent de fysieke robot veilig heeft voorbereid.

1. **Stop `mock_robot.py` volledig** (`Ctrl+C`).
2. Controleer of de ESP32 de juiste MicroPython-firmware heeft, met Wi-Fi verbonden is en een UDP-listener draait. De meegeleverde `esp32/main.py` is een **voorbeeld**: controleer de `HW_MechDog`-import en de aanroepen voor jouw firmware.
3. Achterhaal het IP-adres van de robot. Stel het in in **de terminal waarin je de bridge start**:

   ```powershell
   $env:ROBOT_IP = '192.168.0.29'  # voorbeeld: vervang door het echte IP
   python robot_bridge.py
   ```

4. Start de chatbot of CLI in een **andere terminal** zoals in stap 7.
5. Zorg voor een vrije ondergrond en een direct bereikbare fysieke stop. Begin met een korte opdracht van `0.5` seconde.

De bridge zet een gevalideerd commando om naar UDP-tekst zoals `FORWARD:0.5` of `STOP`. Een UDP-antwoord `OK` bevestigt een antwoord van de ESP32, **niet** dat sensoren de beweging gecontroleerd hebben. Een `STOP` via de gewone command queue is **geen noodstop**.

**Nooit `mock_robot.py` en `robot_bridge.py` tegelijk starten.** Het zijn alternatieve consumers van dezelfde command queue.

## 10. Veelvoorkomende problemen

| Probleem | Controle / oplossing |
|---|---|
| `python` of `py` niet gevonden | Controleer Python 3.12-installatie; open een nieuwe terminal. |
| PowerShell weigert `Activate.ps1` | Gebruik de tijdelijke `Set-ExecutionPolicy -Scope Process ...`-oplossing uit stap 3. |
| `ModuleNotFoundError` | Activeer `.venv` en voer `python -m pip install -r requirements.txt` uit. |
| Ollama/model niet beschikbaar | Controleer of Ollama draait, `ollama list` jouw gekozen model toont en `OLLAMA_MODEL` in `.env` exact die modelnaam bevat (en herstart de app). |
| Docker kan niet verbinden | Start Docker Desktop en wacht tot de engine actief is. |
| Poort 5672 of 15672 al bezet | Controleer bestaande LavinMQ-containers; start niet twee brokers. |
| Browser toont niets op poort 8000 | Controleer de Uvicorn-terminal en open exact `http://127.0.0.1:8000`. |
| Chatbot toont geen status | Controleer of **precies één** command consumer draait en LavinMQ bereikbaar is. |
| `unknown` / timeout | Controleer de uitvoerder en netwerkverbinding. Bij een echte robot: **niet blind opnieuw uitvoeren**. |
| Echte robot reageert niet | Controleer robot-IP, UDP-poort `5005`, Wi-Fi, ESP32-programma en firmwarecompatibiliteit. |

## 11. Wat moet je onthouden?

- **Het gekozen Ollama-model** interpreteert de natuurlijke taal; **Pydantic** valideert het actieplan.
- De AI-app verstuurt pas een commando **na jouw bevestiging**.
- **LavinMQ** transporteert commands en statusberichten via twee aparte queues.
- **MockRobot of bridge** verwerkt het commandbericht — nooit beide tegelijk.
- Een timeout betekent **onzekerheid**, niet automatisch dat de robot niets gedaan heeft.
- Deze webapp is een **lokale single-user lesdemo**: start ze alleen op `127.0.0.1`, niet publiek op het netwerk.

### Afsluiten

Stop de Python-programma's met `Ctrl+C`. Als je LavinMQ niet meer nodig hebt:

```powershell
docker compose down
```

Dit stopt de container maar bewaart het Docker-volume met brokerdata.
