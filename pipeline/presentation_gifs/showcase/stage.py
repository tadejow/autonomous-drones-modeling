"""The 3D view of the showcase scenarios: one consistent, quiet style for every mission.

Axes follow the MAVProxy map next to it: ``x`` = east, ``y`` = north, ``z`` = height, so a
view from above has north at the top, like the map. Everything that moves is a persistent
artist updated in place (no ``cla()`` per frame), which keeps the window smooth at ~12 fps.

Building blocks used by the scenarios:

* :class:`Stage` - figure with a header (title, subtitle), the 3D scene and a HUD strip;
* :class:`Trail` - flight path fading out towards its tail, with its shadow on the ground;
* :class:`Quad` - a small quadcopter drawn from its real attitude (roll, pitch, yaw);
* :meth:`Stage.flash` - a short message that fades out (e.g. "target found").
"""

from __future__ import annotations

import math
import os
import textwrap
import time
from collections import deque
from typing import Optional, Sequence

import matplotlib

if os.environ.get("SHOWCASE_HEADLESS") == "1":
    matplotlib.use("Agg")
else:
    try:
        matplotlib.use("TkAgg")
    except Exception:  # noqa: BLE001 - no Tk: keep the default backend
        pass
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import to_rgba  # noqa: E402
from mpl_toolkits.mplot3d import Axes3D  # noqa: E402,F401 - registers the 3d projection
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection  # noqa: E402

# --------------------------------------------------------------------------- palette
from pipeline.presentation_gifs.showcase.palette import (  # noqa: E402,F401 - re-exported for scenarios
    ACCENT, DRONE_COLOURS, GREEN, GRID, GROUND, INK, MUTED, ORANGE, RED, RULE, SAND, SKY, drone_colours, rgb,
)

FPS = 12.0
FIG_WIDTH_IN = 10.4  # all font sizes are chosen for this width
MONO = "DejaVu Sans Mono"


def sim_speedup() -> float:
    try:
        return float(os.environ.get("SHOWCASE_SPEEDUP", "1") or 1.0)
    except ValueError:
        return 1.0


def _recorder():
    try:
        from pipeline.presentation_gifs import recorder
    except Exception:  # noqa: BLE001
        return None
    return recorder


# --------------------------------------------------------------------------- geometry helpers
def rotation(roll: float, pitch: float, yaw: float) -> np.ndarray:
    """Body (forward, right, down) -> NED rotation matrix (ZYX Euler angles)."""
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    return np.array([
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ])


def ned_to_plot(points: np.ndarray) -> np.ndarray:
    """(north, east, down) rows -> (east, north, up) rows."""
    return np.column_stack([points[:, 1], points[:, 0], -points[:, 2]])


def circle_points(radius: float, n: int = 16) -> np.ndarray:
    t = np.linspace(0, 2 * np.pi, n + 1)
    return np.column_stack([radius * np.cos(t), radius * np.sin(t), np.zeros_like(t)])


