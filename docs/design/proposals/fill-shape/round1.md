# The shape argument of `fill`, `zeros` and friends (round 1)

Scratch: `~/dev/tmp/aoc/fill-shape/` (`dogfood/`, `cold/`, `probe/`, `scan.py`). Compiler
results are from master `0587672be` (2026-12-04), `tools/dewy`, on this desktop.

## Summary

**Recommendation: keep one argument per dimension, and fix what is actually broken
around it.** The evidence doesn't favour a change. The redesign is four repairs and one
extension, with no new syntax:

```dewy
let grid = fill(0 h w)                 # unchanged: value first, then one argument per dimension
let mask = zeros<int64>(h w)           # unchanged
let seen = fill(false n)               # unchanged: a 1-D count
let cube = zeros(2 3 4 5 6)            # fix 1: any rank (zeros/ones/rand/randn stop at 4 today)
let out  = zeros(img.length...)        # fix 2: copy a shape with the existing spread (fails today)
let m    = reshape(xs m.length...)     # fix 3: reshape takes dimensions only; reshape(xs [2 3]) goes
let t    = zeros(dims...)              # a run-time rank, also through spread
let g:array<0|1 length=[h w]> = zeros()   # extension (W2): an annotation supplies the element type, and the shape when the call leaves it out
```

Fix 4 is internal: each family becomes one declaration as users see it (the 1-D count
form, and a rest parameter for dimensions) instead of 4 to 8 overloads per rank. That gives
one-line errors and makes spread work.

**The new spellings:** none. `xs...` spread, rest parameters and annotation flow already
exist, and so does `f(xs...)` into a rest parameter. The only removal is
`reshape(values shape_array)`. Annotation-supplied shape (`= zeros()`, `= fill(0)`) is
semantics, not syntax: it extends W2 the way David's standing rule asks (an annotation
"must flow into the expression (element type, shape, construction)"). It is reversible.

**Why not a single shape value** (`zeros([h w])`, `fill(0 [h w])`, `zeros(img.length)`,
or `length=[h w]`):

- **Literal dimensions are the common case.** About 570 of the ~590 N-D constructor calls
  in the tree (tests, docs, examples; `scan.py`) spell the dimensions out (`zeros(h w)`, `reshape(xs 2 3)`, `fill(false n n)`).
  No site copies another array's shape with per-dimension `x.length[0] x.length[1]`.
  Inside helpers, a shaped parameter already binds the names (`g:array<bool length=[h w]>`
  gives `fill(false h w)`). A single value adds two brackets to every common call to help a
  rare one, and spread already covers that rare one.
- **Readers and writers reach for it.** David wrote `zeros(size size)` on day 3, and
  agents write `fill(0 h w)`. MATLAB, Julia, Eigen and `mdspan` take one argument per
  dimension; MATLAB and Julia accept a shape value too.
- **It matches indexing.** `grid[r c]` has one index per dimension, and `zeros(h w)` has
  one extent per dimension.
- **Cold readers read both correctly.** The variadic forms, spread included, were read
  correctly by every reader, at confidence 3 to 5. The single-value forms were read
  correctly too, but at confidence as low as 2 when they appeared beside variadic forms
  (results below).
- **The facts are the same.** The fill intrinsic already lowers `fill(v h w)` to
  `__nd_full(v [h w])`, so every proof fact is identical either way.

**Strongest counterargument.** The shape is one value everywhere else in Dewy. The type
writes `array<T length=[h w]>`, the member `grid.length` gives `[h w]`, and `reshape`
already accepts `[2 3]`. Constructors are the one place it is split into arguments. Copying
a shape then needs `...`, and that splits by rank: a 1-D `xs.length` is an `int`, so it's
`zeros(xs.length)` there and `zeros(m.length...)` for N-D. Rank-generic code
(`like = (a) => zeros(a.length...)`) breaks on 1-D input. A single value
(`zeros(a.length)`) has neither problem. If Dewy grows rank-generic tensor code, that
matters more than two brackets. If David weighs it that way, choose option S below (one
parameter named `length`, positional or named), whose plan is also sized.

