"""Cucker-Smale flocking for the swarm scenarios (Misja 7 and 8), on real SITL drones.

Model (for follower i, with neighbours j it listens to)::

    dv_i/dt = 1/N * sum_j  w_j * psi(|x_j - x_i|) * (v_j - v_i)   + separation + weak cohesion
    psi(r)  = K / (1 + r^2 / sigma^2)^beta

``w_j`` is larger for a leader, so the flock follows it. Each follower keeps its commanded
velocity ``u_i`` (integrated from the equation above in simulation time) and sends it to
ArduPilot in GUIDED (SET_POSITION_TARGET_LOCAL_NED); positions come from GPS. Leaders fly a
path given by the scenario. ``FlockView`` draws the drones, their trails and the links whose
opacity is the weight psi(r): close neighbours influence each other more.
"""

from __future__ import annotations

import math
from typing import Callable, Optional, Sequence

import numpy as np
from matplotlib.colors import to_rgba
from mpl_toolkits.mplot3d.art3d import Line3DCollection

from pipeline.presentation_gifs.showcase import core
from pipeline.presentation_gifs.showcase.stage import Quad, Stage, Trail


class Flock:
    def __init__(self, drones: Sequence[core.Drone], leaders: Sequence[int], heights: Sequence[float],
                 k: float = 1.6, sigma: float = 12.0, beta: float = 0.6, leader_weight: float = 5.0,
                 separation: float = 7.0, cohesion: float = 0.025, max_speed: float = 9.0) -> None:
        self.drones = list(drones)
        self.leaders = list(leaders)
        self.followers = [i for i in range(len(drones)) if i not in self.leaders]
        self.heights = list(heights)
        self.k, self.sigma, self.beta = k, sigma, beta
        self.leader_weight = leader_weight
        self.separation = separation
        self.cohesion = cohesion
        self.max_speed = max_speed
        self.u = np.zeros((len(drones), 3))           # commanded velocity (north, east, up)
        self.p = np.zeros((len(drones), 3))           # measured position
        self.v = np.zeros((len(drones), 3))           # measured velocity
        # who listens to whom: follower -> set of drone indices (leaders and followers)
        self.listens: dict[int, set] = {i: set(range(len(drones))) - {i} for i in self.followers}
        self.enabled = False

    def psi(self, r):
        return self.k / (1.0 + (np.asarray(r) / self.sigma) ** 2) ** self.beta

    def measure(self) -> bool:
        for i, d in enumerate(self.drones):
            pos = d.position()
            if pos is None:
                return False
            self.p[i] = pos
            self.v[i] = d.velocity()
        return True

    def set_groups(self, groups: Sequence[Sequence[int]]) -> None:
        """Each group (leaders and followers) only listens to itself."""
        for group in groups:
            for i in group:
                if i in self.listens:
                    self.listens[i] = set(group) - {i}

    def scatter(self, speed: float, seed: int = 5) -> None:
        """Random initial velocities of the followers (the disordered start)."""
        rng = np.random.default_rng(seed)
        for i in self.followers:
            a = rng.uniform(0, 2 * math.pi)
            self.u[i] = [speed * math.cos(a), speed * math.sin(a), 0.0]

    def step(self, dt: float) -> None:
        n = len(self.drones)
        for i in self.followers:
            acc = np.zeros(3)
            if self.enabled:
                for j in self.listens[i]:
                    d = self.p[j] - self.p[i]
                    r = float(np.linalg.norm(d[:2]))
                    w = self.leader_weight if j in self.leaders else 1.0
                    vj = self.v[j] if j in self.leaders else self.u[j]
                    acc += w * float(self.psi(r)) * (vj - self.u[i]) / n
                    acc += self.cohesion * w * d / n
            for j in range(n):  # keep apart from everybody (also other groups)
                if j == i:
                    continue
                d = self.p[i] - self.p[j]
                r = float(np.linalg.norm(d[:2]))
                if 0.01 < r < self.separation:
                    acc[:2] += 2.5 * (self.separation - r) / self.separation * d[:2] / r
            self.u[i] += dt * acc
            self.u[i][2] = 0.0
            speed = float(np.linalg.norm(self.u[i]))
            if speed > self.max_speed:
                self.u[i] *= self.max_speed / speed

    def command(self) -> None:
        for i in self.followers:
            climb = 0.8 * (self.heights[i] - self.p[i][2])
            un, ue = self.u[i][0], self.u[i][1]
            yaw = math.degrees(math.atan2(ue, un)) if math.hypot(un, ue) > 0.5 else None
            self.drones[i].set_velocity(float(un), float(ue), float(np.clip(climb, -2, 2)), yaw_deg=yaw)

    def fly_leader(self, i: int, target: np.ndarray, velocity: np.ndarray, gain: float = 0.8) -> None:
        """Leader: follow a path point with feed-forward velocity and a position correction."""
        error = target - self.p[i]
        cmd = velocity + gain * error
        cmd[2] = 0.8 * (self.heights[i] - self.p[i][2])
        yaw = math.degrees(math.atan2(cmd[1], cmd[0])) if math.hypot(cmd[0], cmd[1]) > 0.5 else None
        self.drones[i].set_velocity(float(cmd[0]), float(cmd[1]), float(np.clip(cmd[2], -2, 2)), yaw_deg=yaw)

    def alignment(self, members: Optional[Sequence[int]] = None) -> float:
        """Order parameter phi = |sum v| / sum |v| (1 = all fly the same way)."""
        idx = list(members) if members is not None else list(range(len(self.drones)))
        v = self.v[idx][:, :2]
        total = float(np.linalg.norm(v, axis=1).sum())
        return float(np.linalg.norm(v.sum(axis=0)) / total) if total > 1e-6 else 0.0

    def min_distance(self) -> float:
        best = float("inf")
        for i in range(len(self.drones)):
            for j in range(i + 1, len(self.drones)):
                best = min(best, float(np.linalg.norm(self.p[i] - self.p[j])))
        return best


