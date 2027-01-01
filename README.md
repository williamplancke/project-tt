# Doggy agent
## Installation
*The following instructions are for Windows*

1. Install [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
2. Install [Ollama](https://docs.ollama.com/windows)
3. Install the latest [Python install manager](https://www.python.org/downloads/)
4. Install python 3.15: `py install 3.15`
5. Create a new virtual environment: `py -3.15 -m venv venv`
6. Activate the environment: `.\venv\Scripts\Activate.ps1`
7. Install project dependencies: `pip install -r .\requirements.txt`
8. Make a copy of `.env.example` and name it `.env`

### Optional 2D simulation (IR-SIM)

Skip this step for the 1D mock or physical robot. Run both commands once to install IR-SIM in its own environment.


```powershell
py -3.15 -m venv experiments/ir_sim/.venv
.\experiments\ir_sim\.venv\Scripts\python.exe -m pip install -r experiments/ir_sim/requirements.txt
```
Is kept in a seperate venv because of its size proportion. 

## Running

Start LavinMQ with `docker compose up -d`. Open two terminals in the project root.

**Terminal 1** - Start only one robot.

- 1D mock: `.\venv\Scripts\python.exe -m robot.mock`
- 2D mock: `.\experiments\ir_sim\.venv\Scripts\python.exe -m experiments.ir_sim.main`
- Bridge: `.\venv\Scripts\python.exe -m robot.bridge`

**Terminal 2** - Activate `.\venv\Scripts\Activate.ps1` and start either interface.

- CLI: `python -m cli.main`
- Web app: `uvicorn gui.main:app --host 127.0.0.1 --port 8000`

With either mock, use `/goal` in the CLI to let the agent choose each movement based on sensor feedback.

```text
/goal Walk towards the wall until you are 20 cm away, then sit down.
```

## Troubleshooting
### UDP timeout / robot does not move

A UDP timeout means the bridge received no reply. It does not establish whether the robot executed the command. Do not retry a movement to test connectivity.

1. Set `SSID` and `PASSWORD` in `esp32/main.py` for your test network. Upload it as `main.py` on the ESP32 and reboot it. The serial console should show `Connected! Robot IP: ...` and `Listening on UDP port 5005`. If either line is missing, check the serial console for a startup error (including missing Hiwonder libraries or a Wi-Fi failure).
2. Set `ROBOT_IP` in the PC's `.env` to the IP printed by the ESP32, and `ROBOT_UDP_PORT=5005` to match the firmware. Make sure the PC can reach the ESP32 on the local network; guest Wi-Fi or phone hotspots may isolate devices.
3. Run `python robot_bridge.py --check`. This sends only `PING`; it does not use RabbitMQ or move the robot. `OK:PING` confirms the UDP round trip. If it times out, check whether `Received: PING` appears in the serial console. If it does not, check the IP, port, and network path to the robot. If it does, check for a firmware error or a blocked reply path. `ERROR:INVALID_COMMAND` can mean the board is still running older firmware.
4. If the check passes, restart `python robot_bridge.py` to pick up any `.env` changes, with `mock_robot.py` stopped. For any subsequent supervised movement test, keep the robot clear of people and obstacles. If the ESP32 logs `Executing: FORWARD:1.0` and replies OK but the robot stays still, check servo power and the MechDog controller connection; the reply confirms software execution, not physical movement.

## Assignment
De hond begrijpt vrije menselijke taal en werkt een opdracht af als agent: plannen,
uitvoeren, waarnemen en bijsturen. Dit bouwt verder op het oude Command Center, dat
elke zin in één keer omzette naar een vaste reeks acties.  

**Hond:** Ultimate-kit 2.  

### Niveau 1 – Van zin naar acties (vertrekpunt: het lesvoorbeeld)
- "Doggy, het is hier te druk, zoek wat rust op." → `[WALK_BACKWARD 2 m, LIE_DOWN]`  
- "Geef een showtje voor deze mensen!" → `[HAPPY_DANCE, BARK, BOW]`  

Het lesvoorbeeld doet dit al. Breid het uit, zodat de hond alleen bestaande acties uitvoert,
binnen zinnige grenzen. Het zwaartepunt van deze opdracht ligt op niveau 2.  

### Niveau 2 – Agent met waarneming
De hond meldt al wanneer een actie klaar is. Breid dat antwoord eerst uit met wat hij
waarneemt. Geef de agent daarna naast acties ook manieren om waar te nemen,
bijvoorbeeld:
- hoe ver het dichtstbijzijnde obstakel is;
- wat de camera ziet;
- of de hond nog rechtop staat.  

Voorbeeldopdracht: "Loop vooruit tot je bijna tegen de muur staat en ga dan zitten." De
agent moet herhaaldelijk meten en beslissen. Er is een maximum aantal stappen en een
duidelijke stopvoorwaarde.

### Niveau 3 – De hond als MCP-server (uitbreiding)
Bouw een MCP-server die de acties en sensoren van de hond als tools aanbiedt. Elke
MCP-client (bv. Claude Desktop of een eigen client) kan de hond dan besturen.

### Minimum (moet werken)
- Niveau 1 met minstens 10 acties.
- Een testset van minstens 15 zinnen met de verwachte acties, waaronder
dubbelzinnige en onmogelijke opdrachten. Rapporteer de nauwkeurigheid.
- Niveau 2 met minstens 2 manieren van waarnemen.
- Een noodstop die altijd werkt.

### Uitbreidingen (kies er minstens één)
- Niveau 3 (MCP-server).
- Een klein lokaal model en een API-model vergelijken op de eigen testset.
- Bij een dubbelzinnige opdracht stelt de hond eerst een verduidelijkingsvraag.

### Valkuilen
- Het LLM verzint acties die niet bestaan: dwing een strikte enum af.
- Een agent zonder limiet blijft doorgaan: begrens het aantal stappen en laat de agent
bevestiging vragen na N acties.
- "2 meter" is geen echte afstand voor deze hond: zet het om naar gekalibreerde
gangtijd.

**Tip:** breid de MockRobot uit met nepwaarden voor de sensoren (bv. "muur op 10 cm"). Zo
test je de lus van de agent met situaties die je zelf kiest en kunt herhalen, zonder dat de
hond telkens moet lopen.
