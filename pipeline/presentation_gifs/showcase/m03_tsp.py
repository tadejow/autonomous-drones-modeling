"""Misja 3: dron kurierski i problem komiwojażera (TSP).

Dziewięć domów czeka na paczki. Najpierw widać trasę z heurystyki najbliższego sąsiada
(zawsze leć do najbliższego nieodwiedzonego domu): szybka, ale z pętlami i skrzyżowaniami.
Potem 2-opt rozplątuje skrzyżowania (odwraca fragment trasy, jeśli to ją skraca) i dron
leci krótszą trasą w trybie AUTO. Przy każdym domu zawisa, zrzuca paczkę, a dom zmienia
kolor na zielony. Domy i trasa są też na mapie MAVProxy.
"""

from __future__ import annotations

import math

import numpy as np

from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.stage import (
    ACCENT, GREEN, INK, MUTED, RED, SAND, Quad, Stage, Trail, every,
)

SPEEDUP = 4.0  # SITL runs 4x faster than real time (the GIF is sped up anyway)

HEIGHT = 25.0
SPEED = 12.0
HOLD_S = 2.0
SEED = 202
HOUSES_COUNT = 9


def houses() -> list[tuple[float, float]]:
    """Nine (north, east) house positions, at least 48 m apart (fixed seed: the same every run)."""
    rng = np.random.default_rng(SEED)
    result: list = []
    while len(result) < HOUSES_COUNT:
        p = (float(rng.uniform(15, 190)), float(rng.uniform(-130, 130)))
        if all(math.dist(p, q) > 48 for q in result) and math.dist(p, (0, 0)) > 40:
            result.append(p)
    return result


def tour_length(points, order) -> float:
    path = [(0.0, 0.0)] + [points[i] for i in order] + [(0.0, 0.0)]
    return sum(math.dist(a, b) for a, b in zip(path, path[1:]))


def nearest_neighbour(points) -> list[int]:
    left = list(range(len(points)))
    current = (0.0, 0.0)
    order = []
    while left:
        j = min(left, key=lambda k: math.dist(current, points[k]))
        order.append(j)
        left.remove(j)
        current = points[j]
    return order


def two_opt(points, order) -> list[int]:
    best = list(order)
    improved = True
    while improved:
        improved = False
        for i in range(len(best) - 1):
            for k in range(i + 1, len(best)):
                candidate = best[:i] + best[i:k + 1][::-1] + best[k + 1:]
                if tour_length(points, candidate) < tour_length(points, best) - 1e-6:
                    best, improved = candidate, True
    return best


