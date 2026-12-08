# Rysunki do instrukcji KPTLD_05_WIND

Poglądowe rysunki (matplotlib) do teorii zawisu drona w wietrze, wklejone do `../KPTLD_05_WIND.docx`.

## Skrypt `generuj_rysunki.py`

```bash
python generuj_rysunki.py <katalog_wyjściowy>     # np. python generuj_rysunki.py .
```

Katalog wyjściowy podaje się jako argument (tworzony, jeśli nie istnieje), więc skrypt działa z dowolnego miejsca.

| Funkcja | Opis | Plik wynikowy |
|---|---|---|
| `arrow(ax, p0, p1, color, lw, ls, ms, z)` | pomocnicza: strzałka (wektor siły) od `p0` do `p1` | – |
| `drone(ax, cx, cy, ang_deg, w, color)` | pomocnicza: uproszczony widok boczny drona (rama + 2 wirniki) obrócony o `ang_deg` | – |
| `fig_forces()` | siły działające na drona w zawisie przy wietrze (ciąg, ciężar, opór) | `rys1_sily.png` |
| `fig_drag()` | opór aerodynamiczny w funkcji prędkości wiatru | `rys2_opor.png` |
| `fig_column()` | „słup powietrza” – intuicja dla wzoru na siłę oporu | `rys2_slup_powietrza.png` |
| `fig_angle()` | kąt przechyłu potrzebny do kompensacji wiatru | `rys3_kat.png` |
| `fig_balance()` | równowaga sił przy przechyle | `rys3_rownowaga.png` |
| `fig_topview()` | kierunek wiatru i przechyłu w widoku z góry | `rys4_kierunek.png` |
| `fig_ned()` | układ współrzędnych NED | `rys5_ned.png` |
| `fig_gust()` | reakcja na podmuch wiatru | `rys6_podmuch.png` |
| `fig_timeline()` | oś czasu eksperymentu z wiatrem | `rys7_os_czasu.png` |
