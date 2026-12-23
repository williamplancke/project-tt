import os

import pydantic_settings as ps
import pydantic as p

class Config(ps.BaseSettings):
    # TODO
    amqp_url: str = 'amqp://guest:guest@127.0.0.1:5672/%2F'
    ollama_model: str
    robot_id: str = '01'
    robot_ip: str = '192.168.0.29'
    robot_udp_port: int = p.Field(5005, ge=0, le=65_535)
    udp_timeout_s: float = p.Field(12, ge=1)
    status_timeout_s: float = p.Field(15, ge=1)
    command_max_age_s: float = p.Field(10, ge=1)
    
    @property
    def command_queue(self) -> str:
        return f'mechdog.{self.robot_id}.commands'

    @property
    def status_queue(self) -> str:
        return f'mechdog.{self.robot_id}.status'
    
    class Config:
        env_file = '.env'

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
