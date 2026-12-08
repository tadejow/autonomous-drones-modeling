# `pipeline.missions` – gotowe misje

Każdy plik można uruchomić z **katalogu głównego repozytorium** przy działającym SITL (`scripts/launch_single.sh` albo `sim_vehicle.py`):

```bash
python -m pipeline.missions.<nazwa_pliku_bez_.py>
```

| Plik | Opis |
|---|---|
| `__init__.py` | pusty znacznik pakietu |
| `heart_trajectory.py` | lot po krzywej „serca” (równania parametryczne) z podglądem z góry w `DronePlotter` |
| `physics_demo.py` | demonstracja wpływu wiatru (`SIM_WIND_SPD`) na kąty przechyłu drona |
| `search_rescue.py` | skan punktów w kolejności wyznaczonej przez TSP (`tsp_nearest_neighbor`) |

## Klasy i funkcje

| Nazwa | Plik | Opis |
|---|---|---|
| `HeartTrajectoryMission(connection_string)` | `heart_trajectory.py` | łączy się przez `VehicleManager` |
| `HeartTrajectoryMission.run()` | `heart_trajectory.py` | start, wyznaczenie punktów serca, przelot z rysowaniem śladu, powrót; błąd zapisuje do `crash.log` |
| `run_physics_wind_demo(connection_string)` | `physics_demo.py` | start, włączenie wiatru w SITL i rejestracja roll/pitch/yaw |
| `SearchAndRescue(connection_string)` | `search_rescue.py` | łączy się przez `VehicleManager` |
| `SearchAndRescue.run_tsp_scan(points)` | `search_rescue.py` | porządkuje punkty (TSP) i przelatuje po nich z wizualizacją |
