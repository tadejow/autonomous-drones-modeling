"""Replays a recorded match (no SITL needed) and optionally exports a GIF/MP4.

Examples::

    python -m pipeline.drones_battle.replay pipeline/drones_battle/matches/2026-10-12_101500.jsonl
    python -m pipeline.drones_battle.replay match.jsonl --save battle.gif --fps 10
    python -m pipeline.drones_battle.replay latest --analyze    # near misses etc. of the newest match

Controls in the window: the slider at the bottom moves through time, the space
bar pauses and resumes.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Optional

from pipeline.drones_battle.arena_visualizer import make_view
from pipeline.drones_battle.core.config import ArenaConfig
from pipeline.drones_battle.core.match_analysis import analyze_recording
from pipeline.drones_battle.core.recorder import read_recording
from pipeline.drones_battle.core.types import EventKind, GameEvent


MATCHES_DIR = Path(__file__).resolve().parent / "matches"


def resolve_recording(name: str) -> Path:
    """``latest`` = the newest recording in ``matches/`` (where the orchestrator saves every match)."""
    if name != "latest":
        return Path(name)
    recordings = sorted(MATCHES_DIR.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not recordings:
        raise SystemExit(f"No recordings in {MATCHES_DIR}")
    return recordings[-1]


def shrink_gif(path: Path, extra_colours: int = 40) -> None:
    """One palette for the whole GIF, no dithering: 3-4x smaller files.

    The colours of ``palette.py`` (teams, target, paper) are always in the palette,
    so a shared palette never turns attackers and defenders into the same brown.
    """
    from PIL import Image, ImageSequence

    from pipeline.drones_battle import palette

    with Image.open(path) as gif:
        duration = gif.info.get("duration", 200)
        frames = [frame.convert("RGB") for frame in ImageSequence.Iterator(gif)]
    keys = [value for name, value in vars(palette).items()
            if name.isupper() and isinstance(value, str) and value.startswith("#") and len(value) == 7]
    rgb = [tuple(int(value[i:i + 2], 16) for i in (1, 3, 5)) for value in dict.fromkeys(keys)]
    width, height = frames[0].size
    picks = frames[:: max(len(frames) // 4, 1)][:4]
    sample = Image.new("RGB", (width, height * len(picks)))
    for row, frame in enumerate(picks):
        sample.paste(frame, (0, height * row))
    sampled = sample.quantize(colors=extra_colours, method=Image.Quantize.MEDIANCUT).getpalette()[: 3 * extra_colours]
    colours = [c for colour in rgb for c in colour] + list(sampled)
    shared = Image.new("P", (1, 1))
    shared.putpalette(colours + colours[:3] * (256 - len(colours) // 3))
    out = [frame.quantize(palette=shared, dither=Image.Dither.NONE) for frame in frames]
    out[0].save(path, save_all=True, append_images=out[1:], duration=duration, loop=0)


def team_name(reference: str) -> str:
    """``pipeline.drones_battle.teams.hunters.attacker`` or ``.../300538/attacker.py`` -> ``hunters`` / ``300538``."""
    parts = [p for p in reference.replace("\\", "/").replace(".py", "").replace("/", ".").split(".") if p]
    if len(parts) >= 2 and parts[-1] in ("attacker", "defender", "team_attacker", "team_defender"):
        return parts[-2]
    return reference


def _config_from_header(header: dict[str, Any]) -> ArenaConfig:
    raw = header.get("config")
    return ArenaConfig().with_overrides(**raw) if raw else ArenaConfig()


def _event(record: dict[str, Any]) -> GameEvent:
    position = record.get("position")
    return GameEvent(
        EventKind(record["kind"]), record["time"], record.get("actor"), record.get("victim"),
        None if position is None else tuple(position), record.get("detail", ""),
    )


def build_huds(frames: list[dict[str, Any]], config: ArenaConfig, result: Optional[dict[str, Any]]) -> list[dict]:
    """Cumulative HUD (events so far, hit markers, alive counts) for every frame."""
    huds: list[dict] = []
    lines: list[str] = []
    hits: list[Any] = []
    for index, frame in enumerate(frames):
        for record in frame.get("events", []):
            event = _event(record)
            lines.append(event.describe())
            if event.kind is EventKind.HIT and event.position is not None:
                hits.append(event.position)
        drones = frame["drones"]
        banner = None
        if result and index == len(frames) - 1:
            banner = f"{result['winner'].upper()} WIN ({result['reason']}, t = {result['time']:.1f} s)"
        huds.append({
            "time": frame["t"],
            "max_time": config.game.max_time_s,
            "alive": {
                team: sum(1 for d in drones.values() if d["team"] == team and d["alive"])
                for team in ("attackers", "defenders")
            },
            "events": list(lines[-5:]),
            "hits": list(hits),
            "banner": banner,
        })
    return huds


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Replay a recorded drone battle.")
    parser.add_argument("recording", help="JSONL file, or 'latest' for the newest file in matches/")
    parser.add_argument("--analyze", action="store_true",
                        help="print closest approaches, altitudes, telemetry and loop timing (no window)")
    parser.add_argument("--save", default=None, help="output .gif or .mp4 (needs ffmpeg for mp4)")
    parser.add_argument("--fps", type=int, default=10)
    parser.add_argument("--dpi", type=int, default=60, help="resolution of the exported file")
    parser.add_argument("--step", type=int, default=1, help="use every N-th frame")
    parser.add_argument("--topdown", action="store_true", help="classic view: add the top-down map")
    parser.add_argument("--style", choices=("broadcast", "classic"), default=None,
                        help="broadcast (directed camera with close-ups) or classic (two fixed cameras); "
                             "default: [visualization] style of the recording's configuration")
    args = parser.parse_args(argv)

    path = resolve_recording(args.recording)
    header, frames, result = read_recording(path)
    if not frames:
        raise SystemExit("The recording has no frames.")
    if args.analyze:
        print(f"Recording: {path}")
        for line in analyze_recording(header, frames, result):
            print(line)
        return
    frames = frames[:: max(args.step, 1)]
    config = _config_from_header(header)
    huds = build_huds(frames, config, result)
    title = f"Powtórka: {team_name(header.get('attacker', '?'))} (atak) vs {team_name(header.get('defender', '?'))} (obrona)"
    style = args.style or ("classic" if args.topdown else None)
    visualizer = make_view(
        config, style, topdown=args.topdown or None, title=title, window_layout=None if args.save else "maximized"
    )

    def draw(index: int) -> None:
        visualizer.history.clear()
        start = max(0, index - visualizer.trail_length + 1)
        for past, past_hud in zip(frames[start:index], huds[start:index]):
            visualizer.render(past["drones"], past_hud)
        visualizer.render(frames[index]["drones"], huds[index])
        visualizer.present()

    if args.save:
        from matplotlib.animation import FFMpegWriter, FuncAnimation, PillowWriter

        def advance(index: int) -> list[Any]:
            visualizer.render(frames[index]["drones"], huds[index])
            return []

        # Hold the final frame (result banner) for two seconds.
        sequence = list(range(len(frames))) + [len(frames) - 1] * (2 * args.fps)
        animation = FuncAnimation(visualizer.fig, advance, frames=sequence, blit=False)
        writer = PillowWriter(fps=args.fps) if args.save.endswith(".gif") else FFMpegWriter(fps=args.fps)
        animation.save(args.save, writer=writer, dpi=args.dpi)
        if args.save.endswith(".gif"):
            shrink_gif(Path(args.save))
        print(f"Saved {args.save}")
        return

    from matplotlib.widgets import Slider

    slider_ax = visualizer.fig.add_axes((0.2, 0.02, 0.6, 0.025))
    slider = Slider(slider_ax, "frame", 0, len(frames) - 1, valinit=0, valstep=1)
    state = {"index": 0, "playing": True, "internal": False}

    def on_slider(value: float) -> None:
        if state["internal"]:
            return
        state["index"] = int(value)
        draw(state["index"])

    def on_key(event: Any) -> None:
        if event.key == " ":
            state["playing"] = not state["playing"]

    slider.on_changed(on_slider)
    visualizer.fig.canvas.mpl_connect("key_press_event", on_key)
    while visualizer.is_open():
        if state["playing"] and state["index"] < len(frames) - 1:
            state["index"] += 1
            visualizer.render(frames[state["index"]]["drones"], huds[state["index"]])
            visualizer.present()
            # Moving the slider redraws the whole figure, so only every 10th frame.
            if state["index"] % 10 == 0 or state["index"] == len(frames) - 1:
                state["internal"] = True
                slider.set_val(state["index"])
                state["internal"] = False
        visualizer.idle(1.0 / args.fps)


if __name__ == "__main__":
    main()
