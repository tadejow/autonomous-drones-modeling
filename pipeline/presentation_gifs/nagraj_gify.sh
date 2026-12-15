#!/usr/bin/env bash
# Nagrywa GIF-y do slajdów dla licealistów: gotowe scenariusze (pipeline/presentation_gifs/showcase)
# na ArduPilot SITL, mapa MAVProxy po lewej, wizualizacja 3D po prawej.
#
# Dla każdego wybranego slotu skrypt sam startuje świeży SITL (1, 5, 6 albo 8 dronów i jedną
# mapę), nagrywa, zatrzymuje SITL. Na końcu robi klatki dla LaTeX-a.
#
# Użycie (z dowolnego katalogu):
#   ./pipeline/presentation_gifs/nagraj_gify.sh             # menu
#   ./pipeline/presentation_gifs/nagraj_gify.sh --missing   # wszystkie brakujące
#   ./pipeline/presentation_gifs/nagraj_gify.sh --all --pdf # wszystko od nowa + kompilacja slajdów
#   ./pipeline/presentation_gifs/nagraj_gify.sh 2 5 9       # wybrane misje (s = start, h = serce)
#
# Zmienne środowiskowe:
#   ARDUPILOT_DIR   ArduPilot ze zbudowanym build/sitl/bin/arducopter; domyślnie /opt/ardupilot,
#                   potem ~/ardupilot (może być tylko do odczytu: SITL pracuje w ~/.cache)
#   ARDUPILOT_VENV  Python z MAVProxy i wxPython dla mapy; domyślnie $ARDUPILOT_DIR/venv,
#                   potem ~/venv-ardupilot
#   LAB_VENV        Python z dronekit, matplotlib i pillow; domyślnie <repo>/venv

set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$DIR/../.." && pwd)"

if [[ -z "${ARDUPILOT_DIR:-}" ]]; then
    for candidate in /opt/ardupilot "$HOME/ardupilot"; do
        if [[ -x "$candidate/build/sitl/bin/arducopter" ]]; then
            export ARDUPILOT_DIR="$candidate"
            break
        fi
    done
fi
[[ -n "${ARDUPILOT_DIR:-}" ]] || { echo "BŁĄD: nie znalazłem zbudowanego ArduPilota (ustaw ARDUPILOT_DIR)."; exit 1; }

LAB_VENV="${LAB_VENV:-$REPO/venv}"
if [[ -z "${VIRTUAL_ENV:-}" && -f "$LAB_VENV/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source "$LAB_VENV/bin/activate"
fi
PY="$(command -v python3)"
"$PY" -c "import importlib.util as u; assert all(u.find_spec(m) for m in ('dronekit', 'matplotlib', 'PIL', 'numpy'))" \
    2>/dev/null || {
    echo "BŁĄD: $PY nie ma dronekit/matplotlib/pillow/numpy. Utwórz venv repo:"
    echo "  cd $REPO && python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
    exit 1
}
"$PY" -c "import tkinter" 2>/dev/null || echo "UWAGA: Python bez tkintera (sudo apt install python3-tk) - nie będzie okna 3D."
command -v wmctrl >/dev/null || echo "UWAGA: brak wmctrl (sudo apt install wmctrl) - okna nie ułożą się same."

# Bez ekranu (np. przez ssh): wirtualny ekran Xvfb 1920x1080 z prostym menedżerem okien,
# bo nagrywany jest ekran, a wmctrl układa okna tylko przy działającym menedżerze okien.
XVFB_PIDS=()
cleanup() { [[ ${#XVFB_PIDS[@]} -gt 0 ]] && kill "${XVFB_PIDS[@]}" 2>/dev/null; }
trap cleanup EXIT
if [[ -z "${DISPLAY:-}" ]]; then
    if ! command -v Xvfb >/dev/null; then
        echo "BŁĄD: brak ekranu (DISPLAY). Uruchom w sesji graficznej albo doinstaluj wirtualny ekran:"
        echo "  sudo apt install xvfb openbox"
        exit 1
    fi
    export DISPLAY=:87
    Xvfb "$DISPLAY" -screen 0 1920x1080x24 -nolisten tcp >/dev/null 2>&1 &
    XVFB_PIDS+=($!)
    sleep 1.5
    for wm in openbox xfwm4 metacity fluxbox icewm; do
        if command -v "$wm" >/dev/null; then
            "$wm" >/dev/null 2>&1 &
            XVFB_PIDS+=($!)
            break
        fi
    done
    [[ ${#XVFB_PIDS[@]} -gt 1 ]] || echo "UWAGA: brak menedżera okien (sudo apt install openbox) - okna nie ułożą się same."
    sleep 1
    echo "Ekran wirtualny $DISPLAY (Xvfb). GIF-y trafią do slides/gifs/."
fi

echo "ArduPilot: $ARDUPILOT_DIR"
cd "$REPO" || exit 1
if [[ $# -eq 0 ]]; then
    "$PY" -m pipeline.presentation_gifs menu
elif [[ "$1" == -* && "$1" != "--all" && "$1" != "--missing" ]]; then
    "$PY" -m pipeline.presentation_gifs menu "$@"
else
    "$PY" -m pipeline.presentation_gifs record "$@"
fi