def main() -> None:
    drones = core.connect(1)
    drone = drones[0]
    points = houses()
    greedy = nearest_neighbour(points)
    better = two_opt(points, greedy)
    greedy_len, better_len = tour_length(points, greedy), tour_length(points, better)
    gain = 100 * (greedy_len - better_len) / greedy_len

    stage = Stage("Misja 3: kurier i problem komiwojażera",
                  f"{HOUSES_COUNT} domów, jedna trasa: najbliższy sąsiad, potem poprawka 2-opt",
                  extent=(-150, 150, -25, 205, 40), view=(46, -90), sway_deg=10, z_exaggeration=0.8, grid=25,
                  zoom=1.55)
    stage.points([(0.0, 0.0, 0.2)], INK, size=70, marker="s")
    stage.label((0.0, 6.0, 0.2), "baza", colour=INK, size=10)
    roofs = []
    for p in points:
        stage.box(p, (9.0, 9.0), 5.0, face=SAND, alpha=0.95)
        roofs.append(stage.ground_polygon([(p[0] - 4.5, p[1] - 4.5), (p[0] - 4.5, p[1] + 4.5),
                                           (p[0] + 4.5, p[1] + 4.5), (p[0] + 4.5, p[1] - 4.5)],
                                          face=SAND, edge=INK, height=5.05, width=0.8, zorder=6.5))
    trail = Trail(stage, ACCENT, length=3000, label="dron")
    quad = Quad(stage, ACCENT)
    stage.legend_entry("najbliższy sąsiad", MUTED, (0, (3, 2)))
    stage.legend_entry("2-opt", ACCENT, "-")
    stage.legend_entry("dostarczone", GREEN, "o")

    mp = core.MapLink()
    mp.clear()
    for i, p in enumerate(points):
        mp.marker(f"house{i}", p, core.rgb(SAND), kind="square", size=18)
    mp.marker("base", (0.0, 0.0), core.rgb(INK), kind="square", size=14)
    mp.fit(points + [(0.0, 0.0)])

    hud_ready = every(0.25)
    state = {"delivered": 0, "flown": 0.0, "last": None, "plan": "-"}
    drops: list = []  # falling parcels: (artist, house index, start time)

    def draw() -> None:
        pos = drone.position()
        if pos is not None:
            trail.add(pos)
            quad.update(pos, drone.attitude())
            if state["last"] is not None and stage._clock_start is not None:
                state["flown"] += math.dist(state["last"], pos)
            state["last"] = pos
        for artist, i, start in list(drops):
            k = min(1.0, (stage.mission_time() - start) / 1.2)
            n, e = points[i]
            artist._offsets3d = ([e], [n], [HEIGHT - (HEIGHT - 5.5) * k * k])
            if k >= 1.0:
                artist.remove()
                drops.remove((artist, i, start))
                roofs[i].set_facecolor(GREEN)
                stage.pulse((n, e, 5.2), GREEN, radius=14, seconds=1.4)
        if hud_ready():
            stage.hud({"czas": stage.clock(), "paczki": f"{state['delivered']}/{HOUSES_COUNT}",
                       "plan trasy": state["plan"], "przelecone": f"{state['flown'] / 1000:.2f} km"})
        stage.tick()

    core.take_off(drones, HEIGHT, tick=draw)
    stage.action()

    # --- planning, while the drone hovers over the base
    def route_points(order):
        return [(0.0, 0.0, HEIGHT)] + [(points[i][0], points[i][1], HEIGHT) for i in order] + [(0.0, 0.0, HEIGHT)]

    greedy_line = stage.line([(0, 0, HEIGHT)], MUTED, width=1.6, style=(0, (3, 2)), zorder=4)
    route = route_points(greedy)
    for k in range(2, len(route) + 1):
        p = np.array(route[:k])
        greedy_line.set_data_3d(p[:, 1], p[:, 0], p[:, 2])
        state["plan"] = f"{sum(math.dist(a, b) for a, b in zip(route[:k], route[1:k])) / 1000:.2f} km"
        stage.hold(0.35)
        draw()
    stage.flash(f"Najbliższy sąsiad: {greedy_len / 1000:.2f} km, ale trasa się krzyżuje", colour=INK, seconds=3.2)
    stage.hold(2.6)
    greedy_line.set_alpha(0.55)
    better_route = route_points(better)
    better_line = stage.line([(0, 0, HEIGHT)], ACCENT, width=2.0, zorder=4.2)
    for k in range(2, len(better_route) + 1):
        p = np.array(better_route[:k])
        better_line.set_data_3d(p[:, 1], p[:, 0], p[:, 2])
        stage.hold(0.22)
    state["plan"] = f"{better_len / 1000:.2f} km"
    stage.flash(f"2-opt: {better_len / 1000:.2f} km, o {gain:.0f} % krócej", colour=ACCENT, seconds=3.5)
    mp.polyline("greedy", [(p[0], p[1]) for p in route], (150, 156, 164), width=1)
    mp.polyline("route", [(p[0], p[1]) for p in better_route], core.rgb(ACCENT), width=2)
    for visit, i in enumerate(better):
        mp.marker(f"house{i}", points[i], core.rgb(SAND), kind="square", size=18, label=str(visit + 1))
        stage.label((points[i][0] + 6, points[i][1] + 6, 6.0), str(visit + 1), colour=INK, size=11, weight="bold")
    stage.hold(1.5)
    greedy_line.set_alpha(0.25)

    # --- the flight: one waypoint (with a hover) above every house, then home
    mission = [core.change_speed(SPEED)]
    mission += [core.waypoint(points[i][0], points[i][1], HEIGHT, hold_s=HOLD_S) for i in better]
    mission += [core.waypoint(0.0, 0.0, HEIGHT)]
    drone.upload_mission(mission)
    drone.start_mission()
    state["flown"] = 0.0
    house_item = {2 + k: i for k, i in enumerate(better)}  # mission item (1 = speed) -> house index
    delivered: set = set()
    while True:
        draw()
        item = drone.mission_item
        pos = drone.position()
        # the hover above house k ends when the mission moves on to the next item
        for it, i in house_item.items():
            if i not in delivered and pos and math.dist(pos[:2], points[i]) < 3.0 and item == it:
                delivered.add(i)
                state["delivered"] = len(delivered)
                parcel = stage.points([(points[i][0], points[i][1], HEIGHT - 1)], RED, size=55, marker="s",
                                      edge="white")
                drops.append((parcel, i, stage.mission_time()))
                mp.marker(f"house{i}", points[i], core.rgb(GREEN), kind="square", size=18,
                          label=str(better.index(i) + 1))
        if len(delivered) == HOUSES_COUNT and pos and math.dist(pos[:2], (0.0, 0.0)) < 4.0:
            break
    stage.flash(f"Wszystkie paczki w {stage.clock()}, trasa {better_len / 1000:.2f} km", colour=GREEN, seconds=6)
    stage.finish(3.0)
    core.finish(drones, land=True)


if __name__ == "__main__":
    main()
