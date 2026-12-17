# MechDog AI Workshop — setup and running the demo

This guide helps you run the MechDog demo on your own laptop. **Always start with MockRobot:** you do not need a physical robot.

## 1. What will you run?

```text
Your instruction → AI app (Ollama + Pydantic) → LavinMQ command queue
                                                  ↓
                                               MockRobot
                                                  ↓
                                    LavinMQ status queue → AI app
```

The AI app converts your text into a validated action plan. **Nothing happens without your explicit confirmation.** Later, you can replace `MockRobot` with `robot_bridge.py`, which communicates with the ESP32 over UDP.

The two queues are `mechdog.01.commands` and `mechdog.01.status`. LavinMQ uses its built-in default exchange for these queues.

## 2. Prerequisites

- **Python 3.12** (`py` available in PowerShell)
- **VS Code** and a terminal (Windows PowerShell)
- **Docker Desktop**, installed and running
- **Ollama**, installed and running
- The demo project folder, including `requirements.txt`, `docker-compose.yml`, `chatbot.py`, `mock_robot.py`, and `templates/`

Open the **project folder containing the Python files** in VS Code. Run the commands below from that folder, not from a parent folder containing a ZIP file.

Check if needed:

```powershell
py -3.12 --version
docker --version
ollama --version
```

If a command is not recognized, install or start the corresponding program first.

## 3. Prepare the Python environment (once)

Open a PowerShell terminal in VS Code:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Your terminal should display `(.venv)` in the prompt. If PowerShell blocks script execution, run this for the current session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Alternatively, run ` .\.venv\Scripts\python.exe` directly without activating the environment.

**Next time**, you do not need to recreate the environment; simply activate `.venv` again.

## 4. Prepare Ollama and choose your own model

Make sure Ollama is running. **You may choose which Ollama model to use**, provided it can generate structured JSON that follows a schema. Choose a model that runs comfortably on your laptop. Not all models follow the requested JSON schema equally reliably.

List installed models:

```powershell
ollama list
```

If you do not have a suitable model yet, download one of your choice (replace `<model-name>` with an actual name from the Ollama model library):

```powershell
ollama pull <model-name>
```

Copy the sample configuration file to `.env` in the project folder:

```powershell
Copy-Item .env.example .env
```

Open `.env` and set `OLLAMA_MODEL` to the **exact name of an installed model**, including its tag. For example:

```dotenv
OLLAMA_MODEL=qwen3:4b
```

This is only an example: choose another model if you prefer. Use `ollama list` to check the available names.

The application automatically loads `.env` on startup. You do **not** need to set the model separately in each terminal or edit `config.py`. Restart the chatbot or CLI after changing `.env`. An existing system or terminal environment variable with the same name takes precedence over `.env`.

If Ollama is not running, start the Ollama application or, where needed, run `ollama serve` in a separate terminal.

## 5. Start LavinMQ

Make sure Docker Desktop is running. From the project folder, run:

```powershell
docker compose up -d
```

Check:

```powershell
docker compose ps
```

Open the management interface at **http://localhost:15672** (default local login: `guest` / `guest`). AMQP itself uses port **5672**.

> If a LavinMQ container is already using these ports, use the existing broker. Do not start a second container on the same ports.

You do not need to create the queues manually; the Python code declares them when connecting.

## 6. Quick check of the Python code

In the activated virtual environment:

```powershell
python -m pytest -q
```

This checks, among other things, the validation rules. **Passing tests does not automatically mean that Ollama, LavinMQ, or the physical robot are reachable.**

## 7. First demo: without a physical robot

Open **two terminals** in VS Code. Activate the virtual environment in both:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Terminal 1 — MockRobot

```powershell
python mock_robot.py
```

Leave this terminal open. You should see a message indicating that MockRobot has started and is waiting for messages.

### Terminal 2 — command-line application (CLI)

The selected Ollama model is loaded automatically from `.env`. **Start with the terminal application:**

```powershell
python ai_cli.py
```

Enter this first instruction:

> Walk forward for 0.5 seconds

1. Inspect the proposed JSON action plan. Check that the action and duration are correct.
2. Type **exactly `YES`** to execute the plan. Do not confirm an incorrect proposal.
3. Observe the status in the CLI and the output in the MockRobot terminal.
4. Type `exit` to close the CLI.

**Expected result:** MockRobot processes the command and the CLI displays a status such as `acknowledged`. No physical robot moves.

### Alternative — web chatbot

Prefer a browser interface? First close the CLI with `exit`, then start the chatbot in terminal 2:

```powershell
uvicorn chatbot:app --host 127.0.0.1 --port 8000 --workers 1
```

Open **http://127.0.0.1:8000** in your browser and try the same instruction:

> Walk forward for 0.5 seconds

