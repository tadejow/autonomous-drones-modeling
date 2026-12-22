# Walki Dronów 3 vs 3 (`pipeline/drones_battle`)

Środowisko turniejowe dla studentów: 3 drony atakujące kontra 3 drony broniące bazy. Studenci piszą jedną funkcję `compute_commands`, a arena wywołuje ją 10 razy na sekundę, pilnuje zasad gry, ogranicza prędkości i rysuje przebieg walki. Fizyka pochodzi z ArduPilot SITL albo, do szybkich testów, z prostego modelu kinematycznego.

Zgodnie z resztą kursu kod jest po angielsku (PEP 8, type hints), a dokumentacja po polsku. Szczegółowe uzasadnienie decyzji znajduje się w `ideas/walki_dronów/plan_implementacji.md`.

---

## Szybki start

Wszystkie polecenia uruchamiamy z **katalogu głównego repozytorium**.

### GUI: drużyny studentów, walki i turnieje

```bash
python -m pipeline.drones_battle.arena_gui
```

1. Zgłoszenia studentów (katalogi `<numer_indeksu>/` albo pliki `<numer_indeksu>.zip`) wrzucamy do [`student_teams/`](student_teams/README.md). Tam też jest dokładny opis, jak student ma przygotować swój katalog, oraz szablon `_szablon/`.
2. GUI rozpakowuje ZIP-y i sprawdza każdą drużynę w osobnym procesie (czy są `attacker.py` i `defender.py`, czy się importują, czy zwracają poprawne komendy w 3 vs 3 i 5 vs 5, ile trwa wywołanie). Status: zielony OK, pomarańczowy z uwagami, czerwony BŁĄD (dwuklik = szczegóły z tracebackiem z kodu studenta).
3. **Walka**: wybierz drużynę atakującą i broniącą, kliknij *Walka*. Okno 3D pokazuje mecz (domyślnie jako „transmisję”, opis niżej); po zamknięciu okna wynik jest w dzienniku.
4. **Turniej**: zaznacz drużyny (pole wyboru przy nazwie, spacja albo *Zaznacz poprawne*) i kliknij *Turniej*. Każda para gra w obu rolach (`rundy na parę` razy). Mecze lecą jeden po drugim w tym samym oknie 3D, a po ostatnim otwiera się okno z **tabelą wyników**, macierzą „kto kogo pokonał” i listą meczów (dwuklik = powtórka).
5. Panel **Mecz**: format 3 vs 3 / 5 vs 5, fizyka (model kinematyczny albo ArduPilot SITL), tempo (1×, 2×, 4× albo bez wizualizacji; SITL zawsze 1×) i *Widok*: transmisja ze zbliżeniami, dwie kamery albo dwie kamery i mapa z góry (przydatna bez mapy MAVProxy). Pauzę po meczu i liczbę rund ustawia się w panelu **Turniej**. *Przerwij* (na dole okna) zatrzymuje mecz lub turniej (wyniki częściowe też są pokazywane), *Powtórka* odtwarza ostatnią walkę, a *Nagranie…* dowolny plik `.jsonl`.
6. Panel **ArduPilot SITL**: kwadraty z numerami SysID pokazują, które symulatory odpowiadają (kolor drużyny = jest `HEARTBEAT`, szary z przerywaną ramką = brak odpowiedzi, pomarańczowa ramka = zły SysID), pod nimi tryb lotu i porty, na których łączy się DroneKit. *Uruchom* / *Zatrzymaj* wywołują `start_arena.sh` / `stop_arena.sh` dla wybranego formatu (tylko Linux/WSL); po uruchomieniu stan odświeża się co 5 s, aż wszystkie drony odpowiedzą. *Sprawdź drony* robi to na żądanie. Przed każdą walką i turniejem na SITL GUI samo sprawdza drony i pyta, czy zaczynać, jeśli któregoś brakuje (zamiast czekać minutę na timeout DroneKit). *Wiatr* ustawia `SIM_WIND_SPD` i `SIM_WIND_DIR` symulatorów na czas meczu (0 m/s wyłącza wiatr ustawiony wcześniej). To samo sprawdzenie bez GUI: `python -m pipeline.drones_battle.core.sitl_probe`.
7. Wyniki i nagrania lądują w `matches/gui/turniej_<data>/`: `wyniki.md`, `tabela.csv`, `mecze.csv` oraz `.jsonl` każdego meczu.

Bez GUI to samo da się zrobić z wiersza poleceń:

```bash
python -m pipeline.drones_battle.core.submissions             # sprawdzenie wszystkich katalogów studentów
python -m pipeline.drones_battle.tournament --submissions --rounds 2
```

### Bez symulatora (Windows, Linux, macOS)

```bash
# Jeden mecz z podglądem 3D w czasie rzeczywistym
python -m pipeline.drones_battle.arena_orchestrator --backend kinematic

# Mecz bez okien, tak szybko jak się da
python -m pipeline.drones_battle.arena_orchestrator --backend kinematic --fast --no-viz

# Własna strategia (ścieżka do pliku lub nazwa modułu)
python -m pipeline.drones_battle.arena_orchestrator --backend kinematic \
    --attacker moj_atak.py --defender pipeline.drones_battle.teams.hunters.defender

# Turniej każdy z każdym wszystkich drużyn z katalogu teams/
python -m pipeline.drones_battle.tournament --rounds 10
```

### Z ArduPilot SITL (Linux / WSL2)

```bash
./pipeline/drones_battle/start_arena.sh          # 6 symulatorów + zbiorcza mapa MAVProxy (okno 1)
python -m pipeline.drones_battle.arena_orchestrator --backend sitl   # okna 2 i 3
./pipeline/drones_battle/stop_arena.sh           # sprząta tylko procesy areny
```

