# Skrypty powłoki (`scripts/`)

Skrypty dla Linuksa / WSL2 z zainstalowanym ArduPilotem (`~/ardupilot`). Arena walk dronów ma własne skrypty: `pipeline/drones_battle/start_arena.sh` i `stop_arena.sh`.

| Skrypt | Opis |
|---|---|
| `launch_single.sh` | uruchamia jedną instancję SITL (ArduCopter, Wrocław) z konsolą i mapą MAVProxy; potem w drugim terminalu np. `python3 -m pipeline.missions.physics_demo` |
| `launch_swarm_split.sh` | uruchamia 3 instancje SITL do demonstracji roju |
| `record_master.sh` | nagrywa eksperymenty z `pipeline/missions/` (`physics_demo`, `heart_trajectory`, `search_rescue`): SITL + mapa MAVProxy na lewej połowie ekranu, wykres na prawej, zapis pulpitu `ffmpeg` do `nagrania/<moduł>.mp4` |

Uwaga: `record_master.sh` na początku i na końcu wykonuje `killall -9 sim_vehicle.py waf mavproxy.py python3 ffmpeg`, czyli zamyka **wszystkie** procesy `python3` użytkownika. Nie uruchamiaj go obok innej pracy w Pythonie.

Brak funkcji Pythona w tym katalogu.
