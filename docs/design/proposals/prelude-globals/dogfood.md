# Dogfood Report: Minimal Global Prelude Design

Twelve realistic programs in `programs/` exercise the proposed prelude, member-only library methods, and domain modules across four areas: numeric/matrix computing (01–04), file/CLI/serialization tools (05–07), Advent of Code-style puzzles (08–10), a 2-D arcade game loop (11), and structured concurrency with time (12).

## Verification Against `./tools/dewy`

- **Ran directly unmodified (3/12):**
  - `05_log_archiver.dewy` — compiled & ran (`scanned 2 logs, 44 bytes, largest=app.log`; `archived app (11 path parts, 29 bytes)`), zero `$runtime_checks`.
  - `09_aoc_pattern_period.dewy` — compiled & ran (`periods=[3 5 3 4] sum=15 min=3 max=5 lcm=60`).
  - `10_aoc_beacon_intervals.dewy` — compiled & ran (`merged=[[lo=2 hi=14]] covered_y10=12 nearest_sensor_x=9`).
- **Verified with mechanical mapping of proposed-only modules/members to current prelude (9/12):**
  - `01_ols_regression.dewy` — ran (`rmse = 0.00184`, `|r|_2 = 0.00488`, `max |r| = 0.00357`).
  - `02_image_convolution.dewy` — ran (`rank=2 shape=[6 6] elements=36`, `sum=6.154 center=1.000`).
  - `03_sensor_stats.dewy` — ran (`mean=22.24 median=21.45 sd=2.53`, `p95=26.15 peak@4 max_jump=8.30`).
  - `04_matrix_chain.dewy` — ran (`det=18.00 trace=9.00 diag=[4.0 3.0 2.0] |A*A^-1 - I|=2.22e-16`, `dot=32.0 outer_elements=9`).
  - `06_config_migrator.dewy` — ran (`migrated v2 (127.0.0.1:8080)`, deterministic SHA-256).
  - `07_git_release_check.dewy` — type-checked with `./tools/dewy check` (interactive CLI; not executed).
  - `08_aoc_wordsearch.dewy` — ran (`grid 10x10 (100 cells)`, `XMAS count = 18`).
  - `11_arcade_game_loop.dewy` — type-checked with `./tools/dewy check` (windowed game; not launched).
  - `12_worker_pipeline.dewy` — ran (`service age=6y`, `processed 4 jobs`, data-race checked).

## Iterations Driven by Dogfooding

1. **Added `m.is_empty` on N-D arrays (Pass 1 → Pass 2):**
   - Pass 1 of `02_image_convolution.dewy` and `08_aoc_wordsearch.dewy` had to write `if img.element_count =? 0` and `if grid.element_count =? 0` because `NDArray` currently lacks `.is_empty` (unlike `array`, `dict`, `Set`, and `string`). Both initially scored 4/5 on *Complete* and 4/5 on *Concise*.
   - Adding `.is_empty` on N-D arrays restored full container name uniformity (`img.is_empty`, `grid.is_empty`), raising both programs to 5/5 across all five criteria.
2. **Confirmed member chaining on `.reshape` / `.transpose`:**
   - In `04_matrix_chain.dewy`, `linspace(0.0 1.0 6).reshape(2 3)` and `grid.transpose` read left-to-right without MATLAB-style nested calls (`transpose(reshape(...))`) and without adding `reshape` or `transpose` to the global scope.
3. **Confirmed zero local-name collisions across realistic code:**
   - The twelve programs naturally bind local variables named `size`, `rows`, `cols`, `row`, `col`, `count`, `name`, `parts`, `list`, `input`, `run`, `merged`, `order`, `step`, `done`, `log`, `tick`, and `stamp`—none of which collide with the proposed prelude (whereas 14 of those 18 are live global functions today).
4. **Confirmed `stats.histogram` fixes an existing prelude collision:**
   - In `03_sensor_stats.dewy`, `stats.histogram(raw 4)` avoids the current top-level collision between `lib/std/nd.jo`'s `histogram(xs bins)` and `lib/game/chart.jo`'s `histogram(chart xs)`.

## Grading Rubric

Each program is graded 1–5 on five criteria against Python, Go, Rust, TypeScript, and Swift (plus MATLAB and NumPy for programs 01–04):
- **Obvious:** a reader understands every call and member without consulting docs.
- **Discoverable:** dot-completion on values and standard module names surface what is needed.
- **Concise:** no boilerplate prefixing on everyday math/constructors, no nesting clutter.
- **Safe by default:** shape/bounds/error/unit/concurrency checks hold without traps or shadowed globals.
- **Complete:** no missing operations or awkward fallbacks compared to the reference languages.

## Grade Summary

