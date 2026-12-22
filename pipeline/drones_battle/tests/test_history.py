"""game["history"]: previous snapshots passed to strategies, and the --vs-bots command."""

from __future__ import annotations

from pathlib import Path

from pipeline.drones_battle import tournament
from pipeline.drones_battle.arena_orchestrator import Match
from pipeline.drones_battle.backends import make_backend
from pipeline.drones_battle.core.config import ArenaConfig
from pipeline.drones_battle.core.sandbox import InlineController, StrategyCall

TEMPLATE = Path(__file__).resolve().parent.parent / "student_teams" / "_szablon"


class RecordingController(InlineController):
    """The example strategy, plus a copy of every call it received."""

    def __init__(self, team: str, ref: str, ids: tuple[int, ...]) -> None:
        super().__init__(team, ref, ids)
        self.calls: list[StrategyCall] = []

    def submit(self, call: StrategyCall) -> None:
        self.calls.append(call)
        super().submit(call)


def _play(history_ticks: int) -> tuple[RecordingController, RecordingController]:
    config = ArenaConfig().with_overrides(sandbox={"isolation": "inline"}, game={"history_ticks": history_ticks})
    backend = make_backend("kinematic", config, seed=1, realtime=False)
    attackers = RecordingController("attackers", "pipeline.drones_battle.team_attacker", config.game.attacker_ids)
    defenders = RecordingController("defenders", "pipeline.drones_battle.team_defender", config.game.defender_ids)
    backend.connect()
    backend.takeoff_all(config.arena.takeoff_alt_m)
    Match(config, backend, attackers, defenders, realtime=False).run()
    return attackers, defenders


def test_history_holds_the_previous_ticks_oldest_first() -> None:
    attackers, defenders = _play(history_ticks=5)
    assert len(attackers.calls) > 10
    assert attackers.calls[0].game["history"] == []
    assert attackers.calls[0].game["think_budget_s"] == 0.03
    for index in (1, 3, 10):
        call = attackers.calls[index]
        history = call.game["history"]
        assert len(history) == min(index, 5)
        previous = attackers.calls[index - len(history):index]
        assert [h["time"] for h in history] == [c.current_time for c in previous]
        assert history[-1]["my_team"] == previous[-1].my_team
        assert history[-1]["enemy_team"] == previous[-1].enemy_team
    # The defenders see the same snapshots from their side.
    snapshot = defenders.calls[10].game["history"][-1]
    assert snapshot["my_team"] == attackers.calls[10].game["history"][-1]["enemy_team"]


def test_history_can_be_switched_off() -> None:
    attackers, _ = _play(history_ticks=0)
    assert all(call.game["history"] == [] for call in attackers.calls)


def test_vs_bots_plays_both_roles_against_every_bot(capsys) -> None:
    tournament.main(["--vs-bots", str(TEMPLATE), "--rounds", "1", "--teams", "baseline", "hunters"])
    out = capsys.readouterr().out
    assert out.count("(atak) vs") == 4  # 2 bots x 2 roles
    assert "| baseline |" in out and "| hunters |" in out
    assert "Razem: atak" in out
