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
import _thread
import atexit
import collections
import collections.abc
import functools
import importlib
import multiprocessing
import os
import re
import threading
import runpy
import sys
import time
from pathlib import Path
from typing import Optional

import matplotlib
import numpy as np
from PIL import Image

from pipeline.presentation_gifs import screen
from pipeline.presentation_gifs.showcase.palette import key_colours

CURRENT: Optional["Recorder"] = None  # the recorder of this process, if any


def set_capturing(enabled: bool) -> None:
    """Scripts that know when their action starts (the showcase scenarios) switch frames on/off.

    Screen frames come from a background thread, started here at the latest: a scenario whose
    window lives in another process (the arena) never calls ``plt.pause`` in this one.
    """
    if CURRENT is not None:
        CURRENT.capturing = enabled
        if enabled and CURRENT.mode == "screen":
            CURRENT._start_grabber()


LAYOUT_RETRIES_S = (0.5, 2.0, 5.0)  # window managers may still move a window just after mapping it
EXTERNAL_LAYOUT_S = (1.0, 2.0, 4.0, 6.0, 9.0)  # after the external window appears (it may place itself first)
PALETTE_SAMPLES = 8  # frames that build the one palette shared by the whole GIF
CONNECT_TIMEOUT_S = 180  # dronekit default is 30 s; a swarm of 8 SITL instances on a 2-CPU VM needs more


class OutputWatcher:
    """Tee for ``sys.stdout``: calls ``on_line(line)`` for every printed line (start/stop markers)."""

    def __init__(self, stream, on_line) -> None:
        self.stream = stream
        self.on_line = on_line
        self.buffer = ""

    def write(self, text: str) -> int:
        self.buffer += text
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            try:
                self.on_line(line)
            except Exception:  # noqa: BLE001 - never break the program's output
                pass
        return self.stream.write(text)

    def __getattr__(self, name):
        return getattr(self.stream, name)