# --------------------------------------------------------------------------- the figure
class Stage:
    def __init__(self, title: str, subtitle: str, extent: Sequence[float], view: tuple[float, float] = (30, -62),
                 sway_deg: float = 0.0, z_exaggeration: float = 1.0, grid: float = 20.0,
                 scale_bar: Optional[float] = None, zoom: float = 1.0, ruler: Optional[float] = None,
                 ruler_at: Optional[Sequence[float]] = None) -> None:
        """``extent`` = (east_min, east_max, north_min, north_max, height_max) in metres.

        Instead of axes with ticks the scene has a map-like ground: a light plane with a grid every
        ``grid`` metres, a scale bar and a north arrow. ``ruler`` (step in metres) adds a vertical
        height ruler at the north-west corner for scenes where height matters.
        """
        plt.rcParams.update({"toolbar": "None", "font.family": "DejaVu Sans", "axes.edgecolor": RULE})
        self.fig = plt.figure(figsize=(FIG_WIDTH_IN, 10.0), dpi=100, facecolor="white")
        # the recorder resizes the window to its half of the screen: keep the figure FIG_WIDTH_IN
        # "inches" wide whatever the window size and screen DPI, so text keeps its proportions
        self.fig.canvas.mpl_connect("resize_event", self._keep_proportions)
        manager = getattr(self.fig.canvas, "manager", None)
        if manager is not None:
            manager.set_window_title(title)
        self.title = title
        self.fig.text(0.045, 0.955, title, fontsize=19, color=INK, weight="bold", va="center")
        self.fig.text(0.045, 0.918, subtitle, fontsize=12.5, color=MUTED, va="center")
        self.fig.add_artist(plt.Line2D([0.045, 0.955], [0.893, 0.893], color=RULE, lw=1.2))

        self.ax = self.fig.add_axes([-0.02, 0.13, 1.04, 0.72], projection="3d")
        # fixed drawing order instead of matplotlib's per-artist depth sorting: ground objects,
        # then paths, then drones and labels (the camera always looks from above)
        self.ax.computed_zorder = False
        self.extent = extent
        self._style_axes(extent, z_exaggeration, zoom)
        self._draw_ground(grid, scale_bar, ruler, ruler_at)
        self.elev, self.azim = view
        self.ax.view_init(elev=self.elev, azim=self.azim)
        self.sway = sway_deg  # amplitude [deg] of a slow camera sway around the base azimuth
        self.base_azim = self.azim
        self._pulses: list = []
        self._callbacks: list = []
        self.trails: list = []  # every Trail registers here; action() clears the take-off part

        self.fig.add_artist(plt.Line2D([0.045, 0.955], [0.118, 0.118], color=RULE, lw=1.2))
        self._hud: dict[str, tuple] = {}
        self._hud_order: list[str] = []
        self._hud_width: dict[str, float] = {}
        self._hud_span = 0.91
        self._flash = None
        self._flash_until = 0.0
        self._last_frame = time.monotonic()
        self._started = time.monotonic()
        self._clock_start: Optional[float] = None
        self.speedup = sim_speedup()
        self._legend_items: list = []
        rec = _recorder()
        if rec:
            rec.set_capturing(False)  # nothing is recorded until the action starts
        plt.ion()
        plt.show(block=False)
        self.hold(1.5)

    def _keep_proportions(self, _event=None) -> None:
        w, h = self.fig.canvas.get_width_height(physical=True)
        if w < 50 or h < 50:
            return
        dpi = w / FIG_WIDTH_IN
        if abs(self.fig.dpi - dpi) > 0.5:
            ratio = getattr(self.fig.canvas, "device_pixel_ratio", 1.0) or 1.0
            self.fig._original_dpi = dpi / ratio  # what matplotlib rescales on a DPI change
            self.fig.set_dpi(dpi)
            self.fig.set_size_inches(w / dpi, h / dpi, forward=False)

    def _style_axes(self, extent: Sequence[float], z_exaggeration: float, zoom: float) -> None:
        ax = self.ax
        e0, e1, n0, n1, z1 = extent
        ax.set_xlim(e0, e1)
        ax.set_ylim(n0, n1)
        ax.set_zlim(0, z1)
        ax.set_box_aspect((e1 - e0, n1 - n0, z1 * z_exaggeration), zoom=zoom)
        ax.set_facecolor("white")
        ax.set_axis_off()

    def _draw_ground(self, grid: float, scale_bar: Optional[float], ruler: Optional[float],
                     ruler_at: Optional[Sequence[float]]) -> None:
        """Ground plane, grid, scale bar, north arrow (and the optional height ruler)."""
        e0, e1, n0, n1, z1 = self.extent
        ground = Poly3DCollection([[(e0, n0, 0), (e1, n0, 0), (e1, n1, 0), (e0, n1, 0)]],
                                  facecolors=[to_rgba(GROUND)], edgecolors=[to_rgba(RULE)], linewidths=1.0,
                                  zorder=0)
        self.ax.add_collection3d(ground, autolim=False)
        if grid:
            segments = [[(x, n0, 0.01), (x, n1, 0.01)] for x in np.arange(math.ceil(e0 / grid) * grid, e1, grid)]
            segments += [[(e0, y, 0.01), (e1, y, 0.01)] for y in np.arange(math.ceil(n0 / grid) * grid, n1, grid)]
            self.ax.add_collection3d(Line3DCollection(segments, colors=[to_rgba(GRID)], linewidths=0.7, zorder=0.5),
                                     autolim=False)
        span = max(e1 - e0, n1 - n0)
        if scale_bar is None:  # a round length of about a fifth of the scene
            scale_bar = min((10, 20, 25, 50, 100, 200, 250, 500), key=lambda v: abs(v - span / 5))
        margin = 0.04 * span
        y = n0 + margin
        x0, x1 = e1 - margin - scale_bar, e1 - margin
        tick = 0.012 * span
        bar = [[(x0, y, 0.02), (x1, y, 0.02)], [(x0, y - tick, 0.02), (x0, y + tick, 0.02)],
               [(x1, y - tick, 0.02), (x1, y + tick, 0.02)]]
        self.ax.add_collection3d(Line3DCollection(bar, colors=[to_rgba(MUTED)], linewidths=1.3, zorder=0.6),
                                 autolim=False)
        self.ax.text((x0 + x1) / 2, y + 1.6 * tick, 0.02, f"{scale_bar:.0f} m", color=MUTED, fontsize=9.5,
                     ha="center", va="bottom", zorder=0.6)
        # north arrow: a small arrowhead on the ground with an "N"
        ax_, ay = e0 + margin, n1 - 2.2 * margin
        size = 0.03 * span
        head = [[(ax_, ay + size, 0.02), (ax_ - 0.45 * size, ay - 0.6 * size, 0.02), (ax_, ay - 0.25 * size, 0.02),
                 (ax_ + 0.45 * size, ay - 0.6 * size, 0.02)]]
        self.ax.add_collection3d(Poly3DCollection(head, facecolors=[to_rgba(MUTED)], edgecolors="none", zorder=0.6),
                                 autolim=False)
        self.ax.text(ax_, ay + 1.25 * size, 0.02, "N", color=MUTED, fontsize=10, ha="center", va="bottom",
                     weight="bold", zorder=0.6)
        if ruler:
            self.height_ruler(ruler_at or (n1, e1), z1, ruler)

    def height_ruler(self, at_ne: Sequence[float], top: float, step: float) -> None:
        """A thin vertical pole with a tick and a label every ``step`` metres."""
        n, e = at_ne
        self.ax.plot([e, e], [n, n], [0, top], color=MUTED, lw=1.0, alpha=0.7, zorder=0.7)
        length = 0.012 * max(self.extent[1] - self.extent[0], self.extent[3] - self.extent[2])
        for h in np.arange(step, top + 0.01, step):
            self.ax.plot([e, e + length], [n, n], [h, h], color=MUTED, lw=1.0, alpha=0.7, zorder=0.7)
            self.ax.text(e + 1.6 * length, n, h, f"{h:.0f} m", color=MUTED, fontsize=8.5, va="center", zorder=0.7)

    # ----------------------------------------------------------------- scene helpers
    def ground_polygon(self, points_ne: Sequence[Sequence[float]], face, edge=None, alpha: float = 1.0,
                       width: float = 1.5, height: float = 0.05, zorder: float = 1) -> Poly3DCollection:
        verts = [[(p[1], p[0], height) for p in points_ne]]
        poly = Poly3DCollection(verts, facecolors=[to_rgba(face, alpha)],
                                edgecolors=[edge] if edge else "none", linewidths=width, zorder=zorder)
        self.ax.add_collection3d(poly, autolim=False)
        return poly

    def line(self, points: Sequence[Sequence[float]], colour, width: float = 1.5, style: str = "-",
             alpha: float = 1.0, label: Optional[str] = None, zorder: float = 4):
        """Polyline through (north, east, up) points."""
        p = np.asarray(points, dtype=float).reshape(-1, 3)
        (artist,) = self.ax.plot(p[:, 1], p[:, 0], p[:, 2], color=colour, lw=width, ls=style, alpha=alpha,
                                 solid_capstyle="round", zorder=zorder)
        if label:
            self.legend_entry(label, colour, style)
        return artist

    def points(self, points: Sequence[Sequence[float]], colour, size: float = 60, edge: str = "white",
               marker: str = "o", label: Optional[str] = None, zorder: float = 8):
        p = np.asarray(points, dtype=float).reshape(-1, 3)
        filled = marker not in ("x", "+", "1", "2", "3", "4", "|", "_")
        artist = self.ax.scatter(p[:, 1], p[:, 0], p[:, 2], s=size, c=[to_rgba(colour)] * len(p), marker=marker,
                                 edgecolors=edge if filled else None, linewidths=1.2 if filled else 2.0,
                                 depthshade=False, zorder=zorder)
        if label:
            self.legend_entry(label, colour, "o")
        return artist

    def label(self, point: Sequence[float], text: str, colour=INK, size: float = 11, weight: str = "normal",
              ha: str = "left", offset: float = 0.0):
        return self.ax.text(point[1] + offset, point[0], point[2], text, color=colour, fontsize=size,
                            weight=weight, ha=ha, va="bottom", zorder=9)

    def box(self, centre_ne: Sequence[float], size_ne: Sequence[float], height: float, face=SAND, edge=INK,
            alpha: float = 0.85, zorder: float = 6) -> Poly3DCollection:
        """A building: a shaded box with light walls and a darker roof."""
        n, e = centre_ne
        dn, de = size_ne[0] / 2, size_ne[1] / 2
        c = [(e - de, n - dn), (e + de, n - dn), (e + de, n + dn), (e - de, n + dn)]
        walls = []
        shades = []
        base = np.array(to_rgba(face))
        for i in range(4):
            (x0, y0), (x1, y1) = c[i], c[(i + 1) % 4]
            walls.append([(x0, y0, 0), (x1, y1, 0), (x1, y1, height), (x0, y0, height)])
            shades.append(np.clip(base[:3] * (0.78 + 0.08 * i), 0, 1).tolist() + [alpha])
        walls.append([(x, y, height) for x, y in c])
        shades.append(np.clip(base[:3] * 0.62, 0, 1).tolist() + [alpha])
        poly = Poly3DCollection(walls, facecolors=shades, edgecolors=edge, linewidths=0.8, zorder=zorder)
        self.ax.add_collection3d(poly, autolim=False)
        return poly

    def legend_entry(self, text: str, colour, style: str = "-") -> None:
        self._legend_items.append((text, colour, style))
        self._draw_legend()

    def _draw_legend(self) -> None:
        handles = []
        for text, colour, style in self._legend_items:
            if style == "o":
                handles.append(plt.Line2D([], [], color=colour, marker="o", ls="none", markersize=8, label=text,
                                          markeredgecolor="white"))
            else:
                handles.append(plt.Line2D([], [], color=colour, ls=style, lw=2.2, label=text))
        legend = self.fig.legends[0] if self.fig.legends else None
        if legend is not None:
            legend.remove()
        self.fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.035, 0.888), frameon=False,
                        fontsize=10.5, labelcolor=INK, handlelength=1.6, ncol=len(handles), columnspacing=1.3)

    def pulse(self, point: Sequence[float], colour, radius: float = 12.0, seconds: float = 1.6,
              rings: int = 2) -> None:
        """Rings spreading from ``point`` (north, east, up) and fading out: a quiet "here!" effect."""
        for k in range(rings):
            (ring,) = self.ax.plot([], [], [], color=colour, lw=2.0, zorder=8)
            self._pulses.append((ring, tuple(point), radius, seconds, time.monotonic() + 0.35 * k))

    def on_tick(self, callback) -> None:
        """Calls ``callback()`` on every frame until it returns False (small animations)."""
        self._callbacks.append(callback)

    def _update_pulses(self, now: float) -> None:
        alive = []
        for ring, (n, e, up), radius, seconds, start in self._pulses:
            t = (now - start) / seconds
            if t < 0:
                alive.append((ring, (n, e, up), radius, seconds, start))
                continue
            if t >= 1.0:
                ring.remove()
                continue
            r = radius * (0.15 + 0.85 * (1 - (1 - t) ** 2))
            c = circle_points(r, 40)
            ring.set_data_3d(e + c[:, 0], n + c[:, 1], np.full(len(c), up))
            ring.set_alpha(0.85 * (1 - t))
            alive.append((ring, (n, e, up), radius, seconds, start))
        self._pulses = alive

    def arrow(self, start: Sequence[float], end: Sequence[float], colour, width: float = 2.0, head: float = 0.25,
              alpha: float = 1.0, zorder: float = 6, artist=None):
        """Arrow from ``start`` to ``end`` (north, east, up); pass ``artist`` back to move it."""
        a = np.array([start[1], start[0], start[2]], dtype=float)
        b = np.array([end[1], end[0], end[2]], dtype=float)
        d = b - a
        length = float(np.linalg.norm(d))
        if length < 1e-6:
            segs = []
        else:
            u = d / length
            side = np.cross(u, [0, 0, 1.0])
            if np.linalg.norm(side) < 1e-6:
                side = np.array([1.0, 0, 0])
            side /= np.linalg.norm(side)
            h = head * length
            segs = [[a, b], [b, b - h * u + 0.55 * h * side], [b, b - h * u - 0.55 * h * side]]
        if artist is None:
            artist = Line3DCollection(segs, colors=[to_rgba(colour, alpha)], linewidths=width, capstyle="round",
                                      zorder=zorder)
            self.ax.add_collection3d(artist, autolim=False)
        else:
            artist.set_segments(segs)
        return artist

    # ----------------------------------------------------------------- HUD and messages
    def hud_span(self, width: float) -> None:
        """Share of the figure width used by the HUD columns (the rest e.g. for a Sparkline)."""
        self._hud_span = width
        for key in self._hud_width:
            self._hud_width[key] = 0.0  # forces a new layout

    def hud(self, values: dict[str, str]) -> None:
        """Bottom strip: small grey labels above large values (keys keep their first order).

        Columns get widths proportional to their longest text so far, so long values do not overlap.
        """
        relayout = False
        for key, value in values.items():
            if key not in self._hud:
                self._hud_order.append(key)
                label_artist = self.fig.text(0, 0.086, key.upper(), fontsize=9, color=MUTED, va="center")
                value_artist = self.fig.text(0, 0.048, "", fontsize=14, color=INK, family=MONO, va="center")
                self._hud[key] = (label_artist, value_artist)
                self._hud_width[key] = 0.0
            need = max(len(key) * 0.62, len(value)) + 2.5  # labels are small capitals, values monospace
            if need > self._hud_width[key]:
                self._hud_width[key] = need
                relayout = True
            self._hud[key][1].set_text(value)
        if relayout:
            total = sum(self._hud_width.values())
            x = 0.045
            for key in self._hud_order:
                label_artist, value_artist = self._hud[key]
                label_artist.set_x(x)
                value_artist.set_x(x)
                x += self._hud_span * self._hud_width[key] / total

    def flash(self, text: str, colour=ACCENT, seconds: float = 3.0) -> None:
        if self._flash is not None:
            self._flash.remove()
        text = "\n".join(textwrap.wrap(text, 54))
        self._flash = self.fig.text(0.5, 0.80, text, ha="center", va="center", fontsize=15, color="white",
                                    linespacing=1.35,
                                    weight="bold",
                                    bbox=dict(boxstyle="round,pad=0.55,rounding_size=0.4", fc=colour, ec="none"))
        self._flash_until = time.monotonic() + seconds

    def _update_flash(self, now: float) -> None:
        if self._flash is None:
            return
        left = self._flash_until - now
        if left <= 0:
            self._flash.remove()
            self._flash = None
        elif left < 0.8:
            alpha = max(0.0, left / 0.8)
            self._flash.set_alpha(alpha)
            self._flash.get_bbox_patch().set_alpha(alpha)

    # ----------------------------------------------------------------- time
    def action(self) -> None:
        """The interesting part starts: from now on frames go into the GIF and the clock runs."""
        self._clock_start = time.monotonic()
        for trail in self.trails:
            trail.clear()
        rec = _recorder()
        if rec:
            rec.set_capturing(True)

    def mission_time(self) -> float:
        if self._clock_start is None:
            return 0.0
        return (time.monotonic() - self._clock_start) * self.speedup

    def clock(self) -> str:
        t = self.mission_time()
        return f"{int(t // 60):d}:{int(t % 60):02d}"

    def tick(self) -> None:
        """Draws one frame and keeps ~FPS frames per second."""
        now = time.monotonic()
        if self.sway:
            phase = 2 * math.pi * (now - self._started) / 90.0
            self.azim = self.base_azim + self.sway * math.sin(phase)
            self.ax.view_init(elev=self.elev, azim=self.azim)
        self._update_flash(now)
        self._update_pulses(now)
        self._callbacks = [f for f in self._callbacks if f()]
        self.unclip()
        self.fig.canvas.draw_idle()
        plt.pause(max(0.005, 1.0 / FPS - (time.monotonic() - now)))
        self._last_frame = now

    def unclip(self) -> None:
        """3D axes are always square and clip to that square; the scenes are wider, so no clipping."""
        children = self.ax.get_children()
        if len(children) != getattr(self, "_unclipped", 0):
            for artist in children:
                artist.set_clip_on(False)
            self._unclipped = len(children)

    def hold(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.tick()

    def finish(self, hold_s: float = 2.5) -> None:
        """Last frames (the GIF ends here), then the window closes and the recording is saved."""
        self.hold(hold_s)
        plt.close("all")


# --------------------------------------------------------------------------- moving things
class Trail:
    """Flight path that fades towards its tail, with a thin shadow on the ground."""

    def __init__(self, stage: Stage, colour, length: int = 900, width: float = 2.4, shadow: bool = True,
                 label: Optional[str] = None) -> None:
        self.stage = stage
        self.colour = colour
        self.points: deque = deque(maxlen=length)
        self.rgba = np.array(to_rgba(colour))
        self.width = width
        # a wide, faint halo under the line: the path reads as a soft ribbon, not a hairline
        self.halo = Line3DCollection([], linewidths=width * 3.0, capstyle="butt", zorder=4.9)
        self.lines = Line3DCollection([], linewidths=width, capstyle="butt", joinstyle="round", zorder=5)
        stage.ax.add_collection3d(self.halo, autolim=False)
        stage.ax.add_collection3d(self.lines, autolim=False)
        self.shadow = None
        if shadow:
            (self.shadow,) = stage.ax.plot([], [], [], color="#9aa0a6", lw=1.0, alpha=0.45, zorder=2.5)
        if label:
            stage.legend_entry(label, colour)
        stage.trails.append(self)

    def clear(self) -> None:
        """Forgets the path so far (keeps the last point, so the new path starts at the drone)."""
        last = self.points[-1] if self.points else None
        self.points.clear()
        if last is not None:
            self.points.append(last)
        self.lines.set_segments([])
        self.halo.set_segments([])
        if self.shadow is not None:
            self.shadow.set_data_3d([], [], [])

    def recolour(self, colour) -> None:
        self.colour = colour
        self.rgba = np.array(to_rgba(colour))
        self.redraw()

    def add(self, point: Optional[Sequence[float]]) -> None:
        if point is None:
            return
        if self.points and math.dist(self.points[-1], point) < 0.05:
            return
        self.points.append(tuple(point))
        self.redraw()

    def redraw(self) -> None:
        if len(self.points) < 2:
            return
        p = np.asarray(self.points)
        xyz = np.column_stack([p[:, 1], p[:, 0], p[:, 2]])
        segments = np.stack([xyz[:-1], xyz[1:]], axis=1)
        n = len(segments)
        alpha = np.linspace(0.12, 1.0, n) ** 1.6
        colours = np.tile(self.rgba, (n, 1))
        colours[:, 3] = alpha
        self.lines.set_segments(segments)
        self.lines.set_color(colours)
        halo = colours.copy()
        halo[:, 3] = alpha * 0.13
        self.halo.set_segments(segments)
        self.halo.set_color(halo)
        if self.shadow is not None:
            self.shadow.set_data_3d(xyz[:, 0], xyz[:, 1], np.zeros(len(xyz)) + 0.05)


class Quad:
    """A small quadcopter (X frame) drawn from position and attitude, with a drop line to the ground."""

    def __init__(self, stage: Stage, colour, arm: Optional[float] = None, nose_colour=ORANGE,
                 drop_line: bool = True) -> None:
        """``nose_colour="tint"``: front rotors in a lighter shade of ``colour`` (swarms)."""
        if isinstance(nose_colour, str) and nose_colour == "tint":
            nose_colour = tint(colour)
        self.stage = stage
        if arm is None:  # visible at any scene size: ~3 % of the larger ground extent
            e0, e1, n0, n1, _ = stage.extent
            arm = 0.03 * max(e1 - e0, n1 - n0)
        self.arm = arm
        self.colour = colour
        self.frame = Line3DCollection([], linewidths=2.6, capstyle="round", zorder=7)
        stage.ax.add_collection3d(self.frame, autolim=False)
        self.drop = None
        self.foot = None
        if drop_line:
            (self.drop,) = stage.ax.plot([], [], [], color="#8a9099", lw=0.9, ls=(0, (2, 2)), alpha=0.8, zorder=3)
            (self.foot,) = stage.ax.plot([], [], [], marker="o", ms=3.5, color="#8a9099", alpha=0.8, ls="none",
                                         zorder=3)
        self.nose_colour = nose_colour
        r = arm * 0.42
        d = arm / math.sqrt(2.0)
        centres = [(d, d), (-d, -d), (d, -d), (-d, d)]
        segs, cols = [], []
        body_rgba = to_rgba(colour)
        segs += [[(d, d, 0), (-d, -d, 0)], [(d, -d, 0), (-d, d, 0)]]
        cols += [body_rgba, body_rgba]
        ring = circle_points(r, 14)
        for cx, cy in centres:
            pts = ring + np.array([cx, cy, 0])
            for a, b in zip(pts[:-1], pts[1:]):
                segs.append([tuple(a), tuple(b)])
                cols.append(to_rgba(nose_colour) if cx > 0 else body_rgba)
        self._body = [np.array(s, dtype=float) for s in segs]
        self._colours = cols

    def recolour(self, colour, nose_colour="tint") -> None:
        """New body colour; ``nose_colour="tint"`` gives the front rotors a lighter shade of it."""
        old_nose = to_rgba(self.nose_colour)
        nose = tint(colour) if isinstance(nose_colour, str) and nose_colour == "tint" else nose_colour
        self._colours = [to_rgba(nose) if c == old_nose else to_rgba(colour) for c in self._colours]
        self.nose_colour = nose
        self.colour = colour

    def update(self, position: Optional[Sequence[float]], attitude: Sequence[float]) -> None:
        if position is None:
            return
        n, e, up = position
        rot = rotation(*attitude)
        segments = []
        for seg in self._body:
            ned = (rot @ seg.T).T + np.array([n, e, -up])
            segments.append(ned_to_plot(ned))
        self.frame.set_segments(segments)
        self.frame.set_color(self._colours)
        if self.drop is not None:
            self.drop.set_data_3d([e, e], [n, n], [up, 0.05])
            self.foot.set_data_3d([e], [n], [0.05])


def tint(colour, amount: float = 0.55) -> tuple:
    """``colour`` mixed with white (0 = unchanged, 1 = white)."""
    r, g, b, _ = to_rgba(colour)
    return (r + amount * (1 - r), g + amount * (1 - g), b + amount * (1 - b), 1.0)


def every(seconds: float):
    """Small helper: ``ready = every(1.0); if ready(): ...`` is true at most once per period."""
    state = {"last": -1e9}

    def ready() -> bool:
        now = time.monotonic()
        if now - state["last"] >= seconds:
            state["last"] = now
            return True
        return False

    return ready


class WindField:
    """Air flowing through the scene: short streaks that drift with the wind (and fade when calm)."""

    def __init__(self, stage: Stage, count: int = 90, box: Optional[Sequence[float]] = None,
                 colour=SKY, visual_speed: float = 0.45, seed: int = 3) -> None:
        self.stage = stage
        e0, e1, n0, n1, z1 = box or stage.extent
        self.low = np.array([n0, e0, 2.0])
        self.high = np.array([n1, e1, z1])
        self.rng = np.random.default_rng(seed)
        self.p = self.low + self.rng.random((count, 3)) * (self.high - self.low)
        self.rgba = np.array(to_rgba(colour))
        self.visual_speed = visual_speed
        self.wind = np.zeros(3)  # (north, east, up) m/s, where the air moves to
        self.lines = Line3DCollection([], linewidths=1.6, capstyle="round", zorder=3.5)
        stage.ax.add_collection3d(self.lines, autolim=False)
        self._last = time.monotonic()

    def set_wind(self, speed: float, from_deg: float) -> None:
        """ArduPilot's convention: ``from_deg`` is where the wind blows from (270 = from the west)."""
        a = math.radians(from_deg)
        self.wind = np.array([-speed * math.cos(a), -speed * math.sin(a), 0.0])

    def update(self) -> None:
        now = time.monotonic()
        dt = min(0.3, now - self._last) * self.stage.speedup
        self._last = now
        speed = float(np.linalg.norm(self.wind))
        self.p += self.wind * dt * self.visual_speed
        span = self.high - self.low
        outside = np.any((self.p < self.low) | (self.p > self.high), axis=1)
        if outside.any():  # wrap around: re-enter on the upwind side
            self.p[outside] = self.low + ((self.p[outside] - self.low) % span)
        if speed < 0.2:
            self.lines.set_segments([])
            return
        tail = self.p - self.wind / speed * (0.35 * speed + 0.6)
        segs = np.stack([np.column_stack([tail[:, 1], tail[:, 0], tail[:, 2]]),
                         np.column_stack([self.p[:, 1], self.p[:, 0], self.p[:, 2]])], axis=1)
        # fade in/out near the walls of the box, so the wrap-around is invisible
        edge = np.minimum((self.p - self.low) / span, (self.high - self.p) / span)[:, :2].min(axis=1)
        alpha = np.clip(edge / 0.12, 0, 1) * min(1.0, speed / 4.0) * 0.75
        colours = np.tile(self.rgba, (len(segs), 1))
        colours[:, 3] = alpha
        self.lines.set_segments(segs)
        self.lines.set_color(colours)


def clip_convex(polygon: Sequence[Sequence[float]], window: Sequence[Sequence[float]]) -> list:
    """Sutherland-Hodgman: the part of ``polygon`` inside the convex ``window`` (any orientation)."""
    def area(poly):
        return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, list(poly[1:]) + [poly[0]]))

    sign = 1.0 if area(window) > 0 else -1.0
    result = [tuple(p) for p in polygon]
    for a, b in zip(window, list(window[1:]) + [window[0]]):
        if not result:
            break
        def inside(p):
            return sign * ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) >= 0

        def cross(p, q):
            dx, dy = q[0] - p[0], q[1] - p[1]
            ex, ey = b[0] - a[0], b[1] - a[1]
            den = dx * ey - dy * ex
            t = ((a[0] - p[0]) * ey - (a[1] - p[1]) * ex) / den if den else 0.0
            return (p[0] + t * dx, p[1] + t * dy)

        source, result = result, []
        for i, q in enumerate(source):
            p = source[i - 1]
            if inside(q):
                if not inside(p):
                    result.append(cross(p, q))
                result.append(q)
            elif inside(p):
                result.append(cross(p, q))
    return result