Po starcie widać tylko dwa okna, które razem wypełniają ekran: mapa MAVProxy na lewej połowie i okno z widokami 3D na prawej. Terminale symulatorów startują zminimalizowane na pasku zadań (`xfce4-terminal --minimize` lub `xterm -iconic`). Mapę ustawia `wmctrl` (`sudo apt install wmctrl`; bez niego mapa otworzy się w domyślnym miejscu), a okno 3D ustawia samo orkiestrator (`window_layout` w `arena_config.toml`).

Orkiestrator najpierw otwiera okno 3D i dopiero gdy jest na ekranie, uzbraja drony. Start i odliczanie widać już w oknie 3D.

**Wymagania maszyny (szacunek, nie pomiar):** 3 vs 3 na SITL to 6 procesów ArduCopter, 7 instancji MAVProxy (6 przy symulatorach + mapa z wxPython), orkiestrator z 6 połączeniami DroneKit, 2 procesy strategii i proces okna 3D, a do tego pulpit zdalny. Rozsądne minimum to **6 GB RAM i 4 vCPU**, płynnie: **8 GB i 4–6 vCPU**. Dla 5 vs 5 (10 symulatorów): **8 GB minimum, 12 GB płynnie, 6–8 vCPU**. Rzeczywiste zużycie w trakcie meczu sprawdzisz poleceniem `free -h` albo `ps -eo rss= | awk '{s+=$1} END {print s/1024 " MB"}'`.

**Widok „transmisja”** (domyślny, `style = "broadcast"` w `[visualization]`): jedna kamera prowadzona przez „reżysera” (`core/director.py`). Zwykle to plan ogólny obejmujący wszystkie drony w powietrzu i cel. Gdy dzieje się coś ciekawego, kamera płynnie robi zbliżenie na kilka sekund i podpisuje moment na żółtym pasku: strącenie lub zderzenie kamikadze, atakujący blisko celu, pojedynek (atakujący i obrońca bliżej niż 9 m), ostry zwrot albo gwałtowna zmiana prędkości (przyspieszenie > 4,5 m/s²). Ważniejszy moment przerywa mniej ważny. Obok: minimapa z prostokątem kadru, liczba dronów w powietrzu, odległość najbliższego atakującego od celu i lista ostatnich momentów meczu. Kolory: atakujący terakota, obrońcy oliwkowa zieleń, cel musztardowy, tło jak papier (paleta w `palette.py`, wspólna z GUI). Każda klatka jest rysowana w całości (ok. 70–130 ms), więc na słabej maszynie lepszy bywa widok klasyczny.

**Widok „dwie kamery”** (`style = "classic"`): dwa stałe widoki 3D (od strony obrońców i atakujących), opcjonalnie mapa z góry (`topdown = true`). Ma legendę (szary X = zestrzelony, x = miejsce kolizji, kula = cel), a przy każdym dronie jego numer SysID. Na słabej maszynie numery można wyłączyć (`drone_labels = false` w `arena_config.toml`). W prawym dolnym rogu okna widać opóźnienie obrazu względem areny, liczbę klatek na sekundę, czas rysowania klatki (`draw`), czas przeniesienia jej na ekran (`screen`, czyli praca GUI i serwera X) oraz liczbę pełnych przerysowań. Ten widok rysuje tylko ruchome elementy na zapamiętanym tle (blitting), więc opóźnienie powinno wynosić około 0,05 s; wartości powyżej ok. 0,3 s oznaczają przeciążoną maszynę. Jeśli przeważa `screen`, wąskim gardłem jest pulpit zdalny, a nie Python. Po meczu na SITL orkiestrator ostrzega też, jeśli telemetria spóźniała się względem symulatorów o więcej niż 1 s (`telemetry_lag_max_s` w statystykach).

Na mapie atakujący są pomarańczowi, a obrońcy zieloni (jak w widokach 3D), z numerem SysID przy ikonie. Robi to mały moduł MAVProxy z tego repozytorium (`mavproxy_arena.py`), który też dopasowuje widok do wszystkich dronów, gdy tylko się pojawią. Jeśli przesuniesz albo przybliżysz mapę, wpisz w konsoli `arena-map` polecenie `arena center`, a widok wróci nad drony.

Przy każdym zestrzeleniu orkiestrator wysyła do tego modułu krótką wiadomość UDP (port `map_events_port`, domyślnie 14800). Zestrzelone drony znikają z mapy, a w miejscu zderzenia pojawia się eksplozja z numerami zniszczonych dronów (np. `1+4` przy zderzeniu kamikaze). Po 3 s eksplozja zmienia się w mały, przygaszony znacznik, który zostaje do końca meczu. Na starcie kolejnego meczu wszystkie drony wracają, a stare eksplozje znikają.

Terminal wybierany jest automatycznie (najpierw `xfce4-terminal`, potem `xterm`); można go wymusić przez `ARENA_TERMINAL=xterm`, a `ARENA_TERMINAL=none` uruchamia symulatory bez okien (logi w `logs/`). Skrypt nigdy nie zabija terminali użytkownika (`stop_arena.sh` korzysta z pliku `.arena_pids`).

### Na komputerze w pracowni (zdalnie przez labgate)

Labgate daje pełny pulpit, więc wszystko działa jak lokalnie. Skrypt sam wybierze `xfce4-terminal` (pulpit XFCE, jak w module 05):

