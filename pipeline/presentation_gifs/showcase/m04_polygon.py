"""Misja 4: skanowanie pola o nieregularnym kształcie (wielokąt).

Pas po pasie liczymy, gdzie pozioma linia przecina boki wielokąta: na boku od P1 do P2
punkt na wysokości n leży w tej samej proporcji, co n między n1 a n2 (twierdzenie Talesa),
więc e = e1 + (n - n1) / (n2 - n1) * (e2 - e1). Z tych punktów powstaje trasa "kosiarki"
dopasowana do pola. Dla porównania widać prostokąt opisany na polu i jego (dłuższą) trasę.
"""

from __future__ import annotations

import math

import numpy as np
from matplotlib.path import Path as Polygon

from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.stage import (
    ACCENT, GREEN, MUTED, ORANGE, RED, Quad, Stage, Swath, Trail, every,
)

SPEEDUP = 4.0  # SITL runs 4x faster than real time (the GIF is sped up anyway)

HEIGHT = 30.0
SWATH = 20.0
SPEED = 10.0
PLAN_ON_MAP = (215, 222, 232)  # light: readable on satellite tiles
FIELD = [(15.0, -70.0), (5.0, 30.0), (55.0, 105.0), (150.0, 95.0), (178.0, 5.0), (115.0, -92.0)]  # (north, east)


def crossings(n: float) -> list[float]:
    """East coordinates where the line north = n crosses the edges (Tales: linear proportion)."""
    result = []
    for (n1, e1), (n2, e2) in zip(FIELD, FIELD[1:] + FIELD[:1]):
        if (n1 - n) * (n2 - n) <= 0 and n1 != n2:
            result.append(e1 + (n - n1) / (n2 - n1) * (e2 - e1))
    return sorted(result)


def passes(edges_n: tuple[float, float]) -> list[float]:
    n0, n1 = edges_n
    levels = []
    n = n0 + SWATH / 2
    while n < n1:
        levels.append(n)
        n += SWATH
    return levels


def lawnmower(levels, ends) -> list[tuple[float, float]]:
    """Alternating passes through the (west, east) ends of every level."""
    route = []
    for k, (n, (w, e)) in enumerate(zip(levels, ends)):
        route += [(n, w), (n, e)] if k % 2 == 0 else [(n, e), (n, w)]
    return route


