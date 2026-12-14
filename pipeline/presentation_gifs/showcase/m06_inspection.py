"""Misja 6: inspekcja budynku po helisie, kamera zawsze na budynek.

Dron leci w trybie AUTO po spirali (helisie) wokół budynku: promień 28 m, od 6 do 34 m
wysokości w 2,5 okrążenia. Na początku misji jest polecenie DO_SET_ROI (region of interest)
ze środkiem budynku, więc autopilot sam obraca drona nosem (kamerą) do budynku: kurs
ψ = atan2(Δe, Δn). Co 1,5 s dron "robi zdjęcie": na elewacji pojawia się prostokąt tego, co
widziała kamera, a HUD liczy, jaka część ścian jest już sfotografowana.
"""

from __future__ import annotations

import math

import numpy as np
from matplotlib.colors import to_rgba
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.stage import (
    ACCENT, INK, MUTED, ORANGE, SAND, Quad, Stage, every,
)

SPEEDUP = 3.0  # SITL runs 3x faster than real time (the GIF is sped up anyway)

CENTRE = (45.0, 0.0)          # building centre (north, east)
SIZE = (24.0, 16.0)           # footprint (north-south, east-west) [m]
TALL = 30.0
RADIUS = 28.0
Z0, Z1, TURNS = 6.0, 34.0, 2.5
STEP_DEG = 15.0
SPEED = 4.5
PHOTO_EVERY_S = 1.5
PATCH = (10.0, 9.0)           # what one photo covers on the wall: width, height [m]
WALL = "#dccfb6"


def helix() -> list[tuple[float, float, float]]:
    points = []
    steps = int(round(TURNS * 360 / STEP_DEG))
    for k in range(steps + 1):
        a = math.radians(180.0 + k * STEP_DEG)  # start on the south side, then clockwise (N -> E -> S -> W)
        z = Z0 + (Z1 - Z0) * k / steps
        points.append((CENTRE[0] + RADIUS * math.cos(a), CENTRE[1] + RADIUS * math.sin(a), z))
    return points


def walls():
    """The 4 walls as (name, outward normal (n, e), fixed coordinate, axis along the wall, its range)."""
    hn, he = SIZE[0] / 2, SIZE[1] / 2
    n0, e0 = CENTRE
    return [("N", (1, 0), n0 + hn, "e", (e0 - he, e0 + he)), ("S", (-1, 0), n0 - hn, "e", (e0 - he, e0 + he)),
            ("E", (0, 1), e0 + he, "n", (n0 - hn, n0 + hn)), ("W", (0, -1), e0 - he, "n", (n0 - hn, n0 + hn))]


def hit_wall(p_ne):
    """Wall hit by a horizontal ray from ``p_ne`` towards the building centre: (wall, along-coordinate)."""
    dn, de = CENTRE[0] - p_ne[0], CENTRE[1] - p_ne[1]
    best = None
    for wall in walls():
        name, (nn, ne), fixed, axis, (lo, hi) = wall
        if nn * dn + ne * de >= 0:  # the ray must come from outside, against the normal
            continue
        if axis == "e":
            t = (fixed - p_ne[0]) / dn if dn else None
            along = p_ne[1] + t * de if t is not None else None
        else:
            t = (fixed - p_ne[1]) / de if de else None
            along = p_ne[0] + t * dn if t is not None else None
        if t is not None and t > 0 and lo - 1e-6 <= along <= hi + 1e-6 and (best is None or t < best[0]):
            best = (t, wall, along)
    return (best[1], best[2]) if best else None


def wall_rect(wall, along0, along1, z0, z1, offset=0.15):
    name, (nn, ne), fixed, axis, _ = wall
    if axis == "e":
        n = fixed + nn * offset
        return [(e, n, z) for e, z in ((along0, z0), (along1, z0), (along1, z1), (along0, z1))]
    e = fixed + ne * offset
    return [(e, n, z) for n, z in ((along0, z0), (along1, z0), (along1, z1), (along0, z1))]


