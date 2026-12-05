# Q3 dogfood: a shape obligation you can't prove

Thirteen programs in this folder (`NN-name.dewy`), four with today's nearest form
(`NN-name.today.dewy`, **not run**: commands were blocked in this session; each file
states its expected output). Grades are five digits, each 1–5, in this order:
**obvious, discoverable, concise, safe by default, complete**, judged against Python
(NumPy), Go, Rust (ndarray), TypeScript and Swift.

Candidates compared (key lines are at the bottom of each program):

- **P**: the draft. Proven `stack`/`reshape`/ascription; checked form is the type call
  `array<char length=[n n]>(rows) or_throw` → `T | ShapeMismatch`; guards prove.
- **A**: `stack(rows on_mismatch='error')`. **B**: `strict_stack(rows)`.
- **C**: always-fallible `stack(rows) or_throw` returning `| Ragged`.
- **D**: the annotation `let g:array<...> | ShapeMismatch = stack(rows)`.
- **H**: the handler picks the checked overload (`stack(rows) or_throw`, `?? x`,
  `??<E>`, or an expected type / `return` that admits the failure); otherwise proven.

## Verdict

- **Adopt H next to the type call. Don't replace the type call.** They cover
  different cases with almost no overlap. Use the type call when **you know the shape you
  want** (square AoC grid, CSV width from the header, 12×16 level, 9×9 board, a
  3-tuple). Use H when **you take whatever comes** (unknown width, stacked frames,
  `reshape` with runtime dims, throwaway scripts). As drafted, P has a real hole: it
  can't say "some rectangle" (03, 05, 12) without an emptiness check and
  `rows[0].length`. H fills that hole with the spelling David and cold readers
  already reach for.
- **Cut H's expected-type trigger.** Only a handler applied directly to the call
  should pick the checked overload. The annotation / `return` trigger is D again,
  which graded lowest of all. It isn't needed, because `stack(rows) or_throw` inside a function
  already forwards the failure to that function's result. Keeping only the
  adjacent-handler rule also keeps the context sensitivity as small as it can be.
- **H must not steer by the expected shape.** `let g:array<char length=[n n]> =
  stack(rows) or_throw` should stay a compile error, with a fix-it pointing to the type call.
  If H took the target shape from context it would be return-type polymorphism.
- A, B and D never win a program. C wins only where H also wins, and it charges every
  proven call (constant maps, frames that already share a type), so H dominates C.

Totals over the nine programs where the candidates differ (01 02 03 04 05 07 08 09
12, max 225; 06 is excluded because only P and D can express it):

| P (draft) | A | B | C | D | H (as given) | P + H + changes below |
|---|---|---|---|---|---|---|
| 193 | 171 | 178 | 196 | 156 | 209 | 222 |

As drafted, P narrowly loses to C (193 vs 196), and the unknown-dimension hole
is the whole reason. P and H together beat every single candidate by a wide margin.

## Programs

