import robot.simulations as simulations


def test_imu_tracks_posture() -> None:
    imu = simulations.SimulatedIMU()
    assert imu.read_is_upright() is True

    imu.is_upright = False
    assert imu.read_is_upright() is False

    imu.is_upright = True
    assert imu.read_is_upright() is True