class FlockView:
    """Drones (quads + trails) and the psi(r) links between those that listen to each other."""

    def __init__(self, stage: Stage, flock: Flock, colours: Sequence[str], link_colour: str,
                 trail_length: int = 260, leader_scale: float = 1.35) -> None:
        self.stage = stage
        self.flock = flock
        self.colours = list(colours)
        self.link_rgba = np.array(to_rgba(link_colour))
        e0, e1, n0, n1, _ = stage.extent
        arm = 0.022 * max(e1 - e0, n1 - n0)
        self.quads = [Quad(stage, c, arm=arm * (leader_scale if i in flock.leaders else 1.0), drop_line=False,
                           nose_colour="tint") for i, c in enumerate(self.colours)]
        self.trails = [Trail(stage, c, length=trail_length, width=1.8 if i in flock.leaders else 1.4, shadow=False)
                       for i, c in enumerate(self.colours)]
        self.links = Line3DCollection([], linewidths=1.3, zorder=4.5)
        stage.ax.add_collection3d(self.links, autolim=False)
        self.show_links = True

    def recolour(self, i: int, colour: str) -> None:
        self.colours[i] = colour
        self.quads[i].recolour(colour)
        self.trails[i].recolour(colour)

    def update(self) -> None:
        f = self.flock
        for i, d in enumerate(f.drones):
            self.trails[i].add(tuple(f.p[i]))
            self.quads[i].update(tuple(f.p[i]), d.attitude())
        segs, colours = [], []
        if self.show_links:
            done = set()
            for i in f.followers:
                for j in f.listens[i]:
                    if (j, i) in done:
                        continue
                    done.add((i, j))
                    r = float(np.linalg.norm(f.p[i][:2] - f.p[j][:2]))
                    a = min(0.75, float(f.psi(r)) / f.k * 0.85)
                    if a < 0.05:
                        continue
                    segs.append([(f.p[i][1], f.p[i][0], f.p[i][2]), (f.p[j][1], f.p[j][0], f.p[j][2])])
                    c = self.link_rgba.copy()
                    c[3] = a
                    colours.append(c)
        self.links.set_segments(segs)
        if colours:
            self.links.set_color(colours)


def run(stage: Stage, flock: Flock, until: Callable[[float], bool], before_step: Callable[[float], None],
        view: FlockView, after_step: Optional[Callable[[float], None]] = None) -> None:
    """Main loop: measure, leaders + flock step in simulation time, draw; ``until(t)`` ends it."""
    last = stage.mission_time()
    while True:
        t = stage.mission_time()
        if until(t):
            return
        dt = max(0.0, min(0.5, t - last))
        last = t
        if flock.measure():
            before_step(t)
            flock.step(dt)
            flock.command()
            view.update()
            if after_step:
                after_step(t)
        stage.tick()
