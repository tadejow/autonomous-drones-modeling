"""The arena's match in the showcase style (Misja 9), drawn in its own process.

``pipeline.drones_battle`` draws a match through a *visualizer* object: ``new_match``, ``publish``
(newest state, ~10 per second), ``show_final``. :class:`ArenaShowcase` offers the same calls,
so ``run_match(..., visualizer=ArenaShowcase(...))`` runs a normal match (the same referee,
strategies and SITL backend as in class) while the picture comes from :class:`ArenaView`:
one 3D scene like missions 1-8 instead of the arena's two technical views.

The scene runs in a child process, like the arena's own window: drawing takes tens of
milliseconds and must never delay the match loop. The main process (``ArenaShowcase``) also
draws the battle on the MAVProxy map (dead drones grey, a cross where they were hit) and
tells the recorder when the fight starts and when the result has been on screen long enough.
"""

from __future__ import annotations

import math
import multiprocessing as mp
import queue
import re
import threading
from typing import Any, Optional, Sequence

import numpy as np

from pipeline.presentation_gifs.showcase.palette import ACCENT, INK, MUTED, ORANGE, RED, rgb

DEAD = "#9aa0a6"
TEAM_COLOURS = {"attackers": RED, "defenders": ACCENT}
TEAM_NAMES = {"attackers": "atakujący", "defenders": "obrońca"}
THREAT_RANGE_M = 70.0     # a defender's line to its nearest attacker appears closer than this
FINAL_HOLD_S = 6.0        # the result stays this long in the GIF
VIEW = (30.0, -52.0)      # camera (elevation, azimuth): the long arena runs across the wide window
ZOOM = 1.62
Z_EXAGGERATION = 2.2
LIFT = 0.07               # the ground is the bottom of the 3D box: move the scene up, off the HUD

HIT = re.compile(r"drone (\d+) shot down drone (\d+)")
MUTUAL = re.compile(r"kamikaze drone (\d+) destroyed with drone (\d+)")
REACHED = re.compile(r"drone (\d+) reached the target")
RESULT = re.compile(r"(\w+) WIN \((\w+), t = ([\d.]+) s\)")
WINNERS = {"ATTACKERS": "Wygrywają atakujący", "DEFENDERS": "Wygrywają obrońcy"}
REASONS = {"TARGET_REACHED": "dron dotarł do celu", "ALL_ATTACKERS_DOWN": "wszyscy atakujący strąceni",
           "TIMEOUT": "koniec czasu", "FORFEIT": "walkower", "STRATEGY_ERROR": "błąd strategii"}


def ned_up(pos: Sequence[float]) -> tuple[float, float, float]:
    """Arena state (north, east, down) -> scene point (north, east, up)."""
    return float(pos[0]), float(pos[1]), -float(pos[2])


def describe(line: str, team_of) -> Optional[tuple[str, str]]:
    """An arena event line in Polish for the flash, with its colour (None: the result says it)."""
    m = MUTUAL.search(line)
    if m:
        return f"Kamikadze: obrońca {m.group(1)} zderza się z atakującym {m.group(2)}", ACCENT
    m = HIT.search(line)
    if m:
        actor, victim = int(m.group(1)), int(m.group(2))
        return f"{TEAM_NAMES[team_of(actor)].capitalize()} {actor} strąca drona {victim}", TEAM_COLOURS[team_of(actor)]
    m = REACHED.search(line)
    if m:
        return f"Atakujący {m.group(1)} dociera do celu", ORANGE
    return None


def result_text(banner: str) -> str:
    m = RESULT.search(banner or "")
    if not m:
        return banner or ""
    winner, reason, t = m.groups()
    return f"{WINNERS.get(winner, winner)}: {REASONS.get(reason, reason.lower())} ({float(t):.0f} s)"


def attitude_from_velocity(vel: Sequence[float], last_yaw: float) -> tuple[tuple[float, float, float], float]:
    """Roll, pitch, yaw of a copter flying with ``vel`` (NED): nose along the path, tilted forward."""
    vn, ve = float(vel[0]), float(vel[1])
    speed = math.hypot(vn, ve)
    yaw = math.atan2(ve, vn) if speed > 0.6 else last_yaw
    pitch = -math.radians(min(25.0, 2.2 * speed))
    return (0.0, pitch, yaw), yaw


