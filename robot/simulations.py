SPEED_MM_PER_S = 150


class SimulatedUltrasonicSensor:
    def __init__(self, distance_mm: int = 800) -> None:
        self.distance_mm = distance_mm

    def read_distance_mm(self) -> int:
        return self.distance_mm

    def apply_movement(self, action: str, duration_s: float) -> None:
        movement_mm = round(SPEED_MM_PER_S * duration_s)
        match action:
            case 'forward':
                self.distance_mm = max(0, self.distance_mm - movement_mm)
            case 'backward':
                self.distance_mm += movement_mm


class SimulatedIMU:
    def __init__(self, is_upright: bool = True) -> None:
        self.is_upright = is_upright

    def read_is_upright(self) -> bool:
        return self.is_upright