## 1. Inventory

| Constructor | Declared today | Ranks | Shape value accepted? |
|---|---|---|---|
| `fill(value n…)` | compiler intrinsic (`IN.fill`); 3+ arguments lower to `__nd_full<T>(value [dims])` (`compiler/intrinsic_expressions.dewy:1157`) | any | no (`fill(0 [2 3])`: "expected int64, found array<int>") |
| `zeros(n…)`, `zeros<T>(n…)` | `lib/prelude/nd.dewy`: 8 overloads (1–4 dims × default/generic) | 1–4 | no |
| `ones` | 8 overloads | 1–4 | no |
| `rand` | 4 overloads | 1–4 | no |
| `randn` | 5 overloads (`randn()` is a scalar) | 0–4 | no |
| `eye(n)` | 1 declaration | square | n/a (stays) |
| `reshape(values n…)` | `lib/std/nd.jo:587-596`: 10 overloads (1–4 dims, or a shape array, × flat or N-D input) | 1–4, or any via the array | yes, `reshape(xs [2 3])` |
| Sloppy `lib/std/nd.jo` `zeros/ones/rand/randn` | 4–5 overloads each | 1–4 | no; Dewy programs see the prelude's versions |
| comprehension rows | `[loop _ in [0..h) fill(0 w)]` under a shaped annotation (`__nd_grid_rows`) | 2 | n/a |
| literals, `stack` | `[1 2; 3 4]`, D39 | n/a | n/a |

Internally the shape is already one value: `__nd_full(value shape)`, `__nd_zeros<T>(shape)`,
`__nd_rand(shape)`, `NDArray[data shape]`.

**What the overload family costs:**

- **Inconsistent ranks.** `fill` takes any rank, `zeros` stops at 4, and `reshape` takes any
  rank only through its array form.
- **Spread can't pick an overload.** `zeros(g.length...)` fails: "this array's length is
  not known here … call a function (with one version)". The same happens for a static-rank
  `g:array<int64 length=[h w]>` into a two-version family (`probe/s3.dewy`). Into one rest
  declaration it works (`total(g.length...)` runs; `probe/s1.dewy`).
- **Errors list overloads.** `zeros(1 2 3 4 5)` prints four signatures and "...". A type
  mismatch blames a made-up parameter: "argument 'b' expects int64<(>=? 0)>".
- **Special cases by name.** `checker_call_resolve.dewy:191` (`allocation_dimensions` for
  five names), `:802` (`numeric_fill` filters overloads by the expected type),
  `nd_contract_query.dewy:81` (fact kinds by name), and the intrinsic's own variadic
  branch. Resolution cost per call is small: candidates are filtered by arity first. The
  cost is the code and the error text, not checker time.
- **Shadowing.** A user's `zeros` replaces the whole family (prelude comment). That's
  fine, but it means the family is eight things a user can't see.

## 2. Shape as one value, against one argument per dimension

Four candidates, each judged for 1-D and N-D:

| | V: one per dimension (fixed) | S: positional shape value | L: `length=` keyword-only | A: shape from the annotation |
|---|---|---|---|---|
| 2-D | `fill(0 h w)`, `zeros(h w)` | `fill(0 [h w])`, `zeros([h w])` | `fill(0 length=[h w])` | `let g:array<int64 length=[h w]> = zeros()` |
| 1-D | `fill(false n)` | `fill(false n)` (or `[n]`) | `fill(false length=n)` | `let r:array<bool length=n> = fill(false)` |
| copy a shape | `zeros(img.length...)` | `zeros(img.length)` | `zeros(length=img.length)` | via a shaped parameter |
| run-time rank | `zeros(dims...)` | `zeros(dims)` | `zeros(length=dims)` | n/a |
| reshape | `reshape(xs h w)`, `reshape(xs m.length...)` | `reshape(xs [h w])` | `reshape(xs length=[h w])` | `let m:array<T length=[h w]> = reshape(xs)` |

