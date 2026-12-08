# `pipeline.swarm` – roje

| Plik | Opis |
|---|---|
| `__init__.py` | pusty znacznik pakietu |
| `cucker_smale.py` | model flokowania Cuckera–Smale'a (bez SITL, czysta symulacja) |

## `cucker_smale.py`

| Nazwa | Opis |
|---|---|
| `CuckerSmaleBoid(id, initial_position, initial_velocity)` | pojedynczy agent roju |
| `CuckerSmaleBoid.update_velocity(boids, dt, alpha, beta)` | nowa prędkość z uśrednienia prędkości sąsiadów ważonego odległością |
| `CuckerSmaleBoid.update_position(dt)` | krok Eulera pozycji |
| `SwarmManager()` | kontener roju |
| `SwarmManager.add_boid(id, pos, vel)` | dodaje agenta |
| `SwarmManager.step(dt)` | jeden krok symulacji całego roju |

Wersja na wielu instancjach SITL: `labs/05_uklady_autonomiczne/`.