def length(points) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def main() -> None:
    drones = core.connect(1)
    drone = drones[0]
    north = [p[0] for p in FIELD]
    east = [p[1] for p in FIELD]
    box_n, box_e = (min(north), max(north)), (min(east), max(east))
    levels = passes(box_n)
    ends = [(c[0], c[-1]) for c in (crossings(n) for n in levels)]
    route = lawnmower(levels, ends)
    box_route = lawnmower(levels, [box_e] * len(levels))
    route_len, box_len = length(route), length(box_route)
    gain = 100 * (box_len - route_len) / box_len

    stage = Stage("Misja 4: pole o dowolnym kształcie",
                  "pasy przycięte do boków wielokąta: punkty przecięcia z twierdzenia Talesa",
                  extent=(-115, 125, -15, 195, 45), view=(56, -90), sway_deg=10, z_exaggeration=0.5, grid=20,
                  zoom=1.55)
    stage.ground_polygon(FIELD, face="#e3ecd9", edge=GREEN, width=1.8)
    box = [(box_n[0], box_e[0]), (box_n[0], box_e[1]), (box_n[1], box_e[1]), (box_n[1], box_e[0]), (box_n[0], box_e[0])]
    stage.line([(p[0], p[1], 0.1) for p in box], MUTED, width=1.1, style=(0, (5, 4)), label="prostokąt opisany")
    trail = Trail(stage, ACCENT, length=3000, label="dron")
    quad = Quad(stage, ACCENT)
    stage.legend_entry("punkty przecięcia", RED, "o")
    swath = Swath(stage, SWATH / 2, clip=FIELD)

    mp = core.MapLink()
    mp.clear()
    mp.polyline("field", FIELD, core.rgb(GREEN), width=3, closed=True)
    mp.polyline("box", box, (150, 156, 164), width=1)
    mp.fit(FIELD + [(0.0, 0.0)])

    # coverage of the field on a 1 m raster
    shape = Polygon([(e, n) for n, e in FIELD])
    gn, ge = np.mgrid[box_n[0]:box_n[1], box_e[0]:box_e[1]]
    inside = shape.contains_points(np.column_stack([ge.ravel() + 0.5, gn.ravel() + 0.5])).reshape(gn.shape)
    seen = np.zeros_like(inside)

    def mark(n: float, e: float) -> None:
        h = SWATH / 2
        r0, r1 = int(max(0, n - h - box_n[0])), int(min(seen.shape[0], n + h - box_n[0]))
        c0, c1 = int(max(0, e - h - box_e[0])), int(min(seen.shape[1], e + h - box_e[0]))
        if r1 > r0 and c1 > c0:
            seen[r0:r1, c0:c1] = True

    hud_ready = every(0.25)
    first_pass_item = 3  # 1 = speed, 2 = approach to the first pass, 3.. = passes

    def draw(scanning: bool = False) -> None:
        pos = drone.position()
        if pos is not None:
            trail.add(pos)
            quad.update(pos, drone.attitude())
            n, e, up = pos
            item = drone.mission_item
            if scanning and up > HEIGHT - 3 and item >= first_pass_item and (item - first_pass_item) % 2 == 0:
                mark(n, e)  # only along the passes, not on the short hops between them
                swath.paint(item, n, e)
            elif swath.current is not None and scanning:
                swath.stop()
        if hud_ready():
            covered = (seen & inside).sum() / inside.sum()
            stage.hud({"czas": stage.clock(), "pokrycie pola": f"{100 * covered:.0f} %",
                       "trasa": f"{route_len / 1000:.2f} km", "prostokąt": f"{box_len / 1000:.2f} km"})
        stage.tick()

    core.take_off(drones, HEIGHT, tick=draw)
    stage.action()

    # --- planning: a horizontal line sweeps the field and marks the crossings
    (sweep,) = stage.ax.plot([], [], [], color=ORANGE, lw=1.6, zorder=7)
    dots: list = []
    plan_line = stage.line([(route[0][0], route[0][1], 0.2)], ACCENT, width=1.3, style=(0, (4, 3)), alpha=0.9)
    stage.flash("Gdzie pas przecina bok? Z proporcji (tw. Talesa)", colour=ACCENT, seconds=4.0)
    done_levels = 0
    for n in np.arange(box_n[0], box_n[1] + 0.1, 2.5):
        sweep.set_data_3d([box_e[0] - 8, box_e[1] + 8], [n, n], [0.3, 0.3])
        while done_levels < len(levels) and levels[done_levels] <= n:
            w, e = ends[done_levels]
            dots.append(stage.points([(levels[done_levels], w, 0.3), (levels[done_levels], e, 0.3)], RED, size=34))
            done_levels += 1
            p = np.array(route[:2 * done_levels])
            plan_line.set_data_3d(p[:, 1], p[:, 0], np.full(len(p), 0.2))
        stage.hold(0.06)
    sweep.set_data_3d([], [], [])
    ghost = np.array(box_route)
    stage.ax.plot(ghost[:, 1], ghost[:, 0], np.full(len(ghost), 0.15), color=MUTED, lw=0.8, alpha=0.45,
                  ls=(0, (2, 3)), zorder=3)
    stage.flash(f"Trasa {route_len / 1000:.2f} km zamiast {box_len / 1000:.2f} km po prostokącie "
                f"(o {gain:.0f} % krócej)", colour=ACCENT, seconds=4.5)
    mp.polyline("route", route, PLAN_ON_MAP, width=1)
    stage.hold(2.5)

    mission = [core.change_speed(SPEED)] + [core.waypoint(n, e, HEIGHT) for n, e in route]
    drone.upload_mission(mission)
    drone.start_mission()
    last_item = len(mission)
    while True:
        draw(scanning=True)
        pos = drone.position()
        if drone.mission_item >= last_item and pos and math.dist(pos[:2], route[-1]) < 3.0:
            break
    swath.stop()
    covered = (seen & inside).sum() / inside.sum()
    stage.flash(f"Pole pokryte w {100 * covered:.0f} % w {stage.clock()}", colour=GREEN, seconds=6)
    stage.finish(3.0)
    core.finish(drones)


if __name__ == "__main__":
    main()
