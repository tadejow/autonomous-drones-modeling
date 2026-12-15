# GIF-y do prezentacji dla licealistów (`pipeline/presentation_gifs`)

Gotowe, dopracowane nagrania do slajdów `slides/main_licealisci.tex`. Każda misja ma tu **własny scenariusz pokazowy** (`showcase/`), napisany pod prezentację: laby w `labs/` zostają bez zmian, dla studentów. Każde nagranie to **prawdziwy ArduPilot SITL**: po lewej mapa MAVProxy ze wszystkimi dronami (w tych samych kolorach co w 3D, ze śladami i elementami sceny: pole, trasa, domy, balon, budynek), po prawej wizualizacja 3D scenariusza.

## Jak nagrać (labgate albo VM z SITL)

```bash
cd ~/autonomous-drones-modeling            # labgate: /home/tadejow/autonomous-drones-modeling
python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt   # raz
./pipeline/presentation_gifs/nagraj_gify.sh            # menu
./pipeline/presentation_gifs/nagraj_gify.sh --missing  # wszystkie brakujące po kolei
./pipeline/presentation_gifs/nagraj_gify.sh 2 5 9      # wybrane misje (s = start, h = serce)
./pipeline/presentation_gifs/nagraj_gify.sh --all --pdf
```

Dla każdego slotu skrypt sam: startuje świeże symulatory (binarka `build/sitl/bin/arducopter` z `ARDUPILOT_DIR`, domyślnie `/opt/ardupilot`, może być tylko do odczytu, bo każdy symulator pracuje w `~/.cache/presentation_gifs/sitl/I<n>`), otwiera jedną mapę MAVProxy podłączoną do wszystkich dronów, czeka na heartbeat każdego drona, uruchamia scenariusz pod nagrywarką, zapisuje `slides/gifs/<slot>.gif` i zatrzymuje SITL. Na końcu robi klatki dla LaTeX-a (`slides/gifs/gif_do_klatek.py`), z `--pdf` kompiluje slajdy. Nie ruszaj okien w trakcie nagrania (nagrywany jest ekran). Ctrl+C przerywa i sprząta symulatory.

Bez ekranu (np. przez `ssh`) skrypt sam uruchamia wirtualny ekran 1920×1080 (`Xvfb` + `openbox`, `sudo apt install xvfb openbox`); w sesji graficznej nagrywa zwykły ekran.

Potrzebne: `wmctrl` (układ okien), `python3-tk` (okno 3D), Python z MAVProxy i wxPython dla mapy (`ARDUPILOT_VENV`, domyślnie `$ARDUPILOT_DIR/venv`, potem `~/venv-ardupilot`), venv repo z `requirements.txt` (`LAB_VENV`, domyślnie `<repo>/venv`).

Menu i polecenia w Pythonie (z katalogu głównego repo):

```bash
python -m pipeline.presentation_gifs                  # menu
python -m pipeline.presentation_gifs list             # sloty i co już nagrane
python -m pipeline.presentation_gifs record 1 4 --pdf # wybrane sloty
python -m pipeline.presentation_gifs arena            # Misja 9 na SITL (hunters vs tricksters)
python -m pipeline.presentation_gifs arena --attacker NAZWA --defender NAZWA   # inne drużyny z drones_battle/teams
python -m pipeline.presentation_gifs arena --kinematic   # Misja 9 bez SITL (odtworzenie meczu, bez mapy)
python -m pipeline.presentation_gifs.sitl start --count 3 # sam SITL + mapa (do prób), stop: ... sitl stop
```

Opcje `record`/`menu`: `--speedup X` (nadpisuje przyspieszenie SITL ze scenariusza), `--max-seconds N` (długość GIF-a), `--yes` (po błędzie idź dalej), `--no-frames`, `--pdf`, `--arena-kinematic`. Zmienna `PRESENTATION_GIFS_DIR` zmienia katalog GIF-ów (np. do prób).

## Sloty

