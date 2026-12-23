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
    # TODO
    mock_mode: str = 'ok'
    proposal_lifetime_s: int = p.Field(120, ge=1)
    
    @property
    def command_queue(self) -> str:
        return f'mechdog.{self.robot_id}.commands'

    @property
    def status_queue(self) -> str:
        return f'mechdog.{self.robot_id}.status'
    
    class Config:
        env_file = '.env'
