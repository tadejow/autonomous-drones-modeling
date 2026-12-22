"""Colours of the arena, shared by the GUI (``gui_theme.py``), the 3D views and the map.

An earthy palette: warm paper, brown ink and a brown accent for actions, mustard
yellow for the target and highlights, olive green for the defenders and
terracotta for the attackers. Kept free of matplotlib and tkinter, so every part
of the arena can import it.
"""

PAPER = "#f5f1e8"         # window background
CARD = "#fbf8f1"          # panels, lists
INK = "#2a2118"           # text
MUTED = "#7d6f5d"         # secondary text
FAINT = "#ab9e8a"         # hints, disabled text
RULE = "#ddd3c1"          # hairlines, panel borders
RULE_STRONG = "#c4b69e"   # input borders
STRIPE = "#f7f2e8"        # every other list row

BROWN = "#6b4a2b"         # main actions, accents
BROWN_DARK = "#523820"
BROWN_SOFT = "#bfa88a"    # disabled main actions
YELLOW = "#d9a62e"        # target, highlights, progress
YELLOW_SOFT = "#f2e3b3"   # selection
GREEN = "#4f7a3a"
GREEN_SOFT = "#dde6cf"

ATTACKERS = "#b5562a"     # terracotta
DEFENDERS = GREEN         # olive green
DEAD = "#a39a8c"          # shot-down drones, warm grey
TARGET = YELLOW

OK = "#4f7a3a"
WARN = "#a8741a"
ERROR = "#a3402b"

GROUND = "#e9e6d3"        # pale sage: the field under the arena (3D)
SKY = "#f8f5ee"           # the walls of the 3D box

TEAM_COLORS = {"attackers": ATTACKERS, "defenders": DEFENDERS}
# MAVProxy has only a few copter icons; these are the closest to the team colours.
MAP_ICONS = {"attackers": "orange", "defenders": "green"}