class Recorder:
    def __init__(self, output: Path, mode: str = "screen", max_seconds: float = 20.0, gif_fps: int = 10,
                 capture_fps: Optional[float] = None, width: Optional[int] = None, headless: bool = False,
                 hold_last_s: float = 2.0, tail_after_rtl_s: float = 10.0,
                 max_flight_s: float = 300.0) -> None:
        self.output = Path(output)
        self.mode = "plot" if headless else mode
        self.max_seconds = max_seconds
        self.gif_fps = gif_fps
        self.capture_period = 1.0 / (capture_fps or (5.0 if self.mode == "screen" else 10.0))
        self.width = width or 960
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
        self.tail_after_rtl_s = tail_after_rtl_s
        self.max_flight_s = max_flight_s
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._rtl_at: Optional[float] = None
        self._vehicles: list = []
        self._airborne: set[int] = set()
        self._low_since: dict[int, float] = {}
        self._landed_at: Optional[float] = None
        self.capturing = True
        self.map_fraction = 0.5
        self.external_window: Optional[re.Pattern[str]] = None

    # ------------------------------------------------------------------ hooks
    def install(self) -> None:
        global CURRENT
        CURRENT = self
        # run as ``python -m ...recorder`` this module is ``__main__``; scenarios import it by name
        importlib.import_module("pipeline.presentation_gifs.recorder").CURRENT = self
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
        self._hook_dronekit()
        threading.Thread(target=self._watchdog, name="recorder-watchdog", daemon=True).start()
        if self.mode == "screen":
            self._prepare_screen()
            if self.external_window is not None and self._area is not None:
                threading.Thread(target=self._place_external_loop, name="recorder-layout", daemon=True).start()

    def _prepare_screen(self) -> None:
        self._area = screen.work_area()
        if self._area is None:
            print("[recorder] brak wmctrl (sudo apt install wmctrl) albo nie Linux: nagrywam cały ekran, "
                  "ustaw okna mapy SITL i wykresu obok siebie ręcznie.")
            return
        map_title = screen.find_map_title()
        if map_title:
            screen.place(map_title, screen.split(self._area, self.map_fraction)[0])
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
        if self.mode == "screen":
            self._start_grabber()  # screen frames come from a background thread
            return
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

    # ------------------------------------------------------------------ start / stop on printed lines
    def watch_output(self, start_on: Optional[str], stop_on: Optional[str], stop_tail_s: float = 3.0) -> None:
        """Records only between a line matching ``start_on`` and ``stop_on`` (+ ``stop_tail_s``).

        For programs that draw in another process (the arena's 3D window): frames come from
        screen grabs, the markers from what the program prints (e.g. "FIGHT!").
        """
        import re

        start = re.compile(start_on) if start_on else None
        stop = re.compile(stop_on) if stop_on else None
        if start:
            self.capturing = False
        recorder = self

        def on_line(line: str) -> None:
            if start and not recorder.capturing and not recorder._saved and start.search(line):
                recorder.capturing = True
                recorder._start_grabber()
            elif stop and recorder.capturing and stop.search(line):
                threading.Timer(stop_tail_s, recorder._finish_and_interrupt).start()

        sys.stdout = OutputWatcher(sys.stdout, on_line)

    def _finish_and_interrupt(self) -> None:
        self.save()
        print("[recorder] koniec nagrania - przerywam program.")
        _thread.interrupt_main()
        threading.Timer(20.0, _exit_with_children).start()

    # ------------------------------------------------------------------ window layout
    def place_external_window(self, pattern: str) -> None:
        """For programs that draw in another process (the arena): puts the window whose title
        matches ``pattern`` into the right box and the map into the left one.

        The window may place itself first (the arena's 3D window goes to the right half), so
        the placement is repeated a few times after the window appears (``EXTERNAL_LAYOUT_S``).
        """
        self.external_window = re.compile(pattern)  # the loop starts in install(), once the screen is known

    def _place_external_loop(self) -> None:
        left, right = screen.split(self._area, self.map_fraction)
        first_seen: Optional[float] = None
        due = list(EXTERNAL_LAYOUT_S)
        while due and not self._stop.wait(0.5):
            title = screen.find_title(self.external_window)
            if title is None:
                continue
            now = time.monotonic()
            first_seen = first_seen or now
            if now - first_seen < due[0]:
                continue
            due.pop(0)
            screen.place(title, right)
            map_title = screen.find_map_title()
            if map_title:
                screen.place(map_title, left)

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
        x, y, w, h = screen.split(self._area, self.map_fraction)[1]
        try:
            window.attributes("-zoomed", False)
        except Exception:  # noqa: BLE001 - not every Tk build has -zoomed
            pass
        window.wm_geometry(f"{w}x{h}+{x}+{y}")
        window.update()
        screen.place(window.wm_title(), (x, y, w, h))
        map_title = screen.find_map_title()
        if map_title:
            screen.place(map_title, screen.split(self._area, self.map_fraction)[0])

    # ------------------------------------------------------------------ end of the flight
    def _hook_dronekit(self) -> None:
        """Notices ``vehicle.mode = VehicleMode("RTL"/"LAND")`` in the lab.

        The landing is long and dull, so the GIF ends ``tail_after_rtl_s`` after
        the switch and the lab process exits (the SITL drone lands by itself).
        """
        if self.tail_after_rtl_s <= 0:
            return
        if not hasattr(collections, "MutableMapping"):  # the same patch the labs carry (dronekit, Py 3.10+)
            collections.MutableMapping = collections.abc.MutableMapping
        try:
            import dronekit
        except Exception:  # noqa: BLE001 - no dronekit: just record until the end
            return
        prop = dronekit.Vehicle.mode
        recorder = self

        def setter(vehicle, value):
            prop.fset(vehicle, value)
            if getattr(value, "name", value) in ("RTL", "LAND") and recorder._rtl_at is None:
                recorder._rtl_at = time.monotonic()
                print(f"[recorder] {getattr(value, 'name', value)}: kończę nagranie za {recorder.tail_after_rtl_s:.0f} s")

        dronekit.Vehicle.mode = property(prop.fget, setter, prop.fdel, prop.__doc__)

        # Missions end with NAV_RETURN_TO_LAUNCH inside AUTO, so some labs never see "RTL"
        # and wait forever. Remember every connected vehicle to notice landing + disarm.
        original_connect = dronekit.connect

        @functools.wraps(original_connect)
        def connect(*args, **kwargs):
            # 8 simulators on a small VM need more than dronekit's default 30 s for wait_ready
            kwargs.setdefault("timeout", CONNECT_TIMEOUT_S)
            vehicle = original_connect(*args, **kwargs)
            recorder._vehicles.append(vehicle)
            return vehicle

        dronekit.connect = connect

    def _landed(self) -> bool:
        """True once every vehicle that flew during the recording is down again (disarmed or ~0 m for 8 s)."""
        if not self._vehicles or not self.times:
            return False
        now = time.monotonic()
        flew, down = 0, 0
        for index, vehicle in enumerate(self._vehicles):
            try:
                armed = bool(vehicle.armed)
                alt = vehicle.location.global_relative_frame.alt or 0.0
            except Exception:  # noqa: BLE001 - closed vehicle
                continue
            if alt > 3.0:
                self._airborne.add(index)
            if index not in self._airborne:
                continue
            flew += 1
            if alt < 0.5:
                self._low_since.setdefault(index, now)
            else:
                self._low_since.pop(index, None)
            if not armed or now - self._low_since.get(index, now) > 8.0:
                down += 1
        return flew > 0 and down == flew

    def _watchdog(self) -> None:
        interrupted_at: Optional[float] = None
        while not self._stop.wait(0.5):
            now = time.monotonic()
            if self._rtl_at is not None and now - self._rtl_at >= self.tail_after_rtl_s:
                self._finish_and_exit()
            if self._landed():
                if self._landed_at is None:
                    self._landed_at = now
                    print("[recorder] dron wylądował - kończę nagranie")
                elif now - self._landed_at >= 2.0:
                    self._finish_and_exit()
            started = self.times[0] if self.times else None
            if started is not None and self.max_flight_s > 0 and now - started > self.max_flight_s:
                if interrupted_at is None:
                    # labs like 05_a fly until Ctrl+C: send it ourselves, the lab then does RTL
                    print(f"[recorder] lot trwa dłużej niż {self.max_flight_s:.0f} s - wysyłam Ctrl+C do labu")
                    interrupted_at = now
                    _thread.interrupt_main()
                elif now - interrupted_at > 20:
                    self._finish_and_exit()

    def _finish_and_exit(self) -> None:
        self._stop.set()
        self.save()
        print("[recorder] koniec nagrania - zamykam lab (dron w SITL wyląduje sam).")
        sys.stdout.flush()
        os._exit(0)

    # ------------------------------------------------------------------ frames
    def _start_grabber(self) -> None:
        if getattr(self, "_grabber", None) is None:
            self._grabber = threading.Thread(target=self._grab_loop, name="recorder-grab", daemon=True)
            self._grabber.start()

    def _grab_loop(self) -> None:
        while not self._stop.is_set() and self.mode == "screen":
            started = time.monotonic()
            self._capture(started)
            self._stop.wait(max(0.0, self.capture_period - (time.monotonic() - started)))

    def _capture(self, when: float) -> None:
        if self._saved or not self.capturing:
            return
        image = None
        if self.mode == "screen":
            try:
                image = screen.grab(self._area)
            except Exception as error:  # noqa: BLE001 - e.g. no X display / Wayland without XWayland
                print(f"[recorder] zrzut ekranu nie działa ({error}); nagrywam tylko wykres.")
                self.mode = "plot"
                self.width = 960
        if image is None:
            if threading.current_thread() is not threading.main_thread():
                return  # the plot buffer belongs to the GUI thread; _pause captures it from now on
            fig = self._plt.gcf()
            try:
                fig.canvas.draw()
                image = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3].copy())
            except Exception as error:  # noqa: BLE001
                print(f"[recorder] nie udało się złapać klatki: {error}")
                return
        if image.width > self.width:
            factor = image.width // self.width
            if factor >= 2:
                image = image.reduce(factor)  # fast integer downscale
            if image.width > self.width:
                image = image.resize((self.width, round(image.height * self.width / image.width)), Image.BILINEAR)
        if self.frames and image.size != self.frames[0].size:  # window resized / mode switched
            if self.mode == "plot" and self.frames[0].width != image.width:
                self.frames.clear()
                self.times.clear()
            else:
                image = image.resize(self.frames[0].size, Image.LANCZOS)
        with self._lock:
            self.frames.append(image)
            self.times.append(when)

    def save(self) -> None:
        with self._lock:
            if self._saved:
                return
            self._saved = True
            self._stop.set()
            self.frames, frames = [], self.frames
            self.times, times = [], self.times
        self._write(frames, times)

    def _write(self, frames: list, times: list) -> None:
        self.frames, self.times = frames, times
        if len(self.frames) < 2:
            print("[recorder] za mało klatek (skrypt nie doszedł do rysowania?) - GIF nie powstał.")
            return
        flight = self.times[-1] - self.times[0]
        length = min(flight, self.max_seconds) if self.max_seconds > 0 else flight
        n = max(2, min(len(self.frames), round(length * self.gif_fps)))
        wanted = np.linspace(self.times[0], self.times[-1], n)
        indices = np.searchsorted(self.times, wanted).clip(0, len(self.frames) - 1)
        chosen = _shared_palette([self.frames[i] for i in indices])
        durations = [max(20, round(1000 * length / n))] * len(chosen)
        durations[-1] = round(1000 * self.hold_last_s)
        self.output.parent.mkdir(parents=True, exist_ok=True)
        chosen[0].save(self.output, save_all=True, append_images=chosen[1:], duration=durations, loop=0,
                       optimize=True)
        print(f"[recorder] zapisano {self.output}: {len(chosen)} klatek, lot {flight:.0f} s -> GIF {length:.0f} s")


