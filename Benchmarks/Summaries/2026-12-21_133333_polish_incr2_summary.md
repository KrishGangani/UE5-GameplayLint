# Scan batch 2026-12-21_133333_polish_incr2

Corpus: 1000 assets, seed 1, ground truth sha256 `11fdc0bea9a7fe60`. CPU affinity: 0xFFFF (performance cores only; hybrid CPU).

Medians across measured runs, [min-max]. The priming run is excluded.

| Config | Runs | Validation phase (s) | Process wall (s) | Commandlet (s) | Checked | Invalid | Valid with warnings | GL findings |
|---|---|---|---|---|---|---|---|---|
| F1 | 1 | 1.55 [1.55-1.55] | 9.20 [9.20-9.20] | 1.82 [1.82-1.82] | 1010 | 524 | 60 | 1114 |
| I0 | 1 | 1.33 [1.33-1.33] | 8.73 [8.73-8.73] | 1.54 [1.54-1.54] | 4 | 0 | 0 | 0 |
| I1 | 1 | 1.27 [1.27-1.27] | 8.94 [8.94-8.94] | 1.50 [1.50-1.50] | 4 | 0 | 1 | 1 |
| I2 | 1 | 2.48 [2.48-2.48] | 10.29 [10.29-10.29] | 2.72 [2.72-2.72] | 843 | 508 | 43 | 1081 |
| I3 | 1 | 1.79 [1.79-1.79] | 9.39 [9.39-9.39] | 2.05 [2.05-2.05] | 493 | 476 | 14 | 1020 |

Runs not ok (unexpected exit code, no report written, or a permanent corpus tag reported invalid): none.
Detection and false positives: `python -I Tools/score.py --batch 2026-12-21_133333_polish_incr2`.