class Swath:
    """Ground strips "seen by the camera": one strip per straight leg, growing as the drone flies."""

    def __init__(self, stage: Stage, half_width: float, colour=ACCENT, alpha: float = 0.2,
                 clip: Optional[Sequence[Sequence[float]]] = None) -> None:
        """``clip``: a convex (north, east) polygon (the field); strips are cut to it."""
        self.stage = stage
        self.half = half_width
        self.clip = [tuple(p) for p in clip] if clip else None
        self.colour = colour
        self.alpha = alpha
        self.start: Optional[tuple] = None
        self.key = None
        self.current = None
        self.done: list = []

    def corners(self, a, b) -> list:
        dn, de = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dn, de)
        if length < 0.5:
            return []
        un, ue = dn / length, de / length
        h = self.half
        a = (a[0] - un * h, a[1] - ue * h)  # the camera sees a square: half a footprint further
        b = (b[0] + un * h, b[1] + ue * h)
        pn, pe = -ue * h, un * h
        return [(a[0] + pn, a[1] + pe), (b[0] + pn, b[1] + pe), (b[0] - pn, b[1] - pe), (a[0] - pn, a[1] - pe)]

    def paint(self, leg_key, north: float, east: float) -> None:
        """Extends the strip of leg ``leg_key`` (e.g. the mission item) to the drone's position."""
        if leg_key != self.key or self.start is None:
            if self.current is not None:
                self.done.append(self.current)
                self.current = None
            self.key, self.start = leg_key, (north, east)
        c = self.corners(self.start, (north, east))
        if c and self.clip:
            c = clip_convex(c, self.clip)
        if len(c) < 3:
            return
        verts = [[(p[1], p[0], 0.08) for p in c]]
        if self.current is None:
            self.current = self.stage.ground_polygon(c, face=self.colour, alpha=self.alpha, height=0.08, zorder=2)
        else:
            self.current.set_verts(verts)

    def stop(self) -> None:
        if self.current is not None:
            self.done.append(self.current)
            self.current = None
        self.start = None


