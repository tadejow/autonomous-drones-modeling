# Slajdy wykładu (`slides/`)

Prezentacja Beamer „Matematyczne podstawy modelowania trajektorii lotu dronów”. Kompilacja z tego katalogu: `pdflatex main.tex`. Skompilowany PDF jest w `kurs/KPTLD_26_27/slajdy/`.

| Plik / katalog | Opis |
|---|---|
| `main.tex` | dokument główny; dołącza sekcje z `sections/` |
| `beamerthemeUWr_white.sty` | motyw Beamer Uniwersytetu Wrocławskiego |
| `prezentacja_scenariusz.md` | scenariusz wykładu (45 min) z odwołaniami do nagrań z `labs/` |
| [`sections/`](sections/README.md) | treść slajdów |
| [`images/`](images/README.md) | logotypy i klatki animacji kątów Eulera |
| [`screenshots/`](screenshots/README.md) | zdjęcia ilustracyjne do wstępu |

Ścieżki w `\includegraphics` / `\animategraphics` są względne wobec `slides/` – nie zmieniaj nazw plików ani katalogów.

Brak skryptów Pythona w tym katalogu. Klatki w `images/euler_frames/` generuje `generate_euler_gif.py` z katalogu głównego.