| Klawisz | Slot | Scenariusz | Drony | SITL | Co widać |
|---|---|---|---|---|---|
| s | `00_start` (opc.) | `m00_start` | 1 | x2 | start GUIDED, kwadrat 40 m, LAND; tryb i uzbrojenie w HUD |
| h | `00_serce` (opc.) | `m00_heart` | 1 | x2 | punkt zadany biegnie po krzywej serca, dron za nim |
| 1 | `01_wiatr` | `m01_wind` | 1 | x2 | strugi wiatru, wektor ciągu, kąt pochylenia, φ/θ, dryf; wiatr zmienia się w SITL (`SIM_WIND_*`) |
| 2 | `02_skanowanie` | `m02_scan` | 1 | x4 | kosiarka, ślad kamery na ziemi, pokrycie %, znaleziony turysta (też na mapie) |
| 3 | `03_tsp` | `m03_tsp` | 1 | x4 | trasa najbliższego sąsiada, potem 2-opt (−29 %), zrzut paczek, domy zielenieją |
| 4 | `04_poligon` | `m04_polygon` | 1 | x4 | linia zamiatania, punkty przecięcia (Tales), trasa vs prostokąt opisany, pokrycie |
| 5 | `05_poscig` | `m05_pursuit` | 1 | x1 | dwa dryfujące balony, przewidywany punkt spotkania, przechwycenie (balon rusza się też na mapie) |
| 6 | `06_inspekcja` | `m06_inspection` | 1 | x3 | helisa w AUTO z `DO_SET_ROI`, kamera na budynek, zdjęcia na elewacji, kurs ψ |
| 7 | `07_cucker_smale` | `m07_cucker_smale` | 5 | x1 | chaos → szyk, linie ψ(r) między dronami, wykres zgodności φ |
| 8 | `08_rozdzielenie_roju` | `m08_flock_split` | 8 | x1 | dwóch liderów, rój dzieli się (kolory grup także na mapie) i łączy |
| 9 | `09_arena` | `m09_arena` | 6 | x1 | prawdziwy mecz `drones_battle` (sędzia, strategie, SITL bez zmian) w stylu misji 1–8: linie obrońca → najbliższy atakujący, trafienia, odległość od celu, wynik; na mapie granica areny, cel, drużyny i krzyżyki w miejscach strąceń |

Układ ekranu: mapa zajmuje 45 % szerokości (arena: 40 %, bo jest wąska i długa), scena 3D resztę. GIF ma 1280 px szerokości i jedną wspólną paletę bez ditheringu, więc nieruchome fragmenty ekranu nie są zapisywane w każdej klatce (2–10 MB zamiast kilkudziesięciu).

## Pliki

| Plik | Opis |
|---|---|
| `nagraj_gify.sh` | start dla człowieka: znajduje ArduPilota (`/opt/ardupilot`, `~/ardupilot`), aktywuje venv repo, sprawdza zależności, woła menu albo `record` |
| `__main__.py` | polecenia `menu` (domyślne), `list`, `record`, `arena`, `frames` |
| `catalog.py` | sloty i ich scenariusze |
| `studio.py` | dla slotu: SITL + mapa → nagrywarka → stop SITL; Misja 9 na SITL |
| `sitl.py` | symulatory i mapa MAVProxy (działa z ArduPilotem tylko do odczytu) |
| `mavproxy_showcase.py` | moduł MAVProxy: drony w kolorach scenariusza ze śladami, scena od scenariusza (UDP) |
| `showcase.parm` | parametry SITL wspólne dla scenariuszy (bez failsafe GCS/baterii, częstsza telemetria) |
| `recorder.py` | nagrywarka ekranu: układ okien (mapa po lewej), klatki, GIF z przyspieszeniem do `--max-seconds`, wspólna paleta |
| `screen.py` | obszar ekranu (`wmctrl`), okna, zrzut ekranu |
| `sitl_ready.py` | czeka na HEARTBEAT wszystkich dronów |
| `arena.py` | GIF Misji 9 z nagrania meczu `.jsonl` (bez SITL) |
| `showcase/` | scenariusze `m00`–`m09` i ich silnik (`core.py`, `stage.py`, `flock.py`, `arena_view.py`, `palette.py`) |

### `catalog.py`

| Nazwa | Opis |
|---|---|
| `Slot` | `name`, `title`, `scenario`, `max_seconds`, `optional`; `gif` (ścieżka), `module`, `load()` (moduł scenariusza) |
| `SLOTS` | wszystkie sloty po kolei |
| `key(slot)` | klawisz w menu: numer misji, `s`/`h` dla opcjonalnych |
| `find(name)` | slot po nazwie albo klawiszu (`5` → `05_poscig`) |