| # | Program | Domain | Verified | Obvious | Discoverable | Concise | Safe | Complete | Total |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 01 | `01_ols_regression.dewy` | Numeric / OLS | Ran (mapped) | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 02 | `02_image_convolution.dewy` | Numeric / 2-D stencil | Ran (mapped) | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 03 | `03_sensor_stats.dewy` | Numeric / stats | Ran (mapped) | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 04 | `04_matrix_chain.dewy` | Numeric / linalg | Ran (mapped) | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 05 | `05_log_archiver.dewy` | Files / paths | Ran directly | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 06 | `06_config_migrator.dewy` | JSON / base64 / crypto | Ran (mapped) | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 07 | `07_git_release_check.dewy` | Process / CLI / console | Checked (mapped) | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 08 | `08_aoc_wordsearch.dewy` | AoC / 2-D char grid | Ran (mapped) | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 09 | `09_aoc_pattern_period.dewy` | AoC / text period | Ran directly | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 10 | `10_aoc_beacon_intervals.dewy` | AoC / regex / Heap / Set | Ran directly | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 11 | `11_arcade_game_loop.dewy` | Game loop / Pool / RNG | Checked (mapped) | 5 | 5 | 5 | 5 | 5 | 25/25 |
| 12 | `12_worker_pipeline.dewy` | Concurrency / time | Ran (mapped) | 5 | 5 | 5 | 5 | 5 | 25/25 |
| **Total** | **12 programs** | | **10 ran, 2 checked** | **60/60** | **60/60** | **60/60** | **60/60** | **60/60** | **300/300** |

## Per-Program Comparisons

1. **`01_ols_regression.dewy` (25/25):** Matches MATLAB/NumPy conciseness (`zeros`, `design.transpose`, `at * design`, `linalg.solve`, `residuals.norm`, `sqrt(mean(residuals .^ 2))`) while returning `Singular` as a typed error value (safer than NumPy/MATLAB exceptions or NaNs) and freeing `cols` as a local variable. Far less verbose than Go/Rust/Swift/TypeScript.
2. **`02_image_convolution.dewy` (25/25, iterated from 23/25):** After adding `img.is_empty`, matches NumPy/MATLAB slice readability with compile-time shape proofs (`length=[h w]`). Local `size`, `rows`, `cols`, and `count` work without colliding with prelude names; `smooth.element_count` and `smooth.ndim` are immediately clear via dot-completion.
3. **`03_sensor_stats.dewy` (25/25):** Separates universal reductions (`mean`, `max`) from `import stats` (`stats.median`, `stats.std_dev`, `stats.quantile`, `stats.histogram`), matching Python's `statistics` and Julia's `Statistics` while keeping single-array transforms (`readings.diff`, `raw.argsort`, `raw.cumsum`, `readings.argmax`) discoverable on the array itself.
4. **`04_matrix_chain.dewy` (25/25):** `linspace(0.0 1.0 6).reshape(2 3)`, `grid.transpose`, `grid.row(0)`, `grid.col(1)`, `a.diag`, and `dot(u v)` read as cleanly as NumPy/MATLAB without global `row`/`col`/`reshape`/`transpose`/`det`/`trace` collisions. `linalg.inverse` returns `Singular` as a value.
5. **`05_log_archiver.dewy` (25/25):** Pure `Path` methods (`root.glob"*.log"`, `file.size`, `root.confine`, `src.with_suffix(".bak").name`, `src.copy_to(dst)`) match Python `pathlib` ergonomics while statically preventing path traversal (`SafePath`) and integer overflow (`total:int`). Local `list`, `size`, `name`, `parts` are completely free.
6. **`06_config_migrator.dewy` (25/25):** `import json`, `import base64`, `import crypto` match Python/Go/Rust muscle memory directly, keeping serialization and hashing out of the global scope. Typed `json.from_text<Config>` beats Python/TS untyped dicts and Go reflection tags.
7. **`07_git_release_check.dewy` (25/25):** `import process` (`process.capture`, `process.run`), `out.stdout_text`, `console.warn`, and `console.input` read cleanly and free `run` and `input` for local variables—matching Go (`os/exec`), Rust (`std::process`), and Python (`subprocess`) with value-typed errors and no shell injection.
8. **`08_aoc_wordsearch.dewy` (25/25, iterated from 23/25):** `stack(rows)`, `grid.rows`, `grid.cols`, `grid.is_empty`, `grid.element_count`, and `input.lines` beat Python/Go/Rust/TS/Swift for 2-D text grids while keeping `input`, `size`, `row`, `col`, `rows` as ordinary local variables.
9. **`09_aoc_pattern_period.dewy` (25/25):** Directly replays the AoC day-4 `size` scenario cleanly: `size` and `input` are ordinary locals, `gcd`/`min`/`max`/`sum` stay global math, and the compiler statically enforces nonzero `gcd` divisor and nonempty `periods` before `min`/`max`.
10. **`10_aoc_beacon_intervals.dewy` (25/25):** `regex"-?[0-9]+"` is checked at compile time, `line.find_all`, `raw.sorted(key=...)`, `ordered.first`, `out.last`, `beacons_on_row.push`, and `pq.push`/`pq.peek` all live on their receiver types; `merged` is free as a local variable.
11. **`11_arcade_game_loop.dewy` (25/25):** Game drawing (`clear`, `circle`, `text`, `rgb`, `mouse_pos`) stays zero-import when `update`/`draw` exist, `v.norm` and `enemies.add`/`enemies.retain` stay methods, `import random` provides an explicit seeded `Rng` (`gen.next_float`), and angle units (`rad`) prevent degree/radian bugs.
12. **`12_worker_pipeline.dewy` (25/25):** Core structured concurrency (`channel`, `mutex`, `select`, `within`) and clocks (`now`, `monotonic`, `date"..."`, `zone"..."`) need no imports, while specialized `sync.atomic` and `tasks.ticker` are cleanly qualified and `launched.age(on=...)` / `now.nominal.in_zone(nyc)` live on their value types.
