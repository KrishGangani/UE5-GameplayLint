# Scan batch 2026-12-21_131245_polish_incr

Corpus: 1000 assets, seed 1, ground truth sha256 `11fdc0bea9a7fe60`. CPU affinity: 0xFFFF (performance cores only; hybrid CPU).

Medians across measured runs, [min-max]. The priming run is excluded.

| Config | Runs | Validation phase (s) | Process wall (s) | Commandlet (s) | Checked | Invalid | Valid with warnings | GL findings |
|---|---|---|---|---|---|---|---|---|
| F1 | 1 | 1.21 [1.21-1.21] | 7.59 [7.59-7.59] | 1.41 [1.41-1.41] | 1010 | 524 | 60 | 1114 |
| I0 | 1 | 1.15 [1.15-1.15] | 7.52 [7.52-7.52] | 1.34 [1.34-1.34] | 4 | 0 | 0 | 0 |
| I1 | 1 | 1.17 [1.17-1.17] | 7.52 [7.52-7.52] | 1.35 [1.35-1.35] | 4 | 0 | 1 | 1 |
| I2 | 1 | n/a | 2.45 [2.45-2.45] | n/a | 0 | 0 | 0 | n/a |
| I3 | 1 | 1.59 [1.59-1.59] | 7.80 [7.80-7.80] | 1.80 [1.80-1.80] | 493 | 476 | 14 | 1020 |

Runs not ok (unexpected exit code, or a permanent corpus tag reported invalid): none.
Detection and false positives: `python -I Tools/score.py --batch 2026-12-21_131245_polish_incr`.

**Note (added 2026-12-21, after the run):** the I2 run is **invalid**. The editor crashed during engine start-up (`Assertion failed: !m_IsReadOnly`, `ZenServerState.cpp:344`), before any project module loaded, and exited with 3, which the check at the time accepted as "assets failed". It wrote no report, which is why the incremental score of this batch has no I2 row. `run_scan.py` now also requires the report; I2 was re-run in batch `2026-12-21_133333_polish_incr2` (`09`, mega-polish verification).
