"""Misja 9: arena 3 na 3 - prawdziwy mecz z zajęć, pokazany jak misje 1-8.

Mecz rozgrywa ``pipeline.drones_battle`` bez żadnych zmian: ten sam sędzia, te same strategie
(domyślnie hunters w ataku, tricksters w obronie), sześć dronów ArduPilot SITL. Zmienia się
tylko obraz: zamiast dwóch technicznych widoków areny jedna scena 3D (``arena_view.py``)
z trasami, liniami "obrońca -> najbliższy atakujący", miejscami trafień i wynikiem, a na
mapie MAVProxy granica areny, cel, drony obu drużyn i krzyżyki w miejscach strąceń.

Inne drużyny: ``python -m pipeline.presentation_gifs arena --attacker NAZWA --defender NAZWA``
(nazwy katalogów z ``pipeline/drones_battle/teams``).
"""

from __future__ import annotations

import os

from pipeline.drones_battle.core.config import load_config
from pipeline.drones_battle.core.layout import drone_slots
from pipeline.presentation_gifs import sitl
from pipeline.presentation_gifs.catalog import REPO_ROOT
from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.arena_view import FINAL_HOLD_S, TEAM_COLOURS, ArenaShowcase, draw_map

TEAMS = "pipeline.drones_battle.teams"
ATTACKER = os.environ.get("SHOWCASE_ARENA_ATTACKER", "hunters")
DEFENDER = os.environ.get("SHOWCASE_ARENA_DEFENDER", "tricksters")
TITLE = "Misja 9: arena 3 na 3"

# read by the studio: the arena's own geometry, start slots and SITL parameters
CONFIG = load_config(None)
SPEEDUP = 1.0  # the arena runs in real time
ORIGIN = CONFIG.arena.origin
HOMES = [sitl.Home(s.start_ned[0], s.start_ned[1], s.heading_deg) for s in drone_slots(CONFIG)]
COLOURS = [TEAM_COLOURS[s.team] for s in drone_slots(CONFIG)]
PARAM_FILES = [REPO_ROOT / "pipeline" / "drones_battle" / "arena.parm"]
MAP_FRACTION = 0.4                 # the arena is long north-south: a narrow map is enough
EXTERNAL_WINDOW = r"^Misja 9"      # the 3D scene is drawn by a child process; the recorder places it

core.ORIGIN = ORIGIN  # MapLink draws in the arena's frame (origin = the defenders' base)


def team_module(name: str, role: str) -> str:
    """``hunters`` -> ``pipeline.drones_battle.teams.hunters.attacker`` (full paths stay as they are)."""
    return name if "." in name or name.endswith(".py") else f"{TEAMS}.{name}.{role}"


def team_name(ref: str) -> str:
    return ref.split(".")[-2] if ref.count(".") >= 2 else ref


def main() -> None:
    from pipeline.drones_battle.arena_orchestrator import run_match

    attacker, defender = team_module(ATTACKER, "attacker"), team_module(DEFENDER, "defender")
    game = CONFIG.game
    subtitle = (f"{team_name(attacker)} (atak) kontra {team_name(defender)} (obrona) · trafienie bliżej niż "
                f"{game.kill_radius_m:.0f} m · 6 dronów ArduPilot SITL")
    link = core.MapLink()
    draw_map(link, CONFIG)
    view = ArenaShowcase(CONFIG, TITLE, subtitle, link=link)
    try:
        view.wait_ready()
        run_match(CONFIG, attacker, defender, backend_name="sitl", visualizer=view,
                  final_hold_s=FINAL_HOLD_S + 1.0, record_path=None, verbose=True,
                  title=f"{team_name(attacker)} vs {team_name(defender)}")
    finally:
        view.close()


if __name__ == "__main__":
    main()
