"""Statyczne rysunki zastępcze dla opcjonalnych slotów GIF (00_start, 00_serce).

Używane przez \\gifslot w main_licealisci.tex, gdy nie ma nagrania gifs/<nazwa>.gif.
Uruchom: python slides/figures/zastepcze/generuj.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

KATALOG = Path(__file__).resolve().parent
NIEBIESKI = "#2b4f74"
SZARY = "#8a8a8a"


def start():
    """Start na 10 m i lot po kwadracie 45 m (01_start.py / 02_trajectory.py)."""
    L, H = 45.0, 10.0
    trasa = np.array([(0, 0, 0), (0, 0, H), (L, 0, H), (L, L, H), (0, L, H), (0, 0, H), (0, 0, 0)])
    fig = plt.figure(figsize=(6.4, 4.4), dpi=200)
    ax = fig.add_subplot(111, projection="3d")
    ax.plot(trasa[:, 1], trasa[:, 0], trasa[:, 2], color=NIEBIESKI, linewidth=2.5)
    for i, (n, e, z) in enumerate(trasa[2:6], start=1):
        ax.scatter(e, n, z, color="orange", edgecolors="black", s=60, depthshade=False)
        ax.text(e, n, z + 1.5, f"P{i}", fontsize=11, fontweight="bold")
    ax.scatter(0, 0, 0, color="black", marker="s", s=60, depthshade=False)
    ax.text(0, 0, -3, "start", fontsize=10)
    ax.text(-4, 0, H / 2, "10 m w górę", fontsize=9, color=SZARY)
    ax.set_xlabel("Wschód (m)")
    ax.set_ylabel("Północ (m)")
    ax.set_zlabel("Wysokość (m)")
    ax.set_zlim(0, 20)
    ax.view_init(elev=28, azim=-60)
    ax.set_title("Start i lot po kwadracie 45 m × 45 m", fontsize=12)
    fig.tight_layout()
    fig.savefig(KATALOG / "00_start.png")
    plt.close(fig)


def serce():
    """Trzy krzywe parametryczne z 03_parametric_shapes.py, z zaznaczonymi waypointami."""
    t_gl = np.linspace(0, 2 * np.pi, 400)
    t_wp = np.linspace(0, 2 * np.pi, 20, endpoint=False)
    krzywe = [
        ("Okrąg", r"$x=r\cos t,\ y=r\sin t$", lambda t: (15 * np.cos(t), 15 * np.sin(t))),
        ("Ósemka", r"$x=\sin t,\ y=\sin t\cos t$", lambda t: (15 * np.sin(t), 15 * np.sin(t) * np.cos(t))),
        ("Serce", r"$x=16\sin^3 t,\ y=13\cos t-\dots$",
         lambda t: (16 * np.sin(t) ** 3, 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))),
    ]
    fig, osie = plt.subplots(1, 3, figsize=(9, 3.4), dpi=200)
    for ax, (nazwa, wzor, f) in zip(osie, krzywe):
        x, y = f(t_gl)
        ax.plot(x, y, color=NIEBIESKI, linewidth=2)
        xw, yw = f(t_wp)
        ax.scatter(xw, yw, color="orange", edgecolors="black", s=22, zorder=3)
        ax.set_aspect("equal")
        ax.set_title(nazwa, fontsize=12, fontweight="bold")
        ax.set_xlabel(wzor, fontsize=10)
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_color("#cccccc")
    fig.suptitle("Pomarańczowe kropki = 20 waypointów wysłanych do drona", fontsize=10, color=SZARY, y=0.04)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(KATALOG / "00_serce.png")
    plt.close(fig)


if __name__ == "__main__":
    start()
    serce()
    print("Zapisano 00_start.png i 00_serce.png w", KATALOG)
