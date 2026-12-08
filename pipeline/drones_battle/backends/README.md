# `drones_battle.backends` – fizyka areny

Orkiestrator rozmawia z fizyką tylko przez interfejs `PhysicsBackend`, więc ten sam mecz działa na szybkim modelu kinematycznym (testy, turnieje, Windows) i na ArduPilot SITL.

| Plik | Opis |
|---|---|
| `__init__.py` | `make_backend(name, config, seed, realtime)`: tworzy `"kinematic"` albo `"sitl"` (DroneKit importowany dopiero dla SITL) |
| `base.py` | abstrakcyjny interfejs `PhysicsBackend` |
| `kinematic.py` | `KinematicBackend`: punkt materialny, prędkość goni komendę z opóźnieniem I rzędu |
| `sitl.py` | `SitlBackend`: DroneKit + 6 (lub 10) instancji ArduCopter SITL |

## `base.py` – `PhysicsBackend`

| Metoda | Opis |
|---|---|
| `connect()` | otwiera połączenia i przygotowuje drony |
| `takeoff_all(altitude_m)` | uzbraja wszystkie drony i czeka, aż osiągną wysokość |
| `read_states()` | najnowsza pozycja i prędkość NED każdego drona (względem bazy obrońców) |
| `send_velocity(drone_id, velocity_ned)` | komenda prędkości w NED (m/s) |
| `kill(drone_id, mode)` | jednorazowo wyłącza zestrzelonego drona z walki (`LAND` lub swobodny spadek) |
| `step(dt)` | przesuwa czas symulacji (SITL: nic) |
| `now()` / `start_clock()` | czas od startu walki / oznaczenie t = 0 |
| `end_match()` | koniec meczu, gdy backend gra następny (turniej) |
| `shutdown()` | lądowanie lub powrót i zamknięcie połączeń |

## `kinematic.py` – `KinematicBackend(config, seed, realtime)`

Implementuje wszystkie metody `PhysicsBackend`. Model: `v(t+dt) = v_cmd + (v − v_cmd)·e^(−dt/τ)` z ograniczeniem przyspieszenia `a_max`. Dodatkowo:

| Metoda | Opis |
|---|---|
| `perturb_start(max_offset_m)` | losowe przesunięcie pozycji startowych w poziomie (turnieje) |

## `sitl.py` – `SitlBackend(config)`

Implementuje `PhysicsBackend` na DroneKit. Telemetria pochodzi z własnego listenera `GLOBAL_POSITION_INT` (pozycja i prędkość z tej samej wiadomości).

| Metoda | Opis |
|---|---|
| `connect()` | łączy się raz; przy kolejnym meczu najpierw sprowadza drony na pola startowe |
| `_connect_one(slot)` | połączenie z jedną instancją SITL |
| `_store_position(drone_id, message, received)` | zapis najnowszej pozycji (wątek czytający DroneKit) |
| `_request_position_rate(vehicle)` | żąda pozycji 10 Hz (MAVProxy potrafi to obniżać) |
| `_arm_and_takeoff(drone_id, altitude_m)` | start jednego drona |
| `read_states(now)` | stany wszystkich dronów sprowadzone do tej samej chwili; dane starsze niż 1 s są nieaktualne |
| `report_hit(victim, by, position_ned)` | wysyła eksplozję na mapę MAVProxy |
| `diagnostics()` | jakość telemetrii: opóźnienie, częstość pozycji, duplikaty |
| `end_match()` | po meczu turnieju ocalałe drony wiszą do następnego `connect` |
| `_return_to_slots()`, `_fly_to_slot_and_land(drone_id)` | równoległy powrót na pola startowe i lądowanie |
| `_Telemetry` | klasa pomocnicza: bufor ostatniej wiadomości drona |
