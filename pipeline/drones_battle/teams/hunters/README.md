# Drużyna `hunters`

| Plik | Funkcje | Opis |
|---|---|---|
| `__init__.py` | – | znacznik pakietu |
| `attacker.py` | `compute_commands(my_team, enemy_team, target_pos, current_time, game)` | przyciąganie do celu + odpychanie kulombowskie `K·r/‖r‖³` od obrońców (to samo co unikanie kolizji w module 05) |
| `defender.py` | `compute_commands(...)` | przechwycenie predykcyjne (`strategy_utils.intercept_time`, równanie z `07_b_pursuit.py`) z optymalnym przydziałem obrońca–atakujący |
| `defender.py` | `_assignment(defenders, attackers, speed)` | sprawdza wszystkie permutacje przydziału i wybiera minimalizującą najpóźniejsze przechwycenie (minimax), potem sumę czasów |