### `studio.py`

| Nazwa | Opis |
|---|---|
| `record_scenario(slot, speedup, max_seconds, env)` | czyta ze scenariusza `HOMES`, `COLOURS`, `SPEEDUP` (oraz `ORIGIN`, `PARAM_FILES`, `MAP_FRACTION`, `EXTERNAL_WINDOW`), startuje SITL, nagrywa, zatrzymuje |
| `record_arena(slot, attacker, defender)` | Misja 9 z innymi drużynami (zmienne `SHOWCASE_ARENA_ATTACKER/DEFENDER`) |
| `run_cluster(spec, command, env)` | start SITL, czekanie na drony, polecenie we własnej grupie procesów, zawsze stop wszystkiego |
| `recorder_command(...)` | wywołanie nagrywarki (1280 px, 8 klatek/s, mapa 45 % szerokości) |
| `map_aspect(fraction)` | proporcje okna mapy, żeby moduł mapy dopasował widok |

### `sitl.py`

| Nazwa | Opis |
|---|---|
| `ardupilot_dir()` | `ARDUPILOT_DIR`, potem `/opt/ardupilot`, potem `~/ardupilot` |
| `ardupilot_python()` | Python do MAVProxy: `ARDUPILOT_VENV`, `<ardupilot>/venv`, `~/venv-ardupilot` |
| `Home(north, east, heading)` | pozycja startowa względem początku sceny |
| `ClusterSpec` | drony (`homes`), `speedup`, `colours`, moduł mapy i jego zmienne, pliki parametrów |
| `Cluster.check()` / `start()` / `wait_ready()` / `stop()` | sprawdzenie binarki i MAVProxy, start (każdy symulator we własnym katalogu, `--serial1` UDP 14550+10n dla dronekita, TCP 5760+10n dla mapy), heartbeat, stop |
| `stop_all()` | sprząta po wcześniejszym `start` (plik pid) |
| `row()`, `grid()` | proste formacje startowe |

### `mavproxy_showcase.py`

| Nazwa | Opis |
|---|---|
| `DroneGlyph` | dron na mapie: czworowirnikowiec w kolorze drona ze śladem, czytelny na zdjęciach satelitarnych; przyjmuje nowy kolor |
| `HideGrid` | wyłącza żółtą siatkę UTM (Ctrl+G w oknie mapy ją przywraca) |
| `marker_image(kind, colour, size)` | znaczniki: `balloon`, `ring`, `x`, `square`, `dot` |
| `ShowcaseMapModule` | zdarzenia UDP: `polyline`, `circle`, `marker`, `move`, `remove`, `clear`, `fit`, `recolour` |

### `recorder.py`

| Nazwa | Opis |
|---|---|
| `Recorder` | łapie ekran (mapa + wykres) w osobnym wątku, układa okna, zapisuje GIF |
| `set_capturing(on)` | scenariusz włącza nagrywanie, gdy zaczyna się akcja (bez startu i lądowania) |
| `Recorder.watch_output(start_on, stop_on)` | nagrywanie między wypisanymi liniami (`--start-on`, `--stop-on`) |
| `Recorder.place_external_window(regex)` | okno rysowane przez inny proces (arena) ląduje obok mapy (`--place-window`) |
| `_shared_palette(frames)` | jedna paleta dla całego GIF-a, kolory z `palette.key_colours()` zarezerwowane |
| `run_module(module, recorder, args)` / `run_script(...)` | uruchomienie modułu / pliku pod nagrywarką; po `--` argumenty modułu |

## Silnik scenariuszy (`showcase/`)

Układ współrzędnych sceny: północ, wschód (m) od początku sceny i wysokość nad ziemią, liczone z GPS każdego drona, więc wszystkie drony roju są w jednym układzie. Na wykresie x = wschód, y = północ (jak na mapie).

### `core.py`

