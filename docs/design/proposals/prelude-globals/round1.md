# Design Round 1: Few Global Functions (Dewy Prelude Audit)

## 1. Executive Summary & How the Compiler Builds the Prelude Today

An ordinary Dewy program without a single `import` currently resolves bare identifiers through `compiler/checker_home_index.dewy:module_lookup_now` across five layers:

1. **Dewy prelude (`lib/prelude/*.dewy`, `lib/prelude/*.jo`):** 35 files, 99 unique public names (`dewy_prelude_lookup`).
2. **Sloppy core & std prelude (`lib/core/*.jo`, `lib/std/*.jo`, `lib/math_int.jo`):** loaded into shared `prelude_syms` eagerly or on demand via `STD_FILE_SPEC`. Only single-`_` names are hidden (`lib_private`). `compiler/surface_names.dewy` filters ~27 Sloppy names during *call* resolution (`surface_sees`), **not** bare-identifier lookup—so `let x = zip` or `let x = read_file` still errors `'zip' needs arguments`.
3. **Compiler `universe` (`compiler/checker_startup.dewy`, `compiler/error_ops.dewy`, `compiler/unit_rare.dewy`, `compiler/expr.jo`):** 48 built-in types, 21 constants, 31 public intrinsics (13 `arr=true` container methods + 18 general), plus 4 compiler-recognized calls (`printl`, `fields`, `members`, `error`).
4. **Leaked platform FFI externs:** 14 Win32 externs in `lib/std/` (`CreateThread`, `GetSystemTimeAsFileTime`, etc.) and 58 in `lib/core/windows.jo` lack a leading `_`.
5. **Lazy game prelude (`lib/game/*.jo`):** 36 files, **1,184 unique public names** (603 leaked low-level Vulkan/OpenGL/Wayland/Cocoa/Win32/X11/softgl backend bindings + 579 game-library APIs). Because `game_lookup_ok` defaults to `true`, even a CLI or Advent of Code program with no `update`, `draw`, or `window` resolves `sun`, `pose`, `zone`, `mesh`, `vkCreateImage`, and `sgl_clear` as global functions.

**Why the AoC day-4 `size` bug happened:** Every library method in `lib/core/*.jo`, `lib/std/*.jo`, and `lib/prelude/*.dewy` is declared as a top-level free function so Sloppy UFCS can reach it. Even though `p.size` was decided as a `Path` method (`lib/std/files.jo:751`), both `size(path)` and `size(m)` (`lib/std/nd.jo:62`, `docs/LANGUAGE.md` L933/3646/3743) live in the top-level global scope—alongside `name`, `rows`, `cols`, `row`, `col`, `map`, `filter`, `first`, `last`, `count`, `list`, `parts`, `split`, `trim`, `push`, `pop`, `get`, `set`, `add`, `load`, `store`, `to`, `run`, `wait`, `cancel`, `reset`, `choose`, `jump`, `next`, and `save`.

### Audit Totals

| Scope | Count | Breakdown |
|---|---:|---|
| **Non-game prelude functions** | **410** | **KEEP: 82**, **MEMBER: 188**, **MODULE: 70**, **REMOVE: 48**, **UNCLEAR: 22** |
| Leaked Win32/OS externs (`lib/std/`, `lib/core/windows.jo`) | **72** | All **REMOVE** (prefix `_`/`__`) |
| Non-game prelude constants & vars | **33** | 21 in `universe` + 12 in `lib/` (see §4) |
| Non-game prelude types | **149** | 48 in `universe` + 101 in `lib/` (see §4) |
| Game prelude (`lib/game/*.jo`) | **1,184** | 603 backend/OS externs (hide `_`) + 579 game APIs (gate on game programs + member-only methods; see Q8) |

Applying the rule cuts the non-game global function surface from **410** (plus 72 OS externs and 1,184 game names) down to **82** functions—every one elementary math, a MATLAB-style numeric reduction/constructor, printing, a type/literal constructor, a decided core runtime/concurrency primitive, or introspection.

---

## 2. Questions for David

Candidate name lists (shuffled, names only) for cold-read testing are in [coldread-r57.md](coldread-r57.md). Twelve realistic dogfood programs and their grades (300/300 after one iteration adding `m.is_empty`) are in `programs/` and `dogfood.md`.

### Q1. Element count of an N-D array (replaces global `size(m)`)

```dewy
let grid = zeros(3 4)
printl"shape={grid.length} cells={grid.element_count}"   # [3 4] and 12
let mean_val = sum(grid) / float64(grid.element_count)
```

Removing global `size(m)` moves total element count onto the array itself as a zero-argument member, working uniformly at every rank (1-D returns the same `int64` as `.length`; N-D returns the product of `.length`, matching `m.is_empty` when 0).

Candidate member spellings and trade-offs:

1. **`m.element_count`** — completely explicit, zero collision with `m.count(pred)` or byte size (`p.size`, `size_of<T>`), clear to Python/Go/Rust/TS/Swift/MATLAB readers alike, works uniformly at rank 1 and rank N. Downside: 13 characters.
2. **`m.numel`** — MATLAB (`numel(A)`) and PyTorch (`t.numel()`) standard; short (5 chars) and unambiguous with byte size or `count(pred)`. Downside: abbreviated (may be opaque to non-MATLAB/PyTorch users; check D38).
3. **`m.size`** — NumPy's exact spelling (`a.size`); short (4 chars), and as a member only it cannot collide with a local variable `size`. Downsides: `Path.size` and `size_of<T>` measure **bytes**, so readers may wonder whether `arr.size` is bytes or elements; and on 1-D arrays `xs.size` duplicates `xs.length`.
4. **`m.count`** — short and matches Swift (`a.count`). **Collision verified:** `xs.count(value)`, `xs.count(pred)`, `m.count(value)`, `m.count(pred)`, and `s.count(sub)` already exist (`lib/core/array.jo:100`, `lib/std/dewy.jo:64`, `lib/std/nd.jo:1332–1333,1711–1718`, `lib/core/str.jo:239`). Adding 0-arg `m.count` makes `@m.count` ambiguous, and on `array<bool>` D68 already noted readers confuse bare `mask.count` (length vs count of `true`s).
5. **`m.length.product` / `product(m.length)`** — adds no new member. Downsides: fails on 1-D arrays where `xs.length` is an `int64` rather than an array (breaking rank-generic code, D61), returns arbitrary-precision `int` instead of `int64`, and is verbose for common checks.
6. Also in [coldread-r57.md](coldread-r57.md) for cold reading: `total_length`, `flat_length`, `num_elements`.

Which member spelling should give the total element count of an array?

