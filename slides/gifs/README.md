# GIF-y do wersji dla licealistów (`main_licealisci.tex`)

**Nagrywanie:** `python -m pipeline.presentation_gifs record --missing` (z katalogu głównego) uruchamia po kolei laby z SITL, nagrywa mapę SITL i wykres obok siebie, zapisuje GIF-y tutaj i od razu robi klatki. Szczegóły: [`pipeline/presentation_gifs/README.md`](../../pipeline/presentation_gifs/README.md).

Każdy slajd „… – nagranie z symulatora” ma ramkę **MIEJSCE NA GIF** z nazwą pliku. Wystarczy wrzucić GIF o tej nazwie do tego katalogu, zamienić go na klatki i skompilować:

```bash
cd slides
python gifs/gif_do_klatek.py          # wszystkie *.gif (albo: python gifs/gif_do_klatek.py 03_tsp)
pdflatex main_licealisci.tex          # dwa razy
```

Makro `\gifslot` samo wykrywa `klatki/<nazwa>/info.tex`: jest → animacja (pakiet `animate`, jak animacja kątów Eulera), brak → ramka. Animacje grają w Adobe Acrobat Reader; inne przeglądarki PDF pokazują pierwszą klatkę.

| Plik do wrzucenia | Slajd | Skrypt |
|---|---|---|
| `00_start.gif` (opcjonalnie) | Pierwszy lot | `labs/01_podstawy_ruchu/01_start.py`, `02_trajectory.py` |
| `00_serce.gif` (opcjonalnie) | Dron rysuje serce | `labs/02_fizyka_i_matematyka/03_parametric_shapes.py` |
| `01_wiatr.gif` | Misja 1 | `labs/02_fizyka_i_matematyka/04_physics_wind.py` |
| `02_skanowanie.gif` | Misja 2 | `labs/03_misje_autonomiczne/05_scan_area.py` |
| `03_tsp.gif` | Misja 3 | `labs/03_misje_autonomiczne/06_tsp_mission.py` |
| `04_poligon.gif` | Misja 4 | `labs/04_wizualizacja_3D/07_a_polygon_search.py` |
| `05_poscig.gif` | Misja 5 | `labs/04_wizualizacja_3D/07_b_pursuit.py` |
| `06_inspekcja.gif` | Misja 6 | `labs/04_wizualizacja_3D/07_c_cylinder_scan.py` |
| `07_cucker_smale.gif` | Misja 7 | `labs/05_uklady_autonomiczne/05_a_cucker_smale_model.py` |
| `08_rozdzielenie_roju.gif` | Misja 8 | `labs/05_uklady_autonomiczne/05_b_flock_split.py` |
| `09_arena.gif` | Misja 9 | `pipeline/drones_battle` (GUI `arena_gui.py`, SITL) |

Już wstawione (kopie z `pipeline/drones_battle/examples/`): `arena_kamikaze.gif` (02), `arena_omijanie.gif` (03), `arena_kleszcze_5v5.gif` (5v5/01).

`klatki/` jest generowany (w `.gitignore`). Skrypt zmniejsza GIF-y szersze niż 960 px i przy ponad 150 klatkach bierze co n-tą (fps dopasowany, czas trwania bez zmian). Nagrania najlepiej robić krótkie (10–20 s): każda klatka trafia do PDF-a.

| Skrypt | Opis |
|---|---|
| `gif_do_klatek.py` | `konwertuj(gif)`: GIF → `klatki/<nazwa>/frame_NNN.png` (paleta 256 kolorów) + `info.tex` (`\giffps`, `\giflast`); `main()`: wszystkie GIF-y albo podane nazwy |
