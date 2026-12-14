"""ArduCopter SITL for the presentation: N simulators and one MAVProxy map showing all of them.

Works with a read-only ArduPilot installation (e.g. ``/opt/ardupilot`` on the lab machines):
every simulator runs the built binary directly in its own writable directory
(``~/.cache/presentation_gifs/sitl/I<n>``), so nothing is written next to ArduPilot.

Ports of simulator ``n`` (``n = 0, 1, ...``):

* ``udp 127.0.0.1:14550 + 10 n``: MAVLink for dronekit (``SERIAL1`` sent as UDP), the same
  ports as ``sim_vehicle.py --out`` and the swarm scripts of the course, so labs and the
  arena connect as usual;
* ``tcp 127.0.0.1:5760 + 10 n``: ``SERIAL0``, taken by the map MAVProxy (one window, every drone).

The map MAVProxy loads a module (by default ``mavproxy_showcase``) that colours the drones and
draws what the scenario sends to it (field, route, balloon, building).

From the command line (the recording studio starts and stops it by itself)::

    python -m pipeline.presentation_gifs.sitl start --count 3
    python -m pipeline.presentation_gifs.sitl stop
"""

from __future__ import annotations

import argparse
import math
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence

from pipeline.math.geodesy import GeoOrigin, ned_to_gps
from pipeline.presentation_gifs.showcase.palette import drone_colours

REPO_ROOT = Path(__file__).resolve().parents[2]
UDP_BASE_PORT = 14550
TCP_BASE_PORT = 5760
PORT_STEP = 10
MAP_EVENTS_PORT = 14810
DEFAULT_ORIGIN = GeoOrigin(-35.363261, 149.165230, 584.0)  # ArduPilot test field (CMAC)
SHOWCASE_PARAMS = Path(__file__).with_name("showcase.parm")
PIDFILE_NAME = "sitl.pids"


# --------------------------------------------------------------------------- where things are
def _first_existing(paths: Sequence[Optional[Path]]) -> Optional[Path]:
    for path in paths:
        if path is not None and path.exists():
            return path
    return None


def ardupilot_dir() -> Path:
    """``$ARDUPILOT_DIR``, else ``/opt/ardupilot``, else ``~/ardupilot``."""
    env = os.environ.get("ARDUPILOT_DIR")
    if env:
        return Path(env).expanduser()
    found = _first_existing([Path("/opt/ardupilot"), Path.home() / "ardupilot"])
    return found or Path.home() / "ardupilot"


def ardupilot_python() -> str:
    """Python of the ArduPilot virtualenv (runs MAVProxy): ``$ARDUPILOT_VENV``,
    ``<ardupilot>/venv``, ``~/venv-ardupilot``, else the current interpreter."""
    env = os.environ.get("ARDUPILOT_VENV")
    candidates = [Path(env).expanduser()] if env else []
    candidates += [ardupilot_dir() / "venv", Path.home() / "venv-ardupilot"]
    for venv in candidates:
        python = venv / "bin" / "python3"
        if python.exists():
            return str(python)
    return sys.executable


def mavproxy_command(python: str) -> list[str]:
    script = Path(python).parent / "mavproxy.py"
    if script.exists():
        return [python, str(script)]
    found = shutil.which("mavproxy.py")
    return [python, found] if found else [python, "-m", "MAVProxy.mavproxy"]


def work_dir() -> Path:
    return Path(os.environ.get("SITL_WORK_DIR", Path.home() / ".cache" / "presentation_gifs" / "sitl")).expanduser()


def udp_port(instance: int) -> int:
    return UDP_BASE_PORT + PORT_STEP * instance


def connection(instance: int) -> str:
    """dronekit connection string of simulator ``instance``."""
    return f"udp:127.0.0.1:{udp_port(instance)}"


# --------------------------------------------------------------------------- vehicles
@dataclass(frozen=True)
class Home:
    """Start position: metres North/East of the scene origin and heading (deg)."""

    north: float = 0.0
    east: float = 0.0
    heading: float = 0.0

    def gps(self, origin: GeoOrigin) -> tuple[float, float, float]:
        lat, lon, alt = ned_to_gps(origin, self.north, self.east, 0.0)
        return lat, lon, alt


