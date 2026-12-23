# P10 · GameplayLint: meaning-level checks for gameplay data

**Author:** Krish Gangani · [github.com/KrishGangani](https://github.com/KrishGangani)

**Domain:** Editor tools & automation · developer productivity · **Difficulty:** ★★★☆☆ · **Engine:** UE 5.8.4

> **Status: v1, measured at one corpus size.** Phases 1–5 are done: the framework, two rule packs (six rules) and incremental dependents are built, with 0 warnings and 8/8 automation tests passing. On a seeded 1,000-asset corpus, GameplayLint finds **200 of 200** seeded defects with **0 false alarms** in 802 control assets. The stock engine run flags 28 of them. After a change, the incremental run with dependents finds **914 of 914** new defects, where the change-only path finds 1 (one run each). Re-verified on 2026-12-21: clean build, 8/8 tests, and the same results. The full profiling matrix (three corpus sizes, interleaved repeated runs) was **not run**; those criteria are marked "not measured" in [09](Explanation/09_Testing_And_Benchmarks.md).

| Phase | 1 Problem | 2 Research | 3 Architecture | 4 Foundation | 5 Implementation | 6 Explanation | 7 Testing | 8 Profiling | 9 Review | 10 Portfolio |
|---|---|---|---|---|---|---|---|---|---|---|
| State | ✓ | ✓ | ✓ final | ✓ | ✓ S1–S8 (S9, S10 dropped) | ✓ written with the code | partial (unit tests, N = 1,000 runs, incl. I0–I3) | not run | per-step reviews | ✓ README, charts, Q&A, film, recording |

---

## Showcase

![The Reading Hall after the GameplayLint pass: 200 lit objects, one colour for each kind of rule](Media/Screenshots/Annotated/03_lint_annotated_web.jpg)

A scan draws nothing, so this scene makes one visible. In "The Reading Hall" **every object stands for one asset of the test corpus**, and its card carries the asset's real name. The stock run passes first and lights up what it warned about. Then GameplayLint passes, and every seeded defect lights up in the colour of its rule. The card shows the finding, word for word from the report.

| Before: the stock run, 28 of 200 | After a change: the dependents |
|---|---|
| ![The stock run has passed: 28 amber lights](Media/Screenshots/Raw/03_stock_web.jpg) | ![The ledger of tags changed: the assets that depend on it light up](Media/Screenshots/Raw/06_ledger_web.jpg) |

**Honesty note.** The scene is for show. It replays recorded bench reports (N = 1,000 assets, one run), and its pace is chosen for the eye: it is not a timing. The defects were seeded on purpose. All numbers come from the bench. What stands in the hall, and what does not, is in [Media/README.md](Media/README.md); the art is CC0 ([CREDITS.md](CREDITS.md)) and not in git.

---

## Problem statement

Gameplay data is a web of references: abilities name tags, loot points at DataTable rows, cooldowns are curves that must rise with level, and an enemy Blueprint promises, by the project's own rules, to do its per-frame work through an update budget. Unreal checks single assets well. It checks much less about whether a **relation** still holds after the *referenced* asset changes. When a row is removed or a tags file is edited, the asset that is now broken is not the one that changed, so incremental validation never looks at it. Details: [Explanation/01_Problem_Analysis.md](Explanation/01_Problem_Analysis.md).

## What already exists (and the honest gap)

Epic's Data Validation plugin is a complete framework:
- validators run on save, from menus, before submit and in CI;
- C++ validators are found by reflection;
- there is an incremental (changelist) path with a hook for extra assets, fixers, per-validator timing and an extensible commandlet.

Unknown gameplay tags already raise a load warning, and GAS, Smart Objects and StateTree check their own references.

What the reviewed tools don't do:
- generic relation rules across user-defined data;
- re-validating the unchanged **victims** of a change (the engine has the hook and the registry data, and nothing uses them for this);
- rules taken from a team's documented mistakes;
- published detection or false-positive rates.

The tag part of the gap is weaker than first planned, and the write-up says so. Details: [Explanation/01b_Research_Findings.md](Explanation/01b_Research_Findings.md).

## Engineering approach

- **Every rule is a Data Validation validator.** It derives from one small abstract base class that gives it a stable ID, a lesson, a timer, a report and the engine's pass/fail contract.
- **A shared walker** hands each rule every value of one struct type inside an asset (structs, arrays, maps, instanced objects, DataTable rows, Blueprint defaults and component templates), with a readable path.
- **Incremental runs re-check the victims.** Each rule asks the asset registry which unchanged assets a change can break. Tag and row references are recorded as searchable names when assets are saved, so no asset is loaded to find the victims.
- **Rules ship as plugins (packs):**
  - a generic data pack: unknown tags, dangling DataTable/CurveTable rows, curve contracts;
  - a pack built from UE5-UpdateBudget's documented mistakes: per-frame ticking outside the update budget, budget clients in the wrong tick group or never ticking.
- **A child of the engine's commandlet** adds a path filter, a changelist read from a file, a JSON report and a meaningful exit code.

Details: [Explanation/02_System_Architecture.md](Explanation/02_System_Architecture.md).

## Architecture diagram

Final (v1.0): [Explanation/02_System_Architecture.md](Explanation/02_System_Architecture.md) §5–6 (mermaid).

## Before / after comparison

Seeded corpus: 1,000 assets, seed 1. It holds 200 seeded defects in every structural variant: top level, nested, arrays, maps, instanced objects and structs, DataTable rows and Blueprint defaults. There are also 130 near-miss controls and 672 clean assets.

![Seeded defects found, by defect class](Benchmarks/Charts/detection_by_class.svg)

| | Stock `-run=DataValidation` | GameplayLint (all six rules) |
|---|---|---|
| Seeded defects flagged | **28 / 200**, all unknown tags, as load **warnings** (the asset stays valid) | **200 / 200**, each an error or warning with a rule ID and a field path |
| Dangling row handles, bad curves, tick-budget mistakes | 0 / 172 | 172 / 172 |
| Control assets with any finding | 0 / 802 | **0 / 802** |
| Same result as the stock run when no rule is on (F0) | — | yes: identical per-asset results in 4 + 4 interleaved runs |

**One known miss.** The corpus also holds one defect of a kind the rules do not know (a table and a row name kept in two plain fields). It was held out on purpose, is not part of the 200, and was not found (0 of 1). Seven more broken assets are already caught by their own class check and are not counted either ([09](Explanation/09_Testing_And_Benchmarks.md)).

## Benchmark results

![Rule time per checked asset](Benchmarks/Charts/rule_time_per_asset.svg)

- **Rule cost per asset** (one F1 run, N = 1,000): median 0.001–0.032 ms, p99 at most 0.062 ms per rule. The on-save target was a median ≤ 0.5 ms and a p99 ≤ 5 ms.
- **A scan is mostly editor start-up:** 9.3 s per process, of which the validation phase of 1,011 assets is under 1 s for the stock run (median of 4).
- **Not measured:**
  - the full-scan overhead against the stock run under the interleaved protocol. One indicative F1 run's validation phase was about 1.33 × F0's, outside the 1.10 × target;
  - the N = 500 / 5,000 trend;
  - incremental speed (SC7, defined at N = 5,000). At N = 1,000, single runs only: gathering the dependents took 5.6 ms, but I3's validation phase (1.79 s) was longer than the full F1 scan's (1.55 s), so the time target would not be met at that size.
- **Incremental completeness (SC6), N = 1,000, one run each:** after the mutations M1–M4, the full scan has 914 new findings. I3 (precise dependents) finds all 914 and validates 493 assets. I1 (rules on, changed assets only) finds 1. The control mutation M4 adds none.
- Data and run log: [Benchmarks/](Benchmarks/README.md). Full criteria table: [09](Explanation/09_Testing_And_Benchmarks.md).

## Recorded demonstration

A film (2560×1440, 65.5 s) and a real-time recording of the packaged Showcase (1920×1080 at 60 fps, 45 s) are in the portfolio's shared drive folder, not in git; [Media/README.md](Media/README.md) describes both. The automation tests in `GameplayLintBench/Private/Tests/` show each rule on in-memory assets.

## Source code

The UE project is in [GameplayLint/](GameplayLint/) (UE 5.8.4, C++):
- the reusable framework is the plugin `GameplayLintCore`;
- the rule packs are the plugins `GameplayLintDataRules` and `GameplayLintUpdateBudget`;
- the fixture data types are in the game module `GameplayLint`, and the corpus generator is in the editor module `GameplayLintBench`;
- run scripts and tools are in [Tools/](Tools/).

## Documentation

| File | Contents |
|---|---|
| [00_Project_Overview](Explanation/00_Project_Overview.md) | Identity, demonstration, presentation, industry relevance |
| [01_Problem_Analysis](Explanation/01_Problem_Analysis.md) | Problem, existing work, the first rule pack's sources, root-cause hypotheses, success criteria, measurement plan |
| [01b_Research_Findings](Explanation/01b_Research_Findings.md) | Phase 2: verified engine behaviour (UE 5.8.4) and what it changed in the design |
| [02_System_Architecture](Explanation/02_System_Architecture.md) | Final v1.0: modules, classes, rules, flows, defaults, safety rules, growth, limits, rejected alternatives |
| [03_Implementation_Roadmap](Explanation/03_Implementation_Roadmap.md) | The small, ordered build steps; the stock baseline is captured before any rule code |
| [04](Explanation/04_CPP_Fundamentals.md) · [05](Explanation/05_Line_By_Line_Code_Explanation.md) · [06](Explanation/06_Unreal_APIs_And_Macros.md) · [07](Explanation/07_Common_Mistakes.md) | C++ fundamentals, line-by-line code, APIs and macros, common mistakes. Written step by step with the code (current to S8) |
| [09](Explanation/09_Testing_And_Benchmarks.md) | Every check and benchmark batch so far |
| [08](Explanation/08_Debugging_And_Profiling.md) · [10](Explanation/10_Interview_Questions.md) · [11](Explanation/11_Optimization_Decisions.md) · [12](Explanation/12_Future_Scalability.md) | Debugging and profiling, interview questions, optimisation decisions, future scalability. Filled in during Phases 5–10 |
| [Phase2_Raw_Notes/](Explanation/Phase2_Raw_Notes/README.md) | The research audit trail |
| [Research/](Explanation/Research/) | The portfolio-wide research this project draws on: job market, technical challenges, existing solutions, local engine verification |

## Why studios care

Tools and developer productivity appear in 33 of 57 job postings reviewed, and in 9 of 10 lead roles. Respawn asks for "automated content validation" and for tools whose impact is measured. Ubisoft's Assassin's Creed Origins team described daily automated validation of world data whose parts depend on each other. Sources: [research/01](Explanation/Research/01_job_market.md), [research/02](Explanation/Research/02_technical_challenges.md).

**Main risk:** keeping the rules general enough to be useful outside this portfolio. Mitigations: rules are configured by class paths and property annotations, not hard-coded types, and each project's lessons are a separate pack.

## Folder layout

```text
P10_GameplayLint\
├── README.md        ← this page (the project's portfolio page)
├── Explanation\     ← 00–12, research findings, raw notes, research copies
├── Benchmarks\      ← Raw\ + Summaries\, run protocol
├── Media\           ← charts, Showcase screenshots (the videos are not in git)
├── Tools\           ← build, package, smoke and validate scripts; CPU mask; run and scoring scripts; Tools\showcase\ makes the media
└── GameplayLint\    ← the Unreal Engine project (UE 5.8.4)
```

## License

The Showcase art, sounds and music are CC0 and listed in [CREDITS.md](CREDITS.md); they are downloaded by `Tools/fetch_assets.py` and never committed. The code is MIT, see [LICENSE](LICENSE). Unreal Engine itself is not included and is covered by Epic Games' own license.