A is an addition to V or S, not an alternative to them. `shape=` isn't considered: Dewy has
no `.shape` (tensors.md); `.length` is the shape. `dims=` was cold-read as a control. It read
correctly but is a new word, where `length` already matches the type and the member.

**Do `n` and `[n]` both work?**

- **V:** `fill(false n)` is 1-D, and `[n]` isn't a dimension (`zeros([n])` is an error with a
  fix-it).
- **S:** the parameter is `int64 | array<int64>`. `n` is a count, and `[n]` is a one-element
  shape, also 1-D. Types decide, so there's no ambiguity. But a 1-D count and a 1-element
  shape mean the same thing, so there are two spellings of one thing.
- **L:** making 1-D `fill(false length=n)` mandatory costs the 650 1-D call sites (358 of
  them in the compiler) a keyword for nothing. Leaving 1-D positional makes 1-D and N-D
  inconsistent. L is out.

**`fill([0 0] n)`** is n copies of the pair `[0 0]`, a 1-D array of pairs, in every
candidate. The value is always the first argument and always one element. It is never
splatted into an axis. `fill([0 0] h w)` (V) and `fill([0 0] [h w])` (S) are an h×w grid of
pairs. Cold readers hesitated here in both forms: element of pairs, or an extra axis of 2?
That's a doc line ("the value is one element, whatever its type"), not a form difference. D39
Q1's shaped-type conversion is what would turn it into h×w×2, by annotation. In S, a reader
saw `fill(0 [h w])` next to `fill([0 0] n)` and noted that only the position tells the value
from the shape. In V, `fill(0 h w)` has no bracketed argument to confuse.

**What `reshape` takes.**

- **V:** dimensions, `reshape(xs h w)`, or a spread, `reshape(xs m.length...)`. The array
  overload goes (21 test sites).
- **S:** `reshape(xs [h w])`. The per-rank overloads go (~170 sites).

**A in detail.** With an expected shaped type and no dimensions, the constructor takes the
type's extents:

- `let g:array<0|1 length=[h w]> = zeros()`
- `let out:array<bool length=[h w]> = fill(false)`
- `let m:array<float64 length=[3 3]> = randn()`

When both are given, they must agree, as today. With no expected length, `zeros()` is an
error: "zeros needs its dimensions: `zeros(h w)`, or annotate `length=`". `randn()` with no
array expected stays the scalar.

## 3. Facts

The chosen form keeps every fact proven today: V *is* today's form at each written-argument
call site.

| Fact today | Where | V (fixed) | S |
|---|---|---|---|
| each dimension `>=? 0` | parameter refinement `int64<(>=? 0)>` per overload; the intrinsic's `check_to(dim extent)` | per written argument, unchanged; for a spread, each element (see below) | per element of a literal; for a passed value, each element |
| data length = product of the shape | fact kind 17 (`__nd_full`: shape projection = the argument; data length = `fact_nd_count(shape)`), kind 106 (`reshape`: projects each element of a shape array whose length is a constant ≤ 32, else demands) | unchanged | unchanged (the same lowering) |
| `size*size` fits, else out of memory | `allocation_count_arg` per written dimension → `__dewy_allocation_count`; `__nd_count` reports out of memory | unchanged | must also apply per element of a literal shape |
| 1-D: a negative count is empty, no obligation | the 1-D overloads | kept | kept for `n`; `[n]` takes the dimension rule (an inconsistency) |

**What gets easier.** A shape passed through whole keeps all of its facts with no
arithmetic: kind 17 sets the result's shape projection to the argument itself. Today
`reshape(cells s)` with `s = a.length` already proves `c[h-1 w-1]`, as does
`reshape(cells [h w])` (`probe/f2.dewy`). `zeros(img.length...)` (V) and `zeros(img.length)`
(S) both get this. Neither form is ahead.

