"""Graphical front-end of the drone battle arena (tkinter, no extra dependencies).

    python -m pipeline.drones_battle.arena_gui [--dir path/to/student_teams]

* The team list shows every folder from ``student_teams/`` (ZIP files are
  unpacked automatically) with a validation status, plus optionally the
  example teams from ``teams/``.
* **Walka**: one match between the team chosen as attacker and the team chosen
  as defender, shown in the 3D window.
* **Turniej**: every checked team plays every other one in both roles; the
  matches are shown one after another in the same 3D window and the full
  results table opens after the last one.
* **ArduPilot SITL**: starts and stops ``start_arena.sh`` (Linux), shows which
  simulated drones answer (HEARTBEAT, SysID, flight mode) and sets the wind of
  the simulators. Before every SITL match the drones are checked again, so a
  missing simulator is reported at once instead of after DroneKit's timeout.

Matches run in a worker thread; the GUI only exchanges messages with it
through a queue, so the window never freezes.
"""

from __future__ import annotations

import argparse
import csv
import os
import queue
import random
import subprocess
import sys
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any, Callable, Optional

from pipeline.drones_battle import gui_theme as theme
from pipeline.drones_battle.arena_orchestrator import MatchCancelled, run_match, window_layout_for
from pipeline.drones_battle.core.config import ArenaConfig, load_config
from pipeline.drones_battle.core.sitl_probe import DroneLink, probe_drones, summary as probe_summary
from pipeline.drones_battle.core.submissions import (
    CONFIG_5V5, DEFAULT_SUBMISSIONS_DIR, PACKAGE_DIR, SubmissionCheck, TeamEntry, check_submission,
    discover_submissions, example_teams, extract_zips,
)
from pipeline.drones_battle.core.types import MatchResult
from pipeline.drones_battle.tournament import MatchRecord, PairingStats, Standing, format_report, run_tournament

REPO_DIR = PACKAGE_DIR.parent.parent
RESULTS_DIR = PACKAGE_DIR / "matches" / "gui"
START_JITTER_M = 3.0
TEMPO_OPTIONS = {
    "1× (czas rzeczywisty)": (True, False, 1.0),
    "2×": (True, False, 2.0),
    "4×": (True, False, 4.0),
    "bez wizualizacji (najszybciej)": (False, True, 1.0),
}
# (label, [visualization] style, topdown)
VIEW_OPTIONS = (
    ("transmisja ze zbliżeniami", "broadcast", False),
    ("dwie kamery", "classic", False),
    ("dwie kamery i mapa z góry", "classic", True),
)
AUTO_PROBE_PERIOD_MS = 5000
AUTO_PROBE_ATTEMPTS = 30  # about 2.5 min: six simulators plus the map need up to a minute to start
SITL_SUPPORTED = sys.platform != "win32"


