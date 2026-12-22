"""Rysunki do opisu projektu „Arena Dronów” (KPTLD).

Uruchomienie z katalogu głównego repozytorium:
    python kurs/KPTLD_26_27/projekt/rysunki_arena/generuj_rysunki.py
Rysunek 3 korzysta z nagrania meczu ``mecz_hunters_vs_tricksters.jsonl`` leżącego obok.
"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

HERE = Path(__file__).resolve().parent

# Paleta areny (pipeline/drones_battle/palette.py): brąz, musztarda, oliwka, terakota.
CREAM = "#f5f1e8"
PAPER = "#fffdf8"
INK = "#2f2418"
MUTED = "#8a7a66"
GRID = "#e4dccb"
BROWN = "#6b4a2b"
OCHRE = "#d9a62e"
GREEN = "#4f7a3a"
LIGHT_GREEN = "#a9c48e"
LIGHT_OCHRE = "#f1dc9c"
ATTACK = "#b5562a"   # atakujący: terakota (jak w arenie)
DEFEND = "#4f7a3a"   # obrońcy: oliwka (jak w arenie)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "text.color": INK,
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "figure.facecolor": PAPER,
    "axes.facecolor": PAPER,
    "savefig.facecolor": PAPER,
})


def save(fig, name):
    fig.savefig(HERE / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


def rys1_arena():
    """Widok areny z góry: geofence, baza, cel, strefa anty-campingowa, starty."""
    fig, ax = plt.subplots(figsize=(6.4, 7.6))
    ax.add_patch(Rectangle((-60, -40), 120, 300, fc=CREAM, ec=BROWN, lw=1.6))
    ax.add_patch(Rectangle((-55, -35), 110, 290, fc="none", ec=BROWN, lw=0.8, ls=(0, (4, 3)), alpha=0.6))
    for y in range(-40, 261, 20):
        ax.plot([-60, 60], [y, y], color=GRID, lw=0.6, zorder=0)
    for x in range(-60, 61, 20):
        ax.plot([x, x], [-40, 260], color=GRID, lw=0.6, zorder=0)
    ax.add_patch(Circle((0, 0), 8, fc=LIGHT_OCHRE, ec=OCHRE, lw=1.2, alpha=0.9))
    ax.add_patch(Circle((0, 0), 5, fc="none", ec=BROWN, lw=1.4))
    ax.plot(0, 0, marker="*", ms=13, color=OCHRE, mec=BROWN, zorder=5)
    for i, x in enumerate((-20, 0, 20)):
        ax.plot(x, 200, "^", ms=11, color=ATTACK, mec=INK, mew=0.6, zorder=5)
        ax.text(x, 207, str(i + 1), ha="center", fontsize=9, color=ATTACK, weight="bold")
        ax.plot(x, 0, "o", ms=10, color=DEFEND, mec=INK, mew=0.6, zorder=6, alpha=0.9)
        ax.text(x + (5 if x >= 0 else -5), -10, str(i + 4), ha="center", fontsize=9,
                color=DEFEND, weight="bold")
    ax.annotate("", xy=(-45, 0), xytext=(-45, 200), arrowprops=dict(arrowstyle="<->", color=MUTED, lw=1))
    ax.text(-42, 100, "200 m", ha="left", rotation=90, va="center", color=MUTED)
    ax.annotate("", xy=(-20, 216), xytext=(0, 216), arrowprops=dict(arrowstyle="<->", color=MUTED, lw=1))
    ax.text(-10, 220, "20 m", ha="center", color=MUTED, fontsize=9)
    ax.annotate("cel: kula r = 5 m,\n10 m nad bazą", xy=(3.5, 3.5), xytext=(18, 38), fontsize=9,
                arrowprops=dict(arrowstyle="-", color=BROWN, lw=0.8), color=BROWN)
    ax.annotate("strefa 8 m: obrońca\nnie zestrzeliwuje", xy=(-6, -5.5), xytext=(-53, -31), fontsize=9,
                arrowprops=dict(arrowstyle="-", color=OCHRE, lw=0.8), color="#8f6a0a")
    ax.text(0, 232, "ATAKUJĄCY startują na północy", ha="center", color=ATTACK, weight="bold", fontsize=10)
    ax.text(0, 26, "OBROŃCY startują przy bazie", ha="center", color=DEFEND, weight="bold", fontsize=10)
    ax.text(57, 257, "granica areny (miękka ściana)", ha="right", va="top", color=BROWN, fontsize=8.5)
    ax.set_xlim(-64, 64)
    ax.set_ylim(-44, 264)
    ax.set_aspect("equal")
    ax.set_xlabel("E [m]  (wschód)")
    ax.set_ylabel("N [m]  (północ)")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "rys1_arena.png")


def rys2_tick():
    """Oś czasu: jeden krok trwa 100 ms, strategia ma 30 ms."""
    fig, ax = plt.subplots(figsize=(8.6, 3.0))
    ax.set_xlim(-40, 305)
    ax.set_ylim(-1.9, 2.4)
    ax.axis("off")
    for t0 in (0, 100, 200, 300):
        ax.plot([t0, t0], [-1.7, 1.9], color=MUTED, lw=0.8, ls=(0, (2, 2)))
        ax.text(t0, 2.08, f"{t0} ms", ha="center", color=MUTED, fontsize=9)
    cases = [(0, 12, GREEN, "12 ms: OK"), (100, 24, GREEN, "24 ms: OK"), (200, 55, ATTACK, "55 ms: za długo")]
    for t0, dur, color, label in cases:
        ax.add_patch(Rectangle((t0 + 1, 1.0), 30, 0.55, fc=LIGHT_OCHRE, ec=OCHRE, lw=1))
        ax.text(t0 + 16, 1.27, "30 ms", ha="center", va="center", fontsize=8, color="#7a5a08")
        ax.add_patch(Rectangle((t0 + 1, 0.2), dur, 0.55, fc=color, ec="none", alpha=0.85))
        ax.text(t0 + 3 + dur, 0.47, " " + label, va="center", fontsize=9, color=color, weight="bold")
    notes = [(2, "komendy gotowe,\ndrony lecą według nich", INK),
             (102, "komendy gotowe,\ndrony lecą według nich", INK),
             (202, "arena nie czeka: drony lecą\nwedług komend z kroku 100 ms", ATTACK)]
    for x, text, color in notes:
        ax.text(x, -0.15, text, fontsize=8.3, color=color, va="top", linespacing=1.3)
    ax.text(-6, 1.27, "limit", ha="right", va="center", fontsize=9, color=MUTED)
    ax.text(-6, 0.47, "Twój kod", ha="right", va="center", fontsize=9, color=MUTED)
    save(fig, "rys2_krok_30ms.png")


def rys3_pamiec():
    """Pamięć ostatnich kroków: ślad przeciwnika z nagranego meczu i predykcja."""
    frames = [json.loads(l) for l in (HERE / "mecz_hunters_vs_tricksters.jsonl").read_text().splitlines()]
    frames = [f for f in frames if f.get("type") == "frame"]
    by_t = {round(f["t"], 1): f for f in frames}
    now = 18.0
    idx = [round(now - 0.1 * k, 1) for k in range(20, 0, -1)]
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.4), gridspec_kw={"width_ratios": [1.25, 1]})
    ax = axes[0]
    for did in ("1", "2", "3", "4", "5", "6"):
        pts = [by_t[t]["drones"][did]["pos"] for t in sorted(by_t) if t <= now]
        team = by_t[now]["drones"][did]["team"]
        color = ATTACK if team == "attackers" else DEFEND
        ax.plot([p[1] for p in pts], [p[0] for p in pts], color=color, lw=0.8, alpha=0.25)
        hist = [by_t[t]["drones"][did]["pos"] for t in idx if t in by_t]
        ax.scatter([p[1] for p in hist], [p[0] for p in hist], s=16, color=color,
                   alpha=[0.2 + 0.8 * k / len(hist) for k in range(len(hist))], lw=0)
        cur = by_t[now]["drones"][did]
        ax.plot(cur["pos"][1], cur["pos"][0], "^" if team == "attackers" else "o", ms=9, color=color,
                mec=INK, mew=0.6)
        ax.annotate("", xy=(cur["pos"][1] + cur["vel"][1] * 0.8, cur["pos"][0] + cur["vel"][0] * 0.8),
                    xytext=(cur["pos"][1], cur["pos"][0]),
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=1.3))
    ax.plot(0, 0, marker="*", ms=13, color=OCHRE, mec=BROWN)
    ax.set_aspect("equal")
    live = [d["pos"] for d in by_t[now]["drones"].values()]
    cn = sum(p[0] for p in live) / len(live)
    ax.set_xlim(-32, 32)
    ax.set_ylim(cn - 34, cn + 40)
    ax.set_xlabel("E [m]")
    ax.set_ylabel("N [m]")
    ax.set_title(f"t = {now:.0f} s: kropki = game[\"history\"] (20 kroków, 2 s)", fontsize=9.5, color=INK)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    ax = axes[1]
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    items = [
        ("prędkość teraz", "enemy_team[i][\"vel\"]", "dokąd leci w tej chwili"),
        ("pamięć 2 s", "game[\"history\"]", "skręca? przyspiesza? zawraca?"),
        ("Twoja strategia", "compute_commands(...)", "przewiduje i wybiera kurs"),
    ]
    for k, (head, code, desc) in enumerate(items):
        y = 8.2 - 3.0 * k
        ax.add_patch(FancyBboxPatch((0.3, y - 1.05), 9.4, 2.1, boxstyle="round,pad=0.05,rounding_size=0.3",
                                    fc=CREAM, ec=[LIGHT_GREEN, OCHRE, BROWN][k], lw=1.4))
        ax.text(0.8, y + 0.45, head, weight="bold", fontsize=10, color=[GREEN, "#8f6a0a", BROWN][k])
        ax.text(0.8, y - 0.15, code, family="DejaVu Sans Mono", fontsize=8.5, color=INK)
        ax.text(0.8, y - 0.7, desc, fontsize=8.5, color=MUTED)
        if k < 2:
            ax.annotate("", xy=(5, y - 1.35), xytext=(5, y - 1.05),
                        arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1))
    save(fig, "rys3_pamiec.png")


def rys4_kroki():
    """Droga od klonu repozytorium do zgłoszenia."""
    steps = [
        ("Klon\nrepo", "git clone"),
        ("Kopia\nszablonu", "student_teams/\n<indeks>/"),
        ("Strategia", "attacker.py\ndefender.py"),
        ("Walidator", "core.\nsubmissions"),
        ("Mecz\nz botem", "podgląd 3D"),
        ("Turniej\nz botami", "--vs-bots"),
        ("Zgłoszenie", "<indeks>.zip"),
    ]
    w, gap = 1.25, 0.28
    fig, ax = plt.subplots(figsize=(9.6, 2.9))
    ax.axis("off")
    ax.set_xlim(-0.05, len(steps) * (w + gap))
    ax.set_ylim(-0.45, 2.35)
    colors = [BROWN, BROWN, OCHRE, GREEN, GREEN, GREEN, BROWN]
    for k, (head, sub) in enumerate(steps):
        x = k * (w + gap)
        ax.add_patch(FancyBboxPatch((x, 0.2), w, 1.75, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    fc=CREAM, ec=colors[k], lw=1.4))
        ax.add_patch(Circle((x + w / 2, 1.95), 0.19, fc=colors[k], ec="none", zorder=3))
        ax.text(x + w / 2, 1.95, str(k + 1), ha="center", va="center", color="white", weight="bold",
                fontsize=10, zorder=4)
        ax.text(x + w / 2, 1.3, head, ha="center", va="center", fontsize=9, weight="bold", linespacing=1.15)
        ax.text(x + w / 2, 0.6, sub, ha="center", va="center", fontsize=7.0, color=MUTED,
                family="DejaVu Sans Mono", linespacing=1.15)
        if k < len(steps) - 1:
            ax.add_patch(FancyArrowPatch((x + w + 0.03, 1.08), (x + w + gap - 0.03, 1.08), arrowstyle="-|>",
                                         mutation_scale=10, color=MUTED, lw=1))
    x2, x6 = 2 * (w + gap) + w / 2, 5 * (w + gap) + w / 2
    ax.annotate("", xy=(x2, 0.17), xytext=(x6, 0.17),
                arrowprops=dict(arrowstyle="-|>", color=OCHRE, lw=1.3, connectionstyle="arc3,rad=-0.2"))
    ax.text((x2 + x6) / 2, -0.38, "poprawiaj i powtarzaj", ha="center", color="#8f6a0a",
            fontsize=9, style="italic")
    save(fig, "rys4_droga.png")


if __name__ == "__main__":
    rys1_arena()
    rys2_tick()
    rys3_pamiec()
    rys4_kroki()
    print("Zapisano rysunki w", HERE)
