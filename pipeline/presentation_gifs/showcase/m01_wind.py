"""Misja 1: dron trzyma pozycję w wietrze.

Dron wisi w trybie GUIDED w jednym punkcie na 15 m, a scenariusz zmienia wiatr w symulatorze
(``SIM_WIND_SPD``, ``SIM_WIND_DIR``, ``SIM_WIND_TURB``). Żeby nie dać się zdmuchnąć, dron
pochyla się pod wiatr: wektor ciągu odchyla się od pionu o kąt, którego pozioma składowa
równoważy siłę wiatru. Na wykresie widać strugi powietrza, wektor ciągu i kąt pochylenia,
w HUD kąty Eulera (przechylenie φ, pochylenie θ) i to, jak daleko dron odpłynął od punktu.
"""

from __future__ import annotations

import math
import threading

import numpy as np

from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.stage import (
    ACCENT, INK, MUTED, ORANGE, RED, SKY, Quad, Stage, Trail, WindField, circle_points, every, rotation,
)

SPEEDUP = 2.0  # SITL runs 2x faster than real time (the GIF is sped up anyway)

HEIGHT = 15.0
# (start [s of mission time], speed [m/s], from [deg], turbulence, message)
PHASES = [
    (0.0, 0.0, 270.0, 0.0, None),
    (6.0, 8.0, 270.0, 0.0, "Wiatr 8 m/s z zachodu: dron pochyla się pod wiatr"),
    (21.0, 12.0, 180.0, 1.5, "Silniejszy, porywisty wiatr z południa"),
    (36.0, 5.0, 45.0, 0.0, "Słabszy wiatr z północnego wschodu"),
]
END_S = 49.0
DIRECTIONS = {0: "z płn.", 45: "z płn.-wsch.", 90: "ze wsch.", 135: "z płd.-wsch.", 180: "z płd.",
              225: "z płd.-zach.", 270: "z zach.", 315: "z płn.-zach."}


def describe(speed: float, from_deg: float) -> str:
    if speed < 0.2:
        return "cisza"
    name = DIRECTIONS.get(int(round(from_deg / 45.0)) * 45 % 360, "")
    return f"{speed:.0f} m/s {name}"


def set_wind(drone: core.Drone, speed: float, from_deg: float, turbulence: float) -> None:
    drone.set_param("SIM_WIND_DIR", from_deg)
    drone.set_param("SIM_WIND_TURB", turbulence)
    drone.set_param("SIM_WIND_SPD", speed)


