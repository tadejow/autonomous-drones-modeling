# Drużyny przykładowe (`teams/`)

Każda drużyna to pakiet z dwoma plikami: `attacker.py` (strategia ataku) i `defender.py` (strategia obrony). Obie udostępniają tę samą funkcję wywoływaną przez arenę 10 razy na sekundę:

```python
compute_commands(my_team, enemy_team, target_pos, current_time, game=None) -> {drone_id: (v_north, v_east, v_down)}
```

`tournament.py` bez argumentów rozgrywa turniej każdy z każdym wszystkich drużyn z tego katalogu.

| Katalog | Atak | Obrona |
|---|---|---|
| [`baseline/`](baseline/README.md) | szablon: prosto do celu | szablon: pościg za najbliższym |
| [`hunters/`](hunters/README.md) | przyciąganie do celu + odpychanie kulombowskie od obrońców | optymalny przydział + przechwycenie predykcyjne |
| [`tricksters/`](tricksters/README.md) | dwóch flankujących jako przynęta, opóźniony biegacz | straż na linii baza–atakujący |
| [`pincer/`](pincer/README.md) | zbiórka na okręgu i jednoczesne uderzenie z wielu kierunków | obrona strefowa z rezerwą |
| [`wolfpack/`](wolfpack/README.md) | „tarany” (kamikaze) + biegacze na flankach | linia zaporowa reagująca tylko na realne zagrożenia |

`__init__.py` – znacznik pakietu.