@dataclass
class ClusterSpec:
    homes: list[Home] = field(default_factory=lambda: [Home()])
    speedup: float = 1.0
    frame: str = "quad"
    origin: GeoOrigin = DEFAULT_ORIGIN
    colours: list[str] = field(default_factory=list)   # map colour per drone ("#2b4f74"), default: palette
    map_module: str = "pipeline.presentation_gifs.mavproxy_showcase"
    map_env: dict = field(default_factory=dict)
    param_files: list[Path] = field(default_factory=list)
    map: bool = True


class Cluster:
    """Starts and stops the simulators and the map MAVProxy (all in one process group each)."""

    def __init__(self, spec: ClusterSpec) -> None:
        self.spec = spec
        self.root = work_dir()
        self.processes: list[subprocess.Popen] = []
        self.ardupilot = ardupilot_dir()
        self.binary = self.ardupilot / "build" / "sitl" / "bin" / "arducopter"

    # ----------------------------------------------------------------- checks
    def check(self) -> list[str]:
        problems = []
        if not self.binary.exists():
            problems.append(f"nie ma {self.binary} (ustaw ARDUPILOT_DIR albo zbuduj: ./waf configure --board sitl "
                            f"&& ./waf copter)")
        python = ardupilot_python()
        probe = "import importlib.util as u; print(' '.join(m for m in ('MAVProxy', 'wx') if not u.find_spec(m)))"
        try:
            missing = subprocess.run([python, "-c", probe], capture_output=True, text=True, timeout=30).stdout.split()
        except (OSError, subprocess.SubprocessError):
            missing = ["MAVProxy"]
        if "MAVProxy" in missing:
            problems.append(f"{python} nie ma MAVProxy (ustaw ARDUPILOT_VENV)")
        elif "wx" in missing and self.spec.map:
            print(f"UWAGA: {python} nie ma wxPython, mapa MAVProxy się nie otworzy.")
        return problems

    def default_params(self) -> list[Path]:
        files = [self.ardupilot / "Tools" / "autotest" / "default_params" / "copter.parm", SHOWCASE_PARAMS]
        return [f for f in files + list(self.spec.param_files) if f.exists()]

    # ----------------------------------------------------------------- start / stop
    def start(self) -> None:
        stop_all()  # leftovers of an earlier run would hold the ports
        self.root.mkdir(parents=True, exist_ok=True)
        defaults = ",".join(str(p) for p in self.default_params())
        for instance, home in enumerate(self.spec.homes):
            lat, lon, alt = home.gps(self.spec.origin)
            directory = self.root / f"I{instance}"
            directory.mkdir(parents=True, exist_ok=True)
            cmd = [str(self.binary), "-S", "--model", self.spec.frame, "--speedup", f"{self.spec.speedup:g}",
                   "-I", str(instance), "--home", f"{lat:.7f},{lon:.7f},{alt:.1f},{home.heading:.0f}",
                   "--sysid", str(instance + 1), "-w", f"--serial1=udpclient:127.0.0.1:{udp_port(instance)}"]
            if defaults:
                cmd += ["--defaults", defaults]
            # SITL exits as soon as its parent process does: a small shell stays as the parent,
            # so the simulators survive e.g. "sitl start" returning to the prompt
            self._spawn(["/bin/sh", "-c", '"$@"; exit $?', "sitl"] + cmd, directory, directory / "sitl.log")
        self._start_map()
        self._write_pids()
        print(f">>> SITL: {len(self.spec.homes)} dron(y), x{self.spec.speedup:g}, katalog {self.root}")

    def _start_map(self) -> None:
        python = ardupilot_python()
        cmd = mavproxy_command(python) + ["--non-interactive", "--streamrate", "10"]
        for instance in range(len(self.spec.homes)):
            cmd += ["--master", f"tcp:127.0.0.1:{TCP_BASE_PORT + PORT_STEP * instance}"]
        if self.spec.map:
            cmd += ["--cmd", f"module load {self.spec.map_module}"]
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT), env.get("PYTHONPATH", "")]).rstrip(os.pathsep)
        colours = self.spec.colours or drone_colours(len(self.spec.homes))
        env["SHOWCASE_MAP_COLOURS"] = ",".join(f"{i + 1}:{c}" for i, c in enumerate(colours))
        env["SHOWCASE_MAP_PORT"] = str(MAP_EVENTS_PORT)
        env.update({k: str(v) for k, v in self.spec.map_env.items()})
        directory = self.root / "map"
        directory.mkdir(parents=True, exist_ok=True)
        time.sleep(1.0)  # let the simulators open their TCP ports
        self._spawn(cmd, directory, directory / "mavproxy.log", env=env)

    def _spawn(self, cmd: list[str], cwd: Path, log: Path, env: Optional[dict] = None) -> None:
        handle = open(log, "w")  # noqa: SIM115 - stays open for the process' lifetime
        process = subprocess.Popen(cmd, cwd=cwd, stdout=handle, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   env=env, start_new_session=True)
        self.processes.append(process)

    def _write_pids(self) -> None:
        (self.root / PIDFILE_NAME).write_text("".join(f"{p.pid}\n" for p in self.processes))

    def stop(self) -> None:
        for process in self.processes:
            _kill_group(process.pid)
        self.processes.clear()
        pidfile = self.root / PIDFILE_NAME
        if pidfile.exists():
            pidfile.unlink()

    def __enter__(self) -> "Cluster":
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    # ----------------------------------------------------------------- readiness
    def wait_ready(self, timeout_s: float = 240.0) -> bool:
        """Waits for a HEARTBEAT from every simulator on its dronekit port."""
        from pipeline.presentation_gifs.sitl_ready import wait_all

        silent = wait_all(len(self.spec.homes), timeout_s)
        dead = [p for p in self.processes if p.poll() is not None]
        if dead:
            print(f"UWAGA: {len(dead)} proces(y) SITL/MAVProxy się zakończyły; logi w {self.root}")
        return not silent


