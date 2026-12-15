"""MAVProxy module for the presentation map: coloured drones and the scene drawn by the scenario.

``sitl.py`` loads it into the single map MAVProxy that is connected to every simulator::

    mavproxy.py --master=tcp:127.0.0.1:5760 --master=tcp:127.0.0.1:5770 ... \\
        --cmd="module load pipeline.presentation_gifs.mavproxy_showcase"

* Every drone is drawn as a small quadcopter in its own colour (``SHOWCASE_MAP_COLOURS=
  "1:#2b4f74,2:#d9822b"``, the same colours as in the 3D view) with a trail; the identical
  default icons are hidden. ``{"op": "recolour", "sysid": 3, "colour": [r, g, b]}`` changes a
  drone's colour (e.g. a swarm splitting into two groups); its trail keeps the old colour.
* The scenario sends small JSON datagrams to ``127.0.0.1:SHOWCASE_MAP_PORT`` to draw its scene
  on the map, e.g.::

      {"op": "polyline", "key": "field", "points": [[lat, lon], ...], "colour": [90, 143, 60],
       "width": 3, "closed": true}
      {"op": "marker", "key": "balloon", "latlon": [lat, lon], "kind": "balloon", "label": "balon"}
      {"op": "circle", "key": "catch", "latlon": [lat, lon], "radius": 5, "colour": [192, 57, 43]}
      {"op": "remove", "key": "balloon"}     {"op": "clear"}
      {"op": "fit", "points": [[lat, lon], ...]}   # view showing the whole scene

* Without a ``fit`` the view follows all drones (fitted a few times after they appear).

Like ``pipeline/drones_battle/mavproxy_arena.py`` (same tricks: longer map start, no follow),
it imports only the standard library and numpy, which MAVProxy already has.
"""

import json
import math
import os
import socket
import time

import numpy as np

from MAVProxy.modules.lib import mp_module
from MAVProxy.modules.mavproxy_map.mp_slipmap_util import SlipObject

METRES_PER_DEGREE = 111320.0
MAP_START_TIMEOUT_S = 60.0
FIT_DELAYS_S = (2.0, 6.0, 12.0)
DEFAULT_PORT = 14810
LAYER = 3


def allow_slow_map_start():
    """Raises MAVProxy's hard-coded 5 s limit for the map window (busy machines need more)."""
    from MAVProxy.modules.mavproxy_map import mp_slipmap

    original = mp_slipmap.MPSlipMap._wait_ready
    if getattr(original, "showcase_patched", False) or getattr(original, "arena_patched", False):
        return

    def wait_ready(self, timeout):
        return original(self, max(timeout, MAP_START_TIMEOUT_S))

    wait_ready.showcase_patched = True
    mp_slipmap.MPSlipMap._wait_ready = wait_ready


NAMED_COLOURS = {"red": (192, 57, 43), "blue": (43, 79, 116), "green": (90, 143, 60), "orange": (217, 130, 43)}


def parse_colour(text):
    """``"#2b4f74"`` or a name from NAMED_COLOURS -> ``(r, g, b)``."""
    text = text.strip()
    if text.startswith("#") and len(text) == 7:
        return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))
    return NAMED_COLOURS.get(text, NAMED_COLOURS["red"])


def parse_colours(spec):
    """``"1:#2b4f74,2:green"`` -> ``{1: (43, 79, 116), 2: (90, 143, 60)}``."""
    colours = {}
    for item in spec.replace(" ", ",").split(","):
        if ":" in item:
            sysid, colour = item.split(":", 1)
            colours[int(sysid)] = parse_colour(colour)
    return colours


def fit(points, aspect):
    """Centre ``(lat, lon)`` and ground width (m) of a view showing all points with a margin."""
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    centre = ((min(lats) + max(lats)) / 2.0, (min(lons) + max(lons)) / 2.0)
    north_south = (max(lats) - min(lats)) * METRES_PER_DEGREE
    east_west = (max(lons) - min(lons)) * METRES_PER_DEGREE * math.cos(math.radians(centre[0]))
    needed = max(east_west, north_south * aspect)
    return centre, max(120.0, 1.25 * needed + 40.0)


def rgb_to_bgr(colour):
    r, g, b = (int(c) for c in colour)
    return (b, g, r)


