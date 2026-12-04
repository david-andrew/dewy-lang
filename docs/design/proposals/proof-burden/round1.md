# Proof burden: "it should feel like writing MATLAB" (round 1)

Scratch and evidence: `` (`repros/`, `programs/`, `probes/`,
`exp/`, `sweep-*/`). Every compiler result here is from master `c9b655df7` (2026-12-03),
`tools/dewy check`, on this desktop.

## Summary

**David's direction (two lines, mid-round):**

> I think right now we've got a language with a ton of gaps when it should be able to infer
> way more stuff. I think feeling like matlab means it infers most or all of the stuff us
> humans can look at and understand the type/shape/etc. unambiguously. certainly if
> something is ambiguous that doesn't get inferred

> and for ambiguous stuff, I should be able to type annotate things, and that should
> generally fix it

**Bucket counts, David's days 1–3** (25 obligations; table in [Inventory](#inventory-davids-days-13)):

| Bucket | Count | Still open on master |
|---|---|---|
| G, prover gap | 11 | 3 (8 are fixed on master, most by 12-02/12-03 commits) |
| A, annotation didn't flow | 2 | 2 |
| I, input fact | 5 | (correctly open; each has a one-line home) |
| S, surface gap | 3 | 3 (two are pending decisions D39, D58) |
| D, diagnostic | 4 | 2 |

**Beyond AoC** (76 probes of AoC-style patterns, 12 dogfood programs, and the run-time checks
that `$runtime_checks` hides in the dogfood corpus and ladder): of 338 corpus sites (283 obligations plus 55 workarounds), 131 classify G, 4 A, 41 S and 162 I. Calibrated by running the candidate repros, about 100 are real prover gaps; 46 of the I are helper preconditions that are unambiguous once the callers are in view (W6); the rest of I is input and deliberate `int64` overflow. 58 repros, all failing on master, back the work items.

**What the numbers say.** The burden is mostly G and A, not I. Of David's 25, only 5 are
facts a human couldn't read off the code, and every one of those has an honest one-line home
(`if row.length not=? size error"…" or_throw`). His day 3 program runs today with **zero**
asserts and no `$runtime_checks` once it uses `zeros<int64>(size size)` and one validation
line ([today_zeros2.dewy](exp/d3r/today_zeros2.dewy)); he couldn't find that form because the
annotation he wrote didn't direct `zeros` (A) and the error didn't suggest it (D).

The prover is already strong on the core patterns: 44 of 76 pattern probes prove today
(two-pointer, binary search, sliding windows, prefix sums, sorted copies, reversed, enumerate,
`index_of`, neighbour guards, record grids, parallel comprehensions). The gaps sit in a few
*mechanisms*, and the day 2 history shows why patching cases doesn't end it: day 2's eight G
items were closed by ~10 targeted commits in one day, and day 3 found three new ones.

