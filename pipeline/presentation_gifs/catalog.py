"""Which ready-made scenario fills which GIF slot of slides/main_licealisci.tex.

Every mission has its own showcase scenario (``showcase/mXX_*.py``), written for the slides:
the labs in ``labs/`` stay as they are, for the students. A scenario module may define

* ``HOMES``: start positions of its drones (``sitl.Home``; default: one drone at the origin),
* ``COLOURS``: colour of every drone, the same in the 3D view and on the map,
* ``SPEEDUP``: how much faster than real time SITL runs (control loops need 1),
* ``ORIGIN``, ``PARAM_FILES``: another place on Earth / extra SITL parameters (the arena),
* ``MAP_FRACTION``: share of the screen width for the map (default ``studio.MAP_FRACTION``),
* ``EXTERNAL_WINDOW``: title regex of a 3D window drawn by a child process (the arena).
"""

from __future__ import annotations

import importlib
import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SLIDES_GIFS = Path(os.environ.get("PRESENTATION_GIFS_DIR") or REPO_ROOT / "slides" / "gifs")
SHOWCASE = "pipeline.presentation_gifs.showcase"


@dataclass(frozen=True)
class Slot:
    name: str              # file name in slides/gifs/ without .gif
    title: str             # slide / mission
    scenario: str          # module in showcase/
    max_seconds: float = 24.0   # GIF length; the flight is sped up to fit
    optional: bool = False

    @property
    def gif(self) -> Path:
        return SLIDES_GIFS / f"{self.name}.gif"

    @property
    def module(self) -> str:
        return f"{SHOWCASE}.{self.scenario}"

    def load(self):
        """The scenario module (for HOMES, COLOURS, SPEEDUP)."""
        return importlib.import_module(self.module)


SLOTS: tuple[Slot, ...] = (
    Slot("00_start", "Pierwszy lot: start i kwadrat", "m00_start", 18.0, optional=True),
    Slot("00_serce", "Lot po krzywej: serce", "m00_heart", 18.0, optional=True),
    Slot("01_wiatr", "Misja 1: dron w wietrze", "m01_wind"),
    Slot("02_skanowanie", "Misja 2: szukamy turysty", "m02_scan"),
    Slot("03_tsp", "Misja 3: kurier (TSP)", "m03_tsp", 26.0),
    Slot("04_poligon", "Misja 4: pole o dowolnym kształcie", "m04_polygon", 26.0),
    Slot("05_poscig", "Misja 5: pościg za balonem", "m05_pursuit"),
    Slot("06_inspekcja", "Misja 6: inspekcja budynku", "m06_inspection"),
    Slot("07_cucker_smale", "Misja 7: rój Cuckera-Smale'a", "m07_cucker_smale"),
    Slot("08_rozdzielenie_roju", "Misja 8: rój się rozdziela", "m08_flock_split", 26.0),
    Slot("09_arena", "Misja 9: arena (3 na 3)", "m09_arena", 32.0),
)


OPTIONAL_KEYS = {"00_start": "s", "00_serce": "h"}


def key(slot: Slot) -> str:
    """Short key in the menu: the mission number (1-9), "s" / "h" for the optional ones."""
    return OPTIONAL_KEYS.get(slot.name) or str(int(slot.name.split("_", 1)[0]))


def find(name: str) -> Slot:
    for slot in SLOTS:
        if name in (slot.name, key(slot)) or (name.isdigit() and slot.name.split("_", 1)[0] == name.zfill(2)
                                              and not slot.optional):
            return slot
    raise SystemExit(f"Nieznany slot '{name}'. Dostępne: {', '.join(s.name for s in SLOTS)}")