class ArenaApp:
    def __init__(self, root: tk.Tk, submissions_dir: Path) -> None:
        self.root = root
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.entries: dict[str, TeamEntry] = {}
        self.checks: dict[str, Optional[SubmissionCheck]] = {}
        self.checked: set[str] = set()
        self.cancel = threading.Event()
        self.worker: Optional[threading.Thread] = None
        self.validator = ThreadPoolExecutor(max_workers=4, thread_name_prefix="validate")
        self.sitl_process: Optional[subprocess.Popen[str]] = None
        self.links: dict[int, DroneLink] = {}
        self.probing = False
        self.auto_probe_left = 0
        self.last_record: Optional[Path] = None

        self.dir_var = tk.StringVar(value=str(submissions_dir))
        self.format_var = tk.StringVar(value="3v3")
        self.backend_var = tk.StringVar(value="kinematic")
        self.tempo_var = tk.StringVar(value=next(iter(TEMPO_OPTIONS)))
        self.view_var = tk.StringVar(value=VIEW_OPTIONS[0][0])
        self.rounds_var = tk.IntVar(value=1)
        self.hold_var = tk.IntVar(value=3)
        self.wind_speed_var = tk.DoubleVar(value=0.0)
        self.wind_dir_var = tk.IntVar(value=0)
        self.examples_var = tk.BooleanVar(value=True)
        self.attacker_var = tk.StringVar()
        self.defender_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Gotowe.")
        self.summary_var = tk.StringVar()
        self.sitl_var = tk.StringVar(value="Nie sprawdzano.")
        self.ports_var = tk.StringVar()

        root.title("Arena – walki dronów")
        root.geometry("1240x930")
        root.minsize(1040, 700)
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.fonts = theme.apply_theme(root)
        root._arena_fonts = self.fonts  # type: ignore[attr-defined]  # read by theme_font()
        self.box_off, self.box_on = root._arena_check_images  # type: ignore[attr-defined]
        self._build()
        self._load_defaults()
        self.refresh()
        root.after(100, self._poll)

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        header = ttk.Frame(self.root, padding=(16, 14, 16, 6))
        header.pack(fill="x")
        ttk.Label(header, text="Arena Dronów", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="pojedynki strategii  ·  model kinematyczny lub ArduPilot SITL",
                  style="Muted.TLabel").pack(side="left", padx=(14, 0), pady=(9, 0))
        rule = ttk.Frame(self.root, padding=(16, 0, 16, 10))
        rule.pack(fill="x")
        ttk.Frame(rule, style="Rule.TFrame", height=2, width=64).pack(side="left")
        ttk.Frame(rule, style="Hairline.TFrame", height=1).pack(side="left", fill="x", expand=True, pady=(1, 0))

        folder = ttk.Frame(self.root, padding=(16, 2, 16, 8))
        folder.pack(fill="x")
        ttk.Label(folder, text="Katalog drużyn", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        ttk.Entry(folder, textvariable=self.dir_var, state="readonly", style="Path.TEntry").pack(
            side="left", fill="x", expand=True)
        ttk.Button(folder, text="Zmień…", command=self._choose_dir).pack(side="left", padx=(8, 0))
        ttk.Button(folder, text="Otwórz", command=lambda: _open_path(Path(self.dir_var.get()))).pack(
            side="left", padx=(6, 0))
        ttk.Button(folder, text="Odśwież", command=self.refresh).pack(side="left", padx=(6, 0))

        self._build_status_bar()
        body = ttk.Frame(self.root, padding=(16, 0, 16, 0))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=3)
        body.rowconfigure(1, weight=1)

        self._build_team_list(body)
        self._build_log(body)
        right = ttk.Frame(body, width=430)
        right.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=(12, 0))
        self._build_settings(right)
        self._build_sitl(right)
        self._build_actions(right)

    def _build_status_bar(self) -> None:
        """Bottom line across the window: progress, current status and the run controls."""
        bar = ttk.Frame(self.root, padding=(16, 10, 16, 14))
        bar.pack(side="bottom", fill="x")
        self.progress = ThinProgress(bar, width=160)
        self.progress.pack(side="left")
        ttk.Label(bar, textvariable=self.status_var).pack(side="left", padx=(12, 0))
        ttk.Button(bar, text="Wyniki…", command=self._open_results_dir).pack(side="right")
        ttk.Button(bar, text="Nagranie…", command=self._open_recording).pack(side="right", padx=(0, 6))
        self.stop_button = ttk.Button(bar, text="Przerwij", command=self.stop)
        self.stop_button.pack(side="right", padx=(0, 18))
        self.stop_button.state(["disabled"])

    def _build_team_list(self, parent: ttk.Frame) -> None:
        box = theme.panel(parent, "Drużyny")
        box.border.grid(row=0, column=0, sticky="nsew")
        ttk.Label(box, text="Zaznacz pole przy drużynie, aby dodać ją do turnieju. Dwuklik pokazuje szczegóły.",
                  style="Panel.Muted.TLabel").pack(anchor="w", pady=(0, 8))
        holder = ttk.Frame(box, style="Panel.TFrame")
        holder.pack(fill="both", expand=True)
        columns = ("team", "authors", "status")
        self.tree = ttk.Treeview(holder, columns=columns, show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="")
        self.tree.column("#0", width=40, minwidth=40, stretch=False, anchor="center")
        for column, title, width in (("team", "Drużyna", 230), ("authors", "Autorzy", 190), ("status", "Status", 230)):
            self.tree.heading(column, text=title, anchor="w")
            self.tree.column(column, width=width, stretch=True, anchor="w")
        self.tree.tag_configure("ok", foreground=theme.OK)
        self.tree.tag_configure("warn", foreground=theme.WARN)
        self.tree.tag_configure("error", foreground=theme.ERROR)
        self.tree.tag_configure("pending", foreground=theme.FAINT)
        self.tree.tag_configure("stripe", background=theme.STRIPE)
        scroll = ttk.Scrollbar(holder, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<Double-1>", lambda _e: self._show_details())
        self.tree.bind("<space>", self._on_tree_space)

        buttons = ttk.Frame(box, style="Panel.TFrame")
        buttons.pack(fill="x", pady=(10, 0))
        ttk.Button(buttons, text="Zaznacz poprawne", command=self._check_all_ok).pack(side="left")
        ttk.Button(buttons, text="Odznacz", command=self._uncheck_all).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="Szczegóły", command=self._show_details).pack(side="left", padx=(6, 0))
        ttk.Checkbutton(buttons, text="Drużyny przykładowe", variable=self.examples_var, style="Panel.TCheckbutton",
                        command=self._reload_list).pack(side="right")

    def _build_log(self, parent: ttk.Frame) -> None:
        box = theme.panel(parent, "Dziennik", padding=10)
        box.border.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        holder = ttk.Frame(box, style="Panel.TFrame")
        holder.pack(fill="both", expand=True)
        self.log_text = tk.Text(holder, height=7, wrap="word", state="disabled", font=self.fonts["mono"],
                                background=theme.SURFACE, foreground=theme.TEXT, relief="flat", borderwidth=0,
                                highlightthickness=0, padx=2, pady=2, selectbackground=theme.SELECTION,
                                selectforeground=theme.TEXT)
        self.log_text.tag_configure("time", foreground=theme.FAINT)
        self.log_text.tag_configure("error", foreground=theme.ERROR)
        self.log_text.tag_configure("sitl", foreground=theme.MUTED)
        log_scroll = ttk.Scrollbar(holder, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

    def _build_settings(self, parent: ttk.Frame) -> None:
        box = theme.panel(parent, "Mecz")
        box.border.pack(fill="x")
        grid = ttk.Frame(box, style="Panel.TFrame")
        grid.pack(fill="x")
        grid.columnconfigure(3, weight=1)

        def row_label(row: int, text: str) -> None:
            ttk.Label(grid, text=text, style="Panel.Muted.TLabel").grid(row=row, column=0, sticky="w", pady=3,
                                                                         padx=(0, 12))

        row_label(0, "Format")
        for column, (text, value) in enumerate((("3 vs 3", "3v3"), ("5 vs 5", "5v5")), start=1):
            ttk.Radiobutton(grid, text=text, value=value, variable=self.format_var, style="Panel.TRadiobutton",
                            command=self._format_changed).grid(row=0, column=column, sticky="w", padx=(0, 18))
        row_label(1, "Fizyka")
        for column, (text, value) in enumerate((("model kinematyczny", "kinematic"), ("ArduPilot SITL", "sitl")),
                                               start=1):
            ttk.Radiobutton(grid, text=text, value=value, variable=self.backend_var, style="Panel.TRadiobutton",
                            command=self._backend_changed).grid(row=1, column=column, sticky="w", padx=(0, 18))
        row_label(2, "Tempo")
        self.tempo_box = ttk.Combobox(grid, textvariable=self.tempo_var, values=list(TEMPO_OPTIONS),
                                      state="readonly", width=24)
        self.tempo_box.grid(row=2, column=1, columnspan=2, sticky="w", pady=3)
        row_label(3, "Widok")
        ttk.Combobox(grid, textvariable=self.view_var, values=[label for label, _, _ in VIEW_OPTIONS],
                     state="readonly", width=24).grid(row=3, column=1, columnspan=2, sticky="w", pady=3)

    def _build_sitl(self, parent: ttk.Frame) -> None:
        box = theme.panel(parent, "ArduPilot SITL")
        box.border.pack(fill="x", pady=(10, 0))
        self.chips = tk.Canvas(box, height=30, background=theme.SURFACE, highlightthickness=0, borderwidth=0)
        self.chips.pack(fill="x")
        ttk.Label(box, textvariable=self.sitl_var, style="Panel.TLabel").pack(anchor="w", pady=(6, 0))
        ttk.Label(box, textvariable=self.ports_var, style="Panel.Muted.TLabel").pack(anchor="w")

        wind = ttk.Frame(box, style="Panel.TFrame")
        wind.pack(fill="x", pady=(10, 0))
        ttk.Label(wind, text="Wiatr", style="Panel.Muted.TLabel").pack(side="left", padx=(0, 12))
        ttk.Spinbox(wind, from_=0.0, to=15.0, increment=0.5, textvariable=self.wind_speed_var, width=5).pack(
            side="left")
        ttk.Label(wind, text="m/s  z kierunku", style="Panel.TLabel").pack(side="left", padx=(6, 6))
        ttk.Spinbox(wind, from_=0, to=359, increment=15, textvariable=self.wind_dir_var, width=5, wrap=True).pack(
            side="left")
        ttk.Label(wind, text="°", style="Panel.TLabel").pack(side="left", padx=(4, 0))

        buttons = ttk.Frame(box, style="Panel.TFrame")
        buttons.pack(fill="x", pady=(10, 0))
        self.sitl_start = ttk.Button(buttons, text="Uruchom", command=self._start_sitl)
        self.sitl_start.pack(side="left")
        self.sitl_stop = ttk.Button(buttons, text="Zatrzymaj", command=self._stop_sitl)
        self.sitl_stop.pack(side="left", padx=(6, 0))
        self.probe_button = ttk.Button(buttons, text="Sprawdź drony", command=self.probe)
        self.probe_button.pack(side="right")
        if not SITL_SUPPORTED:
            for button in (self.sitl_start, self.sitl_stop):
                button.state(["disabled"])
            ttk.Label(box, text="Symulatory uruchamia start_arena.sh na Linuksie lub w WSL. Tu można się z nimi "
                                "połączyć, jeśli porty są dostępne lokalnie.",
                      style="Panel.Muted.TLabel", wraplength=380, justify="left").pack(anchor="w", pady=(8, 0))

    def _build_actions(self, parent: ttk.Frame) -> None:
        single = theme.panel(parent, "Pojedyncza walka")
        single.border.pack(fill="x", pady=(10, 0))
        grid = ttk.Frame(single, style="Panel.TFrame")
        grid.pack(fill="x")
        grid.columnconfigure(2, weight=1)
        for row, (text, color, variable) in enumerate((("Atak", theme.ATTACKERS, self.attacker_var),
                                                        ("Obrona", theme.DEFENDERS, self.defender_var))):
            swatch = tk.Canvas(grid, width=8, height=8, background=theme.SURFACE, highlightthickness=0)
            swatch.create_rectangle(0, 0, 8, 8, fill=color, outline=color)
            swatch.grid(row=row, column=0, padx=(0, 6), pady=3)
            ttk.Label(grid, text=text, style="Panel.Muted.TLabel", width=7).grid(row=row, column=1, sticky="w")
            combo = ttk.Combobox(grid, textvariable=variable, state="readonly", width=30)
            combo.grid(row=row, column=2, sticky="ew", pady=3)
            if row == 0:
                self.attacker_box = combo
            else:
                self.defender_box = combo
        ttk.Button(grid, text="Zamień", command=self._swap).grid(row=0, column=3, rowspan=2, padx=(8, 0))
        buttons = ttk.Frame(single, style="Panel.TFrame")
        buttons.pack(fill="x", pady=(10, 0))
        self.fight_button = ttk.Button(buttons, text="Walka", style="Primary.TButton", command=self.start_single)
        self.fight_button.pack(side="left", fill="x", expand=True)
        self.replay_button = ttk.Button(buttons, text="Powtórka", command=self._replay_last)
        self.replay_button.pack(side="left", padx=(8, 0), fill="y")
        self.replay_button.state(["disabled"])

        tournament = theme.panel(parent, "Turniej")
        tournament.border.pack(fill="x", pady=(10, 0))
        grid = ttk.Frame(tournament, style="Panel.TFrame")
        grid.pack(fill="x")
        ttk.Label(grid, text="Rundy na parę", style="Panel.Muted.TLabel").pack(side="left")
        ttk.Spinbox(grid, from_=1, to=20, textvariable=self.rounds_var, width=4).pack(side="left", padx=(8, 18))
        ttk.Label(grid, text="Pauza po meczu", style="Panel.Muted.TLabel").pack(side="left")
        ttk.Spinbox(grid, from_=0, to=30, textvariable=self.hold_var, width=4).pack(side="left", padx=(8, 4))
        ttk.Label(grid, text="s", style="Panel.TLabel").pack(side="left")
        ttk.Label(tournament, textvariable=self.summary_var, style="Panel.Muted.TLabel").pack(anchor="w", pady=(8, 0))
        self.tournament_button = ttk.Button(tournament, text="Turniej", style="Primary.TButton",
                                            command=self.start_tournament)
        self.tournament_button.pack(fill="x", pady=(10, 0))
        self.rounds_var.trace_add("write", lambda *_: self._update_summary())

    def _load_defaults(self) -> None:
        config = load_config()
        self.wind_speed_var.set(config.sitl.wind_speed_mps)
        self.wind_dir_var.set(int(config.sitl.wind_direction_deg))
        viz = config.visualization
        self.view_var.set(next(label for label, style, topdown in VIEW_OPTIONS
                               if style == viz.style and (style == "broadcast" or topdown == viz.topdown)))
        self._format_changed()

    # ------------------------------------------------------------------ team list
    def refresh(self) -> None:
        root = Path(self.dir_var.get())
        if root.is_dir():
            for message in extract_zips(root):
                self.log(message)
        else:
            self.log(f"Katalog {root} nie istnieje.", "error")
        self.checks = {k: v for k, v in self.checks.items() if k.startswith("example:")}
        self._reload_list(validate=True)

    def _reload_list(self, validate: bool = False) -> None:
        students = discover_submissions(Path(self.dir_var.get()))
        examples = example_teams() if self.examples_var.get() else []
        self.entries = {e.key: e for e in students + examples}
        self.checked &= set(self.entries)
        for entry in examples:
            self.checks.setdefault(entry.key, SubmissionCheck(True, warnings=[]))
        if validate or any(e.key not in self.checks for e in students):
            for entry in students:
                if entry.key not in self.checks or validate:
                    self.checks[entry.key] = None
                    self.validator.submit(self._validate, entry)
        if not students:
            self.log(f"Brak katalogów drużyn w {self.dir_var.get()} (opis formatu: student_teams/README.md).")
        self._render_list()

    def _validate(self, entry: TeamEntry) -> None:
        self.events.put(("checked", (entry.key, check_submission(entry))))

    def _render_list(self) -> None:
        selected = self.tree.focus()
        self.tree.delete(*self.tree.get_children())
        for row, (key, entry) in enumerate(self.entries.items()):
            check = self.checks.get(key)
            if check is None:
                status, tag = "sprawdzanie…", "pending"
            elif not check.ok:
                status, tag = check.summary(), "error"
            elif entry.kind == "example":
                status, tag = "OK (przykład)", "ok"
            else:
                status, tag = check.summary(), "warn" if check.warnings else "ok"
            tags = (tag, "stripe") if row % 2 else (tag,)
            image = self.box_on if key in self.checked else self.box_off
            self.tree.insert("", "end", iid=key, text="", image=image,
                             values=(entry.label, ", ".join(entry.authors), status), tags=tags)
        if selected in self.entries:
            self.tree.focus(selected)
            self.tree.selection_set(selected)
        labels = [e.label for e in self.entries.values()]
        for box, variable, fallback in ((self.attacker_box, self.attacker_var, 0),
                                        (self.defender_box, self.defender_var, 1)):
            box["values"] = labels
            if variable.get() not in labels:
                variable.set(labels[fallback] if len(labels) > fallback else (labels[0] if labels else ""))
        self._update_summary()

    def _toggle(self, key: str) -> None:
        self.checked.symmetric_difference_update({key})
        self.tree.item(key, image=self.box_on if key in self.checked else self.box_off)
        self._update_summary()

    def _on_tree_click(self, event: tk.Event) -> Optional[str]:
        if self.tree.identify_column(event.x) != "#0" or self.tree.identify_region(event.x, event.y) not in (
                "tree", "cell"):
            return None
        key = self.tree.identify_row(event.y)
        if key:
            self._toggle(key)
        return "break"

    def _on_tree_space(self, _event: tk.Event) -> str:
        key = self.tree.focus()
        if key:
            self._toggle(key)
        return "break"

    def _check_all_ok(self) -> None:
        self.checked = {k for k, c in self.checks.items() if c is not None and c.ok and k in self.entries}
        self._render_list()

    def _uncheck_all(self) -> None:
        self.checked.clear()
        self._render_list()

    def _update_summary(self) -> None:
        count = len(self.checked)
        try:
            rounds = max(int(self.rounds_var.get()), 1)
        except (tk.TclError, ValueError):
            rounds = 1
        matches = count * (count - 1) * rounds
        self.summary_var.set(f"Zaznaczone drużyny: {count},  meczów: {matches}")

    def _show_details(self) -> None:
        key = self.tree.focus()
        if not key:
            return
        entry, check = self.entries[key], self.checks.get(key)
        lines = [entry.label, f"Katalog: {entry.folder}", f"Atak: {entry.attacker}", f"Obrona: {entry.defender}"]
        if entry.authors:
            lines.append("Autorzy: " + ", ".join(entry.authors))
        if check is None:
            lines.append("\nSprawdzanie w toku…")
        else:
            lines.append(f"\nŚredni czas wywołania: {check.mean_ms:.1f} ms, najdłuższy: {check.max_ms:.1f} ms")
            lines += ["\nBŁĘDY:"] + check.errors if check.errors else []
            lines += ["\nUwagi:"] + check.warnings if check.warnings else []
            if check.ok and not check.warnings:
                lines.append("Brak uwag.")
        _text_dialog(self.root, f"Drużyna {entry.label}", "\n".join(lines), self.fonts)

    def _choose_dir(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.dir_var.get(), title="Katalog z drużynami studentów")
        if chosen:
            self.dir_var.set(chosen)
            self.checked.clear()
            self.refresh()

    def _swap(self) -> None:
        attacker, defender = self.attacker_var.get(), self.defender_var.get()
        self.attacker_var.set(defender)
        self.defender_var.set(attacker)

    def _entry_by_label(self, label: str) -> Optional[TeamEntry]:
        return next((e for e in self.entries.values() if e.label == label), None)

    # ------------------------------------------------------------------ settings
    def _base_config(self) -> ArenaConfig:
        return load_config(CONFIG_5V5) if self.format_var.get() == "5v5" else load_config()

    def _config(self) -> ArenaConfig:
        try:
            wind_speed = max(float(self.wind_speed_var.get()), 0.0)
            wind_dir = float(self.wind_dir_var.get()) % 360.0
        except (tk.TclError, ValueError):
            wind_speed, wind_dir = 0.0, 0.0
        return self._base_config().with_overrides(
            sandbox={"isolation": "process"},
            sitl={"wind_speed_mps": wind_speed, "wind_direction_deg": wind_dir},
            visualization=self._view_settings(),
        )

    def _view_settings(self) -> dict[str, Any]:
        _, style, topdown = next(o for o in VIEW_OPTIONS if o[0] == self.view_var.get())
        return {"style": style, "topdown": topdown}

    def _format_changed(self) -> None:
        config = self._base_config()
        sitl = config.sitl
        if sitl.connection_mode == "tcp":
            first = sitl.tcp_base_port
            kind = "TCP"
        else:
            first = sitl.udp_base_port
            kind = "UDP"
        last = first + sitl.port_step * (len(config.all_ids) - 1)
        self.ports_var.set(f"DroneKit: {kind} 127.0.0.1:{first}–{last},  SysID {min(config.all_ids)}–"
                           f"{max(config.all_ids)}")
        self.links = {}
        self.sitl_var.set("Nie sprawdzano.")
        self._draw_chips(config)

    def _backend_changed(self) -> None:
        if self.backend_var.get() == "sitl":
            if TEMPO_OPTIONS[self.tempo_var.get()][2] != 1.0:
                self.tempo_var.set(next(iter(TEMPO_OPTIONS)))
            if not self.links:
                self.probe()

    def _tempo(self) -> tuple[bool, bool, float]:
        visualize, fast, speedup = TEMPO_OPTIONS[self.tempo_var.get()]
        if self.backend_var.get() == "sitl" and speedup != 1.0:
            self.log("SITL działa w czasie rzeczywistym: tempo 2×/4× zmienione na 1×.")
            speedup = 1.0
        return visualize, fast, speedup

    # ------------------------------------------------------------------ SITL drones
    def _draw_chips(self, config: Optional[ArenaConfig] = None) -> None:
        config = config or self._base_config()
        canvas = self.chips
        canvas.delete("all")
        x, size, gap = 1, 28, 6
        for team, ids in (("attackers", config.game.attacker_ids), ("defenders", config.game.defender_ids)):
            color = theme.ATTACKERS if team == "attackers" else theme.DEFENDERS
            for drone_id in ids:
                link = self.links.get(drone_id)
                if link is None:
                    fill, outline, text = theme.SURFACE, theme.BORDER_STRONG, theme.FAINT
                elif link.online and not link.sysid_mismatch:
                    fill, outline, text = color, color, theme.SURFACE
                elif link.online:
                    fill, outline, text = theme.SURFACE, theme.WARN, theme.WARN
                else:  # no answer: greyed out, deliberately not red (red is the attackers' colour)
                    fill, outline, text = theme.WINDOW, theme.BORDER, theme.FAINT
                dash = (3, 2) if link is not None and not link.online else ()
                canvas.create_rectangle(x, 1, x + size, size + 1, fill=fill, outline=outline, width=1, dash=dash)
                canvas.create_text(x + size / 2, size / 2 + 1, text=str(drone_id), fill=text, font=self.fonts["bold"])
                x += size + gap
            x += 2 * gap  # a wider gap between the two teams

    def probe(self, then: Optional[Callable[[], None]] = None) -> None:
        """Checks the SITL drones in the background; ``then`` runs afterwards if the user agrees."""
        if self.probing or (self.worker is not None and self.worker.is_alive()):
            return
        self.probing = True
        self.probe_button.state(["disabled"])
        self.sitl_var.set("Sprawdzam drony…")
        config = self._base_config()

        def work() -> None:
            try:
                links = probe_drones(config)
            except Exception as exc:  # noqa: BLE001 - e.g. pymavlink missing
                self.events.put(("error", f"Sprawdzanie dronów: {type(exc).__name__}: {exc}"))
                links = []
            self.events.put(("probed", (links, then)))

        threading.Thread(target=work, daemon=True, name="sitl-probe").start()

    def _on_probed(self, links: list[DroneLink], then: Optional[Callable[[], None]]) -> None:
        self.probing = False
        self.probe_button.state(["!disabled"])
        if not links:
            self.sitl_var.set("Nie udało się sprawdzić dronów.")
            self._busy(False)
            return
        self.links = {link.drone_id: link for link in links}
        self._draw_chips()
        self.sitl_var.set(probe_summary(links))
        problems = [link for link in links if not link.online or link.sysid_mismatch]
        if self.auto_probe_left and not problems:
            self.auto_probe_left = 0
            self.log("Wszystkie drony SITL odpowiadają.")
        if then is None:
            return
        if not problems:
            then()
            return
        details = "\n".join(link.describe() for link in problems)
        if messagebox.askyesno(
                "ArduPilot SITL",
                f"{probe_summary(links)}.\n\n{details}\n\nUruchom symulatory (przycisk Uruchom albo "
                f"start_arena.sh) dla formatu {self.format_var.get().replace('v', ' vs ')}.\n"
                "Zacząć mimo to? DroneKit będzie czekał na brakujące drony do "
                f"{self._base_config().sitl.connect_timeout_s:.0f} s.", icon="warning"):
            then()
        else:
            self._busy(False)

    def _auto_probe(self) -> None:
        if self.auto_probe_left <= 0:
            return
        self.auto_probe_left -= 1
        if not self.probing and (self.worker is None or not self.worker.is_alive()):
            self.probe()
        self.root.after(AUTO_PROBE_PERIOD_MS, self._auto_probe)

    # ------------------------------------------------------------------ running
    def _ensure_valid(self, entries: list[TeamEntry]) -> Optional[list[TeamEntry]]:
        pending = [e.label for e in entries if self.checks.get(e.key) is None]
        if pending:
            messagebox.showinfo("Arena", "Poczekaj na zakończenie sprawdzania drużyn:\n" + "\n".join(pending))
            return None
        broken = [e for e in entries if not self.checks[e.key].ok]  # type: ignore[union-attr]
        if not broken:
            return entries
        names = "\n".join(f"• {e.label}: {self.checks[e.key].summary()}" for e in broken)  # type: ignore[union-attr]
        if messagebox.askyesno("Drużyny z błędami", f"Te drużyny mają błędy:\n{names}\n\nPominąć je?"):
            return [e for e in entries if e not in broken]
        return entries

    def _busy(self, busy: bool) -> None:
        for button in (self.fight_button, self.tournament_button, self.probe_button):
            button.state(["disabled"] if busy else ["!disabled"])
        self.stop_button.state(["!disabled"] if busy else ["disabled"])
        if not busy and self.last_record is None:
            self.replay_button.state(["disabled"])
        elif not busy:
            self.replay_button.state(["!disabled"])

    def _running(self) -> bool:
        return self.probing or (self.worker is not None and self.worker.is_alive())

    def _with_preflight(self, start: Callable[[], None]) -> None:
        """SITL: check the drones first (a few seconds), kinematic: start at once."""
        if self.backend_var.get() != "sitl":
            start()
            return
        self.auto_probe_left = 0
        self._busy(True)
        self.status_var.set("Sprawdzam drony SITL…")
        self.probe(then=start)

    def start_single(self) -> None:
        if self._running():
            return
        attacker = self._entry_by_label(self.attacker_var.get())
        defender = self._entry_by_label(self.defender_var.get())
        if attacker is None or defender is None:
            messagebox.showwarning("Arena", "Wybierz drużynę atakującą i broniącą.")
            return
        valid = self._ensure_valid([attacker] if attacker == defender else [attacker, defender])
        if valid is None or len(valid) < (1 if attacker == defender else 2):
            return
        args = (attacker, defender, self._config(), self._tempo(), self.backend_var.get())
        self._with_preflight(lambda: self._launch(self._run_single, *args))

    def start_tournament(self) -> None:
        if self._running():
            return
        teams = [self.entries[k] for k in self.entries if k in self.checked]
        if len(teams) < 2:
            messagebox.showwarning("Arena", "Zaznacz co najmniej dwie drużyny.")
            return
        valid = self._ensure_valid(teams)
        if valid is None:
            return
        if len(valid) < 2:
            messagebox.showwarning("Arena", "Zostało mniej niż dwie poprawne drużyny.")
            return
        rounds = max(int(self.rounds_var.get()), 1)
        args = (valid, rounds, self._config(), self._tempo(), self.backend_var.get(), float(self.hold_var.get()))
        self._with_preflight(lambda: self._launch(self._run_tournament, *args))

    def _launch(self, target: Callable[..., None], *args: Any) -> None:
        self.cancel.clear()
        self._busy(True)
        self.worker = threading.Thread(target=self._guard, args=(target, *args), daemon=True)
        self.worker.start()

    def _guard(self, target: Callable[..., None], *args: Any) -> None:
        try:
            target(*args)
        except MatchCancelled:
            self.events.put(("log", "Przerwano."))
        except Exception as exc:  # noqa: BLE001 - report every failure in the GUI
            self.events.put(("error", f"{type(exc).__name__}: {exc}"))
        finally:
            self.events.put(("idle", None))

    def stop(self) -> None:
        self.cancel.set()
        self.status_var.set("Przerywanie…")

    def _run_single(self, attacker: TeamEntry, defender: TeamEntry, config: ArenaConfig,
                    tempo: tuple[bool, bool, float], backend_name: str) -> None:
        visualize, fast, speedup = tempo
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        record = RESULTS_DIR / f"{stamp}_{_safe(attacker.key)}_vs_{_safe(defender.key)}.jsonl"
        title = f"{attacker.label} (atak) vs {defender.label} (obrona)"
        self.events.put(("status", f"Walka: {title}" + ("  –  zamknij okno 3D, aby wrócić" if visualize else "")))
        self.events.put(("progress", (0, 1)))
        if backend_name == "sitl" and config.sitl.wind_speed_mps > 0:
            self.events.put(("log", f"Wiatr w SITL: {config.sitl.wind_speed_mps:.1f} m/s z "
                                    f"{config.sitl.wind_direction_deg:.0f}°"))
        result = run_match(
            config, attacker.attacker, defender.defender, backend_name, fast=fast, visualize=visualize,
            record_path=record, seed=random.randrange(10_000),
            start_jitter_m=START_JITTER_M if backend_name == "kinematic" else 0.0, verbose=False,
            final_hold_s=None, speedup=speedup, cancel=self.cancel,
            on_event=lambda line: self.events.put(("log", line)), title=title,
        )
        self.events.put(("single_done", (attacker, defender, result, record)))

    def _run_tournament(self, teams: list[TeamEntry], rounds: int, config: ArenaConfig,
                        tempo: tuple[bool, bool, float], backend_name: str, hold_s: float) -> None:
        visualize, fast, speedup = tempo
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        record_dir = RESULTS_DIR / f"turniej_{stamp}"
        record_dir.mkdir(parents=True, exist_ok=True)
        records: list[MatchRecord] = []
        visualizer = None
        backend = None
        try:
            if visualize:
                from pipeline.drones_battle.arena_visualizer import VisualizerProcess

                visualizer = VisualizerProcess(config, window_layout_for(config, backend_name), "Turniej")
                visualizer.wait_ready()
            if backend_name == "sitl":
                from pipeline.drones_battle.backends import make_backend

                backend = make_backend("sitl", config)

            def on_start(att: TeamEntry, dfn: TeamEntry, index: int, total: int) -> None:
                self.events.put(("status", f"Mecz {index}/{total}: {att.label} (atak) vs {dfn.label} (obrona)"))
                self.events.put(("progress", (index - 1, total)))

            def on_match(record: MatchRecord, index: int, total: int) -> None:
                records.append(record)
                self.events.put(("match", record))
                self.events.put(("progress", (index, total)))

            standings, pairings = run_tournament(
                config, teams, rounds, START_JITTER_M if backend_name == "kinematic" else 0.0,
                base_seed=random.randrange(10_000), self_play=False, on_start=on_start, on_match=on_match,
                cancel=self.cancel, record_dir=record_dir,
                run_kwargs={
                    "backend_name": backend_name, "fast": fast, "visualize": False, "visualizer": visualizer,
                    "final_hold_s": hold_s if visualize else 0.0, "speedup": speedup, "backend": backend,
                    "on_event": lambda line: self.events.put(("log", "   " + line)),
                },
            )
        finally:
            if visualizer is not None:
                visualizer.close()
            if backend is not None:
                backend.shutdown()
        _save_results(record_dir, teams, standings, pairings, records)
        self.events.put(("tournament_done", (teams, standings, pairings, records, record_dir,
                                             self.cancel.is_set())))

    # ------------------------------------------------------------------ SITL processes
    def _start_sitl(self) -> None:
        if self.sitl_process is not None and self.sitl_process.poll() is None:
            self.log("SITL już się uruchamia albo działa.")
            return
        env = dict(os.environ)
        if self.format_var.get() == "5v5":
            env["ARENA_CONFIG"] = str(CONFIG_5V5)
        script = PACKAGE_DIR / "start_arena.sh"
        try:
            self.sitl_process = subprocess.Popen(
                ["bash", str(script)], cwd=REPO_DIR, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True,
            )
        except OSError as exc:
            self.log(f"Nie udało się uruchomić {script.name}: {exc}", "error")
            return
        threading.Thread(target=self._pipe_output, args=(self.sitl_process,), daemon=True).start()
        self.log(f"Uruchamiam SITL ({self.format_var.get()}). Stan dronów odświeża się co "
                 f"{AUTO_PROBE_PERIOD_MS // 1000} s, aż wszystkie odpowiedzą.")
        self.links = {}
        self._draw_chips()
        self.sitl_var.set("Symulatory startują…")
        self.auto_probe_left = AUTO_PROBE_ATTEMPTS
        self.root.after(AUTO_PROBE_PERIOD_MS, self._auto_probe)

    def _stop_sitl(self) -> None:
        if self._running():
            if not messagebox.askyesno("ArduPilot SITL", "Trwa mecz albo sprawdzanie dronów. Zatrzymać SITL mimo to?"):
                return
        self.auto_probe_left = 0
        subprocess.Popen(["bash", str(PACKAGE_DIR / "stop_arena.sh")], cwd=REPO_DIR)
        self.log("Zatrzymuję SITL.")
        self.links = {}
        self._draw_chips()
        self.sitl_var.set("Zatrzymano.")

    def _pipe_output(self, process: subprocess.Popen[str]) -> None:
        assert process.stdout is not None
        for line in process.stdout:
            self.events.put(("sitl", line.rstrip()))

    # ------------------------------------------------------------------ messages from workers
    def _poll(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                self._handle(kind, payload)
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _handle(self, kind: str, payload: Any) -> None:
        if kind == "log":
            self.log(payload)
        elif kind == "sitl":
            self.log("[SITL] " + payload, "error" if payload.startswith("ERROR") else "sitl")
        elif kind == "status":
            self.status_var.set(payload)
            self.log(payload)
        elif kind == "progress":
            done, total = payload
            self.progress.set(done, total)
        elif kind == "probed":
            self._on_probed(*payload)
        elif kind == "checked":
            key, check = payload
            if key in self.entries:
                self.checks[key] = check
                self._render_list()
                if not check.ok:
                    self.log(f"{self.entries[key].label}: {check.summary()}", "error")
        elif kind == "match":
            record: MatchRecord = payload
            if record.winner == "error":
                self.log(f"   błąd meczu: {record.reason}", "error")
            else:
                attacked = record.winner == "attackers"
                winner = self._label(record.attacker if attacked else record.defender)
                side = "atak" if attacked else "obrona"
                self.log(f"   wygrywa {winner} ({side}), {record.reason}, t = {record.time:.1f} s")
            if record.record_path:
                self.last_record = Path(record.record_path)
        elif kind == "single_done":
            attacker, defender, result, record = payload
            self._report_single(attacker, defender, result, record)
        elif kind == "tournament_done":
            teams, standings, pairings, records, record_dir, cancelled = payload
            self.status_var.set("Turniej przerwany, wyniki częściowe." if cancelled else "Turniej zakończony.")
            ResultsWindow(self.root, teams, standings, pairings, records, record_dir, cancelled)
        elif kind == "error":
            self.status_var.set("Błąd: " + payload.splitlines()[0][:120])
            self.log("BŁĄD: " + payload, "error")
            messagebox.showerror("Arena", payload)
        elif kind == "idle":
            self._busy(False)
            self.progress.set(0, 1)
            if self.status_var.get().startswith(("Walka", "Mecz", "Przerywanie", "Sprawdzam")):
                self.status_var.set("Gotowe.")
            if self.backend_var.get() == "sitl":
                # Drones landed or fly home: show their state again once the worker thread has ended.
                self.root.after(1000, self.probe)

    def _report_single(self, attacker: TeamEntry, defender: TeamEntry, result: MatchResult, record: Path) -> None:
        winner = attacker if result.winner == "attackers" else defender
        role = "atak" if result.winner == "attackers" else "obrona"
        text = f"Wygrywa {winner.label} ({role}): {result.reason.value}, t = {result.time:.1f} s"
        self.status_var.set(text)
        self.log(text + f"   [nagranie: {record.name}]")
        if record.exists():
            self.last_record = record

    def _label(self, key: str) -> str:
        entry = self.entries.get(key)
        return entry.label if entry else key

    def log(self, message: str, tag: str = "") -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{datetime.now():%H:%M:%S}  ", ("time",))
        self.log_text.insert("end", message + "\n", (tag,) if tag else ())
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _replay_last(self) -> None:
        if self.last_record is not None:
            _replay(self.last_record)

    def _open_recording(self) -> None:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        chosen = filedialog.askopenfilename(initialdir=RESULTS_DIR, title="Nagranie meczu",
                                            filetypes=[("Nagrania meczów", "*.jsonl"), ("Wszystkie pliki", "*")])
        if chosen:
            _replay(Path(chosen))

    def _open_results_dir(self) -> None:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        _open_path(RESULTS_DIR)

    def _on_close(self) -> None:
        if self.worker is not None and self.worker.is_alive():
            if not messagebox.askyesno("Arena", "Trwa walka. Przerwać i zamknąć?"):
                return
            self.cancel.set()
            self.worker.join(timeout=10.0)
        self.auto_probe_left = 0
        self.validator.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


class ThinProgress(tk.Canvas):
    """A 4 px progress line (ttk's progress bar cannot be made this thin in every theme)."""

    def __init__(self, master: tk.Misc, width: int = 160, height: int = 4) -> None:
        super().__init__(master, width=width, height=height, background=theme.BORDER, highlightthickness=0,
                         borderwidth=0)
        self._bar = self.create_rectangle(0, 0, 0, height, fill=theme.ACCENT, width=0)
        self._height = height
        self._fraction = 0.0
        self.bind("<Configure>", lambda _e: self._redraw())

    def set(self, done: float, total: float) -> None:
        self._fraction = min(max(done / total, 0.0), 1.0) if total > 0 else 0.0
        self._redraw()

    def _redraw(self) -> None:
        self.coords(self._bar, 0, 0, self.winfo_width() * self._fraction, self._height)


class ResultsWindow:
    """Final standings, attacker win matrix and the list of matches (double-click = replay)."""

    def __init__(self, master: tk.Misc, teams: list[TeamEntry], standings: list[Standing],
                 pairings: dict[tuple[str, str], PairingStats], records: list[MatchRecord], record_dir: Path,
                 cancelled: bool) -> None:
        self.labels = {t.key: t.label for t in teams}
        self.records = records
        self.window = tk.Toplevel(master, background=theme.WINDOW)
        self.window.title("Wyniki turnieju" + (" (przerwany)" if cancelled else ""))
        self.window.geometry("1000x720")
        self.record_dir = record_dir

        header = ttk.Frame(self.window, padding=(16, 14, 16, 0))
        header.pack(fill="x")
        played = sum(1 for r in records if r.winner != "error")
        ttk.Label(header, text="Wyniki turnieju", style="Title.TLabel").pack(side="left")
        note = f"rozegrane mecze: {played}" + (",  turniej przerwany" if cancelled else "")
        ttk.Label(header, text=note, style="Muted.TLabel").pack(side="left", padx=(10, 0), pady=(6, 0))
        ttk.Button(header, text="Otwórz katalog wyników", command=lambda: _open_path(record_dir)).pack(side="right")

        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=16, pady=12)

        table = ttk.Frame(notebook, style="Panel.TFrame", padding=10)
        notebook.add(table, text="Tabela")
        columns = ("place", "team", "points", "attacks", "defences", "attack_time")
        tree = ttk.Treeview(table, columns=columns, show="headings")
        for column, title, width in (("place", "#", 40), ("team", "Drużyna", 320), ("points", "Punkty", 80),
                                     ("attacks", "Wygrane ataki", 120), ("defences", "Wygrane obrony", 120),
                                     ("attack_time", "Śr. czas wygranego ataku", 180)):
            tree.heading(column, text=title, anchor="w" if column == "team" else "center")
            tree.column(column, width=width, anchor="w" if column == "team" else "center")
        tree.tag_configure("first", font=theme_font(master, "bold"))
        tree.tag_configure("stripe", background=theme.STRIPE)
        for place, s in enumerate(standings, start=1):
            mean_attack = f"{s.attack_time / s.attacks_won:.1f} s" if s.attacks_won else "–"
            tags = ("first",) if place == 1 else ()
            tags += ("stripe",) if place % 2 == 0 else ()
            tree.insert("", "end", values=(place, self.labels.get(s.team, s.team), s.points,
                                           f"{s.attacks_won}/{s.attacks_played}",
                                           f"{s.defences_won}/{s.defences_played}", mean_attack), tags=tags)
        tree.pack(fill="both", expand=True)
        ttk.Label(table, text="3 pkt za każdy wygrany mecz (w ataku lub w obronie). Remis punktowy rozstrzyga "
                              "krótszy łączny czas wygranych ataków, potem dłuższe przetrwanie przegranych obron.",
                  wraplength=900, style="Panel.Muted.TLabel").pack(anchor="w", pady=(8, 0))

        matrix = ttk.Frame(notebook, style="Panel.TFrame", padding=10)
        notebook.add(matrix, text="Macierz wyników")
        order = [s.team for s in standings]
        matrix_tree = ttk.Treeview(matrix, columns=["attacker"] + order, show="headings")
        matrix_tree.heading("attacker", text="Atak ↓   Obrona →", anchor="w")
        matrix_tree.column("attacker", width=220, anchor="w")
        for key in order:
            matrix_tree.heading(key, text=self.labels.get(key, key))
            matrix_tree.column(key, width=110, anchor="center")
        for row, attacker in enumerate(order):
            cells = []
            for defender in order:
                stats = pairings.get((attacker, defender))
                cells.append("–" if stats is None else f"{stats.attacker_wins}/{stats.matches}")
            matrix_tree.insert("", "end", values=[self.labels.get(attacker, attacker)] + cells,
                               tags=("stripe",) if row % 2 else ())
        matrix_tree.tag_configure("stripe", background=theme.STRIPE)
        matrix_tree.pack(fill="both", expand=True)
        ttk.Label(matrix, text="Komórka = ile meczów wygrał atak drużyny z wiersza przeciw obronie drużyny z kolumny.",
                  style="Panel.Muted.TLabel").pack(anchor="w", pady=(8, 0))

        matches = ttk.Frame(notebook, style="Panel.TFrame", padding=10)
        notebook.add(matches, text="Mecze")
        ttk.Label(matches, text="Dwuklik otwiera powtórkę meczu.", style="Panel.Muted.TLabel").pack(
            anchor="w", pady=(0, 8))
        holder = ttk.Frame(matches, style="Panel.TFrame")
        holder.pack(fill="both", expand=True)
        columns = ("n", "attacker", "defender", "round", "winner", "reason", "time")
        self.match_tree = ttk.Treeview(holder, columns=columns, show="headings")
        for column, title, width in (("n", "#", 40), ("attacker", "Atak", 220), ("defender", "Obrona", 220),
                                     ("round", "Runda", 60), ("winner", "Wygrywa", 160),
                                     ("reason", "Powód", 180), ("time", "Czas", 70)):
            left = column in ("attacker", "defender", "winner")
            self.match_tree.heading(column, text=title, anchor="w" if left else "center")
            self.match_tree.column(column, width=width, anchor="w" if left else "center")
        self.match_tree.tag_configure("error", foreground=theme.ERROR)
        self.match_tree.tag_configure("stripe", background=theme.STRIPE)
        for row, record in enumerate(records):
            tags: tuple[str, ...] = ("stripe",) if row % 2 else ()
            if record.winner == "error":
                winner = "błąd"
                tags += ("error",)
            else:
                winner_key = record.attacker if record.winner == "attackers" else record.defender
                role = "atak" if record.winner == "attackers" else "obrona"
                winner = f"{self.labels.get(winner_key, winner_key)} ({role})"
            self.match_tree.insert("", "end", iid=str(record.number), tags=tags, values=(
                record.number, self.labels.get(record.attacker, record.attacker),
                self.labels.get(record.defender, record.defender), record.round + 1, winner, record.reason,
                f"{record.time:.1f} s"))
        self.match_tree.bind("<Double-1>", self._replay)
        scroll = ttk.Scrollbar(holder, orient="vertical", command=self.match_tree.yview)
        self.match_tree.configure(yscrollcommand=scroll.set)
        self.match_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.window.lift()
        self.window.focus_force()

    def _replay(self, _event: tk.Event) -> None:
        selected = self.match_tree.focus()
        record = next((r for r in self.records if str(r.number) == selected), None)
        if record is None or not record.record_path or not Path(record.record_path).exists():
            return
        _replay(Path(record.record_path))


# ---------------------------------------------------------------------- helpers
def theme_font(master: tk.Misc, name: str) -> Any:
    """Font tuple of the current theme (the main window stores them, other windows ask here)."""
    app_fonts = getattr(master.winfo_toplevel(), "_arena_fonts", None)
    if app_fonts:
        return app_fonts[name]
    return ("TkDefaultFont", 10, "bold") if name == "bold" else ("TkDefaultFont", 10)


def _replay(path: Path) -> None:
    subprocess.Popen([sys.executable, "-m", "pipeline.drones_battle.replay", str(path)], cwd=REPO_DIR)


def _save_results(record_dir: Path, teams: list[TeamEntry], standings: list[Standing],
                  pairings: dict[tuple[str, str], PairingStats], records: list[MatchRecord]) -> None:
    labels = {t.key: t.label for t in teams}
    relabelled = [Standing(labels.get(s.team, s.team), s.points, s.attacks_won, s.attacks_played, s.defences_won,
                           s.defences_played, s.attack_time, s.defence_time) for s in standings]
    relabelled_pairs = {(labels.get(a, a), labels.get(d, d)): v for (a, d), v in pairings.items()}
    (record_dir / "wyniki.md").write_text(format_report(relabelled, relabelled_pairs) + "\n", encoding="utf-8")
    with (record_dir / "tabela.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["miejsce", "druzyna", "punkty", "wygrane_ataki", "ataki", "wygrane_obrony", "obrony"])
        for place, s in enumerate(relabelled, start=1):
            writer.writerow([place, s.team, s.points, s.attacks_won, s.attacks_played, s.defences_won,
                             s.defences_played])
    with (record_dir / "mecze.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["nr", "atak", "obrona", "runda", "zwyciezca", "powod", "czas_s", "nagranie"])
        for r in records:
            writer.writerow([r.number, labels.get(r.attacker, r.attacker), labels.get(r.defender, r.defender),
                             r.round + 1, r.winner, r.reason, f"{r.time:.1f}", r.record_path or ""])


def _text_dialog(master: tk.Misc, title: str, text: str, fonts: dict[str, Any]) -> None:
    dialog = tk.Toplevel(master, background=theme.WINDOW)
    dialog.title(title)
    dialog.geometry("760x420")
    box = theme.panel(dialog, padding=10)
    box.border.pack(fill="both", expand=True, padx=12, pady=(12, 8))
    widget = tk.Text(box, wrap="word", font=fonts["mono"], background=theme.SURFACE, foreground=theme.TEXT,
                     relief="flat", borderwidth=0, highlightthickness=0)
    widget.insert("1.0", text)
    widget.configure(state="disabled")
    widget.pack(fill="both", expand=True)
    ttk.Button(dialog, text="Zamknij", command=dialog.destroy).pack(anchor="e", padx=12, pady=(0, 12))


def _open_path(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def _safe(text: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in text)


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Drone battle arena GUI.")
    parser.add_argument("--dir", default=str(DEFAULT_SUBMISSIONS_DIR), help="folder with student team folders")
    args = parser.parse_args(argv)
    root = tk.Tk()
    ArenaApp(root, Path(args.dir))
    root.mainloop()


if __name__ == "__main__":
    main()