def marker_image(kind, colour, size):
    """BGR icon on black (MAVProxy adds icons onto the map, so black is transparent)."""
    bgr = np.array(rgb_to_bgr(colour), dtype=float)
    y, x = np.mgrid[0:size, 0:size].astype(float)
    c = (size - 1) / 2.0
    r = np.hypot(x - c, y - c) / (size / 2.0)
    img = np.zeros((size, size, 3), np.uint8)
    if kind == "balloon":
        # round balloon with a highlight and a short string
        body = np.hypot(x - c, (y - c * 0.8) / 1.15) / (size * 0.36)
        img[body < 1.0] = bgr
        img[np.hypot(x - c * 0.8, y - c * 0.55) < size * 0.08] = (235, 235, 235)
        string = (np.abs(x - c) < max(1, size * 0.03)) & (y > c * 1.25)
        img[string] = (200, 200, 200)
    elif kind == "ring":
        img[(r > 0.70) & (r < 0.95)] = bgr
    elif kind == "x":
        d = max(1.0, size * 0.09)
        img[(np.abs((x - c) - (y - c)) < d) & (r < 0.9)] = bgr
        img[(np.abs((x - c) + (y - c)) < d) & (r < 0.9)] = bgr
    elif kind == "square":
        img[(np.abs(x - c) < size * 0.38) & (np.abs(y - c) < size * 0.38)] = bgr
        img[(np.abs(x - c) < size * 0.24) & (np.abs(y - c) < size * 0.24)] = (30, 30, 30)
    else:  # dot with a light rim
        img[r < 0.95] = (235, 235, 235)
        img[r < 0.70] = bgr
    return img


class DroneGlyph(SlipObject):
    """A drone on the map: an X-frame quadcopter in the drone's colour, with its trail.

    Drawn with antialiased OpenCV primitives and a light outline, so it stays readable on
    satellite tiles and on plain backgrounds alike (MAVProxy's PNG icons are added onto the
    map and fade on bright tiles). ``set_position(..., colour=(r, g, b))`` recolours it.
    """

    TRAIL_POINTS = 2500
    TRAIL_STEP_M = 0.8

    def __init__(self, key, latlon, colour, layer, size=15, nose_tint=False):
        SlipObject.__init__(self, key, layer)
        self.nose_tint = nose_tint
        self.latlon = latlon
        self.rotation = 0.0
        self.colour = tuple(int(c) for c in colour)
        self.size = size
        self.path = []  # [(lat, lon, colour)], not called "trail": SlipObject treats that as a SlipTrail

    def bounds(self):
        if self.hidden or self.latlon is None:
            return None
        return (self.latlon[0], self.latlon[1], 0, 0)

    def update_position(self, newpos):
        self.latlon = newpos.latlon
        self.rotation = newpos.rotation or 0.0
        if getattr(newpos, "colour", None) is not None:
            self.colour = tuple(int(c) for c in newpos.colour)
        if self.path:
            lat, lon, _ = self.path[-1]
            north = (newpos.latlon[0] - lat) * METRES_PER_DEGREE
            east = (newpos.latlon[1] - lon) * METRES_PER_DEGREE * math.cos(math.radians(lat))
            if math.hypot(north, east) < self.TRAIL_STEP_M:
                return
        self.path.append((newpos.latlon[0], newpos.latlon[1], self.colour))
        if len(self.path) > self.TRAIL_POINTS:
            del self.path[: len(self.path) - self.TRAIL_POINTS]

    def _draw_trail(self, img, pixmapper):
        import cv2

        if len(self.path) < 2:
            return
        pixels = [pixmapper((lat, lon)) for lat, lon, _ in self.path]
        start = 0
        for i in range(1, len(self.path) + 1):  # one polyline per run of the same colour
            if i == len(self.path) or self.path[i][2] != self.path[start][2]:
                run = np.array(pixels[max(0, start - 1):i], np.int32).reshape(-1, 1, 2)
                if len(run) >= 2:
                    cv2.polylines(img, [run], False, (245, 245, 245), 4, cv2.LINE_AA)
                    cv2.polylines(img, [run], False, self.path[start][2], 2, cv2.LINE_AA)
                start = i

    def draw(self, img, pixmapper, bounds):
        import cv2

        if self.hidden or self.latlon is None:
            return
        self._draw_trail(img, pixmapper)
        px, py = pixmapper(self.latlon)
        s = self.size
        heading = math.radians(self.rotation)

        def at(angle, distance):
            return (int(round(px + distance * math.sin(heading + angle))),
                    int(round(py - distance * math.cos(heading + angle))))

        rotors = [at(a, s) for a in (math.pi / 4, -math.pi / 4, 3 * math.pi / 4, -3 * math.pi / 4)]
        light, dark = (250, 250, 250), (31, 42, 54)
        if self.nose_tint:  # swarms: a lighter shade of the drone's own colour (one colour per drone)
            nose = tuple(int(c + 0.55 * (255 - c)) for c in self.colour)
        else:
            nose = (217, 130, 43)
        radius = max(3, int(s * 0.45))
        for a, b in ((rotors[0], rotors[3]), (rotors[1], rotors[2])):
            cv2.line(img, a, b, light, 5, cv2.LINE_AA)
        for i, centre in enumerate(rotors):
            cv2.circle(img, centre, radius + 1, light, 3, cv2.LINE_AA)
        for a, b in ((rotors[0], rotors[3]), (rotors[1], rotors[2])):
            cv2.line(img, a, b, self.colour, 3, cv2.LINE_AA)
        for i, centre in enumerate(rotors):
            cv2.circle(img, centre, radius, nose if i < 2 else self.colour, 2, cv2.LINE_AA)
        cv2.circle(img, (px, py), 4, light, -1, cv2.LINE_AA)
        cv2.circle(img, (px, py), 3, dark, -1, cv2.LINE_AA)
        self.posx, self.posy = px, py


