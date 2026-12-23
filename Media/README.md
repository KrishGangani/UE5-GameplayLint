# P10 · Media

Charts and the Showcase screenshots. Every number in a chart or a caption comes from the bench batches named in [09](../Explanation/09_Testing_And_Benchmarks.md); the Showcase scene measures nothing.

## Charts

Drawn by [`Tools/showcase/make_charts.py`](../Tools/showcase/make_charts.py) from the committed score files and reports. To redraw them: `python -I Tools\showcase\make_charts.py`.

| File | What it shows |
|---|---|
| `detection.png` | Seeded defects flagged, by rule: the stock run against GameplayLint |
| `rule_time.png` | Each rule's time per checked asset: median and p99 |
| `incremental.png` | How many of the 914 new findings each incremental mode finds after a change |
| `architecture.png` | The plugins, the engine parts they use, and the six rules |

## The scene: "The Reading Hall"

A library in the afternoon sun. **Every object on the shelves stands for one asset of the bench corpus**, and the card in front of it carries the asset's real name. A light means that a recorded report has a finding for that asset; the card then shows the finding, word for word.

| Light | Meaning | Source |
|---|---|---|
| none | no finding | |
| amber | the stock run gave the asset a warning | batch `2026-11-21_041526_baseline`, F0 |
| violet | GameplayLint: unknown tag | batch `2026-12-21_131226_polish_f1`, F1 |
| red | GameplayLint: dangling row | same |
| blue | GameplayLint: bad curve | same |
| green | GameplayLint: the three update-budget rules | same |
| circle around the ledger | findings that are new after the mutations M1–M4 (incremental run with dependents) | batch `2026-12-21_133333_polish_incr2`, I3 |

- **1,002 objects:** the 200 scored defects and the 802 controls. Eight more assets of the corpus are not on the shelves: the held-out case that v1 is expected to miss, and seven whose own class check already fails ("masked", `09`).
- **The circle shows 463 objects, not 914:** one asset can have several new findings, and an object shows only its first. All 914 findings are in the report.
- **The replay's pace is chosen for the eye.** It is not a timing. The scan itself takes about a second and draws nothing.
- The scene is built by scripts from CC0 art ([CREDITS](../CREDITS.md)) and own geometry; the map and the art are not in git.

## Showcase screenshots

Git holds 1920 px JPGs. The full-size PNGs (12 stills at 3840×2160; two real-time frames at 1920×1080) are in the git-ignored `Portfolio/Screenshots/` and in the portfolio's shared drive folder. Made by [Tools/showcase/make_stills.py](../Tools/showcase/make_stills.py).

**Raw** (no text added). Rendered with Movie Render Queue at 3840×2160, 16 samples (2026-12-23; render times in `09`, "Stage B"). 13 and 14 are frames of the two real-time runs and are not counted as 4K stills:

| File | What it shows |
|---|---|
| [01_hall_web.jpg](Screenshots/Raw/01_hall_web.jpg) | The hall, before any scan |
| [02_lint_web.jpg](Screenshots/Raw/02_lint_web.jpg) | After the GameplayLint pass |
| [03_stock_web.jpg](Screenshots/Raw/03_stock_web.jpg) | After the stock pass, same camera as 02 |
| [04_shelf_web.jpg](Screenshots/Raw/04_shelf_web.jpg) | The sunny side after the GameplayLint pass |
| [05_finding_web.jpg](Screenshots/Raw/05_finding_web.jpg) | One finding close up |
| [06_ledger_web.jpg](Screenshots/Raw/06_ledger_web.jpg) | The ledger changed: new findings among its dependents |
| [07_vault_web.jpg](Screenshots/Raw/07_vault_web.jpg) | The vault and the light shafts |
| [08_high_web.jpg](Screenshots/Raw/08_high_web.jpg) | From above, after the GameplayLint pass |
| [09_table_web.jpg](Screenshots/Raw/09_table_web.jpg) | A reading table, after the stock pass |
| [10_cards_web.jpg](Screenshots/Raw/10_cards_web.jpg) | Cards with asset names |
| [11_sweep_web.jpg](Screenshots/Raw/11_sweep_web.jpg) | The GameplayLint pass on its way |
| [12_ladder_web.jpg](Screenshots/Raw/12_ladder_web.jpg) | The shaded side of a bay, before any scan |
| [13_live_stock_web.jpg](Screenshots/Raw/13_live_stock_web.jpg) | Real-time frame, stock run |
| [14_live_lint_web.jpg](Screenshots/Raw/14_live_lint_web.jpg) | Real-time frame, GameplayLint, same moment |

