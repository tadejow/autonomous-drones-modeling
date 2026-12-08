# Przykładowe walki 3 vs 3

Nagrania z backendu kinematycznego (drużyny z `teams/`). Każda walka ma dwa pliki: animację `.gif` i nagranie `.jsonl`, które można odtworzyć:

```bash
python -m pipeline.drones_battle.replay pipeline/drones_battle/examples/03_hunters_evade_tricksters.jsonl
```

| Walka | Atak → obrona | Wynik |
|---|---|---|
| `01_baseline_vs_baseline` | baseline → baseline | atakujący, 15,7 s |
| `02_baseline_vs_hunters_kamikaze` | baseline → hunters | obrońcy, 8,4 s |
| `03_hunters_evade_tricksters` | hunters → tricksters | atakujący, 22,8 s |
| `04_tricksters_decoy_vs_hunters` | tricksters → hunters | obrońcy, 12,7 s |
| `05_tricksters_vs_tricksters` | tricksters → tricksters | obrońcy, 22,2 s |

Walki 5 vs 5: [`5v5/`](5v5/README.md). Opis tego, co widać na każdej animacji, jest w [`../README.md`](../README.md#przykładowe-walki). Brak skryptów w tym katalogu.
