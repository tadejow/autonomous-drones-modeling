"""Broadcast view of a match: one directed 3D camera, a minimap and the story of the fight.

The classic view (``arena_visualizer.py``) shows two fixed technical cameras. This
one is meant to be watched, like a sports broadcast:

* one large 3D scene whose camera is driven by :class:`core.director.Director`:
  a wide shot that frames the drones still in the air and the target, and short
  close-ups when something happens (a drone shot down, a duel, an attacker at
  the target, a sharp manoeuvre), with a caption,
* a minimap of the whole arena with the camera's field of view,
* the score (drones left), the clock, the distance of the closest attacker to the
  target and the list of the match's moments.

Every drone has a short trail, a line down to its shadow on the ground (height
is easy to read) and a tick in its direction of flight. Colours come from
``palette.py``, the same as in the GUI and on the MAVProxy map.

The class has the same calls as :class:`arena_visualizer.ArenaVisualizer`
(``update_frame``, ``present``, ``idle``, ``record_delay``, ``is_open``, ``close``),
so the visualizer process, the GUI and ``replay.py`` use either of them.
"""

from __future__ import annotations

import math
import time
from collections import deque
from typing import Any, Optional

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
from matplotlib.ticker import MultipleLocator

from pipeline.drones_battle import palette
from pipeline.drones_battle.arena_visualizer import TITLE_BAR_PX, WindowBase, _right_half, _smooth, _x11_work_area
from pipeline.drones_battle.core.config import ArenaConfig, load_config
from pipeline.drones_battle.core.director import Director, Shot

GRID_POOL = 24  # ground grid lines per direction
TRAIL_S = 7.0                 # trail length behind every drone
HEADING_S = 1.0               # direction tick: where the drone will be in this many seconds
KILL_RING_S = 1.6             # expanding ring on the ground where a drone was shot down
Z_EXAGGERATION = 1.8          # heights are small next to a 300 m arena: stretch them on screen
WIDE_VIEW = (30.0, -62.0)     # camera elevation and azimuth of the wide shot
CLOSE_VIEW = (17.0, -48.0)    # ... and of a close-up (lower, more from the side)
SERIF = ["Georgia", "DejaVu Serif", "Times New Roman", "serif"]
KIND_LABELS = {"kill": "STRĄCENIE", "target": "CEL", "duel": "POJEDYNEK", "manoeuvre": "MANEWR"}
REASONS = {"TARGET_REACHED": "dron dotarł do celu", "ALL_ATTACKERS_DOWN": "wszyscy atakujący strąceni",
           "TIMEOUT": "koniec czasu", "FORFEIT": "walkower", "STRATEGY_ERROR": "błąd strategii"}


def _set3d(line: Any, xs: Any, ys: Any, zs: Any) -> None:
    """``set_data_3d`` with arrays (lines clipped to the camera's limits need arrays, not lists)."""
    line.set_data_3d(np.asarray(xs, dtype=float), np.asarray(ys, dtype=float), np.asarray(zs, dtype=float))


def _clock(seconds: float) -> str:
    seconds = max(seconds, 0.0)
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


def result_lines(banner: str) -> tuple[str, str]:
    """``"ATTACKERS WIN (TARGET_REACHED, t = 21.3 s)"`` -> ("Wygrywają atakujący", "dron dotarł do celu, 21 s")."""
    import re

    match = re.search(r"(\w+) WIN \((\w+), t = ([\d.]+) s\)", banner or "")
    if not match:
        return banner or "", ""
    winner, reason, t = match.groups()
    title = "Wygrywają atakujący" if winner == "ATTACKERS" else "Wygrywają obrońcy"
    return title, f"{REASONS.get(reason, reason.lower())}, {float(t):.1f} s"


