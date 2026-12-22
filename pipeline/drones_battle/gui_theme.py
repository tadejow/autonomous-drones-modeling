"""Look of the arena GUI: one restrained ttk theme shared by all windows.

Warm paper, brown ink and a brown accent for the main actions, mustard yellow
for highlights, the team colours of the 3D view (terracotta attackers, olive
defenders); colours come from ``palette.py``. Everything is plain ttk on top
of the built-in ``clam`` theme, so it looks the same on Windows and Linux and
needs no extra packages.
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Any

from pipeline.drones_battle import palette

WINDOW = palette.PAPER
SURFACE = palette.CARD
BORDER = palette.RULE
BORDER_STRONG = palette.RULE_STRONG
TEXT = palette.INK
MUTED = palette.MUTED
FAINT = palette.FAINT
ACCENT = palette.BROWN
ACCENT_HOVER = palette.BROWN_DARK
ACCENT_DISABLED = palette.BROWN_SOFT
HIGHLIGHT = palette.YELLOW
SELECTION = palette.YELLOW_SOFT
STRIPE = palette.STRIPE
OK = palette.OK
WARN = palette.WARN
ERROR = palette.ERROR
ATTACKERS = palette.ATTACKERS
DEFENDERS = palette.DEFENDERS

FONT_CANDIDATES = ("Segoe UI", "Inter", "Cantarell", "Noto Sans", "Ubuntu", "DejaVu Sans", "Helvetica")
SERIF_CANDIDATES = ("Georgia", "Cambria", "Palatino Linotype", "Book Antiqua", "DejaVu Serif", "Times New Roman")
MONO_CANDIDATES = ("Cascadia Mono", "Consolas", "JetBrains Mono", "DejaVu Sans Mono", "Menlo", "Courier New")


def _first_family(candidates: tuple[str, ...], fallback: str) -> str:
    families = {f.lower(): f for f in tkfont.families()}
    for name in candidates:
        if name.lower() in families:
            return families[name.lower()]
    return fallback


def apply_theme(root: tk.Tk) -> dict[str, Any]:
    """Configures fonts and ttk styles; returns the fonts for widgets that are not ttk."""
    family = _first_family(FONT_CANDIDATES, tkfont.nametofont("TkDefaultFont").actual("family"))
    serif = _first_family(SERIF_CANDIDATES, family)
    mono = _first_family(MONO_CANDIDATES, tkfont.nametofont("TkFixedFont").actual("family"))
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        tkfont.nametofont(name).configure(family=family, size=10)
    fonts = {
        "body": (family, 10),
        "small": (family, 9),
        "bold": (family, 10, "bold"),
        "section": (family, 10, "bold"),
        "title": (serif, 20),
        "heading": (serif, 13),
        "panel": (serif, 12),
        "mono": (mono, 9),
    }
    root.configure(background=WINDOW)
    root.option_add("*TCombobox*Listbox.background", SURFACE)
    root.option_add("*TCombobox*Listbox.selectBackground", SELECTION)
    root.option_add("*TCombobox*Listbox.selectForeground", TEXT)
    root.option_add("*TCombobox*Listbox.font", fonts["body"])

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=WINDOW, foreground=TEXT, bordercolor=BORDER, lightcolor=SURFACE,
                    darkcolor=BORDER, troughcolor=WINDOW, focuscolor=ACCENT, selectbackground=SELECTION,
                    selectforeground=TEXT, insertcolor=TEXT, font=fonts["body"])
    style.map(".", foreground=[("disabled", FAINT)])

    # Surfaces: the window background and white panels with a hairline border.
    style.configure("TFrame", background=WINDOW)
    style.configure("Panel.TFrame", background=SURFACE)
    style.configure("TLabel", background=WINDOW)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Title.TLabel", font=fonts["title"], foreground=ACCENT_HOVER)
    style.configure("Heading.TLabel", font=fonts["heading"], foreground=ACCENT_HOVER)
    style.configure("Rule.TFrame", background=HIGHLIGHT)
    style.configure("Hairline.TFrame", background=BORDER)
    for prefix in ("Panel.",):
        style.configure(prefix + "TLabel", background=SURFACE)
        style.configure(prefix + "Muted.TLabel", background=SURFACE, foreground=MUTED, font=fonts["small"])
        style.configure(prefix + "Section.TLabel", background=SURFACE, font=fonts["panel"], foreground=ACCENT_HOVER)
        style.configure(prefix + "Value.TLabel", background=SURFACE, font=fonts["bold"])
        style.configure(prefix + "TRadiobutton", background=SURFACE, indicatorbackground=SURFACE,
                        indicatorforeground=ACCENT, indicatormargin=(0, 0, 6, 0), padding=(0, 2))
        style.map(prefix + "TRadiobutton", background=[("active", SURFACE)],
                  indicatorbackground=[("pressed", SELECTION), ("active", SURFACE)])
        style.configure(prefix + "TCheckbutton", background=SURFACE, indicatorbackground=SURFACE,
                        indicatorforeground=ACCENT, indicatormargin=(0, 0, 6, 0), padding=(0, 2))
        style.map(prefix + "TCheckbutton", background=[("active", SURFACE)],
                  indicatorbackground=[("pressed", SELECTION), ("active", SURFACE)])
    style.configure("TSeparator", background=BORDER)

    # Check boxes drawn like the ones in the team list (clam's default shows a cross).
    box_off, box_on = checkbox_images(root)
    root._arena_check_images = (box_off, box_on)  # type: ignore[attr-defined]  # keep the images alive
    if "Arena.Checkbutton.indicator" not in style.element_names():
        style.element_create("Arena.Checkbutton.indicator", "image", box_off,
                             ("selected", box_on), sticky="w", width=22)
    style.layout("Panel.TCheckbutton", [
        ("Checkbutton.padding", {"sticky": "nswe", "children": [
            ("Arena.Checkbutton.indicator", {"side": "left", "sticky": ""}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Checkbutton.label", {"sticky": "nswe"})]}),
        ]}),
    ])

    # Buttons: quiet secondary buttons, one filled style for the main actions.
    style.configure("TButton", background=SURFACE, foreground=TEXT, bordercolor=BORDER_STRONG,
                    lightcolor=SURFACE, darkcolor=SURFACE, padding=(10, 3), width=-6)
    style.map("TButton", background=[("disabled", WINDOW), ("pressed", SELECTION), ("active", STRIPE)],
              bordercolor=[("focus", ACCENT)], lightcolor=[("pressed", SELECTION)],
              darkcolor=[("pressed", SELECTION)])
    style.configure("Primary.TButton", background=ACCENT, foreground=SURFACE, bordercolor=ACCENT,
                    lightcolor=ACCENT, darkcolor=ACCENT, font=fonts["bold"], padding=(12, 6))
    style.map("Primary.TButton",
              background=[("disabled", ACCENT_DISABLED), ("pressed", ACCENT_HOVER), ("active", ACCENT_HOVER)],
              foreground=[("disabled", SURFACE)],
              bordercolor=[("disabled", ACCENT_DISABLED), ("active", ACCENT_HOVER)],
              lightcolor=[("disabled", ACCENT_DISABLED), ("active", ACCENT_HOVER)],
              darkcolor=[("disabled", ACCENT_DISABLED), ("active", ACCENT_HOVER)])

    # Inputs.
    for widget in ("TEntry", "TCombobox", "TSpinbox"):
        style.configure(widget, fieldbackground=SURFACE, background=SURFACE, bordercolor=BORDER_STRONG,
                        lightcolor=SURFACE, darkcolor=SURFACE, arrowcolor=MUTED, padding=(5, 3))
        style.map(widget, bordercolor=[("focus", ACCENT)], lightcolor=[("focus", SURFACE)],
                  fieldbackground=[("readonly", SURFACE), ("disabled", WINDOW)])
    style.configure("Path.TEntry", fieldbackground=WINDOW, foreground=MUTED)
    style.map("Path.TEntry", fieldbackground=[("readonly", WINDOW)])

    # Lists.
    style.configure("Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=TEXT, rowheight=26,
                    bordercolor=BORDER, lightcolor=SURFACE, darkcolor=SURFACE)
    style.map("Treeview", background=[("selected", SELECTION)], foreground=[("selected", TEXT)])
    style.configure("Treeview.Heading", background=STRIPE, foreground=MUTED, font=fonts["small"],
                    bordercolor=BORDER, lightcolor=STRIPE, darkcolor=STRIPE, relief="flat", padding=(6, 4))
    style.map("Treeview.Heading", background=[("active", WINDOW)])
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # no sunken frame around the list

    # Notebook (results window).
    style.configure("TNotebook", background=WINDOW, bordercolor=BORDER, tabmargins=(0, 0, 0, 0))
    style.configure("TNotebook.Tab", background=WINDOW, foreground=MUTED, bordercolor=BORDER,
                    lightcolor=WINDOW, padding=(14, 6))
    style.map("TNotebook.Tab", background=[("selected", SURFACE)], foreground=[("selected", TEXT)],
              lightcolor=[("selected", SURFACE)])

    # Thin progress bar and scrollbars.
    style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=BORDER, bordercolor=BORDER,
                    lightcolor=ACCENT, darkcolor=ACCENT, thickness=4)
    for orient in ("Vertical", "Horizontal"):
        style.configure(f"{orient}.TScrollbar", background=WINDOW, troughcolor=SURFACE, bordercolor=SURFACE,
                        lightcolor=WINDOW, darkcolor=WINDOW, arrowcolor=MUTED, gripcount=0)
        style.map(f"{orient}.TScrollbar", background=[("active", BORDER)])
    style.configure("TPanedwindow", background=WINDOW)
    style.configure("Sash", sashthickness=10, gripcount=0, background=WINDOW, lightcolor=WINDOW,
                    bordercolor=WINDOW)
    return fonts


def panel(parent: tk.Misc, title: str = "", padding: int = 11) -> ttk.Frame:
    """A white panel with a hairline border and an optional section title; returns its content frame."""
    border = tk.Frame(parent, background=SURFACE, highlightthickness=1, highlightbackground=BORDER,
                      highlightcolor=BORDER, borderwidth=0)
    inner = ttk.Frame(border, style="Panel.TFrame", padding=padding)
    inner.pack(fill="both", expand=True)
    if title:
        ttk.Label(inner, text=title, style="Panel.Section.TLabel").pack(anchor="w", pady=(0, 6))
    inner.border = border  # type: ignore[attr-defined]  # the caller packs/grids the outer frame
    return inner


def checkbox_images(master: tk.Misc, size: int = 14) -> tuple[tk.PhotoImage, tk.PhotoImage]:
    """Two small pixel-drawn checkboxes (unchecked, checked) for the Treeview's first column."""
    unchecked = tk.PhotoImage(master=master, width=size, height=size)
    checked = tk.PhotoImage(master=master, width=size, height=size)
    unchecked.put(SURFACE, to=(0, 0, size, size))
    unchecked.put(BORDER_STRONG, to=(0, 0, size, 1))
    unchecked.put(BORDER_STRONG, to=(0, size - 1, size, size))
    unchecked.put(BORDER_STRONG, to=(0, 0, 1, size))
    unchecked.put(BORDER_STRONG, to=(size - 1, 0, size, size))
    checked.put(ACCENT, to=(0, 0, size, size))
    # Tick: a short stroke down-right, then a long one up-right, two pixels thick.
    points = [(3, 7), (4, 8), (5, 9), (6, 8), (7, 7), (8, 6), (9, 5), (10, 4)]
    for x, y in points:
        checked.put(SURFACE, to=(x, y, x + 1, y + 2))
    return unchecked, checked