# --------------------------------------------------------------------------- the scene (child process)
class ArenaView:
    def __init__(self, config, title: str, subtitle: str) -> None:
        from pipeline.presentation_gifs.showcase.stage import Quad, Sparkline, Stage, Trail
        from mpl_toolkits.mplot3d.art3d import Line3DCollection

        self.config = config
        arena, game = config.arena, config.game
        self.target = ned_up(game.target_ned)
        self.team_of = config.team_of
        extent = (arena.east_min_m - 15, arena.east_max_m + 15, arena.north_min_m - 10, arena.north_max_m + 10,
                  arena.alt_max_m)
        self.stage = stage = Stage(title, subtitle, extent, view=VIEW, sway_deg=4.0, z_exaggeration=Z_EXAGGERATION,
                                   grid=25.0, zoom=ZOOM)
        x, y, w, h = stage.ax.get_position().bounds
        stage.ax.set_position([x, y + LIFT, w, h])
        self._scenery(Line3DCollection)
        stage.legend_entry("atakujący", RED)
        stage.legend_entry("obrońcy", ACCENT)
        stage.legend_entry("cel", ORANGE, "o")
        stage.legend_entry("strącony", DEAD)
        self.quads: dict[int, Any] = {}
        self.trails: dict[int, Any] = {}
        self.labels: dict[int, Any] = {}
        self.yaw: dict[int, float] = {}
        self.alive: dict[int, bool] = {}
        for drone_id in config.all_ids:
            colour = TEAM_COLOURS[self.team_of(drone_id)]
            self.trails[drone_id] = Trail(stage, colour, length=900, width=2.0)
            self.quads[drone_id] = Quad(stage, colour, arm=5.0, nose_colour="tint")
            self.labels[drone_id] = stage.ax.text(0, 0, 0, str(drone_id), color=colour, fontsize=10.5,
                                                  weight="bold", ha="center", va="bottom", zorder=9)
            self.yaw[drone_id] = math.pi if self.team_of(drone_id) == "attackers" else 0.0
            self.alive[drone_id] = True
        self.threats = Line3DCollection([], linewidths=1.3, linestyles=(0, (4, 3)), zorder=4.5)
        stage.ax.add_collection3d(self.threats, autolim=False)
        self.gap_label = stage.ax.text(0, 0, 0, "", color=ACCENT, fontsize=9.5, ha="center", va="bottom", zorder=9)
        self.hits_drawn = 0
        self.shown: set[str] = set()
        self.fighting = False
        self.final = False
        self.distance = Sparkline(stage, "najbliższy atakujący - cel", (0.0, 230.0), colour=RED,
                                  window_s=game.max_time_s, reference=game.target_radius_m)
        stage.hud({"czas": "0:00 / 2:00", "atakujący": "3 z 3", "obrońcy": "3 z 3", "najmniejszy odstęp": "-"})

    def _scenery(self, Line3DCollection) -> None:
        from matplotlib.colors import to_rgba
        from pipeline.presentation_gifs.showcase.stage import circle_points

        stage, arena, game = self.stage, self.config.arena, self.config.game
        n0, n1, e0, e1 = arena.north_min_m, arena.north_max_m, arena.east_min_m, arena.east_max_m
        fence = [(n0, e0, 0.05), (n0, e1, 0.05), (n1, e1, 0.05), (n1, e0, 0.05), (n0, e0, 0.05)]
        stage.line(fence, MUTED, width=1.2, style=(0, (6, 4)), alpha=0.8, zorder=1)
        stage.ax.text(e1, n1 - 6, 0.05, "granica areny", color=MUTED, fontsize=8.5, ha="right", zorder=1)
        # start rows: attackers in the north, defenders at their base (around the target)
        from pipeline.drones_battle.core.layout import drone_slots

        for slot in drone_slots(self.config):
            n, e, _ = slot.start_ned
            colour = TEAM_COLOURS[slot.team]
            stage.ground_polygon([(n - 3, e - 3), (n - 3, e + 3), (n + 3, e + 3), (n + 3, e - 3)], colour,
                                 alpha=0.22, zorder=1)
        tn, te, tu = self.target
        # target: a pole, three rings of the target sphere, the defenders' no-camping circle
        stage.line([(tn, te, 0), (tn, te, tu)], ORANGE, width=1.2, alpha=0.8, zorder=3)
        r = game.target_radius_m
        ring = circle_points(r, 48)
        segments = [[(te + a[0], tn + a[1], tu), (te + b[0], tn + b[1], tu)] for a, b in zip(ring[:-1], ring[1:])]
        for angle in (0.0, math.pi / 2):  # two vertical great circles
            c, s = math.cos(angle), math.sin(angle)
            pts = [(te + r * math.cos(t) * c, tn + r * math.cos(t) * s, tu + r * math.sin(t))
                   for t in np.linspace(0, 2 * math.pi, 49)]
            segments += [[a, b] for a, b in zip(pts[:-1], pts[1:])]
        stage.ax.add_collection3d(Line3DCollection(segments, colors=[to_rgba(ORANGE, 0.55)], linewidths=1.0,
                                                   zorder=6), autolim=False)
        stage.points([(tn, te, tu)], ORANGE, size=230, marker="*", zorder=8)
        if game.defender_exclusion_radius_m > 0:
            ex = circle_points(game.defender_exclusion_radius_m, 48)
            stage.line([(tn + p[1], te + p[0], 0.05) for p in ex], ACCENT, width=1.0, style=(0, (3, 3)),
                       alpha=0.6, zorder=1)
        stage.label((tn, te + 7, tu + 3), "cel", colour=ORANGE, size=11, weight="bold")

    # ----------------------------------------------------------------- per frame
    def fight(self) -> None:
        self.fighting = True
        self.stage.action()
        self.stage.flash("Start! Atakujący lecą do celu, obrońcy przechwytują", colour=INK, seconds=3.5)

    def update(self, drones: dict, hud: dict) -> None:
        stage = self.stage
        attackers, defenders = [], []
        for raw_id, state in drones.items():
            drone_id = int(raw_id)
            p = ned_up(state["pos"])
            alive = bool(state.get("alive", True))
            att, self.yaw[drone_id] = attitude_from_velocity(state.get("vel", (0, 0, 0)), self.yaw[drone_id])
            if self.alive[drone_id] and not alive:
                self._killed(drone_id, p)
            self.alive[drone_id] = alive
            self.trails[drone_id].add(p)
            self.quads[drone_id].update(p, att)
            label = self.labels[drone_id]
            label.set_position_3d((p[1], p[0], p[2] + 3.5))
            if alive:
                (attackers if self.team_of(drone_id) == "attackers" else defenders).append((drone_id, np.array(p)))
        self._threats(attackers, defenders)
        for position in hud.get("hits", [])[self.hits_drawn:]:
            n, e, up = ned_up(position)
            stage.points([(n, e, up)], INK, size=70, marker="x", zorder=8.2)
        self.hits_drawn = len(hud.get("hits", []))
        for line in hud.get("events", []):
            if line in self.shown:
                continue
            self.shown.add(line)
            if REACHED.search(line):
                stage.pulse(self.target, ORANGE, radius=16, seconds=1.8, rings=3)
            message = describe(line, self.team_of)
            if message is not None:
                stage.flash(message[0], colour=message[1], seconds=3.0)
        t = float(hud.get("time", 0.0))
        alive = hud.get("alive", {})
        total = len(self.config.game.attacker_ids)
        values = {"czas": f"{int(t // 60)}:{int(t % 60):02d} / {int(hud.get('max_time', 120) // 60)}:"
                          f"{int(hud.get('max_time', 120) % 60):02d}",
                  "atakujący": f"{alive.get('attackers', total)} z {total}",
                  "obrońcy": f"{alive.get('defenders', total)} z {total}"}
        values["najmniejszy odstęp"] = self._gap_text
        stage.hud(values)
        if self.fighting and attackers:
            d = min(float(np.linalg.norm(p - np.array(self.target))) for _, p in attackers)
            self.distance.add(t, d, f"{d:.0f} m")

    def _threats(self, attackers, defenders) -> None:
        from matplotlib.colors import to_rgba

        segments, colours = [], []
        best = None
        for d_id, d_p in defenders:
            if not attackers:
                break
            a_id, a_p = min(attackers, key=lambda item: float(np.linalg.norm(item[1] - d_p)))
            dist = float(np.linalg.norm(a_p - d_p))
            if best is None or dist < best[0]:
                best = (dist, d_id, a_id, d_p, a_p)
            if dist < THREAT_RANGE_M:
                segments.append([(d_p[1], d_p[0], d_p[2]), (a_p[1], a_p[0], a_p[2])])
                colours.append(to_rgba(ACCENT, 0.25 + 0.6 * (1 - dist / THREAT_RANGE_M)))
        self.threats.set_segments(segments)
        self.threats.set_color(colours)
        if best is not None and best[0] < THREAT_RANGE_M:
            dist, d_id, a_id, d_p, a_p = best
            mid = (d_p + a_p) / 2
            self.gap_label.set_text(f"{dist:.0f} m")
            self.gap_label.set_position_3d((mid[1], mid[0], mid[2] + 2.0))
        else:
            self.gap_label.set_text("")
        self._gap_text = f"{best[2]} i {best[1]}: {best[0]:.1f} m" if best is not None else "-"

    _gap_text = "-"

    def _killed(self, drone_id: int, p: Sequence[float]) -> None:
        stage = self.stage
        colour = TEAM_COLOURS[self.team_of(drone_id)]
        stage.pulse(p, colour, radius=14, seconds=1.4, rings=3)
        self.quads[drone_id].recolour(DEAD)
        self.trails[drone_id].recolour(DEAD)
        self.labels[drone_id].set_color(DEAD)

    def show_result(self, hud: dict) -> None:
        self.final = True
        self.stage.flash(result_text(hud.get("banner", "")), colour=INK, seconds=FINAL_HOLD_S + 5)