```bash
cd ~/autonomous-drones-modeling && git checkout main && git pull
source venv/bin/activate          # pierwszy raz: python3 -m venv venv
pip install -r requirements-sitl.txt   # dronekit itd. + pexpect i MAVProxy dla sim_vehicle.py
pip install tomli                 # tylko dla Pythona < 3.11
# Symulatory i mapa MAVProxy startują w ~/venv-ardupilot (środowisko z instalatora ArduPilota,
# ma wxPython potrzebny mapie), jeśli istnieje; inne miejsce: ARDUPILOT_VENV=/ścieżka.
# Bez wxPython skrypt pomija mapę i podpowiada --topdown (mapa z góry w oknie 3D).
./pipeline/drones_battle/start_arena.sh
python -m pipeline.drones_battle.arena_orchestrator --backend sitl
```

Terminale SITL zminimalizują się, a na ekranie zostaną mapa MAVProxy (lewa połowa, okno 1) i figura z dwoma widokami 3D (prawa połowa, okna 2 i 3). Jeśli obraz przez labgate jest za wolny, dodaj `--no-viz`, a mecz obejrzyj potem przez `replay`.

### Powtórka meczu

Każdy mecz jest zapisywany w `matches/<data>.jsonl`.

```bash
python -m pipeline.drones_battle.replay pipeline/drones_battle/matches/<plik>.jsonl
python -m pipeline.drones_battle.replay <plik>.jsonl --save walka.gif --step 5
python -m pipeline.drones_battle.replay <plik>.jsonl --style classic --topdown   # dwie kamery i mapa z góry
```

### Przykładowe walki

Nagrane na backendzie kinematycznym (bez SITL) z drużynami z `teams/`, losowe przesunięcie startu do 3 m, przy wcześniejszym ustawieniu areny (drużyny 150 m od siebie, drony co 5–6 m). Obok każdego GIF-a leży nagranie `.jsonl`, które można odtworzyć przez `replay`. GIF-y (widok „transmisja”) odtwarzane są w czasie rzeczywistym (co druga klatka, 5 kl./s).

| Plik | Atak → obrona | Wynik | Co widać |
|---|---|---|---|
| [01](examples/01_baseline_vs_baseline.gif) | baseline → baseline | atakujący, 15,7 s | szablony studentów: proste lecenie do celu kontra pościg za najbliższym |
| [02](examples/02_baseline_vs_hunters_kamikaze.gif) | baseline → hunters | obrońcy, 8,4 s | optymalny przydział i przechwycenie predykcyjne: trzy zderzenia kamikaze naraz |
| [03](examples/03_hunters_evade_tricksters.gif) | hunters → tricksters | atakujący, 22,8 s | odpychanie kulombowskie od obrońców pozwala ominąć straż i dotrzeć do celu |
| [04](examples/04_tricksters_decoy_vs_hunters.gif) | tricksters → hunters | obrońcy, 12,7 s | atak z flank i opóźniony „biegacz” nie przechodzi przez przechwytywanie |
| [05](examples/05_tricksters_vs_tricksters.gif) | tricksters → tricksters | obrońcy, 22,2 s | straż na linii baza–atakujący wyłapuje kolejno flankujących i biegacza |

![Atakujący omijają straż](examples/03_hunters_evade_tricksters.gif)

Nowe nagranie:

```bash
python -m pipeline.drones_battle.arena_orchestrator --backend kinematic --fast --no-viz     --attacker pipeline.drones_battle.teams.hunters.attacker     --defender pipeline.drones_battle.teams.tricksters.defender --seed 0 --jitter 3 --record walka.jsonl
python -m pipeline.drones_battle.replay walka.jsonl --save walka.gif --step 2 --fps 5
```

### Walki 5 vs 5

Konfiguracja `arena_config_5v5.toml` (atakujący SysID 1–5, obrońcy 6–10) działa z tym samym kodem; wystarczy dodać `--config`:

```bash
python -m pipeline.drones_battle.arena_orchestrator --backend kinematic --config pipeline/drones_battle/arena_config_5v5.toml
python -m pipeline.drones_battle.tournament --config pipeline/drones_battle/arena_config_5v5.toml --rounds 6
# SITL: 10 symulatorów (porty 14550..14640, mapa 14650..14740)
ARENA_CONFIG=pipeline/drones_battle/arena_config_5v5.toml ./pipeline/drones_battle/start_arena.sh
python -m pipeline.drones_battle.arena_orchestrator --backend sitl --config pipeline/drones_battle/arena_config_5v5.toml
```

| Plik | Atak → obrona | Wynik | Co widać |
|---|---|---|---|
| [01](examples/5v5/01_pincer_vs_pincer.gif) | pincer → pincer | atakujący, 21,7 s | atak kleszczowy: zbiórka na okręgu 42 m i jednoczesne uderzenie z pięciu kierunków przeciążają obronę strefową |
| [02](examples/5v5/02_wolfpack_vs_hunters.gif) | wolfpack → hunters | atakujący, 19,5 s | „tarany” wymieniają się z obrońcami 1:1, a biegacz z flanki wchodzi w lukę |
| [03](examples/5v5/03_hunters_vs_pincer.gif) | hunters → pincer | obrońcy, 25,1 s | długa walka: obrona strefowa z rezerwą łapie atakujących omijających straż |
| [04](examples/5v5/04_hunters_vs_wolfpack.gif) | hunters → wolfpack | atakujący, 18,6 s | odpychanie od obrońców przebija linię zaporową |
| [05](examples/5v5/05_wolfpack_vs_pincer.gif) | wolfpack → pincer | obrońcy, 21,1 s | obrońcy z posterunków nie dają się staranować, biegacze giną przy bazie |

