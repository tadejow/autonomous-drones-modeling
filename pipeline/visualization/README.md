# `pipeline.visualization` – wizualizacja 3D

| Plik | Opis |
|---|---|
| `__init__.py` | pusty znacznik pakietu |
| `plotter.py` | `DronePlotter`: wykres 3D lotu na żywo (matplotlib) |

## `plotter.py`

| Nazwa | Opis |
|---|---|
| `DronePlotter(title, trail_length)` | okno matplotlib 3D; historia lotu trzymana w `deque` o długości `trail_length` |
| `set_view(elev, azim)` | ustawia kamerę (np. widok z góry `elev=90`) |
| `set_waypoints(points, base=None)` | punkty trasy (x, y, z) w kolejności lotu: ponumerowane znaczniki + przerywana linia planowanej trasy (baza → punkty → baza) |
| `set_visited(count)` | ile pierwszych punktów już zaliczono: odwiedzone zielone, następny czerwony, reszta pomarańczowa |
| `update(drone_pos, target_pos, balloon_icon, attitude)` | dodaje klatkę: pozycja drona (x, y, z), opcjonalny cel, ikona balonu, wektor przechyłu z `attitude` |
| `close()` | zamyka okno |

Szczegółowe omówienie: instrukcja `kurs/KPTLD_26_27/instrukcje/KPTLD_03_PLOTTER.docx`. Wizualizacja areny walk to osobny moduł: `pipeline/drones_battle/arena_visualizer.py`.
