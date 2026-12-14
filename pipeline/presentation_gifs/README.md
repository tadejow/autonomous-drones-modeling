# GIF-y do prezentacji dla licealistów (`pipeline/presentation_gifs`)

Jeden skrypt zarządzający nagrywa animacje do slajdów „… – nagranie z symulatora” w `slides/main_licealisci.tex`. Laby z `labs/` uruchamiają się **bez żadnych zmian**: nagrywarka podmienia tylko `plt.pause`, przez które wszystkie laby (i `DronePlotter`) rysują na żywo, i przy każdym odświeżeniu zapisuje klatkę. Domyślnie nagrywa ekran: **mapa SITL (MAVProxy) na lewej połowie, okno wykresu na prawej** (układ jak w `drones_battle/start_arena.sh`).

## Najprościej: jeden skrypt na VM z SITL

```bash
./pipeline/presentation_gifs/nagraj_gify.sh             # menu: wszystkie / brakujące / wybrane numery
./pipeline/presentation_gifs/nagraj_gify.sh --all       # misje 1-9 bez pytania (arena bez SITL)
./pipeline/presentation_gifs/nagraj_gify.sh --missing --arena-sitl
./pipeline/presentation_gifs/nagraj_gify.sh 01_wiatr 05_poscig
```

Dla każdego eksperymentu skrypt zatrzymuje poprzedni SITL, startuje świeży (jeden dron z `-w`, czyli czystym EEPROM, albo `start_swarm.sh` / `start_swarm_2.sh` dla roju), czeka na mapę MAVProxy, chowa terminale symulatorów (`xdotool`), nagrywa lab (mapa po lewej, wykres po prawej) i sprząta. Na końcu robi klatki i kompiluje `slides/main_licealisci.tex` (jeśli jest `pdflatex`). Ctrl+C przerywa i zabija symulatory. Gdy GIF nie powstanie, pyta: powtórzyć, pominąć czy skończyć. Logi SITL bez terminala: `pipeline/presentation_gifs/logs/`.

Opcje: `--with-optional` (także `00_start`, `00_serce`), `--arena-sitl` (Misja 9 na `start_arena.sh` + `arena_orchestrator --backend sitl`, hunters → tricksters; okno meczu trzeba zamknąć po walce), `--max-seconds N`, `--yes`, `--no-pdf`. Zmienne: `ARDUPILOT_DIR`, `ARDUPILOT_VENV` (domyślnie `~/venv-ardupilot`), `LAB_VENV` (domyślnie `<repo>/venv`), `SITL_TERMINAL`, `SITL_READY_S`, `SWARM_READY_S` (pauza po zgłoszeniu się wszystkich dronów roju, domyślnie 20 s). Przy rojach skrypt czeka, aż każdy dron wyśle heartbeat (`sitl_ready.py`). Dla roju 8 dronów zalecana VM z co najmniej 4 rdzeniami.

Tempo: nagranie kończy się 10 s po przełączeniu labu w RTL/LAND (lądowanie jest długie i nudne, dron w SITL ląduje sam, a skrypt i tak go zaraz zabija). Misje z waypointami lecą na SITL przyspieszonym x2 (`SITL_SPEEDUP`), pościg i roje w czasie rzeczywistym (ich pętle liczą czas zegarem). Lab `05_a`, który lata do Ctrl+C, dostaje Ctrl+C po 90 s (`SWARM_FLIGHT_S`). Zrzuty ekranu robi osobny wątek, więc nie spowalniają pętli labu.

Potrzebne: `sudo apt install wmctrl xdotool`.

## Ręcznie (menedżer w Pythonie)

Wszystko uruchamiamy z **katalogu głównego repozytorium**:

```bash
python -m pipeline.presentation_gifs list                 # sloty, skrypty, co już nagrane
python -m pipeline.presentation_gifs record --missing     # wszystkie brakujące po kolei (pyta przed każdym)
python -m pipeline.presentation_gifs record 01_wiatr      # jeden slot (można też: record 1)
python -m pipeline.presentation_gifs arena --kinematic    # Misja 9 bez SITL (~1 min)
python -m pipeline.presentation_gifs arena                # Misja 9 z najnowszego meczu z GUI / SITL
cd slides && pdflatex main_licealisci.tex                 # dwa razy; nagrane GIF-y są już w PDF-ie
```

Przed każdym slotem menedżer wypisuje, jaki symulator ma działać, i czeka na Enter (`s` = pomiń, `q` = koniec). Po nagraniu GIF trafia do `slides/gifs/<slot>.gif` i od razu jest zamieniany na klatki dla LaTeX-a (`slides/gifs/gif_do_klatek.py`).

## Sloty

