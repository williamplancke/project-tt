import logging
import enum

import pydantic_settings as ps
import pydantic as p

# Great default host
RABBITMQ_DEFAULT_HOST = '%2F'

class MockMode(str, enum.Enum):
    OK = 'ok'
    FAILED = 'failed'
    TIMEOUT = 'timeout'

class Config(ps.BaseSettings):
    model_config = ps.SettingsConfigDict(env_file='.env')
    
    amqp_url: str = f'amqp://guest:guest@127.0.0.1:5672/{RABBITMQ_DEFAULT_HOST}'
    ollama_model: str = 'qwen3.5:9b'
    robot_id: str = '01'
    robot_ip: str = '192.168.0.29'
    robot_udp_port: int = p.Field(default=5005, ge=0, le=65_535)
    udp_timeout_s: float = p.Field(default=12, ge=1)
    status_timeout_s: float = p.Field(default=15, ge=1)
    command_max_age_s: float = p.Field(default=10, ge=1)
    max_clock_skew_s: float = p.Field(default=2, ge=0)
    mock_mode: MockMode = MockMode.OK
    proposal_lifetime_s: int = p.Field(default=120, ge=1)
    
    @property
    def command_queue(self) -> str:
        return f'mechdog.{self.robot_id}.commands'

    @property
    def status_queue(self) -> str:
        return f'mechdog.{self.robot_id}.status'

try:
    # Use default= in Field to avoid an error here or init=False for no value
    # https://github.com/pydantic/pydantic/issues/3753
    config = Config()
except p.ValidationError:
    logging.critical('Invalid configuration', exc_info=True)
    
    raise SystemExit(1)