| # | Program | Description | P grades | After changes | Change notes |
|---|---|---|---|---|---|
| 01 | [01-day03-grid](01-day03-grid.dewy) | David's day 3: square grid, `[size size]` | 54555 | 55555 | H makes the first attempt (`stack(...) or_throw`) work; for a square target, its fix-it points to the type call |
| 02 | [02-csv-header-width](02-csv-header-width.dewy) | CSV, width from the header, line numbers in errors | 44354 | 55555 | `_` for the row count; ShapeMismatch fields; document the loop guard as the idiom for per-row messages |
| 03 | [03-unknown-width-grid](03-unknown-width-grid.dewy) | Generic AoC grid loader, any rectangle | 23254 | 55555 | H: `stack(loop l in lines l.chars) or_throw`; return type needs an unknown-dim spelling |
| 04 | [04-pgm-reshape](04-pgm-reshape.dewy) | PGM image: flat buffer, runtime w×h | 54455 | 55555 | H: `reshape(pixels h w) or_throw`; the guard stays fine |
| 05 | [05-frames-3d](05-frames-3d.dewy) | Stack 2-D frames into `[t h w]` | 34355 | 55555 | H, or `_` dims in the type call |
| 06 | [06-tuple-from-split](06-tuple-from-split.dewy) | `LxWxH` lines → 3 ints | 43454 | 54555 | Element conversion in the type call (`array<int length=3>(parts)`), a question for David |
| 07 | [07-library-level-loader](07-library-level-loader.dewy) | Library returns `Level \| ShapeMismatch` to callers | 55555 | 55555 | `Level(...)`, calling the alias, is the best line in the set |
| 08 | [08-constant-game-map](08-constant-game-map.dewy) | Map in the source, proven at compile time | 55555 | 55555 | Only C loses here (a dead error on a constant) |
| 09 | [09-sudoku-board](09-sudoku-board.dewy) | 9×9 board from text, nested conversion | 54555 | 54555 | Calling a type alias is learned from the fix-it, not guessed |
| 10 | [10-log-skip-malformed](10-log-skip-malformed.dewy) | Skip malformed log rows, stack the rest | 33355 | 55555 | Prover: a filtered comprehension gives "every element: P" |
| 11 | [11-pad-ragged-lines](11-pad-ragged-lines.dewy) | AoC 2022 d22: pad trimmed rows to the max | 33355 | 55555 | Prover: facts from `max(...)` and the length of `pad_end` |
| 12 | [12-runtime-checks-script](12-runtime-checks-script.dewy) | Throwaway transpose script | 55555 (panic path) / 23254 (checked) | 55555 | H gives a one-line checked form with no width named |
| 13 | [13-config-kernel](13-config-kernel.dewy) | User kernel: 3×3 or 5×5 | 43354 | 44455 | Two allowed shapes stay clunky; the square-of-unknown-n case needs `_` or a fresh name |

## Per-program notes

- **01 Day 3.** `array<char length=[size size]>(loop line in lines line.chars) or_throw`
  is the right line: it states the shape p1 needs, so the bounds
  `$runtime_assert` David complained about goes away (`chars[i j]` is proven). Under
  A/B/C/H the result is `[h w]` and squareness still needs proof. **Hazard:**
  David's own route, `[...].flatten.reshape(size size)`, checks only the total. Under
  H (or C), adding `or_throw` makes it compile, and it **accepts rows of 9 and 11 when size is
  10**. Rust's `from_shape_vec((n,n), concat)` has the same bug. A lint is needed (below).
  Peers: Python `np.array([list(l) for l in lines])` raises ValueError only since
  NumPy 1.24 (before that it silently built an object array), and squareness is a separate
  assert. Go and Swift: a manual loop or a `precondition`. TS: no check at all.
- **02 CSV.** As drafted, you must write `rows.length` as the first dimension, which is pure
  noise. Telling the user "line 3" needs the error's index, and the draft doesn't
  specify that field. The loop guard (`loop i in 0.. and r in rows if r.length not=? w
  return error"line {i+2}: ..."`, already proven today) reads better than matching on
  a ShapeMismatch, and should be the documented idiom for per-row messages. Stack-based
  candidates lose the link between the table width and `header.length`, so
  `header[j]` becomes unproven, and rows that agree with each other but not with the header
  pass silently until that compile error.
- **03 Unknown width.** The draft forces `if lines.is_empty ...; w = lines[0].length;`
  before the type call: three lines, plus an empty-input special case nobody wanted.
  Even the **signature** `:> array<char length=[_ _]> | ShapeMismatch` uses a
  spelling that doesn't exist. That hole affects every function returning a runtime-shaped
  array, with or without Q3. H: one line.
- **04 PGM.** The guard `if w*h not=? pixels.length return BadImage(...)` is one line and
  lets the program word its own error. H's `reshape(pixels h w) or_throw` is
  David's literal spelling. The draft says the type call takes "an N-D array", which leaves
  open whether `array<uint8 length=[h w]>(flat)` reshapes. It must not (see changes).
- **05 Frames.** When frames already share `array<uint8 length=[h w]>`, `stack` is
  proven with no ceremony, which is good. Decoded frames with runtime sizes hit the 03 hole.
- **06 Tuple.** Only the type call (and D) can express "exactly 3", because unpacking is
  proven and there is no shape-building operation for H to overload.
  `array<string length=3>(line.split("x"))` works but leaves the strings unparsed;
  Python's `l, w, h = map(int, line.split("x"))` is the bar. Most people will write the
  length guard, which is fine.