def _shared_palette(frames: list) -> list:
    """Quantizes every frame with one palette and no dithering.

    With a palette per frame (Pillow's default) and dithering, even the static parts of the
    screen (map, ground, labels) come out different in every frame, so nothing can be reused
    and a 30 s GIF weighs 50 MB. With one palette the unchanged pixels stay identical and
    Pillow stores only the changed rectangle of each frame (a few MB in total).
    """
    count = len(frames)
    picks = [frames[round(k * (count - 1) / (PALETTE_SAMPLES - 1))] for k in range(min(count, PALETTE_SAMPLES))]
    width, height = picks[0].width // 2, picks[0].height // 2
    sheet = Image.new("RGB", (width, height * len(picks)))
    for row, frame in enumerate(picks):
        sheet.paste(frame.resize((width, height), Image.BILINEAR), (0, row * height))
    # small accents (an orange target, a red balloon) cover too few pixels to win palette entries
    # on their own: the showcase colours get reserved entries, the frames choose the rest
    keys = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in key_colours()]
    free = 255 - len(keys)  # one index stays free for transparency
    chosen = sheet.quantize(colors=free, method=Image.Quantize.MEDIANCUT).getpalette()[:3 * free]
    palette = Image.new("P", (1, 1))
    palette.putpalette(chosen + [v for colour in keys for v in colour])
    return [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]


