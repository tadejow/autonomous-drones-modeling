# Drużyna `wolfpack`

| Plik | Funkcje | Opis |
|---|---|---|
| `__init__.py` | – | znacznik pakietu |
| `attacker.py` | `compute_commands(my_team, enemy_team, target_pos, current_time, game)` | „tarany” celowo zderzają się z obrońcami (zasada kamikaze działa w obie strony), `RUNNERS` biegaczy czeka na flankach i kończy atak |
| `defender.py` | `compute_commands(...)` | linia zaporowa `SCREEN_NORTH` m na północ od bazy; obrońca wychodzi tylko do realnego zagrożenia (czas do celu < `HORIZON` albo taran) |
| `defender.py` | `_screen(ids, target_pos)` | pozycje obrońców na linii zaporowej |
| `defender.py` | `_outside_base(point, target_pos)` | odsuwa punkt celowania na co najmniej `MIN_AIM_RADIUS` od celu |