- **07 Library.** `load_level = (text:string):> Level | ShapeMismatch =>
  Level(loop line in text.trim.lines line.chars)`: the union flows to the caller with no
  `or_throw`, callers pick `??`, `match` or `or_throw`, and `??<ShapeMismatch> return
  BadLevel(...)` wraps it. Every stack-based candidate yields `[h w]`, not `[12 16]`.
- **08 Constant map.** Every candidate except C keeps it proven and makes a typo a compile
  error.
- **09 Sudoku.** `Board(loop line in lines [loop c in line cell(c) or_throw])` composes
  with element errors cleanly. (A side note, not Q3: narrowing `int(d)` to `0..9` needs
  its own proof.)
- **10 Skip malformed.** The all-or-nothing check is the wrong tool for this job under every
  candidate. The filter is the answer, but only if the prover learns
  `[loop x in xs if P(x) x]` ⇒ every element satisfies P. Otherwise the user writes
  a check that can't fail.
- **11 Pad ragged.** It is correct as written, but it needs `max` to give an upper-bound fact
  and `pad_end(w)` to have a length postcondition. Otherwise every candidate forces a dead
  `or_throw` or `$runtime_assert`.
- **12 Script.** `$runtime_checks` + `stack(rows)` is the right throwaway form. The
  middle ground `$runtime_assert all(loop r in rows r.length =? rows[0].length)`
  hits the first-row problem again; H's `stack(rows) or_throw` is cleaner.
- **13 Kernel.** Matching on two type calls works but is clunky. Testing `rows is?
  array<float64 length=[3 3]>` (from the string-shapes `typed is? Melody`) reads better
  and is a natural extension.

## Design issues found (ranked)

1. **The type call has no way to say "some size"** (03, 05, 12, 13; noise in 02). The
   draft's only checked form needs every dimension named, so the common "load a
   rectangle" case costs an emptiness check and `rows[0].length`. Return types of
   grid loaders can't be written at all. This is the main reason the draft scores below C.
2. **Flatten-then-reshape is silently wrong.** It checks only the element total, and it is
   exactly what David wrote. Any candidate that makes `reshape(...) or_throw` compile (H, C)
   makes this bug easy to write.
3. **ShapeMismatch's payload is unspecified.** Callers need the index path of the first bad
   row, the axis, the expected length and the length found (no element data, per the no-leak
   rule) to say "line 3 has 4 fields, the header has 5".
4. **The type call's input is ambiguous**: "takes nested rows or an N-D array" doesn't say
   whether a flat array is reshaped.
5. **Discoverability of the draft:** everyone's first attempt is `stack(rows) or_throw`
   (David's day 3; cold readers 5/5/4). Under the draft that line is a no-op or an error,
   so the type call is found only through the fix-it.
6. **Prover gaps decide whether correct programs stay clean:** filtered comprehensions
   (10), `max`/`pad_end` (11), comprehensions keeping their length (the guard form in 06),
   and "all rows equal" with no named width (12). These aren't Q3 surface, but each
   forces a check that can never fail.
7. **H can leak a dead error.** `stack(provable) or_throw` adds ShapeMismatch to the
   function's inferred error set (and main's exit-code table), by design, since types don't
   depend on the prover.
8. **H's reach needs a fence.** Users will try `xs[i] or_throw` and `x as uint8 or_throw`.
   Limit H's checked overloads to operations that build shapes (`stack`, `reshape`,
   possibly `concat`) and give the others fix-its (`xs.get(i)`, `uint8(x)`).
9. **H's substitution gap:** `t = stack(rows); t or_throw` doesn't compile when the
   inline form would. A fix-it covers it; making bindings decide from all their uses, as
   literal-only temperature bindings do, would cover it too but adds complexity. I'd leave it.
10. **Element conversion** (`array<int length=3>(strings)`) is undecided (06).

## Changes recommended

1. **Adopt H, triggered only by a handler applied directly to the call** (`or_throw`,
   `or_throw<E>`, `??`, `??<E>`, `?? return/break/continue`). Drop the annotation and
   `return` triggers. Teach the division in one sentence: *know the shape → call the type;
   take what comes → put the handler on the call.* Reversible. This brings back
   "handler-picks" semantics, so it is David's call (it touches the "no context
   sensitivity without good reason" standing rule; the good reason is that it is the spelling
   everyone writes, and types never depend on the prover).
