# `drones_battle.core` – rdzeń areny

Zasady gry, bezpieczeństwo, uruchamianie kodu studentów i zapis meczów. Nie zależy od GUI ani od DroneKit.

| Plik | Opis |
|---|---|
| `__init__.py` | znacznik pakietu |
| `config.py` | `ArenaConfig`: wszystkie liczby gry, wczytywane z `arena_config.toml` |
| `layout.py` | pozycje startowe i porty (wspólne dla Pythona i `start_arena.sh`) |
| `referee.py` | sędzia: ciągła detekcja kolizji, warunki zwycięstwa |
| `safety.py` | Safety Limiter: walidacja komend, geofence, limity prędkości |
| `sandbox.py` | strategie studentów w osobnych procesach z budżetem czasu |
| `submissions.py` | katalogi studentów: wykrywanie, ZIP-y, walidacja |
| `recorder.py` | zapis i odczyt meczów w JSON Lines |
| `match_analysis.py` | analiza nagrania: bliskie mijanki, wysokości, telemetria |
| `map_events.py` | UDP do mapy MAVProxy: start meczu, zestrzelenia |
| `sitl_probe.py` | sprawdzenie przed meczem, które drony SITL odpowiadają (HEARTBEAT, SysID, tryb) |
| `director.py` | „reżyser” widoku transmisji: kiedy i na co zrobić zbliżenie, podpisy momentów meczu |
| `clock.py` | pętla o stałej częstotliwości ze statystyką jittera |
| `types.py` | wspólne typy danych |
| `compat.py` | łatka dla DroneKit 2.9.2 na Pythonie ≥ 3.10 (`collections.MutableMapping`) |

## `config.py`

| Nazwa | Opis |
|---|---|
| `ArenaSection` | geometria pola walki; `origin()` – baza obrońców jako początek NED |
| `GameSection` | zasady meczu (w tym `history_ticks`: ile poprzednich kroków dostają strategie w `game["history"]`); `dt()` – krok pętli, `target_ned()` – położenie celu |
| `SafetySection` | limity komend; `max_speed_for(team)` – prędkość maksymalna drużyny |
| `SandboxSection`, `SitlSection`, `KinematicSection`, `VisualizationSection` | ustawienia piaskownicy, połączeń SITL, modelu kinematycznego i okna 3D (`style`: `broadcast` = transmisja, `classic` = dwie kamery) |
| `ArenaConfig` | całość; `team_of(drone_id)`, `all_ids()`, `with_overrides(...)` (kopia ze zmianami), `as_dict()` |
| `load_config(path)` | wczytuje TOML na wartości domyślne |
| `_apply(config, raw)`, `_load_toml(path)` | pomocnicze: nałożenie słownika, odczyt TOML |

## `layout.py`

| Nazwa | Opis |
|---|---|
| `DroneSlot` | dataclass: id, drużyna, pozycja startowa, porty |
| `drone_slots(config)` | atakujący w rzędzie na północy, obrońcy przy bazie na południu |
| `connection_string(config, slot)` | adres połączenia DroneKit dla pola |
| `main()` | wypisuje pola w formacie czytanym przez `start_arena.sh` |

## `referee.py`

| Nazwa | Opis |
|---|---|
| `closest_approach(a_start, a_end, b_start, b_end)` | minimalna odległość dwóch punktów w ruchu liniowym w jednym ticku |
| `segment_point_distance(start, end, point)` | to samo dla punktu nieruchomego (cel) |
| `TickOutcome` | wynik ticku; `hits()` – lista zestrzeleń |
| `Referee(config)` | właściciel flag `alive` i wyniku meczu |
| `Referee.evaluate(previous, current, time_s)` | zestrzelenia → dotarcie do celu → wszyscy zestrzeleni → limit czasu |
| `Referee.defender_disabled(position)` | reguła anty-campingowa (obrońca w kuli wokół celu nie strzela) |
| `Referee.closest_summary()` | najbliższe zbliżenie każdego atakującego do obrońcy |
| `Referee.forfeit(loser, time_s, detail)` | walkower |
| `_track_closest(...)`, `_finish(...)` | pomocnicze |

## `safety.py`

| Nazwa | Opis |
|---|---|
| `parse_command(raw)` | wektor `(3,)` float albo `None`, gdy komenda jest nieprawidłowa (NaN, inf, zły typ) |
| `SafetyLimiter(config)` | stosuje limity i liczy interwencje na drona |
| `SafetyLimiter.apply(drone_id, raw, position)` | walidacja → geofence → kula wykluczenia → limit pionowy i całkowity |
| `SafetyLimiter.summary()` | liczniki interwencji (informacja zwrotna dla studentów) |
| `_geofence`, `_exclusion_sphere`, `_limit_towards_lower`, `_limit_towards_upper` | miękkie ściany: prędkość w stronę ściany ≤ `k·d` |

## `sandbox.py`

| Nazwa | Opis |
|---|---|
| `StrategyCall` | argumenty jednego wywołania `compute_commands` |
| `load_module(ref)`, `_load_file(path)` | import strategii z nazwy modułu albo ścieżki `.py` |
| `load_strategy(ref)` | `(compute_commands, czy_przyjmuje_game)` |
| `call_strategy(function, accepts_game, call)` | wywołanie z parametrem `game` lub bez |
| `clean_output(raw, my_ids)` | odrzuca komendy dla cudzych dronów |
| `TeamController` | interfejs: `submit(call)`, `collect(deadline)`, `close()`, `stats()` |
| `InlineController` | strategia w tym samym procesie (debugowanie, `--inline`) |
| `ProcessController` | trwały proces potomny z budżetem czasu na tick; restart po zawieszeniu, walkower po N restartach |
| `_worker(ref, connection)` | pętla procesu potomnego |
| `make_controller(team, ref, my_ids, isolation, max_late_s, max_restarts)` | wybór kontrolera |

