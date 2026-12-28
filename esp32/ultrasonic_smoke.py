'''Stationary hardware smoke test for the MechDog ultrasonic eyes.

Run this file in the Hiwonder Python Editor with main.py stopped. Place a
flat target about 20 cm in front of the eyes, then repeat at about 40 cm.
The serial readings should be around 200 mm and 400 mm, respectively.
This script does not use Wi-Fi or send motor commands.
'''

import time

import Hiwonder_IIC

SAMPLE_COUNT = 20
SAMPLE_INTERVAL_MS = 250


def main() -> None:
    # Hiwonder's MechDog ultrasonic ranging example uses I2C bus 1 and mm.
    bus = Hiwonder_IIC.IIC(1)
    sonar = Hiwonder_IIC.I2CSonar(bus)

    for sample in range(1, SAMPLE_COUNT + 1):
        distance_mm = sonar.getDistance()
        if distance_mm is None or distance_mm <= 0:
            print(f'{sample}: No valid distance reading')
        else:
            print(f'{sample}: {distance_mm} mm')
        time.sleep_ms(SAMPLE_INTERVAL_MS)


if __name__ == '__main__':
    main()