class Facade:
    """Building with floors and windows, plus the photo patches; hides what faces away from the camera."""

    def __init__(self, stage: Stage) -> None:
        self.stage = stage
        stage.box(CENTRE, SIZE, TALL, face=WALL, edge="#8c7a5b", alpha=0.97, zorder=6)
        self.lines = {}
        self.patches = {w[0]: [] for w in walls()}
        self.cells = {w[0]: np.zeros((int(TALL), int(w[4][1] - w[4][0])), bool) for w in walls()}
        for wall in walls():
            name, _, _, _, (lo, hi) = wall
            segs = []
            for z in np.arange(3.75, TALL, 3.75):  # floors
                segs.append(wall_rect(wall, lo, hi, z, z, 0.08)[:2])
            for a in np.arange(lo + 2.0, hi - 1.0, 4.0):  # windows: short vertical marks on each floor
                for z in np.arange(1.0, TALL - 1.0, 3.75):
                    r = wall_rect(wall, a, a + 1.6, z, z + 2.0, 0.08)
                    segs += [[r[0], r[1]], [r[1], r[2]], [r[2], r[3]], [r[3], r[0]]]
            lc = Line3DCollection(segs, colors=[to_rgba("#8c7a5b", 0.55)], linewidths=0.7, zorder=6.05)
            stage.ax.add_collection3d(lc, autolim=False)
            self.lines[name] = lc

    def photo(self, p) -> bool:
        hit = hit_wall(p[:2])
        if hit is None:
            return False
        wall, along = hit
        name, _, _, _, (lo, hi) = wall
        a0, a1 = max(lo, along - PATCH[0] / 2), min(hi, along + PATCH[0] / 2)
        z0, z1 = max(0.0, p[2] - PATCH[1] / 2), min(TALL, p[2] + PATCH[1] / 2)
        if a1 <= a0 or z1 <= z0:
            return False
        poly = Poly3DCollection([wall_rect(wall, a0, a1, z0, z1)], facecolors=[to_rgba(ACCENT, 0.2)],
                                edgecolors=[to_rgba(ACCENT, 0.5)], linewidths=0.6, zorder=6.1)
        self.stage.ax.add_collection3d(poly, autolim=False)
        self.patches[name].append(poly)
        self.cells[name][int(z0):int(math.ceil(z1)), int(a0 - lo):int(math.ceil(a1 - lo))] = True
        return True

    def coverage(self) -> float:
        total = sum(c.size for c in self.cells.values())
        return sum(c.sum() for c in self.cells.values()) / total

    def facing(self, eye) -> None:
        """Shows only the walls (lines, patches) turned towards the camera."""
        for name, (nn, ne), *_ in walls():
            visible = ne * eye[0] + nn * eye[1] > 0  # eye = (east, north) of the view direction
            self.lines[name].set_visible(visible)
            for patch in self.patches[name]:
                patch.set_visible(visible)


class DepthTrail:
    """Trail split into a part in front of the building (drawn over it) and a part behind it."""

    def __init__(self, stage: Stage, colour, width: float = 2.4, style="-", fade: bool = True,
                 points=None) -> None:
        self.points: list = list(points or [])
        self.rgba = np.array(to_rgba(colour))
        self.fade = fade
        self.front = Line3DCollection([], linewidths=width, linestyles=style, zorder=6.6)
        self.back = Line3DCollection([], linewidths=width, linestyles=style, zorder=5.4)
        stage.ax.add_collection3d(self.front, autolim=False)
        stage.ax.add_collection3d(self.back, autolim=False)

    def add(self, p) -> None:
        if not self.points or math.dist(self.points[-1], p) > 0.3:
            self.points.append(tuple(p))

    def redraw(self, eye) -> None:
        if len(self.points) < 2:
            return
        p = np.asarray(self.points)
        xyz = np.column_stack([p[:, 1], p[:, 0], p[:, 2]])
        segs = np.stack([xyz[:-1], xyz[1:]], axis=1)
        mid = segs.mean(axis=1)
        ahead = (mid[:, 0] - CENTRE[1]) * eye[0] + (mid[:, 1] - CENTRE[0]) * eye[1] > 0
        alpha = 0.25 + 0.75 * np.linspace(0, 1, len(segs)) ** 1.2 if self.fade else np.full(len(segs), self.rgba[3])
        colours = np.tile(self.rgba, (len(segs), 1))
        colours[:, 3] = alpha
        self.front.set_segments(segs[ahead])
        self.front.set_color(colours[ahead])
        self.back.set_segments(segs[~ahead])
        self.back.set_color(colours[~ahead])


def eye_direction(stage: Stage) -> tuple[float, float]:
    a = math.radians(stage.azim)
    return math.cos(a), math.sin(a)  # (east, north) towards the camera


