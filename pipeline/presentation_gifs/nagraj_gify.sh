#!/usr/bin/env bash
# Nagrywa GIF-y do slajdów dla licealistów: jeden start, reszta automatycznie.
#
# Dla każdego wybranego eksperymentu:
#   1. zatrzymuje poprzedni SITL i startuje świeży (jeden dron z czystym EEPROM,
#      rój 3 albo 8 dronów skryptami z labs/05_uklady_autonomiczne, arena),
#   2. czeka na mapę MAVProxy, chowa terminale symulatorów,
#   3. uruchamia lab przez `python -m pipeline.presentation_gifs record`
#      (mapa SITL na lewej połowie ekranu, wykres na prawej, nagrywanie ekranu),
#   4. zatrzymuje SITL.
# Na końcu robi klatki dla LaTeX-a i (jeśli jest pdflatex) kompiluje slajdy.
#
# Użycie (z dowolnego katalogu):
#   ./pipeline/presentation_gifs/nagraj_gify.sh             # menu
#   ./pipeline/presentation_gifs/nagraj_gify.sh --all       # wszystkie misje 1-9
#   ./pipeline/presentation_gifs/nagraj_gify.sh --missing   # tylko te bez GIF-a
#   ./pipeline/presentation_gifs/nagraj_gify.sh 01_wiatr 05_poscig
#
# Opcje:
#   --with-optional     z --all/--missing także 00_start i 00_serce
#   --arena-sitl        Misja 9 na ArduPilot SITL (start_arena.sh); domyślnie bez SITL (model kinematyczny)
#   --max-seconds N     długość GIF-a (domyślnie 20 s; dłuższe loty są przyspieszane)
#   --yes               nie pytaj po nieudanym nagraniu, idź dalej
#   --no-pdf            nie kompiluj slajdów na końcu
#
# Zmienne środowiskowe (jak w drones_battle/start_arena.sh):
#   ARDUPILOT_DIR   domyślnie ~/ardupilot
#   ARDUPILOT_VENV  Python dla sim_vehicle.py/MAVProxy, domyślnie ~/venv-ardupilot (jeśli istnieje)
#   LAB_VENV        Python dla labów (dronekit), domyślnie <repo>/venv (jeśli istnieje)
#   SITL_TERMINAL   auto (xfce4-terminal, potem xterm) albo none (bez okien, logi w logs/)
#   SITL_READY_S    ile sekund czekać po pojawieniu się mapy (domyślnie 8)
#   SWARM_READY_S   ile sekund czekać, gdy wszystkie drony roju już się zgłosiły (domyślnie 20)
#   SITL_SPEEDUP    przyspieszenie SITL dla misji z waypointami (domyślnie 2; pościg i roje zawsze 1)
#   TAIL_AFTER_RTL_S  ile sekund nagrywać po RTL (domyślnie 10; lądowania nie nagrywamy)
#   SWARM_FLIGHT_S  po ilu sekundach przerwać lab 05_a, który lata do Ctrl+C (domyślnie 90)

set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$DIR/../.." && pwd)"
SWARM_DIR="$REPO/labs/05_uklady_autonomiczne"
ARENA_DIR="$REPO/pipeline/drones_battle"
GIFS_DIR="$REPO/slides/gifs"
LOG_DIR="$DIR/logs"
mkdir -p "$LOG_DIR"

ARDUPILOT_DIR="${ARDUPILOT_DIR:-$HOME/ardupilot}"
SIM="$ARDUPILOT_DIR/Tools/autotest/sim_vehicle.py"
ARDUPILOT_VENV="${ARDUPILOT_VENV:-$HOME/venv-ardupilot}"
LAB_VENV="${LAB_VENV:-$REPO/venv}"
SITL_TERMINAL="${SITL_TERMINAL:-auto}"
SITL_READY_S="${SITL_READY_S:-8}"
SWARM_READY_S="${SWARM_READY_S:-20}"
FAST="${SITL_SPEEDUP:-2}"
SWARM_FLIGHT_S="${SWARM_FLIGHT_S:-90}"
TAIL_AFTER_RTL_S="${TAIL_AFTER_RTL_S:-10}"