![Atak kleszczowy 5 vs 5](examples/5v5/01_pincer_vs_pincer.gif)

### Drużyny przykładowe (`teams/`)

| Drużyna | Atak | Obrona |
|---|---|---|
| `baseline` | szablon: prosto do celu | szablon: pościg za najbliższym |
| `hunters` | przyciąganie do celu + odpychanie kulombowskie od obrońców | optymalny przydział (permutacje, minimax czasu) + przechwycenie predykcyjne |
| `tricksters` | dwóch flankujących jako przynęta, opóźniony biegacz | straż na linii baza–atakujący, uderzenie z bliska |
| `pincer` | zbiórka na okręgu wokół celu i jednoczesne uderzenie z wielu kierunków | obrona strefowa: posterunki na półokręgu + rezerwa przy bazie, ranking zagrożeń po czasie do celu |
| `wolfpack` | „tarany” celowo zderzają się z obrońcami (kamikaze działa w obie strony), biegacze czekają na flankach | linia zaporowa, która wysyła obrońcę tylko do realnych zagrożeń (czas do celu < 14 s lub taran) |

Turniej 5 vs 5 (6 rund na parę, 150 meczów, drużyny 200 m od siebie, drony co 15 m): hunters 162 pkt, wolfpack 90, tricksters 90, pincer 90, baseline 18; atakujący wygrywają 35% meczów.

---

## Zasady gry

| Zasada | Wartość domyślna |
|---|---|
| Drużyny | atakujący SysID 1, 2, 3 (północ), obrońcy SysID 4, 5, 6 (baza, południe), 200 m odstępu; drony w rzędzie co 20 m (5 vs 5: co 15 m) |
| Cel atakujących | punkt 10 m nad bazą obrońców; wygrana, gdy żywy atakujący zbliży się na < 5 m |
| Zestrzelenie | obrońcy to **drony kamikaze**: gdy obrońca zbliży się do atakującego na < 2 m, giną oba (tryb `LAND` lub swobodny spadek); jeden obrońca może zniszczyć tylko jednego atakującego |
| Wygrana obrońców | wszyscy atakujący zestrzeleni albo minęło 120 s |
| Reguła anty-campingowa | obrońca w kuli 8 m wokół celu nie strzela i jest z niej wypychany |
| Prędkość | maks. 10 m/s (moduł wektora 3D), w pionie 3 m/s |
| Geofence | N ∈ [-40, 210] m, E ∈ [-60, 60] m, wysokość 3–40 m (miękkie ściany) |

**Kolejność rozstrzygania w jednym ticku:** najpierw zestrzelenia (wszystkie jednocześnie), potem dotarcie do celu tylko przez atakujących, którzy przeżyli, potem „wszyscy atakujący zestrzeleni”, na końcu limit czasu. Zestrzelenie i dotarcie w tym samym ticku liczy się więc na korzyść obrońców.

Wszystkie liczby są w `arena_config.toml`. Ustawienia `mutual_kill = false` i `defender_exclusion_radius_m = 0` dają zasady dokładnie jak w pierwotnej specyfikacji (obrońcy nieśmiertelni).

---

## API dla studentów

Szablony: `team_attacker.py` i `team_defender.py`. Każdy zawiera jedną czystą funkcję:

```python
def compute_commands(my_team: dict, enemy_team: dict, target_pos: tuple, current_time: float,
                     game: dict | None = None) -> dict:
    ...
    return {drone_id: (v_north, v_east, v_down)}
```

* `my_team`, `enemy_team`: `{drone_id: {"pos": (N, E, D), "vel": (VN, VE, VD), "alive": bool}}`, metry i m/s.
* Układ **NED** względem bazy obrońców. **Uwaga: `v_down > 0` oznacza opadanie.**
* `target_pos`: `(N, E, D)` celu; dla obrońców to ich własna baza.
* `current_time`: sekundy od sygnału START.
* Brak klucza dla drona oznacza zawis. Komendy dla dronów przeciwnika lub martwych są ignorowane.
* Opcjonalny piąty parametr `game`: `dt`, `time_left`, promienie, granice areny, `max_speed` własnej drużyny, `enemy_max_speed`, `think_budget_s` (0,03 s) i **`history`**: do `history_ticks` (20, czyli 2 s) poprzednich kroków od najstarszego, każdy `{"time", "my_team", "enemy_team"}` z perspektywy tej drużyny. Bieżący krok to argumenty funkcji.
* Wolno też trzymać stan w zmiennych modułu (proces strategii żyje przez cały mecz i jest restartowany przed kolejnym).
* Pomocnicze funkcje wektorowe (w tym czas przechwycenia z `07_b_pursuit.py`): `strategy_utils.py`.

**Co się dzieje, gdy kod studenta zawiedzie:**

| Sytuacja | Reakcja areny |
|---|---|
| wyjątek | drony tej drużyny wiszą w tym ticku, traceback w konsoli |
| odpowiedź później niż 30 ms | używane są ostatnie poprawne komendy |
| brak odpowiedzi przez 3 s | restart procesu strategii; po 3 restartach walkower |
| `NaN`, `inf`, zły typ | zawis tego drona (licznik „invalid” w statystykach) |

Do debugowania z breakpointami (PyCharm): `--inline`, wtedy funkcja działa w tym samym procesie.

**Sprawdzenie drużyny przeciwko botom** (każdy bot z `teams/`, obie role, procesy jak w turnieju, bez okien):

```bash
python -m pipeline.drones_battle.tournament --vs-bots pipeline/drones_battle/student_teams/300538 --rounds 2
```

