"""Drones, missions and the map overlay for the showcase scenarios.

All scenario geometry lives in one local frame around the scene origin (``sitl.DEFAULT_ORIGIN``,
where drone 0 starts): ``north``, ``east`` in metres and ``up`` = height above the ground. The
frame is computed from GPS for every drone, so all drones of a swarm share it (unlike each
vehicle's own ``local_frame``, which starts where that vehicle was armed).
"""

from __future__ import annotations

import collections
import collections.abc
import json
import math
import socket
import threading
import time
from dataclasses import dataclass
from typing import Callable, Iterable, Optional, Sequence

if not hasattr(collections, "MutableMapping"):  # dronekit 2.9 on Python 3.10+
    collections.MutableMapping = collections.abc.MutableMapping

import dronekit  # noqa: E402
from dronekit import Command, LocationGlobalRelative, VehicleMode  # noqa: E402
from pymavlink import mavutil  # noqa: E402

from pipeline.math.geodesy import gps_to_ned, ned_to_gps  # noqa: E402
from pipeline.presentation_gifs import sitl  # noqa: E402
from pipeline.presentation_gifs.showcase.palette import rgb  # noqa: E402,F401 - re-exported

ORIGIN = sitl.DEFAULT_ORIGIN
CONNECT_TIMEOUT_S = 180.0
MAV = mavutil.mavlink

Point = tuple[float, float, float]  # north, east, up


def say(text: str) -> None:
    print(f"[pokaz] {text}", flush=True)


def to_latlon(north: float, east: float) -> tuple[float, float]:
    lat, lon, _ = ned_to_gps(ORIGIN, north, east, 0.0)
    return lat, lon


