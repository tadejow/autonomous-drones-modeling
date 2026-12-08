# Strategie testowe

Celowo zepsute strategie, którymi testy sprawdzają, że arena przeżyje błędy w kodzie studentów. Każdy plik ma jedną funkcję `compute_commands`.

| Plik | Zachowanie `compute_commands` | Oczekiwana reakcja areny |
|---|---|---|
| `crashing.py` | zawsze rzuca `ZeroDivisionError` | drony wiszą, drużyna przegrywa na czas |
| `garbage.py` | zwraca `NaN` i komendę dla nieistniejącego drona 99 | zawis, komenda dla obcego drona odrzucona |
| `hanging.py` | po 1 s wpada w nieskończoną pętlę | restart procesu strategii, arena nie zamarza |
| `with_game.py` | wymaga piątego parametru `game` | arena przekazuje `game` z `max_speed` |
