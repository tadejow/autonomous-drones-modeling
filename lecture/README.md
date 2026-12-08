# Skrypt wykładu (`lecture/`)

Źródła LaTeX skryptu do wykładu. Kompilacja z tego katalogu: `pdflatex main.tex` (dwa razy, dla spisu treści).

| Plik / katalog | Opis |
|---|---|
| `main.tex` | dokument główny; dołącza rozdziały z `skrypt/` |
| [`skrypt/`](skrypt/README.md) | rozdziały |
| [`figures/`](figures/README.md) | rysunki używane w rozdziałach |

Uwaga: `main.tex` dołącza `skrypt/chapter_3`, którego nie ma w repozytorium (`\include` pominie go z ostrzeżeniem).

Brak skryptów Pythona w tym katalogu.
