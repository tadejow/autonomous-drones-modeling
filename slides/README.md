# Slajdy wykładu (`slides/`)

Prezentacja Beamer „Matematyczne podstawy modelowania trajektorii lotu dronów”. Kompilacja z tego katalogu: `pdflatex main.tex`. Skompilowany PDF jest w `kurs/KPTLD_26_27/slajdy/`.

| Plik / katalog | Opis |
|---|---|
| `main.tex` | dokument główny; dołącza sekcje z `sections/` |
| `main_licealisci.tex` | wersja dla licealistów (9 misji, rysunki KPTLD, pytania do sali, miejsca na GIF-y); dołącza `sections_licealisci/` |
| [`sections_licealisci/`](sections_licealisci/README.md) | treść wersji dla licealistów |
| [`figures/`](figures/README.md) | rysunki z instrukcji KPTLD_05–12 |
| [`gifs/`](gifs/README.md) | GIF-y z nagrań i `gif_do_klatek.py` (GIF → klatki dla `animate`) |
| `beamerthemeUWr_white.sty` | motyw Beamer Uniwersytetu Wrocławskiego |
| `prezentacja_scenariusz.md` | scenariusz wykładu (45 min) z odwołaniami do nagrań z `labs/` |
| `prezentacja_scenariusz_licealisci.md` | ściąga do wersji dla licealistów: rytm 45 min, pytania do sali i odpowiedzi |
| [`sections/`](sections/README.md) | treść slajdów |
| [`images/`](images/README.md) | logotypy i klatki animacji kątów Eulera |
| [`screenshots/`](screenshots/README.md) | zdjęcia ilustracyjne do wstępu |

Ścieżki w `\includegraphics` / `\animategraphics` są względne wobec `slides/` – nie zmieniaj nazw plików ani katalogów.

Skrypt Pythona jest tylko w `gifs/` (`gif_do_klatek.py`). Klatki w `images/euler_frames/` generuje `generate_euler_gif.py` z katalogu głównego.
