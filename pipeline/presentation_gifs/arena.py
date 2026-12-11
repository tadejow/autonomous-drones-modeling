"""GIF for the arena slot (Misja 9) from a recorded match (.jsonl).

* ``--recording latest`` (default): newest ``.jsonl`` anywhere under
  ``pipeline/drones_battle/matches/`` - e.g. a SITL match played in the GUI
  (``matches/gui/turniej_<data>/``) or by ``arena_orchestrator --backend sitl``;
* ``--kinematic``: plays a new match without SITL first (kinematic model).

The GIF itself is rendered by ``pipeline.drones_battle.replay --save``.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from pipeline.presentation_gifs.catalog import REPO_ROOT

MATCHES = REPO_ROOT / "pipeline" / "drones_battle" / "matches"
TEAMS = "pipeline.drones_battle.teams"


def latest_recording() -> Optional[Path]:
    recordings = sorted(MATCHES.rglob("*.jsonl"), key=lambda p: p.stat().st_mtime) if MATCHES.exists() else []
    return recordings[-1] if recordings else None


def play_kinematic(attacker: str, defender: str, seed: int) -> Path:
    record = Path(tempfile.gettempdir()) / f"arena_{attacker}_vs_{defender}.jsonl"
    subprocess.run([sys.executable, "-m", "pipeline.drones_battle.arena_orchestrator", "--backend", "kinematic",
                    "--fast", "--no-viz", "--seed", str(seed), "--jitter", "3",
                    "--attacker", f"{TEAMS}.{attacker}.attacker", "--defender", f"{TEAMS}.{defender}.defender",
                    "--record", str(record)], cwd=REPO_ROOT, check=True)
    return record


def make_gif(output: Path, recording: str = "latest", kinematic: bool = False, attacker: str = "hunters",
             defender: str = "tricksters", seed: int = 1, fps: int = 5, step: int = 2, topdown: bool = True) -> bool:
    if kinematic:
        path = play_kinematic(attacker, defender, seed)
    elif recording == "latest":
        path = latest_recording()
        if path is None:
            print(f"Brak nagrań w {MATCHES}. Zagraj mecz w GUI areny albo użyj --kinematic.")
            return False
    else:
        path = Path(recording)
    print(f"Nagranie meczu: {path}")
    args = [sys.executable, "-m", "pipeline.drones_battle.replay", str(path), "--save", str(output),
            "--fps", str(fps), "--step", str(step), "--dpi", "80"]
    if topdown:
        args.append("--topdown")
    return subprocess.run(args, cwd=REPO_ROOT, check=False).returncode == 0
