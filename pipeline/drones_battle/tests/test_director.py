"""Camera director of the broadcast view: which moments get a close-up."""

from __future__ import annotations

from pipeline.drones_battle.core import director as d

TARGET = (200.0, 0.0, -10.0)
BOUNDS = ((-40.0, 260.0), (-60.0, 60.0))


def drone(team: str, n: float, e: float = 0.0, alt: float = 15.0, vel=(5.0, 0.0, 0.0), alive: bool = True) -> dict:
    return {"pos": (n, e, -alt), "vel": vel, "team": team, "alive": alive}


def far_apart(time_s: float, **changes) -> dict:
    """Attackers at the south end, defenders near the target: nothing worth a close-up."""
    drones = {1: drone("attackers", 0.0 + 5 * time_s), 2: drone("attackers", 0.0 + 5 * time_s, 20.0),
              4: drone("defenders", 180.0, vel=(0.0, 0.0, 0.0)), 5: drone("defenders", 180.0, 20.0, vel=(0.0, 0.0, 0.0))}
    drones.update(changes)
    return drones


def run(director: d.Director, frames) -> list[d.Shot]:
    return [director.update(t, drones) for t, drones in frames]


def test_wide_shot_frames_every_drone_and_the_target() -> None:
    director = d.Director(TARGET, BOUNDS)
    shots = run(director, [(t / 10, far_apart(t / 10)) for t in range(30)])
    shot = shots[-1]
    assert not shot.close_up and shot.caption == ""
    for n in (0.0, 200.0):
        assert abs(shot.centre[0] - n) <= shot.radius
    assert director.moments == []


def test_kill_cuts_to_a_close_up_with_a_caption() -> None:
    director = d.Director(TARGET, BOUNDS)
    frames = [(t / 10, far_apart(t / 10)) for t in range(30)]
    frames.append((3.0, far_apart(3.0, **{"1": None}) | {1: drone("attackers", 15.0, alive=False)}))
    shot = run(director, [(t, {k: v for k, v in f.items() if v is not None}) for t, f in frames])[-1]
    assert shot.close_up and shot.kind == d.KILL
    assert "atakujący 1" in shot.caption
    assert director.moments[-1][1] == d.KILL


def test_duel_and_target_moments() -> None:
    director = d.Director(TARGET, BOUNDS)
    duel = far_apart(3.0, **{})
    duel[1] = drone("attackers", 100.0)
    duel[4] = drone("defenders", 104.0, vel=(0.0, 0.0, 0.0))
    run(director, [(t / 10, far_apart(t / 10)) for t in range(30)])
    shot = director.update(3.0, duel)
    assert shot.kind == d.DUEL and shot.drones == (1, 4)

    near = far_apart(10.0)
    near[2] = drone("attackers", 190.0, alt=10.0)
    shot = director.update(10.0, near)   # higher priority than the running duel
    assert shot.kind == d.TARGET and "Atakujący 2" in shot.caption


def test_one_noisy_sample_is_not_a_manoeuvre_but_a_sharp_turn_is() -> None:
    director = d.Director(TARGET, BOUNDS)
    frames = [(t / 10, far_apart(t / 10)) for t in range(30)]
    run(director, frames)
    noisy = far_apart(3.0)
    noisy[4] = drone("defenders", 180.0, vel=(0.4, 0.0, 0.0))   # 4 m/s^2 for one tick, smoothed below threshold
    assert director.update(3.0, noisy).kind != d.MANOEUVRE
    # Attacker 1 turns from north to east at 5 m/s within a few ticks.
    shot = None
    for step in range(1, 6):
        t = 3.0 + step / 10
        turning = far_apart(t)
        turning[1] = drone("attackers", 15.0, vel=(0.0, 5.0, 0.0))
        shot = director.update(t, turning)
    assert shot is not None and shot.kind == d.MANOEUVRE and shot.caption.startswith("Ostry zwrot")


def test_no_manoeuvre_close_ups_during_the_start() -> None:
    director = d.Director(TARGET, BOUNDS)
    start = [(t / 10, far_apart(t / 10, **{"1": None}) | {1: drone("attackers", 0.0, vel=(t * 1.0, 0.0, 0.0))})
             for t in range(15)]
    shots = run(director, [(t, {k: v for k, v in f.items() if v is not None}) for t, f in start])
    assert all(not s.close_up for s in shots)


def test_jumping_back_in_time_resets_the_director() -> None:
    director = d.Director(TARGET, BOUNDS)
    run(director, [(t / 10, far_apart(t / 10)) for t in range(30)])
    director.update(3.0, far_apart(3.0) | {1: drone("attackers", 15.0, alive=False)})
    assert director.moments
    director.update(0.5, far_apart(0.5))
    assert director.moments == [] and director.highlight is None