**One shared piece of work.** Spreading or passing `img.length` into a refined
`int64<(>=? 0)>` rest or element type fails today: "argument 'dims' has the wrong type"
(`probe/s4.dewy`, with a poor message). Both forms need "an array's shape elements are
`>=? 0`" assumed on read. That is proof-burden W3, the type invariant. A run-time `dims`
needs a validation or `$runtime_checks`, as `reshape` with an array does today ("reshape's
shape is nonnegative and its product matches the data").

**The proof-burden items.** None of them fights either form:

- **W2** (annotations direct construction) is candidate A's root. Element type from the
  annotation is W2(a). The omitted shape is the same lookup at the call, the expected
  type's extents.
- **W4** (return summaries) is orthogonal.
- **W8** (product terms): both forms let you write `zeros(size size)` instead of
  `reshape(fill(0 size*size) size size)`, which removes David's day 3 product obligation
  without W8.
- **W14** (shape names in signatures) *strengthens V*. It's how a helper names the extents
  it then passes as `zeros(h w)`.

## 4. Precedent

- **MATLAB:** `zeros(m,n)`, `zeros([m n])` and `zeros(size(A))` all work. The trap:
  `zeros(n)` is n×n. Dewy's `zeros(n)` is 1-D.
- **numpy:** one shape value, `np.zeros((m, n))`, with `np.zeros(n)` for 1-D.
  `np.full(shape, v)` puts the shape first. `np.zeros_like(a)`. Yet `a.reshape(m, n)` and
  `a.reshape((m, n))` both work.
- **Julia:** both, `zeros(m, n)` and `zeros((m, n))`. `fill(v, m, n)` and `fill(v, dims)`,
  `zeros(size(A))`.
- **Rust `ndarray`:** one shape value, `Array::zeros((m, n))`, with the rank fixed by tuple
  arity. `Array::from_elem((m, n), v)`, `Array::zeros(a.raw_dim())`.
- **C++:** `mdspan(p, m, n)` and Eigen `MatrixXd::Zero(m, n)` / `Constant(m, n, v)` take
  one argument per dimension (Eigen stops at rank 2).
- **Odin:** `make([]T, n)` is 1-D only. Fixed `[H][W]T` is zero-filled from the type.
- **Zig:** `var g: [h][w]u8 = @splat(0)` and `std.mem.zeroes([h][w]u8)` take the shape
  from the type (result location). This is precedent for A.
- **Without arrays of rank:** Python `[[0]*w for _ in range(h)]`, Go nested `make` loops,
  Rust `vec![vec![0; w]; h]`, TypeScript `Array.from({length: h}, () => Array(w).fill(0))`,
  Swift `Array(repeating: Array(repeating: 0, count: w), count: h)`.

The array languages split down the middle, and the two Dewy most resembles (MATLAB, Julia)
take one argument per dimension.

## 5. Dogfood

Fifteen programs in [`dogfood/`](dogfood/), each written in today's spelling (all 15 run:
`./tools/dewy dNN_*.dewy`). Each program's comments give its V, S and A lines. Each cell is
five grades: obvious, discoverable, concise, safe by default, complete. They compare against
the Python/numpy, Go, Rust, TypeScript and Swift spellings above. `$runtime_checks` appears
only for prover gaps unrelated to construction (noted in each file).