class BroadcastView(WindowBase):
    def __init__(self, config: Optional[ArenaConfig] = None, title: str = "Arena Dronów",
                 window_layout: Optional[str] = None, **_ignored: Any) -> None:
        self.config = config or load_config()
        game, arena = self.config.game, self.config.arena
        self.title = title
        self.target = game.target_ned
        self.director = Director(self.target, ((arena.north_min_m, arena.north_max_m),
                                               (arena.east_min_m, arena.east_max_m)), self.config.team_of)
        self.trail_ticks = int(TRAIL_S * game.tick_hz)
        self.trail_length = self.trail_ticks  # replay.py rebuilds this many frames after a jump
        self.history: dict[int, deque[tuple[float, float, float]]] = {}
        self.fallen_at: dict[int, tuple[float, tuple[float, float, float]]] = {}
        self._alive: dict[int, bool] = {}
        self._last_time = 0.0
        self._top: Optional[float] = None
        self._init_window_state(window_layout or self.config.visualization.window_layout)

        plt.ion()
        figsize = (16.0, 9.0)
        area = _x11_work_area() if self._pending_layout == "right_half" else None
        if area is not None:
            _, _, width, height = _right_half(area)
            dpi = float(plt.rcParams["figure.dpi"])
            figsize = (width / dpi, (height - TITLE_BAR_PX - 8) / dpi)
        self.fig = plt.figure(figsize=figsize, facecolor=palette.PAPER)
        try:
            self.fig.canvas.manager.set_window_title(title)
        except AttributeError:
            pass
        self._build()

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        fig = self.fig
        ink, muted = palette.INK, palette.MUTED
        fig.text(0.025, 0.948, "Arena Dronów", fontsize=21, family=SERIF, color=ink, va="center")
        self.title_text = fig.text(0.205, 0.946, self.title, fontsize=11.5, color=muted, va="center")
        self.clock_text = fig.text(0.975, 0.948, "0:00", fontsize=21, family="monospace", color=ink, ha="right",
                                   va="center")
        self.clock_max = fig.text(0.975, 0.905, "z 2:00", fontsize=9, color=muted, ha="right", va="center")
        fig.add_artist(Line2D([0.025, 0.975], [0.885, 0.885], transform=fig.transFigure, color=palette.RULE,
                              linewidth=1.0))

        # Main scene.
        self.ax = fig.add_axes((0.0, 0.035, 0.70, 0.85), projection="3d", facecolor=palette.PAPER)
        self._style_scene()
        self._static_scene()

        # Caption of the current close-up (bottom left of the scene).
        self.caption_bar = Rectangle((0.03, 0.068), 0.004, 0.055, transform=fig.transFigure, color=palette.YELLOW,
                                     visible=False)
        fig.add_artist(self.caption_bar)
        self.caption_kind = fig.text(0.042, 0.108, "", fontsize=8.5, color=palette.BROWN, weight="bold",
                                     va="center")
        self.caption_text = fig.text(0.042, 0.081, "", fontsize=13, color=ink, va="center")

        # Right column: minimap, score, moments.
        self.mini = fig.add_axes((0.735, 0.425, 0.24, 0.43))
        self._style_minimap()
        fig.text(0.735, 0.385, "W POWIETRZU", fontsize=8.5, color=muted, weight="bold")
        self.score_att = fig.text(0.735, 0.335, "", fontsize=15, color=palette.ATTACKERS, va="center")
        self.score_def = fig.text(0.86, 0.335, "", fontsize=15, color=palette.DEFENDERS, va="center")
        self.closest_text = fig.text(0.735, 0.29, "", fontsize=10, color=muted, va="center")
        fig.add_artist(Line2D([0.735, 0.975], [0.262, 0.262], transform=fig.transFigure, color=palette.RULE,
                              linewidth=1.0))
        fig.text(0.735, 0.235, "MOMENTY MECZU", fontsize=8.5, color=muted, weight="bold")
        self.moment_texts = [fig.text(0.735, 0.2 - 0.034 * k, "", fontsize=9.5, color=ink, va="center")
                             for k in range(5)]
        self.stats_text = fig.text(0.975, 0.012, "", fontsize=7, color=palette.FAINT, ha="right")

        # Result card (shown over the scene at the end).
        self.result_card = FancyBboxPatch((0.2, 0.43), 0.3, 0.17, boxstyle="square,pad=0", transform=fig.transFigure,
                                          facecolor=palette.CARD, edgecolor=palette.RULE, linewidth=1.0, alpha=0.96,
                                          visible=False)
        fig.add_artist(self.result_card)
        self.result_rule = Rectangle((0.2, 0.43), 0.3, 0.006, transform=fig.transFigure, color=palette.YELLOW,
                                     visible=False)
        fig.add_artist(self.result_rule)
        self.result_title = fig.text(0.35, 0.535, "", fontsize=28, family=SERIF, color=ink, ha="center",
                                     va="center", visible=False)
        self.result_detail = fig.text(0.35, 0.475, "", fontsize=12, color=muted, ha="center", va="center",
                                      visible=False)

        legend = [
            Line2D([], [], marker="o", color=palette.ATTACKERS, markeredgecolor=palette.CARD, linewidth=1.4,
                   label="atakujący"),
            Line2D([], [], marker="o", color=palette.DEFENDERS, markeredgecolor=palette.CARD, linewidth=1.4,
                   label="obrońcy"),
            Line2D([], [], marker="o", color=palette.TARGET, linestyle="", markersize=8, label="cel (kula 5 m)"),
            Line2D([], [], marker="X", color=palette.DEAD, linestyle="", label="strącony"),
        ]
        fig.legend(handles=legend, loc="upper left", bbox_to_anchor=(0.022, 0.875), ncol=4, frameon=False,
                   fontsize=9, labelcolor=muted, handlelength=1.6, columnspacing=1.6)

    def _style_scene(self) -> None:
        ax = self.ax
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_pane_color((1.0, 1.0, 1.0, 0.0))
        ax.zaxis.set_pane_color(palette.GROUND)          # the ground under the visible part of the arena
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.line.set_color((1.0, 1.0, 1.0, 0.0))
            axis._axinfo["tick"].update(inward_factor=0.0, outward_factor=0.0)
            axis.set_major_locator(MultipleLocator(1000.0))   # no ticks; the ground grid is drawn below
            axis.set_tick_params(colors=(1, 1, 1, 0), length=0)
        ax.grid(False)
        try:
            ax.set_proj_type("persp", focal_length=0.6)
        except TypeError:
            pass

    def _static_scene(self) -> None:
        """Arena border, target sphere (three rings and a stem) and the defenders' no-fire zone."""
        ax, arena, game = self.ax, self.config.arena, self.config.game
        clip = dict(axlim_clip=True)
        n0, n1, e0, e1 = arena.north_min_m, arena.north_max_m, arena.east_min_m, arena.east_max_m
        # Ground grid and arena border: plain two-point lines fitted to the camera in _fit_ground()
        # (a clipped line needs many points, and masked points make drawing several times slower).
        grid_style = dict(color=palette.RULE, linewidth=0.6)
        self.grid_lines = [ax.plot([], [], [], **grid_style)[0] for _ in range(2 * GRID_POOL)]
        self.border_lines = [ax.plot([], [], [], color=palette.BROWN, linewidth=1.0, linestyle=(0, (5, 4)),
                                     alpha=0.7)[0] for _ in range(4)]
        tn, te, td = self.target
        up = -td
        angle = np.linspace(0, 2 * np.pi, 72)
        r = game.target_radius_m
        c, s_ = r * np.cos(angle), r * np.sin(angle)
        for xs, ys, zs in ((te + c, tn + s_, up + 0 * angle),      # horizontal ring
                           (te + c, tn + 0 * angle, up + s_),      # east-up ring
                           (te + 0 * angle, tn + c, up + s_)):     # north-up ring
            ax.plot(xs, ys, zs, color=palette.TARGET, linewidth=1.2, alpha=0.9, **clip)
        ax.plot([te], [tn], [up], marker="o", color=palette.TARGET, markersize=5, **clip)
        ax.plot([te, te], [tn, tn], [0, up - r], color=palette.TARGET, linewidth=1.0, linestyle=":", **clip)
        exclusion = game.defender_exclusion_radius_m
        if exclusion > 0:
            ax.plot(te + exclusion * np.cos(angle), tn + exclusion * np.sin(angle), 0 * angle, color=palette.GREEN,
                    linewidth=0.9, linestyle=(0, (3, 3)), alpha=0.8, **clip)
        self.hit_marks = ax.plot([], [], [], marker="x", color=palette.BROWN, markersize=9, mew=1.6, linestyle="",
                                 **clip)[0]
        self.rings: dict[int, Any] = {}
        self.trails: dict[int, Any] = {}
        self.markers: dict[int, Any] = {}
        self.drops: dict[int, Any] = {}
        self.shadows: dict[int, Any] = {}
        self.ticks: dict[int, Any] = {}
        self.labels: dict[int, Any] = {}

    def _style_minimap(self) -> None:
        mini, arena, game = self.mini, self.config.arena, self.config.game
        mini.set_facecolor(palette.GROUND)
        for spine in mini.spines.values():
            spine.set_color(palette.RULE_STRONG)
            spine.set_linewidth(0.8)
        mini.set_xticks([])
        mini.set_yticks([])
        margin = 6.0
        mini.set_xlim(arena.east_min_m - margin, arena.east_max_m + margin)
        mini.set_ylim(arena.north_min_m - margin, arena.north_max_m + margin)
        mini.set_aspect("equal", adjustable="box")
        mini.set_anchor("W")
        mini.add_patch(Rectangle((arena.east_min_m, arena.north_min_m), arena.east_max_m - arena.east_min_m,
                                 arena.north_max_m - arena.north_min_m, fill=False, edgecolor=palette.BROWN,
                                 linestyle=(0, (4, 3)), linewidth=0.8, alpha=0.7))
        tn, te, _ = self.target
        mini.add_patch(Circle((te, tn), game.target_radius_m * 1.6, color=palette.TARGET))
        if game.defender_exclusion_radius_m > 0:
            mini.add_patch(Circle((te, tn), game.defender_exclusion_radius_m, fill=False, edgecolor=palette.GREEN,
                                  linestyle=(0, (2, 2)), linewidth=0.8))
        mini.text(arena.east_max_m + margin - 2, arena.north_max_m + margin - 4, "N ↑", fontsize=8,
                  color=palette.MUTED, ha="right", va="top")
        self.view_box = Rectangle((0, 0), 1, 1, fill=False, edgecolor=palette.BROWN, linewidth=1.2)
        mini.add_patch(self.view_box)
        self.mini_trails: dict[int, Any] = {}
        self.mini_dots: dict[int, Any] = {}

    def _ensure(self, drone_id: int) -> None:
        if drone_id in self.markers:
            return
        ax, clip = self.ax, dict(axlim_clip=True)
        self.trails[drone_id] = ax.plot([], [], [], linewidth=1.5, alpha=0.55, solid_capstyle="round", **clip)[0]
        self.drops[drone_id] = ax.plot([], [], [], linewidth=0.7, alpha=0.45, **clip)[0]
        self.shadows[drone_id] = ax.plot([], [], [], marker="o", markersize=4, alpha=0.3, linestyle="", **clip)[0]
        self.ticks[drone_id] = ax.plot([], [], [], linewidth=2.0, alpha=0.9, solid_capstyle="round", **clip)[0]
        self.markers[drone_id] = ax.plot([], [], [], marker="o", markersize=9, markeredgecolor=palette.CARD,
                                         markeredgewidth=1.2, linestyle="", **clip)[0]
        self.labels[drone_id] = ax.text(0, 0, 0, str(drone_id), fontsize=8.5, weight="bold", ha="center",
                                        va="bottom", axlim_clip=True)
        self.rings[drone_id] = ax.plot([], [], [], linewidth=1.4, **clip)[0]
        self.mini_trails[drone_id] = self.mini.plot([], [], linewidth=0.9, alpha=0.5)[0]
        self.mini_dots[drone_id] = self.mini.plot([], [], marker="o", markersize=4.5, linestyle="",
                                                  markeredgecolor=palette.CARD, markeredgewidth=0.6)[0]

    # ------------------------------------------------------------------ frames
    def _team(self, drone_id: int, state: dict[str, Any]) -> str:
        return state.get("team") or self.config.team_of(drone_id)

    def render(self, drones_state: dict[Any, dict[str, Any]], hud: Optional[dict[str, Any]] = None) -> None:
        hud = hud or {}
        drones = {int(i): s for i, s in drones_state.items()}
        time_s = float(hud.get("time", self._last_time))
        if time_s < self._last_time - 1e-6:
            self.reset()
        self._last_time = time_s
        shot = self.director.update(time_s, drones)
        for drone_id, state in drones.items():
            self._draw_drone(drone_id, state, time_s, shot)
        heights = [-float(s["pos"][2]) for s in drones.values() if s.get("alive", True)]
        self._apply_camera(shot, time_s, max(heights + [-self.target[2] + self.config.game.target_radius_m]))
        self._draw_hud(drones, hud, shot)

    def _draw_drone(self, drone_id: int, state: dict[str, Any], time_s: float, shot: Shot) -> None:
        self._ensure(drone_id)
        alive = bool(state.get("alive", True))
        north, east, down = (float(c) for c in state["pos"])
        up = -down
        vel = state.get("vel", (0.0, 0.0, 0.0))
        if self._alive.get(drone_id, True) and not alive:
            self.fallen_at[drone_id] = (time_s, (north, east, up))
        self._alive[drone_id] = alive
        trail = self.history.setdefault(drone_id, deque(maxlen=self.trail_ticks))
        if alive or not trail:
            trail.append((east, north, up))
        colour = palette.TEAM_COLORS[self._team(drone_id, state)] if alive else palette.DEAD
        xs, ys, zs = (np.array(c) for c in zip(*trail))
        _set3d(self.trails[drone_id], xs, ys, zs)
        self.trails[drone_id].set_color(colour)
        self.trails[drone_id].set_alpha(0.55 if alive else 0.25)
        focus = drone_id in shot.drones
        _set3d(self.markers[drone_id], [east], [north], [up])
        self.markers[drone_id].set_color(colour)
        self.markers[drone_id].set_marker("o" if alive else "X")
        self.markers[drone_id].set_markersize(12 if focus else 9)
        self.markers[drone_id].set_markeredgecolor(palette.YELLOW if focus and alive else palette.CARD)
        _set3d(self.drops[drone_id], [east, east], [north, north], [0.0, up])
        self.drops[drone_id].set_color(colour)
        _set3d(self.shadows[drone_id], [east], [north], [0.0])
        self.shadows[drone_id].set_color(palette.INK)
        if alive:
            _set3d(self.ticks[drone_id], [east, east + HEADING_S * vel[1]], [north, north + HEADING_S * vel[0]],
                                             [up, up - HEADING_S * vel[2]])
        else:
            _set3d(self.ticks[drone_id], [], [], [])
        self.ticks[drone_id].set_color(colour)
        self.labels[drone_id].set_position_3d((east, north, up + 2.2))
        self.labels[drone_id].set_color(colour)
        self.labels[drone_id].set_alpha(1.0 if alive else 0.6)
        # Expanding ring on the ground where the drone fell.
        fallen = self.fallen_at.get(drone_id)
        if fallen is not None and 0.0 <= time_s - fallen[0] < KILL_RING_S:
            age = (time_s - fallen[0]) / KILL_RING_S
            angle = np.linspace(0, 2 * np.pi, 48)
            radius = 2.0 + 10.0 * age
            fn, fe, _ = fallen[1]
            _set3d(self.rings[drone_id], fe + radius * np.cos(angle), fn + radius * np.sin(angle), 0 * angle)
            self.rings[drone_id].set_color(palette.YELLOW)
            self.rings[drone_id].set_alpha(1.0 - age)
        else:
            _set3d(self.rings[drone_id], [], [], [])
        self.mini_trails[drone_id].set_data(xs, ys)
        self.mini_trails[drone_id].set_color(colour)
        self.mini_dots[drone_id].set_data([east], [north])
        self.mini_dots[drone_id].set_color(colour)
        self.mini_dots[drone_id].set_marker("o" if alive else "x")

    def _fit_ground(self, x0: float, x1: float, y0: float, y1: float) -> None:
        """Ground grid lines and arena border cut to the camera's east (x) and north (y) limits."""
        span = max(x1 - x0, y1 - y0)
        spacing = next((step for step in (5.0, 10.0, 20.0, 50.0) if span / step < GRID_POOL - 1), 100.0)
        east = np.arange(math.ceil(x0 / spacing) * spacing, x1, spacing)
        north = np.arange(math.ceil(y0 / spacing) * spacing, y1, spacing)
        segments = [((e, e), (y0, y1)) for e in east] + [((x0, x1), (n, n)) for n in north]
        for index, line in enumerate(self.grid_lines):
            if index < len(segments):
                _set3d(line, *segments[index], (0.0, 0.0))
                line.set_visible(True)
            else:
                line.set_visible(False)
        arena = self.config.arena
        n0, n1, e0, e1 = arena.north_min_m, arena.north_max_m, arena.east_min_m, arena.east_max_m
        lo_e, hi_e, lo_n, hi_n = max(e0, x0), min(e1, x1), max(n0, y0), min(n1, y1)
        edges = (((e0, e0), (lo_n, hi_n), x0 <= e0 <= x1 and lo_n < hi_n),
                 ((e1, e1), (lo_n, hi_n), x0 <= e1 <= x1 and lo_n < hi_n),
                 ((lo_e, hi_e), (n0, n0), y0 <= n0 <= y1 and lo_e < hi_e),
                 ((lo_e, hi_e), (n1, n1), y0 <= n1 <= y1 and lo_e < hi_e))
        for line, (xs, ys, shown) in zip(self.border_lines, edges):
            line.set_visible(shown)
            if shown:
                _set3d(line, xs, ys, (0.0, 0.0))

    def _apply_camera(self, shot: Shot, time_s: float, highest: float) -> None:
        arena = self.config.arena
        cn, ce, _ = shot.centre
        r = shot.radius
        ax = self.ax
        ax.set_xlim(ce - r, ce + r)
        ax.set_ylim(cn - r, cn + r)
        # Smooth ceiling: just above the highest drone (and the target), never lower than 20 m.
        goal = float(np.clip(highest + 8.0, 20.0, arena.alt_max_m))
        self._top = goal if self._top is None else self._top + 0.25 * (goal - self._top)
        top = self._top
        ax.set_zlim(0.0, top)
        ax.set_box_aspect((1.0, 1.0, min(Z_EXAGGERATION * top / (2.0 * r), 0.8)), zoom=1.3)
        # Close-ups: lower and slowly circling; the wide shot is steady. Both blend with the radius.
        closeness = float(np.clip((60.0 - r) / 45.0, 0.0, 1.0))
        elev = WIDE_VIEW[0] + closeness * (CLOSE_VIEW[0] - WIDE_VIEW[0])
        azim = WIDE_VIEW[1] + closeness * (CLOSE_VIEW[1] - WIDE_VIEW[1] + 14.0 * math.sin(time_s / 3.0))
        ax.view_init(elev=elev, azim=azim)
        e0, e1 = max(ce - r, arena.east_min_m), min(ce + r, arena.east_max_m)
        n0, n1 = max(cn - r, arena.north_min_m), min(cn + r, arena.north_max_m)
        self.view_box.set_bounds(e0, n0, max(e1 - e0, 1.0), max(n1 - n0, 1.0))
        self._fit_ground(ce - r, ce + r, cn - r, cn + r)
        self.view_box.set_edgecolor(palette.YELLOW if shot.close_up else palette.BROWN)

    def _draw_hud(self, drones: dict[int, dict[str, Any]], hud: dict[str, Any], shot: Shot) -> None:
        time_s = float(hud.get("time", self._last_time))
        self.clock_text.set_text(_clock(time_s))
        self.clock_max.set_text(f"z {_clock(float(hud.get('max_time', self.config.game.max_time_s)))}")
        if hud.get("title"):
            self.title_text.set_text(hud["title"])
        teams = {i: self._team(i, s) for i, s in drones.items()}
        for text, team, name in ((self.score_att, "attackers", "atakujący"),
                                 (self.score_def, "defenders", "obrońcy")):
            total = sum(1 for t in teams.values() if t == team)
            alive = sum(1 for i, t in teams.items() if t == team and drones[i].get("alive", True))
            text.set_text(f"{alive} z {total}  {name}")
        distances = [math.dist(tuple(s["pos"]), self.target) for i, s in drones.items()
                     if teams[i] == "attackers" and s.get("alive", True)]
        self.closest_text.set_text(
            f"najbliższy atakujący: {min(distances):.0f} m od celu" if distances else "brak atakujących w powietrzu")
        moments = self.director.moments[-5:]
        for k, text in enumerate(self.moment_texts):
            if k < len(moments):
                t, kind, caption = moments[-1 - k]
                text.set_text(f"{_clock(t)}   {caption}")
                text.set_color(palette.INK if k == 0 else palette.MUTED)
            else:
                text.set_text("")
        visible = bool(shot.caption)
        self.caption_bar.set_visible(visible)
        self.caption_kind.set_text(KIND_LABELS.get(shot.kind, "") if visible else "")
        self.caption_text.set_text(shot.caption)
        hits = hud.get("hits") or []
        if hits:
            xs, ys, zs = zip(*((p[1], p[0], -p[2]) for p in hits))
            _set3d(self.hit_marks, np.array(xs), np.array(ys), np.array(zs))
        banner = hud.get("banner")
        if banner:
            title, detail = result_lines(banner)
            self.result_title.set_text(title)
            self.result_detail.set_text(detail)
        for artist in (self.result_card, self.result_rule, self.result_title, self.result_detail):
            artist.set_visible(bool(banner))

    def reset(self) -> None:
        """A new match (or a replay jumping back): clear trails, rings and the director."""
        self.director.reset()
        self.history.clear()
        self.fallen_at.clear()
        self._alive.clear()
        _set3d(self.hit_marks, [], [], [])

    # ------------------------------------------------------------------ window
    def present(self) -> None:
        self.fig.canvas.draw_idle()

    def update_frame(self, drones_state: dict[Any, dict[str, Any]], hud: Optional[dict[str, Any]] = None) -> None:
        started = time.perf_counter()
        self.render(drones_state, hud)
        self.fig.canvas.draw()
        drawn = time.perf_counter()
        self.fig.canvas.flush_events()
        shown = time.perf_counter()
        self.full_redraws += 1
        self._draw_ms = _smooth(self._draw_ms, 1000.0 * (drawn - started))
        self._screen_ms = _smooth(self._screen_ms, 1000.0 * (shown - drawn))
        self.stats_text.set_text(self._stats_line())
        self.apply_window_layout()