class Sparkline:
    """A small 2D chart of one quantity over time (e.g. alignment of a swarm), under the scene."""

    def __init__(self, stage: Stage, label: str, ylim: tuple[float, float], colour=ACCENT,
                 rect: Sequence[float] = (0.64, 0.03, 0.31, 0.055), window_s: float = 60.0,
                 reference: Optional[float] = None) -> None:
        self.ax = stage.fig.add_axes(rect)
        self.ax.set_ylim(*ylim)
        self.ax.set_xlim(0, window_s)
        self.window = window_s
        for side in ("top", "right", "left"):
            self.ax.spines[side].set_visible(False)
        self.ax.spines["bottom"].set_color(RULE)
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        self.ax.patch.set_alpha(0.0)
        self.ax.text(0.0, 1.25, label.upper(), transform=self.ax.transAxes, fontsize=9, color=MUTED, va="bottom")
        stage.hud_span(0.56)
        if reference is not None:
            self.ax.axhline(reference, color=RULE, lw=1.0, ls=(0, (3, 3)))
        (self.line,) = self.ax.plot([], [], color=colour, lw=1.8, solid_capstyle="round")
        (self.dot,) = self.ax.plot([], [], "o", color=colour, ms=4)
        self.value = self.ax.text(1.0, 1.25, "", transform=self.ax.transAxes, fontsize=11, color=INK,
                                  family=MONO, ha="right", va="bottom")
        self.t: list = []
        self.v: list = []

    def add(self, t: float, value: float, text: Optional[str] = None) -> None:
        self.t.append(t)
        self.v.append(value)
        if t > self.window:
            self.ax.set_xlim(t - self.window, t)
        self.line.set_data(self.t, self.v)
        self.dot.set_data([t], [value])
        self.value.set_text(text if text is not None else f"{value:.2f}")
