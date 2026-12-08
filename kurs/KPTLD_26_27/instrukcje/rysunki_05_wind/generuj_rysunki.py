"""Rysunki poglądowe do KPTLD_05_WIND (teoria zawisu w wietrze)."""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, Arc, Circle, Rectangle, Polygon

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.dpi": 200,
})

C_T = "#1f5fbf"      # ciąg
C_G = "#3a3a3a"      # ciężar
C_W = "#d9531e"      # wiatr
C_COMP = "#6b8fd6"   # składowe
C_LIM = "#b0182a"    # limit
INK = "#1b1b1e"

# Przykładowy dron używany w liczbach w tekście
RHO = 1.225      # kg/m^3
CDA = 0.05       # C_d * A  [m^2]
G = 9.81
M = 1.5          # kg


def arrow(ax, p0, p1, color, lw=2.5, ls="-", ms=18, z=5):
    a = FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=ms,
                        color=color, lw=lw, linestyle=ls, zorder=z)
    ax.add_patch(a)


def drone(ax, cx, cy, ang_deg, w=1.6, color=INK):
    """Rysuje uproszczony widok boczny drona (rama + 2 wirniki) obrócony o ang (w lewo dodatni)."""
    a = math.radians(ang_deg)
    ux, uy = math.cos(a), math.sin(a)      # wzdłuż ramy
    nx, ny = -math.sin(a), math.cos(a)     # prostopadle do ramy
    hw = w / 2
    # rama
    ax.plot([cx - hw * ux, cx + hw * ux], [cy - hw * uy, cy + hw * uy], color=color, lw=5,
            solid_capstyle="round", zorder=4)
    # kadłub
    body = Rectangle((cx - 0.22, cy - 0.12), 0.44, 0.24, angle=ang_deg,
                     rotation_point="center", color=color, zorder=4)
    ax.add_patch(body)
    # wirniki
    for s in (-1, 1):
        px, py = cx + s * hw * ux, cy + s * hw * uy
        mx, my = px + 0.12 * nx, py + 0.12 * ny
        ax.plot([px, mx], [py, my], color=color, lw=3, zorder=4)
        ax.plot([mx - 0.32 * ux, mx + 0.32 * ux], [my - 0.32 * uy, my + 0.32 * uy],
                color="#7a7a7a", lw=3, solid_capstyle="round", zorder=4)