| # | Program | Construction | V (fixed) | S | A (on V) |
|---|---|---|---|---|---|
| 01 | Life on a torus | literal; helper's output from the signature's `h w` | 55555 | 54455 | 54555 |
| 02 | box blur | output shaped like the input | 55555 (`zeros(h w)` from the signature) | 55555 (`zeros(img.length)`) | 54555 |
| 03 | least squares | `ones(n 2)`, `eye(2)` | 55555 | 54455 | n/a |
| 04 | sieve (packed bits) | 1-D count | 55555 | 55555 | n/a |
| 05 | AoC day 3 grid | annotated square 0\|1 grid | 55555 | 54455 | 55555 |
| 06 | maze distances | `fill(-1 …)` like another grid | 55555 | 55555 | 54555 |
| 07 | tic-tac-toe | 3×3 of a mark union | 55555 | 54455 | 55555 |
| 08 | histogram | 1-D | 55555 | 55555 | n/a |
| 09 | voxels | 3-D, plus a same-shaped light map | 55555 / spread 45554 → 55555 after iteration | 54455 / 55555 | n/a |
| 10 | reshape | flat to row, column and image, and back | 55555 / spread 45554 → 55555 | 54455 | n/a |
| 11 | edit distance | `zeros<int64>(m+1 n+1)` | 55555 | 54455 | n/a |
| 12 | record with a shaped field | `Grid[rows cols zeros(rows cols)]` | 55555 | 54455 | n/a (needs sibling values) |
| 13 | run-time rank | shape read from text | 45555 (`zeros(dims...)`) | 55555 (`zeros(dims)`) | n/a |
| 14 | packed light grid (D59) | `fill(false h w)` under `packed=uint64` | 55555 | 54455 | 55555 |
| 15 | dense layer | `randn(n_out n_in)`, `zeros(n_out)` | 55555 | 54455 | n/a |

How the grades came out:

- **S's 4s** are concise (two brackets on every literal call) and discoverable. Writers
  from MATLAB and Julia type `zeros(h w)` first, as David did. A fix-it raises
  discoverability to 5. Concise stays at 4.
- **V's 4s** were the spread sites before iteration. Obvious and complete scored 4: `...`
  must be known, and a 1-D `xs.length` can't be spread.
- **Iterating V:**
  - A shaped parameter names the extents. This is the dominant case: 01, 02 and 06 needed
    no copy.
  - A fix-it on `zeros(img.length)` suggests `zeros(img.length...)`, and one on
    `zeros([h w])` suggests `zeros(h w)`.
  - On a 1-D `xs`, `zeros(xs.length...)` gets "xs.length is a count; write
    `zeros(xs.length)`".
  - After that, 09 and 10 grade 5. 13 stays 4 on obvious: a run-time-rank spread is
    unusual, but it's also rare.
- **A's 4** is discoverability: an elided argument is found by reading, not by trying. It's
  a convenience on top, not the primary form, so nothing further to iterate.
- **Against the comparison languages:** V and S both beat Go, TypeScript and Swift by a
  wide margin, and match numpy and `ndarray`. V is shorter than numpy's `np.zeros((h, w))`.
  numpy's `zeros_like(img)` is shorter than `zeros(img.length...)`, but the copy case is
  rare.

## 6. Cold read