**Annotated** (Inter captions). 01–06 are drawn by `Tools/annotate.py` from [Tools/showcase/annotations.json](../Tools/showcase/annotations.json); 07–09 by `make_stills.py`:

| File | Caption | Numbers |
|---|---|---|
| [01_problem_annotated_web.jpg](Screenshots/Annotated/01_problem_annotated_web.jpg) | Everything looks fine. | 200 seeded defects among 1,002 assets |
| [02_stock_annotated_web.jpg](Screenshots/Annotated/02_stock_annotated_web.jpg) | It sees 28. | 28 of 200 flagged by the stock run |
| [03_lint_annotated_web.jpg](Screenshots/Annotated/03_lint_annotated_web.jpg) | It finds all 200. | 200 of 200; 0 of 802 controls |
| [04_finding_annotated_web.jpg](Screenshots/Annotated/04_finding_annotated_web.jpg) | Which asset, which field, why. | Worst median 0.032 ms, worst p99 0.062 ms per asset |
| [05_dependents_annotated_web.jpg](Screenshots/Annotated/05_dependents_annotated_web.jpg) | The broken assets are its dependents. | 1 of 914 against 914 of 914 |
| [06_honest_annotated_web.jpg](Screenshots/Annotated/06_honest_annotated_web.jpg) | Seeded defects, one project size. | About 1.33× in one run, target 1.10× |
| [07_live_stock_annotated_web.jpg](Screenshots/Annotated/07_live_stock_annotated_web.jpg) | 28 of 200 found. (Frame 13) | As above |
| [08_live_lint_annotated_web.jpg](Screenshots/Annotated/08_live_lint_annotated_web.jpg) | 200 of 200 found. (Frame 14) | As above |
| [09_before_after_web.jpg](Screenshots/Annotated/09_before_after_web.jpg) | Before/after card: frames 13 and 14 with a detail and the status panel | As above |

## Videos (not in git)

In the git-ignored `Portfolio/Video/` and the portfolio's shared drive folder. Made by [Tools/showcase/make_videos.py](../Tools/showcase/make_videos.py); how the real-time part was recorded and checked is in [08](../Explanation/08_Debugging_And_Profiling.md). H.264 High, yuv420p, `+faststart`, no metadata.

| File | Format | Contents |
|---|---|---|
| `GameplayLint_Cinematic_1440p.mp4` | 2560×1440, 30 fps, 65.5 s, 72.2 MB, AAC | Title card → the hall → objects that look fine → before: the stock run passes, 28 amber lights → after: GameplayLint passes, 200 lights → cards light up along a shelf → one finding close up → the bench card → the ledger changes and its dependents light up → the hall from above (caption: the honest limits) → end card with the CC0 credits and Krish Gangani. 0.8 s cross-fades; CC0 birdsong, a clock and a quiet CC0 music bed |
| `GameplayLint_Gameplay_1080p60.mp4` | 1920×1080, 60 fps, 45.0 s, 62.2 MB, AAC | Two real-time runs of the packaged Showcase with the same camera path, joined with a plain cut at 22.5 s: the stock run's findings, then GameplayLint's. The panel counts the assets passed and lists the newest findings. Birdsong and a clock only |

**Smoothness of the gameplay recording** (measured by `make_videos.py gameplay` with [measure_repeats.py](../Tools/showcase/measure_repeats.py); a frame is a repeat when it differs from the one before by less than 0.1 at 480×270 greyscale; the first and last second, the fades, are left out): 7 of 2,579 frames repeat (0.27 %), never two in a row.

## Upload kit (not in git)

In `Portfolio/Fiverr/` and the shared drive folder. Built and checked by [Tools/fiverr_kit.py](../Tools/fiverr_kit.py) from [Tools/showcase/fiverr_kit.json](../Tools/showcase/fiverr_kit.json). `fiverr_kit.py check` prints `KIT OK`.

| File | What it is |
|---|---|
| `01_cover_1024x768.png` | The cover: still 02 (the hall after the GameplayLint pass), with the project name, one line and two bench results |
| `02_before_after_1024x768.png` | The before/after card (annotated 09) |
| `03_finding_1024x768.png` | Still 05, captioned "Every finding names the asset, the field and the reason" |
| `04_dependents_1024x768.png` | Still 06, captioned "A tag was removed: the assets that depend on it light up. Art: Poly Haven" |
| `GameplayLint_Fiverr.mp4` | 1920×1080, 30 fps, 65.5 s, 47.6 MB: the film, scaled down from 1440p |
| `GameplayLint_Project_Explained.pdf` | 8 pages in plain English: problem, investigation, solution, tests, measured results with their limits, the Showcase |
| `Fiverr_Portfolio.txt` | Listing title (42 characters) and description (1,071 characters) |