**Recommendation.** Stop closing gaps one case at a time; close them by mechanism, ranked by
how many sites each mechanism covers ([Prover work items](#prover-work-items)):

1. **The entry file's top level is checked as `main`'s body** (W1). The same code proves at
   least three things inside `main` that it can't at top level, and David writes scripts at
   top level.
2. **Annotations direct construction** (W2, W14): the expected type flows into `zeros`,
   `ones`, `fill`, nested literals and comprehensions, and shape names in signatures can
   refer to dimensions and bindings in scope.
3. **Type invariants and function summaries** (W3–W6): an array's storage/shape invariant is
   assumed on every read; returned values keep their shape and range facts; bool helpers
   give their facts to the branch; non-exported helpers get inferred preconditions checked at
   each call.
4. **Product terms, `or_throw` chains, library result contracts, constant tables and
   counting facts** (W8–W12), then element-wide invariants (W13) and the small items.
5. **S, one validated step for input facts:** `stack(rows) or_throw` (D39 Q2, pending) turns
   "every row has the same length, and there is at least one" into one handled failure;
   `split_once` (provisional name) does the same for "this line has two parts".
6. Diagnostics alongside (D1–D6): mostly fix-its pointing at the forms above.

A default scripting posture (unproven → automatic run-time check) is kept only as a short
comparison: `$runtime_checks` and `$prototype` already provide it, and the evidence says the
burden is gaps, not missing escape hatches.

**Strongest counterargument.** Inference by mechanism is open-ended and makes the compiler's
acceptance harder to predict: a program that passes because a summary carried a fact can
break when an unrelated edit changes the helper's body (the "spooky action" problem of
inferred preconditions and return summaries), and each mechanism costs compile time on every
program. The answer proposed: summaries are demand-driven (computed only for a function whose
call site has an open obligation), shown in hover and printed signatures, never inferred
across an exported API (W6), and every diagnostic names the helper whose body supplied or
lost the fact. Even so, W6 is the item most likely to surprise; it lands after the
mechanical ones.

## The rules this must honor

Quoted, not paraphrased:

- **2026-08-26:** "anything that would cause an exception in Python should have to be proven
  in Dewy as safe or it won't compile". Each partial operation is proven, handled as a value
  (`xs.get(i)`), or checked explicitly (`$runtime_assert`, `$runtime_checks`).
- **2026-11-06:** "In dewy common crashes shouldn't be possible unless you opt in", and "I
  don't think vanilla dewy needs to be anywhere near $bulletproof".
- **2026-10-24:** a strictest mode must always be available that certifies zero unhandled
  issues; every convenience default needs an opt-out tag that demands real proof.
- **Landing page:** "Where the compiler can't prove one, the build stops with an error that
  says which fact is missing and how to supply it."
- **GOALS.md:** "Ordinary programs should be comfortable to write. Common code should run
  well without pervasive annotations."

Closing G and A gaps honors all of them at once: nothing becomes a crash, nothing is assumed,
and the strict lane is untouched, because each inferred fact is a proof, not an assumption.
The one exception is any new *axiom* (none is proposed here); W12's counter rule already has
its opt-out (`$no_assumed_bounds`).

## Inventory: David's days 1–3

Status column: re-run on master today. Repros under `exp/` and `repros/`.

| # | Day | What he hit | Bucket | Missing reasoning / note | Master |
|---|---|---|---|---|---|
| 1 | 1 | `counts.length >=? 3` before `[..3)` | I | input may have <3 distinct values | correct demand |
| 2 | 1 | the assert inside `get_counts` not seen by caller | G | fact through a return | fixed ([ret.dewy](exp/d1/ret.dewy)) |
| 3 | 1 | assert inside `check_length(counts)` not seen | G | callee assert as postcondition | fixed ([helper.dewy](exp/d1/helper.dewy)) |
| 4 | 2 | `[loop c in "roygbv" c]` isn't `array<Waypoint>` | G | character domain of a constant string | fixed (4d01bc88d) |
| 5 | 2 | `waypoints.length >? 0` for `% waypoints.length` | G | length of a const comprehension | fixed (65b2538c9, 880095d78) |
| 6 | 2 | top-level `$runtime_assert` didn't help inside a function | G | top-level guard into later calls | fixed (50124045b) |
| 7 | 2 | `c in? waypoints` in p1 | I | voluntary input validation | correct |
| 8 | 2 | `counts[i]` on a dict built over every member | G | exhaustive comprehension → coverage | fixed (52e41a202) |
| 9 | 2 | `$runtime_assert i in? counts, "this shouldn't be necessary"` | G | same, through a mutable loop | fixed (2417fb0a6, d938dfdbc) |
| 10 | 2 | `waypoints[i % n] in? counts`, "even dumber" | G | remainder selector + coverage | fixed (453c3c1f7) |
| 11 | 2 | error moved when a later loop was added | D | invalidating write not located | fixed (d28fb0f32) |
| 12 | 2 | hover said `len(counts)` | D | non-Dewy spelling | fixed (e28b93fb4) |
| 13 | 2 | "input only contains Waypoint letters" | S | `string<chars=T>` | D58 Q2 pending |
| 14 | 2 | derive `Waypoint` from `"roygbv"` | S | `union_of` | D58 Q1 pending |
| 15 | 3 | `lines.length >? 0` | I | empty input; vanishes with `size = lines.length` or `stack` | correct |
| 16 | 3 | `size =? lines.length` | I | puzzle promises a square grid | correct |
| 17 | 3 | `size*size <? int64.max` | S | only needed for the `fill`+`reshape` workaround; `zeros<int64>(size size)` exists | open (W19) |
| 18 | 3 | `row.length =? size` | I | ragged rows | correct; `stack` makes it one step |
| 19 | 3 | `$runtime_checks` for `reshape(cells size size)` | G | product term: `fill(0 size*size).length` is `size*size` | open (W8) |
| 20 | 3 | its help suggests `$runtime_assert`, which can't discharge it; caret on the second `size` | D | | open (D1) |
| 21 | 3 | `let grid:array<0\|1 length=[size size]> = zeros(size size)` → float64 | A | annotation doesn't pick the element type | open (W2) |
| 22 | 3 | `= [loop _ in 1..size fill(0 size)]` rejected as `array<array<int>>` | A | annotation doesn't convert nested rows (D39 Q1's rec) | open (W2) |
| 23 | 3 | `get_grid`'s result lost rank (`grid.shape[0]`) | G | shape through a return of a local | open (W4) |
| 24 | 3 | after asserting rank, `grid.data.length matches its shape` still unproven | G | storage invariant not assumed on read | open (W3) |
| 25 | 3 | zeros error says `NDArray<float64>` and offers no `zeros<int>` | D | internal type name, no fix-it | open (D2) |

Not counted (not proof obligations): `return (grid size)` gives `never` (a multivalue bug), the
bare-call warning on `A()` (decided), `prod`/`to_int` (decided), `let` forced by a stale LSP.

**Day 3, honestly.** Four asserts plus `$runtime_checks` became: two input facts (square, row
lengths), one artifact of an undiscovered constructor, one product-term gap. Rewritten today
(runs, [today_zeros2.dewy](exp/d3r/today_zeros2.dewy)):

```dewy
lines = p'input'.read_text.trim.split or_throw
size = lines.length
grid = zeros<int64>(size size)
loop r in [0..size) {
    row = lines[r].chars
    if row.length not=? size error"row {r} has {row.length} cells, expected {size}" or_throw
    loop c in [0..size) if row[c] =? '#' grid[r c] = 1
}
p1(grid)   # p1 = (grid:array<int64 length=[n n]>) => …, unchanged body
```

Two snags remain even here: the annotation form he wanted (`let grid:array<0|1 length=[size
size]> = zeros(size size)`) fails (W2), and `p1 = (grid:array<int64 length=[size size]>)`
fails with "unsupported refinement term 'size'" because a top-level `size` exists (W14).

## Beyond AoC

### AoC-style probes

76 short programs (`probes/p*`, `probes/t*`; 111 files with variants and annotation checks),
each a pattern a human reads as safe at a glance.

**Already proven (44), among them:** string length vs `.chars`, sorted/reversed copies keep length,
comprehension length, `is_empty` guard, push-then-read-top, two-pointer, binary search,
sliding window `[0..n-2)`, prefix sums, median after a guard, tuple element reads, ragged
grid with per-row loops, `fill` with an annotated element type, record `Grid` with a shaped
field, `get(k 0)`, `max` of a nonempty comprehension, `xs[i-1]` from `[1..n)`, string
indexing, `rows(g)`/`cols(g)`, `index_of … ?? continue`, negative `%`, compound `loop i in 0..
and x in xs`, inline `min(max(i 0) n-1)`, lockstep pushes (inside `main`), loop-carried shape,
result-shape annotation with refined parameters, recursion and memo dicts.