Na końcu tabela: z każdym botem wygrane w ataku (ze średnim czasem meczu) i w obronie.

---

## Architektura

```text
pipeline/drones_battle/
├── arena_gui.py            # GUI (tkinter): drużyny studentów, walka, turniej, stan SITL, tabela wyników
├── gui_theme.py            # wygląd GUI: jeden motyw ttk (clam), kolory z palette.py
├── palette.py              # wspólna paleta GUI i okien 3D: papier, brąz, musztarda, oliwka, terakota
├── arena_orchestrator.py   # CLI + klasa Match: pętla 10 Hz
├── arena_visualizer.py     # okno 3D w osobnym procesie; ArenaVisualizer = 2 kamery (+ mapa 2D)
├── broadcast_view.py       # BroadcastView: „transmisja” z kamerą reżysera, minimapą i momentami meczu
├── team_attacker.py        # szablon studenta
├── team_defender.py        # szablon studenta
├── strategy_utils.py       # wektory, przechwycenie predykcyjne
├── tournament.py           # każdy z każdym, tabela, strojenie balansu
├── replay.py               # odtwarzanie z logu, eksport GIF/MP4
├── mavproxy_arena.py       # moduł MAVProxy: kolory drużyn na mapie, dopasowanie widoku
├── start_arena.sh / stop_arena.sh / arena.parm / arena_config.toml
├── core/
│   ├── config.py           # ArenaConfig (dataclasses) + wczytywanie TOML
│   ├── layout.py           # pozycje startowe i porty (wspólne dla Pythona i Basha)
│   ├── referee.py          # ciągła detekcja kolizji, warunki zwycięstwa
│   ├── safety.py           # Safety Limiter: walidacja, geofence, limity prędkości
│   ├── sandbox.py          # strategie w osobnych procesach z budżetem czasu
│   ├── recorder.py         # zapis JSONL
│   ├── clock.py            # pętla o stałej częstotliwości, jitter
│   ├── submissions.py      # katalogi studentów: wykrywanie, ZIP-y, walidacja w osobnym procesie
│   ├── director.py         # reżyser transmisji: zbliżenia na strącenia, pojedynki, manewry
│   └── types.py, compat.py
├── backends/
│   ├── kinematic.py        # model punktu materialnego, bez SITL
│   └── sitl.py             # DroneKit + ArduPilot SITL
├── teams/                  # baseline, hunters, tricksters, pincer, wolfpack
├── student_teams/          # zgłoszenia studentów (poza gitem) + README z formatem + _szablon/
└── tests/                  # pytest, bez SITL
```

Przeliczenia GPS ↔ NED są w `pipeline/math/geodesy.py` (bez zależności od DroneKit); z tej samej funkcji korzysta teraz `pipeline/math/physics.py`.

### Pętla jednego ticku

1. Odczyt telemetrii (SITL: własny listener `GLOBAL_POSITION_INT`, więc pozycja i prędkość pochodzą z tej samej wiadomości; dane starsze niż 1 s oznaczane jako nieaktualne).
2. Sędzia: zestrzelenia, cel, limit czasu. Zestrzelony dron dostaje jednorazowo `LAND`.
3. Obie strategie dostają ten sam stan jednocześnie (żadna nie widzi reakcji drugiej).
4. Safety Limiter, potem `SET_POSITION_TARGET_LOCAL_NED` (tylko prędkość) do każdego żywego drona, co tick, żeby nie zadziałał `GUID_TIMEOUT`.
5. Zapis do logu i wysłanie najnowszej klatki do procesu wizualizacji (bez czekania na rysowanie).

---

## Matematyka

### GPS → NED

Przybliżenie równoodległościowe względem bazy (`φ₀, λ₀, h₀`), `R = 6 378 137 m`:

$$N = R(\varphi-\varphi_0),\qquad E = R\cos\varphi_0\,(\lambda-\lambda_0),\qquad D = -(h-h_0).$$

Stały `cos φ₀` czyni przekształcenie liniowym i dokładnie odwracalnym. Na 200 m błąd względem odległości po kole wielkim jest poniżej 1 cm (test `test_geo.py`). Wysokość liczymy z AMSL, a nie z `relative_alt`, bo ta jest względna wobec domu każdego drona osobno.

### Ciągła detekcja kolizji

Przy 10 Hz i prędkości względnej 20 m/s drony zbliżają się o 2 m na tick, więc sprawdzanie odległości tylko w chwilach próbkowania gubi trafienia. Zakładamy ruch liniowy w ticku: `r(s) = r₀ + sΔ`, `s ∈ [0, 1]`, gdzie `r₀` to wektor względny na początku, a `Δ` zmiana wektora względnego. Minimum:

$$s^* = \mathrm{clamp}\!\left(-\frac{r_0\cdot\Delta}{|\Delta|^2},\,0,\,1\right),\qquad d_{\min} = |r_0 + s^*\Delta|.$$

Ten sam wzór sprawdza dotarcie do celu, więc szybki atakujący nie „przeskoczy” kuli 5 m.

### Safety Limiter

Miękka ściana: jeśli `d` to odległość od ściany (dodatnia wewnątrz), składowa prędkości w stronę ściany jest ograniczana do `k·d`, gdy `d < 5 m`. Za ścianą staje się to minimalną prędkością powrotu. Na koniec `v ← v · min(1, v_max/|v|)`, co skaluje cały wektor i zachowuje kierunek.

### Model kinematyczny

`v(t+dt) = v_cmd + (v − v_cmd)·e^(−dt/τ)`, zmiana prędkości ograniczona do `a_max·dt`. Parametry `τ = 0.6 s`, `a_max = 6 m/s²` są wartościami startowymi; należy je skalibrować na odpowiedzi skokowej SITL (dobre zadanie z identyfikacji systemów).

