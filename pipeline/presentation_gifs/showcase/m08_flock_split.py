"""Misja 8: rój się rozdziela i łączy ponownie.

Osiem dronów: dwóch liderów (pomarańczowy A i zielony B) i sześciu naśladowców w modelu
Cuckera-Smale'a. Najpierw liderzy lecą obok siebie i cały rój leci razem. Potem liderzy
się rozchodzą: każdy naśladowca słucha już tylko swojego lidera i swojej grupy (zmienia
kolor na kolor lidera, także na mapie), więc rój dzieli się na dwa. Na końcu liderzy
schodzą się z powrotem i grupy łączą się w jeden rój. HUD pokazuje fazę, rozstaw liderów
i najmniejszy odstęp między dronami (separacja nie pozwala im się zderzyć).
"""

from __future__ import annotations

import math

import numpy as np

from pipeline.presentation_gifs import sitl
from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.flock import Flock, FlockView, run
from pipeline.presentation_gifs.showcase.stage import ACCENT, GREEN, MUTED, ORANGE, Stage, every

HOMES = [sitl.Home(0, -5), sitl.Home(0, 5),
         sitl.Home(-10, -15), sitl.Home(-10, -5), sitl.Home(-10, 5), sitl.Home(-10, 15),
         sitl.Home(-20, -8), sitl.Home(-20, 8)]
LEADER_A, LEADER_B = 0, 1
TINT_A, TINT_B = "#e9b27c", "#97bd80"
COLOURS = [ORANGE, GREEN] + [ACCENT] * 6
SPEEDUP = 1.0  # real time: the flocking loop runs in wall-clock steps
HEIGHTS = [20.0, 20.0, 23.0, 25.0, 23.0, 25.0, 27.0, 27.0]
R = 110.0                       # radius of the common arc [m]
SPEED = 4.5
OMEGA = SPEED / R
SPLIT = (12.0, 24.0)            # leaders move apart
JOIN = (32.0, 46.0)             # leaders come back together
END_S = 56.0
NEAR, FAR = 4.0, 40.0           # half distance between the leaders


def smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def half_gap(t: float) -> float:
    if t < SPLIT[0]:
        return NEAR
    if t < JOIN[0]:
        return NEAR + (FAR - NEAR) * smooth((t - SPLIT[0]) / (SPLIT[1] - SPLIT[0]))
    return FAR - (FAR - NEAR) * smooth((t - JOIN[0]) / (JOIN[1] - JOIN[0]))


def leader_point(t: float, side: float) -> np.ndarray:
    """Leader A (side=+1, left of the arc) or B (side=-1); (north, east, up)."""
    a = OMEGA * t
    centre = np.array([R * math.sin(a), R * (1 - math.cos(a))])
    left = np.array([math.sin(a), -math.cos(a)])
    p = centre + side * half_gap(t) * left
    return np.array([p[0], p[1], HEIGHTS[0]])


def leader_state(t: float, side: float) -> tuple[np.ndarray, np.ndarray]:
    h = 0.05
    p = leader_point(t, side)
    v = (leader_point(t + h, side) - leader_point(max(0.0, t - h), side)) / (h + min(h, t))
    v[2] = 0.0
    return p, v


def main() -> None:
    drones = core.connect(len(HOMES))
    stage = Stage("Misja 8: rój się rozdziela i łączy", "dwóch liderów, sześciu naśladowców (Cucker-Smale)",
                  extent=(-40, 215, -30, 140, 35), view=(42, -76), sway_deg=10, z_exaggeration=1.0, grid=20,
                  zoom=1.6)
    flock = Flock(drones, leaders=[LEADER_A, LEADER_B], heights=HEIGHTS, leader_weight=6.0)
    view = FlockView(stage, flock, list(COLOURS), link_colour=MUTED)
    for side, colour in ((1.0, ORANGE), (-1.0, GREEN)):
        path = np.array([leader_point(t, side) for t in np.linspace(0, END_S, 160)])
        stage.ax.plot(path[:, 1], path[:, 0], path[:, 2], color=colour, lw=1.0, ls=(0, (3, 3)), alpha=0.5, zorder=4)
    stage.legend_entry("lider A", ORANGE)
    stage.legend_entry("lider B", GREEN)
    stage.legend_entry("naśladowcy", ACCENT)

    mp = core.MapLink()
    mp.clear()
    for side, colour, key in ((1.0, ORANGE, "pathA"), (-1.0, GREEN, "pathB")):
        path = [tuple(leader_point(t, side)[:2]) for t in np.linspace(0, END_S, 80)]
        mp.polyline(key, path, core.rgb(colour), width=1)
    mp.fit([(-30.0, -40.0), (135.0, 195.0)])

    def lift() -> None:
        if flock.measure():
            view.update()
        stage.tick()

    core.take_off(drones, min(HEIGHTS), tick=lift)
    stage.action()
    flock.enabled = True
    stage.flash("Razem: wszyscy słuchają obu liderów", colour=ACCENT, seconds=4.0)
    state = {"phase": "razem", "groups": None}
    hud_ready = every(0.25)

    def recolour(members, colour) -> None:
        for i in members:
            view.recolour(i, colour)
            mp.recolour(i + 1, core.rgb(colour))

    def leaders(t: float) -> None:
        for i, side in ((LEADER_A, 1.0), (LEADER_B, -1.0)):
            p, v = leader_state(t, side)
            flock.fly_leader(i, p, v)
        if state["phase"] == "razem" and t >= SPLIT[0]:
            a = OMEGA * t
            centre = np.array([R * math.sin(a), R * (1 - math.cos(a))])
            left = np.array([math.sin(a), -math.cos(a)])
            ranked = sorted(flock.followers, key=lambda i: float((flock.p[i][:2] - centre) @ left), reverse=True)
            group_a, group_b = ranked[:3], ranked[3:]
            flock.set_groups([[LEADER_A] + group_a, [LEADER_B] + group_b])
            recolour(group_a, TINT_A)
            recolour(group_b, TINT_B)
            state.update(phase="rozdzielenie", groups=(group_a, group_b))
            stage.flash("Rozdzielenie: każdy słucha tylko swojego lidera", colour=ORANGE, seconds=4.5)
        elif state["phase"] == "rozdzielenie" and t >= JOIN[0] + 0.6 * (JOIN[1] - JOIN[0]):
            flock.set_groups([list(range(len(drones)))])
            recolour(flock.followers, ACCENT)
            state["phase"] = "łączenie"
            stage.flash("Łączenie: znowu jeden rój", colour=GREEN, seconds=4.5)

    def after(t: float) -> None:
        if not hud_ready():
            return
        groups = state["groups"]
        split = bool(groups) and state["phase"] == "rozdzielenie"
        gap = float(np.linalg.norm(flock.p[LEADER_A][:2] - flock.p[LEADER_B][:2]))
        stage.hud({"czas": stage.clock(), "faza": state["phase"], "rozstaw liderów": f"{gap:.0f} m",
                   "grupy": "A: 1+3, B: 1+3" if split else "jeden rój: 2+6",
                   "min. odstęp": f"{flock.min_distance():.1f} m"})

    run(stage, flock, until=lambda t: t >= END_S, before_step=leaders, view=view, after_step=after)
    stage.flash("Rój podzielił się i połączył: decyduje tylko to, kogo słucha każdy dron", colour=ACCENT, seconds=6)
    stage.finish(3.0)
    core.finish(drones)


if __name__ == "__main__":
    main()
