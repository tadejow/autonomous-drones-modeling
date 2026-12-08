# `pipeline.core` – połączenie z dronem

| Plik | Opis |
|---|---|
| `__init__.py` | pusty znacznik pakietu |
| `vehicle_manager.py` | klasa `VehicleManager`: połączenie DroneKit, uzbrojenie, start, powrót |

## `vehicle_manager.py`

**Klasa `VehicleManager(connection_string="udp:127.0.0.1:14550", baud=115200)`** – zarządza podstawowymi operacjami drona.

| Metoda | Opis |
|---|---|
| `__init__(connection_string, baud)` | łączy się z autopilotem (SITL lub prawdziwy dron) przez DroneKit |
| `arm_and_takeoff(target_altitude)` | czeka na pre-arm checks, przełącza w `GUIDED`, uzbraja i startuje na zadaną wysokość (m) |
| `rtl_and_close()` | tryb `RTL` (powrót do miejsca startu) i zamknięcie połączenia MAVLink |
| `get_vehicle()` | zwraca surowy obiekt `dronekit.Vehicle` |

Używane przez `pipeline/missions/*`.
