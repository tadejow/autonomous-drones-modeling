"""Recording studio: for every slot start SITL, run the scenario under the recorder, stop SITL.

Screen layout of every recording (``MAP_FRACTION``): the MAVProxy map with all drones on the
left, the 3D view of the scenario (or the arena's 3D window) on the right. The recorder grabs
that part of the screen into ``slides/gifs/<slot>.gif``.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

from pipeline.presentation_gifs import screen, sitl
from pipeline.presentation_gifs.catalog import REPO_ROOT, Slot
from pipeline.presentation_gifs.showcase.palette import drone_colours

MAP_FRACTION = 0.45        # share of the screen width for the map (the 3D view gets the rest)
GIF_WIDTH = 1280
CAPTURE_FPS = 8
SCENARIO_TIMEOUT_S = 900


def map_aspect(fraction: float) -> float:
    """Width / height of the map window, so the map module can fit the scene to it."""
    area = screen.work_area()
    if area is None:
        return 0.85
    (_, _, w, h), _ = screen.split(area, fraction)
    return round(w / max(1, h), 3)


def recorder_command(module: str, gif: Path, max_seconds: float, fraction: float) -> list[str]:
    return [sys.executable, "-m", "pipeline.presentation_gifs.recorder", module, str(gif), "--module",
            "--tail-after-rtl", "0", "--max-flight", "0", "--max-seconds", f"{max_seconds:g}",
            "--capture-fps", str(CAPTURE_FPS), "--map-fraction", str(fraction), "--width", str(GIF_WIDTH)]


def _stop_group(process: subprocess.Popen) -> None:
    """Ends the recorded program together with everything it started (e.g. the arena's 3D window)."""
    for sig, wait_s in ((signal.SIGINT, 15.0), (signal.SIGTERM, 5.0), (signal.SIGKILL, 2.0)):
        try:
            os.killpg(process.pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        try:
            process.wait(timeout=wait_s)
            os.killpg(process.pid, 0)  # leftovers in the group (children that outlived the program)?
        except subprocess.TimeoutExpired:
            continue
        except (ProcessLookupError, PermissionError):
            return


def run_cluster(spec: sitl.ClusterSpec, command: list[str], env: dict, timeout_s: float = SCENARIO_TIMEOUT_S) -> bool:
    """Starts SITL, waits for every drone, runs ``command``, always stops SITL and the program."""
    cluster = sitl.Cluster(spec)
    problems = cluster.check()
    if problems:
        print("BŁĄD: " + "\n       ".join(problems))
        return False
    process: Optional[subprocess.Popen] = None
    try:
        cluster.start()
        if not cluster.wait_ready():
            print("UWAGA: nie wszystkie drony się zgłosiły; próbuję mimo to.")
        time.sleep(3.0)  # the map window opens and gets its place
        # own process group, so that nothing the program started can outlive the recording
        process = subprocess.Popen(command, cwd=REPO_ROOT, env=env, start_new_session=True)
        return process.wait(timeout=timeout_s) == 0
    except subprocess.TimeoutExpired:
        print(f"Scenariusz trwał dłużej niż {timeout_s:.0f} s - przerywam.")
        return False
    except KeyboardInterrupt:
        print("\nPrzerwano - zatrzymuję scenariusz i SITL.")
        raise
    finally:
        if process is not None:
            _stop_group(process)
        cluster.stop()


def record_scenario(slot: Slot, speedup: Optional[float] = None, max_seconds: Optional[float] = None,
                    env: Optional[dict] = None) -> bool:
    """Starts the scenario's drones in SITL with the map, records the scenario, stops everything."""
    module = slot.load()
    homes = list(getattr(module, "HOMES", [sitl.Home()]))
    colours = list(getattr(module, "COLOURS", None) or drone_colours(len(homes)))
    speed = speedup or float(getattr(module, "SPEEDUP", 1.0))
    fraction = float(getattr(module, "MAP_FRACTION", MAP_FRACTION))
    spec = sitl.ClusterSpec(homes=homes, speedup=speed, colours=colours,
                            origin=getattr(module, "ORIGIN", sitl.DEFAULT_ORIGIN),
                            param_files=list(getattr(module, "PARAM_FILES", [])),
                            map_env={"SHOWCASE_MAP_ASPECT": map_aspect(fraction),
                                     "SHOWCASE_MAP_NOSE": "tint" if len(homes) > 1 else "orange"})
    command = recorder_command(slot.module, slot.gif, max_seconds or slot.max_seconds, fraction)
    external = getattr(module, "EXTERNAL_WINDOW", None)
    if external:
        command += ["--place-window", external]
    run_env = dict(os.environ, SHOWCASE_SPEEDUP=f"{speed:g}", **(env or {}))
    print(f">>> {slot.name}: {slot.title} ({len(homes)} dron(y), SITL x{speed:g})")
    before = slot.gif.stat().st_mtime if slot.gif.exists() else 0.0
    run_cluster(spec, command, run_env)
    return slot.gif.exists() and slot.gif.stat().st_mtime > before


def record_arena(slot: Slot, attacker: str = "hunters", defender: str = "tricksters",
                 max_seconds: Optional[float] = None) -> bool:
    """Misja 9 with other teams (names of folders in pipeline/drones_battle/teams or module paths)."""
    return record_scenario(slot, max_seconds=max_seconds,
                           env={"SHOWCASE_ARENA_ATTACKER": attacker, "SHOWCASE_ARENA_DEFENDER": defender})