---

## Balans

Turniej z 10 rundami na parę (losowe przesunięcie startu do 3 m), wszystkie 5 przykładowych drużyn, drużyny 200 m od siebie, drony co 20 m:

| Ustawienie | Wygrane atakujących |
|---|---:|
| domyślne: obrońcy kamikaze, 10 m/s obie strony | 28% |
| kamikaze, `defender_max_speed_mps = 9` | 36% |

Przy dawnym odstępie 150 m i trzech pierwszych drużynach domyślne zasady dawały 41%: większy dystans daje obrońcom więcej czasu na ustawienie się.

Przy równych prędkościach obrońca stojący między atakującym a celem zawsze zdąży przechwycić (koło Apoloniusza degeneruje się do symetralnej). Reguła kamikaze równoważy to liczebnie: każdy obrońca może zatrzymać tylko jednego atakującego, więc gdy jeden obrońca chybi lub zostanie zwabiony, atak ma przewagę. Dalsze strojenie, np.:

```bash
python -m pipeline.drones_battle.tournament --rounds 10 --set safety.defender_max_speed_mps=9
```

---

## Testy

```bash
pip install -r requirements-dev.txt   # pytest (raz)
python -m pytest pipeline/drones_battle/tests
```

Testy nie wymagają SITL ani okien: geodezja, sędzia (w tym przelot „na wylot” między próbkami), limiter, piaskownica (wyjątek, nieskończona pętla, walkower), pełny mecz kinematyczny (deterministyczny dla ziarna), turniej, pamięć kroków dla strategii, `--vs-bots`, reżyser transmisji i widok transmisji poza ekranem.

---

## Do sprawdzenia na SITL

Ten kod został przetestowany na backendzie kinematycznym. Na prawdziwym SITL trzeba jeszcze potwierdzić (faza 0 planu):

* nazwy parametrów z `arena.parm` w zainstalowanej wersji ArduPilota (`param show WPNAV*`, `GUID_TIMEOUT`),
* czy zbiorcza mapa MAVProxy z sześcioma `--master` pokazuje 6 osobnych pojazdów,
* tryb `connection_mode = "tcp"` (`--no-mavproxy`, mapa na porcie `5762 + 10·i`),
* obciążenie CPU przy 6 instancjach na komputerach w sali.

---

## Spis plików i funkcji

Podkatalogi mają własne README: [`core/`](core/README.md), [`backends/`](backends/README.md), [`teams/`](teams/README.md), [`student_teams/`](student_teams/README.md), [`examples/`](examples/README.md), [`tests/`](tests/README.md).

### Pliki konfiguracyjne i skrypty powłoki

