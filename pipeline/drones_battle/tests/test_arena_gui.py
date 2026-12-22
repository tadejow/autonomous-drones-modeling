"""GUI smoke tests: the window is built and its settings reach the arena configuration.

Skipped where Tk cannot open a window (no display, no tkinter).
"""

from __future__ import annotations

import pytest

tk = pytest.importorskip("tkinter")

from pipeline.drones_battle import arena_gui, gui_theme  # noqa: E402
from pipeline.drones_battle import arena_visualizer as viz  # noqa: E402
from pipeline.drones_battle.core.sitl_probe import DroneLink  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.withdraw()
    application = arena_gui.ArenaApp(root, tmp_path)
    yield application
    application.validator.shutdown(wait=False, cancel_futures=True)
    root.destroy()


def test_theme_uses_the_team_colours_of_the_3d_view() -> None:
    assert gui_theme.ATTACKERS == viz.TEAM_COLORS["attackers"]
    assert gui_theme.DEFENDERS == viz.TEAM_COLORS["defenders"]


def test_settings_reach_the_config(app) -> None:
    app.wind_speed_var.set(4.5)
    app.wind_dir_var.set(370)
    app.view_var.set(arena_gui.VIEW_OPTIONS[2][0])
    config = app._config()
    assert config.sitl.wind_speed_mps == 4.5
    assert config.sitl.wind_direction_deg == 10.0
    assert config.visualization.topdown is True
    assert config.visualization.style == "classic"
    assert config.sandbox.isolation == "process"
    app.format_var.set("5v5")
    app._format_changed()
    assert len(app._config().all_ids) == 10
    assert "14550–14640" in app.ports_var.get()


def test_examples_listed_and_checkbox_toggles(app) -> None:
    keys = [k for k in app.entries if k.startswith("example:")]
    assert len(keys) >= 2
    app._toggle(keys[0])
    app._toggle(keys[1])
    assert app.summary_var.get().endswith("meczów: 2")
    app._toggle(keys[1])
    assert app.checked == {keys[0]}


def test_probe_result_is_shown_and_gates_the_match(app, monkeypatch) -> None:
    started = []
    asked = []
    monkeypatch.setattr(arena_gui.messagebox, "askyesno", lambda *a, **k: asked.append(a) or False)
    links = [DroneLink(i, "attackers" if i <= 3 else "defenders", f"udp:127.0.0.1:{14540 + 10 * i}",
                       online=i != 6, sysid=i, mode="GUIDED") for i in range(1, 7)]
    app.probing = True
    app._on_probed(links, lambda: started.append(True))
    assert app.sitl_var.get() == "5/6 dronów odpowiada, tryb GUIDED"
    assert asked and not started  # one drone missing: the user is asked, and said no
    app.probing = True
    app._on_probed([DroneLink(**{**link.__dict__, "online": True}) for link in links], lambda: started.append(True))
    assert started == [True]