## `submissions.py`

| Nazwa | Opis |
|---|---|
| `TeamEntry` | drużyna (dwie strategie); `label()` |
| `SubmissionCheck` | wynik walidacji; `summary()` |
| `example_teams()` | drużyny przykładowe z `teams/` |
| `read_team_info(folder)` | `(nazwa, autorzy)` z `team.toml` |
| `discover_submissions(root)` | wszystkie podkatalogi oprócz `_*` i `.*` |
| `team_from_folder(folder)` | `TeamEntry` z jednego katalogu drużyny (używane też przez `tournament --vs-bots`) |
| `extract_zips(root)` | rozpakowuje `<indeks>.zip` (z ochroną przed path traversal) |
| `check_submission(entry, timeout_s)` | walidacja w osobnym procesie (`_check_worker`) |
| `main(argv)` | CLI: `python -m pipeline.drones_battle.core.submissions` |
| `_sample_situations`, `_student_traceback`, `_unique`, `_print_report` | pomocnicze |

## `recorder.py`

| Nazwa | Opis |
|---|---|
| `Recorder` | interfejs: `write_header`, `write_frame`, `write_result`, `close` |
| `NullRecorder` | nic nie zapisuje |
| `JsonlRecorder(path)` | nagłówek + linia na tick + wynik |
| `read_recording(path)` | `(header, frames, result)` |
| `_git_revision`, `_round`, `_iter_lines` | pomocnicze |

## `match_analysis.py`

| Nazwa | Opis |
|---|---|
| `NearMiss` | dataclass bliskiego zbliżenia |
| `near_misses(frames)` | najbliższe zbliżenie każdego atakującego (ciągłe, między tickami) |
| `analyze_recording(header, frames, result)` | raport tekstowy (`replay --analyze`) |
| `_config`, `_team`, `_telemetry_line`, `_range` | pomocnicze |

## `sitl_probe.py`

| Nazwa | Opis |
|---|---|
| `DroneLink` | wynik dla jednego drona: `online`, `sysid`, `mode`, `armed`, `error`; `sysid_mismatch()`, `describe()` |
| `probe_one(slot, address, timeout_s, opener)` | czeka na `HEARTBEAT` autopilota (pomija stacje naziemne) pod adresem DroneKit |
| `probe_drones(config, timeout_s, opener)` | wszystkie drony równolegle, wynik posortowany po SysID |
| `summary(links)` | np. „5/6 dronów odpowiada, tryb GUIDED” |
| `main(argv)` | CLI: `python -m pipeline.drones_battle.core.sitl_probe [--config ...]`, kod wyjścia 1, gdy czegoś brakuje |

## Pozostałe

| Nazwa | Plik | Opis |
|---|---|---|
| `MapEvents(port, host)` | `map_events.py` | `start()`, `kill(sysid, by, lat, lon)`, `close()` – datagramy UDP do `mavproxy_arena.py` |
| `FixedRateClock(hz, realtime, ...)` | `clock.py` | `wait()` do następnego ticku (`perf_counter`), `stats()` – jitter |
| `DroneState`, `RawState` | `types.py` | stan drona widziany przez studenta / zwracany przez backend |
| `EventKind`, `GameEvent`, `MatchResult` | `types.py` | zdarzenia i wynik; `as_dict()`, `describe()` |
| `to_vec3(array)` | `types.py` | tablica → krotka (N, E, D) |

## `director.py`

Czysta logika, bez rysowania (testy: `tests/test_director.py`). Dostaje klatki 10 razy na sekundę, tak samo na żywo, w powtórkach i na SITL.

| Nazwa | Opis |
|---|---|
| `Director(target, bounds, team_of)` | `update(time_s, drones)` zwraca `Shot` (środek i promień kadru, zbliżenie lub plan ogólny, podpis); `moments` – lista momentów meczu; `reset()` |
| `Shot`, `Highlight` | kadr jednej klatki i trwające zbliżenie |
| `KILL`, `TARGET`, `DUEL`, `MANOEUVRE`, `PRIORITY`, `HOLD_S`, `CLOSE_UP_RADIUS_M` | rodzaje momentów (strącenie > atakujący blisko celu > pojedynek > ostry manewr), czas trzymania i promień zbliżenia |
| `DUEL_RANGE_M`, `TARGET_RANGE_M`, `ACCEL_THRESHOLD`, `START_GRACE_S`, `COOLDOWN_S`, `SMOOTHING_S` | progi: pojedynek < 9 m, cel < 22 m, manewr > 4,5 m/s² (wygładzone, bez pierwszych 2 s), płynny ruch kamery |
| `Director._candidates`, `_track_motion`, `_wide`, `_make` | wykrywanie momentów, przyspieszenia, plan ogólny (wszystkie drony w powietrzu i cel) |
| `_fallen_caption`, `_turning`, `_name`, `_pos`, `_dist`, `_mean` | pomocnicze (podpisy po polsku, zwrot czy zmiana prędkości) |
