"""Misja 7: rój Cuckera-Smale'a - z chaosu do lotu w szyku.

Pięć dronów: lider (czerwony) leci po ósemce, cztery drony-naśladowcy zaczynają w
nieładzie (każdy w inną stronę). Potem włącza się model Cuckera-Smale'a: każdy dron
dopasowuje prędkość do sąsiadów, a bliżsi sąsiedzi ważą więcej (psi(r) maleje z odległością;
na wykresie to przezroczystość linii między dronami). Wykres pod sceną pokazuje zgodność
kierunków phi = |suma v| / suma |v|, która rośnie do 1. Wszystkie drony są na mapie.
"""

from __future__ import annotations

import math

import numpy as np

from pipeline.presentation_gifs import sitl
from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.flock import Flock, FlockView, run
from pipeline.presentation_gifs.showcase.stage import ACCENT, MUTED, RED, Sparkline, Stage, every

HOMES = [sitl.Home(0, 0), sitl.Home(-9, -9), sitl.Home(-9, 9), sitl.Home(9, -9), sitl.Home(9, 9)]
COLOURS = [RED, ACCENT, ACCENT, ACCENT, ACCENT]
SPEEDUP = 1.0  # real time: the flocking loop runs in wall-clock steps
HEIGHTS = [20.0, 22.0, 24.0, 22.0, 24.0]
CHAOS_S = 8.0
END_S = 62.0
A = 75.0          # half width of the figure eight [m]
OMEGA = 0.072     # rad/s: leader ~7.6 m/s at the crossing


def eight(t: float) -> tuple[np.ndarray, np.ndarray]:
    """Leader's figure eight (east-west), through the origin; position and velocity (north, east, up)."""
    s, c = math.sin(OMEGA * t), math.cos(OMEGA * t)
    p = np.array([0.55 * A * s * c, A * s, HEIGHTS[0]])
    v = np.array([0.55 * A * OMEGA * (c * c - s * s), A * OMEGA * c, 0.0])
    return p, v


def main() -> None:
    drones = core.connect(len(HOMES))
    stage = Stage("Misja 7: rój Cuckera-Smale'a", "każdy dopasowuje prędkość do sąsiadów, bliżsi ważą więcej",
                  extent=(-95, 95, -55, 55, 35), view=(38, -70), sway_deg=14, z_exaggeration=1.0, grid=20,
                  zoom=1.6)
    # weak coupling on purpose: the alignment takes a few seconds, so the chart shows it growing
    flock = Flock(drones, leaders=[0], heights=HEIGHTS, k=0.5, leader_weight=4.0, cohesion=0.02)
    view = FlockView(stage, flock, COLOURS, link_colour=ACCENT)
    path = np.array([eight(t)[0] for t in np.linspace(0, 2 * math.pi / OMEGA, 200)])
    stage.ax.plot(path[:, 1], path[:, 0], path[:, 2], color=MUTED, lw=0.9, ls=(0, (3, 3)), alpha=0.6, zorder=4)
    stage.legend_entry("lider", RED)
    stage.legend_entry("naśladowcy", ACCENT)
    stage.legend_entry("waga ψ(r): im bliżej, tym mocniej", ACCENT, "-")
    spark = Sparkline(stage, "zgodność kierunków φ", (0.0, 1.05), colour=ACCENT, window_s=END_S, reference=1.0)

    mp = core.MapLink()
    mp.clear()
    mp.polyline("eight", [(p[0], p[1]) for p in path], (215, 222, 232), width=1, closed=True)
    mp.fit([(-60.0, -95.0), (60.0, 95.0)])

    def lift() -> None:
        if flock.measure():
            view.update()
        stage.tick()

    core.take_off(drones, min(HEIGHTS), tick=lift)
    stage.action()
    flock.scatter(5.0)
    stage.flash("Start: każdy dron leci w swoją stronę", colour=MUTED, seconds=CHAOS_S)
    hud_ready = every(0.25)
    spark_ready = every(0.5)
    state = {"on": False}

    def leader(t: float) -> None:
        if not state["on"] and t >= CHAOS_S:
            state["on"] = True
            flock.enabled = True
            stage.flash("Cucker-Smale włączony: drony wyrównują prędkości", colour=ACCENT, seconds=4.0)
        target, velocity = eight(max(0.0, t - CHAOS_S) if state["on"] else 0.0)
        if not state["on"]:
            velocity = np.zeros(3)
        flock.fly_leader(0, target, velocity)

    def after(t: float) -> None:
        phi = flock.alignment()
        if spark_ready():
            spark.add(t, phi)
        if hud_ready():
            stage.hud({"czas": stage.clock(), "zgodność φ": f"{phi:.2f}",
                       "min. odstęp": f"{flock.min_distance():.1f} m",
                       "lider": f"{float(np.linalg.norm(flock.v[0][:2])):.1f} m/s"})

    run(stage, flock, until=lambda t: t >= END_S, before_step=leader, view=view, after_step=after)
    stage.flash(f"Lot w szyku: zgodność φ = {flock.alignment():.2f}", colour=ACCENT, seconds=6)
    stage.finish(3.0)
    core.finish(drones)


if __name__ == "__main__":
    main()