def main() -> None:
    drones = core.connect(1)
    drone = drones[0]
    drone.set_param("SIM_WIND_T", 1)  # the same wind at every height (default: weaker near the ground)
    set_wind(drone, 0.0, 270.0, 0.0)

    stage = Stage("Misja 1: dron w wietrze", "trzyma pozycję na 15 m, pochylając się pod wiatr",
                  extent=(-20, 20, -20, 20, 26), view=(20, -58), sway_deg=14, grid=5, zoom=1.25, ruler=5)
    quad = Quad(stage, ACCENT, arm=2.4)
    trail = Trail(stage, ACCENT, length=300, width=1.6)
    air = WindField(stage, count=110, box=(-20, 20, -20, 20, 26))
    hold = circle_points(1.0, 32)
    stage.ax.plot(hold[:, 0], hold[:, 1], np.full(len(hold), 0.05), color=RED, lw=1.4, zorder=2)
    stage.label((0.0, 1.4, 0.05), "punkt zawisu", colour=RED, size=9.5)
    thrust = stage.arrow((0, 0, HEIGHT), (0, 0, HEIGHT + 7), ORANGE, width=3.0, head=0.18, zorder=8)
    (plumb,) = stage.ax.plot([], [], [], color=MUTED, lw=1.0, ls=(0, (3, 3)), zorder=6)
    (arc,) = stage.ax.plot([], [], [], color=INK, lw=1.2, zorder=8)
    angle_text = stage.ax.text(0, 0, 0, "", color=INK, fontsize=12, weight="bold", zorder=9)
    stage.legend_entry("ciąg śmigieł", ORANGE)
    stage.legend_entry("pion", MUTED, (0, (3, 3)))
    stage.legend_entry("strugi wiatru", SKY)

    mp = core.MapLink()
    mp.clear()
    mp.circle("hold", (0.0, 0.0), 1.5, core.rgb(RED), width=2)
    mp.fit([(-35.0, -35.0), (35.0, 35.0)])

    hud_ready = every(0.2)
    state = {"phase": -1, "speed": 0.0, "from": 270.0}

    def draw() -> None:
        t = stage.mission_time()
        if stage._clock_start is not None:
            for i, (start, speed, from_deg, turb, message) in enumerate(PHASES):
                if t >= start and i > state["phase"]:
                    state.update(phase=i, speed=speed, **{"from": from_deg})
                    threading.Thread(target=set_wind, args=(drone, speed, from_deg, turb), daemon=True).start()
                    air.set_wind(speed, from_deg)
                    if message:
                        stage.flash(message, colour=ACCENT, seconds=4.5)
                    draw_wind_on_map(mp, speed, from_deg)
        pos = drone.position()
        att = drone.attitude()
        air.update()
        if pos is not None:
            n, e, up = pos
            quad.update(pos, att)
            trail.add(pos)
            body_up = rotation(*att) @ np.array([0.0, 0.0, -1.0])  # NED
            tilt = math.degrees(math.acos(max(-1.0, min(1.0, -body_up[2]))))
            length = 6.5 / max(0.5, -body_up[2])  # the thrust grows when tilted: T cos(tilt) = m g
            tip = (n + body_up[0] * length, e + body_up[1] * length, up - body_up[2] * length)
            stage.arrow((n, e, up), tip, ORANGE, head=0.18, artist=thrust)
            plumb.set_data_3d([e, e], [n, n], [up, up + 6.5])
            # arc between the vertical and the thrust, radius 3.5 m
            k = np.linspace(0, 1, 20)[:, None]
            v = np.array([0, 0, 1.0]) * (1 - k) + np.array([body_up[1], body_up[0], -body_up[2]]) * k
            v = v / np.linalg.norm(v, axis=1)[:, None] * 3.5
            arc.set_data_3d(e + v[:, 0], n + v[:, 1], up + v[:, 2])
            if tilt > 2.0:
                mid = v[len(v) // 2]
                angle_text.set_position_3d((e + mid[0] * 1.5, n + mid[1] * 1.5, up + mid[2] * 1.25))
                angle_text.set_text(f"{tilt:.0f}°")
            else:
                angle_text.set_text("")
            if hud_ready():
                roll, pitch, _ = att
                stage.hud({"czas": stage.clock(), "wiatr": describe(state["speed"], state["from"]),
                           "przechylenie φ": f"{math.degrees(roll):+.0f}°", "pochylenie θ": f"{math.degrees(pitch):+.0f}°",
                           "dryf": f"{math.hypot(n, e):.1f} m"})
        stage.tick()

    core.take_off(drones, HEIGHT, tick=draw)
    drone.goto(0.0, 0.0, HEIGHT)
    stage.action()
    while stage.mission_time() < END_S:
        draw()
    stage.flash("Im silniejszy wiatr, tym większy kąt pochylenia", colour=ACCENT, seconds=6)
    stage.finish(3.0)
    set_wind(drone, 0.0, 270.0, 0.0)
    core.finish(drones, land=True)


def draw_wind_on_map(mp: core.MapLink, speed: float, from_deg: float) -> None:
    """Arrow west/south of the drone showing where the air goes (length ~ speed)."""
    mp.remove("wind")
    mp.remove("wind_head")
    if speed < 0.2:
        return
    a = math.radians(from_deg)
    un, ue = -math.cos(a), -math.sin(a)  # where the air moves to
    length = 6.0 + 2.0 * speed
    centre = (-un * 22.0, -ue * 22.0)  # upwind of the drone
    tail = (centre[0] - un * length / 2, centre[1] - ue * length / 2)
    tip = (centre[0] + un * length / 2, centre[1] + ue * length / 2)
    pn, pe = -ue, un
    head = [(tip[0] - un * 5 + pn * 3.5, tip[1] - ue * 5 + pe * 3.5), tip,
            (tip[0] - un * 5 - pn * 3.5, tip[1] - ue * 5 - pe * 3.5)]
    colour = core.rgb(SKY)
    mp.polyline("wind", [tail, tip], colour, width=3)
    mp.polyline("wind_head", head, colour, width=3)


if __name__ == "__main__":
    main()
