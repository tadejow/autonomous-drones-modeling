# 🚁 Kurs Programowania Trajektorii Lotu Dronów

[![Python](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![ArduPilot](https://img.shields.io/badge/ArduPilot-SITL-orange.svg)](https://ardupilot.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Witaj w repozytorium materiałów dydaktycznych przygotowanych dla studentów **Wydziału Matematyki i Informatyki Uniwersytetu Wrocławskiego** (w szczególności w ramach działalności Koła Naukowego Zastosowań Matematyki).

Repozytorium zawiera kompletny zbiór skryptów, narzędzi analitycznych oraz dokumentacji stanowiących fundament kursu. Łączy on zagadnienia teoretyczne z dziedziny geometrii obliczeniowej, fizyki i układów wieloagentowych z ich praktyczną implementacją w robotyce i systemach BSP (Bezzałogowych Statków Powietrznych).

---

## 📖 O projekcie

Celem kursu jest wypełnienie luki pomiędzy teoretyczną analizą matematyczną a inżynierią oprogramowania maszyn latających. Zamiast manualnego sterowania, kurs uczy **architektury systemów autonomicznych**, pozwalając na symulację i weryfikację złożonych misji (np. rolnictwo precyzyjne, poszukiwania ratunkowe) w wirtualnym środowisku **ArduPilot SITL (Software-In-The-Loop)**, przed ich potencjalnym przeniesieniem na fizyczne urządzenia.

*Wszystkie kody źródłowe w tym repozytorium zostały przygotowane zgodnie z dobrymi praktykami inżynierskimi (PEP 8) i są pisane w języku angielskim. Dokumentacja merytoryczna pozostaje w języku polskim.*

---

## 📂 Struktura repozytorium

Każdy katalog ma własny `README.md` z opisem plików, skryptów i funkcji.

```text
├── kurs/KPTLD_26_27/     materiały kursu KPTLD: instrukcje do labów (.docx), teoria, zasady zaliczenia, slajdy (PDF), archiwum
├── labs/01 … 05/         skrypty laboratoryjne (POC), po jednym katalogu na moduł
├── pipeline/             pakiet Pythona: sterowanie, matematyka, misje, roje, wizualizacja
│   └── drones_battle/    ⚔️ arena „Walki Dronów” (projekt końcowy, turniej strategii studentów)
├── scripts/              skrypty powłoki uruchamiające SITL i nagrywanie eksperymentów
├── lecture/              skrypt wykładu (LaTeX)
├── slides/               slajdy wykładu (LaTeX Beamer)
├── ideas/                dokumenty robocze: grant, specyfikacja areny
├── generate_euler_gif.py animacja kątów Eulera (euler_angles.gif + klatki do slajdów)
└── requirements*.txt     zależności: podstawowe, SITL, testy
```

### ⚔️ Arena „Walki Dronów” (`pipeline/drones_battle/`)
Studenci piszą strategię ataku i obrony (jedna funkcja `compute_commands`), a arena rozgrywa mecze 3 vs 3 lub 5 vs 5 na modelu kinematycznym albo ArduPilot SITL, z sędzią, limiterem bezpieczeństwa, wizualizacją 3D, powtórkami i turniejem z tabelą wyników.

```bash
python -m pipeline.drones_battle.arena_gui                                # GUI
python -m pipeline.drones_battle.arena_orchestrator --backend kinematic  # jeden mecz bez SITL
```

Szczegóły: [`pipeline/drones_battle/README.md`](pipeline/drones_battle/README.md).

### Materiały kursu (`kurs/`)
Instrukcje do laboratoriów i ich powiązanie ze skryptami: [`kurs/KPTLD_26_27/README.md`](kurs/KPTLD_26_27/README.md).

### Architektura `pipeline/` (zalecana)
Zintegrowany pakiet: klasy do sterowania (`VehicleManager`), wizualizacji (`DronePlotter`), geodezji i gotowe misje. Szczegóły w [`pipeline/README.md`](pipeline/README.md). Do szybkiego uruchamiania symulacji służy katalog `scripts/` (np. `launch_single.sh`).

### Katalogi edukacyjne POC (`labs/01` – `labs/05`)
Początkowe skrypty edukacyjne wprowadzające pojęcia matematyczne i fizyczne w lotach autonomicznych. W każdym katalogu jest `README.md` z analizą zastosowanej matematyki i spisem funkcji.

*   `labs/01_podstawy_ruchu/` – Inicjalizacja asynchronicznych pętli kontrolnych, start, lądowanie oraz podstawowa nawigacja po prostej trajektorii w układzie NED.
*   `labs/02_fizyka_i_matematyka/` – Przejście do ciągłego planowania lotu przy użyciu równań parametrycznych. Analiza wpływu surowej fizyki (wiatru, bezwładności) na zachowanie regulatorów PID i EKF.
*   `labs/03_misje_autonomiczne/` – Geometria obliczeniowa w zastosowaniach przemysłowych. Wykorzystanie algorytmów optymalizacyjnych (Problem Komiwojażera) i bezstanowych misji pokładowych.
*   `labs/04_wizualizacja_3D/` – Zaawansowane transformacje układów współrzędnych i "zamiatanie" (sweep-line) nieregularnych poligonów. Zawiera wbudowane na żywo wykresy `matplotlib` z naprowadzaniem predykcyjnym.
*   `labs/05_uklady_autonomiczne/` – Robotyka roju (Swarm Robotics). Skrypty i bash-owe instalatory łączące się z klastrami od 3 do 8 dronów, implementujące hybrydowy model Cuckera-Smale'a dla zachowań emergentnych.

### Pliki w katalogu głównym

| Plik | Opis |
|---|---|
| `generate_euler_gif.py` | animacja obrotów roll/pitch/yaw: zapisuje 180 klatek do `slides/images/euler_frames/` i `euler_angles.gif`; uruchamiać z katalogu głównego. Funkcje: `get_rot_x(phi)`, `get_rot_y(theta)`, `get_rot_z(psi)` – macierze obrotu wokół osi X, Y, Z; `update(frame)` – rysuje klatkę animacji |
| `euler_angles.gif` | wynik `generate_euler_gif.py` |
| `requirements.txt` | zależności skryptów (DroneKit, pymavlink, matplotlib, numpy) |
| `requirements-sitl.txt` | dodatkowo pexpect i MAVProxy, gdy SITL startuje z tego venv |
| `requirements-dev.txt` | pytest do testów areny |
| `ROADMAP.md` | plan przygotowania materiałów kursu |

---

## 🛠️ Wymagania techniczne i Instalacja

Do uruchomienia skryptów z tego repozytorium wymagany jest system z rodziny **Linux** (natywny np. Ubuntu, lub Windows Subsystem for Linux - WSL2) w celu skompilowania symulatora środowiska fizycznego ArduPilot.

### 1. Przygotowanie symulatora (SITL)
Zainstaluj narzędzia kompilacyjne i sklonuj główne repozytorium silnika fizycznego (poza folderem tego kursu):

```bash
sudo apt-get update && sudo apt-get upgrade -y
sudo apt-get install git python3-pip python3-venv xterm python3-tk -y

cd ~
git clone https://github.com/ArduPilot/ardupilot.git
cd ardupilot
git submodule update --init --recursive
Tools/environment_install/install-prereqs-ubuntu.sh -y
source ~/.profile
```

### 2. Konfiguracja środowiska Python dla tego kursu
Sklonuj niniejsze repozytorium i zbuduj wyizolowane środowisko wirtualne dla zależności programistycznych:

```bash
git clone https://github.com/tadejow/autonomous-drones-modeling.git
cd autonomous-drones-modeling
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-sitl.txt   # pexpect i MAVProxy: potrzebne, gdy SITL startuje z tego venv
pip install -r requirements-dev.txt    # pytest: tylko do uruchamiania testów
```

`sim_vehicle.py` i MAVProxy uruchamiają się interpreterem `python3` z aktywnego środowiska wirtualnego. Bez `requirements-sitl.txt` okna symulatorów kończą się błędem `ModuleNotFoundError: No module named 'pexpect'`.

---

## 🚀 Szybki start (Jak używać kodów)

Złotą zasadą symulacji BSP jest rozdzielenie silnika fizyki (serwera) od skryptu matematycznego (klienta). 

1. **Uruchom silnik fizyki (Terminal 1):**
   Uruchom wirtualny kontroler drona, który zacznie udostępniać nasłuch na porcie UDP `14550`.
   ```bash
   cd ~/ardupilot/ArduCopter
   sim_vehicle.py --console --map
   ```
   *(Poczekaj na pojawienie się drona na mapie).*

2. **Uruchom skrypt matematyczny (Terminal 2):**
   W terminalu z aktywowanym środowiskiem wirtualnym `(venv)` przejdź do wybranego modułu i go uruchom.
   ```bash
   cd ~/autonomous-drones-modeling/labs/01_podstawy_ruchu
   python 01_start.py
   ```

---

## 📜 Licencja

Ten projekt udostępniany jest na licencji [MIT](LICENSE), zachęcając do swobodnego modyfikowania, rozwijania i dzielenia się wiedzą w celach edukacyjnych i naukowych.
