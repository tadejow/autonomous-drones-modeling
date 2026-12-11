"""Runs one lab script unchanged and records what it draws into a GIF.

Every lab draws live through ``plt.pause(...)`` (directly or via
``pipeline.visualization.plotter.DronePlotter``). The recorder replaces
``plt.pause`` with a version that, after drawing, also stores a frame (at most
``capture_fps`` per second). When the script ends (``plt.show()``,
``plt.close('all')``, Ctrl+C or interpreter exit) the frames are thinned out to
the requested GIF length and saved.

Modes:
  * ``screen`` (default): MAVProxy map of SITL on the left half of the screen,
    the plot window on the right half, the whole work area is recorded;
  * ``plot``: only the matplotlib figure (works without a desktop, also with
    ``--headless``).

Normally started by the manager (``python -m pipeline.presentation_gifs``), but
can be used directly::

    python -m pipeline.presentation_gifs.recorder labs/02_fizyka_i_matematyka/04_physics_wind.py out.gif
"""

from __future__ import annotations

import argparse
import atexit
import functools
import runpy
import sys
import time
from pathlib import Path
from typing import Optional

import matplotlib
import numpy as np
from PIL import Image

from pipeline.presentation_gifs import screen

LAYOUT_RETRIES_S = (0.5, 2.0, 5.0)  # window managers may still move a window just after mapping it