# --- eksperymenty: slot | symulator | przyspieszenie SITL | maks. lot [s] | opis ----------
# Przyspieszenie (sim_vehicle.py --speedup) tylko tam, gdzie lab nie liczy czasu zegarem
# ściennym: pościg i roje sterują w pętli z time.time(), więc lecą w czasie rzeczywistym.
SLOTS=(
    "00_start|single|$FAST|180|Pierwszy lot (opcjonalnie)"
    "00_serce|single|$FAST|240|Dron rysuje serce (opcjonalnie)"
    "01_wiatr|single|$FAST|120|Misja 1: wiatr"
    "02_skanowanie|single|$FAST|300|Misja 2: skanowanie terenu"
    "03_tsp|single|$FAST|300|Misja 3: kurier (TSP)"
    "04_poligon|single|$FAST|300|Misja 4: wielokąt"
    "05_poscig|single|1|180|Misja 5: pościg"
    "06_inspekcja|single|$FAST|300|Misja 6: inspekcja budynku"
    "07_cucker_smale|swarm3|1|$SWARM_FLIGHT_S|Misja 7: rój (3 drony)"
    "08_rozdzielenie_roju|swarm8|1|300|Misja 8: rozdzielenie roju (8 dronów)"
    "09_arena|arena|1|0|Misja 9: arena"
)

field()      { echo "$1" | cut -d'|' -f"$2"; }
slot_name()  { field "$1" 1; }
slot_sim()   { field "$1" 2; }
slot_speed() { field "$1" 3; }
slot_limit() { field "$1" 4; }
slot_desc()  { field "$1" 5; }
is_optional() { [[ "$(slot_name "$1")" == 00_* ]]; }
has_gif() { [[ -f "$GIFS_DIR/$(slot_name "$1").gif" ]]; }

# --- opcje -----------------------------------------------------------------------------
MODE=""
SELECTED=()
WITH_OPTIONAL=0
ARENA_SITL=0
MAX_SECONDS=20
ASSUME_YES=0
MAKE_PDF=1
while [[ $# -gt 0 ]]; do
    case "$1" in
        --all) MODE=all ;;
        --missing) MODE=missing ;;
        --with-optional) WITH_OPTIONAL=1 ;;
        --arena-sitl) ARENA_SITL=1 ;;
        --max-seconds) MAX_SECONDS="$2"; shift ;;
        --yes|-y) ASSUME_YES=1 ;;
        --no-pdf) MAKE_PDF=0 ;;
        -h|--help) sed -n '2,32p' "${BASH_SOURCE[0]}"; exit 0 ;;
        *) SELECTED+=("$1"); MODE=list ;;
    esac
    shift
done

# --- środowisko --------------------------------------------------------------------------
if [[ -f "$ARDUPILOT_VENV/bin/activate" ]]; then
    SIM_ACTIVATE="source '$ARDUPILOT_VENV/bin/activate' && "
else
    SIM_ACTIVATE="source ~/.profile; "
fi
if [[ -z "${VIRTUAL_ENV:-}" && -f "$LAB_VENV/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source "$LAB_VENV/bin/activate"
fi
PY="$(command -v python3)"
cd "$REPO" || exit 1

[[ -x "$SIM" ]] || { echo "BŁĄD: nie ma $SIM (ustaw ARDUPILOT_DIR)."; exit 1; }
"$PY" -c "import importlib.util as u; assert all(u.find_spec(m) for m in ('dronekit', 'matplotlib', 'PIL'))" 2>/dev/null \
    || { echo "BŁĄD: $PY nie ma dronekit/matplotlib/pillow (aktywuj venv repo albo ustaw LAB_VENV)."; exit 1; }
command -v wmctrl >/dev/null || echo "UWAGA: brak wmctrl (sudo apt install wmctrl) - okna nie ułożą się same."
command -v xdotool >/dev/null || echo "WSKAZÓWKA: sudo apt install xdotool - wtedy terminale symulatorów same się schowają."

if [[ "$SITL_TERMINAL" == "auto" ]]; then
    SITL_TERMINAL=none
    for t in xfce4-terminal xterm; do command -v "$t" >/dev/null && { SITL_TERMINAL="$t"; break; }; done
fi

# --- SITL --------------------------------------------------------------------------------
stop_sitl() {
    pkill -f sim_vehicle.py 2>/dev/null
    killall -q arducopter mavproxy.py 2>/dev/null
    pkill -f mavproxy 2>/dev/null
    [[ -x "$ARENA_DIR/stop_arena.sh" ]] && "$ARENA_DIR/stop_arena.sh" >/dev/null 2>&1
    sleep 3
    killall -q -9 arducopter 2>/dev/null
    pkill -9 -f sim_vehicle.py 2>/dev/null
}

start_single() {  # $1 = speedup
    local cmd="${SIM_ACTIVATE}cd '$ARDUPILOT_DIR/ArduCopter' && '$SIM' -v ArduCopter --no-rebuild -w --speedup ${1:-1} --map --out=127.0.0.1:14550"
    case "$SITL_TERMINAL" in
        xfce4-terminal) xfce4-terminal --disable-server --minimize --title "gif-sitl" -x bash -c "$cmd" >/dev/null 2>&1 & ;;
        xterm) xterm -iconic -T "gif-sitl" -e bash -c "$cmd" >/dev/null 2>&1 & ;;
        *) nohup bash -c "$cmd" >"$LOG_DIR/sitl.log" 2>&1 & ;;
    esac
}