- **Rec:** `m.element_count` (or `m.numel` if you prefer MATLAB's short word; test List 1 in [coldread-r57.md](coldread-r57.md) cold first). Avoid `m.count` due to the verified collision.
- **Reversible:** yes (library member name, before 1.0).
- **Unblocks:** removing global `size` from the prelude and completing N-D array uniformity (together with `m.is_empty`).

---

### Q2. Number of dimensions of an array (replaces global `ndim(m)`)

```dewy
let flat = [1 2 3]
let grid = zeros(3 4)
printl"{flat.ndim} {grid.ndim}"   # 1 and 2
```

Removing global `ndim(m)` moves dimension count onto the array as a zero-argument member, returning `1` for 1-D arrays and `m.length.length` for N-D arrays. Candidates in [coldread-r57.md](coldread-r57.md) (List 2): `ndim` (NumPy/Julia/current Dewy; abbreviated), `rank` (tensor standard; minor collision with linear-algebra matrix rank), `axis_count` / `dim_count` (explicit, zero collision), `dimensions` / `axes` (risk reading as the shape array itself).

Which member spelling should give an array's number of dimensions?

- **Rec:** `m.ndim` (matches NumPy, Julia, and current Dewy `ndim`, and avoids linear-algebra "matrix rank" ambiguity; verify List 2 cold).
- **Reversible:** yes.
- **Unblocks:** removing global `ndim` from the prelude.

---

### Q3. `xs.reshape(h w)` as an array member

```dewy
let grid = linspace(0.0 1.0 6).reshape(2 3)
let same = values.reshape(other.length...)
```

Making `reshape` a member on arrays keeps D60's one-argument-per-dimension rule (`values.reshape(h w)` and `values.reshape(dims...)`) while allowing left-to-right chaining (`linspace(0.0 1.0 6).reshape(2 3).transpose`) and matching `m.transpose`, `m.flatten`, `m.row(i)`, and `m.col(j)`—with no global `reshape`.

Move `reshape` from a top-level global to an array member?

- **Rec:** yes.
- **Reversible:** yes.
- **Unblocks:** uniform member syntax for every single-array structural transform.

---

### Q4. Linear algebra and statistics modules (`import linalg`, `import stats`)

```dewy
import linalg
import stats

let coeffs = linalg.solve(at * design at * ys) or_throw
let inv = linalg.inverse(a) or_throw
let spread = stats.std_dev(readings)
let [bins edges] = stats.histogram(readings 10)
```

Keeping everyday reductions (`sum`, `product`, `min`, `max`, `mean`, `any`, `all`) and `dot(a b)` in the prelude, this moves 5 matrix-algebra functions (`solve`, `inverse`, `det`, `trace`, `outer`) into `import linalg` and 8 descriptive statistics functions (`median`, `variance`, `std_dev`, `quantile`, `percentile`, `covariance`, `correlation`, `histogram`) into `import stats`. That frees `trace` (a common logging/debugging name) and resolves the existing collision between `nd.jo`'s `histogram` and `chart.jo`'s `histogram`. (Alternative for `det`, `trace`, `inverse`: members `a.det`, `a.trace`, `a.inverse` on 2-D matrices while `solve` and `outer` live in `linalg`.)

Move matrix linear algebra into `import linalg` and descriptive statistics into `import stats`?

- **Rec:** yes (`import linalg` and `import stats`; keep `sum`, `product`, `min`, `max`, `mean`, `any`, `all`, `dot` in the prelude).
- **Reversible:** yes.
- **Unblocks:** cutting 13 specialized math names from the global scope and resolving the `histogram` collision.

---

### Q5. `import json` and `import random`

```dewy
import json
import random

let cfg = json.from_text<Config>(raw) or_throw
let out = json.to_text(cfg indent=2)
let gen = random.rng(2026)
let roll = random.int(1 7)
let token = random.secure_bytes(16) or_throw
```

Aligning with `import csv` (D69), this moves JSON (`from_json`, `to_json`, `parse_json`, `Json`, `JsonError`) into `import json` and randomness (`random`, `random_int`, `random_item`, `random_normal`, `random_bytes`, `secure_random_bytes`, `seed_random`, `rng`, `Rng`, plus `rand`/`randn` as `random.uniform`/`random.normal` or `random.rand`/`random.randn`) into `import random`. All `Rng` methods (`gen.next_float`, `gen.next_int`, `gen.next_item`, `gen.next_normal`, `gen.next_u64`, `gen.shuffle`) and `Json` accessors (`j.as_int`, `j.get`, etc.) become member-only.

Move JSON into `import json` and randomness into `import random` (or keep `rand`/`randn` global as MATLAB array constructors alongside `zeros`/`ones`)?

- **Rec:** yes to `import json` and `import random` for all 13 functions (dropping duplicate `random_normal`); if you want zero-import Monte Carlo arrays, keep only `rand`/`randn` in the prelude.
- **Reversible:** yes.
- **Unblocks:** removing 13 global names and unifying serialization (`import csv`, `import json`) and randomness under explicit modules (coordinating with D10 Q5).

---

### Q6. Standard input on `console` / `stdin` (no bare global `input`)

```dewy
let input = p"input.txt".read_text or_throw        # no prelude collision
let answer = console.input("Proceed? [y/N] ") or_throw
let line = stdin.read_line or_throw
let all = stdin.read_text or_throw
```

This puts standard input on `console` and `stdin` (matching `console.printl`, `console.warn`, `stdout`, and `stderr`), with no bare global `input`, `input_int`, `input_float`, `read_line`, or `read_stdin`. Unlike `print`/`printl`, interactive terminal prompts are rare, whereas `input` is one of the most common local variable names in scripts and puzzles.

Move all standard-input readers onto `console` / `stdin` with no bare global `input` alias?

- **Rec:** yes (keep `print`/`printl` as the only `$shadowable const` console aliases).
- **Reversible:** yes.
- **Unblocks:** freeing `input` and 4 related names from the global scope.

---

### Q7. Process and specialized concurrency modules (`import process`, `import sync`, `import tasks`)

```dewy
import process
import sync
import tasks

let out = process.capture("/usr/bin/git" ["status"]) or_throw
let counter = sync.atomic(0)
let q = sync.mpmc<Job>(64)
let tick = tasks.ticker(20ms)
```

Core structured concurrency (`channel`, `mutex`, `select`, `within`, `race`, `first_ok`) stays in the prelude; child processes (`run`, `run_silent`, `spawn`, `capture`, `exec`, `spawn_detached`, `Child`, `Output`) move to `import process`, lock-free/atomic primitives (`mpmc`, `spsc`, `atomic`, `Mpmc`, `Spsc`, `Atomic`, `CachePadded`) move to `import sync`, and protocol/ticker combinators (`ticker`, `merged`, `serve`, `pipeline`, `Ticker`, `Merged`, `Service`) move to `import tasks`. This removes high-collision English words (`run`, `spawn`, `capture`, `serve`, `pipeline`, `merged`, `ticker`, `atomic`) from the global namespace.

Move child processes into `import process`, lock-free primitives into `import sync`, and protocol combinators into `import tasks`?

- **Rec:** yes (test Lists 3–4 in [coldread-r57.md](coldread-r57.md) cold).
- **Reversible:** yes.
- **Unblocks:** removing 13 high-collision globals while keeping everyday structured concurrency zero-import.

---

### Q8. Small cleanups: `born.age`, `char(code)`, and gating the implicit game prelude

```dewy
let years = date"2000-02-29".age(on=date"2027-02-28")   # Date member, frees `age`
let letter = char(65) or_throw                          # "A", returns char | OutOfRange
```

Three small, independent cleanups:
- **(a) `born.age` / `born.age(on)`:** move `age` (`lib/prelude/time.dewy`) from a global to a `Date` member, freeing `age` as a variable name (amending `time.md` L184).
- **(b) `char(code)`:** replace Sloppy `chr(code)` with a checked constructor on `char` returning `char | OutOfRange` for invalid Unicode scalar values (instead of silently accepting any `int`).
- **(c) Gate the implicit game prelude on game programs:** honor the 2026-10-22 decision that games need no `import` by loading the game prelude (`clear`, `rect`, `circle`, `text`, `rgb`, `mouse_pos`, ...) **only** when a program defines `update`/`draw`, calls `window`, or writes `import game`. Non-game CLI/numeric/AoC programs never see the ~579 game names (`sun`, `pose`, `zone`, `mesh`, `line`, `rect`, `text`, `play`, `stop`, ...). Standalone utilities (`Chart`, `Image`, `GpuArray`) live behind `import chart`, `import image`, `import gpu`.

Approve (a) `born.age`, (b) `char(code)`, and (c) gating the implicit game prelude on game programs?

- **Rec:** yes to all three.
- **Reversible:** yes.
- **Unblocks:** eliminating ~580 game names from non-game programs and removing `age` and `chr` from globals.

---

## 3. Semantics and Moves That Follow Directly from the Rule (No Question Needed)

These follow straight from David's binding rule ("only in very rare instances will there be globally available functions... container operations are methods on the value") and existing decisions in `docs/design/decisions.md`.

### 3.1 Member-only library methods (188 functions — compiler/prelude lookup change)

Library methods on built-in and standard types must resolve **only** after `.` on a receiver value, never as bare top-level identifiers (matching how methods declared inside a Dewy `T:type = [...]` already work).

- **80% use case:** idiomatic Dewy code already calls these with `.` (`xs.push(x)`, `s.split(",")`, `p.read_text`, `h.pop`, `t.in_zone(z)`). Stopping bare-name resolution changes zero idiomatic calls while instantly freeing 188 common words (`name`, `parts`, `list`, `map`, `filter`, `first`, `last`, `count`, `get`, `add`, `load`, `store`, `rows`, `cols`, `row`, `col`, `to`, `wait`, `cancel`, `reset`, ...).
- **Minimal before/after examples:**
  - Containers: `first(xs)` / `map(xs f)` / `push(xs x)` → `xs.first` / `xs.map(f)` / `xs.push(x)`
  - Strings: `split(s ",")` / `trim(s)` / `join(parts ", ")` → `s.split(",")` / `s.trim` / `parts.join(", ")`
  - N-D matrices: `rows(m)` / `cols(m)` / `row(m i)` / `transpose(m)` / `flatten(m)` / `norm(v)` / `to(x 'cpu')` → `m.rows` / `m.cols` / `m.row(i)` / `m.transpose` / `m.flatten` / `v.norm` / `x.to('cpu')`
  - Array analysis: `argmax(xs)` / `argmin(xs)` / `argsort(xs)` / `cumsum(xs)` / `diff(xs)` → `xs.argmax` / `xs.argmin` / `xs.argsort` / `xs.cumsum` / `xs.diff`
  - Paths & files: `size(p)` / `name(p)` / `read_text(p)` / `modified(p)` / `close(f)` → `p.size` / `p.name` / `p.read_text` / `p.modified` / `f.close()`
  - Floats, bits, bytes: `is_nan(x)` / `popcount(n)` / `get_le(b i 4)` → `x.is_nan` / `n.popcount` (D71) / `b.read_le<uint32>(i)` (D71)
  - Handles & domain types: `in_zone(t z)` / `quantize(d ...)` / `next_int(@r 0 n)` / `as_int(j)` / `wait(child)` / `cancel(g)` / `reset(@a)` / `load(atom)` → `t.in_zone(z)` / `d.quantize(...)` / `r.next_int(0 n)` / `j.as_int` / `child.wait` / `g.cancel()` / `a.reset()` / `atom.load`
- **Container uniformity fix (from dogfooding):** add `m.is_empty` on N-D arrays alongside 1-D `array`, `dict`, `Set`, and `string`.

### 3.2 Drop the 12 free string-path file functions in `lib/std/files.jo` + `open_file`

- **80% use case:** reading/writing files beside the script (`p"input.txt".read_text`) or from the working directory (`p"{cwd}/{argv[1]}".read_text`).
- **Before/after:** `read_text("data.txt")`, `file_exists("a")`, `make_directory("out")`, `append_file("log" line)`, `open_file("f")` → `p"data.txt".read_text`, `p"a".exists`, `p"out".mkdir`, `p"log".append_text(line)`, `p"f".open`.
- **Why no question:** `decisions.md` L162 already decided file helpers are `Path` methods, and bare string paths bypass `p"..."`'s file-relative / `SafePath` / `argv` warning rules.

### 3.3 Move obvious standalone domain libraries to modules (no question needed for clear domain silos)

- **`import story` (5 fns + 4 types):** `story(txt)` / `choose(st i)` / `jump(st lbl)` / `next(st)` / `save(st)` / `load(st s)` → `import story`; `let st = story.parse(txt); st.next; st.choose(i)`. (80% use case: only narrative games use `story.jo`; freeing `choose`, `jump`, `next`, `save`, `load` removes 5 huge collision magnets from every program.)
- **`import csv` (3 fns):** `csv_rows` / `from_csv` / `to_csv` → `csv.rows` / `csv.read<T>` / `csv.to_text` (already proposed in D69).
- **`import argparse` (3 fns):** drop legacy `lib/std/cli.jo` (`parse_args`, `read_args`, `args_help`); `import argparse` already exists.
- **`import base64` (2 fns) & `import crypto` (1 fn):** `base64_encode(b)` / `base64_decode(s)` / `sha256(b)` → `base64.encode(b)` / `base64.decode(s)` / `crypto.sha256(b)`. (80% use case: encoding/hashing scripts already expect `import base64` / `import crypto`.)
- **`import save` (6 fns) & `import text` (2 fns):** `save_data` / `load_data` / `delete_data` / `save_dir` / `save_value` / `load_value` → `save.write` / `save.read` / `save.delete` / `save.dir`; `to_text` / `from_text` → `text.encode` / `text.decode<T>`.
- **`stdout.*` / `console.*` (3 fns):** `write(s)` / `flush_output()` / `is_terminal()` → `stdout.write(s)` / `stdout.flush()` / `stdout.is_terminal`.
- **`import os` / `import sys` / `import web` / `import mem` / `import ffi` / `import gpu` / `import time` / `import parallel` (20 fns):**
  - `args()` / `exe_path()` / `temp_dir()` → `os.args` / `os.exe_path` / `os.temp_dir` (80% use case: `main = (argv:array<string>) => ...`).
  - `cpu_count()` & `available_cores()` (duplicate!) / `syscall(...)` → `sys.cpu_count` / `sys.syscall(...)`.
  - `download_file` / `page_url` → `web.download_file` / `web.page_url`.
  - `arena(n)` / `mem_copy` / `mem_set` → `mem.Arena(n)` / `mem.copy` / `mem.set`.
  - `bytes_from` / `str_from_c` → `ffi.bytes_from` / `ffi.str_from_c` (or `ptr` methods).
  - `shader` / `compute` → `gpu.shader` / `gpu.compute` (or game prelude).
  - `convert<T>` / `strict_today` → `time.convert<T>` / `time.strict_today`.
  - `parallel_map` / `parallel_range` / `parallel_update` → `import parallel` (80% use case: Dewy's `parallel loop`).

### 3.4 Hide leaked internals, OS/GPU FFI externs, and already-rejected Sloppy names

- **Filter `surface == 2` in bare-identifier lookup** (`compiler/checker_home_index.dewy` / `checker_idents.dewy`), not just call resolution, so `zip`, `enumerate`, `eprint`, `read_file`, `write_file`, `to_int`, `to_float`, `unix_time`, `parse_date`, `date_text`, `utc_offset`, `sort_by`, `sorted_by`, `assert`, `len`, etc. report `unknown name` (with helpful hint only when called) rather than `'...' needs arguments`.
- **Remove 48 dead Sloppy/internal prelude functions** (prefix internals with `_`/`__`): `named` → `__named`, `short_number` → `_short_number`, `alloc_count` → `_alloc_count`, `mix` (alias of `lerp`), `bytes`/`str_from_bytes` (`as`), `f32_bits`/`f64_bits`/`f32_from_bits`/`f64_from_bits` (`transmute`), `embed`/`embed_dir` (`$include_bytes`/`$include_dir`), `range` (`[a..b)`), `ndarray`, `file_error`, `time`/`time_ns`, `byte_str`, `char_count`, `find_byte`, `without_last_char`, `abs_path`, `regex_error`, `json_value`.
- **Prefix all 72 leaked Win32/OS externs** in `lib/core/windows.jo` (58) and `lib/std/{date,fork_join,repl,thread}.jo` (14) with `_`/`__`.
- **Prefix all 603 leaked GPU/OS backend bindings** in `lib/game/{vk,gl,softgl,vkgl,metal,wayland,wlclient,cocoa,dmabuf,dl}.jo` (506) and `lib/game/{window,audio,gamepad}.jo` (97) with `_`/`__`.

---

## 4. Inventory of Prelude Constants, Types, and `lib/game/`

### 4.1 Constants & Variables (33 non-game)

| Group | Count | Names | Disposition |
|---|---:|---|---|
| Math constants (`lib/core/math.jo`) | 3 | `PI`, `TAU`, `E` | **KEEP** |
| Sloppy int bounds (`lib/core/math.jo`) | 2 | `MAX_INT`, `MIN_INT` | **REMOVE** (use `int64.max` / `int64.min`; `int` is unbounded) |
| Console streams (`lib/std/console.jo`) | 3 | `console`, `stdout`, `stderr` | **KEEP** (decided; add `stdin` per Q6) |
| Time units (`universe` + `lib/prelude/time.dewy`) | 18 | `s`, `second`, `seconds`, `ms`, `millisecond`, `milliseconds`, `us`, `microsecond`, `microseconds`, `ns`, `nanosecond`, `nanoseconds`, `minute`, `hour`, `day`, `week`, `month`, `year` | **KEEP** (decided; note: bare `s` out of scope evaluates to `1s` instead of `unknown name`—worth a diagnostic note if a unit appears where a non-quantity was expected) |
| Build/target constants (`universe`) | 7 | `TARGET`, `ARCH`, `DEBUG`, `BOOTSTRAP`, `WATCH`, `PROGRAM_NAME`, `PROGRAM_ICON` | **REMOVE** `TARGET`/`ARCH`/`DEBUG`/`WATCH` (superseded by `$target`, `$build.mode`) and `BOOTSTRAP` (compiler-internal); move `PROGRAM_NAME`/`PROGRAM_ICON` to `$build` or `import os` |

### 4.2 Types (149 non-game: 48 `universe` + 101 `lib/`)

- **KEEP in prelude (core primitives, dimensions, exceptions, core containers, time, paths, concurrency):**
  - Core primitives (16): `int`, `int8`, `int16`, `int32`, `int64`, `uint8`, `uint16`, `uint32`, `uint64`, `float32`, `float64`, `bool`, `string`, `void`, `never`, `addr`, plus `char` (`lib/prelude/text.dewy`).
  - Built-in & standard exceptions/errors (38): `exception`, `error`, `Canceled`, `Timeout`, `OutOfMemory`, `FileNotFound`, `FileAccessDenied`, `IsDirectory`, `FileExists`, `FileError`, `PathEscape`, `TextError`, `InvalidUtf8`, `Missing`, `NotAnInteger`, `TooManyDigits`, `RegexError`, `ShapeMismatch`, `ValidationError`, `ParseError`, `InvalidFields`, `InvalidDate`, `UnknownZone`, `MissingContext`, `Gap`, `Ambiguous`, `OffGrid`, `OutOfRange`, `OutsideCoverage`, `Singular`, `Overflow`, `InputFailure`, `EndOfInput`, `NoEntropy`, `DuplicateLock`, `ZonePackStale`, `AmbiguousToday`, `UnknownToday`, plus concurrency outcomes `Busy`, `Closed`, `CtrlC`, `Empty`, `Full`, `Tick`, `Unsent`. (`JsonError`, `SpawnError`, `WindowError` move with `json`, `process`, `game`.)
  - Base physical dimensions (8): `Time`, `Length`, `Mass`, `Current`, `Temperature`, `Amount`, `Luminosity`, `Angle`.
  - Core library types: `Path`, `SafePath`, `File`, `Console`, `Stream`, `Set`, `Heap`, `Pool`, `Handle`, `Regex`, `Match`, `Range`, `Channel`, `Mutex`, `Task`, `TaskGroup`, `BackgroundTasks`, `Date`, `Duration`, `Instant`, `LocalDateTime`, `TimeOfDay`, `ZonedDateTime`, `Zone`, `Offset`, `Period`, `UtcLabel`, `Gregorian`, `ClockReading`, `MonoPoint`.
- **MOVE with their modules:** `Story`/`StoryKind`/`StorySave`/`StoryStep` (`story`), `Child`/`Output`/`SpawnError` (`process`), `Json`/`JsonError` (`json`), `Rng` (`random`), `Arena` (`mem`), `Atomic`/`CachePadded`/`Mpmc`/`Spsc`/`SpscSender`/`SpscReceiver`/`Reserved`/`MemoryOrder` (`sync`), `Service`/`Merged`/`Ticker` (`tasks`), `vec2`/`vec3`/`vec4`/`mat4`/`ivec2`/`ivec3`/`ivec4`/`WindowError` (game/GPU prelude).
- **REMOVE / hide internal & Sloppy alias types:** `i8`/`i16`/`i32`/`i64`/`u8`/`u16`/`u32`/`u64`/`byte`/`f32`/`f64`/`str` (already rejected in Dewy type positions—hide from value lookup too), `Array` (`nd.jo`, causes misleading `did you mean 'Array'?`), `Map` (`map.jo`, Dewy writes `dict<K V>`), `NDArray` (internal backing for `array<T length=[...]>`, prefix `_`), `IntRange` (internal), `Duration_width_64`/`Duration_width_128`/`Instant_width_64`/`Instant_width_128` (internal width specializations; see D31 Q5).

### 4.3 Game Prelude (`lib/game/*.jo`, 1,184 unique public names)

- **603 leaked backend & OS externs** (`vk.jo` 204, `gl.jo` 152, `metal.jo` 36, `wayland.jo` 36, `vkgl.jo` 31, `softgl.jo` 30, `wlclient.jo` 26, `cocoa.jo` 12, `dl.jo` 10, `dmabuf.jo` 4, plus 97 Win32/X11/AudioQueue/XInput externs in `window.jo`/`audio.jo`/`gamepad.jo`): **REMOVE** (prefix `_`/`__`).
- **579 user-facing game names** across 26 files (`draw2d`, `draw3d`, `vmath`, `window`, `audio`, `controls`, `gamepad`, `gameutil`, `camera3d`, `gltf`, `sprites`, `tilemap`, `paths`, `ui`, `screen`, `stats`, `curves`, `font`, `vorbis`, `chart`, `image`, `jpeg`, `gpu`, `gpuarray`, `gpubuffer`, `sound`):
  - Make object methods (`cam.forward`, `cam.right`, `tween.progress`, `particles.emit`, `voice.stop`, `tilemap.tile_at`, `grid.is_open`, `chart.line`, `img.resized`, `buf.dispatch`, etc.) **member-only**;
  - Move standalone non-game-loop libraries (`chart`, `image`/`jpeg`, `gpu`/`gpuarray`/`gpubuffer`) to explicit modules (`import chart`, `import image`, `import gpu`);
  - Gate the remaining game drawing/input/audio/UI prelude on game programs (`update`/`draw`/`window` or `import game`; see Q8).

---

## 5. Complete Table of Every Non-Game Prelude Function (410 Functions)

Class counts across all **410** non-game prelude functions: **KEEP: 82**, **MEMBER: 188**, **MODULE: 70**, **REMOVE: 48**, **UNCLEAR: 22**. *(Plus 72 leaked Win32/OS externs in `lib/std/` and `lib/core/windows.jo`, all **REMOVE**.)*

| Function | Class | Source | Proposal |
|---|---|---|---|
| `abs` | KEEP | lib/core/math.jo, lib/math_int.jo | math: absolute value (`abs(x)`) |
| `abs_path` | REMOVE | lib/std/path.jo | Sloppy `path.jo` remnant (`p"..."` is already absolute) |
| `acos` | KEEP | lib/core/math.jo | math: arccosine (`acos(x)`) |
| `add` | MEMBER | lib/std/pool.jo, lib/std/thread.jo | `pool.add(x)`, `atom.add(v)` (member-only) |
| `age` | UNCLEAR | lib/prelude/time.dewy | in `time.md` prelude, yet `born.age` is an intrinsic property of `Date` and `age` is a common variable name (rec: MEMBER `born.age`; see Q8) |
| `align_of` | KEEP | intrinsic(arr=false) | introspection: type byte alignment (`align_of<T>`) |
| `all` | KEEP | lib/core/array.jo, lib/std/dewy.jo, lib/std/nd.jo | array logic reduction: `all(xs .>? 0)` (decided); predicate form is `xs.all(pred)` |
| `alloc_count` | REMOVE | lib/core/rt.jo | internal runtime debug counter (prefix `_` or `import debug`) |
| `any` | KEEP | lib/core/array.jo, lib/std/dewy.jo, lib/std/nd.jo | array logic reduction: `any(xs .>? 0)` (decided); predicate form is `xs.any(pred)` |
| `append_be` | MEMBER | lib/std/bytes.jo | `b.push_be(v)` (D71 Q2) |
| `append_bytes` | MEMBER | lib/std/files.jo | `p.append_bytes(b)` (Path member-only) |
| `append_file` | MEMBER | lib/core/os.jo, lib/std/files.jo | `p.append_text(s)` (Path member per D10 Q7; drop free `append_file`) |
| `append_le` | MEMBER | lib/std/bytes.jo | `b.push_le(v)` (D71 Q2) |
| `arena` | MODULE | lib/std/arena.jo | `import mem` (`mem.Arena(bytes)`) |
| `argmax` | MEMBER | lib/std/nd.jo | `xs.argmax` (index of max element, matching `xs.min_by` / `mask.true_indices`) |
| `argmin` | MEMBER | lib/std/nd.jo | `xs.argmin` (index of min element) |
| `args` | MODULE | lib/core/os.jo | `import os` (`os.args`; entry point uses `main = (argv:array<string>) => ...`) |
| `args_help` | MODULE | lib/std/cli.jo | `import argparse` (superseded by `argparse`) |
| `argsort` | MEMBER | lib/std/nd.jo | `xs.argsort` (sorting indices, matching `xs.sorted`) |
| `as_bool` | MEMBER | lib/std/json.jo | `j.as_bool` (Json member-only) |
| `as_int` | MEMBER | lib/std/json.jo | `j.as_int` (Json member-only) |
| `as_list` | MEMBER | lib/std/json.jo | `j.as_list` (Json member-only) |
| `as_num` | MEMBER | lib/std/json.jo | `j.as_num` (Json member-only) |
| `as_str` | MEMBER | lib/std/json.jo | `j.as_str` (Json member-only) |
| `asin` | KEEP | lib/core/math.jo | math: arcsine (`asin(x)`) |
| `assert` | REMOVE | intrinsic(arr=false) | already rejected in Dewy: use `$assert` / `$runtime_assert` / `$expect` |
| `at` | MEMBER | lib/std/json.jo | `j.at(i)` (Json member-only) |
| `atan` | KEEP | lib/core/math.jo | math: arctangent (`atan(x)`) |
| `atan2` | KEEP | lib/core/math.jo | math: two-argument arctangent (`atan2(y x)`) |
| `atomic` | MODULE | lib/std/thread.jo | `import sync` (`sync.atomic(v)`; see Q7) |
| `available_cores` | MODULE | lib/std/settings.jo | `import sys` (`sys.available_cores`; merge with `cpu_count`) |
| `base64_decode` | MODULE | lib/std/base64.jo | `import base64` (`base64.decode(s)`) |
| `base64_encode` | MODULE | lib/std/base64.jo | `import base64` (`base64.encode(b)`) |
| `byte_str` | REMOVE | lib/core/str.jo | Sloppy internal helper (use `b as string | none` or byte literal) |
| `byte_swap` | MEMBER | lib/std/bytes.jo | `x.byte_swap` (D71 Q1) |
| `bytes` | REMOVE | intrinsic(arr=false) | Sloppy intrinsic (Dewy uses `s as array<uint8>`) |
| `bytes_from` | MODULE | lib/std/bytes.jo | `import ffi` (`ffi.bytes_from(ptr n)` or `ptr.as_bytes(n)`) |
| `cancel` | MEMBER | lib/std/tasks.jo | `group.cancel()` (TaskGroup member-only) |
| `cap` | MEMBER | intrinsic(arr=true) | `xs.capacity` (member-only; replace Sloppy `cap(xs)`) |
| `capitalize` | MEMBER | lib/core/str.jo | `s.capitalize` |
| `capture` | MODULE | lib/std/process.jo | `import process` (`process.capture(cmd args)`; see Q7) |
| `ceil` | KEEP | lib/core/math.jo | math: ceiling (`ceil(x)`) |
| `channel` | KEEP | lib/prelude/channels.dewy | core structured concurrency constructor (`channel<T>(cap)`) |
| `char_count` | REMOVE | lib/core/str.jo | Sloppy helper (Dewy uses `s.length`) |
| `chars` | MEMBER | lib/core/str.jo | `s.chars` |
| `chmod` | MEMBER | lib/core/os.jo, lib/std/files.jo | `p.chmod(mode)` (Path member-only) |
| `choose` | MODULE | lib/std/story.jo | `import story` (`st.choose(i)` — member on `story.Story`) |
| `chr` | UNCLEAR | lib/core/str.jo | Unicode code point to `char`: `char(code)` constructor vs `code.as_char` vs global `chr` (rec: `char(code)`; see Q8) |
| `clamp` | KEEP | lib/core/math.jo, lib/math_int.jo | math: clamp numeric value (`clamp(x lo hi)`) |
| `clear` | MEMBER | lib/core/map.jo, lib/std/dewy_sets.jo, lib/std/heap.jo, lib/std/pool.jo, intrinsic(arr=true) | `xs.clear()`, `d.clear()`, `s.clear()`, `h.clear()`, `p.clear()` |
| `close` | MEMBER | lib/core/os.jo | `f.close()` (File member-only) |
| `col` | MEMBER | lib/std/nd.jo | `m.col(j)` (extract matrix column; member-only) |
| `cols` | MEMBER | lib/std/nd.jo | `m.cols` (2-D matrix column count; member-only) |
| `compare_swap` | MEMBER | lib/std/thread.jo | `atom.compare_swap(exp v)` (Atomic member-only) |
| `compute` | MODULE | intrinsic(arr=false) | `import gpu` (`gpu.compute(f)`, or game prelude only) |
| `confine` | MEMBER | lib/std/files.jo | `root.confine(p)` (Path member-only) |
| `contains` | MEMBER | lib/core/array.jo, lib/core/map.jo, lib/core/str.jo, lib/std/dewy_ranges.jo, lib/std/dewy_sets.jo, lib/std/files.jo, lib/std/pool.jo, lib/std/regex.jo | `xs.contains(x)`, `s.contains(sub)`, `root.contains(p)`, `re.contains(s)` (or `in?`) |
| `convert` | MODULE | lib/prelude/time.dewy | `import time` (`time.convert<T>(x)`, or `Duration<width=64>(x)` per D31 Q5) |
| `copy_file` | MEMBER | lib/core/os.jo | `p.copy_to(q)` (drop Sloppy `copy_file`) |
| `copy_to` | MEMBER | lib/std/files.jo | `p.copy_to(q)` (Path member-only) |
| `correlation` | MODULE | lib/std/nd.jo | `import stats` (`stats.correlation(a b)`; see Q4) |
| `cos` | KEEP | lib/core/math.jo | math: cosine (`cos(x)`) |
| `count` | MEMBER | lib/core/array.jo, lib/core/str.jo, lib/std/dewy.jo, lib/std/nd.jo | `xs.count(v)`, `xs.count(pred)`, `s.count(sub)`, `m.count(v)` |
| `covariance` | MODULE | lib/std/nd.jo | `import stats` (`stats.covariance(a b)`; see Q4) |
| `cpu_count` | MODULE | lib/std/thread.jo | `import sys` (`sys.cpu_count`; merge with `available_cores`) |
| `csv_rows` | MODULE | lib/std/csv.jo | `import csv` (`csv.rows(src)`; already proposed D69) |
| `cumsum` | MEMBER | lib/std/nd.jo | `xs.cumsum` (cumulative sums of one array) |
| `cwd` | KEEP | lib/core/os.jo, lib/std/files.jo | working directory `Path` (decided) |
| `data` | MEMBER | intrinsic(arr=true) | `xs.ptr` (existing Dewy member; drop bare `data(xs)`) |
| `date` | KEEP | lib/prelude/time.dewy, lib/std/date.jo | literal/type constructor: `date"2026-12-07"` (`time.md`) |
| `date_text` | REMOVE | lib/std/date.jo *(call-hidden)* | already hidden in Dewy: `Date`/`Instant` format as ISO 8601 |
| `degrees` | KEEP | lib/core/math.jo | math: radians to degrees (`degrees(x)`) |
| `delete_data` | MODULE | lib/std/save.jo | `import save` (`save.delete(name)`) |
| `delete_dir` | REMOVE | lib/core/os.jo *(call-hidden)* | already hidden in Dewy: use `p.rmdir` |
| `delete_file` | REMOVE | lib/core/os.jo *(call-hidden)* | already hidden in Dewy: use `p.unlink` |
| `det` | UNCLEAR | lib/std/nd.jo | matrix determinant: MATLAB global vs `m.det` vs `import linalg` (`linalg.det`) (rec: `import linalg`; see Q4) |
| `diag` | MEMBER | lib/std/nd.jo | `m.diag` (matrix diagonal; member-only) |
| `diff` | MEMBER | lib/std/nd.jo | `xs.diff` (adjacent differences of one array) |
| `dir_name` | REMOVE | lib/std/path.jo *(call-hidden)* | already hidden in Dewy: use `p.parent` |
| `divmod` | KEEP | lib/prelude/integers.dewy | math: floored quotient and remainder (`divmod(a b)`) |
| `doc` | KEEP | lib/prelude/doc.dewy | language docstring call (`doc"""..."""`) |
| `dot` | KEEP | lib/std/nd.jo | vector math: symmetric dot product (`dot(a b)`) |
| `download_file` | MODULE | lib/core/os.jo | `import web` (`web.download_file(path name)`) |
| `each` | MEMBER | lib/core/array.jo | `xs.each(f)` |
| `embed` | REMOVE | intrinsic(arr=false) | superseded by `$include_bytes` directive |
| `embed_dir` | REMOVE | intrinsic(arr=false) | replace with `$include_dir` directive |
| `ends_with` | MEMBER | lib/core/str.jo | `s.ends_with(suffix)` |
| `enumerate` | REMOVE | lib/core/array.jo *(call-hidden)* | already hidden in Dewy: use `loop i in 0.. and x in xs` |
| `env` | KEEP | lib/core/os.jo | environment variable lookup `env("HOME")` (decided) |
| `eprint` | REMOVE | lib/core/os.jo *(call-hidden)* | rejected by David: use `console.error` or `print(x file=stderr)` |
| `error` | KEEP | compiler(one-off error ctor) | one-off error constructor: `error"..."` (decided D57) |
| `exe_path` | MODULE | lib/core/os.jo | `import os` (`os.exe_path`) |
| `exec` | MODULE | lib/core/os.jo | `import process` (`process.exec(cmd args)`; see Q7) |
| `exists` | MEMBER | lib/std/files.jo | `p.exists` (Path member-only) |
| `exit` | KEEP | lib/prelude/process.dewy, lib/core/os.jo | exit process with status code `exit(code)` (decided) |
| `exp` | KEEP | lib/core/math.jo | math: exponential (`exp(x)`) |
| `extend` | MEMBER | intrinsic(arr=true) | `xs.extend(ys)` |
| `extension` | REMOVE | lib/std/path.jo *(call-hidden)* | already hidden in Dewy: use `p.suffix` |
| `eye` | KEEP | lib/prelude/nd.dewy, lib/std/nd.jo | array constructor: identity matrix `eye(n)` |
| `f32_bits` | REMOVE | lib/core/math.jo | Sloppy helper (Dewy uses `x transmute uint32`) |
| `f32_from_bits` | REMOVE | lib/core/math.jo | Sloppy helper (Dewy uses `b transmute float32`) |
| `f64_bits` | REMOVE | lib/core/math.jo | Sloppy helper (Dewy uses `x transmute uint64`) |
| `f64_from_bits` | REMOVE | lib/core/math.jo | Sloppy helper (Dewy uses `b transmute float64`) |
| `fields` | KEEP | compiler(reflect_ops) | introspection: compile-time record fields (`fields(T)`) |
| `file_error` | REMOVE | lib/core/os.jo | Sloppy global-errno helper (Dewy returns typed file errors as values) |
| `file_exists` | MEMBER | lib/core/os.jo | `p.exists` (drop duplicate free string `file_exists`) |
| `file_name` | REMOVE | lib/std/path.jo *(call-hidden)* | already hidden in Dewy: use `p.name` |
| `file_size` | MEMBER | lib/core/os.jo | `p.size` (drop Sloppy `file_size`) |
| `file_time` | MEMBER | lib/core/os.jo | `p.modified` (drop Sloppy `file_time`) |
| `fill` | KEEP | intrinsic(arr=false) | array constructor: `fill(v h w)` (decided D60) |
| `filter` | MEMBER | lib/core/array.jo | `xs.filter(f)` |
| `find` | MEMBER | lib/core/array.jo, lib/core/str.jo, lib/std/dewy.jo, lib/std/regex.jo | `xs.find(f)`, `s.find(sub)`, `s.find(re)` |
| `find_all` | MEMBER | lib/std/regex.jo | `s.find_all(re)` (Regex/string member-only) |
| `find_byte` | REMOVE | lib/core/str.jo | Sloppy internal helper (use `(s as array<uint8>).index_of(b)`) |
| `find_index` | MEMBER | lib/core/array.jo | `xs.find_index(f)` |
| `first` | MEMBER | lib/prelude/arrays.dewy, lib/core/array.jo | `xs.first`, `xs.first(n)`, `stream.first` |
| `first_ok` | KEEP | lib/prelude/first_ok.dewy | core structured concurrency combinator (`first_ok(a b)`) |
| `flatten` | MEMBER | lib/core/array.jo, lib/std/nd.jo | `m.flatten`, `xss.flatten` |
| `floor` | KEEP | lib/core/math.jo | math: floor (`floor(x)`) |
| `flush_output` | MODULE | lib/core/os.jo | `stdout.flush()` / `console.flush()` |
| `fmt` | KEEP | lib/prelude/formats.dewy | compile-time checked formatter combinator (`fmt'.2f'(x)`) |
| `fract` | KEEP | lib/core/math.jo | math: fractional part (`fract(x)`) |
| `from_csv` | MODULE | lib/std/csv.jo | `import csv` (`csv.read<T>(src)`; already proposed D69) |
| `from_json` | UNCLEAR | lib/std/text.jo | prelude serializer vs `import json` matching `import csv` (D69) (rec: `import json`; see Q5) |
| `from_text` | MODULE | lib/std/text.jo | `import text` (`text.decode<T>(s)`) |
| `gcd` | KEEP | lib/prelude/integers.dewy | math: greatest common divisor (`gcd(a b)`) |
| `get` | MEMBER | lib/core/array.jo, lib/core/map.jo, lib/std/graphemes.jo, lib/std/json.jo, lib/std/pool.jo, lib/std/thread.jo | `xs.get(i)`, `d.get(k)`, `s.get(i)`, `p.get(h)`, `j.get(k)`, `a.get` |
| `get_be` | MEMBER | lib/std/bytes.jo | `b.read_be<T>(i)` (D71 Q2) |
| `get_be_signed` | MEMBER | lib/std/bytes.jo | `b.read_be<intN>(i)` (D71 Q2) |
| `get_le` | MEMBER | lib/std/bytes.jo | `b.read_le<T>(i)` (D71 Q2) |
| `get_le_signed` | MEMBER | lib/std/bytes.jo | `b.read_le<intN>(i)` (D71 Q2) |
| `glob` | MEMBER | lib/core/os.jo, lib/std/files.jo | `p.glob"*.dewy"` (Path member-only) |
| `grapheme_boundaries` | MEMBER | lib/std/graphemes.jo | `s.grapheme_boundaries` (or internal) |
| `graphemes` | MEMBER | lib/std/graphemes.jo | `s.chars` (graphemes are already the default `chars`) |
| `group_by` | MEMBER | lib/core/array.jo | `xs.group_by(key)` |
| `has` | MEMBER | lib/core/map.jo, lib/std/dewy_sets.jo, lib/std/pool.jo | `d.has(k)`, `s.has(v)` (`in?` replaces `pool.has(h)` per D54) |
| `hash` | MEMBER | lib/core/map.jo, lib/core/str.jo, lib/std/dewy_sets.jo, lib/math_int.jo | `x.hash` (intrinsic property of hashable values) |
| `histogram` | MODULE | lib/std/nd.jo | `import stats` (`stats.histogram(xs bins)`; resolves collision with `chart.jo`; see Q4) |
| `hypot` | KEEP | lib/core/math.jo | math: rescaled Euclidean hypotenuse (`hypot(x y)`) |
| `in_zone` | MEMBER | lib/prelude/time.dewy | `t.in_zone(z)`, `l.in_zone(z)` (Instant/LocalDateTime member-only) |
| `index_of` | MEMBER | lib/core/array.jo, lib/std/pool.jo | `xs.index_of(x)`, `pool.index_of(h)` |
| `input` | UNCLEAR | lib/core/os.jo, lib/std/task_input.jo | Python-like `$shadowable` alias of `console.input` vs `console.input` only (frees `input` local) (rec: `console.input`; see Q6) |
| `input_float` | MODULE | lib/core/os.jo, lib/std/task_input.jo | `console.input_float(prompt)` (see Q6) |
| `input_int` | MODULE | lib/core/os.jo, lib/std/task_input.jo | `console.input_int(prompt)` (see Q6) |
| `insert` | MEMBER | intrinsic(arr=true) | `xs.insert(x i)` |
| `insert_if_absent` | MEMBER | lib/core/map.jo | `d.insert_if_absent(k v)` |
| `instant` | KEEP | lib/prelude/time.dewy | literal/type constructor: `instant"..."` (`time.md`) |
| `inverse` | UNCLEAR | lib/std/nd.jo | matrix inverse: MATLAB global vs `m.inverse` vs `import linalg` (`linalg.inverse`) (rec: `import linalg`; see Q4) |
| `inverse_lerp` | KEEP | lib/core/math.jo | math: inverse linear interpolation (`inverse_lerp(a b x)`) |
| `is_absolute` | MEMBER | lib/std/files.jo | `p.is_absolute` (Path member-only) |
| `is_alnum` | MEMBER | lib/core/str.jo, lib/std/dewy.jo | `s.is_alnum`, `c.is_alnum` |
| `is_alpha` | MEMBER | lib/core/str.jo, lib/std/dewy.jo | `s.is_alpha`, `c.is_alpha` |
| `is_digit` | MEMBER | lib/core/str.jo, lib/std/dewy.jo | `s.is_digit`, `c.is_digit` |
| `is_dir` | MEMBER | lib/core/os.jo, lib/std/files.jo | `p.is_dir` (Path member-only) |
| `is_directory` | MEMBER | lib/std/files.jo | `p.is_dir` (drop duplicate free string `is_directory`) |
| `is_empty` | MEMBER | lib/core/array.jo, lib/core/map.jo, lib/std/dewy.jo, lib/std/dewy_sets.jo | `xs.is_empty`, `d.is_empty`, `s.is_empty`, `text.is_empty`, `m.is_empty` |
| `is_file` | MEMBER | lib/std/files.jo | `p.is_file` (Path member-only; drop free string overload) |
| `is_finite` | MEMBER | lib/core/math.jo | `x.is_finite` (existing idiom in D10) |
| `is_inf` | MEMBER | lib/core/math.jo | `x.is_inf` |
| `is_lower` | MEMBER | lib/core/str.jo | `s.is_lower`, `c.is_lower` |
| `is_nan` | MEMBER | lib/core/math.jo | `x.is_nan` |
| `is_null` | MEMBER | lib/std/json.jo | `j.is_null` (Json member-only) |
| `is_space` | MEMBER | lib/core/str.jo, lib/std/dewy.jo | `s.is_space`, `c.is_space` |
| `is_symlink` | MEMBER | lib/core/os.jo | `p.is_symlink` (Path member-only) |
| `is_terminal` | MODULE | lib/core/os.jo | `stdout.is_terminal` / `console.is_terminal` |
| `is_upper` | MEMBER | lib/core/str.jo | `s.is_upper`, `c.is_upper` |
| `join` | MEMBER | lib/core/str.jo | `parts.join(sep)` (drop reversed `join(sep parts)` overload) |
| `join_path` | REMOVE | lib/std/path.jo *(call-hidden)* | already hidden in Dewy: use `p"{a}/{b}"` |
| `json_value` | REMOVE | lib/std/json.jo | Sloppy `json.jo` helper (belongs in `import json` or `Json(x)`) |
| `jump` | MODULE | lib/std/story.jo | `import story` (`st.jump(label)` — member on `story.Story`) |
| `keys` | MEMBER | lib/core/map.jo, lib/std/json.jo | `d.keys`, `j.keys` |
| `last` | MEMBER | lib/prelude/arrays.dewy, lib/core/array.jo | `xs.last`, `xs.last(n)` |
| `leading_zeros` | MEMBER | lib/std/bytes.jo | `x.leading_zeros` (D71 Q1) |
| `len` | MEMBER | lib/core/map.jo, lib/std/dewy_sets.jo, lib/std/heap.jo, lib/std/nd.jo, lib/std/pool.jo, intrinsic(arr=true) | `.length` (decided; remove `len` from bare identifier lookup too) |
| `lerp` | KEEP | lib/core/math.jo | math: linear interpolation (`lerp(a b t)`) |
| `lines` | MEMBER | lib/core/str.jo | `s.lines` |
| `linspace` | KEEP | lib/std/nd.jo | array constructor: evenly spaced floats `linspace(a b n)` |
| `list` | MEMBER | lib/std/files.jo | `p.list` (Path member-only) |
| `list_dir` | REMOVE | lib/core/os.jo *(call-hidden)* | already hidden in Dewy: use `p.list` |
| `list_directory` | MEMBER | lib/std/files.jo | `p.list` (drop duplicate free string `list_directory`) |
| `load` | MEMBER | lib/std/story.jo, lib/std/thread.jo | `atom.load` (Atomic member-only; `Story.load` moves to `import story`) |
| `load_data` | MODULE | lib/std/save.jo | `import save` (`save.read(name)`) |
| `load_value` | MODULE | lib/std/text.jo | `import save` (`save.read_value<T>(name default)`) |
| `local` | KEEP | lib/prelude/time.dewy | literal/type constructor: `local"..."` (`time.md`) |
| `log` | KEEP | lib/core/math.jo | math: natural logarithm (`log(x)`) |
| `log10` | KEEP | lib/core/math.jo | math: base-10 logarithm (`log10(x)`) |
| `log2` | KEEP | lib/core/math.jo | math: base-2 logarithm (`log2(x)`) |
| `lower` | MEMBER | lib/core/str.jo | `s.lower` |
| `make_directory` | MEMBER | lib/std/files.jo | `p.mkdir` / `p.make_dir` (drop duplicate free string `make_directory`) |
| `make_dirs` | MEMBER | lib/core/os.jo, lib/std/files.jo | `p.make_dirs` (Path member-only) |
| `make_executable` | MEMBER | lib/core/os.jo | `p.chmod(0o755)` (drop Sloppy `make_executable`) |
| `map` | MEMBER | lib/core/array.jo | `xs.map(f)` |
| `matches` | MEMBER | lib/std/regex.jo | `s.matches(re)` (Regex/string member-only) |
| `max` | KEEP | lib/core/array.jo, lib/core/math.jo, lib/std/nd.jo, lib/math_int.jo | math: maximum of scalars or array (`max(a b)`, `max(xs)`) |
| `max_by` | MEMBER | lib/prelude/arrays.dewy, lib/core/array.jo | `xs.max_by(key)` |
| `mean` | KEEP | lib/std/nd.jo | math reduction: arithmetic mean (`mean(xs)`; decided) |
| `median` | MODULE | lib/std/nd.jo | `import stats` (`stats.median(xs)`; see Q4) |
| `mem_copy` | MODULE | intrinsic(arr=false) | `import mem` (`mem.copy(dst src n)`) |
| `mem_set` | MODULE | intrinsic(arr=false) | `import mem` (`mem.set(dst val n)`) |
| `members` | KEEP | compiler(reflect_ops) | introspection: compile-time union members (`members(U)`) |
| `merged` | MODULE | lib/prelude/inbox.dewy | `import tasks` (`tasks.merged(...)`; see Q7) |
| `min` | KEEP | lib/core/array.jo, lib/core/math.jo, lib/std/nd.jo, lib/math_int.jo | math: minimum of scalars or array (`min(a b)`, `min(xs)`) |
| `min_by` | MEMBER | lib/prelude/arrays.dewy, lib/core/array.jo | `xs.min_by(key)` |
| `mix` | REMOVE | lib/core/math.jo | unjustified GLSL alias of `lerp` (collides with `audio.mix`) |
| `mkdir` | MEMBER | lib/core/os.jo, lib/std/files.jo | `p.mkdir` (Path member-only) |
| `mod` | KEEP | lib/prelude/numbers.dewy, lib/core/math.jo | math: explicit remainder (`mod(a b kind='euclid')`; decided) |
| `modified` | MEMBER | lib/prelude/files.dewy | `p.modified` (Path member-only) |
| `monotonic` | KEEP | lib/prelude/monotonic.dewy | monotonic clock reading (`time.md`) |
| `month_name` | MEMBER | lib/std/date.jo | `d.month_name` (Date member per D29; drop Sloppy `date.jo` free fn) |
| `mpmc` | MODULE | lib/prelude/mpmc.dewy | `import sync` (`sync.mpmc<T>(cap)`; see Q7) |
| `mutex` | KEEP | lib/prelude/locks.dewy | core structured concurrency constructor (`mutex(val)`) |
| `name` | MEMBER | lib/std/files.jo | `p.name` (Path member-only) |
| `named` | REMOVE | lib/prelude/named.dewy | compiler-internal backing for `$named[...]` (rename `__named`) |
| `ndarray` | REMOVE | lib/std/nd.jo | internal `nd.jo` constructor (users write literals, `zeros`, `reshape`, `stack`) |
| `ndim` | MEMBER | lib/std/nd.jo | `m.ndim` (or `m.rank`; array dimension count; see Q2) |
| `next` | MODULE | lib/std/story.jo | `import story` (`st.next` — member on `story.Story`) |
| `next_float` | MEMBER | lib/core/math.jo | `r.next_float` (Rng member-only) |
| `next_int` | MEMBER | lib/prelude/random.dewy, lib/core/math.jo | `r.next_int(lo hi)` (Rng member-only) |
| `next_item` | MEMBER | lib/core/math.jo | `r.next_item(xs)` (Rng member-only) |
| `next_normal` | MEMBER | lib/core/math.jo | `r.next_normal` (Rng member-only) |
| `next_u64` | MEMBER | lib/core/math.jo | `r.next_u64` (Rng member-only) |
| `norm` | MEMBER | lib/std/nd.jo | `v.norm`, `m.norm` (decided in `decisions.md`) |
| `now` | KEEP | lib/prelude/now.dewy, lib/std/date.jo | wall clock reading (`now.nominal`; `time.md`) |
| `ones` | KEEP | lib/prelude/nd.dewy, lib/std/nd.jo | array constructor: `ones(h w)` (decided D60) |
| `open_file` | MEMBER | lib/core/os.jo, lib/std/task_input.jo | `p.open` (Path member-only; replace free `open_file(str)`) |
| `outer` | UNCLEAR | lib/std/nd.jo | outer product: MATLAB/NumPy math vs `import linalg` (`linalg.outer`) (rec: `import linalg`; see Q4) |
| `p` | KEEP | lib/std/files.jo | path literal/constructor (`p"..."`, `p(text)`; decided) |
| `pad_center` | MEMBER | lib/core/str.jo | `s.pad_center(w)` |
| `pad_end` | MEMBER | lib/core/str.jo | `s.pad_end(w)` |
| `pad_start` | MEMBER | lib/core/str.jo | `s.pad_start(w)` |
| `page_url` | MODULE | lib/core/os.jo | `import web` (`web.page_url`) |
| `panic` | KEEP | intrinsic(arr=false) | unrecoverable abort `panic(msg)` (tracked by `panics` effect) |
| `parallel_map` | MODULE | lib/std/thread.jo | `import parallel` (`parallel.map`, or `parallel loop` syntax) |
| `parallel_range` | MODULE | lib/std/thread.jo | `import parallel` (`parallel.range`, or `parallel loop` syntax) |
| `parallel_update` | MODULE | lib/std/thread.jo | `import parallel` (`parallel.update`, or `parallel loop` syntax) |
| `parent` | MEMBER | lib/std/files.jo | `p.parent` (Path member-only) |
| `parse_args` | MODULE | lib/std/cli.jo | `import argparse` (`argparse.parse`; already exists) |
| `parse_date` | REMOVE | lib/std/date.jo *(call-hidden)* | already hidden in Dewy: use `date(s)` / `instant(s)` / `zoned(s)` |
| `parse_json` | UNCLEAR | lib/std/json.jo | dynamic `Json` parser: prelude vs `import json` (`json.parse`) (rec: `import json`; see Q5) |
| `parts` | MEMBER | lib/std/files.jo | `p.parts` (Path member-only) |
| `peek` | MEMBER | lib/std/heap.jo | `heap.peek` |
| `peek_priority` | MEMBER | lib/std/heap.jo | `heap.peek_priority` |
| `percentile` | MODULE | lib/std/nd.jo | `import stats` (`stats.percentile(xs p)`; see Q4) |
| `pipeline` | MODULE | lib/prelude/protocols.dewy | `import tasks` (`tasks.pipeline(...)`; see Q7) |
| `pop` | MEMBER | lib/std/dewy.jo, lib/std/dewy_sets.jo, lib/std/heap.jo, intrinsic(arr=true) | `xs.pop`, `d.pop(k)`, `s.pop`, `h.pop` |
| `popcount` | MEMBER | lib/std/bytes.jo | `x.popcount` (D71 Q1) |
| `pow` | KEEP | lib/core/math.jo, lib/math_int.jo | math: exponentiation (`pow(x y)`) |
| `print` | KEEP | intrinsic(arr=false) | `$shadowable const` alias of `console.print` (decided) |
| `printl` | KEEP | compiler(rewrites to print) | `$shadowable const` alias of `console.printl` (decided) |
| `product` | KEEP | lib/std/nd.jo | math reduction: element product (`product(xs)`; decided D57) |
| `push` | MEMBER | lib/std/dewy_sets.jo, lib/std/heap.jo, intrinsic(arr=true) | `xs.push(x)`, `s.push(x)`, `h.push(x prio)` |
| `put_be` | MEMBER | lib/std/bytes.jo | `b.write_be(i v)` (D71 Q2) |
| `put_le` | MEMBER | lib/std/bytes.jo | `b.write_le(i v)` (D71 Q2) |
| `quantile` | MODULE | lib/std/nd.jo | `import stats` (`stats.quantile(xs q)`; see Q4) |
| `quantize` | MEMBER | lib/prelude/time.dewy | `d.quantize(...)`, `t.quantize(...)` (Duration/Instant member-only) |
| `race` | KEEP | lib/prelude/first_ok.dewy | core structured concurrency combinator (`race(a b)`) |
| `radians` | KEEP | lib/core/math.jo | math: degrees to radians (`radians(x)`) |
| `rand` | UNCLEAR | lib/prelude/nd.dewy, lib/std/nd.jo | D60 array constructor vs `import random` (rec: `import random`; see Q5) |
| `randn` | UNCLEAR | lib/prelude/nd.dewy, lib/std/nd.jo | D60 normal array constructor vs `import random` (rec: `import random`; see Q5) |
| `random` | UNCLEAR | lib/core/math.jo | D10 Q5 prelude random vs `import random` (rec: `import random`; see Q5) |
| `random_bytes` | UNCLEAR | lib/prelude/random.dewy | D10 Q5 `fast_random_bytes` vs `import random` (rec: `import random`; see Q5) |
| `random_int` | UNCLEAR | lib/prelude/random.dewy, lib/core/math.jo | prelude vs `import random` (`random.int`) (rec: `import random`; see Q5) |
| `random_item` | UNCLEAR | lib/core/math.jo | global RNG pick vs `import random` (`random.item(xs)`) (rec: `import random`; see Q5) |
| `random_normal` | UNCLEAR | lib/core/math.jo | duplicates `randn()`; `import random` or remove (rec: `import random`; see Q5) |
| `range` | REMOVE | lib/core/array.jo | Sloppy `array.jo` helper (Dewy has `[a..b)` range syntax) |
| `rational` | KEEP | lib/prelude/fractions.dewy | type constructor: `rational(n d)` |
| `read_args` | MODULE | lib/std/cli.jo | `import argparse` (`argparse.try`; already exists) |
| `read_at` | MEMBER | lib/std/files.jo | `p.read_at(off n)` (Path member-only) |
| `read_bytes` | MEMBER | lib/core/os.jo, lib/std/files.jo | `p.read_bytes`, `f.read_bytes(n)` (member-only; drop free string overload) |
| `read_file` | REMOVE | lib/core/os.jo *(call-hidden)* | already hidden in Dewy: use `p.read_text` |
| `read_line` | MODULE | lib/core/os.jo, lib/std/task_input.jo | `stdin.read_line` / `console.read_line` (plus `f.read_line` member on `File`; see Q6) |
| `read_stdin` | MODULE | lib/core/os.jo, lib/std/task_input.jo | `stdin.read_text` / `console.read_all` (see Q6) |
| `read_text` | MEMBER | lib/std/files.jo | `p.read_text` (Path member-only; drop free string overload) |
| `reduce` | MEMBER | lib/core/array.jo | `xs.reduce(init f)` |
| `regex` | KEEP | lib/std/regex.jo | literal/type constructor: `regex"..."` (compile-time checked; decided) |
| `regex_error` | REMOVE | lib/std/regex.jo | redundant: `regex(p)` already returns `Regex | RegexError` |
| `relative_to` | MEMBER | lib/std/files.jo | `p.relative_to(base)` (Path member-only) |
| `remap` | KEEP | lib/core/math.jo | math: range remap (`remap(x a b c d)`) |
| `remove` | MEMBER | lib/core/map.jo, lib/std/dewy_sets.jo, lib/std/pool.jo, intrinsic(arr=true) | `xs.remove(i)`, `d.remove(k)`, `s.remove(v)`, `p.remove(h)` |
| `remove_directory` | MEMBER | lib/std/files.jo | `p.rmdir` / `p.remove_dir` (drop duplicate free string `remove_directory`) |
| `remove_file` | MEMBER | lib/std/files.jo | `p.unlink` / `p.remove` (drop duplicate free string `remove_file`) |
| `remove_prefix` | MEMBER | lib/std/dewy.jo | `s.remove_prefix(p)` |
| `remove_suffix` | MEMBER | lib/std/dewy.jo | `s.remove_suffix(p)` |
| `rename` | MEMBER | lib/std/files.jo | `p.rename(q)` (Path member-only) |
| `rename_file` | MEMBER | lib/core/os.jo | `p.rename(q)` (drop Sloppy `rename_file`) |
| `repeat` | MEMBER | lib/core/str.jo | `s.repeat(n)` |
| `replace` | MEMBER | lib/core/str.jo, lib/std/files.jo, lib/std/regex.jo | `s.replace(old new)`, `s.replace(re with)`, `p.replace(dst)` |
| `reserve` | MEMBER | lib/core/map.jo, lib/std/dewy_sets.jo, intrinsic(arr=true) | `xs.reserve(n)`, `d.reserve(n)`, `s.reserve(n)` |
| `reset` | MEMBER | lib/std/arena.jo | `a.reset()` (Arena member-only) |
| `reshape` | UNCLEAR | lib/prelude/nd.dewy | D60 free `reshape(xs h w)` vs array member `xs.reshape(h w)` matching `m.transpose`/`m.flatten` (rec: MEMBER `xs.reshape`; see Q3) |
| `resize` | MEMBER | intrinsic(arr=true) | `xs.resize(n)` |
| `retain` | MEMBER | lib/core/array.jo, lib/std/pool.jo | `xs.retain(keep)`, `p.retain(keep)` |
| `reverse` | MEMBER | lib/core/array.jo, lib/core/str.jo | `xs.reverse()`, `s.reverse` |
| `reversed` | MEMBER | lib/core/array.jo | `xs.reversed` |
| `rfind` | MEMBER | lib/core/str.jo | `s.rfind(sub)` (or `s.find_last(sub)` per D10 Q7) |
| `rmdir` | MEMBER | lib/std/files.jo | `p.rmdir` (Path member-only) |
| `rng` | UNCLEAR | lib/prelude/random.dewy, lib/core/math.jo | seeded RNG constructor: prelude (D10 Q5) vs `import random` (`random.rng`) (rec: `import random`; see Q5) |
| `rotate_left` | MEMBER | lib/std/bytes.jo | `x.rotate_left(n)` (D71 Q1) |
| `rotate_right` | MEMBER | lib/std/bytes.jo | `x.rotate_right(n)` (D71 Q1) |
| `round` | KEEP | lib/prelude/rounding.dewy, lib/core/math.jo | math: rounding with `ties=` (`round(x)`; decided) |
| `row` | MEMBER | lib/std/nd.jo | `m.row(i)` (extract matrix row; member-only) |
| `rows` | MEMBER | lib/std/nd.jo | `m.rows` (2-D matrix row count; member-only) |
| `run` | MODULE | lib/std/process.jo | `import process` (`process.run(cmd args)`; see Q7) |
| `run_program` | REMOVE | lib/core/os.jo *(call-hidden)* | already hidden in Dewy: use `process.run` / `process.capture` |
| `run_shell` | REMOVE | lib/core/os.jo *(call-hidden)* | already hidden in Dewy |
| `run_silent` | MODULE | lib/std/process.jo | `import process` (`process.run_silent(cmd args)`; see Q7) |
| `save` | MODULE | lib/std/story.jo | `import story` (`st.save` — member on `story.Story`) |
| `save_data` | MODULE | lib/std/save.jo | `import save` (`save.write(name text)`) |
| `save_dir` | MODULE | lib/std/save.jo | `import save` (`save.dir`) |
| `save_value` | MODULE | lib/std/text.jo | `import save` (`save.write_value(name x)`) |
| `secret` | KEEP | intrinsic(arr=false) | type constructor: `secret(x)` wraps `secret<T>` |
| `secure_random_bytes` | UNCLEAR | lib/prelude/random.dewy | D10 Q5 CSPRNG: prelude vs `import random` / `import crypto` (rec: `import random`; see Q5) |
| `seed_random` | UNCLEAR | lib/core/math.jo | mutates hidden global RNG state: `import random` (`random.seed`) or drop for explicit `Rng` (rec: `import random`; see Q5) |
| `select` | KEEP | lib/std/tasks.jo | core structured concurrency multiplexer (`select(@a @b)`) |
| `serve` | MODULE | lib/prelude/protocols.dewy | `import tasks` (`tasks.serve(...)`; see Q7) |
| `set` | KEEP | lib/std/dewy_sets.jo, lib/std/thread.jo | type constructor: `set(xs)` / `set[]` (drop `Atomic.set` from globals -> `a.set(v)`) |
| `set_length` | MEMBER | intrinsic(arr=true) | `buf.set_length(n)` (writable-loan member) |
| `set_max` | MEMBER | lib/std/thread.jo | `atom.set_max(v)` (Atomic member-only) |
| `sha256` | MODULE | lib/std/hash.jo | `import crypto` (`crypto.sha256(b)`) |
| `shader` | MODULE | intrinsic(arr=false) | `import gpu` (`gpu.shader(f)`, or game prelude only) |
| `short_number` | REMOVE | lib/core/fmt.jo | internal `fmt.jo` helper (prefix `_`) |
| `shuffle` | MEMBER | lib/core/math.jo | `xs.shuffle()`, `r.shuffle(@xs)` (member-only) |
| `sign` | KEEP | lib/core/math.jo, lib/math_int.jo | math: numeric sign (`sign(x)`) |
| `sin` | KEEP | lib/core/math.jo | math: sine (`sin(x)`) |
| `size` | MEMBER | lib/std/files.jo, lib/std/nd.jo | `p.size` on `Path`; N-D element count becomes array member (see Q1) |
| `size_of` | KEEP | intrinsic(arr=false) | introspection: type byte size (`size_of<T>`) |
| `sleep` | KEEP | lib/core/os.jo | sleep for a duration `sleep(50ms)` (`time.md`) |
| `smoothstep` | KEEP | lib/core/math.jo | math: Hermite smooth interpolation (`smoothstep(e0 e1 x)`) |
| `solve` | UNCLEAR | lib/std/nd.jo | linear system `solve(A b)`: MATLAB global vs `import linalg` (`linalg.solve`) (rec: `import linalg`; see Q4) |
| `sort` | MEMBER | lib/core/array.jo | `xs.sort()`, `xs.sort(key=...)` |
| `sort_by` | REMOVE | lib/core/array.jo *(call-hidden)* | already hidden in Dewy: use `xs.sort(key=...)` |
| `sort_with` | MEMBER | lib/core/array.jo | `xs.sort_with(less)` |
| `sorted` | MEMBER | lib/core/array.jo, lib/std/dewy_sets.jo | `xs.sorted`, `s.sorted` |
| `sorted_by` | REMOVE | lib/core/array.jo *(call-hidden)* | already hidden in Dewy: use `xs.sorted(key=...)` |
| `sorted_with` | MEMBER | lib/core/array.jo | `xs.sorted_with(less)` |
| `spawn` | MODULE | lib/std/process.jo | `import process` (`process.spawn(cmd args)`; see Q7) |
| `spawn_detached` | MODULE | lib/core/os.jo | `import process` (`process.spawn_detached(cmd args)`; see Q7) |
| `split` | MEMBER | lib/core/str.jo, lib/std/regex.jo | `s.split(sep)`, `s.split(re)` |
| `spsc` | MODULE | lib/prelude/spsc.dewy | `import sync` (`sync.spsc<T N>()`; see Q7) |
| `sqrt` | KEEP | intrinsic(arr=false) | math: square root (`sqrt(x)`) |
| `stack` | KEEP | lib/prelude/nd.dewy | array constructor: stack nested arrays `stack(rows)` (decided D39) |
| `starts_with` | MEMBER | lib/core/str.jo | `s.starts_with(prefix)` |
| `std_dev` | MODULE | lib/std/nd.jo | `import stats` (`stats.std_dev(xs)`; see Q4) |
| `stderr_text` | MEMBER | lib/std/process.jo | `out.stderr_text` (Output member-only) |
| `stdout_text` | MEMBER | lib/std/process.jo | `out.stdout_text` (Output member-only) |
| `stem` | MEMBER | lib/std/files.jo | `p.stem` (Path member-only) |
| `store` | MEMBER | lib/std/thread.jo | `atom.store(v)` (Atomic member-only) |
| `story` | MODULE | lib/std/story.jo | `import story` (`story.parse(text)`) |
| `str_from_bytes` | REMOVE | intrinsic(arr=false) | Sloppy intrinsic (Dewy uses `b as string | none`) |
| `str_from_c` | MODULE | lib/std/bytes.jo | `import ffi` (`ffi.str_from_c(ptr)` or `ptr.as_c_string`) |
| `strict_today` | MODULE | lib/prelude/strict_today.dewy | `import time` (`time.strict_today`, or `today(strict=true)`) |
| `suffix` | MEMBER | lib/std/files.jo | `p.suffix` (Path member-only) |
| `sum` | KEEP | lib/core/array.jo, lib/std/nd.jo | math reduction: exact/pairwise sum (`sum(xs)`, `sum(m axis)`) |
| `swap` | MEMBER | lib/core/array.jo | `xs.swap(i j)` |
| `sync` | MEMBER | lib/std/files.jo | `p.sync` (Path member-only) |
| `syscall` | MODULE | intrinsic(arr=false) | `import sys` (`sys.syscall(...)`) |
| `tan` | KEEP | lib/core/math.jo | math: tangent (`tan(x)`) |
| `tanh` | KEEP | lib/core/math.jo | math: hyperbolic tangent (`tanh(x)`) |
| `temp_dir` | MODULE | lib/core/os.jo | `import os` (`os.temp_dir`; alongside D10 Q7 dirs) |
| `ticker` | MODULE | lib/prelude/inbox.dewy | `import tasks` (`tasks.ticker(period)`; see Q7) |
| `time` | REMOVE | lib/core/os.jo | Sloppy `os.jo` float clock (Dewy uses `now` / `monotonic`) |
| `time_ns` | REMOVE | lib/core/os.jo | Sloppy `os.jo` int clock (Dewy uses `monotonic`) |
| `time_of_day` | KEEP | lib/prelude/time.dewy | literal/type constructor: `time_of_day"..."` (`time.md`) |
| `to` | MEMBER | lib/std/nd.jo | `x.to(device)` (placement member from `tensors.md`; never bare global) |
| `to_csv` | MODULE | lib/std/csv.jo | `import csv` (`csv.to_text(rows)`; already proposed D69) |
| `to_float` | REMOVE | lib/core/str.jo *(call-hidden)* | already hidden in Dewy: use `float64(s)` |
| `to_float32` | MEMBER | lib/prelude/integers.dewy | `float32(x)` (type conversion already exists; or member-only `x.to_float32`) |
| `to_float64` | MEMBER | lib/prelude/integers.dewy | `float64(x)` (type conversion already exists; or member-only `x.to_float64`) |
| `to_int` | REMOVE | lib/core/str.jo *(call-hidden)* | already hidden in Dewy: use `int(s)` |
| `to_int64` | MEMBER | lib/prelude/integers.dewy | `x.to_int64` (or `x as int64 | none`; never bare global) |
| `to_json` | UNCLEAR | lib/std/json.jo | prelude serializer vs `import json` matching `import csv` (D69) (rec: `import json`; see Q5) |
| `to_text` | MODULE | lib/std/text.jo | `import text` (`text.encode(x)`) |
| `to_uint64` | MEMBER | lib/prelude/integers.dewy | `x.to_uint64` (or `x as uint64 | none`; never bare global) |
| `today` | KEEP | lib/prelude/today.dewy | current calendar date (`time.md`) |
| `trace` | UNCLEAR | lib/std/nd.jo | matrix trace: common non-math name (logging/debug) -> `m.trace` or `import linalg` (`linalg.trace`) (rec: `import linalg`; see Q4) |
| `trailing_zeros` | MEMBER | lib/std/bytes.jo | `x.trailing_zeros` (D71 Q1) |
| `transpose` | MEMBER | lib/std/nd.jo | `m.transpose` (matrix transpose; member-only) |
| `trim` | MEMBER | lib/core/str.jo | `s.trim`, `s.trim(chars)` |
| `trim_end` | MEMBER | lib/core/str.jo | `s.trim_end` |
| `trim_start` | MEMBER | lib/core/str.jo | `s.trim_start` |
| `trunc` | KEEP | lib/core/math.jo | math: truncate toward zero (`trunc(x)`) |
| `truncate` | MEMBER | intrinsic(arr=true) | `xs.truncate(n)` |
| `unique` | MEMBER | lib/core/array.jo | `xs.unique` |
| `unix_time` | REMOVE | lib/std/date.jo *(call-hidden)* | already hidden in Dewy: use `now.nominal` / D55 `t.posix` |
| `unlink` | MEMBER | lib/std/files.jo | `p.unlink` (Path member-only) |
| `unreachable` | KEEP | intrinsic(arr=false) | unreachable branch marker `unreachable()` |
| `upper` | MEMBER | lib/core/str.jo | `s.upper` |
| `utc` | KEEP | lib/prelude/time.dewy | literal/type constructor: `utc"..."` (`time.md`) |
| `utc_offset` | REMOVE | lib/std/date.jo *(call-hidden)* | already hidden in Dewy: use `z.offset` |
| `values` | MEMBER | lib/core/map.jo, lib/std/dewy_sets.jo | `d.values`, `s.values` |
| `variance` | MODULE | lib/std/nd.jo | `import stats` (`stats.variance(xs)`; see Q4) |
| `wait` | MEMBER | lib/std/process.jo | `child.wait` (Child member-only) |
| `walk` | MEMBER | lib/std/files.jo | `p.walk` (Path member-only) |
| `walk_dir` | MEMBER | lib/core/os.jo | `p.walk` (drop Sloppy `walk_dir`) |
| `weekday_name` | MEMBER | lib/std/date.jo | `d.weekday_name` (Date member per D29; drop Sloppy `date.jo` free fn) |
| `with_name` | MEMBER | lib/std/files.jo | `p.with_name(s)` (Path member-only) |
| `with_stem` | MEMBER | lib/std/files.jo | `p.with_stem(s)` (Path member-only) |
| `with_suffix` | MEMBER | lib/std/files.jo | `p.with_suffix(s)` (Path member-only) |
| `within` | KEEP | lib/std/tasks.jo | core structured concurrency timeout (`within(5s body)`; `time.md`) |
| `without_extension` | REMOVE | lib/std/path.jo *(call-hidden)* | already hidden in Dewy: use `p.with_suffix("")` / `p.stem` |
| `without_last_char` | REMOVE | lib/core/str.jo | Sloppy internal helper (use `s[..end)`) |
| `words` | MEMBER | lib/core/str.jo | `s.words` |
| `write` | MODULE | lib/core/os.jo | `stdout.write(s)` / `console.print(s)` |
| `write_bytes` | MEMBER | lib/core/os.jo, lib/std/files.jo | `p.write_bytes(b)` (Path member-only; drop free string overload) |
| `write_file` | REMOVE | lib/core/os.jo *(call-hidden)* | already hidden in Dewy: use `p.write_text(s)` |
| `write_text` | MEMBER | lib/std/files.jo | `p.write_text(s)` (Path member-only; drop free string overload) |
| `zeros` | KEEP | lib/prelude/nd.dewy, lib/std/nd.jo | array constructor: `zeros(h w)` (decided D60) |
| `zip` | REMOVE | lib/core/array.jo *(call-hidden)* | already hidden in Dewy: use compound `loop x in xs and y in ys` |
| `zone` | KEEP | lib/prelude/time.dewy | literal/type constructor: `zone"America/New_York"` (`time.md`) |
| `zoned` | KEEP | lib/prelude/time.dewy | literal/type constructor: `zoned"..."` (`time.md`) |