| Nazwa | Opis |
|---|---|
| `Drone` | `position()`, `velocity()`, `attitude()`, `speed()`, `mode`; `arm_and_takeoff()`, `goto()`, `set_speed()`, `set_velocity()` (GUIDED, NED, opcjonalnie kurs), `track()` (punkt + prędkość: lot po krzywej), `look_at()` (`DO_SET_ROI`), `set_param()`, `upload_mission()`, `start_mission()`, `mission_item`, `return_home()`, `land()` |
| `waypoint()`, `change_speed()`, `region_of_interest()`, `clear_region_of_interest()` | elementy misji AUTO (te same na każdej wersji ArduPilota) |
| `connect(count)` | łączy się równolegle z dronami 0…count-1 |
| `take_off(drones, height, tick)` | start wszystkich, w międzyczasie rysowanie |
| `finish(drones, land)` | RTL albo LAND i rozłączenie |
| `MapLink` | rysowanie sceny na mapie MAVProxy: `polyline`, `marker`, `move`, `circle`, `remove`, `recolour`, `clear`, `fit` |

### `stage.py`

| Nazwa | Opis |
|---|---|
| `Stage(title, subtitle, extent, view, ...)` | figura: nagłówek, scena 3D z podłożem jak mapa (siatka, skala, strzałka N, opcjonalna miarka wysokości), HUD; stała szerokość 10,4 cala niezależnie od DPI ekranu |
| `Stage.ground_polygon()`, `line()`, `points()`, `label()`, `box()`, `arrow()`, `height_ruler()` | elementy sceny |
| `Stage.legend_entry()`, `hud()`, `hud_span()`, `flash()`, `pulse()`, `on_tick()` | legenda, pasek wartości, komunikat, rozchodzące się pierścienie, małe animacje |
| `Stage.action()`, `mission_time()`, `clock()`, `tick()`, `hold()`, `finish()` | czas (symulacji) i klatki; `action()` włącza nagrywanie i czyści ślady ze startu |
| `Trail` | ślad z zanikającym ogonem, delikatną poświatą i cieniem na ziemi; `clear()`, `recolour()` |
| `Quad` | czworowirnikowiec rysowany z prawdziwej orientacji (φ, θ, ψ) z linią do ziemi; `recolour()` |
| `WindField` | strugi powietrza płynące z wiatrem (konwencja ArduPilota: kierunek, z którego wieje) |
| `Swath` | pasy „widziane przez kamerę”, przycięte do pola (`clip_convex`) |
| `Sparkline` | mały wykres wielkości w czasie w pasku HUD |
| `tint()`, `every()`, `rotation()` | jaśniejszy odcień, „co N sekund”, macierz obrotu z kątów Eulera |

### `flock.py`

| Nazwa | Opis |
|---|---|
| `Flock` | model Cuckera-Smale'a na dronach SITL: `psi(r)`, `measure()`, `step(dt)`, `command()`, `fly_leader()`, `set_groups()`, `scatter()`, `alignment()`, `min_distance()` |
| `FlockView` | drony, ślady i linie ψ(r) między dronami, które się słuchają; `recolour()` |
| `run(stage, flock, until, before_step, view, after_step)` | pętla: pomiar, liderzy, krok modelu, polecenia, rysowanie |

### `arena_view.py`

| Nazwa | Opis |
|---|---|
| `ArenaShowcase` | zamiennik `VisualizerProcess` z `drones_battle` (te same wywołania: `new_match`, `publish`, `show_final`): scena w osobnym procesie, mapa, start i koniec nagrania |
| `ArenaView` | scena 3D meczu: granica areny, cel z kulą trafienia, ślady, linie obrońca → najbliższy atakujący, trafienia, HUD i wykres odległości od celu |
| `draw_map(link, config)` | granica areny, cel, koło obrońców i pola startowe na mapie MAVProxy |
| `describe(line)`, `result_text(banner)` | zdarzenia i wynik meczu po polsku |

### `palette.py`

| Nazwa | Opis |
|---|---|
| `INK`, `MUTED`, `RULE`, `ACCENT`, `ORANGE`, `GREEN`, `RED`, `SAND`, `SKY`, `GRID`, `GROUND` | jedna spokojna paleta dla 3D i mapy |
| `DRONE_COLOURS`, `drone_colours(n)`, `rgb(hex)` | kolory dronów (te same na mapie i w 3D) |
| `key_colours()` | kolory, które w GIF-ie muszą zostać dokładnie takie same (także drobne akcenty) |

Scenariusz może zdefiniować `HOMES` (pozycje startowe, `sitl.Home`), `COLOURS` i `SPEEDUP`, a w razie potrzeby `ORIGIN`, `PARAM_FILES`, `MAP_FRACTION` i `EXTERNAL_WINDOW` (Misja 9); resztę robi studio.