def _view_main(config, title: str, subtitle: str, frames, control, ready) -> None:
    """Child process: draws every newest state until ``stop``."""
    view = ArenaView(config, title, subtitle)
    ready.set()
    frozen = False
    while True:
        try:
            command = control.get_nowait()
        except queue.Empty:
            command = None
        if command is not None:
            if command[0] == "stop":
                break
            if command[0] == "fight":
                view.fight()
            elif command[0] == "final":
                frozen = True
                view.update(command[1], command[2])
                view.show_result(command[2])
            continue
        try:
            _, drones, hud = frames.get_nowait()
        except queue.Empty:
            drones = None
        if drones is not None and not frozen:
            view.update(drones, hud)
        view.stage.tick()
    import matplotlib.pyplot as plt

    plt.close("all")


# --------------------------------------------------------------------------- the match side (main process)
class ArenaShowcase:
    """Stands in for the arena's ``VisualizerProcess`` (same methods) and draws on the map too."""

    def __init__(self, config, title: str, subtitle: str, link=None) -> None:
        context = mp.get_context("spawn")
        self.config = config
        self._frames = context.Queue(maxsize=1)
        self._control = context.Queue()
        self._ready = context.Event()
        self._process = context.Process(target=_view_main, name="showcase-arena",
                                        args=(config, title, subtitle, self._frames, self._control, self._ready),
                                        daemon=True)
        self._process.start()
        self.link = link
        self.fighting = False
        self.dead: set[int] = set()
        self.hits = 0

    # the calls run_match makes
    def wait_ready(self, timeout: float = 60.0) -> bool:
        return self._ready.wait(timeout)

    def new_match(self, title: str, timeout: float = 60.0) -> bool:
        return self.wait_ready(timeout)

    def publish(self, drones: dict, hud: dict) -> None:
        if hud.get("banner") is None and not self.fighting:
            self.fighting = True  # the first frame of the match itself (take-off frames carry a banner)
            self._control.put(("fight",))
            _set_capturing(True)
        self._map(drones, hud)
        item = ("frame", drones, hud)
        try:
            self._frames.put_nowait(item)
        except queue.Full:
            try:
                self._frames.get_nowait()
            except queue.Empty:
                pass
            try:
                self._frames.put_nowait(item)
            except queue.Full:
                pass

    def show_final(self, drones: dict, hud: dict) -> None:
        self._map(drones, hud)
        self._control.put(("final", drones, hud))
        threading.Timer(FINAL_HOLD_S, _set_capturing, args=(False,)).start()

    def wait_closed(self, cancel: Optional[Any] = None) -> None:
        return None

    def is_alive(self) -> bool:
        return self._process.is_alive()

    def close(self) -> None:
        if self._process.is_alive():
            self._control.put(("stop",))
            self._process.join(timeout=5.0)
        if self._process.is_alive():
            self._process.terminate()
            self._process.join(timeout=2.0)

    # the MAVProxy map
    def _map(self, drones: dict, hud: dict) -> None:
        if self.link is None:
            return
        for raw_id, state in drones.items():
            drone_id = int(raw_id)
            if not state.get("alive", True) and drone_id not in self.dead:
                self.dead.add(drone_id)
                self.link.recolour(drone_id, rgb(DEAD))
        for k, position in enumerate(hud.get("hits", [])[self.hits:], start=self.hits):
            self.link.marker(f"hit{k}", (position[0], position[1]), rgb(ORANGE), kind="x", size=22)
        self.hits = len(hud.get("hits", []))


