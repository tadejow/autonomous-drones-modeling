"""Lot po krzywej parametrycznej: dron rysuje serce.

Krzywa x(t) = 16 sin³t, y(t) = 13 cos t - 5 cos 2t - 2 cos 3t - cos 4t (w skali 3 m).
Punkt zadany (pomarańczowa kropka) przesuwa się po krzywej ze stałą prędkością 5 m/s, a
dron w trybie GUIDED dostaje prędkość = pochodna krzywej + poprawka w stronę punktu. Ślad
drona rysuje serce w 3D i na mapie MAVProxy.
"""

from __future__ import annotations

import math

import numpy as np

from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.stage import MUTED, ORANGE, RED, Quad, Stage, Trail, every

SPEEDUP = 1.0  # a velocity loop: real time, so the moving set point and the simulator share one clock

HEIGHT = 15.0
SCALE = 3.0
SPEED = 5.0
OFFSET_N = 45.0   # the curve starts at its top cusp, 45 m north of home


def heart(t: float) -> np.ndarray:
    """(north, east, up) of the curve at parameter t."""
    x = 16 * math.sin(t) ** 3
    y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
    return np.array([OFFSET_N + SCALE * (y - 5.0), SCALE * x, HEIGHT])


def tangent(t: float, h: float = 1e-3) -> np.ndarray:
    return (heart(t + h) - heart(t - h)) / (2 * h)


def main() -> None:
    drones = core.connect(1)
    drone = drones[0]
    stage = Stage("Dron rysuje serce", "x(t) = 16 sin³t,  y(t) = 13 cos t − 5 cos 2t − 2 cos 3t − cos 4t",
                  extent=(-60, 60, -32, 78, 25), view=(52, -90), sway_deg=10, z_exaggeration=0.8, grid=10, zoom=1.6)
    curve = np.array([heart(t) for t in np.linspace(0, 2 * math.pi, 300)])
    stage.ax.plot(curve[:, 1], curve[:, 0], curve[:, 2], color=MUTED, lw=1.0, ls=(0, (3, 3)), zorder=4)
    stage.legend_entry("krzywa (plan)", MUTED, (0, (3, 3)))
    trail = Trail(stage, RED, length=4000, width=2.8, label="ślad drona")
    quad = Quad(stage, RED)
    stage.legend_entry("punkt zadany", ORANGE, "o")
    target = stage.ax.scatter([], [], [], s=60, c=[ORANGE], edgecolors="white", linewidths=1.2, depthshade=False,
                              zorder=8.5)

    mp = core.MapLink()
    mp.clear()
    mp.polyline("curve", [tuple(p[:2]) for p in curve], (215, 222, 232), width=1)
    mp.fit([tuple(p[:2]) for p in curve] + [(0.0, 0.0)])
    hud_ready = every(0.2)

    def draw(t_param: float | None = None) -> None:
        pos = drone.position()
        if pos is not None:
            trail.add(pos)
            quad.update(pos, drone.attitude())
        if t_param is not None:
            p = heart(t_param)
            target._offsets3d = ([p[1]], [p[0]], [p[2]])
        if hud_ready() and pos is not None:
            stage.hud({"czas": stage.clock(), "parametr t": f"{(t_param or 0.0):.2f} rad",
                       "prędkość": f"{drone.speed():.1f} m/s", "wysokość": f"{pos[2]:.0f} m"})
        stage.tick()

    core.take_off(drones, HEIGHT, tick=draw)
    start = heart(0.0)
    drone.goto(start[0], start[1], HEIGHT, speed=8.0)
    while True:
        draw(0.0)
        pos = drone.position()
        if pos and math.dist(pos[:2], start[:2]) < 1.0:
            break
    stage.action()
    stage.flash("Punkt zadany biegnie po krzywej, dron za nim", colour=RED, seconds=3.5)
    t_param = 0.0
    last = stage.mission_time()
    while t_param < 2 * math.pi:
        now = stage.mission_time()
        dt = min(0.5, now - last)
        last = now
        d = tangent(t_param)
        t_param = min(2 * math.pi, t_param + SPEED * dt / max(1e-6, float(np.linalg.norm(d))))
        p, d = heart(t_param), tangent(t_param)
        pos = drone.position()
        if pos is not None:
            command = d / max(1e-6, float(np.linalg.norm(d))) * SPEED + 0.8 * (p - np.array(pos))
            drone.set_velocity(float(command[0]), float(command[1]), float(0.8 * (HEIGHT - pos[2])))
        draw(t_param)
    drone.goto(start[0], start[1], HEIGHT)
    stage.flash("Serce gotowe: jedna pętla t od 0 do 2π", colour=RED, seconds=5)
    stage.finish(3.0)
    core.finish(drones)


if __name__ == "__main__":
    main()
