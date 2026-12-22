"""Broadcast view smoke test: a recorded match plays through the view off screen (Agg)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from pipeline.drones_battle import arena_visualizer as viz  # noqa: E402
from pipeline.drones_battle.broadcast_view import BroadcastView  # noqa: E402
from pipeline.drones_battle.core.recorder import read_recording  # noqa: E402
from pipeline.drones_battle.replay import _config_from_header, build_huds  # noqa: E402

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "03_hunters_evade_tricksters.jsonl"


def test_recorded_match_plays_through_the_broadcast_view(tmp_path) -> None:
    header, frames, result = read_recording(EXAMPLE)
    config = _config_from_header(header)
    view = viz.make_view(config, title="test")
    assert isinstance(view, BroadcastView)
    try:
        huds = build_huds(frames, config, result)
        for frame, hud in zip(frames, huds):
            view.render(frame["drones"], hud)
        view.fig.canvas.draw()
        view.fig.savefig(tmp_path / "last.png", dpi=40)
        kinds = {kind for _, kind, _ in view.director.moments}
        assert "kill" in kinds and "target" in kinds
        assert view.result_title.get_visible() and view.result_title.get_text()
    finally:
        view.close()


def test_classic_style_is_still_available() -> None:
    header, _, _ = read_recording(EXAMPLE)
    config = _config_from_header(header)
    view = viz.make_view(config, "classic", title="test")
    try:
        assert isinstance(view, viz.ArenaVisualizer)
    finally:
        view.close()