map_title() {
    wmctrl -l 2>/dev/null | awk '{ $1 = $2 = $3 = ""; sub(/^ +/, ""); print }' | grep -m1 -E '(^|[^-])Map$'
}

wait_for_map() {
    command -v wmctrl >/dev/null || { sleep 40; return 0; }
    local i
    for i in $(seq 1 120); do
        [[ -n "$(map_title)" ]] && { sleep "$SITL_READY_S"; return 0; }
        sleep 1
    done
    echo "UWAGA: mapa MAVProxy nie pojawiła się w 120 s - nagram dalej, ale bez mapy."
    return 1
}

hide_terminals() {
    command -v xdotool >/dev/null || return 0
    local w
    for w in $(xdotool search --name '^(gif-sitl|ArduCopter|arena-)' 2>/dev/null); do
        xdotool windowminimize "$w" 2>/dev/null
    done
}

start_sim() {  # $1 = single | swarm3 | swarm8, $2 = speedup
    stop_sitl
    echo ">>> start SITL: $1 (x${2:-1})"
    case "$1" in
        single) start_single "${2:-1}" ;;
        swarm3) bash "$SWARM_DIR/start_swarm.sh" >"$LOG_DIR/swarm.log" 2>&1 ;;
        swarm8) bash "$SWARM_DIR/start_swarm_2.sh" >"$LOG_DIR/swarm.log" 2>&1 ;;
    esac
    wait_for_map
    hide_terminals
    case "$1" in
        swarm3) wait_for_swarm 3 ;;
        swarm8) wait_for_swarm 8 ;;
    esac
}

wait_for_swarm() {  # $1 = liczba dronów; mapa pojawia się z pierwszym dronem, reszta może jeszcze startować
    if (( $1 > 3 )) && (( $(nproc) < 4 )); then
        echo "UWAGA: $1 symulatorów na $(nproc) CPU - start będzie wolny. Najlepiej dać VM co najmniej 4 rdzenie."
    fi
    if ! "$PY" -m pipeline.presentation_gifs.sitl_ready --count "$1" --timeout 240; then
        echo "UWAGA: nie wszystkie drony się zgłosiły - lab może nie połączyć się z resztą."
    fi
    sleep "$SWARM_READY_S"
    hide_terminals
}

# --- nagrywanie --------------------------------------------------------------------------
record_lab() {  # $1 = slot, $2 = max flight [s]
    "$PY" -m pipeline.presentation_gifs record "$1" --yes --no-frames --max-seconds "$MAX_SECONDS" \
        --max-flight "${2:-300}" --tail-after-rtl "$TAIL_AFTER_RTL_S"
}

record_arena() {
    if [[ "$ARENA_SITL" == "1" ]]; then
        stop_sitl
        echo ">>> start areny na SITL (start_arena.sh)"
        bash "$ARENA_DIR/start_arena.sh" || return 1
        "$PY" -m pipeline.drones_battle.arena_orchestrator --backend sitl \
            --attacker pipeline.drones_battle.teams.hunters.attacker \
            --defender pipeline.drones_battle.teams.tricksters.defender
        bash "$ARENA_DIR/stop_arena.sh" >/dev/null 2>&1
        "$PY" -m pipeline.presentation_gifs arena --no-frames
    else
        "$PY" -m pipeline.presentation_gifs arena --kinematic --no-frames
    fi
}

cleanup() { echo; echo "Sprzątam symulatory..."; stop_sitl; exit 130; }
trap cleanup INT TERM

# --- menu --------------------------------------------------------------------------------
print_menu() {
    echo
    echo "Eksperymenty (GIF-y w slides/gifs/):"
    local i=1 entry mark
    for entry in "${SLOTS[@]}"; do
        mark="   "; has_gif "$entry" && mark="[x]"
        printf "  %2d) %s %-22s %s\n" "$i" "$mark" "$(slot_name "$entry")" "$(slot_desc "$entry")"
        i=$((i + 1))
    done
    echo
    echo "  a) wszystkie misje 1-9      A) wszystkie + opcjonalne"
    echo "  m) tylko brakujące          numery, np. 3 7 11"
    echo "  q) wyjście"
}