class Recorder:
    def __init__(self, output: Path, mode: str = "screen", max_seconds: float = 20.0, gif_fps: int = 10,
                 capture_fps: Optional[float] = None, width: Optional[int] = None, headless: bool = False,
                 hold_last_s: float = 2.0) -> None:
        self.output = Path(output)
        self.mode = "plot" if headless else mode
        self.max_seconds = max_seconds
        self.gif_fps = gif_fps
        self.capture_period = 1.0 / (capture_fps or (5.0 if self.mode == "screen" else 10.0))
        self.width = width or (1280 if self.mode == "screen" else 960)
        self.headless = headless
        self.hold_last_s = hold_last_s
        self.frames: list[Image.Image] = []
        self.times: list[float] = []
        self._last_capture = -1e9
        self._saved = False
        self._originals: dict = {}
        self._area: Optional[screen.Box] = None
        self._layout_due: list[float] = []
        self._mapped_at: Optional[float] = None
        self._plt = None

    # ------------------------------------------------------------------ hooks
    def install(self) -> None:
        if self.headless:
            matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # after choosing the backend

        self._plt = plt
        self._originals = {"pause": plt.pause, "show": plt.show, "close": plt.close, "use": matplotlib.use}
        if self.headless:
            matplotlib.use = lambda *args, **kwargs: None  # labs call matplotlib.use('TkAgg')
        # plain functions (not bound methods): pyplot sets __signature__ on its functions when
        # the lab switches the backend with matplotlib.use(...)
        for name, method in (("pause", self._pause), ("show", self._show), ("close", self._close)):
            setattr(plt, name, functools.wraps(self._originals[name])(
                lambda *args, _method=method, **kwargs: _method(*args, **kwargs)))
        atexit.register(self.save)
        if self.mode == "screen":
            self._prepare_screen()

    def _prepare_screen(self) -> None:
        self._area = screen.work_area()
        if self._area is None:
            print("[recorder] brak wmctrl (sudo apt install wmctrl) albo nie Linux: nagrywam cały ekran, "
                  "ustaw okna mapy SITL i wykresu obok siebie ręcznie.")
            return
        map_title = screen.find_map_title()
        if map_title:
            screen.place(map_title, screen.halves(self._area)[0])
        else:
            print("[recorder] nie znalazłem okna mapy MAVProxy ('Map'); czy SITL działa z --map?")
        self._layout_due = list(LAYOUT_RETRIES_S)

    # ------------------------------------------------------------------ replaced pyplot functions
    def _pause(self, interval: float) -> None:
        plt = self._plt
        if self.headless:
            plt.gcf().canvas.draw()
            time.sleep(interval)
        else:
            self._originals["pause"](interval)
        self._place_plot_window()
        now = time.monotonic()
        if now - self._last_capture >= self.capture_period:
            self._last_capture = now
            self._capture(now)

    def _show(self, *args, **kwargs) -> None:
        if kwargs.get("block") is False:  # plt.pause() itself calls show(block=False)
            return self._originals["show"](*args, **kwargs)
        self.save()  # plt.show() at the end of a lab: save instead of blocking on the window
        return None

    def _close(self, *args, **kwargs):
        # matplotlib.use(...) in a lab also calls close('all') before anything is drawn: ignore that
        if (not args or args[0] == "all") and len(self.frames) >= 2:
            self.save()
        return self._originals["close"](*args, **kwargs)

    # ------------------------------------------------------------------ window layout
    def _place_plot_window(self) -> None:
        if not self._layout_due or self._area is None:
            return
        fig = self._plt.gcf()
        window = getattr(fig.canvas.manager, "window", None)
        if window is None or not hasattr(window, "wm_geometry") or not window.winfo_ismapped():
            return
        now = time.monotonic()
        if self._mapped_at is None:
            self._mapped_at = now
        if now - self._mapped_at < self._layout_due[0]:
            return
        self._layout_due.pop(0)
        x, y, w, h = screen.halves(self._area)[1]
        try:
            window.attributes("-zoomed", False)
        except Exception:  # noqa: BLE001 - not every Tk build has -zoomed
            pass
        window.wm_geometry(f"{w}x{h}+{x}+{y}")
        window.update()
        screen.place(window.wm_title(), (x, y, w, h))
        map_title = screen.find_map_title()
        if map_title:
            screen.place(map_title, screen.halves(self._area)[0])

    # ------------------------------------------------------------------ frames
    def _capture(self, when: float) -> None:
        image = None
        if self.mode == "screen":
            try:
                image = screen.grab(self._area)
            except Exception as error:  # noqa: BLE001 - e.g. no X display / Wayland without XWayland
                print(f"[recorder] zrzut ekranu nie działa ({error}); nagrywam tylko wykres.")
                self.mode = "plot"
                self.width = 960
        if image is None:
            fig = self._plt.gcf()
            try:
                fig.canvas.draw()
                image = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3].copy())
            except Exception as error:  # noqa: BLE001
                print(f"[recorder] nie udało się złapać klatki: {error}")
                return
        if image.width > self.width:
            image = image.resize((self.width, round(image.height * self.width / image.width)), Image.LANCZOS)
        if self.frames and image.size != self.frames[0].size:  # window resized / mode switched
            if self.mode == "plot" and self.frames[0].width != image.width:
                self.frames.clear()
                self.times.clear()
            else:
                image = image.resize(self.frames[0].size, Image.LANCZOS)
        self.frames.append(image)
        self.times.append(when)

    def save(self) -> None:
        if self._saved:
            return
        self._saved = True
        if len(self.frames) < 2:
            print("[recorder] za mało klatek (skrypt nie doszedł do rysowania?) - GIF nie powstał.")
            return
        flight = self.times[-1] - self.times[0]
        length = min(flight, self.max_seconds) if self.max_seconds > 0 else flight
        n = max(2, min(len(self.frames), round(length * self.gif_fps)))
        wanted = np.linspace(self.times[0], self.times[-1], n)
        indices = np.searchsorted(self.times, wanted).clip(0, len(self.frames) - 1)
        chosen = [self.frames[i] for i in indices]
        durations = [max(20, round(1000 * length / n))] * len(chosen)
        durations[-1] = round(1000 * self.hold_last_s)
        self.output.parent.mkdir(parents=True, exist_ok=True)
        chosen[0].save(self.output, save_all=True, append_images=chosen[1:], duration=durations, loop=0,
                       optimize=True)
        print(f"[recorder] zapisano {self.output}: {len(chosen)} klatek, lot {flight:.0f} s -> GIF {length:.0f} s")


def run_script(script: Path, recorder: Recorder) -> None:
    recorder.install()
    sys.argv = [str(script)]
    try:
        runpy.run_path(str(script), run_name="__main__")
    except KeyboardInterrupt:
        print("\n[recorder] przerwano (Ctrl+C) - zapisuję to, co już nagrane.")
    finally:
        recorder.save()


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Record a lab script's live plot (and SITL map) into a GIF.")
    parser.add_argument("script", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=("screen", "plot"), default="screen")
    parser.add_argument("--max-seconds", type=float, default=20.0, help="GIF length; longer flights are sped up")
    parser.add_argument("--gif-fps", type=int, default=10)
    parser.add_argument("--headless", action="store_true", help="no windows (Agg); implies --mode plot")
    args = parser.parse_args(argv)
    recorder = Recorder(args.output, mode=args.mode, max_seconds=args.max_seconds, gif_fps=args.gif_fps,
                        headless=args.headless)
    run_script(args.script.resolve(), recorder)


if __name__ == "__main__":
    main()
