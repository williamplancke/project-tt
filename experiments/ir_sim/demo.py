import argparse
import math
import pathlib

import irsim
import matplotlib.backend_bases as backend
import matplotlib.pyplot as plt


ROOM = pathlib.Path(__file__).with_name('room.yaml')
SPEED = 0.15
TURN_RATE = math.radians(90)
TARGET_MM = 200
KEYS = {'up': 'forward', 'down': 'backward', 'left': 'turn_left', 'right': 'turn_right'}
MOVEMENTS = {
    'forward': (SPEED, 0),
    'backward': (-SPEED, 0),
    'turn_left': (0, TURN_RATE),
    'turn_right': (0, -TURN_RATE),
}


def heading_deg(angle: float) -> int:
    return round(math.degrees(angle)) % 360


def distance_mm(env: irsim.EnvBase) -> int | None:
    scan = env.get_lidar_scan()
    hits = scan['ranges'][scan['valid']]
    if not hits.size or env.robot.collision:
        return None

    return round(1000 * min(hits))


class Experiment:
    def __init__(self, env: irsim.EnvBase) -> None:
        self.env = env
        self.command = ''
        self.remaining_s = 0.0
        self.status = 'Ready'

    def start_movement(self, action: str, duration_s: float) -> None:
        self.command = action
        self.remaining_s = duration_s
        self.status = action.replace('_', ' ').capitalize()

    def start(self, key: str) -> None:
        if key == 'r':
            self.env.reset()
            self.command = ''
            self.status = 'Ready'
            return

        if self.env.robot.collision:
            return

        match key:
            case ' ':
                self.command = ''
                self.status = 'Stopped'
            case 'enter':
                self.command = key
                self.status = 'Approaching'
            case 'up' | 'down' | 'left' | 'right':
                self.start_movement(KEYS[key], 1.0)

    def step(self) -> None:
        if not self.command:
            return

        if self.command == 'enter':
            distance = distance_mm(self.env)
            if distance is None or distance <= TARGET_MM:
                self.command = ''
                self.status = 'No reading' if distance is None else f'Within {TARGET_MM} mm'
                return

            self.env.step([SPEED, 0])
        else:
            speed, turn = MOVEMENTS[self.command]
            fraction = min(1.0, self.remaining_s / self.env.step_time)
            self.env.step([speed * fraction, turn * fraction])
            self.remaining_s -= self.env.step_time
            if self.remaining_s < 1e-9:
                self.command = ''
                self.status = 'Ready'

        if self.env.robot.collision:
            self.command = ''
            self.status = 'Contact · R to reset'


class Window:
    def __init__(self, experiment: Experiment, manual: bool = True) -> None:
        self.sim = experiment
        self.manual = manual
        self.fig = plt.gcf()
        self.fig.canvas.manager.set_window_title('MechDog  |  IR-SIM')
        self.fig.set_facecolor('#f4f7fa')
        self.fig.subplots_adjust(left=0.07, right=0.75, bottom=0.13, top=0.89)
        ax = self.fig.gca()
        ax.set_axisbelow(True)
        ax.grid(color='#e5ebf1', linewidth=0.8)
        ax.tick_params(colors='#536984', length=0, pad=6)
        ax.spines[:].set_visible(False)
        self.fig.text(0.07, 0.925, 'MechDog   /   2D navigation', fontsize=18, weight='bold', color='#20354e')
        self.fig.text(0.75, 0.925, 'IR-SIM', ha='right', color='#536984', weight='bold')
        self.fig.text(0.79, 0.85, 'FORWARD RANGE', color='#bb4b15', weight='bold')
        self.range_text = self.fig.text(0.79, 0.775, '', fontsize=24, weight='bold', color='#20354e')
        self.state_text = self.fig.text(0.79, 0.71, '', color='#007f74', fontsize=12, weight='bold')
        self.fig.text(0.79, 0.60, 'SIMULATED POSE', color='#536984', weight='bold')
        self.pose_text = self.fig.text(0.79, 0.50, '', linespacing=1.6, color='#334d66', fontsize=11)
        if manual:
            self.fig.text(0.79, 0.40, 'CONTROLS', color='#536984', weight='bold')
            keys = 'Enter\n↑  ↓\n←  →\nSpace\nR'
            actions = 'Approach 20 cm\nMove 15 cm\nTurn 90°\nStop\nReset'
            self.fig.text(0.79, 0.36, keys, va='top', linespacing=2, color='#20354e', weight='bold')
            self.fig.text(0.85, 0.36, actions, va='top', linespacing=2, color='#334d66')
        else:
            self.fig.text(0.79, 0.40, 'LAVINMQ', color='#536984', weight='bold')
            self.fig.text(0.79, 0.36, 'Control via CLI or GUI\nR   Reset when idle', va='top', linespacing=2, color='#334d66')
        self.fig.canvas.mpl_connect('key_press_event', self.key_pressed)
        self.timer = self.fig.canvas.new_timer(interval=round(1000 * self.sim.env.step_time))
        self.timer.add_callback(self.tick)
        self.draw()

    def draw(self) -> None:
        env = self.sim.env
        env.render()
        distance = distance_mm(env)
        x, y, angle = env.get_robot_state().flatten()
        self.range_text.set_text('—' if distance is None else f'{distance} mm')
        self.state_text.set_text(self.sim.status)
        self.pose_text.set_text(f'X {x:.2f} m    Y {y:.2f} m\nHeading  {heading_deg(angle)}°')
        self.fig.canvas.draw_idle()

    def key_pressed(self, event: backend.KeyEvent) -> None:
        if not self.manual and (event.key != 'r' or self.sim.command):
            return

        if event.key:
            self.sim.start(event.key)
            self.draw()

    def poll(self) -> bool:
        self.fig.canvas.flush_events()

        return plt.fignum_exists(self.fig.number)

    def tick(self) -> None:
        if self.sim.command:
            self.sim.step()
            self.draw()


def check(sim: Experiment) -> None:
    env = sim.env
    assert distance_mm(env) == 800
    for key, expected in [('up', 650), ('down', 800), ('right', 450), ('left', 800), ('enter', 200)]:
        sim.start(key)
        for _ in range(100):
            if not sim.command:
                break
            sim.step()

        print(f'{key} -> {distance_mm(env)} mm')
        assert not sim.command and distance_mm(env) == expected

    for _ in range(2):
        sim.start('up')
        for _ in range(20):
            sim.step()

    assert env.robot.collision and not sim.command
    sim.start('r')
    assert not env.robot.collision and distance_mm(env) == 800
    print('Collision and reset passed')


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true', help='Verify the example room without opening a window')
    args = parser.parse_args()
    plt.rcParams['toolbar'] = 'None'
    env = irsim.make(str(ROOM), headless=args.check, log_level='ERROR')
    try:
        sim = Experiment(env)
        if args.check:
            check(sim)
            return

        env.display = False
        window = Window(sim)
        window.timer.start()
        with window.fig.canvas.callbacks.blocked(signal='key_release_event'):
            plt.show(block=True)
    finally:
        env.end()


if __name__ == '__main__':
    main()
