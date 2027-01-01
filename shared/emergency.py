import socket
import threading
import time

from shared.config import config

STOP_ATTEMPTS = 3
STOP_TIMEOUT_S = 0.5
STOP_PAUSE_S = 0.2

STOP_REQUESTED = threading.Event()

def send_stop() -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_socket:
            udp_socket.settimeout(STOP_TIMEOUT_S)
            udp_socket.connect((config.robot_ip, config.robot_udp_port))
            udp_socket.send(b'STOP')

            return udp_socket.recv(128).strip().upper() == b'OK:STOP'
    except OSError:
        return False

def emergency_stop() -> bool:
    STOP_REQUESTED.set()
    confirmed = False

    for _ in range(STOP_ATTEMPTS):
        confirmed = send_stop() or confirmed
        time.sleep(STOP_PAUSE_S)

    return confirmed
