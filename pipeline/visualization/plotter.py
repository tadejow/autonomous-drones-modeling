import matplotlib
matplotlib.use('TkAgg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from collections import deque

class DronePlotter:
    """
    Manager wizualizacji 3D. Wydłuża ślad lotu (trail_length) i pozwala na różne widoki.
    """
    def __init__(self, title="Drone Trajectory", trail_length=150):
        self.plt = plt
        self.plt.ion()
        self.fig = self.plt.figure()
        self.ax = self.fig.add_subplot(111, projection='3d')
        self.title = title
        
        # Ograniczamy długość ogona za pomocą deque
        self.history_x = deque(maxlen=trail_length)
        self.history_y = deque(maxlen=trail_length)
        self.history_z = deque(maxlen=trail_length)

        # Cele opcjonalne (np. uciekający balon)
        self.target_x = deque(maxlen=trail_length)
        self.target_y = deque(maxlen=trail_length)
        self.target_z = deque(maxlen=trail_length)

        # Opcjonalne punkty trasy (np. kolejność dostaw z TSP)
        self.waypoints = []      # lista (x, y, z)
        self.base = None         # (x, y, z) punkt startu/powrotu albo None
        self.visited = 0         # ile punktów trasy już zaliczono

    def set_waypoints(self, points, base=None):
        """Punkty trasy w kolejności lotu, rysowane jako ponumerowane znaczniki z linią planowanej trasy.

        points: lista (x, y, z) w tym samym układzie co drone_pos; base: opcjonalny (x, y, z) startu i powrotu.
        """
        self.waypoints = [tuple(p) for p in points]
        self.base = tuple(base) if base is not None else None

    def set_visited(self, count):
        """Ile pierwszych punktów trasy dron już odwiedził (zielone); następny jest wyróżniony."""
        self.visited = max(0, min(int(count), len(self.waypoints)))

    def set_view(self, elev, azim):
        """Ustawia kąt kamery by np. ukazać bujanie wiatrem."""
        self.ax.view_init(elev=elev, azim=azim)

    def update(self, drone_pos, target_pos=None, balloon_icon=False, attitude=None):
        """
        drone_pos: (x, y, z)
        target_pos: opcjonalny (x, y, z)
        attitude: opcjonalny (pitch, roll, yaw) w radianach
        """
        dx, dy, dz = drone_pos
        self.history_x.append(dx)
        self.history_y.append(dy)
        self.history_z.append(dz)

        if target_pos:
            tx, ty, tz = target_pos
            self.target_x.append(tx)
            self.target_y.append(ty)
            self.target_z.append(tz)

        self.ax.clear()
        self.ax.set_title(self.title)

        # Skalowanie osi do historii
        all_x = list(self.history_x) + (list(self.target_x) if target_pos else [])
        all_y = list(self.history_y) + (list(self.target_y) if target_pos else [])
        all_z = list(self.history_z) + (list(self.target_z) if target_pos else [])
        route_points = self.waypoints + ([self.base] if self.base else [])
        all_x += [p[0] for p in route_points]
        all_y += [p[1] for p in route_points]
        all_z += [p[2] for p in route_points]
        
        if len(all_x) > 0:
            margin = 2 # Mniejszy margines, żeby mocniej przybliżyć (zoom) na trajektorię
            if self.waypoints:
                margin = 10  # przy punktach trasy trochę luzu, żeby znaczniki nie leżały na krawędzi
            self.ax.set_xlim([min(all_x)-margin, max(all_x)+margin])
            self.ax.set_ylim([min(all_y)-margin, max(all_y)+margin])
            self.ax.set_zlim([0, max(all_z)+margin if max(all_z) > 10 else 20])

        if self.waypoints:
            self._draw_waypoints()

        # Rysowanie wydłużonego śladu drona
        self.ax.plot(list(self.history_x), list(self.history_y), list(self.history_z), color='blue', label='Dron Ślad', linewidth=2)
        
        # Wskaźnik drona (tilt indicator)
        if attitude:
            pitch, roll, yaw = attitude
            import numpy as np
            # Długość ramienia do wizualizacji przechyłu (znacznie powiększona dla lepszego widoku bujania!)
            arm_len = 5.0
            # Uproszczona rotacja
            tilt_x = dx + arm_len * np.sin(pitch)
            tilt_y = dy + arm_len * np.sin(roll)
            tilt_z = dz + arm_len * np.cos(pitch) * np.cos(roll)
            self.ax.plot([dx, tilt_x], [dy, tilt_y], [dz, tilt_z], color='green', linewidth=4, label='Wektor przechyłu')
            self.ax.scatter(dx, dy, dz, color='black', s=60) # Środek drona
        else:
            self.ax.scatter(dx, dy, dz, color='blue', s=50) # aktualna pozycja

        # Rysowanie celu (opcjonalne)
        if target_pos:
            self.ax.plot(list(self.target_x), list(self.target_y), list(self.target_z), color='red', label='Cel Ślad')
            if balloon_icon:
                self.ax.text(tx, ty, tz, '🎈', fontsize=20, color='red', ha='center', va='center')
            else:
                self.ax.scatter(tx, ty, tz, color='red', s=50)
            
        self.ax.legend()
        self.plt.draw()
        self.plt.pause(0.01)

    def _draw_waypoints(self):
        """Planowana trasa (przerywana), punkty odwiedzone (zielone), następny (czerwony), pozostałe (pomarańczowe)."""
        route = ([self.base] if self.base else []) + self.waypoints + ([self.base] if self.base else [])
        self.ax.plot([p[0] for p in route], [p[1] for p in route], [p[2] for p in route],
                     color='gray', linestyle='--', linewidth=1, label='Planowana trasa')
        for i, (x, y, z) in enumerate(self.waypoints):
            if i < self.visited:
                color, size = 'green', 50
            elif i == self.visited:
                color, size = 'red', 110
            else:
                color, size = 'orange', 50
            self.ax.scatter(x, y, z, color=color, s=size, edgecolors='black', depthshade=False)
            self.ax.text(x, y, z, f'  {i + 1}', fontsize=11, fontweight='bold', color='black')
        if self.base:
            bx, by, bz = self.base
            self.ax.scatter(bx, by, bz, color='black', marker='s', s=70, depthshade=False)
            self.ax.text(bx, by, bz, '  Baza', fontsize=10, color='black')

    def close(self):
        self.plt.ioff()
        self.plt.close('all')
