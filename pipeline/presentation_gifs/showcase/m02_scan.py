"""Misja 2: skanowanie pola "kosiarką" i szukanie zaginionego turysty.

Dron leci pasami wschód-zachód co szerokość pasa kamery (2 punkty na pas, więc pasy są
równoległe), na ziemi zostaje zamalowany pas, który już widziała kamera. Gdy kamera obejmie
miejsce, gdzie leży turysta, pojawia się komunikat i znacznik na mapie.
"""

from __future__ import annotations

import math

import numpy as np

from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.stage import ACCENT, GREEN, RED, Quad, Stage, Swath, Trail, every

SPEEDUP = 4.0  # SITL runs 4x faster than real time (the GIF is sped up anyway)

FIELD_N = (20.0, 140.0)       # south / north edge of the field [m]
FIELD_E = (-80.0, 80.0)       # west / east edge
HEIGHT = 30.0
SWATH = 20.0                  # width seen by the camera at HEIGHT
SPEED = 10.0
HIKER = (97.0, 47.0)          # where the hiker lies (north, east)


def passes() -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Start and end (north, east) of every pass, alternating direction."""
    result = []
    n = FIELD_N[0] + SWATH / 2
    west_to_east = True
    while n < FIELD_N[1]:
        a, b = (n, FIELD_E[0]), (n, FIELD_E[1])
        result.append((a, b) if west_to_east else (b, a))
        west_to_east = not west_to_east
        n += SWATH
    return result


class Coverage:
    """1 m raster of the field: which cells the camera has already seen."""

    def __init__(self) -> None:
        self.n0, self.e0 = FIELD_N[0], FIELD_E[0]
        self.seen = np.zeros((int(FIELD_N[1] - FIELD_N[0]), int(FIELD_E[1] - FIELD_E[0])), dtype=bool)

    def mark(self, north: float, east: float) -> None:
        half = SWATH / 2
        r0 = int(max(0, north - half - self.n0))
        r1 = int(min(self.seen.shape[0], north + half - self.n0))
        c0 = int(max(0, east - half - self.e0))
        c1 = int(min(self.seen.shape[1], east + half - self.e0))
        if r1 > r0 and c1 > c0:
            self.seen[r0:r1, c0:c1] = True

    def fraction(self) -> float:
        return float(self.seen.mean())

    def has_seen(self, north: float, east: float) -> bool:
        r, c = int(north - self.n0), int(east - self.e0)
        return bool(self.seen[r, c])


def main() -> None:
    drones = core.connect(1)
    drone = drones[0]
    plan = passes()
    route = [(0.0, 0.0, HEIGHT)] + [(p[0], p[1], HEIGHT) for leg in plan for p in leg]

    stage = Stage("Misja 2: szukamy turysty", f"kosiarka: {len(plan)} pasów co {SWATH:.0f} m, kamera z {HEIGHT:.0f} m",
                  extent=(-95, 95, -12, 152, 45), view=(56, -90), sway_deg=10, z_exaggeration=0.5, grid=20, zoom=1.6)
    field = [(FIELD_N[0], FIELD_E[0]), (FIELD_N[0], FIELD_E[1]), (FIELD_N[1], FIELD_E[1]), (FIELD_N[1], FIELD_E[0])]
    stage.ground_polygon(field, face="#e3ecd9", edge=GREEN, width=1.6)
    stage.line(route[1:], "#9aa7b4", width=1.0, style=(0, (4, 3)), label="plan lotu")
    trail = Trail(stage, ACCENT, length=3000, label="dron")
    swath = Swath(stage, SWATH / 2, clip=field)
    quad = Quad(stage, ACCENT)
    footprint, = stage.ax.plot([], [], [], color=ACCENT, lw=1.4, alpha=0.9, zorder=3)
    rays = [stage.ax.plot([], [], [], color=ACCENT, lw=0.7, alpha=0.35, zorder=3)[0] for _ in range(4)]
    stage.legend_entry("widziane przez kamerę", "#b9c9da")

    mp = core.MapLink()
    mp.clear()
    mp.polyline("field", field, core.rgb(GREEN), width=3, closed=True)
    mp.polyline("plan", [(p[0], p[1]) for p in route], (215, 222, 232), width=1)
    mp.fit(field + [(0.0, 0.0)])

    coverage = Coverage()
    found = False
    hud_ready = every(0.25)

    def draw(scanning: bool) -> None:
        pos = drone.position()
        if pos is None:
            stage.tick()
            return
        trail.add(pos)
        quad.update(pos, drone.attitude())
        n, e, up = pos
        h = SWATH / 2
        sq = np.array([(n - h, e - h), (n - h, e + h), (n + h, e + h), (n + h, e - h), (n - h, e - h)])
        footprint.set_data_3d(sq[:, 1], sq[:, 0], np.full(5, 0.1))
        for ray, (cn, ce) in zip(rays, sq[:4]):
            ray.set_data_3d([e, ce], [n, cn], [up, 0.1])
        if scanning and up > HEIGHT - 3 and drone.mission_item >= 3:  # 3 = first pass (not the approach)
            coverage.mark(n, e)
            swath.paint(drone.mission_item, n, e)
        if hud_ready():
            stage.hud({"czas": stage.clock(), "wysokość": f"{up:.0f} m", "prędkość": f"{drone.speed():.1f} m/s",
                       "pokrycie pola": f"{100 * coverage.fraction():.0f} %"})
        stage.tick()

    core.take_off(drones, HEIGHT, tick=lambda: draw(False))
    mission = [core.change_speed(SPEED)] + [core.waypoint(*p) for p in route[1:]]
    drone.upload_mission(mission)
    stage.action()
    drone.start_mission()
    last_item = len(mission)  # the final waypoint

    while True:
        draw(True)
        if not found and coverage.has_seen(*HIKER):
            found = True
            hiker = (HIKER[0], HIKER[1], 0.3)
            stage.points([hiker], RED, size=140, marker="X", edge="white")
            stage.label(hiker, "  turysta", colour=RED, size=13, weight="bold")
            stage.pulse(hiker, RED, radius=18, seconds=2.0, rings=3)
            stage.flash(f"Znaleziony turysta po {stage.clock()}", colour=RED, seconds=5.0)
            mp.marker("hiker", HIKER, core.rgb(RED), kind="x", size=26, label="turysta")
        pos = drone.position()
        if drone.mission_item >= last_item and pos and math.dist(pos[:2], route[-1][:2]) < 3.0:
            break
    swath.stop()
    stage.flash(f"Pole przeszukane: {100 * coverage.fraction():.0f} % w {stage.clock()}", colour=ACCENT, seconds=10)
    stage.finish(3.0)
    core.finish(drones)


if __name__ == "__main__":
    main()
