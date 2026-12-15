"""Pierwszy lot: start, kwadrat 40 m i lądowanie.

Najprostsza misja: uzbrojenie, start w trybie GUIDED na 10 m, cztery punkty (rogi kwadratu)
wysłane po kolei poleceniem "leć do punktu" i lądowanie (tryb LAND). HUD pokazuje tryb
lotu, wysokość i prędkość, a mapa MAVProxy ten sam lot z góry.
"""

from __future__ import annotations

import math

from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.stage import ACCENT, GREEN, INK, MUTED, Quad, Stage, Trail, every

SPEEDUP = 2.0  # SITL runs 2x faster than real time (the GIF is sped up anyway)

HEIGHT = 10.0
SIDE = 40.0
SPEED = 6.0
CORNERS = [(SIDE, 0.0), (SIDE, SIDE), (0.0, SIDE), (0.0, 0.0)]  # (north, east), back home at the end


def main() -> None:
    drones = core.connect(1)
    drone = drones[0]
    stage = Stage("Pierwszy lot: start, kwadrat, lądowanie", f"GUIDED: start na {HEIGHT:.0f} m, 4 punkty co {SIDE:.0f} m, LAND",
                  extent=(-15, 55, -15, 55, 20), view=(28, -58), sway_deg=12, grid=5, zoom=1.45, ruler=5,
                  ruler_at=(55, -15))
    square = [(0.0, 0.0, HEIGHT)] + [(n, e, HEIGHT) for n, e in CORNERS]
    stage.line(square, MUTED, width=1.1, style=(0, (4, 3)), label="plan")
    marks = []
    for k, (n, e) in enumerate(CORNERS[:3]):
        marks.append(stage.points([(n, e, HEIGHT)], MUTED, size=50))
        stage.label((n, e + 1.5, HEIGHT + 1.0), str(k + 1), colour=INK, size=11, weight="bold")
    trail = Trail(stage, ACCENT, label="dron")
    quad = Quad(stage, ACCENT, arm=1.6)
    stage.legend_entry("osiągnięty punkt", GREEN, "o")

    mp = core.MapLink()
    mp.clear()
    mp.polyline("square", [(p[0], p[1]) for p in square], (215, 222, 232), width=1)
    for k, (n, e) in enumerate(CORNERS[:3]):
        mp.marker(f"corner{k}", (n, e), (215, 222, 232), kind="ring", size=16, label=str(k + 1))
    mp.fit([(-20.0, -20.0), (60.0, 60.0)])
    hud_ready = every(0.2)

    def draw() -> None:
        pos = drone.position()
        if pos is not None:
            trail.add(pos)
            quad.update(pos, drone.attitude())
            if hud_ready():
                stage.hud({"czas": stage.clock(), "tryb": drone.mode, "uzbrojony": "tak" if drone.vehicle.armed else "nie",
                           "wysokość": f"{pos[2]:.1f} m", "prędkość": f"{drone.speed():.1f} m/s"})
        stage.tick()

    drone.wait_armable()
    stage.action()
    stage.flash("Uzbrojenie i start: GUIDED, simple_takeoff(10)", colour=ACCENT, seconds=3.5)
    core.take_off(drones, HEIGHT, tick=draw)
    drone.set_speed(SPEED)
    for k, (n, e) in enumerate(CORNERS):
        drone.goto(n, e, HEIGHT)
        while True:
            draw()
            pos = drone.position()
            if pos and math.dist(pos[:2], (n, e)) < 1.2:
                break
        if k < 3:
            marks[k].set_color(GREEN)
            stage.pulse((n, e, HEIGHT), GREEN, radius=5, seconds=1.2)
            mp.marker(f"corner{k}", (n, e), core.rgb(GREEN), kind="ring", size=16, label=str(k + 1))
    stage.flash("Lądowanie: tryb LAND", colour=ACCENT, seconds=3.5)
    drone.land()
    while True:
        draw()
        pos = drone.position()
        if pos and pos[2] < 0.3:
            break
    stage.finish(2.5)
    core.finish(drones, land=True)


if __name__ == "__main__":
    main()