# --------------------------------------------------------------------------- one drone
class Drone:
    def __init__(self, index: int, vehicle) -> None:
        self.index = index
        self.vehicle = vehicle
        self._last_speed: Optional[float] = None

    # ----------------------------------------------------------------- state
    def position(self) -> Optional[Point]:
        """(north, east, up) in the scene frame, or None before the first GPS fix."""
        loc = self.vehicle.location.global_frame
        rel = self.vehicle.location.global_relative_frame
        if loc is None or loc.lat is None or loc.lon is None or abs(loc.lat) < 1e-6:
            return None
        north, east, _ = gps_to_ned(ORIGIN, loc.lat, loc.lon, ORIGIN.alt_amsl_m)
        return north, east, float(rel.alt or 0.0)

    def velocity(self) -> tuple[float, float, float]:
        """(v_north, v_east, v_up) in m/s."""
        v = self.vehicle.velocity or [0.0, 0.0, 0.0]
        return float(v[0] or 0.0), float(v[1] or 0.0), -float(v[2] or 0.0)

    def attitude(self) -> tuple[float, float, float]:
        """(roll, pitch, yaw) in radians."""
        a = self.vehicle.attitude
        return float(a.roll or 0.0), float(a.pitch or 0.0), float(a.yaw or 0.0)

    def speed(self) -> float:
        vn, ve, vu = self.velocity()
        return math.sqrt(vn * vn + ve * ve + vu * vu)

    @property
    def mode(self) -> str:
        return self.vehicle.mode.name

    # ----------------------------------------------------------------- commands
    def wait_armable(self, timeout_s: float = 120.0) -> None:
        start = time.monotonic()
        while not self.vehicle.is_armable:
            if time.monotonic() - start > timeout_s:
                raise TimeoutError(f"dron {self.index} nie jest gotowy do uzbrojenia po {timeout_s:.0f} s")
            time.sleep(0.5)

    def arm_and_takeoff(self, height: float) -> None:
        self.wait_armable()
        self.vehicle.mode = VehicleMode("GUIDED")
        while self.vehicle.mode.name != "GUIDED":
            time.sleep(0.2)
        self.vehicle.armed = True
        while not self.vehicle.armed:
            self.vehicle.armed = True
            time.sleep(0.5)
        self.vehicle.simple_takeoff(height)

    def reached_height(self, height: float, tolerance: float = 0.6) -> bool:
        return (self.vehicle.location.global_relative_frame.alt or 0.0) >= height - tolerance

    def goto(self, north: float, east: float, up: float, speed: Optional[float] = None) -> None:
        lat, lon = to_latlon(north, east)
        if speed is not None and speed != self._last_speed:
            self.set_speed(speed)
        self.vehicle.simple_goto(LocationGlobalRelative(lat, lon, up))

    def set_speed(self, speed: float) -> None:
        self._last_speed = speed
        self.vehicle.groundspeed = speed  # MAV_CMD_DO_CHANGE_SPEED, the same on every ArduPilot version

    def set_velocity(self, v_north: float, v_east: float, v_up: float, yaw_deg: Optional[float] = None) -> None:
        """Velocity setpoint in the NED frame (GUIDED); optionally also the heading."""
        mask = 0b0000_1111_1100_0111  # ignore position, acceleration, yaw, yaw rate
        yaw = 0.0
        if yaw_deg is not None:
            mask = 0b0000_1001_1100_0111  # ... but use yaw
            yaw = math.radians(yaw_deg)
        msg = self.vehicle.message_factory.set_position_target_local_ned_encode(
            0, 0, 0, MAV.MAV_FRAME_LOCAL_NED, mask, 0, 0, 0, v_north, v_east, -v_up, 0, 0, 0, yaw, 0)
        self.vehicle.send_mavlink(msg)

    def track(self, north: float, east: float, up: float, v_north: float, v_east: float, v_up: float = 0.0) -> None:
        """Position + velocity setpoint (GUIDED) for following a moving point along a path.

        The velocity is the feed-forward, the position removes the drift, so the copter stays
        on the curve instead of cutting or widening its bends (velocity alone does that).
        """
        lat, lon = to_latlon(north, east)
        mask = 0b0000_1111_1100_0000  # use position and velocity, ignore acceleration, yaw and yaw rate
        msg = self.vehicle.message_factory.set_position_target_global_int_encode(
            0, 0, 0, MAV.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT, mask, int(round(lat * 1e7)), int(round(lon * 1e7)), up,
            v_north, v_east, -v_up, 0, 0, 0, 0, 0)
        self.vehicle.send_mavlink(msg)

    def look_at(self, north: float, east: float, up: float = 0.0) -> None:
        """Points the nose (camera) at a scene point (GUIDED or AUTO) with DO_SET_ROI (every version)."""
        lat, lon = to_latlon(north, east)
        msg = self.vehicle.message_factory.command_long_encode(
            0, 0, MAV.MAV_CMD_DO_SET_ROI, 0, 0, 0, 0, 0, lat, lon, up)
        self.vehicle.send_mavlink(msg)

    def set_param(self, name: str, value: float) -> bool:
        try:
            self.vehicle.parameters[name] = value
            return True
        except Exception as error:  # noqa: BLE001 - e.g. a name missing on this ArduPilot version
            say(f"parametr {name} nieustawiony ({error})")
            return False

    def upload_mission(self, commands: Sequence[Command]) -> None:
        cmds = self.vehicle.commands
        cmds.clear()
        # item 0 is replaced by home on upload: put a harmless waypoint there
        cmds.add(waypoint(0.0, 0.0, 10.0))
        for command in commands:
            cmds.add(command)
        cmds.upload()
        self.vehicle.commands.wait_ready()

    def start_mission(self) -> None:
        self.vehicle.commands.next = 1
        self.vehicle.mode = VehicleMode("AUTO")
        while self.vehicle.mode.name != "AUTO":
            self.vehicle.mode = VehicleMode("AUTO")
            time.sleep(0.3)

    @property
    def mission_item(self) -> int:
        """Index of the mission item being flown (1 = first after home)."""
        return int(self.vehicle.commands.next or 0)

    def return_home(self) -> None:
        self.vehicle.mode = VehicleMode("RTL")

    def land(self) -> None:
        self.vehicle.mode = VehicleMode("LAND")

    def close(self) -> None:
        try:
            self.vehicle.close()
        except Exception:  # noqa: BLE001
            pass


# --------------------------------------------------------------------------- mission items
def _command(cmd: int, p1=0.0, p2=0.0, p3=0.0, p4=0.0, x=0.0, y=0.0, z=0.0) -> Command:
    return Command(0, 0, 0, MAV.MAV_FRAME_GLOBAL_RELATIVE_ALT, cmd, 0, 1, p1, p2, p3, p4, x, y, z)


def waypoint(north: float, east: float, up: float, hold_s: float = 0.0) -> Command:
    lat, lon = to_latlon(north, east)
    return _command(MAV.MAV_CMD_NAV_WAYPOINT, hold_s, 0, 0, 0, lat, lon, up)


