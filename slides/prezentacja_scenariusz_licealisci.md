# Ściąga do wersji dla licealistów (`main_licealisci.tex`)

Uzupełnienie `prezentacja_scenariusz.md`: tylko to, co nowe. ~70 stron PDF (z odsłonami), ale wiele slajdów to obrazek + jedno zdanie.

## Rytm (maks. 55 min z pytaniami)

Wersja skrócona: 44 slajdy (52 strony PDF z odsłonami). Wycięte: MAVLink, Pre-Arm, architektura GCS/SITL, schemat quadcoptera, układy współrzędnych (kula, elipsoida, NED), dyskretyzacja, podmuch, metry z GPS, część slajdów o TSP, pościgu, inspekcji i roju. Wszystko jest w historii gita i w `main.tex`.

| Część | Czas | Uwagi |
|---|---|---|
| Zagadka + mapa misji | 3 min | głosowanie rękami A/B/C/D, **nie zdradzać odpowiedzi** (wraca w Misji 3) |
| Wstęp + pierwszy lot + serce | 7 min | |
| Misja 1: wiatr | 5 min | pytanie o kąt: niech zgadują liczbą, potem odsłona (25°) |
| Misje 2–4 | 11 min | „Znajdź błąd!”: daj 20 s na szukanie; „Wzdłuż czy w poprzek?”: głosowanie |
| Misje 5–6 | 7 min | „Celować gdzie JEST czy gdzie BĘDZIE?”: głosowanie przed odsłoną |
| Misje 7–8 | 7 min | „Gdzie w przyrodzie to widzieliście?” (szpaki, ławice ryb, ruch uliczny) |
| Misja 9: arena | 6 min | „Jaką taktykę wybralibyście?” przed GIF-ami |
| Tabela + podsumowanie | 2 min | |
| Pytania | do 7 min | |

## Pytania do sali i odpowiedzi

| Slajd | Pytanie | Odpowiedź (odsłona) |
|---|---|---|
| Zagadka | Ile tras ma kurier z 20 paczkami? | D: 20!/2 ≈ 1,2·10¹⁸, przy milionie tras/s ≈ 38 573 lat |
| Misja 1 | Dron 1,5 kg, wiatr 15 m/s: jaki przechył? | ok. 25°; limit 30° → powyżej ~16,7 m/s wiatr znosi drona |
| Misja 2 | Wzdłuż czy w poprzek pola? | wzdłuż dłuższego boku: 6 przelotów / 5 nawrotów zamiast 7 / 6 |
| Misja 2 | Co jest nie tak z lewą trasą? | 1 punkt na pas → lot po skosie, pokrycie 75% |
| Misja 4 | Co zrobi dron nad dziurą w U? | przeleci nad wcięciem (bierze tylko min i max przecięć) |
| Misja 5 | Celować gdzie cel jest czy gdzie będzie? | gdzie będzie: 7,0 s zamiast 9,7 s |
| Misja 8 | Ile par pilnować przy 8 dronach? | C(8,2) = 28; przy 100 dronach 4950 |

Odsłony (`\uncover<2->`) idą zwykłym „dalej” w przeglądarce PDF.

## GIF-y

Lista plików i polecenia: [`gifs/README.md`](gifs/README.md). Animacje grają w Adobe Acrobat Reader (jak animacja kątów Eulera). Pusty slot pokazuje ramkę z nazwą pliku, więc przed wykładem łatwo sprawdzić, czego brakuje.