Kit: `~/dev/tmp/naming-1107/` format. Three fresh readers per round, with different model
families and no context, given the snippets shuffled. The files are in [`cold/`](cold/).
Round 1 tested the single-value candidates; round 2 (after the brief's update) added the
variadic and spread forms, mixed with single-value controls. Round 1 gave no meaning for `.length`. Round 2 said
`img.length` is `[480 640]`, as Dewy's docs do.

| Snippet | Round | Read correctly | Confidence | Verdict |
|---|---|---|---|---|
| `fill(false n)` | 1 | 3/3 | 5/3/5 | pass |
| `fill(0 h w)` | 1, 2 | 6/6 | 4/3/4, 4/5/5 | pass |
| `zeros(h w)` | 2 | 3/3 | 4/5/4 | pass |
| `rand(2 3 4)` | 2 | 3/3 | 4/3/3 | pass |
| `reshape(xs h w)` | 2 | 3/3 | 4/4/4 | pass |
| `zeros(img.length...)` | 2 | 3/3 | 4/4/4 | pass |
| `fill(false img.length...)` | 2 | 3/3 | 4/4/5 | pass |
| `reshape(xs img.length...)` | 2 | 3/3 | 4/4/3 | pass |
| `zeros(dims...)` | 2 | 3/3 | 4/3/4 | pass |
| `zeros([h w])` | 1, 2 | 6/6 | 5/5/4, 4/4/2 | pass; beside variadic forms, one reader doubted it ("may be a type error, or a 1-D array of two zeros") |
| `fill(0 [h w])` | 1, 2 | 6/6 | 4/4/4, 4/4/2 | pass; two readers noted `[h w]` could be the array being filled |
| `zeros([n])` | 1 | 3/3 | 4/4/4 | pass |
| `rand([2 3 4])` | 1 | 3/3 | 3/4/3 | pass; two readers floated "pick one of 2, 3, 4" |
| `reshape(xs [h w])` | 1 | 3/3 | 4/4/4 | pass |
| `zeros(img.length)` (no `.length` meaning given) | 1 | 0/3 confidently; one hedged to 2-D | 2/3/2 | **fail**: `.length` reads as a count |
| `zeros(img.length)` (`.length` given) | 2 | 3/3 | 3/3/2 | pass, lowest confidence of the round: "why did line 2 need `...` if this works" |
| `fill(false img.length)` | 1 | 0/3 confidently | 3/3/2 | fail, as above |
| `fill(0 length=[h w])`, `zeros(length=[h w])`, `reshape(xs length=[h w])` | 1 | 9/9 | 4 throughout | pass; two readers: "`length` for a multi-dimensional size is a little odd" |
| `fill(0 dims=[h w])` (control) | 1 | 3/3 | 4/4/5 | pass |
| `let a:array<int64 length=[h w]> = zeros()` | 1 | 3/3 | 4/4/5 | pass |
| `let a:array<0\|1 length=[h w]> = fill(0)` | 1 | 3/3 | 4/4/5 | pass |
| `zeros[h w]` (falls out of the approved `f[…]` calls) | 1 | 3/3 | 3/3/3 | pass, but every reader flagged it as looking like indexing: don't teach it |
| `fill([0 0] n)` | 1 | 3/3 | 3/2/3 | pass, hesitant: value vs shape, or n×2 |
| `fill([0 0] h w)`, `fill([0 0] [h w])` | 1, 2 | 5/5 hedged | 2–3 | ambiguous in both forms: element pairs or a third axis; document "the value is one element" |

Read cold, every candidate spelling is understood. Mixed together in round 2, the variadic
and spread forms held confidence 3 to 5, while one reader dropped to 2 on every single-value
form (it might be "the array being filled" or "a type error"). The one failure is `.length` itself, a
decided member that needs to be taught, not a candidate. It hurts S slightly more: S's
shape-copy form *is* `zeros(img.length)`, while V's `...` signals "these are the
dimensions". Names kept: the variadic forms and spread (V), the `= zeros()` / `= fill(v)`
annotation forms (A). `length=` as a keyword passed but drew "odd" comments.

## Implementation plan (V + A, one round)

**Owned files:**

- `lib/prelude/nd.dewy`
- `lib/std/nd.jo` (only the `reshape` overloads, moved to the prelude)
- `compiler/intrinsic_expressions.dewy` (`IN.fill`)
- `compiler/checker_call_resolve.dewy` (`allocation_dimensions`, `numeric_fill`)
- `compiler/nd_contract_query.dewy` / `nd_contract_ops.dewy` (only if the spread needs a
  fact hook)
- new test files under `tests/cases/grid_constructors/`
- the LANGUAGE.md sections below

**Non-goals:**

- `eye(m n)`
- `zeros_like`
- D39 nesting
- packed construction beyond what D59 lands
- the `.shape` leak (separate fix)

**Steps:**

1. **One declaration per family.** `zeros`, `ones`, `rand` and `randn` each become
   - the 1-D count form (kept lenient: a negative count is empty), plus
   - one rest-parameter form for two or more dimensions,

   with a default and a `<T>` variant where needed (function type parameters can't take
   defaults: `<T=float64>` doesn't parse). The checker sends a spread of unknown length to
   the rest form, and normalizes a spread that turns out to be rank 1 to the 1-D
   representation. Rank is unlimited. This removes ~20 overloads.
2. **`reshape`.** It becomes `reshape(values ...dims)` for flat and N-D input. The shape
   array overloads go (`nd.jo:587, 592`), and the per-rank ones collapse.
3. **The `fill` intrinsic accepts a spread.** It lowers `fill(v xs...)` to
   `__nd_full(v xs)`, with kind 17 as now.
4. **Shape elements are nonnegative on read** (W3's narrow case). A spread of `x.length`
   discharges the rest element's `>=? 0` (`probe/s4.dewy`). Improve the "wrong type"
   message there to say which element obligation is open.
5. **A.** With an expected `array<… length=…>` and no dimensions, `zeros`, `ones`, `rand`,
   `randn`, `fill(v)` and `reshape(xs)` take the extents from the type. It's the same
   expected-type lookup as W2(a), at `checker_call_resolve.dewy:802`.
6. **Fix-its.**
   - `zeros([h w])` → `zeros(h w)` ("spread a shape value: `zeros(s...)`").
   - `zeros(m.length)` with an N-D `m` → `zeros(m.length...)`.
   - `zeros(xs.length...)` with a 1-D `xs` → `zeros(xs.length)`.
   - A wrong dimension type names its position ("dimension 2"), not a parameter `b`.
7. **Tests**, in new files:
   - `spread_shape.dewy`
   - `rank_five.dewy`
   - `annotation_shape.dewy` (plus the `.err` for a missing length)
   - `reshape_spread.dewy`
   - `fill_spread.dewy`
   - `constructor_fixits.err`

   Migrate the 21 `reshape(x [..])` sites in `tests/cases` (gpu_ieee, numeric) to spread.
   No other call site changes.
8. **LANGUAGE.md** (only these paragraphs):
   - "Numeric arrays and matrices", the constructor paragraph (`zeros(rows cols)` …, lines
     ~3414–3423): any rank, spread, and annotation-supplied shape.
   - The `>=? 0` paragraph (~3441).
   - The `reshape` paragraph (~3587): "takes one to four dimensions or a shape array"
     becomes "takes its dimensions; spread a shape with `reshape(values s...)`".
   - The Arrays paragraph's `fill` sentence (~2825): one clause, "the value is one element,
     whatever its type".
9. **Gates:** focused tests (`-k grid_constructors`, `-k nd`, `-k reshape`), the quick
   suite per commit, the full suite plus bootstrap at the end. Measure the checker on the
   flagship panel: the overload collapse should be neutral or slightly faster.

**Budget:** one round. Steps 1–3 and 6–8 are mechanical; step 4 is the only prover work;
step 5 is a lookup.

**If David chooses S instead:**

- **Declarations.** The same files. One parameter, named `length` (`int64 | array<int64>`,
  positional or named by the ordinary call rules), on `fill`, `zeros`, `ones`, `rand`,
  `randn` and `reshape`. The per-rank overloads go.
- **The intrinsic.** It takes an array argument instead of trailing dimensions.
- **Migration.** About 600 call sites, mechanical but wide:
  - `zeros` ~360
  - `reshape` ~170
  - `ones` ~30
  - `fill` N-D ~20
  - `rand`/`randn` ~8

  They are mostly in `tests/cases` and `docs/design/proposals`. Proposals are never
  rewritten, so only `tests/` and `examples/` (3 files) change.
- **Same as V.** Steps 4–6 and the LANGUAGE.md sections are the same, with the reverse
  fix-it (`zeros(h w)` → `zeros([h w])`).

## Outside this scope (for the coordinator)

- `.shape` leaks from the internal `NDArray` (`probe/p1.dewy`); being fixed separately.
- `fill(0 length=[2 3])` today says "named arguments are only allowed in calls": the
  intrinsic isn't a call. That matters for S, or for any named argument to `fill`.
- Spreading into a refined rest parameter reports "argument 'dims' has the wrong type
  (expects array<int64<refinement>>)" without naming the open obligation.
- `zeros<int64>(…)` into `array<0|1 …>` is a type mismatch while `zeros(…)` works (W2,
  known).
