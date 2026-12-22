"""The camera director of the broadcast view: what is worth showing right now.

The broadcast view (``broadcast_view.py``) shows one 3D camera. Most of the
time it is a wide shot framing every drone still in the air and the target.
When something unusual happens the director cuts to a close-up for a few
seconds and writes a caption:

* a drone is shot down (a defender's hit or a kamikaze collision),
* an attacker gets close to the target sphere,
* an attacker and a defender fly close to each other (a duel),
* a drone makes a sharp manoeuvre (high acceleration: a hard turn or brake).

Only frames go in (positions, velocities and ``alive`` flags, as published by
the arena 10 times per second), so the same logic works live, in replays and
with SITL. The module has no drawing code and is tested on its own.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional

Vec3 = tuple[float, float, float]

KILL, TARGET, DUEL, MANOEUVRE = "kill", "target", "duel", "manoeuvre"
PRIORITY = {KILL: 4, TARGET: 3, DUEL: 2, MANOEUVRE: 1}
HOLD_S = {KILL: 3.2, TARGET: 2.6, DUEL: 2.4, MANOEUVRE: 2.0}
CLOSE_UP_RADIUS_M = {KILL: 14.0, TARGET: 18.0, DUEL: 15.0, MANOEUVRE: 13.0}

DUEL_RANGE_M = 9.0            # attacker-defender distance that makes a duel
TARGET_RANGE_M = 22.0         # attacker this close to the target sphere centre
ACCEL_THRESHOLD = 4.5         # m/s^2, horizontal; kinematic drones reach ~6, SITL copters ~5
START_GRACE_S = 2.0           # every drone accelerates at the start: no manoeuvre close-ups then
COOLDOWN_S = 1.2              # wide shot at least this long between two close-ups of the same kind
SMOOTHING_S = 0.55            # camera time constant (centre and radius glide, never jump)
WIDE_MARGIN_M = 18.0
WIDE_MIN_RADIUS_M = 35.0


@dataclass(frozen=True)
class Highlight:
    kind: str
    started: float
    until: float
    centre: Vec3
    radius: float
    caption: str
    drones: tuple[int, ...] = ()

    @property
    def priority(self) -> int:
        return PRIORITY[self.kind]


@dataclass
class Shot:
    """What the camera shows in one frame (NED metres; ``radius`` = half the horizontal view)."""

    centre: Vec3
    radius: float
    close_up: bool
    caption: str = ""
    kind: str = ""
    drones: tuple[int, ...] = ()


@dataclass
class Director:
    """Feed it every frame with :meth:`update`; it returns the smoothed :class:`Shot`."""

    target: Vec3
    bounds: tuple[tuple[float, float], tuple[float, float]]   # (north_min, north_max), (east_min, east_max)
    team_of: Any = None                                         # drone id -> "attackers"/"defenders"
    highlight: Optional[Highlight] = None
    moments: list[tuple[float, str, str]] = field(default_factory=list)   # (time, kind, caption) of close-ups
    _alive: dict[int, bool] = field(default_factory=dict)
    _velocity: dict[int, tuple[float, Vec3]] = field(default_factory=dict)
    _accel: dict[int, float] = field(default_factory=dict)
    _turned: dict[int, bool] = field(default_factory=dict)   # last big velocity change was a turn
    _last_end: dict[str, float] = field(default_factory=dict)
    _centre: Optional[Vec3] = None
    _radius: Optional[float] = None
    _time: Optional[float] = None
    _duels_seen: set[tuple[int, int]] = field(default_factory=set)

    def reset(self) -> None:
        self.highlight = None
        self.moments.clear()
        for store in (self._alive, self._velocity, self._accel, self._turned, self._last_end):
            store.clear()
        self._duels_seen.clear()
        self._centre = self._radius = self._time = None

    # ------------------------------------------------------------------ detection
    def _team(self, drone_id: int, state: dict[str, Any]) -> str:
        team = state.get("team")
        if team:
            return team
        return self.team_of(drone_id) if self.team_of else "attackers"

    def _candidates(self, time_s: float, drones: dict[int, dict[str, Any]]) -> list[Highlight]:
        found: list[Highlight] = []
        alive = {i: bool(s.get("alive", True)) for i, s in drones.items()}
        attackers = [i for i, s in drones.items() if alive[i] and self._team(i, s) == "attackers"]
        defenders = [i for i, s in drones.items() if alive[i] and self._team(i, s) == "defenders"]

        # Shot down since the previous frame.
        fallen = [i for i, a in alive.items() if not a and self._alive.get(i, True) and i in self._alive]
        if fallen:
            centre = _mean([_pos(drones[i]) for i in fallen])
            caption = _fallen_caption({i: self._team(i, drones[i]) for i in fallen})
            found.append(self._make(KILL, time_s, centre, caption, tuple(sorted(fallen))))

        # An attacker close to the target.
        for i in attackers:
            distance = _dist(_pos(drones[i]), self.target)
            if distance < TARGET_RANGE_M:
                centre = _mean([_pos(drones[i]), self.target])
                found.append(self._make(TARGET, time_s, centre, f"Atakujący {i} {distance:.0f} m od celu", (i,)))

        # Duels: the closest attacker-defender pair within range.
        best: Optional[tuple[float, int, int]] = None
        for a in attackers:
            for d in defenders:
                distance = _dist(_pos(drones[a]), _pos(drones[d]))
                if distance < DUEL_RANGE_M and (best is None or distance < best[0]):
                    best = (distance, a, d)
        if best is not None:
            distance, a, d = best
            if (a, d) not in self._duels_seen or self.highlight is None:
                centre = _mean([_pos(drones[a]), _pos(drones[d])])
                found.append(self._make(DUEL, time_s, centre,
                                        f"Pojedynek: atakujący {a} i obrońca {d}, {distance:.1f} m", (a, d)))
            self._duels_seen.add((a, d))

        # Sharp manoeuvres: horizontal acceleration from consecutive velocities (not the start).
        for i in (attackers + defenders) if time_s >= START_GRACE_S else []:
            accel = self._accel.get(i, 0.0)
            if accel > ACCEL_THRESHOLD:
                who = f"{_name(self._team(i, drones[i]))} {i}"
                what = "Ostry zwrot" if self._turned.get(i, False) else "Gwałtowna zmiana prędkości"
                found.append(self._make(MANOEUVRE, time_s, _pos(drones[i]), f"{what}: {who}, {accel:.1f} m/s²", (i,)))
        return found

    def _make(self, kind: str, time_s: float, centre: Vec3, caption: str, drones: tuple[int, ...]) -> Highlight:
        return Highlight(kind, time_s, time_s + HOLD_S[kind], centre, CLOSE_UP_RADIUS_M[kind], caption, drones)

    def _track_motion(self, time_s: float, drones: dict[int, dict[str, Any]]) -> None:
        for i, state in drones.items():
            vel = tuple(float(v) for v in state.get("vel", (0.0, 0.0, 0.0)))
            previous = self._velocity.get(i)
            if previous is not None and time_s > previous[0]:
                dt = time_s - previous[0]
                raw = math.hypot(vel[0] - previous[1][0], vel[1] - previous[1][1]) / dt
                # Smooth over ~0.3 s: one noisy SITL sample must not trigger a close-up.
                self._accel[i] = 0.6 * self._accel.get(i, raw) + 0.4 * raw
                if raw > 0.5 * ACCEL_THRESHOLD:
                    self._turned[i] = _turning(previous, state)
            self._velocity[i] = (time_s, vel)  # type: ignore[assignment]

    # ------------------------------------------------------------------ camera
    def update(self, time_s: float, drones: dict[Any, dict[str, Any]]) -> Shot:
        drones = {int(i): s for i, s in drones.items()}
        if self._time is not None and time_s < self._time - 1e-6:
            self.reset()  # replay jumped back or a new match started
        candidates = self._candidates(time_s, drones)
        self._track_motion(time_s, drones)
        self._alive = {i: bool(s.get("alive", True)) for i, s in drones.items()}

        current = self.highlight
        if current is not None and time_s >= current.until:
            self._last_end[current.kind] = time_s
            current = None
        for candidate in sorted(candidates, key=lambda h: -h.priority):
            if current is not None and candidate.kind == current.kind and set(candidate.drones) & set(current.drones):
                # The same moment goes on: follow it and keep it a little longer (not forever).
                current = Highlight(current.kind, current.started,
                                    min(max(current.until, time_s + 0.8), current.started + 2.0 * HOLD_S[current.kind]),
                                    candidate.centre, current.radius, candidate.caption, current.drones)
                break
            if current is not None and candidate.priority <= current.priority:
                continue
            if candidate.kind != KILL and time_s - self._last_end.get(candidate.kind, -1e9) < COOLDOWN_S:
                continue
            current = candidate
            self.moments.append((time_s, candidate.kind, candidate.caption))
            break
        self.highlight = current

        if current is not None:
            goal_centre, goal_radius, close_up = current.centre, current.radius, True
        else:
            goal_centre, goal_radius = self._wide(drones)
            close_up = False
        dt = 0.1 if self._time is None else max(time_s - self._time, 0.0)
        self._time = time_s
        if self._centre is None or self._radius is None:
            self._centre, self._radius = goal_centre, goal_radius
        else:
            k = 1.0 - math.exp(-dt / SMOOTHING_S)
            self._centre = tuple(c + k * (g - c) for c, g in zip(self._centre, goal_centre))  # type: ignore[assignment]
            self._radius = self._radius + k * (goal_radius - self._radius)
        return Shot(self._centre, self._radius, close_up, current.caption if current else "",
                    current.kind if current else "", current.drones if current else ())

    def _wide(self, drones: dict[int, dict[str, Any]]) -> tuple[Vec3, float]:
        """Frames every drone in the air and the target, inside the arena."""
        points = [_pos(s) for s in drones.values() if s.get("alive", True)] + [self.target]
        north = [p[0] for p in points]
        east = [p[1] for p in points]
        centre = ((min(north) + max(north)) / 2.0, (min(east) + max(east)) / 2.0, 0.0)
        half = max(max(north) - min(north), max(east) - min(east)) / 2.0 + WIDE_MARGIN_M
        (n0, n1), (e0, e1) = self.bounds
        half = min(max(half, WIDE_MIN_RADIUS_M), max(n1 - n0, e1 - e0) / 2.0)
        return centre, half


def _pos(state: dict[str, Any]) -> Vec3:
    p = state["pos"]
    return float(p[0]), float(p[1]), float(p[2])


def _dist(a: Vec3, b: Vec3) -> float:
    return math.dist(a, b)


def _mean(points: list[Vec3]) -> Vec3:
    return tuple(sum(c) / len(points) for c in zip(*points))  # type: ignore[return-value]


def _name(team: str) -> str:
    return "atakujący" if team == "attackers" else "obrońca"


def _fallen_caption(fallen: dict[int, str]) -> str:
    attackers = sorted(i for i, t in fallen.items() if t == "attackers")
    defenders = sorted(i for i, t in fallen.items() if t == "defenders")
    if len(attackers) == 1 and len(defenders) == 1:
        return f"Zderzenie kamikadze: obrońca {defenders[0]} i atakujący {attackers[0]}"
    if len(fallen) == 1:
        (i, team), = fallen.items()
        return f"Strącony {_name(team)} {i}"
    parts = []
    if attackers:
        parts.append("atakujący " + ", ".join(map(str, attackers)))
    if defenders:
        parts.append(("obrońca " if len(defenders) == 1 else "obrońcy ") + ", ".join(map(str, defenders)))
    return "Strąceni: " + "; ".join(parts)


def _turning(previous: Optional[tuple[float, Vec3]], state: dict[str, Any]) -> bool:
    """True when the heading changed more than the speed (a turn, not a brake or a burst)."""
    if previous is None:
        return True
    v0, v1 = previous[1], state.get("vel", (0.0, 0.0, 0.0))
    s0, s1 = math.hypot(v0[0], v0[1]), math.hypot(v1[0], v1[1])
    if s0 < 1.0 or s1 < 1.0:
        return False
    cos = (v0[0] * v1[0] + v0[1] * v1[1]) / (s0 * s1)
    return cos < math.cos(math.radians(8.0))