def change_speed(speed: float) -> Command:
    return _command(MAV.MAV_CMD_DO_CHANGE_SPEED, 1, speed, -1, 0)


def region_of_interest(north: float, east: float, up: float) -> Command:
    lat, lon = to_latlon(north, east)
    return _command(MAV.MAV_CMD_DO_SET_ROI, 0, 0, 0, 0, lat, lon, up)


def clear_region_of_interest() -> Command:
    return _command(MAV.MAV_CMD_DO_SET_ROI, 0, 0, 0, 0, 0, 0, 0)


# --------------------------------------------------------------------------- many drones
def connect(count: int = 1) -> list[Drone]:
    """Connects to simulators 0..count-1 in parallel (ports of ``sitl.connection``)."""
    vehicles: list = [None] * count
    errors: list = []

    def worker(i: int) -> None:
        try:
            vehicles[i] = dronekit.connect(sitl.connection(i), wait_ready=True, timeout=CONNECT_TIMEOUT_S,
                                           heartbeat_timeout=CONNECT_TIMEOUT_S)
        except Exception as error:  # noqa: BLE001
            errors.append((i, error))

    say(f"łączę się z {count} dron(ami)...")
    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if errors:
        raise RuntimeError("nie udało się połączyć: " + ", ".join(f"dron {i}: {e}" for i, e in errors))
    return [Drone(i, v) for i, v in enumerate(vehicles)]


def in_parallel(drones: Iterable[Drone], action: Callable[[Drone], None]) -> None:
    threads = [threading.Thread(target=action, args=(d,), daemon=True) for d in drones]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def take_off(drones: Sequence[Drone], height: float, timeout_s: float = 90.0,
             tick: Optional[Callable[[], None]] = None) -> None:
    """Arms all drones, climbs to ``height`` and waits (calling ``tick`` meanwhile, e.g. to draw)."""
    say(f"start na {height:.0f} m")
    in_parallel(drones, lambda d: d.arm_and_takeoff(height))
    start = time.monotonic()
    while not all(d.reached_height(height) for d in drones):
        if time.monotonic() - start > timeout_s:
            raise TimeoutError("drony nie wzniosły się na czas")
        if tick:
            tick()
        else:
            time.sleep(0.2)


def finish(drones: Sequence[Drone], land: bool = False) -> None:
    """End of the scenario: RTL (or LAND) and disconnect, without waiting for the landing."""
    for d in drones:
        try:
            d.land() if land else d.return_home()
        except Exception:  # noqa: BLE001
            pass
    time.sleep(0.5)
    for d in drones:
        d.close()


# --------------------------------------------------------------------------- the map
@dataclass
class MapLink:
    """Draws the scene on the MAVProxy map (module ``mavproxy_showcase``), fire-and-forget UDP."""

    port: int = sitl.MAP_EVENTS_PORT

    def __post_init__(self) -> None:
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def _send(self, **event) -> None:
        try:
            self._sock.sendto(json.dumps(event).encode("utf-8"), ("127.0.0.1", self.port))
        except OSError:
            pass

    @staticmethod
    def _latlon(points: Iterable[Sequence[float]]) -> list:
        return [list(to_latlon(p[0], p[1])) for p in points]

    def polyline(self, key: str, points, colour, width: int = 2, closed: bool = False) -> None:
        self._send(op="polyline", key=key, points=self._latlon(points), colour=list(colour), width=width,
                   closed=closed)

    def marker(self, key: str, point, colour, kind: str = "dot", size: int = 22, label: Optional[str] = None) -> None:
        self._send(op="marker", key=key, latlon=list(to_latlon(point[0], point[1])), colour=list(colour),
                   kind=kind, size=size, label=label)

    def move(self, key: str, point) -> None:
        self._send(op="move", key=key, latlon=list(to_latlon(point[0], point[1])))

    def circle(self, key: str, point, radius: float, colour, width: int = 2) -> None:
        self._send(op="circle", key=key, latlon=list(to_latlon(point[0], point[1])), radius=radius,
                   colour=list(colour), width=width)

    def remove(self, key: str) -> None:
        self._send(op="remove", key=key)

    def recolour(self, sysid: int, colour) -> None:
        """New colour of drone ``sysid`` (1, 2, ...) on the map; its trail keeps the old one."""
        self._send(op="recolour", sysid=sysid, colour=list(colour))

    def clear(self) -> None:
        self._send(op="clear")

    def fit(self, points) -> None:
        self._send(op="fit", points=self._latlon(points))
