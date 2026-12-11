"""Rysunek do Misji 4: kosiarka po kwadracie opisanym vs kosiarka przycięta do wielokąta.

Wielokąt i szerokość pasa jak w labs/03_misje_autonomiczne/07_a_polygon_search.py.
Uruchom: python slides/figures/generuj_wielokat_vs_kwadrat.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as Wielokat, Rectangle

KATALOG = Path(__file__).resolve().parent
POLE = [(120.0, -40.0), (110.0, 100.0), (-30.0, 110.0), (-40.0, -30.0)]  # (North, East)
PAS = 15.0
NIEBIESKI, CZERWONY, ZIELONY = "#2b4f74", "#c0392b", "#5a8f3c"


def przeciecia(n):
    wynik = []
    for i in range(len(POLE)):
        (n1, e1), (n2, e2) = POLE[i], POLE[(i + 1) % len(POLE)]
        if (n1 <= n < n2) or (n2 <= n < n1):
            wynik.append(e1 + (e2 - e1) * (n - n1) / (n2 - n1))   # Tales
    return sorted(wynik)


def trasa(przyciete):
    ns = [p[0] for p in POLE]
    es = [p[1] for p in POLE]
    punkty, n, kierunek = [], min(ns) + PAS / 2, 1
    while n <= max(ns):
        x = przeciecia(n)
        if len(x) >= 2:
            lewy, prawy = (x[0], x[-1]) if przyciete else (min(es), max(es))
            para = [(n, lewy), (n, prawy)]
            punkty += para if kierunek == 1 else para[::-1]
            kierunek *= -1
        n += PAS
    return punkty


def dlugosc(pkt):
    return sum(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(pkt, pkt[1:]))


def pole_wielokata():
    s = 0.0
    for i in range(len(POLE)):
        (n1, e1), (n2, e2) = POLE[i], POLE[(i + 1) % len(POLE)]
        s += e1 * n2 - e2 * n1
    return abs(s) / 2


def main():
    glupia, sprytna = trasa(False), trasa(True)
    ns = [p[0] for p in POLE]
    es = [p[1] for p in POLE]
    pole_kw = (max(ns) - min(ns)) * (max(es) - min(es))
    pole_w = pole_wielokata()
    dl_g, dl_s = dlugosc(glupia), dlugosc(sprytna)
    print(f"kwadrat {pole_kw:.0f} m2, wielokat {pole_w:.0f} m2, poza polem {pole_kw - pole_w:.0f} m2")
    print(f"trasa glupia {dl_g:.0f} m, sprytna {dl_s:.0f} m, zysk {100 * (1 - dl_s / dl_g):.1f}%")

    fig, osie = plt.subplots(1, 2, figsize=(10, 4.6), dpi=200)
    for ax, pkt, tytul in [(osie[0], glupia, f"„Głupio”: prostokąt opisany\n{dl_g:.0f} m lotu"),
                           (osie[1], sprytna, f"Sprytnie: przycięte do pola\n{dl_s:.0f} m lotu")]:
        if pkt is glupia:
            ax.add_patch(Rectangle((min(es), min(ns)), max(es) - min(es), max(ns) - min(ns),
                                   facecolor="#f3d3cf", edgecolor=CZERWONY, linestyle="--", linewidth=1))
        ax.add_patch(Wielokat([(e, n) for n, e in POLE], closed=True, facecolor="#e3efd9",
                              edgecolor=ZIELONY, linewidth=2))
        ax.plot([p[1] for p in pkt], [p[0] for p in pkt], color=NIEBIESKI, linewidth=1.8)
        ax.plot(pkt[0][1], pkt[0][0], "o", color=NIEBIESKI, markersize=6)
        ax.set_title(tytul, fontsize=12)
        ax.set_aspect("equal")
        ax.set_xlim(-50, 120); ax.set_ylim(-50, 130)
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(False)
    osie[0].text(35, -48, "czerwone = lot nad niczym", ha="center", fontsize=10, color=CZERWONY)
    fig.tight_layout()
    fig.savefig(KATALOG / "08_rys_wielokat_vs_kwadrat.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
