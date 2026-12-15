"""Recording studio for the GIFs of slides/main_licealisci.tex.

Run from the repository root (or use ``nagraj_gify.sh``, which also activates the venv)::

    python -m pipeline.presentation_gifs                      # menu
    python -m pipeline.presentation_gifs list                 # slots and what is already recorded
    python -m pipeline.presentation_gifs record 01_wiatr 5    # chosen slots (name or number)
    python -m pipeline.presentation_gifs record --missing     # all slots without a GIF
    python -m pipeline.presentation_gifs record --all         # everything again
    python -m pipeline.presentation_gifs arena --kinematic    # Misja 9 without SITL (replay of a new match)
    python -m pipeline.presentation_gifs frames               # GIF -> frames for LaTeX (also done after record)

Each slot starts its own SITL (simulators of ``/opt/ardupilot`` or ``ARDUPILOT_DIR`` + one
MAVProxy map), runs a ready-made scenario from ``showcase/`` (or the arena), records the map
and the 3D view side by side and stops SITL again. GIFs go to ``slides/gifs/<slot>.gif``.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from typing import Optional

from pipeline.presentation_gifs import arena, studio
from pipeline.presentation_gifs.catalog import REPO_ROOT, SLIDES_GIFS, SLOTS, Slot, find, key

FRAMES_SCRIPT = SLIDES_GIFS / "gif_do_klatek.py"


def cmd_list(_: argparse.Namespace) -> None:
    print(f"   {'slot':24} {'GIF':4} scenariusz")
    for slot in SLOTS:
        done = "tak" if slot.gif.exists() else "-"
        name = slot.name + (" (opc.)" if slot.optional else "")
        print(f"{key(slot):>2} {name:24} {done:4} {slot.scenario}: {slot.title}")


def to_frames(names: list[str]) -> None:
    if names:
        subprocess.run([sys.executable, str(FRAMES_SCRIPT), *names], cwd=REPO_ROOT, check=False)


def compile_slides() -> None:
    from shutil import which

    if which("pdflatex") is None:
        print("(brak pdflatex - slajdy skompiluj u siebie)")
        return
    print(">>> kompilacja slides/main_licealisci.tex")
    for _ in range(2):
        result = subprocess.run(["pdflatex", "-interaction=nonstopmode", "main_licealisci.tex"],
                                cwd=REPO_ROOT / "slides", capture_output=True, check=False)
    print("PDF: slides/main_licealisci.pdf" if result.returncode == 0 else
          "pdflatex zgłosił błąd (zobacz slides/main_licealisci.log)")


def record_one(slot: Slot, args: argparse.Namespace) -> bool:
    if slot.name == "09_arena" and getattr(args, "arena_kinematic", False):
        return arena.make_gif(slot.gif, kinematic=True)
    return studio.record_scenario(slot, speedup=args.speedup, max_seconds=args.max_seconds)


def record(slots: list[Slot], args: argparse.Namespace) -> None:
    if not slots:
        print("Nic do nagrania.")
        return
    print("Kolejka: " + " ".join(s.name for s in slots))
    print("Każdy slot startuje własny SITL; nie ruszaj okien w trakcie nagrania. Ctrl+C przerywa.")
    done, failed = [], []
    for slot in slots:
        while True:
            print("\n" + "=" * 72)
            try:
                ok = record_one(slot, args)
            except KeyboardInterrupt:
                print("\nPrzerwano.")
                ok = False
                failed.append(slot.name)
                break
            if ok:
                done.append(slot.name)
                break
            print(f"!!! {slot.name}: GIF nie powstał.")
            if args.yes:
                failed.append(slot.name)
                break
            answer = input("r = powtórz, Enter = dalej, q = koniec: ").strip().lower()
            if answer == "r":
                continue
            failed.append(slot.name)
            if answer == "q":
                slots = []
            break
        if not slots:
            break
    if done and not args.no_frames:
        print("\n>>> klatki dla LaTeX-a")
        to_frames(done)
        if args.pdf:
            compile_slides()
    print(f"\nNagrane:    {' '.join(done) or 'nic'}")
    if failed:
        print(f"Nie wyszło: {' '.join(failed)}")
    print(f"GIF-y:      {SLIDES_GIFS}")


def selected(args: argparse.Namespace) -> list[Slot]:
    if args.all:
        return [s for s in SLOTS if args.optional or not s.optional]
    if args.missing:
        return [s for s in SLOTS if not s.gif.exists() and (args.optional or not s.optional)]
    if args.slots:
        return [find(n) for n in args.slots]
    raise SystemExit("Podaj slot(y), --missing albo --all (lista: python -m pipeline.presentation_gifs list).")


def cmd_record(args: argparse.Namespace) -> None:
    record(selected(args), args)


def cmd_menu(args: argparse.Namespace) -> None:
    print("\nNagrania do slajdów (mapa MAVProxy po lewej, wizualizacja 3D po prawej):\n")
    for slot in SLOTS:
        mark = "[x]" if slot.gif.exists() else "[ ]"
        extra = "  (opcjonalnie)" if slot.optional else ""
        print(f"  {key(slot):>2}) {mark} {slot.name:22} {slot.title}{extra}")
    print("\n   a) wszystkie misje 1-9     A) wszystkie z opcjonalnymi")
    print("   m) tylko brakujące         albo klawisze, np. 2 5 9 s")
    print("  q) wyjście")
    choice = input("\nWybór: ").strip()
    if choice in ("", "q", "Q"):
        return
    args.all = choice in ("a", "A")
    args.optional = choice == "A"
    args.missing = choice == "m"
    args.slots = [] if (args.all or args.missing) else choice.replace(",", " ").split()
    try:
        slots = selected(args)
    except (SystemExit, IndexError, ValueError) as error:
        print(f"Nie rozumiem wyboru: {error}")
        return
    record(slots, args)


def cmd_arena(args: argparse.Namespace) -> None:
    slot = find("09_arena")
    if args.kinematic:
        ok = arena.make_gif(slot.gif, recording=args.recording, kinematic=True, attacker=args.attacker,
                            defender=args.defender, seed=args.seed)
    elif args.recording != "sitl":
        ok = arena.make_gif(slot.gif, recording=args.recording)
    else:
        ok = studio.record_arena(slot, attacker=args.attacker, defender=args.defender)
    if ok and not args.no_frames:
        to_frames([slot.name])


def cmd_frames(args: argparse.Namespace) -> None:
    to_frames(args.slots or [p.stem for p in sorted(SLIDES_GIFS.glob("*.gif"))])


def add_record_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--speedup", type=float, default=None, help="przyspieszenie SITL (domyślnie: ze scenariusza)")
    parser.add_argument("--max-seconds", type=float, default=None, help="długość GIF-a (domyślnie: ze slotu)")
    parser.add_argument("--yes", "-y", action="store_true", help="po nieudanym nagraniu idź dalej bez pytania")
    parser.add_argument("--no-frames", action="store_true", help="nie zamieniaj GIF-ów na klatki dla LaTeX-a")
    parser.add_argument("--pdf", action="store_true", help="na końcu skompiluj slajdy (pdflatex)")
    parser.add_argument("--arena-kinematic", action="store_true",
                        help="Misja 9 bez SITL: nowy mecz w modelu kinematycznym (odtworzenie, bez mapy)")


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m pipeline.presentation_gifs",
                                     description="Nagrania GIF do slajdów dla licealistów (gotowe scenariusze na SITL).")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("list", help="sloty i stan nagrań").set_defaults(func=cmd_list)

    menu = sub.add_parser("menu", help="menu (domyślnie)")
    add_record_options(menu)
    menu.set_defaults(func=cmd_menu)

    rec = sub.add_parser("record", help="nagraj sloty")
    rec.add_argument("slots", nargs="*", help="np. 01_wiatr albo numer z listy")
    rec.add_argument("--all", action="store_true", help="wszystkie sloty po kolei")
    rec.add_argument("--missing", action="store_true", help="tylko sloty bez GIF-a")
    rec.add_argument("--optional", action="store_true", help="z --all/--missing: także 00_start i 00_serce")
    add_record_options(rec)
    rec.set_defaults(func=cmd_record)

    ar = sub.add_parser("arena", help="Misja 9: mecz na SITL albo GIF z nagrania")
    ar.add_argument("--recording", default="sitl",
                    help="sitl (domyślnie: nowy mecz na SITL), latest albo plik .jsonl (odtworzenie)")
    ar.add_argument("--kinematic", action="store_true", help="nowy mecz bez SITL (model kinematyczny)")
    ar.add_argument("--attacker", default="hunters", help="drużyna z teams/")
    ar.add_argument("--defender", default="tricksters", help="drużyna z teams/")
    ar.add_argument("--seed", type=int, default=1)
    ar.add_argument("--no-frames", action="store_true")
    ar.set_defaults(func=cmd_arena)

    fr = sub.add_parser("frames", help="GIF -> klatki dla LaTeX-a (slides/gifs/klatki/)")
    fr.add_argument("slots", nargs="*", help="domyślnie wszystkie GIF-y")
    fr.set_defaults(func=cmd_frames)

    args = parser.parse_args(argv)
    if args.command is None:
        args = parser.parse_args(["menu"] + (argv or sys.argv[1:]))
    args.func(args)


if __name__ == "__main__":
    main()
