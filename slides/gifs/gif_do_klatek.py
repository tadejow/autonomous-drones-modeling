"""Zamienia pliki .gif z katalogu slides/gifs/ na klatki PNG dla pakietu `animate`.

Uzycie (z katalogu glownego repo albo z slides/):
    python slides/gifs/gif_do_klatek.py            # wszystkie *.gif
    python slides/gifs/gif_do_klatek.py 03_tsp     # tylko jeden plik (bez .gif)

Dla pliku gifs/<nazwa>.gif powstaje katalog gifs/klatki/<nazwa>/ z plikami
frame_000.png, frame_001.png, ... oraz info.tex (fps i numer ostatniej klatki).
Makro \\gifslot{<nazwa>}{...} w main_licealisci.tex samo wykrywa info.tex:
jest -> animacja, brak -> ramka "Miejsce na GIF".

Parametry: MAX_SZER (px) i MAX_KLATEK - wieksze GIF-y sa zmniejszane
i probkowane rzadziej, zeby PDF nie puchl (fps jest wtedy dopasowany,
wiec czas trwania animacji sie nie zmienia).
"""
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageSequence

MAX_SZER = 960
MAX_KLATEK = 150
KATALOG = Path(__file__).resolve().parent


def jasnosc(obraz) -> float:
    """Ułamek prawie białych pikseli w obrazie w skali szarości."""
    return sum(obraz.histogram()[236:]) / (obraz.width * obraz.height)


def pomin_rozruch(klatki, max_pominiete: int = 15) -> int:
    """Ile pierwszych klatek pominąć, zanim okna się ułożą (nagrania ekranu z nagraj_gify.sh).

    Ułożony kadr: po prawej białe okno wykresu, po lewej ciemna mapa MAVProxy. Wcześniejsze klatki
    (terminal, puste okna) to rozruch. Jeśli w pierwszych klatkach nie ma ułożonego kadru, nic nie pomija.
    """
    for i, kl in enumerate(klatki[:max_pominiete]):
        szare = kl.convert("L")
        if jasnosc(szare.crop((kl.width // 2, 0, kl.width, kl.height))) > 0.7 and \
                jasnosc(szare.crop((0, 0, kl.width // 2, kl.height))) < 0.4:
            return i
    return 0


def konwertuj(gif: Path) -> None:
    cel = KATALOG / "klatki" / gif.stem
    if cel.exists():
        shutil.rmtree(cel)
    cel.mkdir(parents=True)

    im = Image.open(gif)
    klatki, czasy = [], []
    for kl in ImageSequence.Iterator(im):
        klatki.append(kl.convert("RGB"))
        klatki[-1].info = {}
        czasy.append(kl.info.get("duration", im.info.get("duration", 50)) or 50)

    if gif.stem[:2].isdigit():
        pominiete = pomin_rozruch(klatki)
        klatki, czasy = klatki[pominiete:], czasy[pominiete:]

    krok = max(1, -(-len(klatki) // MAX_KLATEK))  # zaokraglenie w gore
    klatki = klatki[::krok]
    sredni_ms = sum(czasy) / len(czasy) * krok
    fps = max(1, round(1000 / sredni_ms))

    for i, kl in enumerate(klatki):
        if kl.width > MAX_SZER:
            kl = kl.resize((MAX_SZER, round(kl.height * MAX_SZER / kl.width)), Image.LANCZOS)
        # paleta 256 kolorow (jak w samym GIF-ie) -> pliki kilka razy mniejsze
        kl = kl.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        kl.info = {}
        kl.save(cel / f"frame_{i:03d}.png", optimize=True)

    (cel / "info.tex").write_text(
        f"\\def\\giffps{{{fps}}}\\def\\giflast{{{len(klatki) - 1:03d}}}\n", encoding="utf-8"
    )
    print(f"{gif.name}: {len(klatki)} klatek, {fps} fps -> {cel.relative_to(KATALOG.parent)}")


def main() -> None:
    nazwy = sys.argv[1:]
    gify = [KATALOG / f"{n}.gif" for n in nazwy] if nazwy else sorted(KATALOG.glob("*.gif"))
    if not gify:
        print("Brak plikow .gif w", KATALOG)
    for g in gify:
        if not g.exists():
            print("Nie ma pliku", g)
            continue
        konwertuj(g)


if __name__ == "__main__":
    main()
