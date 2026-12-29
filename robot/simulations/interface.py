import typing

import shared.models as models


class Simulation(typing.Protocol):
    def apply_movement(self, action: str, duration_s: float) -> bool:
        ...

    def read_observations(self) -> models.Observations:
        ...
