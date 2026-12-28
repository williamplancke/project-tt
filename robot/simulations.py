class SimulatedUltrasonicSensor:
    def __init__(self, distance_mm: int = 800) -> None:
        self.distance_mm = distance_mm

    def read_distance_mm(self) -> int:
        return self.distance_mm
