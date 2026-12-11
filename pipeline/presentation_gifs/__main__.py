"""Manager: records the GIFs for slides/main_licealisci.tex.

Run from the repository root::

    python -m pipeline.presentation_gifs list                 # slots, scripts, what is already recorded
    python -m pipeline.presentation_gifs record 01_wiatr      # one slot (also: record 1)
    python -m pipeline.presentation_gifs record --missing     # all slots without a GIF, one after another
    python -m pipeline.presentation_gifs record --all         # everything again
    python -m pipeline.presentation_gifs arena --kinematic    # Misja 9 without SITL
    python -m pipeline.presentation_gifs frames               # GIF -> frames for LaTeX (also done after record)

Before each lab the manager says which SITL setup it needs and waits for Enter.
GIFs go to slides/gifs/<slot>.gif; after that slides/gifs/gif_do_klatek.py turns
them into frames, so the next ``pdflatex main_licealisci.tex`` shows the animation.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from typing import Optional

from pipeline.presentation_gifs import arena
from pipeline.presentation_gifs.catalog import REPO_ROOT, SLIDES_GIFS, SLOTS, Slot, find

FRAMES_SCRIPT = SLIDES_GIFS / "gif_do_klatek.py"


def cmd_list(_: argparse.Namespace) -> None:
    print(f"{'slot':22} {'GIF':4} {'skrypt':55} SITL")
    for slot in SLOTS:
        done = "tak" if slot.gif.exists() else "-"
        name = slot.name + (" (opc.)" if slot.optional else "")
        print(f"{name:22} {done:4} {slot.script or 'pipeline/drones_battle (nagranie meczu)':55} {slot.sitl}")


def to_frames(names: list[str]) -> None:
    if names:
        subprocess.run([sys.executable, str(FRAMES_SCRIPT), *names], cwd=REPO_ROOT, check=False)


def ask(slot: Slot, assume_yes: bool) -> str:
    print("\n" + "=" * 72)
    print(f"{slot.name}  |  {slot.title}")
    print(f"skrypt: {slot.script or '-'}")
    print(f"potrzebne: {slot.sitl}")
    if assume_yes:
        return "y"
    answer = input("Enter = nagrywaj, s = pomiń, q = zakończ: ").strip().lower()
    return answer or "y"


def record_slot(slot: Slot, args: argparse.Namespace) -> bool:
    if slot.name == "09_arena":
        return arena.make_gif(slot.gif, recording=args.recording, kinematic=args.kinematic)
    command = [sys.executable, "-m", "pipeline.presentation_gifs.recorder", str(slot.script_path), str(slot.gif),
               "--mode", args.mode, "--max-seconds", str(args.max_seconds),
               "--max-flight", str(args.max_flight), "--tail-after-rtl", str(args.tail_after_rtl)]
    if args.headless:
        command.append("--headless")
    result = subprocess.run(command, cwd=REPO_ROOT, check=False)
    if result.returncode != 0:
        print(f"Skrypt {slot.script} zakończył się błędem ({result.returncode}).")
    return slot.gif.exists()


def cmd_record(args: argparse.Namespace) -> None:
    if args.all:
        slots = [s for s in SLOTS if args.optional or not s.optional]
    elif args.missing:
        slots = [s for s in SLOTS if not s.gif.exists() and (args.optional or not s.optional)]
    elif args.slots:
        slots = [find(name) for name in args.slots]
    else:
        raise SystemExit("Podaj slot(y), --missing albo --all (lista: python -m pipeline.presentation_gifs list).")
    recorded: list[str] = []
    previous_sitl: Optional[str] = None
    for slot in slots:
        if previous_sitl and slot.sitl != previous_sitl and slot.name != "09_arena":
            print(f"\nUWAGA: zmiana symulatora. Zatrzymaj poprzedni (np. ./labs/05_uklady_autonomiczne/stop_swarm.sh), "
                  f"potem uruchom: {slot.sitl}")
        answer = ask(slot, args.yes)
        if answer == "q":
            break
        if answer == "s":
            continue
        if record_slot(slot, args):
            recorded.append(slot.name)
        previous_sitl = slot.sitl
    if recorded and not args.no_frames:
        to_frames(recorded)
    print(f"\nNagrane: {', '.join(recorded) or 'nic'}.")
    if recorded:
        print("Teraz: cd slides && pdflatex main_licealisci.tex (dwa razy).")


def cmd_arena(args: argparse.Namespace) -> None:
    slot = find("09_arena")
    if arena.make_gif(slot.gif, recording=args.recording, kinematic=args.kinematic, attacker=args.attacker,
                      defender=args.defender, seed=args.seed) and not args.no_frames:
        to_frames([slot.name])


def cmd_frames(args: argparse.Namespace) -> None:
    subprocess.run([sys.executable, str(FRAMES_SCRIPT), *args.slots], cwd=REPO_ROOT, check=False)


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m pipeline.presentation_gifs",
                                     description="Nagrywanie GIF-ów z labów do slajdów dla licealistów.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="sloty i stan nagrań").set_defaults(func=cmd_list)

    rec = sub.add_parser("record", help="nagraj sloty (lab + SITL -> GIF)")
    rec.add_argument("slots", nargs="*", help="np. 01_wiatr albo 1")
    rec.add_argument("--all", action="store_true", help="wszystkie sloty po kolei")
    rec.add_argument("--missing", action="store_true", help="tylko sloty bez GIF-a")
    rec.add_argument("--optional", action="store_true", help="z --all/--missing: także 00_start i 00_serce")
    rec.add_argument("--mode", choices=("screen", "plot"), default="screen",
                     help="screen = mapa SITL + wykres obok siebie (domyślnie), plot = tylko wykres")
    rec.add_argument("--max-seconds", type=float, default=20.0, help="długość GIF-a; dłuższe loty są przyspieszane")
    rec.add_argument("--headless", action="store_true", help="bez okien (tylko wykres)")
    rec.add_argument("--tail-after-rtl", type=float, default=10.0,
                     help="kończ nagranie N s po RTL/LAND, bez lądowania (0 = czekaj na koniec labu)")
    rec.add_argument("--max-flight", type=float, default=300.0,
                     help="po N s wyślij Ctrl+C do labu (05_a lata, dopóki się go nie przerwie)")
    rec.add_argument("--yes", "-y", action="store_true", help="nie pytaj przed każdym slotem")
    rec.add_argument("--no-frames", action="store_true", help="nie zamieniaj GIF-ów na klatki dla LaTeX-a")
    rec.add_argument("--recording", default="latest", help="arena: plik .jsonl albo latest")
    rec.add_argument("--kinematic", action="store_true", help="arena: nowy mecz bez SITL")
    rec.set_defaults(func=cmd_record)

    ar = sub.add_parser("arena", help="GIF Misji 9 z nagrania meczu")
    ar.add_argument("--recording", default="latest", help="plik .jsonl albo latest (najnowszy w matches/)")
    ar.add_argument("--kinematic", action="store_true", help="zagraj nowy mecz bez SITL")
    ar.add_argument("--attacker", default="hunters", help="drużyna z teams/ (z --kinematic)")
    ar.add_argument("--defender", default="tricksters", help="drużyna z teams/ (z --kinematic)")
    ar.add_argument("--seed", type=int, default=1)
    ar.add_argument("--no-frames", action="store_true")
    ar.set_defaults(func=cmd_arena)

    fr = sub.add_parser("frames", help="GIF -> klatki dla LaTeX-a (slides/gifs/klatki/)")
    fr.add_argument("slots", nargs="*", help="domyślnie wszystkie GIF-y")
    fr.set_defaults(func=cmd_frames)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
