"""Colours shared by the 3D view (``stage.py``), the map (``mavproxy_showcase.py``) and ``sitl.py``.

One quiet palette: dark ink, a single blue accent and a few muted signal colours.
"""

INK = "#1f2a36"
MUTED = "#6b7480"
RULE = "#dde1e6"
ACCENT = "#2b4f74"
ORANGE = "#d9822b"
GREEN = "#5a8f3c"
RED = "#c0392b"
SAND = "#b08d57"
SKY = "#7fa7c9"
GRID = "#e6e5df"
GROUND = "#f5f4f0"

# drone colours in the order of their sysid (drone 1, 2, ...); identical on the map and in 3D
DRONE_COLOURS = ("#2b4f74", "#d9822b", "#5a8f3c", "#c0392b", "#7a5c99", "#3d8c95", "#a3782b", "#5f6b78")


def drone_colours(count: int) -> list:
    return [DRONE_COLOURS[i % len(DRONE_COLOURS)] for i in range(count)]


def key_colours() -> list:
    """Colours that must survive the GIF's 256-colour palette exactly (small accents included).

    The recorder reserves palette entries for them; the rest of the palette follows the frames.
    """
    base = [INK, MUTED, RULE, ACCENT, ORANGE, GREEN, RED, SAND, SKY, GRID, GROUND, "#ffffff", "#9aa0a6",
            "#8a9099"]
    tints = []
    for colour in DRONE_COLOURS:
        r, g, b = rgb(colour)
        tints.append("#%02x%02x%02x" % tuple(round(c + 0.55 * (255 - c)) for c in (r, g, b)))
    return list(dict.fromkeys(base + list(DRONE_COLOURS) + tints))


def rgb(colour: str) -> tuple:
    """``"#2b4f74"`` -> ``(43, 79, 116)``."""
    colour = colour.lstrip("#")
    return tuple(int(colour[i:i + 2], 16) for i in (0, 2, 4))