def main() -> None:
    drones = core.connect(1)
    drone = drones[0]
    path = helix()

    stage = Stage("Misja 6: inspekcja budynku", "helisa wokół budynku, DO_SET_ROI: kamera zawsze na budynek",
                  extent=(-42, 42, -2, 88, 40), view=(20, -60), sway_deg=28, z_exaggeration=1.0, grid=10,
                  zoom=1.6, ruler=10, ruler_at=(88, -42))
    facade = Facade(stage)
    plan = DepthTrail(stage, to_rgba(MUTED, 0.6), width=0.9, style=(0, (3, 3)), fade=False, points=path)
    trail = DepthTrail(stage, ACCENT)
    quad = Quad(stage, ACCENT, arm=2.0)
    (ray,) = stage.ax.plot([], [], [], color=ORANGE, lw=1.4, zorder=6.7)
    stage.legend_entry("plan: helisa", MUTED, (0, (3, 3)))
    stage.legend_entry("dron", ACCENT)
    stage.legend_entry("oś kamery", ORANGE)
    stage.legend_entry("sfotografowane", ACCENT, "o")

    mp = core.MapLink()
    mp.clear()
    hn, he = SIZE[0] / 2, SIZE[1] / 2
    footprint = [(CENTRE[0] - hn, CENTRE[1] - he), (CENTRE[0] - hn, CENTRE[1] + he),
                 (CENTRE[0] + hn, CENTRE[1] + he), (CENTRE[0] + hn, CENTRE[1] - he)]
    mp.polyline("building", footprint, core.rgb(SAND), width=3, closed=True)
    mp.polyline("helix", [(p[0], p[1]) for p in path], (150, 156, 164), width=1)
    mp.fit([(CENTRE[0] - RADIUS - 8, CENTRE[1] - RADIUS - 8), (CENTRE[0] + RADIUS + 8, CENTRE[1] + RADIUS + 8),
            (0.0, 0.0)])

    hud_ready = every(0.25)
    state = {"photos": 0, "next_photo": 0.0}
    first_helix_item = 4  # 1 = speed, 2 = ROI, 3 = first helix point (approach), 4.. = helix

    def draw(on_helix: bool = False) -> None:
        eye = eye_direction(stage)
        pos = drone.position()
        if pos is not None:
            n, e, up = pos
            trail.add(pos)
            quad.update(pos, drone.attitude())
            ahead = (e - CENTRE[1]) * eye[0] + (n - CENTRE[0]) * eye[1] > 0
            quad.frame.set_zorder(7 if ahead else 5.5)
            ray.set_zorder(6.7 if ahead else 5.45)
            hit = hit_wall((n, e))
            if on_helix and hit is not None:
                wall, along = hit
                target = wall_rect(wall, along, along, up, up, 0.15)[0]
                ray.set_data_3d([e, target[0]], [n, target[1]], [up, target[2]])
                if stage.mission_time() >= state["next_photo"]:
                    state["next_photo"] = stage.mission_time() + PHOTO_EVERY_S
                    if facade.photo(pos):
                        state["photos"] += 1
            else:
                ray.set_data_3d([], [], [])
            if hud_ready():
                turns = max(0.0, (drone.mission_item - first_helix_item) * STEP_DEG / 360.0) if on_helix else 0.0
                yaw = math.degrees(drone.attitude()[2]) % 360
                stage.hud({"czas": stage.clock(), "wysokość": f"{up:.0f} m",
                           "okrążenie": f"{min(turns, TURNS):.1f}/{TURNS:.1f}", "kurs ψ": f"{yaw:.0f}°",
                           "zdjęcia": f"{state['photos']}", "elewacja": f"{100 * facade.coverage():.0f} %"})
        trail.redraw(eye)
        plan.redraw(eye)
        facade.facing(eye)
        stage.tick()

    core.take_off(drones, Z0, tick=draw)
    mission = [core.change_speed(SPEED), core.region_of_interest(CENTRE[0], CENTRE[1], TALL / 2)]
    mission += [core.waypoint(*p) for p in path]
    mission += [core.clear_region_of_interest()]
    drone.upload_mission(mission)
    stage.action()
    trail.points = trail.points[-1:]
    drone.start_mission()
    stage.flash("DO_SET_ROI: nos drona (kamera) zawsze w stronę budynku", colour=ACCENT, seconds=4.0)
    last_item = 3 + len(path) - 1
    while True:
        draw(on_helix=drone.mission_item >= first_helix_item)
        pos = drone.position()
        if drone.mission_item >= last_item and pos and math.dist(pos, path[-1]) < 2.5:
            break
    stage.flash(f"{state['photos']} zdjęć, {100 * facade.coverage():.0f} % elewacji w {stage.clock()}",
                colour=INK, seconds=6)
    stage.finish(3.0)
    core.finish(drones)


if __name__ == "__main__":
    main()