2. **Specify ShapeMismatch** with `.index` (path of the first bad row; none for a
   row-count mismatch), `.axis`, `.expected`, `.found`, and a message with no element data.
   Internal; no approval needed.
3. **Type call input rule:** a source of the same rank has its dimensions re-checked; a
   source of a different rank is a compile error whose fix-its are `reshape` behind a guard
   or `reshape(...) or_throw`. A natural extension.
4. **Lint `reshape` of a flattened nested array** (`[...].flatten.reshape(h w)`):
   warn "checks only the total; rows of different lengths pass", with a fix-it to
   `stack(...)` or the type call. No new surface.
5. **A spelling for an unknown dimension in types** (**new syntax, flag**). The
   recommendation is `_` (`array<char length=[_ _]>`), because return types need it whatever
   happens to Q3. The alternative is to treat unbound dimension names in a return type as
   existential, like parameter dimensions do. I didn't check this against
   `resources/discussion_points.md` (I had no search tool) and haven't cold-tested it.
6. **Prover facts:** filtered comprehension ⇒ every element satisfies the filter;
   `max(loop x in xs f(x) default=d)` ⇒ every `f(x) <=? m`; a postcondition for the
   length of `pad_end`/`pad_start`; comprehensions keep their source length. All demand-driven.
7. **Fix-it order for an unproven stack/reshape:** with H, `add or_throw` first; then the
   guard; then the type call when a target shape is in view; then `$runtime_assert`.
8. **Warn when `or_throw` on an H call can't fail** ("this stack is proven; `or_throw`
   adds ShapeMismatch to the errors of `f` for nothing"). This is a diagnostic only.
9. **Element conversion in an array type call** (**semantics, David**): calling
   `array<int length=3>` on strings converts each element by calling `int`, giving
   `array<int length=3> | ShapeMismatch | NotAnInteger`. Recommended, provisional and
   reversible. It unblocks the Python-level one-liner in 06.
10. Low priority: `is?` with shaped array types as a guard (13), as a natural extension
    of `typed is? Melody`.

## Today-variants (not run)

| File | Expected |
|---|---|
| [01-day03-grid.today](01-day03-grid.today.dewy) | `8` (loop guard + shaped ascription) |
| [04-pgm-reshape.today](04-pgm-reshape.today.dewy) | `60`, if the guard proves runtime reshape dims; otherwise "cannot prove the dimensions fit", which would be a finding |
| [06-tuple-from-split.today](06-tuple-from-split.today.dewy) | `101` |
| [08-constant-game-map.today](08-constant-game-map.today.dewy) | `false` |

## Appendix: candidate grades per program

Five digits as above; the total is in brackets. P is the draft as written (the type call or
a guard); for 12 it is the checked path.

| # | P | A | B | C | D | H (as given) |
|---|---|---|---|---|---|---|
| 01 | 54555 (24) | 33353 (17) | 33453 (18) | 45553 (22) | 22254 (15) | 55454 (23): still needs a square check |
| 02 | 44354 (20) | 33353 (17) | 33453 (18) | 45453 (21) | 22254 (15) | 55453 (22): width not tied to the header |
| 03 | 23254 (16) | 33455 (20) | 33555 (21) | 55555 (25) | 22355 (17) | 55555 (25) |
| 04 | 54455 (23) | 33355 (19) | 33455 (20) | 45554 (23) | 22255 (16) | 55555 (25) |
| 05 | 34355 (20) | 33455 (20) | 33555 (21) | 45553 (22) | 22355 (17) | 55555 (25) |
| 07 | 55555 (25) | 23353 (16) | 23353 (16) | 34353 (18) | 23453 (17) | 34453 (19): `[h w]` is not `[12 16]` |
| 08 | 55555 (25) | 55555 | 55555 | 34444 (19) | 55555 | 55555 |
| 09 | 54555 (24) | 33353 (17) | 33453 (18) | 45453 (21) | 23453 (17) | 44453 (20) |
| 12 | 23254 (16) | 33455 (20) | 33555 (21) | 55555 (25) | 22355 (17) | 55555 (25) |