**Gaps found:** listed with their work item in [Prover work items](#prover-work-items).

### Corpus sweep: dogfood and ladder

Method: every corpus file with `$runtime_checks` was run through `dewy check --obligations`,
which lists each obligation the opt-in turns into a run-time check (186 sites in 36 dogfood
files, 147 in 43 ladder files, duplicates across `core`/`design` twins included). Each site was
then classified by reading the code; 12 more dogfood programs and 26 more ladder programs were
read for workarounds (`.get(i) ?? x`, `$clamp`, redundant guards, fact-establishing
`$runtime_assert`). Candidate repros were run; those that already prove were dropped. Reports:
[sweep-dogfood/report.md](sweep-dogfood/report.md), [sweep-ladder/report.md](sweep-ladder/report.md).

| Source | Sites | G | A | S | I | Notes |
|---|---|---|---|---|---|---|
| Dogfood 01–31, 68, 78–80 (obligations) | 185 | 58 | 0 | 28 | 99 | I = 46 helper preconditions, 31 input, 22 real int64 overflow |
| Dogfood 32–151 sample (workarounds) | 55 | 28 | 0 | 10 | 17 | legitimate `int(x) ?? 0` on input excluded |
| Ladder (obligations, 5 intentional excluded) | 98 | 45 | 4 | 3 | 46 | 24 of the I are the word-rational tests' deliberate int64 overflow |
| **Total** | **338** | **131** | **4** | **41** | **162** | G is an upper bound: 17 of 55 candidate repros already proved |

- **Calibrated, about 100 of 338 corpus sites are prover gaps**, and 46 more (helper
  preconditions, classed I) are W6's territory: unambiguous at the program level, ambiguous at
  the function level. The rest of I is honest: input, and real overflow on `int64`
  arithmetic the tests chose on purpose.
- **Fact-establishing asserts are rare in the ladder.** Of ~246 sampled `$runtime_assert`s,
  13 establish a fact for the prover (57 ×3, 08, 05, 25, 96 ×3, 86, 88, 99 ×2), 3 check a
  contract, ~230 are test asserts. The corpus dodges proofs with file-level `$runtime_checks`
  instead: every dogfood program 01–31 starts with one.
- **Stale opt-ins:** 16 of 43 ladder files and 5 of 36 dogfood files with `$runtime_checks`
  have no remaining obligation; the opt-in can go (out of scope; reported).
- **A cases are rare in the corpus** (4, all one record type's free shape variable, W14)
  because corpus authors write the forms that compile; A shows up where a newcomer writes
  the natural form first (David's day 3, my probes).
- **Real hazards the checks catch** (keep them): dogfood 14 (an LRU of capacity 0 pops an
  empty array), 40:84 (the line `[` inverts a slice), 02/24 (a negative `--top` inverts a
  slice), 03 (`parse_list` can push `pos` past the end), 26 (Lisp special forms index without
  checking arity).

Gap families by corpus sites (calibrated), feeding the ranking below: return/effect
summaries (W4) ~16; lockstep and element invariants (W13) ~19; counting (W12) ~16; constant
tables (W1/W11) ~9; field-only-incremented `pos >=? 0` 10 (ambiguous: a public field;
`at:int64<(>=? 0)>` fixes it, verified); NDArray storage invariant (W3) ~17; `find` and string
predicates (W10) ~11; shape names (W14) ~9; product terms (W8) ~6; bool helpers and variables
(W5) ~5.

## Ambiguous cases, and whether an annotation fixes them

| Case | Why ambiguous | Annotation at the natural place | Fixes it today? |
|---|---|---|---|
| `next[r c] = grid[r c] + 1` on `zeros<int64>` | element values unknown; int64 can overflow | element type `int`: `zeros<int>(…)` or `let g:array<int …> = zeros(…)` | `zeros<int>` yes; the `let` form no (W2) |
| `top = (xs n:int) => xs[..min(n xs.length))` | sign of `n` belongs to the caller | `n:int<(>=? 0)>` | yes ([amb1](probes/amb1_slice_param_annot.dewy)); error text is wrong though (D4) |
| `[a b] = line.split' '` on input | part count is input | `let [a b]:[string string] = …` | no, and correctly: narrowing never panics (D11). Needs S2 |
| `let total:int64 = 0; total += int64(l) or_throw` | parsed values unbounded | drop `:int64` (default `int` is exact) | yes |
| `best = none` then `best = x` | none, read as "type of `best` = all its writes" | `let best:int? = none` | yes ([t14](probes/t14_ann_binding_none.dewy)); inferring it is W16 |
| `d = []` then `d[w] = 0` with a string `w` | none: an array can't take a string index | `let d:dict<string int> = []` | yes; inferring it is W16 |
| `second = (xs) => xs[1]`, exported | the contract is part of the API | `xs:array<int length >? 1>` | yes ([p65d](probes/p65d.dewy) shape) |
| helper's bounds use a shape dimension `h` from an earlier parameter | none | `r:int64<r => r <? h>` | **no**: "'h' names nothing here" (W14) |
| shaped parameter naming a captured `rows` | none | `g:array<int length=[rows cols]>` | **no** (W14) |

Every ambiguous case I found is fixed by an annotation at the natural place *except* where the
annotation itself doesn't flow (W2, W14); those are counted as gaps.

## MATLAB, Python and Julia

Same day 3 program in each:

| | Reading the grid | Out-of-bounds `grid(r+k, c+k)` | Ragged input | Element type |
|---|---|---|---|---|
| MATLAB | `g = char(readlines(f)) == '#'` | run-time error "Index exceeds the number of array elements"; *writing* out of range silently grows the array | `char` pads short rows with spaces, silently | `zeros(n)` is double; `false(n)`, `zeros(n,'int8')` |
| Python | `[list(l) for l in lines]` | `IndexError`; a negative index silently wraps | accepted; fails later at some index | dynamic |
| NumPy | `np.array([list(l) for l in lines]) == '#'` | `IndexError` | `ValueError` at construction (one step) | inferred from the data |
| Julia | `permutedims(hcat(collect.(lines)...)) .== '#'` | `BoundsError`; `@inbounds` opts out | `DimensionMismatch` at construction | inferred; `zeros(Int, n, n)` |

**Where Dewy must differ.** Only where the fact is genuinely unknown (input). There the
others raise at the first bad index, deep in a loop, or not at all (MATLAB padding, Python
negative indices). Dewy asks for one handled place: NumPy's and Julia's construction-time
failure, but as a value that `or_throw` reports (S1). That is the 2026-08-26 rule, and it is
cheap when it happens once per input.

**Where it needn't differ.** Everything a reader infers: element type from the annotation or
first use, shape from construction, length through returns and copies, bounds from loop
ranges and helper predicates. MATLAB and Julia "just work" here because they don't check
until run time; Dewy should "just work" because it infers what they would have observed. A
programmer should never write a fact that MATLAB would never have made them think about.

## Options

Each option shows David's real day 3 `main`. Costs: soundness, compile speed (rule 4:
demand-driven, indexed, stated complexity, measured on the flagship panel), the strict lane.

### O1. Close prover gaps by mechanism (recommended)

W1, W3–W13, W15–W23. Day 3 under O1 alone (his reshape version now compiles with no
`$runtime_checks`, and `get_grid` can return the grid):

```dewy
get_grid = (lines:array<string>) => {
    size = lines.length
    let cells:array<0|1> = fill(0 size*size)      # W19: an int count, OOM semantics like zeros
    let grid:array<0|1 length=[size size]> = reshape(cells size size)   # W8
    loop r in [0..size) {
        row = lines[r].chars
        if row.length not=? size error"row {r} has {row.length} cells" or_throw
        loop c in [0..size) if row[c] =? '#' grid[r c] = 1
    }
    grid                                           # W3, W4: rank, shape and storage survive
}
grid = get_grid(p'input'.read_text.trim.split or_throw) or_throw
p1(grid)
p2(grid)
```

- **Soundness:** unchanged; every item is a proof from facts already in the program.
- **Compile speed:** W1 removes work (top-level locals are cheaper than globals). W3 removes
  obligations. W4–W6 add per-function summaries, computed on demand when a call site has an
  open obligation, cached per function (indexed by function id, O(body) once); W8 adds a
  monomial term kind (O(1) per product). Each must show its flagship-panel cost before
  landing.
- **Strict lane:** untouched; no new assumption.
- **Two-question test:** (1) the common path gets shorter: yes. (2) when it doesn't fit, the
  author adds the same guard or annotation as today: yes. Passes; no question for David.

### O2. Annotations direct construction (recommended, with O1)

W2, W14. The annotation is the fix David reached for:

```dewy
lines = p'input'.read_text.trim.split or_throw
size = lines.length
let grid:array<0|1 length=[size size]> = zeros(size size)   # or [loop _ in [0..size) fill(0 size)]
loop r in [0..size) {
    row = lines[r].chars
    if row.length not=? size error"row {r} has {row.length} cells, expected {size}" or_throw
    loop c in [0..size) if row[c] =? '#' grid[r c] = 1
}
p1(grid size)    # p1 = (grid:array<0|1 length=[size size]> size:int) => …, as he wrote it (needs W14)
p2(grid size)
```

- **Soundness:** unchanged. The annotation chooses how to build; it doesn't assume.
- **Compile speed:** expected-type propagation into a call's generic parameter is a lookup at
  the call; no new pass.
- **Strict lane:** untouched.
- **Two-question test:** passes. Nested rows under a shaped type is D39 Q1's recommendation,
  still open: this round adds evidence for it, not a new question.

### O3. One validated step for input facts (recommended, after O1/O2)

S1 `stack` (D39 Q2, names already cold-read), S2 `split_once` (provisional, needs a cold
read), S3 `string<chars=T>`/`union_of` (D58, pending), S4 `fill(v rows cols)` (natural
extension of `zeros(rows cols)`).

```dewy
text = p'input'.read_text.trim or_throw
cells = stack([loop l in text.split l.chars]) or_throw   # array<string length=[r c]> | Ragged
grid = cells .=? '#'                                       # array<bool length=[r c]>
if grid.length[0] not=? grid.length[1] error"expected a square grid, got {grid.length}" or_throw
p1(grid)
p2(grid)
```

- One line holds every input fact (nonempty, rectangular); the square check is the one fact
  the puzzle promises and the code relies on, stated once.
- **Costs:** library only (S1, S2, S4); the shaped result needs W3. Two-question test passes.
  New spellings: `split_once` goes to David after a cold read and dogfood.

### O4. Better diagnostics (do alongside)

D1–D6 below. One-click fixes that insert the forms of O2/O3: on a `zeros` element mismatch
offer `zeros<int>(…)`; on an unpacking-length error offer `split_once(…) or_throw`; on a
ragged-row index offer `stack(…) or_throw`; on "unsupported symbolic operation" stop offering
`$runtime_assert`. Cheap; doesn't reduce the burden by itself, which is why it ranks last.
Costs: none to soundness, speed or the strict lane (scopes that forbid panics never get a
`$runtime_assert` repair). Two-question test: not a semantic change.

### O5. A default scripting posture (comparison only; not the direction)

Day 3 under O5 is his original file with the asserts deleted: it would compile, and an empty
or ragged input would end the run at the first bad index with exit 101.

Unproven obligations in the entry file become run-time checks with an editor hint, and a strict
tag turns them back into errors. It would have hidden every item above, including the ones that
are just gaps, and it is exactly `$runtime_checks` at the top of the file, which already
exists (`$prototype` adds a warning per site). Against the 2026-11-06 rule it is an opt-out
crash. The errors-as-values variant (unproven sites return a failure that propagates to
`main`'s `or_throw`) changes the type of every expression with a partial operation, so a
helper's signature would depend on what the prover could see that day. Costs: soundness
unchanged (checks are sound), compile speed slightly better, strict lane intact through the
opt-out tag. Two-question test: (1) passes, (2) passes, but it trades the 2026-11-06 rule
for it. Rejected: it treats the symptom, and David has said the cure is inference.

## Dogfood

Twelve AoC-style programs written for O1+O2+O3 (`programs/`), synthetic inputs in
`programs/inputs/`. "Today" is what it took on master to run (`programs/today/`).
Grades 1–5: obvious, discoverable, concise, safe by default, complete, feels like MATLAB/Python.

| # | Program | Needs (beyond today) | Today | O | D | C | S | Cm | M |
|---|---|---|---|---|---|---|---|---|---|
| 01 | [squares](programs/01_squares.dewy): David's day 3, annotated grid | W2 | runs with `zeros<int64>` (1 line changed) | 5 | 4 | 5 | 5 | 5 | 4 |
| 02 | [depths](programs/02_depths.dewy): increases, sliding sums | — | runs as written | 5 | 5 | 5 | 5 | 5 | 5 |
| 03 | [two_lists](programs/03_two_lists.dewy): sort two columns | W1, S2b | runs with a 3-line part check and an assert (top level) | 5 | 3 | 4 | 5 | 5 | 4 |
| 04 | [maze](programs/04_maze.dewy): BFS from S to E | S1, S4, W1, W5 | **fails**: rows checked in a loop (W13), int64 distances | 4 | 4 | 4 | 5 | 5 | 4 |
| 05 | [life](programs/05_life.dewy): three Life steps | S1, `.=?`, W1, W14 | runs only inside `main` (W1), with `zeros<int64>` | 5 | 4 | 4 | 5 | 5 | 4 |
| 06 | [caves](programs/06_caves.dewy): count paths in a cave graph | S2a | runs with a 2-line part check | 5 | 4 | 5 | 5 | 5 | 5 |
| 07 | [ranges](programs/07_ranges.dewy): merge intervals | S2a | runs with a 2-line part check | 5 | 4 | 4 | 5 | 5 | 4 |
| 08 | [course](programs/08_course.dewy): commands via `Command(word) or_throw` | S2a | runs with a 2-line part check | 5 | 4 | 5 | 5 | 5 | 5 |
| 09 | [brackets](programs/09_brackets.dewy): syntax scoring | W11 | runs with `points.get(ch) ?? 0` | 5 | 5 | 5 | 5 | 5 | 4 |
| 10 | [dial](programs/10_dial.dewy): count landings on 0 | W9 | runs after binding the text first | 5 | 5 | 5 | 5 | 5 | 5 |
| 11 | [low_points](programs/11_low_points.dewy): heightmap with an `at` helper | S1, W6 | runs with the helper inlined | 4 | 4 | 5 | 5 | 5 | 5 |
| 12 | [wordfreq](programs/12_wordfreq.dewy): top three values | W1 | runs with `counts.get(k) ?? 0` | 5 | 5 | 5 | 5 | 5 | 5 |

Grades are for the target form. Below 5, and why:

- **Discoverable 4:** the validation idiom `if … error"…" or_throw` (01) and `split_once`
  (06–08) have to be known; a fix-it on the failing index or unpack would teach them (D5).
  03's `[string string](parts) or_throw` (S2b) is a 3: correct and orthogonal with D11's
  `Action(s)`, but no one guesses it.
- **Obvious/concise 4:** 04, 05 and 11 build the grid in one line, but `stack([loop l in
  lines l.chars]) or_throw` packs three ideas; 07's optional `cur` dance is the algorithm's,
  not Dewy's.
- **MATLAB/Python 4:** 01, 03, 04, 05, 07: one line exists only because the input could be
  ragged or short (Python would fail later, at an index, or not at all). That line is the
  2026-08-26 rule doing its job; it is the honest residue.
- **09** also needed `r'}'` because `'{'` interpolates in single-quoted strings (out of scope).

Under today's compiler 11 of 12 run after workarounds and 04 doesn't: 17 more lines in total
(184 → 201), seven expression-level dodges (`zeros<int64>`, `.get(k) ?? 0`, an assert), and
three programs that prove only inside `main`. The cost is not length; it is knowing which
workaround to reach for. Under the target, every program states only facts the input could
violate.

## Prover work items

Ranked by sites covered (David's days 1–3, my probes and dogfood programs, both corpus
sweeps) and by how often the pattern appears in AoC-style code, with cheap mechanical items
first at equal weight. Every repro fails `tools/dewy check` on master today; each was written
so a reader sees at a glance that it is safe. "Sites" counts compiler-confirmed obligation
sites plus workarounds; corpus counts are from a read-only classification, calibrated by
verifying repros: 10 of 22 ladder candidates and 7 of 33 dogfood candidates proved already
and were dropped, so the corpus G counts below are upper bounds. (W7 was merged into W4;
W18, string lengths, was dropped: they are already bounded.)

**Recommended landing order** (cost and risk, not only sites): W1, W2, W3, W9, W10, W11
(mechanical, each removes work or is a lookup); then W4, W5, W12, W8, W14 (summaries and new
term kinds, each measured on the flagship panel); then W6 (most surprising) and W13 (quantified
facts, most expensive; S1 covers its commonest case); the small items as they come up.

### W1. Top-level bindings keep their facts

- **Gap:** the entry file's top level is an implicit `main` (decided 2026-12-02), but its
  bindings are checked as module globals, and module bindings that are never reassigned lose
  the facts a `const` keeps. The same code proves inside `main` and fails at top level.
- **Repros:** `w01_toplevel_lockstep.dewy` (two arrays pushed together),
  `w01_toplevel_sorted_key.dewy` (`counts.keys.sorted(key=k=>counts[k])`, David's day 1
  line), `w01_module_binding_never_written.dewy` (`COINS = [5 10 25 100]` elements),
  `w01_module_table_inner_length.dewy` (`let [a b c] = line` over a literal table),
  `w01_const_table_keys.dewy`. Programs 03 and 05 fail at top level and pass wrapped in
  `main` (`programs/today_main/`); 12 trips on the sorted-key line.
- **Why unambiguous:** identical text proves in `main`; a binding nothing reassigns is a
  constant to any reader.
- **Work:** check the entry file's top-level statements as one function body: a binding no
  function captures is a local; one captured only for reading is a local whose facts are
  exported to readers after its last write. A module binding with no write after
  initialization proves like `const` (the "a named const proves like its literal" rule).
- **Sites:** 4 probes/programs + dogfood 18, 19 ×4, 31 ×2 (7). **Cost:** removes work
  (globals → locals); no new pass.

### W2. Annotations direct construction (A)

- **Gap:** an annotation is checked against the inferred type instead of choosing how the
  value is built.
- **Repros:** `w02_zeros_annotation.dewy` (`let g:array<int length=[n n]> = zeros(n n)` →
  float64), `w02_zeros_bool_annotation.dewy`, `w02_zeros_literal_union.dewy`
  (`zeros<0|1>(…)` → "expected NDArray<0|1>, found NDArray<int64>"),
  `w02_nested_comprehension_shaped.dewy` (David's `[loop _ in 1..size fill(0 size)]`),
  `w02_nested_literal_shaped.dewy` (`[[1 2 3] [4 5 6]]`).
- **Why unambiguous:** the annotation names the element type and shape; the constructor's
  arguments agree with it.
- **Work:** (a) infer a constructor's element parameter (`zeros`, `ones`, `fill`, `eye`,
  `rand`) from the expected type, including literal unions whose members include the
  constructor's value (0 for `zeros`, 1 for `ones`); (b) under a shaped expected type, a
  nested literal or a nested comprehension builds the n-D array and proves each row's length
  from the comprehension (D39 Q1's recommendation; this round adds evidence for it).
- **Sites:** David day 3 ×2, ladder 138:41 (`reshape([loop _ in [0..H*W) false] H W)`), 5
  probes. **Cost:** an expected-type lookup at the call; no new pass.

### W3. An array's storage invariant holds for its type

- **Gap:** "`x.data.length matches its shape`" and "`x.length.length =? 2`" are re-asked
  after returns and operations even though every array value was built by a constructor that
  established them.
- **Repros:** `w03_data_length_after_return.dewy` (David's `get_grid`: rank asserted, data
  length still unproven).
- **Why unambiguous:** no Dewy code can change `.data` without `.shape` (LANGUAGE.md: "Use
  these constructors rather than changing `shape` independently of `data`").
- **Work:** make it a type invariant of `NDArray`, as record field contracts already are
  ("every stored value is checked, every read knows it"): assumed on read, proven only where
  library code writes `.data` or `.shape` directly. A static rank, when the type has one, is
  part of the type, not a fact.
- **Sites:** David day 3 ×1, ladder ~17 (101 ×12, 08, 39 ×4). **Cost:** removes obligations.

### W4. Return and effect summaries

- **Gap:** facts the body of a helper establishes are lost at the call: a returned local's
  rank and shape, a returned record's field bounds, a returned dict's key set, a scalar
  result's range relative to the arguments, and what a method or `@` parameter call did
  (a key inserted, elements pushed). Only "returns its parameter" and declared results carry
  today.
- **Repros:** `w04_shape_through_return.dewy` (David's `get_grid`: `grid.length[0]` fails),
  `w04_result_range_mod.dewy` (`wrap = (i n) => i % n`), `w04_result_range_clamp.dewy`,
  `w04_key_set_through_return.dewy` (dice sums 2..12), `w04_returned_record_bounds.dewy`
  (a `Seat` found inside the grid), `w04_callee_inserts_key.dewy`
  (`bank.open("carol")` then `accounts["carol"]`), `w04_place_parameter_pushes.dewy`.
- **Why unambiguous:** the facts follow from the helper's body and its arguments at this
  call; a reader inlines the helper in their head.
- **Work:** per-function summary, computed on demand (only when a call site has an open
  obligation that a summary could discharge), cached by function id, O(body) once: the
  result's facts expressed in parameters and fresh symbols (`length=[h w]` with `h`, `w`
  fresh but rank 2 and storage valid), plus the facts a body leaves on `@` parameters and
  `self`. Across an exported API, the declared result type stays the contract.
  `compiler/facts_summaries.dewy` already summarizes shapes for returned parameters.
- **Sites:** David day 3 ×1 (+ his multi-value return workaround), probes ×4, dogfood ~10
  (05 ×2, 13, 16, 17, 28, 78), ladder ~6 (102:124, 104:88 ×3, 96 channel). **Cost:** a
  summary per called function with an open obligation; measure on the flagship panel.

### W5. Bool helpers and bool variables give their facts

- **Gap:** `if in_bounds(r c) grid[r c]` fails when `in_bounds` is a local lambda capturing
  `rows`/`cols` or a top-level function; so does a bool *variable* holding a condition.
- **Repros:** `w05_predicate_lambda.dewy`, `w05_predicate_function.dewy`,
  `w05_bool_variable.dewy` (`has_arg = op =? "push" or …`; `if has_arg and
  words.length not=? 2 return`), `w05_predicate_dict_membership.dewy`.
- **Why unambiguous:** the helper's body is a conjunction of comparisons over its arguments
  and captured constants.
- **Work:** extend `compiler/predicate_summaries.dewy` to captured immutable bindings and
  shape parameters, and record a bool local's defining condition as a fact on its true and
  false branches until either side is written.
- **Sites:** probes ×2, programs 04, dogfood 13:9, 29 ×2, ladder 45 ×2 (redundant guards).

### W6. Inferred preconditions for non-exported helpers

- **Gap:** `at = (r c) => digits[r c]`, `second = (xs) => xs[1]`, `get = (i) => xs[i]` fail
  in the body even when every call is in bounds.
- **Repros:** `w06_precondition_grid_helper.dewy`, `w06_precondition_1d.dewy`,
  `w06_precondition_capture.dewy`.
- **Why unambiguous, and where it isn't:** for a lambda or a non-exported function every
  caller is visible, so "the helper is safe where it is called" is a fact of the program.
  For an exported function the contract belongs to the API, and is ambiguous by design; a
  refinement on the parameter fixes it today (`xs:array<int length >? 1>`,
  `i:int64<i => 0 <=? i and i <? xs.length>`).
- **Work:** when a non-exported function's body has an obligation over its parameters and
  captures only, lift it to an inferred requires-clause, show it in hover and printed
  signatures, and check it at each call site (as a refined parameter is checked now). Error
  at a call names the helper's line that needs it. Demand-driven: only bodies with an open
  obligation get one.
- **Sites:** probes ×3, program 11; the dogfood sweep classed **46** sites "helper
  preconditions that can't be proved locally" as I. Under W6 most become call-site proofs.
  **Risk:** the most surprising item (a helper edit changes what its callers must prove), so it
  lands after the mechanical items despite its site count.

### W8. Product terms in the fact language

- **Gap:** "unsupported symbolic operation" for any product of two symbols.
- **Repros:** `w08_reshape_product.dewy` (`reshape(fill(0 rows*4) rows 4)`; David's
  `reshape(cells size size)`), `w08_scaled_division.dewy` (`v <=? top` ⇒
  `(v*255 + top//2)//top <=? 255`).
- **Why unambiguous:** `fill(0 a*b).length` is `a*b` by definition of `fill`.
- **Work:** a monomial term kind (product of symbols with a coefficient), with `fill`'s and
  comprehension lengths producing it, `reshape` and `zeros` matching it, nonnegative ×
  nonnegative ⇒ nonnegative, and `r <? h and c <? w ⇒ r*w + c <? h*w`. Not general
  nonlinear arithmetic. O(1) per term.
- **Sites:** David day 3 ×1, dogfood 06:14, 01:42, 25:22, ladder 101:44, 155 ×2.

### W9. Facts survive `… or_throw` method chains

- **Gap:** `loop w in p'input'.read_text.trim.split or_throw` loses "whitespace-split
  pieces are nonempty"; binding the text first keeps it.
- **Repro:** `w09_or_throw_chain.dewy`.
- **Why unambiguous:** the same call on the same value.
- **Work:** when a method is lifted over `T | errors` and the result unwrapped by
  `or_throw`, attach the method's result facts to the success value.
- **Sites:** program 10; David's idiom on every day.

### W10. Library result contracts

- **Gap:** library results that bound themselves don't say so.
- **Repros:** `w10_find_result_bound.dewy` (`pos = s.find(":") ?? continue; s[pos+1..]`),
  `w10_find_from_start.dewy`, `w10_split_nonempty_text.dewy` (nonempty trimmed text splits
  into at least one word),
  `w10_startswith_length.dewy` (`word.startswith("{key}=")` ⇒ `word.length >=? key.length+1`).
- **Why unambiguous:** the definitions: a found position is `<=? s.length - p.length`; a
  prefix is no longer than the text.
- **Work:** declare them as result refinements in the library (as `index_of` already
  proves), not as checker special cases: `find`, `rfind`, `find(p start)` (`>=? start`),
  `startswith`/`endswith` ⇒ length, `argv.length >=? 1`.
- **Sites:** probes ×1, dogfood 09 ×2, 23, 24, 29; ladder 107 ×2, 177, 186; argv ×4.

### W11. Constant collections

- **Gap:** facts about constant tables don't transfer.
- **Repros:** `w11_same_key_dicts.dewy` (`ch in? pairs` ⇒ `points[ch]` when both constant
  dicts have the same keys; program 09).
- **Why unambiguous:** two literal dicts with the same key set.
- **Work:** give an exact constant dict its key domain (D58's "an exact constant dictionary
  is a totaldict over its keys") and let membership in one transfer to any other with the
  same domain.
- **Sites:** program 09, probes ×1 (W1 covers the non-const table cases).

### W12. Counting facts

- **Gap:** counters and lengths bounded by iteration counts.
- **Repros:** `w12_counter_le_iterations.dewy` (`n` incremented at most once per line ⇒
  `n <=? lines.length`), `w12_counter_into_int64.dewy` (`i += 1` per character stored in an
  `int64` field), `w12_progress_axiom_length.dewy` (`total:int64 += l.length`: the decided
  counter rule "takes any proven-bounded step"), `w12_nested_constant_pushes.dewy`
  (2×2 loop pushing 2 ⇒ length 8), `w12_relational_counter.dewy`,
  `w12_bounded_step_accumulator.dewy`.
- **Why unambiguous:** the loop structure bounds the count.
- **Work:** (a) a counter written only as `+= c` (c ≥ 0 bounded) inside a loop over `xs`
  is `<=? c·xs.length` (or `<=? xs.length` when each iteration increments at most once);
  (b) apply the progress axiom to any proven-bounded step, as decided; (c) pushes inside
  nested constant-count loops multiply. Already `$no_assumed_bounds`-aware for (b).
- **Sites:** probes ×2, dogfood ~10 (26 ×3, 25, 28 ×2, 16 ×2, 18 ×2), ladder ~6 (96 ×2,
  112 ×2, r11).

### W13. Facts about every element (validation loops and collection invariants)

- **Gap:** "every row has length `cols`" after a loop that checked it; "every queued node is
  in `dist`"; "every dict value is a nonempty list"; "every `parent` entry is −1 or a valid
  index".
- **Repros:** `w13_forall_rows.dewy`, `w13_worklist_membership.dewy`,
  `w13_dict_values_nonempty.dewy`, `w13_written_element_domain.dewy`,
  `w13_lockstep_record.dewy` and `w13_lockstep_dict_queue.dewy` (two collections grown
  together; lockstep pushes of two locals already prove, W1 aside).
- **Why unambiguous:** each follows from every write to the collection; but it needs
  quantified facts, the most expensive kind.
- **Work:** element-domain facts for arrays and dict values, joined over every write
  (literal, push, store, comprehension). Rows-checked-in-a-loop is better served by S1
  (`stack`), which makes the fact a type.
- **Sites:** programs 04, dogfood ~6 (28 ×4, 09, 25), ladder ~5 (57 ×3, 05).

### W14. Shape names in signatures

- **Gap:** a signature can't name what a reader sees.
- **Repros:** `w14_dim_name_collides.dewy` (`p1 = (grid:array<int64 length=[size size]>)`
  fails with "unsupported refinement term 'size'" because a top-level `size` exists),
  `w14_refine_names_dim.dewy` (`r:int64<r => r <? h>` after `g:array<… length=[h w]>`:
  "'h' names nothing here"), `w14_shape_names_capture.dewy` (a lambda parameter
  `g:array<int length=[rows cols]>` naming captured `rows`, `cols`).
- **Why unambiguous:** each name has exactly one binding in scope, or binds a new dimension.
- **Work:** a dimension word in a parameter shape refers to the binding in scope when there
  is one (and is then checked at calls), else binds; later parameters' refinements may use
  dimensions bound earlier. Record type shape variables (ladder 101 `Activations`, ~9 sites)
  may need a spelling (`Activations<n>`): a question for David, not taken here.
- **Sites:** David day 3 ×1 (via W1's rewrite), program 05, probes ×2, ladder ~9.

### W15. Stacking proven-equal rows

- **Gap:** `[xs ; ys]` after `if xs.length =? ys.length`, or with `ys` a comprehension over
  `xs`, still demands `$runtime_checks` (diagnostics audit item 4).
- **Repro:** `w15_stacked_rows.dewy`.
- **Work:** give stacking a checked shape contract (proven when row lengths are known equal;
  otherwise `stack(…)` returns `Ragged`, S1).

### W16. Untyped initializers settled by their uses

- **Repros:** `w16_empty_literal_dict_use.dewy` (`d = []` then `d[w] = 0` with a string `w`
  is typed `array<int64>`), `w16_none_then_int.dewy` (`best = none` then `best = x`).
- **Why unambiguous:** an array can't take a string index; a binding's type covers its writes.
- **Work:** extend D13's "`[]` takes its type from context" to the first indexing or
  method use in the same scope, and give a `none`-initialized binding the union of its
  writes. Annotations fix both today. Natural extension of D13; reported, not asked.

### W17. Index arguments of type `int`

- **Gap:** an `int` index or slice bound first needs "fits int64", reported instead of the
  real bound (`w17_int_slice_conversion.dewy`: "cannot prove `min(n xs.length) >=?
  -9223372036854775808`" where the missing fact is `n >=? 0`).
- **Work:** prove the bounds obligation over `int`, then the narrowing follows from it; report
  the bound. Part of the dogfood's 24 "conversion to int64" sites.

### W19. Allocation sizes take `int`

- **Gap:** `zeros<int64>(h w)` with `h:int` and `fill(0 size*size)` need "fits int64",
  though LANGUAGE.md already gives `zeros` out-of-memory semantics for oversize shapes.
- **Repro:** `w19_zeros_int_dims.dewy`.
- **Work:** size arguments of `fill`, `zeros`, `ones`, `reshape` accept `int`; an oversize
  count is out of memory, as for `zeros`.
- **Sites:** David day 3 ×1 (`size*size <? int64.max`), probes ×1.

### Smaller items

| Item | Repro | Note |
|---|---|---|
| W20 stepped range parity: `loop i in [0, 2..n)` with `n` even ⇒ `i+1 <? n` | `w20_stepped_range_parity.dewy` | ladder 177, 186 (`.get(i+1) ?? return`) |
| W21 an asserted field equality is a fact for a later narrowing | `w21_asserted_field_equality.dewy` | ladder 11 ×2 |
| W22 element facts reach a `sorted_with` comparator, as they reach `sorted(key=…)` | `w22_comparator_element_facts.dewy` | dogfood 88 ×4 |
| W23 bit width through a shift loop (`v = v<<8 \| b` four times fits `uint32`) | `w23_loop_bit_width.dewy` | dogfood 16, 141 |

## Diagnostics

| # | Diagnostic | Repro | Fix |
|---|---|---|---|
| D1 | "unsupported symbolic operation" suggests `$runtime_assert`, which can't discharge it; the caret is on the second `size`, not `size*size` | David day 3 ([d3_nochecks.dewy](exp/d3_nochecks.dewy)) | point at the product; until W8, suggest `$runtime_checks` or `zeros<T>(r c)` |
| D2 | a `zeros` element mismatch says `NDArray<float64>` (the internal name; Dewy code has no `NDArray`) and offers nothing | `w02_zeros_annotation.dewy` | say `array<float64 length=[n n]>`; offer `zeros<int>(n n)` (until W2 makes it unnecessary) |
| D3 | `fill(-1 3 4)` answers with the game library's "there is no fill color … `circle(pos, r, rgb(1, 0, 0))`" | `d03_fill_2d_message.dewy` | in a non-game program, explain `fill(value count)` and offer `zeros<int>(3 4)` until S4 |
| D4 | an `int` slice bound reports "`min(n xs.length) >=? -9223372036854775808` for the conversion to int64" instead of the missing `n >=? 0` | `w17_int_slice_conversion.dewy` | W17 |
| D5 | unpacking a split ("unpacking requires exactly 2 elements") and ragged-row indexes offer only a guard or `$runtime_assert` | `probes/t13_split_input.dewy` | offer `split_once(…) or_throw` (S2a) and `stack(…) or_throw` (S1) |
| D6 | "fact budget exhausted" and "a predecessor lacks the required evidence" name prover internals | dogfood 26:31, 03:76 | say which fact was missing, as other obligations do |

Already fixed since David hit them: the `len(counts)` spelling (e28b93fb4) and locating the
write that invalidated a proof (d28fb0f32).

## For David

None of the work items changes surface or semantics; they implement what the design already
says (no traps, decided counter rule, "the annotation names the type"). Four things touch
spelling; recommendations are provisional and reversible:

1. **`split_once(sep)`** returning `[string string] | Missing` (S2a). Rec: yes, after a cold
   read; Rust's `split_once` and Python's `partition` are the precedents. Unblocks "this line
   has two parts" as one handled step (programs 06–08). Reversible: yes, a library addition.
2. **`[string string](parts) or_throw`** (S2b): D11's "`T(value)` gives the failure as a
   value", applied to a tuple type. Natural extension; implemented provisionally and flagged.
3. **`fill(value rows cols)`** (S4), mirroring `zeros(rows cols)`. Natural extension.
4. **Shape variables in record types** (ladder 101's `Activations` with a free `n`, W14):
   whether a record's shape names need a parameter (`Activations<n>`). Rec: defer to the
   tensors owner; not needed for AoC.

D39 Q1 and Q2 (`stack`, nested rows under a shaped type) and D58 are already open; this
round adds evidence for their recommendations: day 3's two A items are D39 Q1 exactly.

## Found along the way (out of scope)

- `p1 or_throw` (a zero-argument call without parentheses, allowed by decision) warns "write
  `p1()`: it is called for its side effect"; it fired on David's day 1 file.
- A multivalue return, `return (grid size)`, types as `never` at the call
  (`exp/d3p/multiret.dewy`): a bug against batch 11's "multivalues are ordinary values".
- `'{'` and `'}'` interpolate inside single-quoted strings, so a bracket table needs `r'}'`
  (program 09).
- `[1 2 3][4 5 6]` parses as indexing; a nested literal needs spaces between rows.
- Stale `$runtime_checks`: 16 ladder and 5 dogfood files have no remaining obligation.
- Several ladder entries (25, 108) still use `parallel_map`, `concurrent`/`spawn` and
  `parallel_update`, which batch 3 removed; their obligations are partly artifacts.
