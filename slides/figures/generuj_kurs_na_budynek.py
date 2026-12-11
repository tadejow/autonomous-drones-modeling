"""Rysunek do slajdu "Kamera zawsze na budynek" (Misja 6, inspekcja helisą).

Lewy panel: helisa wokół budynku, strzałki = kierunek kamery (do osi budynku).
Prawy panel: widok z góry, kąt kursu psi = atan2(y_B - y, x_B - x) = t + 180 st.
Uruchom: python slides/figures/generuj_kurs_na_budynek.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Arc, Rectangle

KATALOG = Path(__file__).resolve().parent
NIEBIESKI = "#2b4f74"
POMARANCZ = "#d9822b"
SZARY = "#8a8a8a"
R, C = 22.0, 16.0 / (4 * np.pi)   # promień 22 m, dwa okrążenia od 0 do 16 m


def budynek_3d(ax, a=8.0, h=14.0):
    xs = [-a, a, a, -a, -a]
    ys = [-a, -a, a, a, -a]
    ax.plot(xs, ys, [0] * 5, color="black", linewidth=1)
    ax.plot(xs, ys, [h] * 5, color="black", linewidth=1)
    for x, y in zip(xs[:4], ys[:4]):
        ax.plot([x, x], [y, y], [0, h], color="black", linewidth=1)


def main():
    fig = plt.figure(figsize=(10, 4.6), dpi=200)

    # --- helisa 3D ---
    ax = fig.add_subplot(1, 2, 1, projection="3d")
    t = np.linspace(0, 4 * np.pi, 400)
    ax.plot(R * np.cos(t), R * np.sin(t), C * t, color=NIEBIESKI, linewidth=2)
    budynek_3d(ax)
    for tk in np.arange(0, 4 * np.pi, np.pi / 4):
        x, y, z = R * np.cos(tk), R * np.sin(tk), C * tk
        ax.quiver(x, y, z, -0.45 * x, -0.45 * y, 0, color=POMARANCZ, linewidth=1.6, arrow_length_ratio=0.3)
        ax.scatter(x, y, z, color=NIEBIESKI, s=14, depthshade=False)
    ax.set_title("Helisa: $x=r\\cos t,\\ y=r\\sin t,\\ z=c\\,t$", fontsize=11)
    ax.set_xticks([]); ax.set_yticks([]); ax.set_zticks([0, 8, 16])
    ax.set_zlabel("wysokość (m)")
    ax.view_init(elev=22, azim=-55)

    # --- widok z góry ---
    ax2 = fig.add_subplot(1, 2, 2)
    ax2.add_patch(Rectangle((-8, -8), 16, 16, facecolor="#e6e6e6", edgecolor="black"))
    ax2.text(0, 0, "B", ha="center", va="center", fontsize=14, fontweight="bold")
    tt = np.linspace(0, 2 * np.pi, 200)
    ax2.plot(R * np.cos(tt), R * np.sin(tt), color=NIEBIESKI, linewidth=1.5, linestyle="--")
    for tk in np.arange(0, 2 * np.pi, np.pi / 6):
        x, y = R * np.cos(tk), R * np.sin(tk)
        ax2.annotate("", xy=(0.62 * x, 0.62 * y), xytext=(x, y),
                     arrowprops=dict(arrowstyle="-|>", color=POMARANCZ, lw=1.6))
        ax2.plot(x, y, "o", color=NIEBIESKI, markersize=4)
    # wyróżniony dron pod kątem t = 50 st.
    tk = np.radians(50)
    x, y = R * np.cos(tk), R * np.sin(tk)
    ax2.plot([0, x], [0, y], color=SZARY, linewidth=1)
    ax2.plot(x, y, "o", color=NIEBIESKI, markersize=9)
    ax2.plot([0, R + 3], [0, 0], color=SZARY, linewidth=1, linestyle=":")
    ax2.add_patch(Arc((0, 0), 28, 28, theta1=0, theta2=50, color=NIEBIESKI, lw=1.5))
    ax2.text(14.5, 6.0, "$t$", fontsize=14, color=NIEBIESKI)
    ax2.annotate("", xy=(0.62 * x, 0.62 * y), xytext=(x, y), arrowprops=dict(arrowstyle="-|>", color=POMARANCZ, lw=2.2))
    ax2.plot([x, x + 9], [y, y], color=SZARY, linewidth=1, linestyle=":")
    ax2.add_patch(Arc((x, y), 9, 9, theta1=0, theta2=230, color=POMARANCZ, lw=1.5))
    ax2.text(x + 1.5, y + 5.2, "$\\psi = t + 180^\\circ$", fontsize=12, color=POMARANCZ)
    ax2.text(x + 2, y - 2.5, "dron", fontsize=10, color=NIEBIESKI)
    ax2.set_aspect("equal")
    ax2.set_xlim(-28, 34); ax2.set_ylim(-27, 31)
    ax2.set_xticks([]); ax2.set_yticks([])
    for s in ax2.spines.values():
        s.set_color("#cccccc")
    ax2.set_title("Z góry: strzałka = kierunek kamery", fontsize=11)

    fig.tight_layout()
    fig.savefig(KATALOG / "10_rys_kurs_na_budynek.png")
    plt.close(fig)
    print("Zapisano 10_rys_kurs_na_budynek.png")


if __name__ == "__main__":
    main()