class HideGrid(SlipObject):
    """Turns MAVProxy's yellow UTM grid off once (it lives in the map process, out of reach of
    commands); Ctrl+G in the map window brings it back."""

    def __init__(self):
        SlipObject.__init__(self, "ShowcaseHideGrid", 0)
        self.done = False

    def bounds(self):
        return None  # always "visible", so draw() is called

    def draw(self, img, pixmapper, bounds):
        if self.done:
            return
        self.done = True
        try:
            import sys

            panel = sys._getframe(1).f_locals["self"]  # MPSlipMapPanel.draw_objects(self, ...)
            panel.state.grid = False
            panel.state.need_redraw = True
        except Exception:  # noqa: BLE001 - another MAVProxy version: keep the grid
            pass


class ShowcaseMapModule(mp_module.MPModule):
    def __init__(self, mpstate):
        super(ShowcaseMapModule, self).__init__(mpstate, "showcase", "presentation map", multi_vehicle=True)
        self.colours = parse_colours(os.environ.get("SHOWCASE_MAP_COLOURS", ""))
        try:
            self.aspect = float(os.environ.get("SHOWCASE_MAP_ASPECT", "") or 0.9)
        except ValueError:
            self.aspect = 0.9
        self.positions = {}
        self.pending_colours = {}
        self.icons = set()
        self.overlay = set()
        self.scene_fitted = False
        self.all_seen_at = None
        self.pending_fits = list(FIT_DELAYS_S)
        self.pending_refits = []
        self.default_icons_hidden = False
        self.scene_points = None
        self.events = self._open_socket()
        self.add_command("showcase", self.cmd_showcase, "presentation map helpers", ["center"])
        self.load_map()
        self.hide_default_icons()

    # ------------------------------------------------------------------ set-up
    def _open_socket(self):
        try:
            port = int(os.environ.get("SHOWCASE_MAP_PORT", "") or DEFAULT_PORT)
        except ValueError:
            port = DEFAULT_PORT
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.bind(("127.0.0.1", port))
            sock.setblocking(False)
        except OSError as exc:
            print("showcase: no scene drawing (port %u: %s)" % (port, exc))
            return None
        print("showcase: listening for scene objects on port %u" % port)
        return sock

    def load_map(self):
        if self.module("map") is not None:
            return
        try:
            allow_slow_map_start()
            self.mpstate.load_module("map")
        except Exception as exc:
            print("showcase: could not open the map: %s" % exc)
            return
        slipmap = self._slipmap()
        if slipmap is not None:
            slipmap.set_follow(0)
            if os.environ.get("SHOWCASE_MAP_GRID", "0") != "1":
                slipmap.add_object(HideGrid())

    def hide_default_icons(self):
        if self.default_icons_hidden:
            return
        settings = getattr(self.module("map"), "map_settings", None)
        if settings is None:
            return
        settings.set("showahrspos", 0)
        settings.set("showgpspos", 0)
        try:
            settings.set("showsimpos", 0)
        except Exception:
            pass
        self.default_icons_hidden = True

    def _slipmap(self):
        return getattr(self.mpstate, "map", None)

    def unload(self):
        if self.events is not None:
            self.events.close()

    def cmd_showcase(self, args):
        if args and args[0] == "center":
            self.fit_view(force=True)
        else:
            print("usage: showcase center")

    # ------------------------------------------------------------------ drones
    def mavlink_packet(self, m):
        if m.get_type() != "GLOBAL_POSITION_INT":
            return
        lat, lon = m.lat * 1.0e-7, m.lon * 1.0e-7
        if abs(lat) < 1.0e-3 and abs(lon) < 1.0e-3:
            return
        sysid = m.get_srcSystem()
        heading = m.hdg * 0.01 if m.hdg != 65535 else 0.0
        self.positions[sysid] = (lat, lon)
        slipmap = self._slipmap()
        if slipmap is None:
            return
        key = "ShowcaseDrone%u" % sysid
        if key not in self.icons:
            colour = self.colours.get(sysid, NAMED_COLOURS["red"])
            tint = os.environ.get("SHOWCASE_MAP_NOSE", "orange") == "tint"
            slipmap.add_object(DroneGlyph(key, (lat, lon), colour, layer=LAYER + 1, nose_tint=tint))
            self.icons.add(key)
        recolour = self.pending_colours.pop(sysid, None)
        slipmap.set_position(key, (lat, lon), rotation=heading, colour=recolour)

    def idle_task(self):
        self.hide_default_icons()
        self.read_events()
        expected = set(self.colours) or set(self.positions)
        if self.all_seen_at is None and expected and expected <= set(self.positions):
            self.all_seen_at = time.time()
        if self.all_seen_at is not None and self.pending_fits and not self.scene_fitted:
            if time.time() - self.all_seen_at >= self.pending_fits[0]:
                self.pending_fits.pop(0)
                self.fit_view()
        if self.pending_refits and time.time() >= self.pending_refits[0]:
            self.pending_refits.pop(0)
            self.fit_view()

    def fit_view(self, force=False):
        slipmap = self._slipmap()
        points = self.scene_points or list(self.positions.values())
        if slipmap is None or not points:
            return
        (lat, lon), width = fit(points, self.aspect)
        slipmap.set_zoom(width)  # zoom first: it keeps the top-left corner
        slipmap.set_center(lat, lon)

    # ------------------------------------------------------------------ scene objects
    def read_events(self):
        while self.events is not None:
            try:
                data = self.events.recv(65536)
            except (BlockingIOError, InterruptedError, OSError):
                return
            try:
                event = json.loads(data.decode("utf-8"))
                self.handle(event)
            except Exception as exc:  # a bad datagram must not stop the map
                print("showcase: ignored object (%s)" % exc)

    def handle(self, event):
        slipmap = self._slipmap()
        op = event.get("op")
        if op == "fit":
            self.scene_points = [tuple(p) for p in event["points"]]
            self.scene_fitted = True
            self.fit_view()
            # the window may still be resized by the recorder: fit again a bit later
            self.pending_refits = [time.time() + d for d in (3.0, 8.0)]
            return
        if op == "recolour":
            self.pending_colours[int(event["sysid"])] = tuple(int(c) for c in event["colour"])
            return
        if slipmap is None:
            return
        from MAVProxy.modules.mavproxy_map import mp_slipmap

        key = "Showcase_" + str(event.get("key", "obj"))
        colour = tuple(int(c) for c in event.get("colour", (255, 255, 255)))
        if op == "remove":
            slipmap.remove_object(key)
            self.overlay.discard(key)
        elif op == "clear":
            for old in list(self.overlay):
                slipmap.remove_object(old)
            self.overlay.clear()
        elif op == "polyline":
            points = [tuple(p) for p in event["points"]]
            if event.get("closed") and points:
                points.append(points[0])
            slipmap.add_object(mp_slipmap.SlipPolygon(key, points, layer=LAYER, linewidth=int(event.get("width", 2)),
                                                      colour=colour, showcircles=False))
            self.overlay.add(key)
        elif op == "circle":
            slipmap.add_object(mp_slipmap.SlipCircle(key, LAYER, tuple(event["latlon"]), float(event["radius"]),
                                                     colour, int(event.get("width", 2))))
            self.overlay.add(key)
        elif op == "marker":
            size = int(event.get("size", 22))
            image = marker_image(event.get("kind", "dot"), colour, size)
            label = event.get("label")
            slipmap.add_object(mp_slipmap.SlipIcon(key, tuple(event["latlon"]), image, layer=LAYER + 1,
                                                   label=label, colour=(255, 255, 255)))
            self.overlay.add(key)
        elif op == "move":
            slipmap.set_position(key, tuple(event["latlon"]))


def init(mpstate):
    """Entry point called by MAVProxy's ``module load``."""
    return ShowcaseMapModule(mpstate)
