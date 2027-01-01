import argparse

import irsim
import matplotlib.pyplot as plt

import experiments.ir_sim.demo as demo
import experiments.ir_sim.simulation as simulation
import robot.mock as mock


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--headless', action='store_true', help='Run without a window or real-time delays')
    args = parser.parse_args()
    plt.rcParams['toolbar'] = 'None'
    env = irsim.make(str(demo.ROOM), headless=args.headless, log_level='ERROR')
    try:
        experiment = demo.Experiment(env)
        if args.headless:
            mock.run(simulation.IRSimulation(experiment))
            return

        env.display = False
        window = demo.Window(experiment, manual=False)
        window.fig.show()
        with window.fig.canvas.callbacks.blocked(signal='key_release_event'):
            mock.run(simulation.IRSimulation(experiment, window), poll=window.poll)
    finally:
        env.end()


if __name__ == '__main__':
    main()
