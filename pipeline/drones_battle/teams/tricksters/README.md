# Drużyna `tricksters`

| Plik | Funkcje | Opis |
|---|---|---|
| `__init__.py` | – | znacznik pakietu |
| `attacker.py` | `compute_commands(my_team, enemy_team, target_pos, current_time, game)` | dwaj skrajni (flankujący) lecą szerokimi łukami na wschód i zachód od bazy i nurkują na cel; środkowy (biegacz) czeka `RUNNER_DELAY` s i leci prosto |
| `defender.py` | `compute_commands(...)` | każdy obrońca pilnuje „swojego” atakującego, stojąc na odcinku baza–atakujący w odległości `GUARD_RADIUS` od bazy, a w zasięgu `STRIKE_RANGE` przechodzi do przechwycenia |
