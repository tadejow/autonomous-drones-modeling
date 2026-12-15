"""Misja 5: pościg za balonem (przechwycenie, nie gonienie).

Balon dryfuje z wiatrem po krzywej (jego ruch liczy scenariusz w czasie symulacji). Dron w
trybie GUIDED nie leci tam, gdzie balon jest, tylko tam, gdzie będzie: szuka czasu t, dla
którego |d + v_b t| = v_d t (d - wektor dron -> balon, v_b - prędkość balonu, v_d - prędkość
drona). To równanie kwadratowe; jego dodatni pierwiastek daje punkt spotkania, który na
wykresie widać jako pomarańczowy pierścień. Po złapaniu pierwszego balonu pojawia się drugi,
szybszy i bardziej kręcący. Balony są też na mapie MAVProxy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.stage import (
    ACCENT, MUTED, ORANGE, RED, Quad, Stage, Trail, every,
)

SPEEDUP = 1.0  # real time: the guidance loop runs in wall-clock steps

HEIGHT = 18.0
DRONE_SPEED = 10.0      # ArduPilot's default horizontal speed limit in GUIDED
CATCH_M = 2.5
FINAL_M = 12.0          # closer than this: fly straight at the balloon


@dataclass
class Balloon:
    start: tuple[float, float, float]   # north, east, up
    speed: float                        # m/s
    heading_deg: float                  # mean direction of travel (0 = north, 90 = east)
    swing_deg: float                    # how far the heading swings to both sides
    swing_rate: float                   # rad/s of the swing
    label: str

    def velocity(self, t: float) -> np.ndarray:
        h = math.radians(self.heading_deg + self.swing_deg * math.sin(self.swing_rate * t))
        return np.array([self.speed * math.cos(h), self.speed * math.sin(h), 0.9 * math.cos(0.35 * t)])


BALLOONS = [
    Balloon((115.0, 70.0, 22.0), 4.5, 262.0, 35.0, 0.22, "balon 1"),
    Balloon((10.0, -115.0, 27.0), 6.0, 35.0, 55.0, 0.34, "balon 2"),
]


def intercept(d: np.ndarray, v_target: np.ndarray, speed: float) -> float | None:
    """Smallest t > 0 with |d + v_target t| = speed t, or None if the drone is too slow."""
    a = speed * speed - float(v_target @ v_target)
    b = float(d @ v_target)
    c = float(d @ d)
    if a <= 1e-6:
        return None
    return (b + math.sqrt(b * b + a * c)) / a


class BalloonArtist:
    """Red balloon with a highlight and a string, plus its dotted path."""

    def __init__(self, stage: Stage) -> None:
        self.stage = stage
        self.body = stage.ax.scatter([], [], [], s=300, c=[RED], edgecolors="white", linewidths=1.5,
                                     depthshade=False, zorder=8.5)
        self.shine = stage.ax.scatter([], [], [], s=26, c=["white"], alpha=0.85, depthshade=False, zorder=8.6)
        (self.string,) = stage.ax.plot([], [], [], color=MUTED, lw=1.0, zorder=8.4)
        self.trail = Trail(stage, RED, length=600, width=1.3)

    def update(self, p: np.ndarray) -> None:
        n, e, up = p
        self.body._offsets3d = ([e], [n], [up])
        self.shine._offsets3d = ([e - 0.7], [n - 0.4], [up + 0.8])
        self.string.set_data_3d([e, e + 0.3], [n, n], [up - 1.2, up - 5.0])
        self.trail.add((n, e, up))

    def hide(self) -> None:
        self.body._offsets3d = ([], [], [])
        self.shine._offsets3d = ([], [], [])
        self.string.set_data_3d([], [], [])


def burst(stage: Stage, p: np.ndarray, seconds: float = 0.9) -> None:
    """Short red rays flying apart from the popped balloon (driven by Stage.tick via pulses)."""
    stage.pulse((p[0], p[1], p[2]), RED, radius=9, seconds=1.2, rings=2)
    rays = []
    rng = np.random.default_rng(7)
    for _ in range(16):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        (ray,) = stage.ax.plot([], [], [], color=RED, lw=1.8, zorder=8.7)
        rays.append((ray, d))
    start = stage.mission_time()

    def step() -> bool:
        k = (stage.mission_time() - start) / seconds
        if k >= 1.0:
            for ray, _ in rays:
                ray.remove()
            return False
        r0, r1 = 1.0 + 7.0 * k, 2.5 + 9.0 * k
        for ray, d in rays:
            a, b = p + d * r0, p + d * r1
            ray.set_data_3d([a[1], b[1]], [a[0], b[0]], [a[2], b[2]])
            ray.set_alpha(1.0 - k)
        return True

    stage.on_tick(step)


def main() -> None:
    drones = core.connect(1)
    drone = drones[0]
    stage = Stage("Misja 5: pościg za balonem", "dron leci tam, gdzie balon BĘDZIE: punkt spotkania z równania kwadratowego",
                  extent=(-135, 95, -15, 140, 40), view=(30, -70), sway_deg=12, z_exaggeration=1.0, grid=25,
                  zoom=1.75)
    quad = Quad(stage, ACCENT)
    trail = Trail(stage, ACCENT, length=1500, label="dron")
    balloon_art = BalloonArtist(stage)
    stage.legend_entry("balon", RED, "o")
    stage.legend_entry("przewidywane spotkanie", ORANGE, (0, (3, 2)))
    (los,) = stage.ax.plot([], [], [], color=MUTED, lw=0.9, ls=(0, (2, 3)), zorder=6)
    (to_meet,) = stage.ax.plot([], [], [], color=ORANGE, lw=1.4, ls=(0, (3, 2)), zorder=6)
    (b_to_meet,) = stage.ax.plot([], [], [], color=ORANGE, lw=1.1, ls=(0, (1, 2)), zorder=6)
    meet = stage.ax.scatter([], [], [], s=150, facecolors="none", edgecolors=[ORANGE], linewidths=2.0,
                            depthshade=False, zorder=8)
    meet_text = stage.ax.text(0, 0, 0, "", color=ORANGE, fontsize=10.5, weight="bold", zorder=9)

    mp = core.MapLink()
    mp.clear()
    mp.fit([(-20.0, -140.0), (150.0, 110.0)])

    hud_ready = every(0.2)
    map_ready = every(0.25)
    caught_times: list = []
    hud = {"odległość": "-", "dron": "-", "balon": "-", "spotkanie za": "-"}

    def draw_drone() -> None:
        pos = drone.position()
        if pos is not None:
            trail.add(pos)
            quad.update(pos, drone.attitude())

    core.take_off(drones, HEIGHT, tick=lambda: (draw_drone(), stage.tick()))
    stage.action()

    for k, balloon in enumerate(BALLOONS):
        appeared = stage.mission_time()
        stage.flash(f"Cel: {balloon.label}, leci {balloon.speed:.1f} m/s", colour=RED, seconds=3.0)
        p = np.array(balloon.start, dtype=float)
        mp.marker("balloon", p[:2], core.rgb(RED), kind="balloon", size=26, label=balloon.label)
        stage.pulse(tuple(p), RED, radius=8, seconds=1.2)
        path_t = 0.0
        p_last = p
        while True:
            t = stage.mission_time() - appeared
            # integrate the balloon path incrementally (cheap and exact enough)
            while path_t + 0.05 <= t:
                p_last = p_last + balloon.velocity(path_t) * 0.05
                path_t += 0.05
            p, v = p_last, balloon.velocity(t)
            balloon_art.update(p)
            pos = drone.position()
            if pos is None:
                stage.tick()
                continue
            me = np.array(pos)
            d = p - me
            dist = float(np.linalg.norm(d))
            t_meet = intercept(d, v, DRONE_SPEED)
            if dist < CATCH_M:
                break
            if dist < FINAL_M or t_meet is None:
                command = v + 0.9 * d
                if np.linalg.norm(command) > DRONE_SPEED:
                    command = command / np.linalg.norm(command) * DRONE_SPEED
                target = p
            else:
                target = p + v * t_meet
                command = (target - me) / max(1e-6, np.linalg.norm(target - me)) * DRONE_SPEED
            yaw = math.degrees(math.atan2(d[1], d[0]))
            drone.set_velocity(float(command[0]), float(command[1]), float(command[2]), yaw_deg=yaw)
            los.set_data_3d([me[1], p[1]], [me[0], p[0]], [me[2], p[2]])
            if dist >= FINAL_M and t_meet is not None:
                to_meet.set_data_3d([me[1], target[1]], [me[0], target[0]], [me[2], target[2]])
                b_to_meet.set_data_3d([p[1], target[1]], [p[0], target[0]], [p[2], target[2]])
                meet._offsets3d = ([target[1]], [target[0]], [target[2]])
                meet_text.set_position_3d((target[1] + 3, target[0], target[2] + 2))
                meet_text.set_text(f"za {t_meet:.1f} s")
            else:
                for artist in (to_meet, b_to_meet):
                    artist.set_data_3d([], [], [])
                meet._offsets3d = ([], [], [])
                meet_text.set_text("")
            draw_drone()
            if map_ready():
                mp.move("balloon", p[:2])
                if dist >= FINAL_M and t_meet is not None:
                    mp.marker("meet", target[:2], core.rgb(ORANGE), kind="ring", size=20)
                else:
                    mp.remove("meet")
            if hud_ready():
                hud.update({"odległość": f"{dist:.0f} m", "dron": f"{drone.speed():.1f} m/s",
                            "balon": f"{np.linalg.norm(v[:2]):.1f} m/s",
                            "spotkanie za": f"{t_meet:.1f} s" if t_meet is not None and dist >= FINAL_M else "teraz!"})
                stage.hud({"czas": stage.clock(), **hud})
            stage.tick()
        # --- caught
        caught = stage.mission_time() - appeared
        caught_times.append(caught)
        balloon_art.hide()
        for artist in (los, to_meet, b_to_meet):
            artist.set_data_3d([], [], [])
        meet._offsets3d = ([], [], [])
        meet_text.set_text("")
        burst(stage, p)
        stage.points([(p[0], p[1], p[2])], RED, size=60, marker="x")
        stage.label((p[0], p[1], p[2] + 2.5), f"  {k + 1}", colour=RED, size=11, weight="bold")
        stage.flash(f"{balloon.label.capitalize()} złapany po {caught:.0f} s", colour=RED, seconds=3.0)
        mp.remove("balloon")
        mp.remove("meet")
        mp.marker(f"popped{k}", p[:2], core.rgb(RED), kind="x", size=18, label=str(k + 1))
        drone.set_velocity(0.0, 0.0, 0.0)
        end = stage.mission_time() + 3.0
        while stage.mission_time() < end:
            drone.set_velocity(0.0, 0.0, 0.0)
            draw_drone()
            stage.tick()
    stage.flash("Oba balony złapane: " + ", ".join(f"{t:.0f} s" for t in caught_times), colour=ACCENT, seconds=6)
    stage.finish(3.0)
    core.finish(drones)


if __name__ == "__main__":
    main()
