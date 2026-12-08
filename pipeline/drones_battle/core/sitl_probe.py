"""Quick check which SITL drones answer, before a match connects to them.

The orchestrator connects with DroneKit and waits up to ``connect_timeout_s``
(60 s) for every vehicle. When a simulator is missing, or ``start_arena.sh`` was
started for the other format (3 vs 3 / 5 vs 5), that minute is lost and the
error says little. This module listens for one ``HEARTBEAT`` on every address
the orchestrator would use and reports, per drone, whether it answers, its
SysID, flight mode and arming state.

The probe uses the same addresses as :func:`layout.connection_string`, so it
must not run while a match is connected (in UDP mode only one socket receives
the datagrams). The GUI never runs both at once.

Command line::

    python -m pipeline.drones_battle.core.sitl_probe [--config arena_config_5v5.toml]
"""

from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Callable, Optional

from pipeline.drones_battle.core.config import ArenaConfig, load_config
from pipeline.drones_battle.core.layout import DroneSlot, connection_string, drone_slots

DEFAULT_TIMEOUT_S = 2.5
GCS_SYSTEM_ID = 255  # the same source id as MAVProxy and DroneKit


@dataclass(frozen=True)
class DroneLink:
    """Result of probing one drone."""

    drone_id: int
    team: str
    address: str
    online: bool = False
    sysid: Optional[int] = None
    mode: str = ""
    armed: bool = False
    error: str = ""

    @property
    def sysid_mismatch(self) -> bool:
        return self.online and self.sysid is not None and self.sysid != self.drone_id

    def describe(self) -> str:
        if not self.online:
            return f"dron {self.drone_id}: brak odpowiedzi na {self.address}" + (f" ({self.error})" if self.error else "")
        text = f"dron {self.drone_id}: {self.mode or '?'}, " + ("uzbrojony" if self.armed else "rozbrojony")
        if self.sysid_mismatch:
            text += f", UWAGA: SysID {self.sysid} zamiast {self.drone_id}"
        return text


def _open(address: str) -> Any:
    from pymavlink import mavutil

    if address.startswith("tcp:"):
        return mavutil.mavlink_connection(address, source_system=GCS_SYSTEM_ID, retries=0)
    return mavutil.mavlink_connection(address, source_system=GCS_SYSTEM_ID)


def probe_one(slot: DroneSlot, address: str, timeout_s: float = DEFAULT_TIMEOUT_S,
              opener: Callable[[str], Any] = _open) -> DroneLink:
    """Waits up to ``timeout_s`` for a HEARTBEAT from an autopilot (not from a GCS) on ``address``."""
    base = dict(drone_id=slot.drone_id, team=slot.team, address=address)
    try:
        connection = opener(address)
    except Exception as exc:  # noqa: BLE001 - port taken, connection refused, ...
        return DroneLink(**base, error=_short_error(exc))
    try:
        from pymavlink import mavutil

        mavlink = mavutil.mavlink
        deadline = time.monotonic() + timeout_s
        while (remaining := deadline - time.monotonic()) > 0:
            message = connection.recv_match(type="HEARTBEAT", blocking=True, timeout=remaining)
            if message is None:
                break
            if message.type == mavlink.MAV_TYPE_GCS or message.autopilot == mavlink.MAV_AUTOPILOT_INVALID:
                continue  # MAVProxy's or another ground station's own heartbeat
            return DroneLink(
                **base, online=True, sysid=message.get_srcSystem(),
                mode=mavutil.mode_string_v10(message),
                armed=bool(message.base_mode & mavlink.MAV_MODE_FLAG_SAFETY_ARMED),
            )
        return DroneLink(**base)
    except Exception as exc:  # noqa: BLE001
        return DroneLink(**base, error=_short_error(exc))
    finally:
        try:
            connection.close()
        except Exception:  # noqa: BLE001
            pass


def probe_drones(config: ArenaConfig, timeout_s: float = DEFAULT_TIMEOUT_S,
                 opener: Callable[[str], Any] = _open) -> list[DroneLink]:
    """Probes every drone of ``config`` in parallel; the result is sorted by drone id."""
    slots = sorted(drone_slots(config), key=lambda s: s.drone_id)
    with ThreadPoolExecutor(max_workers=len(slots)) as pool:
        futures = [pool.submit(probe_one, s, connection_string(config, s), timeout_s, opener) for s in slots]
        return [f.result() for f in futures]


def summary(links: list[DroneLink]) -> str:
    online = [link for link in links if link.online]
    text = f"{len(online)}/{len(links)} dronów odpowiada"
    modes = sorted({link.mode for link in online if link.mode})
    if modes:
        text += ", tryb " + "/".join(modes)
    armed = sum(link.armed for link in online)
    if armed:
        text += f", uzbrojone: {armed}"
    return text


def _short_error(exc: Exception) -> str:
    text = str(exc).strip() or type(exc).__name__
    return text.splitlines()[0][:80]


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Checks which SITL drones of the arena answer.")
    parser.add_argument("--config", default=None)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S)
    args = parser.parse_args(argv)
    links = probe_drones(load_config(args.config), args.timeout)
    for link in links:
        print(link.describe())
    print(summary(links))
    return 0 if all(link.online and not link.sysid_mismatch for link in links) else 1


if __name__ == "__main__":
    raise SystemExit(main())