| Plik | Opis |
|---|---|
| `arena_config.toml` | wszystkie liczby gry 3 vs 3 (zasady, limity, porty, okno 3D) |
| `arena_config_5v5.toml` | to samo dla 5 vs 5 |
| `arena.parm` | parametry ArduCoptera ładowane przez `start_arena.sh` (failsafe'y, `WPNAV*`, `GUID_TIMEOUT`) |
| `start_arena.sh` | uruchamia instancje SITL i zbiorczą mapę MAVProxy (Linux/WSL2) |
| `stop_arena.sh` | zatrzymuje tylko procesy areny (PID-y z `.arena_pids`) |

### `arena_gui.py` – GUI (tkinter)

| Nazwa | Opis |
|---|---|
| `ArenaApp(root, submissions_dir)` | główne okno: lista drużyn, dziennik, panele Mecz, ArduPilot SITL, Pojedyncza walka, Turniej, pasek stanu |
| `ArenaApp._build_*` | budowa paneli (`_build_team_list`, `_build_log`, `_build_settings`, `_build_sitl`, `_build_actions`, `_build_status_bar`) |
| `ArenaApp.refresh()` / `_reload_list(validate)` / `_validate(entry)` / `_render_list()` | wczytanie i walidacja katalogów studentów, odświeżenie tabeli |
| `ArenaApp._toggle(key)`, `_on_tree_click`, `_on_tree_space`, `_check_all_ok`, `_uncheck_all`, `_update_summary`, `_show_details`, `_choose_dir`, `_swap`, `_entry_by_label` | obsługa listy drużyn (pola wyboru, szczegóły błędu, zamiana stron) |
| `ArenaApp._config()`, `_base_config()`, `_tempo()`, `_view_settings()`, `_format_changed()`, `_backend_changed()` | ustawienia z formularza (format, wiatr, widok) nałożone na `arena_config.toml` |
| `ArenaApp.probe(then)`, `_on_probed(links, then)`, `_auto_probe()`, `_draw_chips()` | sprawdzanie dronów SITL w tle (`core/sitl_probe.py`) i kwadraty SysID |
| `ArenaApp._with_preflight(start)` | przed meczem na SITL: sprawdzenie dronów, pytanie, gdy któregoś brakuje |
| `ArenaApp._ensure_valid(entries)`, `_busy(busy)`, `_running()` | walidacja drużyn przed startem, blokada przycisków |
| `ArenaApp.start_single()` / `_run_single(...)` / `_report_single(...)` | pojedyncza walka w wątku roboczym i raport |
| `ArenaApp.start_tournament()` / `_run_tournament(...)` | turniej, na końcu `ResultsWindow` |
| `ArenaApp._launch(target)`, `_guard(target)`, `stop()` | uruchomienie zadania w tle, przechwycenie wyjątków, przerwanie |
| `ArenaApp._start_sitl()`, `_stop_sitl()`, `_pipe_output(process)` | przyciski *Uruchom/Zatrzymaj* (`start_arena.sh` / `stop_arena.sh`, Linux) |
| `ArenaApp._poll()`, `_handle(kind, payload)`, `log(message, tag)`, `_label(key)` | kolejka komunikatów z wątków roboczych do GUI |
| `ArenaApp._replay_last()`, `_open_recording()`, `_open_results_dir()`, `_on_close()` | powtórki, folder wyników, zamknięcie |
| `ThinProgress` | cienki pasek postępu (Canvas) |
| `TEMPO_OPTIONS`, `VIEW_OPTIONS` | pozycje list *Tempo* i *Widok* |
| `ResultsWindow(...)` | tabela wyników, macierz „kto kogo pokonał”, lista meczów; `_replay` – dwuklik = powtórka |
| `_save_results(...)` | zapis `wyniki.md`, `tabela.csv`, `mecze.csv` |
| `theme_font`, `_replay`, `_text_dialog`, `_open_path`, `_safe` | pomocnicze |
| `main(argv)` | `python -m pipeline.drones_battle.arena_gui` |

### `gui_theme.py` – wygląd GUI

| Nazwa | Opis |
|---|---|
| `WINDOW`, `SURFACE`, `BORDER`, `TEXT`, `MUTED`, `ACCENT`, `HIGHLIGHT`, `SELECTION`, `OK`, `WARN`, `ERROR`, `ATTACKERS`, `DEFENDERS` | kolory z `palette.py`: papierowe tło, jaśniejsze panele, brązowy akcent, musztardowe wyróżnienia, kolory drużyn z okien 3D |
| `apply_theme(root)` | czcionki (Segoe UI na Windows, systemowa na Linuksie; tytuły szeryfowe, np. Georgia) i style ttk na bazie `clam`; zwraca słownik czcionek |
| `panel(parent, title, padding)` | panel z cienką ramką i szeryfowym tytułem sekcji |
| `checkbox_images(master, size)` | pola wyboru rysowane pikselami (lista drużyn i przełączniki) |

### `arena_orchestrator.py` – silnik meczu i CLI

| Nazwa | Opis |
|---|---|
| `Match(config, backend, attackers, defenders, ...)` | jeden mecz; `run()` – pętla 10 Hz: telemetria → sędzia → strategie → limiter → komendy → zapis/podgląd |
| `Match._view`, `_game_info`, `_frame`, `_hud`, `_log` | widok stanu dla strategii, parametr `game` (z historią ostatnich kroków w `Match.history`), klatka nagrania, HUD okna 3D |
| `MatchCancelled` | wyjątek przy przycisku *Przerwij* |
| `game_info(config, team, time_s, history)` | słownik `game` przekazywany strategiom (z `history` i `think_budget_s`) |
| `window_layout_for(config, backend_name)` | `auto` → obok mapy MAVProxy (SITL) albo zmaksymalizowane |
| `run_match(config, attacker_ref, defender_ref, ...)` | buduje wszystkie elementy, gra mecz i zawsze sprząta |
| `_publish_preview`, `_takeoff_with_preview` | podgląd startu i odliczania w oknie 3D |
| `_machine_load`, `_short`, `_sleep_unless_cancelled` | pomocnicze |
| `main(argv)` | `python -m pipeline.drones_battle.arena_orchestrator --help` |

### `arena_visualizer.py` – okno 3D

| Nazwa | Opis |
|---|---|
| `make_view(config, style, **kwargs)` | widok wybrany przez `[visualization] style`: `BroadcastView` albo `ArenaVisualizer` |
| `WindowBase` | wspólne dla obu widoków: położenie okna, `idle`, statystyki opóźnienia, `is_open`, `close` |
| `ArenaVisualizer(config, trail_length, topdown, title, window_layout)` | widok klasyczny: dwie kamery 3D (obrońców i atakujących) + opcjonalna mapa 2D |
| `render(drones_state, hud)` / `update_frame(...)` / `present()` | aktualizacja artystów i blitting (tło rysowane raz) |
| `apply_window_layout()`, `idle(seconds)` | położenie okna, utrzymanie responsywności |
| `record_delay(sent_at)`, `delay_summary()`, `_stats_line()`, `_fps()` | statystyki opóźnienia obrazu w prawym dolnym rogu |
| `_add_legend()` | legenda (kolory drużyn, zestrzelony, kolizja, cel) pod widokami |
| `_setup_3d`, `_setup_top`, `_static_scene`, `_limits`, `_axes`, `_new_line`, `_ensure_artists`, `_team`, `_render_hud`, `_draw_dynamic`, `_on_draw` | budowa sceny i rysowanie |
| `drone_labels` (w `[visualization]` w `arena_config.toml`) | numery dronów przy znacznikach; `false` oszczędza ok. 10 ms na klatkę na słabych maszynach |
| `is_open()`, `close()` | stan okna |
| `VisualizerProcess(config, window_layout, title)` | okno w osobnym procesie: `wait_ready`, `new_match`, `publish`, `show_final`, `wait_closed`, `is_alive`, `close` |
| `_visualizer_main`, `_drain` | pętla procesu okna |
| `_sphere`, `_x11_work_area`, `_work_area`, `_right_half`, `_wmctrl_place`, `_smooth` | pomocnicze (geometria, ekran X11, wygładzanie) |

### `broadcast_view.py` – widok „transmisja”

| Nazwa | Opis |
|---|---|
| `BroadcastView(config, title, window_layout, **_)` | jedna kamera 3D prowadzona przez `core/director.py`, nagłówek z zegarem, pasek podpisu momentu, minimapa, liczba dronów, lista momentów, plansza wyniku |
| `render(drones_state, hud)` / `update_frame(...)` / `present()` | klatka: reżyser → kamera → drony (ślad, cień, kierunek, pierścień po strąceniu) → panel boczny |
| `reset()` | czyści ślady i reżysera przed nowym meczem |
| `_build`, `_style_scene`, `_static_scene`, `_style_minimap`, `_ensure`, `_team`, `_draw_drone`, `_fit_ground`, `_apply_camera`, `_draw_hud` | budowa sceny i rysowanie; siatka ziemi i granica areny przycinane do kadru |
| `result_lines(banner)` | tytuł i opis planszy wyniku |
| `_set3d`, `_clock` | dane linii 3D jako tablice numpy (wymaga tego przycinanie `axlim_clip`), zegar `m:ss` |

### `palette.py` – kolory

| Nazwa | Opis |
|---|---|
| `PAPER`, `CARD`, `INK`, `MUTED`, `FAINT`, `RULE`, `RULE_STRONG`, `STRIPE` | tło, panele, tekst, linie |
| `BROWN`, `BROWN_DARK`, `BROWN_SOFT`, `YELLOW`, `YELLOW_SOFT`, `GREEN`, `GREEN_SOFT` | brąz (akcent), musztarda (wyróżnienia), oliwka |
| `ATTACKERS`, `DEFENDERS`, `TEAM_COLORS`, `DEAD`, `TARGET`, `GROUND`, `SKY`, `OK`, `WARN`, `ERROR` | znaczenia kolorów w GUI i oknach 3D |
| `MAP_ICONS` | kolory ikon na mapie MAVProxy (pomarańczowe i zielone) |

### `mavproxy_arena.py` – moduł mapy MAVProxy

| Nazwa | Opis |
|---|---|
| `ArenaMapModule(mpstate)` | kolory drużyn, numery SysID, dopasowanie widoku, eksplozje; polecenie `arena center` (`cmd_arena`) |
| `ArenaMapModule.mavlink_packet`, `idle_task`, `fit_view`, `read_events`, `handle_event`, `start_match`, `kill`, `fade_explosions`, `_draw_explosion` | obsługa telemetrii i zdarzeń UDP z orkiestratora |
| `ArenaMapModule.load_map`, `hide_default_icons`, `_slipmap`, `_open_events_socket`, `unload` | start i sprzątanie |
| `Explosion` | eksplozja na mapie; `label()` |
| `init(mpstate)` | punkt wejścia `module load` |
| `allow_slow_map_start`, `parse_teams`, `fit`, `distance_m`, `explosion_icon` | pomocnicze |

### `replay.py` – powtórki

| Nazwa | Opis |
|---|---|
| `main(argv)` | odtwarzanie (`--style broadcast/classic`), `--save` GIF/MP4, `--analyze` raport tekstowy |
| `resolve_recording(name)` | `latest` = najnowsze nagranie w `matches/` |
| `build_huds(frames, config, result)` | HUD (zdarzenia, trafienia, liczba żywych) dla każdej klatki |
| `shrink_gif(path)` | jedna paleta dla całego GIF-a (z kolorami z `palette.py`), bez ditheringu: pliki 3–4 razy mniejsze |
| `team_name(reference)` | nazwa drużyny z modułu lub ścieżki (tytuł powtórki) |
| `_config_from_header`, `_event` | pomocnicze |

### `tournament.py` – turniej każdy z każdym

| Nazwa | Opis |
|---|---|
| `run_tournament(config, teams, rounds, ..., focus)` | rozgrywa cały terminarz, zwraca tabelę |
| `schedule(teams, rounds, self_play, focus)` | każda para w obu rolach, `rounds` razy; z `focus` tylko mecze tej drużyny |
| `format_vs_bots(team, bots, pairings)` | tabela `--vs-bots`: wygrane w ataku i w obronie z każdym botem |
| `format_report(standings, pairings)` | tabela wyników w Markdown |
| `parse_overrides(items)` | `["game.kill_radius_m=1.5"]` → słownik dla `--set` |
| `discover_teams()` | drużyny z `teams/` |
| `Standing` (`key()`), `PairingStats`, `MatchRecord` | struktury wyników |
| `_as_entry`, `_safe` | pomocnicze |
| `main(argv)` | `python -m pipeline.drones_battle.tournament --help` |

### `strategy_utils.py` – funkcje dla strategii (NED, m, m/s)

| Funkcja | Opis |
|---|---|
| `add`, `sub`, `scale`, `dot`, `norm`, `distance`, `unit`, `clamp_norm` | działania na wektorach 3D |
| `fly_towards(position, goal, speed, arrive)` | prędkość o module `speed` w stronę `goal` (z hamowaniem) |
| `hold_altitude(position, altitude_m, gain)` | regulator P składowej `v_down` |
| `intercept_time(hunter_pos, target_pos, target_vel, hunter_speed)` | najwcześniejszy czas przechwycenia (równanie kwadratowe z `07_b_pursuit.py`) |
| `intercept_point(...)` | punkt celowania przy pościgu predykcyjnym |
| `alive_items(team)` | żywe drony drużyny |

### Szablony studenta

| Plik | Funkcja | Opis |
|---|---|---|
| `team_attacker.py` | `compute_commands(my_team, enemy_team, target_pos, current_time, game=None)` | atak: lot do celu |
| `team_defender.py` | `compute_commands(my_team, enemy_team, target_pos, current_time, game=None)` | obrona: pościg za najbliższym |
| `__init__.py` | – | znacznik pakietu |
