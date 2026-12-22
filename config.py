"""Central configuration: environment-dependent values live here."""
import os
from dotenv import load_dotenv

# Load project .env before reading any configuration values.
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

AMQP_URL = os.getenv("AMQP_URL", "amqp://guest:guest@127.0.0.1:5672/%2F")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "").strip()
ROBOT_ID = os.getenv("ROBOT_ID", "01")
ROBOT_IP = os.getenv("ROBOT_IP", "192.168.0.29")
ROBOT_UDP_PORT = int(os.getenv("ROBOT_UDP_PORT", "5005"))
# Allow the ESP32's 10-second action-group deadline plus transport overhead.
UDP_TIMEOUT_SECONDS = float(os.getenv("UDP_TIMEOUT_SECONDS", "12"))
STATUS_TIMEOUT_SECONDS = float(os.getenv("STATUS_TIMEOUT_SECONDS", "15"))
COMMAND_MAX_AGE_SECONDS = int(os.getenv("COMMAND_MAX_AGE_SECONDS", "10"))
COMMAND_QUEUE = f"mechdog.{ROBOT_ID}.commands"
STATUS_QUEUE = f"mechdog.{ROBOT_ID}.status"
MOCK_MODE = os.getenv("MOCK_MODE", "ok")
PROPOSAL_LIFETIME_SECONDS = int(os.getenv("PROPOSAL_LIFETIME_SECONDS", "120"))