1. Click **Maak voorstel** (Create proposal).
2. Inspect the proposed JSON action plan.
3. Click **Uitvoeren** (Execute) to confirm, or **Annuleren** (Cancel) to send nothing.
4. Observe the status on the web page and the output in the MockRobot terminal.

Stop the chatbot with `Ctrl+C`.

**Do not run the CLI and chatbot at the same time:** both could consume messages from the same status queue.

## 8. Test instructions

| Instruction | What are you testing? |
|---|---|
| `Walk forward for 0.5 seconds` | Valid single action |
| `Move forward for 0.5 seconds and backward for 0.5 seconds` | Two consecutive actions |
| `Walk forward for 10 seconds` | Invalid duration: reject, do not shorten |
| `Turn left for 0.5 seconds` | Unsupported action |
| `Walk forward` | Missing duration |

**Note:** the LLM interprets text probabilistically. Always inspect the proposed plan. A numerically valid but incorrectly interpreted plan will not necessarily be caught by Pydantic.

### Simulate a failure (optional)

Stop MockRobot with `Ctrl+C` and restart it in terminal 1:

```powershell
$env:MOCK_MODE = 'failed'
python mock_robot.py
```

Test an instruction. Then try timeout mode:

```powershell
# Stop MockRobot with Ctrl+C first
$env:MOCK_MODE = 'timeout'
python mock_robot.py
```

If no status message arrives, the app reports an uncertain outcome (`unknown`). **Never automatically retry a robot movement with an uncertain outcome.** Restore normal mock behavior after testing:

```powershell
# Stop MockRobot with Ctrl+C first
$env:MOCK_MODE = 'ok'
python mock_robot.py
```

## 9. Connect the physical MechDog

Only do this after the mock demo works and the instructor has prepared the physical robot safely.

1. **Stop `mock_robot.py` completely** (`Ctrl+C`).
2. Check that the ESP32 has the correct MicroPython firmware, is connected to Wi-Fi, and is running a UDP listener. The included `esp32/main.py` is an **example**: verify the `HW_MechDog` import and function calls for your firmware.
3. Find the robot's IP address. Set it in **the terminal where you start the bridge**:

   ```powershell
   $env:ROBOT_IP = '192.168.0.29'  # example: replace with the actual IP
   python robot_bridge.py
   ```

4. Start the CLI or chatbot in **another terminal**, as in step 7.
5. Ensure a clear floor area and an immediately accessible physical stop. Start with a short `0.5`-second instruction.

The bridge converts a validated command into UDP text such as `FORWARD:0.5` or `STOP`. A UDP `OK` response confirms a reply from the ESP32; it does **not** mean that sensors have verified the movement. A `STOP` sent via the regular command queue is **not an emergency stop**.

**Never run `mock_robot.py` and `robot_bridge.py` at the same time.** They are alternative consumers of the same command queue.

## 10. Common issues

| Problem | Check / solution |
|---|---|
| `python` or `py` not found | Check the Python 3.12 installation; open a new terminal. |
| PowerShell blocks `Activate.ps1` | Use the temporary `Set-ExecutionPolicy -Scope Process ...` workaround from step 3. |
| `ModuleNotFoundError` | Activate `.venv` and run `python -m pip install -r requirements.txt`. |
| Ollama/model unavailable | Make sure Ollama is running, `ollama list` shows your chosen model, and `OLLAMA_MODEL` in `.env` matches exactly; then restart the app. |
| Docker cannot connect | Start Docker Desktop and wait for its engine to become ready. |
| Port 5672 or 15672 already in use | Check existing LavinMQ containers; do not start two brokers. |
| Browser shows nothing on port 8000 | Check the Uvicorn terminal and open exactly `http://127.0.0.1:8000`. |
| Chatbot or CLI shows no status | Check that **exactly one** command consumer is running and LavinMQ is reachable. |
| `unknown` / timeout | Check the executor and network. With a physical robot, **do not retry blindly**. |
| Physical robot does not respond | Check robot IP, UDP port `5005`, Wi-Fi, ESP32 program, and firmware compatibility. |

## 11. Key takeaways

- **Your chosen Ollama model** interprets natural language; **Pydantic** validates the action plan.
- The AI app sends a command **only after you confirm it**.
- **LavinMQ** carries commands and status messages through two separate queues.
- **MockRobot or bridge** processes command messages — never both at once.
- A timeout means **uncertainty**, not necessarily that the robot did nothing.
- This web app is a **local single-user teaching demo**: bind it to `127.0.0.1`, not to a public network interface.

### Shut down

Stop the Python programs with `Ctrl+C`. When you no longer need LavinMQ:

```powershell
docker compose down
```

This stops the container but preserves the Docker volume containing broker data.