| Slot | Lab | Symulator |
|---|---|---|
| `00_start` (opc.) | `labs/01_podstawy_ruchu/02_trajectory.py` | jeden dron: `sim_vehicle.py -v ArduCopter --console --map` |
| `00_serce` (opc.) | `labs/02_fizyka_i_matematyka/03_parametric_shapes.py` | jeden dron |
| `01_wiatr` | `labs/02_fizyka_i_matematyka/04_physics_wind.py` | jeden dron |
| `02_skanowanie` | `labs/03_misje_autonomiczne/05_scan_area.py` | jeden dron |
| `03_tsp` | `labs/03_misje_autonomiczne/06_tsp_mission.py` | jeden dron |
| `04_poligon` | `labs/04_wizualizacja_3D/07_a_polygon_search.py` | jeden dron |
| `05_poscig` | `labs/04_wizualizacja_3D/07_b_pursuit.py` | jeden dron |
| `06_inspekcja` | `labs/04_wizualizacja_3D/07_c_cylinder_scan.py` | jeden dron |
| `07_cucker_smale` | `labs/05_uklady_autonomiczne/05_a_cucker_smale_model.py` | `./labs/05_uklady_autonomiczne/start_swarm.sh` (3 drony) |
| `08_rozdzielenie_roju` | `labs/05_uklady_autonomiczne/05_b_flock_split.py` | `./labs/05_uklady_autonomiczne/start_swarm_2.sh` (8 dronów) |
| `09_arena` | nagranie meczu `.jsonl` → `drones_battle.replay --save` | GUI areny na SITL albo `--kinematic` (bez SITL) |

Kolejność w `record --all/--missing` jest taka, że najpierw idą wszystkie laby na jednym dronie (jeden `sim_vehicle.py` wystarczy, między labami warto zrobić w nim `rtl` albo zrestartować), potem rój 3, rój 8 i arena. Przy zmianie symulatora menedżer przypomina o `stop_swarm.sh`.

## Opcje `record`

| Opcja | Znaczenie |
|---|---|
| `--mode screen` | (domyślnie) mapa SITL + wykres obok siebie; Linux/WSLg: okna ustawia `wmctrl` (`sudo apt install wmctrl`), bez niego nagrywany jest cały ekran |
| `--mode plot` | tylko okno wykresu (np. gdy zrzut ekranu nie działa; nagrywarka sama przełącza się na ten tryb po błędzie zrzutu) |
| `--max-seconds 20` | długość GIF-a; dłuższe loty (TSP, skanowanie) są równomiernie przyspieszane |
| `--headless` | bez okien (backend Agg), tylko wykres |
| `--tail-after-rtl 10` | koniec nagrania N s po RTL/LAND, proces labu kończy się (0 = czekaj na koniec labu) |
| `--max-flight 300` | po N s nagrania wyślij labowi Ctrl+C (lab zwykle robi wtedy RTL) |
| `--optional` | z `--all`/`--missing`: także `00_start` i `00_serce` |
| `--yes` | nie pytaj przed slotami |
| `--no-frames` | nie zamieniaj GIF-ów na klatki |
| `--recording`, `--kinematic` | dla `09_arena`, jak w poleceniu `arena` |

Ctrl+C w trakcie lotu kończy nagrywanie i zapisuje to, co już jest (dron dalej leci w SITL – wylądowanie zostaje po stronie MAVProxy, np. `mode rtl`).

## Pliki

| Plik | Opis |
|---|---|
| `nagraj_gify.sh` | jeden start na VM: menu, restart SITL przed każdym eksperymentem, układ okien, nagrywanie, klatki, PDF |
| `__main__.py` | menedżer: `list`, `record`, `arena`, `frames` |
| `catalog.py` | `Slot` (nazwa, tytuł slajdu, lab, potrzebny SITL), `SLOTS`, `find(nazwa)` (przyjmuje też `1` → `01_wiatr`) |
| `recorder.py` | `Recorder`: podmiana `plt.pause`/`plt.show`/`plt.close`, łapanie klatek (ekran albo bufor wykresu), układ okien, zapis GIF-a z przerzedzeniem do `--max-seconds`; `run_script()` uruchamia lab przez `runpy`; można wołać bezpośrednio `python -m pipeline.presentation_gifs.recorder <lab.py> <out.gif>` |
| `screen.py` | `work_area()` (`wmctrl -d`), `find_map_title()` (okno „Map” MAVProxy), `place()`, `halves()`, `grab()` (`PIL.ImageGrab`) |
| `sitl_ready.py` | `wait_all(count, timeout_s)`: czeka na HEARTBEAT na portach 14550, 14560, … (jak w `start_swarm*.sh`); CLI `python -m pipeline.presentation_gifs.sitl_ready --count 8` |
| `arena.py` | `latest_recording()` (najnowszy `.jsonl` w `drones_battle/matches/**`), `play_kinematic()`, `make_gif()` |

Testowane bez SITL: lab z `DronePlotter` + atrapa okna „Map” na wirtualnym ekranie (Xvfb + openbox + wmctrl) oraz `arena --kinematic`. Z prawdziwym SITL nie było testu w tej sesji.
