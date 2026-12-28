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
    # Hiwonder's MechDog ranging example uses I2C bus 1; the driver returns cm.
    bus = Hiwonder_IIC.IIC(1)
    sonar = Hiwonder_IIC.I2CSonar(bus)

    for sample in range(1, SAMPLE_COUNT + 1):
        distance_cm = sonar.getDistance()
        if type(distance_cm) not in (int, float) or not 0.1 <= distance_cm <= 400:
            print(f'{sample}: No valid distance reading (raw: {distance_cm} cm)')
        else:
            print(f'{sample}: {int(distance_cm * 10)} mm')
        time.sleep_ms(SAMPLE_INTERVAL_MS)


if __name__ == '__main__':
    main()