def _exit_with_children() -> None:
    """Hard exit that does not leave orphans behind (the arena's window runs in a child process)."""
    for child in multiprocessing.active_children():
        child.terminate()
    os._exit(0)


def run_script(script: Path, recorder: Recorder) -> None:
    recorder.install()
    sys.argv = [str(script)]
    try:
        runpy.run_path(str(script), run_name="__main__")
    except KeyboardInterrupt:
        print("\n[recorder] przerwano (Ctrl+C) - zapisuję to, co już nagrane.")
    finally:
        recorder.save()


def run_module(module: str, recorder: Recorder, module_args: Optional[list[str]] = None) -> None:
    recorder.install()
    sys.argv = [module] + list(module_args or [])
    try:
        runpy.run_module(module, run_name="__main__", alter_sys=True)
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
    parser.add_argument("--tail-after-rtl", type=float, default=10.0,
                        help="end the recording N s after the lab switches to RTL/LAND (0 = wait for the lab)")
    parser.add_argument("--max-flight", type=float, default=300.0,
                        help="after N s of recording send Ctrl+C to the lab (labs that fly until stopped)")
    parser.add_argument("--capture-fps", type=float, default=None, help="screen/plot frames per second")
    parser.add_argument("--map-fraction", type=float, default=0.5, help="share of the screen width for the map")
    parser.add_argument("--module", action="store_true", help="SCRIPT is a module name (python -m)")
    parser.add_argument("--width", type=int, default=None, help="GIF width in pixels (default 960)")
    parser.add_argument("--start-on", default=None, help="record from a printed line matching this regex")
    parser.add_argument("--stop-on", default=None, help="stop a few seconds after a line matching this regex")
    parser.add_argument("--stop-tail", type=float, default=3.0, help="seconds recorded after --stop-on")
    parser.add_argument("--place-window", default=None,
                        help="regex of a window drawn by another process (e.g. the arena) to put next to the map")
    argv = list(sys.argv[1:] if argv is None else argv)
    module_args: list[str] = []
    if "--" in argv:  # everything after "--" goes to the recorded module (e.g. the arena's options)
        cut = argv.index("--")
        argv, module_args = argv[:cut], argv[cut + 1:]
    args = parser.parse_args(argv)
    recorder = Recorder(args.output, mode=args.mode, max_seconds=args.max_seconds, gif_fps=args.gif_fps,
                        capture_fps=args.capture_fps, width=args.width, headless=args.headless,
                        tail_after_rtl_s=args.tail_after_rtl,
                        max_flight_s=args.max_flight)
    recorder.map_fraction = args.map_fraction
    if args.start_on or args.stop_on:
        recorder.watch_output(args.start_on, args.stop_on, args.stop_tail)
    if args.place_window:
        recorder.place_external_window(args.place_window)
    if args.module:
        run_module(str(args.script), recorder, module_args)
        return
    run_script(args.script.resolve(), recorder)


if __name__ == "__main__":
    main()
