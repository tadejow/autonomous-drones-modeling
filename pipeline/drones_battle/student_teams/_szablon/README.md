# Szablon zgłoszenia studenta

Skopiuj ten katalog jako `student_teams/<numer_indeksu>/` i uzupełnij strategie. Pełne zasady: [`../README.md`](../README.md).

| Plik | Funkcje | Opis |
|---|---|---|
| `attacker.py` | `compute_commands(my_team, enemy_team, target_pos, current_time)` | strategia, gdy drużyna atakuje; szablon leci prosto do celu na wysokości `CRUISE_ALT` z prędkością `CRUISE_SPEED` |
| `defender.py` | `compute_commands(my_team, enemy_team, target_pos, current_time)` | strategia, gdy drużyna broni; szablon goni najbliższego atakującego |
| `team.toml` | – | opcjonalnie: nazwa drużyny i autorzy (pokazywane w GUI) |

`compute_commands` zwraca `{drone_id: (v_north, v_east, v_down)}` w m/s; wywoływana 10 razy na sekundę, musi trwać < 30 ms.
