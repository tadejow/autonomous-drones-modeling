"""Screen side of the recording: MAVProxy map (SITL) on the left, plot on the right.

Linux/X11 (also WSLg): windows are placed with ``wmctrl`` like in
``pipeline/drones_battle/start_arena.sh`` and the work area is grabbed with
Pillow's ``ImageGrab``. Elsewhere the whole screen is grabbed and the windows
have to be arranged by hand.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from typing import Optional

from PIL import Image, ImageGrab

Box = tuple[int, int, int, int]  # x, y, width, height

MAP_TITLE = re.compile(r"(^|[^-])Map$")  # MAVProxy map window ("Map"), not e.g. "Mission-Map"
TITLE_BAR_PX = 32


def _run(args: list[str]) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=3, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def has_wmctrl() -> bool:
    return sys.platform.startswith("linux") and shutil.which("wmctrl") is not None


def work_area() -> Optional[Box]:
    """Usable screen area without panels (``wmctrl -d``), or None."""
    if not has_wmctrl():
        return None
    for line in _run(["wmctrl", "-d"]).splitlines():
        fields = line.split()
        if len(fields) > 1 and fields[1] == "*" and "WA:" in fields:
            i = fields.index("WA:")
            x, y = (int(v) for v in fields[i + 1].split(","))
            w, h = (int(v) for v in fields[i + 2].split("x"))
            return x, y, w, h
    return None


def find_title(pattern: "re.Pattern[str] | str") -> Optional[str]:
    """Exact title of the first window whose title matches ``pattern`` (``wmctrl -l``), or None."""
    if not has_wmctrl():
        return None
    regex = re.compile(pattern) if isinstance(pattern, str) else pattern
    for line in _run(["wmctrl", "-l"]).splitlines():
        title = " ".join(line.split()[3:])
        if regex.search(title):
            return title
    return None


def find_map_title() -> Optional[str]:
    return find_title(MAP_TITLE)


def place(title: str, box: Box) -> None:
    """Moves/resizes a window by its exact title and raises it."""
    if not has_wmctrl() or not title:
        return
    x, y, w, h = box
    _run(["wmctrl", "-F", "-r", title, "-b", "remove,maximized_vert,maximized_horz"])
    _run(["wmctrl", "-F", "-r", title, "-e", f"0,{x},{y},{w},{h}"])
    _run(["wmctrl", "-F", "-a", title])


def halves(area: Box) -> tuple[Box, Box]:
    return split(area, 0.5)


def split(area: Box, left_fraction: float) -> tuple[Box, Box]:
    """Left box (map) taking ``left_fraction`` of the width and the right box (plot)."""
    x, y, w, h = area
    left = int(round(w * left_fraction))
    height = max(h - TITLE_BAR_PX, 200)
    return (x, y, left, height), (x + left, y, w - left, height)


def grab(area: Optional[Box]) -> Image.Image:
    if area is None:
        return ImageGrab.grab(all_screens=False).convert("RGB")
    x, y, w, h = area
    return ImageGrab.grab(bbox=(x, y, x + w, y + h)).convert("RGB")