# ---------------------------------------------------------------------------
# Rys. 1: Siły w zawisie – bez wiatru / z wiatrem / trójkąt sił
# ---------------------------------------------------------------------------
def fig_forces():
    fig, axs = plt.subplots(1, 3, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1, 1.25, 0.95]})
    for ax in axs:
        ax.set_aspect("equal")
        ax.axis("off")

    # (a) bez wiatru
    ax = axs[0]
    drone(ax, 0, 0, 0)
    arrow(ax, (0, 0.15), (0, 2.0), C_T)
    ax.text(0.15, 1.75, "T (ciąg)", color=C_T, fontsize=12, fontweight="bold")
    arrow(ax, (0, -0.15), (0, -2.0), C_G)
    ax.text(0.15, -1.85, "m·g (ciężar)", color=C_G, fontsize=12, fontweight="bold")
    ax.set_xlim(-1.6, 1.9)
    ax.set_ylim(-2.4, 2.4)
    ax.set_title("a) Zawis bez wiatru\nT = m·g, dron poziomo", fontsize=12)

    # (b) z wiatrem – wiatr wieje z prawej (pcha w lewo), dron pochyla się w prawo
    ax = axs[1]
    th = 25.0
    drone(ax, 0, 0, -th)
    t = math.radians(th)
    L = 2.2
    tx, ty = L * math.sin(t), L * math.cos(t)
    arrow(ax, (0, 0), (tx, ty), C_T)
    ax.text(tx + 0.05, ty + 0.05, "T", color=C_T, fontsize=13, fontweight="bold")
    # składowe ciągu
    arrow(ax, (0, 0), (0, ty), C_COMP, lw=1.8, ls="--", ms=14)
    ax.text(-0.95, ty * 0.55, "T·cos θ", color=C_COMP, fontsize=11)
    arrow(ax, (0, 0), (tx, 0), C_COMP, lw=1.8, ls="--", ms=14)
    ax.text(tx * 0.35, -0.85, "T·sin θ", color=C_COMP, fontsize=11)
    ax.plot([tx, tx], [0, ty], color="#bbbbbb", lw=1, ls=":")
    ax.plot([0, tx], [ty, ty], color="#bbbbbb", lw=1, ls=":")
    # kąt
    ax.add_patch(Arc((0, 0), 1.6, 1.6, theta1=90 - th, theta2=90, color=INK, lw=1.4))
    ax.text(0.17, 0.92, "θ", fontsize=13)
    # ciężar
    arrow(ax, (0, -0.1), (0, -2.0), C_G)
    ax.text(0.12, -1.9, "m·g", color=C_G, fontsize=12, fontweight="bold")
    # wiatr
    for yy in (0.9, 0.0, -0.9):
        arrow(ax, (3.1, yy), (2.2, yy), C_W, lw=1.6, ms=12)
    ax.text(2.15, 1.25, r"wiatr  $v_w$", color=C_W, fontsize=11)
    arrow(ax, (-0.1, -0.05), (-1.6, -0.05), C_W)
    ax.text(-1.95, 0.15, r"$F_w$", color=C_W, fontsize=13, fontweight="bold")
    ax.set_xlim(-2.2, 3.3)
    ax.set_ylim(-2.4, 2.6)
    ax.set_title("b) Zawis w wietrze\ndron pochyla się POD wiatr", fontsize=12)

    # (c) trójkąt sił
    ax = axs[2]
    W = 2.4
    Fw = W * math.tan(t)
    # m g w dół, F_w w lewo, T zamyka trójkąt (suma = 0)
    arrow(ax, (0, W), (0, 0), C_G)
    ax.text(0.12, W / 2, "m·g", color=C_G, fontsize=12, fontweight="bold")
    arrow(ax, (0, 0), (-Fw, 0), C_W)
    ax.text(-Fw / 2 - 0.15, -0.4, r"$F_w$", color=C_W, fontsize=12, fontweight="bold")
    arrow(ax, (-Fw, 0), (0, W), C_T)
    ax.text(-Fw / 2 - 0.45, W / 2, "T", color=C_T, fontsize=12, fontweight="bold")
    ax.add_patch(Arc((0, W), 1.1, 1.1, theta1=270 - th, theta2=270, color=INK, lw=1.4))
    ax.text(-0.28, W - 0.95, "θ", fontsize=13)
    ax.text(-Fw - 0.1, -1.0, r"tg θ = $F_w$ / (m·g)", fontsize=12, color=INK,
            bbox=dict(boxstyle="round,pad=0.35", fc="#f3f3f3", ec="#cccccc"))
    ax.set_xlim(-Fw - 0.4, 0.9)
    ax.set_ylim(-1.4, W + 0.4)
    ax.set_title("c) Trójkąt sił\n(siły się równoważą)", fontsize=12)

    fig.tight_layout()
    fig.savefig(f"{OUT}/rys1_sily.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Rys. 2: Siła wiatru rośnie z kwadratem prędkości
# ---------------------------------------------------------------------------
def fig_drag():
    v = np.linspace(0, 20, 300)
    F = 0.5 * RHO * CDA * v ** 2
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.axvspan(12, 18, color=C_W, alpha=0.08)
    ax.text(15, 0.3, "zakres losowania\nw skrypcie 12–18 m/s", ha="center", color=C_W, fontsize=10)
    ax.plot(v, F, color=C_W, lw=2.5, label=r"$F_w$ = ½·ρ·$C_d$·A·$v_w^2$")
    ax.axhline(M * G, color=C_G, ls="--", lw=1.4)
    ax.text(0.5, M * G + 0.25, f"ciężar drona m·g = {M*G:.1f} N  (m = {M} kg)", color=C_G, fontsize=10)
    for vv in (6, 12, 18):
        f = 0.5 * RHO * CDA * vv ** 2
        ax.plot([vv], [f], "o", color=C_W, zorder=5)
        ax.annotate(f"{vv} m/s → {f:.1f} N", (vv, f), xytext=(-95, 12), textcoords="offset points",
                    fontsize=10, color=INK)
    ax.annotate("", xy=(18, 0.5 * RHO * CDA * 18 ** 2), xytext=(12, 0.5 * RHO * CDA * 12 ** 2),
                arrowprops=dict(arrowstyle="->", color="#777", lw=1.2, connectionstyle="arc3,rad=0.3"))
    ax.text(16.6, 6.0, "×1,5 prędkości\n= ×2,25 siły", fontsize=10, color="#555")
    ax.set_xlabel(r"prędkość wiatru $v_w$ [m/s]")
    ax.set_ylabel(r"siła wiatru $F_w$ [N]")
    ax.set_xlim(0, 20)
    ax.set_ylim(0, 16.5)
    ax.legend(loc="center left", frameon=False)
    ax.set_title(f"Przykład: ρ = {RHO} kg/m³, $C_d$·A = {CDA} m²", fontsize=11, color="#555")
    fig.tight_layout()
    fig.savefig(f"{OUT}/rys2_opor.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Rys. 3: Kąt przechyłu w funkcji wiatru dla różnych mas + limit ANGLE_MAX
# ---------------------------------------------------------------------------
def fig_angle():
    v = np.linspace(0, 25, 400)
    fig, ax = plt.subplots(figsize=(8, 4.4))
    ax.axvspan(12, 18, color=C_W, alpha=0.08)
    ax.text(15, 2, "12–18 m/s", ha="center", color=C_W, fontsize=10)
    cols = {"1,0 kg": "#7fb3e8", "1,5 kg": C_T, "3,0 kg": "#0b2f66"}
    for (lab, m), c in zip([("1,0 kg", 1.0), ("1,5 kg", 1.5), ("3,0 kg", 3.0)], cols.values()):
        th = np.degrees(np.arctan(0.5 * RHO * CDA * v ** 2 / (m * G)))
        ax.plot(v, th, color=c, lw=2.3, label=f"m = {lab}")
    ax.axhline(30, color=C_LIM, ls="--", lw=1.6)
    ax.text(0.5, 31.2, "limit przechyłu ANGLE_MAX = 30° (domyślnie w ArduCopter)", color=C_LIM, fontsize=10)
    vmax = math.sqrt(2 * M * G * math.tan(math.radians(30)) / (RHO * CDA))
    ax.plot([vmax], [30], "o", color=C_LIM, zorder=5)
    ax.annotate(f"dron 1,5 kg: limit przy ≈ {str(round(vmax,1)).replace(".",",")} m/s\npowyżej – wiatr go znosi",
                (vmax, 30), xytext=(17.2, 6), fontsize=10,
                arrowprops=dict(arrowstyle="->", color=C_LIM))
    ax.set_xlabel(r"prędkość wiatru $v_w$ [m/s]")
    ax.set_ylabel("potrzebny kąt przechyłu θ [°]")
    ax.set_xlim(0, 25)
    ax.set_ylim(0, 60)
    ax.legend(loc="upper left", frameon=False)
    ax.set_title(r"θ = arctg( $F_w$ / (m·g) )   –  lżejszy dron musi pochylić się bardziej", fontsize=11, color="#555")
    fig.tight_layout()
    fig.savefig(f"{OUT}/rys3_kat.png", bbox_inches="tight")
    plt.close(fig)
    return vmax


# ---------------------------------------------------------------------------
# Rys. 4: Kierunek wiatru (skąd wieje) i rozkład na Pitch / Roll – widok z góry
# ---------------------------------------------------------------------------
def fig_topview():
    fig, axs = plt.subplots(1, 2, figsize=(11, 5.2))
    for ax in axs:
        ax.set_aspect("equal")
        ax.axis("off")

    # (a) konwencja kierunku
    ax = axs[0]
    R = 2.0
    ax.add_patch(Circle((0, 0), R, fill=False, color="#bbbbbb", lw=1.2))
    for deg, lab in [(0, "N 0°"), (90, "E 90°"), (180, "S 180°"), (270, "W 270°")]:
        a = math.radians(deg)
        x, y = (R + 0.35) * math.sin(a), (R + 0.35) * math.cos(a)
        ax.text(x, y, lab, ha="center", va="center", fontsize=11, fontweight="bold", color="#555")
    # wiatr z 90° (ze wschodu) – wieje na zachód
    for yy in (0.6, 0, -0.6):
        arrow(ax, (4.0, yy), (2.9, yy), C_W, lw=1.8, ms=14)
    ax.text(2.6, 0.95, "SIM_WIND_DIR = 90°\nwiatr wieje ZE wschodu", color=C_W, fontsize=10)
    # dron w środku (widok z góry)
    for dx, dy in [(0.45, 0.45), (-0.45, 0.45), (0.45, -0.45), (-0.45, -0.45)]:
        ax.plot([0, dx], [0, dy], color=INK, lw=3)
        ax.add_patch(Circle((dx, dy), 0.22, fill=False, color="#7a7a7a", lw=2))
    arrow(ax, (0, 0), (0.9, 0), C_T, lw=2.5)
    ax.text(-0.2, -1.05, "dron pochyla się\nw stronę 90° (pod wiatr)", color=C_T, fontsize=10, ha="center")
    arrow(ax, (-0.2, 1.3), (-1.2, 1.3), C_W, lw=1.4, ms=12, ls="--")
    ax.text(-2.1, 1.5, "tu wiatr by\ngo zniósł", color=C_W, fontsize=9)
    ax.set_xlim(-2.8, 4.6)
    ax.set_ylim(-2.7, 2.7)
    ax.set_title("a) Kierunek wiatru = skąd wieje (jak w meteorologii)", fontsize=11)

    # (b) rozkład na Pitch/Roll
    ax = axs[1]
    yaw = 0.0        # dziób na północ
    wdir = 60.0      # wiatr z 60°
    beta = wdir - yaw
    th = 20.0
    b = math.radians(beta)
        # dron, dziób
    for dx, dy in [(0.3, 0.3), (-0.3, 0.3), (0.3, -0.3), (-0.3, -0.3)]:
        ax.plot([0, dx], [0, dy], color=INK, lw=2.5)
        ax.add_patch(Circle((dx, dy), 0.15, fill=False, color="#7a7a7a", lw=1.8))
    ax.add_patch(Polygon([[-0.12, 0.52], [0.12, 0.52], [0, 0.75]], color=INK))
    ax.text(-2.45, -0.05, "dziób (Yaw = 0°) ↑", fontsize=10)
    # kierunek pochylenia o długości ~ theta
    L = 2.6
    px, py = L * math.sin(b), L * math.cos(b)
    arrow(ax, (0, 0), (px, py), C_T, lw=2.8)
    ax.text(0.55, py + 0.35, f"pochylenie θ = {th:.0f}°\nw stronę wiatru", color=C_T, fontsize=10)
    arrow(ax, (0, 0), (0, py), C_COMP, lw=1.8, ls="--", ms=14)
    arrow(ax, (0, 0), (px, 0), C_COMP, lw=1.8, ls="--", ms=14)
    ax.plot([px, px], [0, py], color="#cccccc", ls=":")
    ax.plot([0, px], [py, py], color="#cccccc", ls=":")
    ax.text(-2.6, 1.05, f"Pitch ≈ −θ·cos β\n= {-th*math.cos(b):.0f}° (dziób w dół)", color=C_COMP, fontsize=10)
    ax.text(px * 0.25, -0.75, f"Roll ≈ θ·sin β = {th*math.sin(b):.0f}°\n(prawa strona w dół)", color=C_COMP, fontsize=10)
    ax.add_patch(Arc((0, 0), 1.8, 1.8, theta1=90 - beta, theta2=90, color=INK, lw=1.3))
    ax.text(0.35, 1.0, "β", fontsize=13)
    # strzałki wiatru
    for off in (-0.5, 0, 0.5):
        sx = 4.6 * math.sin(b) + off * math.cos(b)
        sy = 4.6 * math.cos(b) - off * math.sin(b)
        arrow(ax, (sx, sy), (sx - 0.9 * math.sin(b), sy - 0.9 * math.cos(b)), C_W, lw=1.6, ms=12)
    ax.text(3.4, 3.2, f"wiatr z {wdir:.0f}°", color=C_W, fontsize=10)
    ax.text(-2.4, -2.3, "β = kierunek wiatru − Yaw", fontsize=11,
            bbox=dict(boxstyle="round,pad=0.35", fc="#f3f3f3", ec="#cccccc"))
    ax.set_xlim(-2.7, 5.2)
    ax.set_ylim(-2.6, 3.6)
    ax.set_title("b) Jak kąt θ dzieli się na Pitch i Roll (widok z góry)", fontsize=11)

    fig.tight_layout()
    fig.savefig(f"{OUT}/rys4_kierunek.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Rys. 5: Układ NED i długość wektora prędkości
# ---------------------------------------------------------------------------
def fig_ned():
    fig = plt.figure(figsize=(6.4, 5.2))
    ax = fig.add_subplot(projection="3d")
    # Rysujemy w osiach (E, N, Up) żeby wyglądało naturalnie; D = -Up
    def a3(p0, p1, c, lw=2.5, ls="-"):
        ax.quiver(*p0, *(np.array(p1) - np.array(p0)), color=c, lw=lw, arrow_length_ratio=0.08, linestyle=ls)
    a3((0, 0, 0), (0, 3, 0), "#555")
    a3((0, 0, 0), (3, 0, 0), "#555")
    a3((0, 0, 0), (0, 0, -2.2), "#555")
    ax.text(0, 3.2, 0, "N (północ)", fontsize=10)
    ax.text(3.2, 0, 0, "E (wschód)", fontsize=10)
    ax.text(0, 0, -2.5, "D (w dół!)", fontsize=10)
    vN, vE, vD = 1.4, 2.2, -1.0
    a3((0, 0, 0), (vE, vN, -vD), C_T, lw=3)
    ax.text(vE + 0.1, vN, -vD + 0.15, "v", color=C_T, fontsize=14, fontweight="bold")
    ax.plot([0, vE], [vN, vN], [0, 0], color=C_COMP, ls="--")
    ax.plot([vE, vE], [0, vN], [0, 0], color=C_COMP, ls="--")
    ax.plot([vE, vE], [vN, vN], [0, -vD], color=C_COMP, ls="--")
    ax.text(vE / 2, -0.4, 0, r"$v_E$", color=C_COMP)
    ax.text(-0.5, vN / 2, 0, r"$v_N$", color=C_COMP)
    ax.text(vE + 0.1, vN + 0.1, -vD / 2, "$v_D$ < 0\n(wznosi się)", color=C_COMP, fontsize=9)
    ax.set_xlim(0, 3); ax.set_ylim(0, 3); ax.set_zlim(-2, 2)
    ax.set_xticks([]); ax.set_yticks([]); ax.set_zticks([])
    ax.view_init(elev=20, azim=-60)
    ax.set_box_aspect((1, 1, 1))
    ax.set_title(r"|v| = √($v_N^2$ + $v_E^2$ + $v_D^2$)", fontsize=12)
    fig.tight_layout()
    fig.savefig(f"{OUT}/rys5_ned.png", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Rys. 6: Co się dzieje w chwili podmuchu – prosty model z regulatorem
# ---------------------------------------------------------------------------
def fig_gust():
    dt = 0.01
    t = np.arange(0, 16, dt)
    k = 0.5 * RHO * CDA
    x = v = th = integ = 0.0
    tau = 0.25                 # bezwładność zmiany kąta [s]
    Kx, Kv, Ki = 1.0, 2.5, 1.2
    thmax = math.radians(30)
    X, V, TH, VW = [], [], [], []
    for ti in t:
        vw = 15.0 if ti >= 2.0 else 0.0
        rel = vw - v
        Fw = k * rel * abs(rel)
        v_des = float(np.clip(-Kx * x, -5, 5))
        e = v_des - v
        a_cmd = Kv * e + Ki * integ
        th_des = math.atan2(a_cmd, G)
        th_des_c = max(-thmax, min(thmax, th_des))
        if th_des_c == th_des:
            integ += e * dt
        th += (th_des_c - th) / tau * dt
        acc = Fw / M + G * math.tan(th)
        v += acc * dt
        x += v * dt
        X.append(x); V.append(v); TH.append(-math.degrees(th)); VW.append(vw)
    fig, axs = plt.subplots(4, 1, figsize=(8, 7.2), sharex=True)
    axs[0].plot(t, VW, color=C_W, lw=2.2)
    axs[0].set_ylabel("wiatr\n[m/s]")
    axs[1].plot(t, TH, color=C_T, lw=2.2)
    th_eq = math.degrees(math.atan(k * 15 ** 2 / (M * G)))
    axs[1].axhline(th_eq, color="#999", ls=":", lw=1.2)
    axs[1].text(15.9, th_eq + 1.5, f"θ = {th_eq:.0f}° ze wzoru", ha="right", fontsize=9, color="#666")
    axs[1].set_ylabel("kąt θ\n[°]")
    axs[2].plot(t, np.abs(V), color="#2a9d5c", lw=2.2)
    axs[2].set_ylabel("prędkość |v|\n[m/s]")
    axs[3].plot(t, X, color="#7a4fb5", lw=2.2)
    axs[3].set_ylabel("zniesienie\n[m]")
    axs[3].set_xlabel("czas [s]")
    for ax in axs:
        ax.axvline(2.0, color=C_W, ls="--", lw=1, alpha=0.6)
        ax.grid(alpha=0.25)
    i_pk = int(np.argmax(np.abs(V)))
    axs[2].annotate("krótki skok prędkości:\nregulator jeszcze nie zdążył", (t[i_pk], abs(V[i_pk])),
                    xytext=(t[i_pk] + 2.0, abs(V[i_pk]) * 0.75), fontsize=9,
                    arrowprops=dict(arrowstyle="->", color="#555"))
    axs[3].annotate("dron wraca nad punkt", (9, X[int(9 / dt)]), xytext=(10.5, max(X) * 0.6), fontsize=9,
                    arrowprops=dict(arrowstyle="->", color="#555"))
    axs[1].annotate("kąt zostaje duży –\ndron „opiera się” o wiatr", (12, TH[int(12 / dt)]),
                    xytext=(6.5, th_eq * 0.25), fontsize=9, arrowprops=dict(arrowstyle="->", color="#555"))
    axs[0].set_title("Model poglądowy: nagły podmuch 15 m/s w chwili t = 2 s (dron 1,5 kg)", fontsize=11)
    fig.tight_layout()
    fig.savefig(f"{OUT}/rys6_podmuch.png", bbox_inches="tight")
    plt.close(fig)
    return th_eq, max(np.abs(V)), max(X)


# ---------------------------------------------------------------------------
# Rys. 7: Oś czasu eksperymentu (150 iteracji × 0.2 s)
# ---------------------------------------------------------------------------
def fig_timeline():
    rng = np.random.default_rng(7)
    fig, ax = plt.subplots(figsize=(10, 2.9))
    ax.set_xlim(-0.5, 31.5)
    ax.set_ylim(-1.6, 2.4)
    ax.axis("off")
    ax.plot([0, 30], [0, 0], color=INK, lw=1.5)
    ax.plot([30, 30], [-0.3, 0.3], color=INK, lw=2)
    for i in range(150):
        tt = i * 0.2
        h = 0.1
        c = "#bbbbbb"
        if i % 5 == 0:
            h, c = 0.25, "#2a9d5c"
        if i % 25 == 0:
            h, c = 0.5, C_W
        ax.plot([tt, tt], [-h, h], color=c, lw=1.2 if i % 5 else 2)
    for g in range(6):
        t0 = g * 5
        spd = rng.uniform(12, 18)
        d = rng.uniform(0, 360)
        ax.add_patch(Rectangle((t0 + 0.08, 0.7), 4.84, 0.9, color=C_W, alpha=0.12 + 0.05 * (g % 2)))
        ax.text(t0 + 2.5, 1.15, f"podmuch {g+1}\n{spd:.1f} m/s z {d:.0f}°", ha="center", va="center", fontsize=9, color=C_W)
        ax.text(t0, -0.85, f"i = {g*25}", ha="center", fontsize=9, color=C_W)
    for s in range(0, 31, 5):
        ax.text(s, -1.35, f"{s} s", ha="center", fontsize=9, color="#555")
    ax.text(30.3, -0.05, "30 s\n(i = 150)", fontsize=9, va="center")
    ax.text(0, 2.15, "■ i % 25 == 0  → nowy losowy wiatr (co 5 s)", color=C_W, fontsize=10)
    ax.text(13, 2.15, "■ i % 5 == 0  → raport w konsoli (co 1 s)", color="#2a9d5c", fontsize=10)
    ax.text(24.2, 2.15, "| każda iteracja = 0,2 s", color="#888", fontsize=10)
    fig.tight_layout()
    fig.savefig(f"{OUT}/rys7_os_czasu.png", bbox_inches="tight")
    plt.close(fig)

# ---------------------------------------------------------------------------
# Rys. 3 (nowy): równowaga sił krok po kroku – pion / poziom / dzielenie
# ---------------------------------------------------------------------------
def fig_balance():
    fig, axs = plt.subplots(1, 2, figsize=(12, 5.4), gridspec_kw={"width_ratios": [1.15, 1]})
    for ax in axs:
        ax.set_aspect("equal")
        ax.axis("off")
    ax = axs[0]
    th = 25.0
    t = math.radians(th)
    drone(ax, 0, 0, -th)
    L = 2.4
    tx, ty = L * math.sin(t), L * math.cos(t)
    arrow(ax, (0, 0), (tx, ty), C_T, lw=2.2, ms=16)
    ax.text(tx + 0.08, ty + 0.05, "T", color=C_T, fontsize=14, fontweight="bold")
    ax.add_patch(Arc((0, 0), 1.4, 1.4, theta1=90 - th, theta2=90, color=INK, lw=1.3))
    ax.text(0.12, 0.82, "θ", fontsize=13)
    # pion: T cos θ w górę vs m g w dół
    arrow(ax, (-0.08, 0), (-0.08, ty), C_COMP, lw=2.2, ls="--", ms=15)
    arrow(ax, (-0.08, -0.05), (-0.08, -ty), C_G, lw=2.6, ms=16)
    ax.text(-1.25, ty * 0.6, "T·cos θ", color=C_COMP, fontsize=12, fontweight="bold")
    ax.text(-0.75, -ty * 0.7, "m·g", color=C_G, fontsize=12, fontweight="bold")
    # poziom: T sin θ w prawo vs F_w w lewo
    arrow(ax, (0.05, -0.02), (tx, -0.02), C_COMP, lw=2.2, ls="--", ms=15)
    arrow(ax, (-0.05, -0.02), (-tx * 1.0 - 0.05, -0.02), C_W, lw=2.6, ms=16)
    ax.text(tx * 0.35, 0.22 - 0.85, "T·sin θ", color=C_COMP, fontsize=12, fontweight="bold")
    ax.text(-tx - 0.35, 0.22, r"$F_w$", color=C_W, fontsize=14, fontweight="bold")
    ax.plot([tx, tx], [0, ty], color="#cccccc", lw=1, ls=":")
    ax.plot([0, tx], [ty, ty], color="#cccccc", lw=1, ls=":")
    # ramki z bilansem
    box = dict(boxstyle="round,pad=0.45", fc="#eef3fb", ec=C_COMP)
    ax.text(1.55, 1.25, "PION:\ngóra = dół\nT·cos θ = m·g", fontsize=11.5, va="center", bbox=box)
    ax.text(1.55, -1.45, "POZIOM:\nprawo = lewo\n" + r"T·sin θ = $F_w$", fontsize=11.5, va="center",
            bbox=dict(boxstyle="round,pad=0.45", fc="#fdf0ea", ec=C_W))
    ax.set_xlim(-2.0, 3.6)
    ax.set_ylim(-2.7, 2.9)
    ax.set_title("a) Każda para strzałek musi się zrównoważyć", fontsize=12)

    ax = axs[1]
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 9)
    ax.set_title("b) Dzielimy równania stronami – T znika", fontsize=12)
    kw = dict(ha="center", va="center", fontsize=14)
    ax.text(5, 8.0, r"T·sin θ = $F_w$", color=C_W, **kw)
    ax.plot([2.2, 7.8], [7.25, 7.25], color=INK, lw=1.5)
    ax.text(5, 6.5, "T·cos θ = m·g", color=C_G, **kw)
    ax.text(9.3, 7.25, "÷", fontsize=20, ha="center", va="center", color="#777")
    ax.annotate("", xy=(5, 4.9), xytext=(5, 5.8), arrowprops=dict(arrowstyle="-|>", color="#777", lw=1.5))
    ax.text(5, 4.0, r"$\frac{T\cdot\sin\theta}{T\cdot\cos\theta} = \frac{F_w}{m\cdot g}$", fontsize=17, ha="center", va="center")
    ax.text(8.7, 4.0, "T jest w liczniku\ni w mianowniku\n→ skraca się", fontsize=10, color=C_T, ha="center", va="center")
    ax.annotate("", xy=(5, 2.25), xytext=(5, 3.1), arrowprops=dict(arrowstyle="-|>", color="#777", lw=1.5))
    ax.text(5, 1.4, r"tg θ = $\frac{F_w}{m\cdot g}$", fontsize=17, ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.5", fc="#f3f3f3", ec="#999"))
    ax.text(5, 0.2, "(bo sin θ / cos θ = tg θ)", fontsize=10, color="#777", ha="center")
    fig.tight_layout()
    fig.savefig(f"{OUT}/rys3_rownowaga.png", bbox_inches="tight")
    plt.close(fig)

# ---------------------------------------------------------------------------
# Rys. 2 (nowy): skąd wzór na opór – słup powietrza
# ---------------------------------------------------------------------------
def fig_column():
    fig, axs = plt.subplots(1, 2, figsize=(12.5, 4.8), gridspec_kw={"width_ratios": [1.25, 1]})
    ax = axs[0]
    ax.set_aspect("equal"); ax.axis("off")
    # przeszkoda (dron widziany z boku jako płyta o polu A)
    ax.add_patch(Polygon([[0, -1.0], [0.35, -0.75], [0.35, 1.25], [0, 1.0]], color="#555", zorder=4))
    ax.text(0.45, 1.35, "dron\n(pole czołowe A)", fontsize=10, color="#333")
    # słup powietrza – prostopadłościan w perspektywie
    x0, x1 = -4.2, 0.0
    d = 0.35
    front = [[x0, -1.0], [x1, -1.0], [x1, 1.0], [x0, 1.0]]
    top = [[x0, 1.0], [x1, 1.0], [x1 + d, 1.25], [x0 + d, 1.25]]
    ax.add_patch(Polygon(front, fc="#cfe0f7", ec=C_T, lw=1.5, alpha=0.7, zorder=2))
    ax.add_patch(Polygon(top, fc="#e3edfb", ec=C_T, lw=1.2, alpha=0.7, zorder=2))
    rng = np.random.default_rng(3)
    for _ in range(45):
        px, py = rng.uniform(x0 + 0.15, x1 - 0.15), rng.uniform(-0.85, 0.85)
        ax.plot(px, py, "o", ms=3, color=C_T, alpha=0.6, zorder=3)
    for yy in (0.55, 0.0, -0.55):
        arrow(ax, (x0 - 1.3, yy), (x0 - 0.15, yy), C_W, lw=1.8, ms=13)
    ax.text(x0 - 1.4, 1.0, r"wiatr $v_w$", color=C_W, fontsize=11)
    # wymiar długości
    ax.annotate("", xy=(x0, -1.35), xytext=(x1, -1.35), arrowprops=dict(arrowstyle="<->", color=INK, lw=1.2))
    ax.text((x0 + x1) / 2, -1.75, r"długość = $v_w \cdot \Delta t$", ha="center", fontsize=11)
    ax.text((x0 + x1) / 2, 0.0, "powietrze, które\nuderzy w drona\nw czasie Δt", ha="center", va="center",
            fontsize=10, color="#0b2f66", zorder=5,
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="none", alpha=0.85))
    ax.set_xlim(-5.8, 1.9); ax.set_ylim(-2.1, 1.9)
    ax.set_title("a) Ile powietrza uderza w drona w czasie Δt?", fontsize=12)

    ax = axs[1]
    ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 10)
    ax.set_title("b) Od pędu do wzoru na siłę", fontsize=12)
    rows = [
        (9.0, r"objętość:   $V = A \cdot v_w \cdot \Delta t$", INK),
        (7.9, r"masa:   $\Delta m = \rho \cdot A \cdot v_w \cdot \Delta t$", INK),
        (6.8, r"pęd, który niesie:   $\Delta p = \Delta m \cdot v_w = \rho A v_w^2 \Delta t$", INK),
        (5.7, r"siła = pęd / czas:   $F = \Delta p / \Delta t = \rho \cdot A \cdot v_w^2$", C_T),
    ]
    for y, t, c in rows:
        ax.text(0.2, y, t, fontsize=12, color=c, va="center")
    ax.plot([0.2, 9.8], [4.9, 4.9], color="#ccc", lw=1)
    ax.text(0.2, 4.1, "Powietrze nie zatrzymuje się całe na dronie –\nczęść opływa go bokiem. Zamiast liczyć to dokładnie,\nmierzy się poprawkę w tunelu aerodynamicznym:",
            fontsize=10, color="#555", va="center")
    ax.text(5, 1.9, r"$F_w = \frac{1}{2}\rho v_w^2 \cdot C_d \cdot A$", fontsize=19, ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.5", fc="#f3f3f3", ec="#999"))
    ax.text(5, 0.45, r"$\frac{1}{2}\rho v_w^2$ = energia ruchu 1 m³ powietrza  (jak $\frac{1}{2}mv^2$)", fontsize=10,
            color="#555", ha="center")
    fig.tight_layout()
    fig.savefig(f"{OUT}/rys2_slup_powietrza.png", bbox_inches="tight")
    plt.close(fig)


fig_forces()
fig_column()
fig_balance()
fig_drag()
vmax = fig_angle()
fig_topview()
fig_ned()
th_eq, vpk, xpk = fig_gust()
fig_timeline()
print(f"vmax={vmax:.2f} th_eq15={th_eq:.1f} vpk={vpk:.2f} xpk={xpk:.2f}")
for vv in (12, 15, 18):
    F = 0.5 * RHO * CDA * vv ** 2
    for m in (1.0, 1.5, 3.0):
        print(vv, m, f"F={F:.2f} th={math.degrees(math.atan(F/(m*G))):.1f}")