def draw_map(link, config) -> None:
    """Fence, target, the defenders' circle and start rows on the MAVProxy map, then fit the view."""
    from pipeline.drones_battle.core.layout import drone_slots

    arena, game = config.arena, config.game
    n0, n1, e0, e1 = arena.north_min_m, arena.north_max_m, arena.east_min_m, arena.east_max_m
    link.clear()
    link.polyline("fence", [(n0, e0), (n0, e1), (n1, e1), (n1, e0)], (235, 235, 235), width=2, closed=True)
    tn, te, _ = game.target_ned
    link.marker("target", (tn, te), rgb(ORANGE), kind="ring", size=26, label="cel")
    if game.defender_exclusion_radius_m > 0:
        link.circle("exclusion", (tn, te), game.defender_exclusion_radius_m, rgb(ACCENT), width=1)
    for slot in drone_slots(config):
        n, e, _ = slot.start_ned
        link.marker(f"start{slot.drone_id}", (n, e), rgb(TEAM_COLOURS[slot.team]), kind="square", size=14)
    link.fit([(n0, e0), (n1, e1)])


def _set_capturing(enabled: bool) -> None:
    try:
        from pipeline.presentation_gifs import recorder
    except Exception:  # noqa: BLE001
        return
    recorder.set_capturing(enabled)
