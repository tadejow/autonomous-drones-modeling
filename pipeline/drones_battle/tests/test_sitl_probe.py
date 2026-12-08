"""SITL probe: real MAVLink heartbeats over local UDP, no simulator needed."""

from __future__ import annotations

import threading
import time

from pymavlink import mavutil

from pipeline.drones_battle.core import sitl_probe
from pipeline.drones_battle.core.config import ArenaConfig

BASE_PORT = 24550


def _config() -> ArenaConfig:
    return ArenaConfig().with_overrides(sitl={"udp_base_port": BASE_PORT, "connection_mode": "udp"})


def _send_heartbeats(port: int, sysid: int, stop: threading.Event, armed: bool = False) -> None:
    link = mavutil.mavlink_connection(f"udpout:127.0.0.1:{port}", source_system=sysid, source_component=1)
    mavlink = mavutil.mavlink
    base_mode = mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED | (mavlink.MAV_MODE_FLAG_SAFETY_ARMED if armed else 0)
    while not stop.is_set():
        # A ground station heartbeat first: the probe must skip it.
        link.mav.heartbeat_send(mavlink.MAV_TYPE_GCS, mavlink.MAV_AUTOPILOT_INVALID, 0, 0, 0)
        link.mav.heartbeat_send(mavlink.MAV_TYPE_QUADROTOR, mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA,
                                base_mode, 4, mavlink.MAV_STATE_STANDBY)  # custom mode 4 = GUIDED
        time.sleep(0.05)
    link.close()


def test_probe_reports_online_offline_and_sysid() -> None:
    config = _config()
    stop = threading.Event()
    # Drone 1 answers correctly, drone 2 answers with a wrong SysID, the others are missing.
    senders = [
        threading.Thread(target=_send_heartbeats, args=(BASE_PORT, 1, stop, True), daemon=True),
        threading.Thread(target=_send_heartbeats, args=(BASE_PORT + 10, 7, stop), daemon=True),
    ]
    for sender in senders:
        sender.start()
    try:
        links = sitl_probe.probe_drones(config, timeout_s=1.0)
    finally:
        stop.set()
    by_id = {link.drone_id: link for link in links}
    assert [link.drone_id for link in links] == [1, 2, 3, 4, 5, 6]
    assert by_id[1].online and by_id[1].armed and by_id[1].mode == "GUIDED" and not by_id[1].sysid_mismatch
    assert by_id[2].online and by_id[2].sysid == 7 and by_id[2].sysid_mismatch
    assert not any(by_id[i].online for i in (3, 4, 5, 6))
    assert by_id[4].team == "defenders"
    assert sitl_probe.summary(links).startswith("2/6 dronów odpowiada, tryb GUIDED")


def test_probe_reports_connection_errors() -> None:
    def failing(_address: str) -> None:
        raise ConnectionRefusedError("[Errno 111] Connection refused")

    links = sitl_probe.probe_drones(_config(), timeout_s=0.1, opener=failing)
    assert all(not link.online and "refused" in link.error for link in links)
    assert "brak odpowiedzi" in links[0].describe()
