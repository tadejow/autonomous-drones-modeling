"""Which lab script fills which GIF slot of slides/main_licealisci.tex."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SLIDES_GIFS = REPO_ROOT / "slides" / "gifs"

SITL_SINGLE = "jeden dron: sim_vehicle.py -v ArduCopter --console --map (UDP 127.0.0.1:14550)"
SITL_SWARM_3 = "rój 3 dronów: ./labs/05_uklady_autonomiczne/start_swarm.sh"
SITL_SWARM_8 = "rój 8 dronów: ./labs/05_uklady_autonomiczne/start_swarm_2.sh"
SITL_ARENA = "arena: python -m pipeline.drones_battle.arena_gui (SITL) albo bez SITL --kinematic"


@dataclass(frozen=True)
class Slot:
    name: str          # file name in slides/gifs/ without .gif
    title: str         # slide / mission
    script: str        # lab script relative to the repo root ("" = arena)
    sitl: str          # what has to be running before the recording
    optional: bool = False

    @property
    def gif(self) -> Path:
        return SLIDES_GIFS / f"{self.name}.gif"

    @property
    def script_path(self) -> Path:
        return REPO_ROOT / self.script


SLOTS: tuple[Slot, ...] = (
    Slot("00_start", "Pierwszy lot", "labs/01_podstawy_ruchu/02_trajectory.py", SITL_SINGLE, optional=True),
    Slot("00_serce", "Dron rysuje serce", "labs/02_fizyka_i_matematyka/03_parametric_shapes.py", SITL_SINGLE,
         optional=True),
    Slot("01_wiatr", "Misja 1: wiatr", "labs/02_fizyka_i_matematyka/04_physics_wind.py", SITL_SINGLE),
    Slot("02_skanowanie", "Misja 2: skanowanie", "labs/03_misje_autonomiczne/05_scan_area.py", SITL_SINGLE),
    Slot("03_tsp", "Misja 3: kurier (TSP)", "labs/03_misje_autonomiczne/06_tsp_mission.py", SITL_SINGLE),
    Slot("04_poligon", "Misja 4: wielokąt", "labs/04_wizualizacja_3D/07_a_polygon_search.py", SITL_SINGLE),
    Slot("05_poscig", "Misja 5: pościg", "labs/04_wizualizacja_3D/07_b_pursuit.py", SITL_SINGLE),
    Slot("06_inspekcja", "Misja 6: inspekcja", "labs/04_wizualizacja_3D/07_c_cylinder_scan.py", SITL_SINGLE),
    Slot("07_cucker_smale", "Misja 7: rój", "labs/05_uklady_autonomiczne/05_a_cucker_smale_model.py", SITL_SWARM_3),
    Slot("08_rozdzielenie_roju", "Misja 8: rozdzielenie roju", "labs/05_uklady_autonomiczne/05_b_flock_split.py",
         SITL_SWARM_8),
    Slot("09_arena", "Misja 9: arena", "", SITL_ARENA),
)


def find(name: str) -> Slot:
    for slot in SLOTS:
        if slot.name == name or slot.name.split("_", 1)[0] == name.zfill(2):
            return slot
    raise SystemExit(f"Nieznany slot '{name}'. Dostępne: {', '.join(s.name for s in SLOTS)}")
