import time

import experiments.ir_sim.demo as demo
import robot.simulations as simulations
import shared.models as models


class IRSimulation:
    def __init__(self, experiment: demo.Experiment, window: demo.Window | None = None) -> None:
        self.experiment = experiment
        self.window = window
        self.imu = simulations.SimulatedIMU()

    def apply_movement(self, action: str, duration_s: float) -> bool:
        if action not in demo.MOVEMENTS or self.experiment.env.robot.collision:
            return False

        self.experiment.start_movement(action, duration_s)
        while self.experiment.command:
            self.experiment.step()
            if self.window is not None:
                self.window.draw()
                if not self.window.poll():
                    return False

                time.sleep(self.experiment.env.step_time)

        return not self.experiment.env.robot.collision

    def read_observations(self) -> models.Observations:
        env = self.experiment.env
        _, _, angle = env.get_robot_state().flatten()

        return models.Observations(
            distance_mm=demo.distance_mm(env),
            is_upright=self.imu.read_is_upright(),
            heading_deg=demo.heading_deg(angle),
        )
