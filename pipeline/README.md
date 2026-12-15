# Pipeline – architektura autonomicznych dronów

Katalog `pipeline` to pakiet Pythona z modułami do symulacji, sterowania i wizualizacji bezzałogowych statków powietrznych (BSP). Kod zastępuje i rozwija skrypty szkoleniowe z fazy POC (`labs/01`–`labs/05`). Wszystkie moduły uruchamiamy z **katalogu głównego repozytorium** (`python -m pipeline.<moduł>`).

| Pakiet | Zawartość | README |
|---|---|---|
| ⚔️ **`drones_battle`** | **Arena „Walki Dronów”** – turniej strategii studentów 3 vs 3 / 5 vs 5 | [`drones_battle/README.md`](drones_battle/README.md) |
| `core` | `VehicleManager`: połączenie DroneKit, start, powrót | [`core/README.md`](core/README.md) |
| `math` | geodezja GPS ↔ NED ↔ ENU, trajektorie, TSP | [`math/README.md`](math/README.md) |
| `missions` | gotowe misje (serce, wiatr, poszukiwania z TSP) | [`missions/README.md`](missions/README.md) |
| `swarm` | model roju Cuckera–Smale'a | [`swarm/README.md`](swarm/README.md) |
| `visualization` | `DronePlotter`: wykres 3D lotu na żywo | [`visualization/README.md`](visualization/README.md) |
| `presentation_gifs` | nagrywanie GIF-ów z labów (mapa SITL + wykres) do slajdów dla licealistów | [`presentation_gifs/README.md`](presentation_gifs/README.md) |
| `__init__.py` | znacznik pakietu | – |

---

## ⚔️ Arena „Walki Dronów” (`pipeline.drones_battle`)

Projekt końcowy kursu. Studenci piszą jedną funkcję `compute_commands`, a arena wywołuje ją 10 razy na sekundę, pilnuje zasad gry (sędzia z ciągłą detekcją kolizji), ogranicza prędkości (Safety Limiter), uruchamia kod studentów w piaskownicy i rysuje walkę w 3D. Fizyka: szybki model kinematyczny (działa także na Windows) albo ArduPilot SITL.

![Atakujący omijają straż](drones_battle/examples/03_hunters_evade_tricksters.gif)

```bash
python -m pipeline.drones_battle.arena_gui                                # GUI: drużyny studentów, walki, turnieje
python -m pipeline.drones_battle.arena_orchestrator --backend kinematic  # jeden mecz z podglądem 3D, bez SITL
python -m pipeline.drones_battle.tournament --rounds 10                  # turniej drużyn przykładowych
python -m pipeline.drones_battle.replay latest                           # powtórka ostatniego meczu
python -m pytest pipeline/drones_battle/tests                            # testy (bez SITL)
```

Zasady gry, API dla studentów, architektura, matematyka i SITL: [`drones_battle/README.md`](drones_battle/README.md). Jak studenci zgłaszają drużyny: [`drones_battle/student_teams/README.md`](drones_battle/student_teams/README.md).

---

## Pozostałe pakiety w skrócie

### `pipeline.core`
- **`VehicleManager`** (`vehicle_manager.py`): połączenie z dronem przez DroneKit (domyślnie `udp:127.0.0.1:14550`), `arm_and_takeoff(target_altitude)`, `rtl_and_close()`, `get_vehicle()`.

### `pipeline.math`
- **`geodesy.py`**: `gps_to_ned`, `ned_to_gps`, `ned_to_enu`, `haversine_m`, `GeoOrigin` – bez zależności od DroneKit, używane przez `physics.py` i arenę.
- **`physics.py`**: `get_location_meters(original_location, d_north, d_east)` – przesunięcie GPS o wektor w metrach.
- **`trajectory.py`**: `generate_helix(radius, altitude_step, num_points)`, `generate_polygon_scan(points, spacing)`.
- **`algorithms.py`**: `tsp_nearest_neighbor(points, start_idx)`, `ray_casting_coverage(polygon_points, line_spacing)`.

### `pipeline.missions`
- **`heart_trajectory.py`**: lot po krzywej serca z podglądem z góry.
- **`physics_demo.py`**: wpływ wiatru (`SIM_WIND_SPD`, `SIM_WIND_DIR`) na przechył (roll, pitch, yaw).
- **`search_rescue.py`**: skan punktów w kolejności TSP z wizualizacją.

Pościg predykcyjny z fałszywym celem ADS-B (`spoof_adsb_target`) jest w `labs/04_wizualizacja_3D/07_b_pursuit.py`, a jego matematykę wykorzystuje arena (`drones_battle/strategy_utils.py`).

### `pipeline.visualization`
- **`DronePlotter(title, trail_length)`**: `set_view(elev, azim)`, `update(drone_pos, target_pos, balloon_icon, attitude)`, `close()`.

### `pipeline.swarm`
- **`cucker_smale.py`**: `CuckerSmaleBoid` (dopasowanie prędkości do sąsiadów), `SwarmManager` (krok całego roju).

---

## Jak zacząć?

Uruchom SITL skryptem z `scripts/` (np. `scripts/launch_single.sh`), a potem moduł, np. `python -m pipeline.missions.physics_demo`. Arena na modelu kinematycznym nie potrzebuje SITL.