def _kill_group(pid: int) -> None:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        time.sleep(0.5)


def stop_all() -> None:
    """Stops what an earlier ``start`` left running (pid file in the work directory)."""
    pidfile = work_dir() / PIDFILE_NAME
    if not pidfile.exists():
        return
    for line in pidfile.read_text().split():
        if line.isdigit():
            _kill_group(int(line))
    pidfile.unlink()


# --------------------------------------------------------------------------- formations
def row(count: int, spacing: float = 6.0, north: float = 0.0, heading: float = 0.0) -> list[Home]:
    """Drones in a west-east row centred on ``east = 0``."""
    middle = (count - 1) / 2.0
    return [Home(north, (i - middle) * spacing, heading) for i in range(count)]


def grid(count: int, spacing: float = 6.0, columns: Optional[int] = None) -> list[Home]:
    columns = columns or math.ceil(math.sqrt(count))
    rows = math.ceil(count / columns)
    homes = []
    for i in range(count):
        r, c = divmod(i, columns)
        homes.append(Home((rows - 1) / 2.0 * spacing - r * spacing, (c - (columns - 1) / 2.0) * spacing, 0.0))
    return homes


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="SITL for the presentation GIFs")
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start", help="start N simulators and the map, wait for heartbeats")
    start.add_argument("--count", type=int, default=1)
    start.add_argument("--speedup", type=float, default=1.0)
    start.add_argument("--no-map", action="store_true")
    sub.add_parser("stop", help="stop what 'start' left running")
    args = parser.parse_args(argv)
    if args.command == "stop":
        stop_all()
        return
    cluster = Cluster(ClusterSpec(homes=grid(args.count), speedup=args.speedup, map=not args.no_map))
    problems = cluster.check()
    if problems:
        raise SystemExit("BŁĄD: " + "; ".join(problems))
    cluster.start()
    cluster.wait_ready()
    print("Działa. Zatrzymanie: python -m pipeline.presentation_gifs.sitl stop")


if __name__ == "__main__":
    main()
