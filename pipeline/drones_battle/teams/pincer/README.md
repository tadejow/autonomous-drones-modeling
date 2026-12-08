# Drużyna `pincer`

| Plik | Funkcje | Opis |
|---|---|---|
| `__init__.py` | – | znacznik pakietu |
| `attacker.py` | `compute_commands(my_team, enemy_team, target_pos, current_time, game)` | atak kleszczowy: zbiórka na okręgu `STAGE_RADIUS` wokół celu, potem jednoczesne uderzenie z wielu kierunków |
| `attacker.py` | `_assign_bearings(my_team)` | rozkłada kierunki podejścia w wachlarzu `FAN_DEG` (posortowane po E, by trasy się nie krzyżowały) |
| `attacker.py` | `_staging_point(drone_id, target_pos)` | punkt zbiórki drona na okręgu |
| `defender.py` | `compute_commands(...)` | obrona strefowa: posterunki na półokręgu od strony ataku i rezerwa przy bazie; zagrożenia uszeregowane po czasie do celu |
| `defender.py` | `_posts(ids, target_pos)` | położenia posterunków |