if [[ -z "$MODE" ]]; then
    print_menu
    read -r -p "Wybór: " choice
    case "$choice" in
        q|Q|"") exit 0 ;;
        a) MODE=all ;;
        A) MODE=all; WITH_OPTIONAL=1 ;;
        m) MODE=missing ;;
        *) MODE=list
           for n in $choice; do
               [[ "$n" =~ ^[0-9]+$ ]] && (( n >= 1 && n <= ${#SLOTS[@]} )) \
                   && SELECTED+=("$(slot_name "${SLOTS[$((n - 1))]}")") || echo "pomijam '$n'"
           done ;;
    esac
    if [[ "$MODE" != "list" ]] || printf '%s\n' "${SELECTED[@]}" | grep -q '^09_arena$'; then
        read -r -p "Misja 9 (arena) na SITL? [t/N] " a
        [[ "$a" == [tTyY]* ]] && ARENA_SITL=1
    fi
fi

QUEUE=()
for entry in "${SLOTS[@]}"; do
    name="$(slot_name "$entry")"
    case "$MODE" in
        all) { is_optional "$entry" && [[ "$WITH_OPTIONAL" == "0" ]]; } || QUEUE+=("$entry") ;;
        missing) { has_gif "$entry" || { is_optional "$entry" && [[ "$WITH_OPTIONAL" == "0" ]]; }; } || QUEUE+=("$entry") ;;
        list) printf '%s\n' "${SELECTED[@]}" | grep -qx "$name" && QUEUE+=("$entry") ;;
    esac
done
[[ ${#QUEUE[@]} -gt 0 ]] || { echo "Nic do nagrania."; exit 0; }

echo
echo "Kolejka (${#QUEUE[@]}): $(for e in "${QUEUE[@]}"; do printf '%s ' "$(slot_name "$e")"; done)"
echo "Każdy eksperyment startuje na świeżym SITL. Ctrl+C przerywa i sprząta symulatory."

DONE=()
FAILED=()
for entry in "${QUEUE[@]}"; do
    name="$(slot_name "$entry")"
    sim="$(slot_sim "$entry")"
    while true; do
        echo
        echo "======================================================================"
        echo " $name  |  $(slot_desc "$entry")"
        echo "======================================================================"
        before="$(stat -c %Y "$GIFS_DIR/$name.gif" 2>/dev/null || echo 0)"
        if [[ "$sim" == "arena" ]]; then
            record_arena
        else
            start_sim "$sim" "$(slot_speed "$entry")"
            record_lab "$name" "$(slot_limit "$entry")"
            stop_sitl
        fi
        after="$(stat -c %Y "$GIFS_DIR/$name.gif" 2>/dev/null || echo 0)"
        if [[ "$after" != "0" && "$after" != "$before" ]]; then
            DONE+=("$name"); break
        fi
        echo "!!! $name: GIF nie powstał."
        if [[ "$ASSUME_YES" == "1" ]]; then FAILED+=("$name"); break; fi
        read -r -p "r = powtórz, Enter = dalej, q = koniec: " a
        case "$a" in
            r|R) continue ;;
            q|Q) FAILED+=("$name"); break 2 ;;
            *) FAILED+=("$name"); break ;;
        esac
    done
done

stop_sitl
trap - INT TERM

if [[ ${#DONE[@]} -gt 0 ]]; then
    echo
    echo ">>> klatki dla LaTeX-a"
    "$PY" "$GIFS_DIR/gif_do_klatek.py" "${DONE[@]}"
    if [[ "$MAKE_PDF" == "1" ]] && command -v pdflatex >/dev/null; then
        echo ">>> kompilacja slides/main_licealisci.tex"
        (cd "$REPO/slides" && pdflatex -interaction=nonstopmode main_licealisci.tex >/dev/null \
            && pdflatex -interaction=nonstopmode main_licealisci.tex >/dev/null \
            && echo "PDF: slides/main_licealisci.pdf") || echo "pdflatex zgłosił błąd (zobacz slides/main_licealisci.log)"
    fi
fi

echo
echo "Nagrane:      ${DONE[*]:-nic}"
[[ ${#FAILED[@]} -gt 0 ]] && echo "Nie wyszło:   ${FAILED[*]}"
echo "GIF-y:        $GIFS_DIR"
