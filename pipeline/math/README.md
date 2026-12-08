# `pipeline.math` – matematyka, geodezja, trajektorie

| Plik | Opis |
|---|---|
| `__init__.py` | pusty znacznik pakietu |
| `geodesy.py` | przeliczenia WGS84 (GPS) ↔ lokalny układ NED ↔ ENU, bez zależności od DroneKit |
| `physics.py` | `get_location_meters` na obiektach DroneKit (korzysta z `geodesy.py`) |
| `trajectory.py` | generatory punktów trajektorii (helisa, skan poligonu) |
| `algorithms.py` | heurystyka TSP i ścieżka pokrycia poligonu |

## `geodesy.py`

| Nazwa | Opis |
|---|---|
| `GeoOrigin(lat_deg, lon_deg, alt_amsl_m)` | dataclass: początek lokalnego układu NED |
| `gps_to_ned(origin, lat_deg, lon_deg, alt_amsl_m)` | pozycja GPS → metry (North, East, Down) względem `origin` (przybliżenie równoodległościowe) |
| `ned_to_gps(origin, north, east, down)` | odwrotność `gps_to_ned`; zwraca `(lat, lon, alt_amsl)` |
| `ned_to_enu(vec)` | (N, E, D) → (E, N, Up), prawoskrętny układ do wykresów 3D |
| `haversine_m(lat1, lon1, lat2, lon2)` | odległość po kole wielkim (punkt odniesienia w testach) |

## `physics.py`

| Funkcja | Opis |
|---|---|
| `get_location_meters(original_location, d_north, d_east)` | przesuwa `LocationGlobal(Relative)` o wektor w metrach i zwraca nowy obiekt tego samego typu |

## `trajectory.py`

| Funkcja | Opis |
|---|---|
| `generate_helix(radius, altitude_step, num_points)` | punkty (x, y, z) linii śrubowej |
| `generate_polygon_scan(points, spacing)` | prototyp ścieżki skanowania poligonu metodą ray-casting |

## `algorithms.py`

| Funkcja | Opis |
|---|---|
| `tsp_nearest_neighbor(points, start_idx)` | zachłanne rozwiązanie problemu komiwojażera (najbliższy sąsiad) |
| `ray_casting_coverage(polygon_points, line_spacing)` | węzły ścieżki „kosiarki” (boustrophedon) pokrywającej poligon |
