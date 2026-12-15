"""Wait until every SITL instance of a swarm sends a HEARTBEAT on its MAVProxy output port.

The swarm scripts start the simulators one after another and the map appears with the first one,
so on a slow machine the last drones can still be booting when the lab connects (dronekit then
fails with "wait_ready experienced a timeout"). Run before a lab:

    python -m pipeline.presentation_gifs.sitl_ready --count 8
"""
from __future__ import annotations

import argparse
import sys
import time

FIRST_PORT = 14550
PORT_STEP = 10


def ports(count: int) -> list[int]:
    """MAVProxy --out ports of the swarm scripts: 14550, 14560, ..."""
    return [FIRST_PORT + PORT_STEP * i for i in range(count)]


def wait_heartbeat(port: int, timeout_s: float) -> bool:
    """Listen on udp:127.0.0.1:<port> until a HEARTBEAT arrives; the socket is closed afterwards."""
    from pymavlink import mavutil

    link = mavutil.mavlink_connection(f"udpin:127.0.0.1:{port}")
    try:
        return link.wait_heartbeat(timeout=timeout_s) is not None
    finally:
        link.close()


def wait_all(count: int, timeout_s: float) -> list[int]:
    """Check the ports in order within one shared time limit; return the ports that stayed silent."""
    deadline = time.monotonic() + timeout_s
    silent = []
    for number, port in enumerate(ports(count)):
        left = max(1.0, deadline - time.monotonic())
        if wait_heartbeat(port, left):
            print(f"  dron {number}: port {port} OK", flush=True)
        else:
            print(f"  dron {number}: port {port} milczy", flush=True)
            silent.append(port)
    return silent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--count", type=int, required=True, help="liczba dronów w roju")
    parser.add_argument("--timeout", type=float, default=240.0, help="łączny limit czasu [s]")
    args = parser.parse_args()
    print(f">>> czekam na heartbeat od {args.count} dronów (do {args.timeout:.0f} s)", flush=True)
    silent = wait_all(args.count, args.timeout)
    sys.exit(1 if silent else 0)


if __name__ == "__main__":
    main()
