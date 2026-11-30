# First-class facilities for compiler workarounds, round 2: accidental `int`

Provisional designs for entry 15 of
[compiler_workarounds.md](../../compiler_workarounds.md):
ordinary-looking code that silently computes in arbitrary-precision `int`
(`T_MATH_INT`). Nothing here is a question for David yet; nothing needs a new
spelling to land.

The finding that shapes everything below: **almost none of this is a typing
problem.** The decided rules give `int` in nearly every case, and `int` is the
right semantic type. The cost comes from the compiler storing `int` bindings
as tagged big integers when their range is already known to fit a machine
word, or when a decided axiom already says they can't leave one. Most of the
fix is representation, which is ours to choose.

## Summary

| # | Case (today's type) | Decided rules say | Measured cost (release, instructions, unannotated ÷ annotated) | User sites (examples + ladder) | Fix | Kind |
|---|---|---|---|---|---|---|
| A1 | Zip-loop counter: `loop i in [0..xs.length) and x in xs`, `loop i in 0.. and x in xs`, and the hidden index of `loop a in xs and b in ys` (`int`) | The same range in a plain loop already gives `int64`; the zip desugaring drops it | **18.6×** (`[0..len) and`), **5.3×** (`0.. and`) | 73 sites, 69 functions | Counter takes the range's element type; the hidden index and a `0..` counter zipped with a finite partner are bounded by its length, so `int64` | **Bug fix**, compiler-only |
| A2 | Bounded `int` bindings: `let j = xs.length - 1 - i`, `let s = if c {1} else {-1}`, `max(n - 1 0)`, `$clamp` slice temps (`int`) | `int` with range facts; LANGUAGE.md already promises "when their bounds are proven, nonescaping `int` locals can stay in machine registers" | **2.5×** (`len-1-i`), **2.0×** (`if` literals), ~1.03× (`max`, bounded loop) | 217 sites, 149 functions | Range-sized storage: a binding whose covering range fits a word is a raw word; one that fits 128 bits is two words; only an unbounded one is tagged | **Bug fix** (documented behavior not delivered), compiler-only |
| A3 | Literal-step counters: `let k = 0` then only `k += 1` / `k -= 1` (`int`) | `int` (unbounded written set) | **2.3×** count, **5×** count-down loop | 112 sites, 96 functions | Extend the decided counter-progress axiom from `int64` counters to the *storage* of `int` counters; `$no_assumed_bounds` restores the big-integer path | **Natural extension**, compiler-only; report it |
| B | Unbounded accumulators and other loop-written bindings: `let t = 0; loop x in xs {t += x}`, `let i = n - 1` then `i -= step` (`int`) | `int`, deliberately: summing words can really exceed 64 bits, and `int` promises it never silently overflows | **24×** (sum: blocks vectorization), 5× (count-down) | 251 sites, 174 functions | Keep `int`. Speculative word storage: raw register plus an overflow branch to a cold big-integer continuation. Exact semantics, near-word speed | Compiler-only; **any rule change needs David** (not recommended) |
| D | Nothing tells the user | `$no_hidden_costs` already rejects A1, A3 and B, as "allocation exceeds the contract"; it accepts A2 (no allocation is possible) though A2 is 2–2.5× slower | — | — | Name the binding, why it is `int`, and the fix-it in that diagnostic; an editor inlay hint `: int` on bindings stored as big integers; no always-on warning | Compiler and editor only |

Totals: 394 of about 1,800 functions in `examples/` and `tests/ladder` (22%)
hold at least one costly `int` local. A1 to A3 cover 220 of them with no
semantic change at all. In the compiler, hand-annotating these patterns in
25+ hot functions was the largest of three groups of cuts in `b579296f4`, a
batch that cut 1.4% of the flagship instruction count (desktop) in total.

**Inference vs representation.** The workaround entry suggests two inference
changes: "a range bounded by an `int64` length counts in `int64`" and "literals
adopt their partner's width". The first is already true outside zip loops (A1
fixes zip loops). The second is not recommended: making `int64 - 1` an `int64`
expression would give every such expression a narrowing obligation, which is
exactly how narrow types behave today (`let r = u * 2` with `u:uint8` is a
compile error; see the discovery at the end). Range-sized storage (A2) gets the
speed with no new obligations and no change to the decided rules.

**What needs David:** nothing to land A1–A3, B's speculative storage or D. A
non-failing "report hidden costs" tag would be a new spelling; it's held back
because D covers the need without one. Changing what unannotated bindings
infer would change his decision and is not proposed.

**Proposed order:** A1 (small, the biggest per-site cost) → D's message (small)
→ A2 (the most sites) → A3 → B, after measuring its bound → D's editor hint. Then
revert the `b579296f4` annotations in a branch and confirm the flagship panel is
no worse. That revert is the acceptance gate for the whole entry.

---

## 1. Where `int` comes from today

Every result below was checked with the current compiler. To read a type, I
assigned the expression to a `string` binding and read the mismatch message. To
list `int` locals, I ran a scratch build that prints every non-library local of
type `T_MATH_INT` after checking. To measure cost, I counted instructions on
release builds, comparing each function with an annotated copy.

### The rules that apply

- **`int64` arithmetic is exact, and its result is `int`.**
  `exact_int_result` (`compiler/exact_check_hooks.dewy:84`) converts any
  `T_INT` (`int64`) arithmetic result to `T_MATH_INT`. This implements the
  2026-10-22 decision: "arithmetic on `intN`/`uintN` is exact, like `int`".
- **Unannotated bindings take the covering type** (precision_inference.md,
  "Uniform precision"). Ints are ranges. A set of values that a loop or
  `+=` keeps widening has no bound, so the binding gets the base type, `int`.
- **Storage.** decisions.md says "`int`: arbitrary precision with word storage
  where proven". LANGUAGE.md says "when their bounds are proven, nonescaping
  `int` locals can stay in machine registers". Today `math_proven_word` covers
  only some node shapes (section 3).
- **Counter-progress axiom** (LANGUAGE.md, "counter-progress axiom"). By
  default, additive updates of 64-bit counters and accumulators by a bounded
  word amount are assumed not to overflow, and `$no_assumed_bounds` turns the
  assumption off. It applies only to `int64` storage today:
  `let t:int64 = 0; loop x in xs {t += x}` compiles with no check.

### Case by case

| Snippet | Type today | Why |
|---|---|---|
| `xs.length` | `int64` | declared |
| `xs.length - 1`, `b - 1`, `b * 2`, `b // 2`, `-b`, `b >> 6`, `b.abs()`, `g(b) + 1` (`b`, `g` `int64`) | `int` | `exact_int_result` |
| `let a = xs.length - 1` | `int` | covering type of an `int` expression |
| `let d = 5` | `int` | literal: `int` with range facts |
| `let k = 0; loop x in xs {k += 1}` | `int` | unbounded written set |
| `let c = true; let r = if c {1} else {2}` | `int` | literal branches |
| `if c {1} else {b}` / `if c {b} else {0}` | `int64` | the `int64` branch gives the literal its type |
| `min(b 10)` | `int64` | same |
| `max(xs.length - 1 0)`, `min(3 10)` | `int` | an `int` operand |
| `w + 1`, `w + b`, `w + xs.length`, `max(w xs.length)`, `if c {w} else {b}` (`w:int64<overflow='wrap'>`) | `int64<overflow='wrap'>` | the wrap policy wins |
| `min(w + 1 xs.length * 2)`, `max(max(w + 1 nodes.length) + 2048 …)` | `int` | `xs.length * 2` is `int`; `int` wins |
| `loop i in [0..xs.length)`, `loop i in [0..n)` (`n:int64`) | `i: int64` | range element type |
| `loop i in [0..10)` | `i: int` | literal bounds, but proven word, so no cost |
| `loop i in [1..xs.length + 1)` | `i: int` | proven word, so no cost (measured equal) |
| `loop i in [0..xs.length) and x in xs` | `i: int`, plus `$range…` and `__k…` hidden locals `int` | `desugar_loopx` types the counter `int` |
| `loop i in 0.. and x in xs` | `i: int` | open range |
| `loop a in xs and b in ys` | hidden `__k…: int` | the desugared index counter |
| `[loop i in [0..n) i + 1]`, `lazy loop x in xs {x + 1}` | `array<int>`, `generator<int>` | element covering type (not counted below: containers) |
| `to_int(s) ?? 0` | `int` | `to_int` returns `bigint \| …` (decided) |

**"Mixing `int64` with wrapping word types" is not itself a cause.** Mixing
`int64<overflow='wrap'>` with `int64` stays wrap. The compiler sites flipped to
`int` because one side was already `int` from `int64` arithmetic
(`xs.length * 2`, `n + 1` with `n:int64`). That is case A2, not a separate
rule.

### What it costs at run time

20,000 calls over a 1,000-element array, release build, instructions for the
whole program. The annotated variant (b) changes only the one binding.

| Pattern | Unannotated (a) | Annotated (b) | Ratio |
|---|---|---|---|
| zip `loop i in [0..len) and x in xs` vs plain `loop i in [0..len)` | 2,241 M | 120 M | 18.6× |
| zip `loop i in 0.. and x in xs` | 640 M | 120 M | 5.3× |
| `let i = len - 1` counting down with `i -= 1` | 701 M | 140 M | 5.0× |
| `let j = len - 1 - i` in a loop body | 540 M | 220 M | 2.5× |
| `let k = 0` … `k += 1` | 255 M | 109 M | 2.3× |
| `let s = if x >? 3 {1} else {-1}` | 429 M | 220 M | 1.9× |
| `let t = 0` … `t += x` (sum) | 621 M | 26 M | 24× (b vectorizes) |
| `let lo = max(i - 3 0)` | 820 M | 800 M | 1.03× |
| `loop i in [1..len + 1)` (int-bounded range) | 27 M | 27 M | 1.0× |

The disassembly shows where the cost goes: tag tests on every use, retains and
releases of a possibly boxed value, and calls to `__mi_compare`, `__mi_sub`,
`__mi_signed`, `__mi_words` and `__mi_add` on paths the facts already exclude.

## 2. Bugs and natural extensions (no approval needed)

### A1. Zip-loop counters

`loop i in [0..xs.length) and x in xs` gives `i` the type `int`. The same range
in a plain loop gives `int64`. The desugaring in `desugar_loopx` creates the
range object `$range…` and an index counter `__k…` as `int`, and the user
counter takes its type from them. This is unintended under the decided rules:
nothing makes a zipped counter wider than the same counter unzipped.

Design (one option; there is nothing to weigh):

- The user's counter takes the range's element type, exactly as in a plain
  loop. That is `int64` for `[0..xs.length)` or `[0..n)` with `n:int64`.
- The hidden index `__k` for `loop a in xs and b in ys` is an internal
  representation: always a word (it is below the shorter partner's length,
  at most 2^48).
- `loop i in 0.. and x in xs`: an open range zipped with a *finite* partner
  stops when the partner does, so `i < xs.length`. The counter's facts get
  that bound, and A2 then stores it as a word. Its type stays `int`, because
  `0..` is `int`; only the storage changes. Zipped with a generator, it stays
  a plain `int`, which is correct.

Cost: small (the desugaring and one fact). Gate: the zip micro-benchmark
matches the plain loop; the full suite passes.

### A2. Range-sized storage for bounded `int` bindings

LANGUAGE.md already promises word storage for nonescaping `int` locals with
proven bounds. It isn't delivered for: `let j = xs.length - 1 - i`,
`let s = if c {1} else {-1}`, `$clamp` slice temps (`$clamp_start`,
`$clamp_stop`: clamped to `[0..len]` by construction), `max(n - 1 0)`, and
`let x = a - 1` with `a` an `int64`. In each, the binding's covering range
comes from its initializer alone and is finite.

Options:

1. **Covering range decides storage (recommended).** For each `int` local,
   compute the range of every value written to it. This is the same
   flow-insensitive set the binding rule already defines, settled lazily as
   precision_inference.md does for literal unions. Fits `int64`: raw word. Fits
   128 bits (`a + b`, `a * b` of two `int64`s): two words, using the existing
   2-word exact arithmetic. Otherwise: tagged, as today. Demand-driven: only
   locals of type `T_MATH_INT` are visited, and each write's range is already a
   fact, so the cost is linear in those locals' writes.
2. **Widen `math_proven_word` shape by shape** (if-of-literals, `$clamp`
   temps, `min`/`max` of bounded operands). This is cheaper to start, but it
   is the same per-shape treadmill that produced the 369 functions in the
   first place. Not recommended except as the first step of option 1.

Correctness: storage never narrows past what facts prove, so `int` still
never overflows. A word-stored binding later written an unbounded value isn't
word-stored, because its covering range includes that write.

### A3. The counter-progress axiom covers `int` counters' storage

`let k = 0` updated only by `k += 1` / `k -= 1`, or by any literal or bounded
step (the axiom's own list: `value and 65535`, `i%7+1`, `xs.length-1`). The
decided axiom already says such a counter cannot leave 64 bits. Under it,
`let k:int64 = 0; k += 1` compiles with no check. Giving the same assumption
to the *storage* of an unannotated `int` counter is a natural extension:

- Same assumption, same scope, same opt-out: under `$no_assumed_bounds` the
  counter goes back to the big-integer path. Certifiable strictest mode is
  unaffected.
- Semantics are unchanged in any physically possible run: 2^63 increments
  can't happen.
- Limited to literal or bounded steps. Accumulators of arbitrary word values
  are case B, not A3, even though the `int64` axiom also covers them. For an
  explicit `int64` the user picked the width. For an unannotated binding they
  picked exactness, and a sum of two values near 2^62 really is wider than 64
  bits.

Report this to the coordinator as a natural extension. It is reversible and
adds no surface.

## 3. Cases the decided rules really do make `int`

### B. Unbounded accumulators and loop-written bindings

`let t = 0; loop x in xs {t += x}` (`x:int64`), `let best = dist[0]` then
`best = …` in a loop, `let i = n - 1` with a variable step. The rules
say `int`, and they are right: these can exceed 64 bits, and `int` exists so
they never silently overflow. 251 sites, 174 functions, the largest group.

Options:

1. **Speculative word storage (recommended, compiler-only, bound first).**
   Keep the binding in a raw register. Each update is `add`/`sub`/`imul`
   plus a branch on overflow to a cold continuation. The continuation boxes
   the value and finishes the loop on the big-integer path (loop versioning:
   the fast copy has no tag tests). Semantics stay exact. The fast path costs
   one predictable branch per update instead of tag tests and retains. It
   doesn't recover vectorization (the 24× sum case becomes roughly 2–3×,
   because the vectorizer would need the overflow check folded). Bound first:
   take one bench kernel and one flagship with B-heavy functions, hand-write
   the fast loop, measure. Under 3% on the flagship panel or 1.5× on the
   kernel: stop.
2. **Change the rule** (needs David; not recommended): unannotated bindings
   initialized from a literal and written only machine-word values default to
   `int64` under the counter-progress axiom. This trades `int`'s promise for
   speed, contrary to GOALS (safe by default), and makes the meaning of
   `let t = 0` depend on what is added to it later.
3. **Leave it, and tell the user** (D). With D in place, the fix for a hot
   accumulator is one annotation that states intent (`t:int64`, or
   `int64<overflow='wrap'>`), and the axiom accepts it.

Recommend 1 if its bound holds, with D in any case.

### Also decided, no change proposed

- `to_int(text)` returns `bigint | NotAnInteger | TooManyDigits`, so
  `to_int(s) ?? 0` is `int` (43 `$coalesce` temps, 9 `$propagate`). This is
  correct for a parser of arbitrary text, and range-sized storage (A2) doesn't
  apply because the value is unbounded. D's hint will point at the typed
  reader (`int64(text)`, which gives `int64 | ValidationError`) where a word is
  wanted.
- Container elements (`[loop i in [0..n) i + 1]` is `array<int>`,
  `lazy loop x in xs {x + 1}` is `generator<int>`). The element's covering
  type is `int`, and range-sized storage for elements is a whole-container
  representation choice: precision_inference.md defers inferred container
  elements. These weren't counted below (locals only). They are a follow-up
  for A2, after scalars.

## 4. Telling the user (D)

`$no_hidden_costs` already catches A1, A3 and B, at the right position (the
zip loop; the `k += 1`). Its message is "effect contract violation in 'work':
allocation exceeds the contract", which doesn't say that the cause is a
binding being `int`. It misses A2 because no allocation is possible there,
yet A2 runs 2–2.5× slower. A2 is a compiler bug, so that's the right outcome
once A2 is fixed.

Options:

1. **Better text in the existing diagnostic (recommended).** When the
   allocation comes from big-integer storage, say so: "`k` is `int`
   (arbitrary precision) because `let k = 0` is updated in this loop, so it
   may allocate when it outgrows a machine word". Then the fix-its: annotate
   `k:int64` (the counter-progress axiom covers it), add a bound, or opt out.
   No new surface.
2. **Editor inlay hint (recommended).** Show `: int` on bindings stored as
   big integers. After A1–A3 and B that's only genuinely unbounded ones. Add a
   quick fix "store as `int64`" when the facts or the axiom would accept it.
   It's informational, so not a warning. LSP only; no surface.
3. **Always-on warning: rejected.** 394 functions in ordinary example and
   ladder code would warn, most of them correctly `int` after A1–A3. That's
   noise that teaches users to annotate everything, which is what Dewy's
   inference exists to avoid.
4. **A non-failing report tag** (`$no_hidden_costs` that reports instead of
   rejecting): a new spelling, held back. Options 1 and 2 cover the need. If
   it's ever wanted, it needs the cold-read test and goes to David.

## 5. How often it happens in user code

The scratch build listed every `int` local in user code for the 330
programs in `examples/` (32) and `tests/ladder` (298). 317 check cleanly; the
13 that don't are reject tests by design. There are 1,475 distinct `int`
locals in 682 of about 1,800 top-level functions. Paired `core`/`design`
ladder files count twice.

| Category | Sites | Functions | Files | Costly? | Group |
|---|---|---|---|---|---|
| Loop over a literal range `[0..10)` | 311 | 196 | 137 | no (proven word) | — |
| Arithmetic result, never rewritten (`let h = field.height-1`) | 162 | 109 | 80 | yes, 2–2.5× | A2 |
| Accumulator, `+=` an expression | 121 | 96 | 80 | yes, up to 24× | B |
| Counter, only `+=`/`-=` a literal | 112 | 96 | 78 | yes, 2.3–5× | A3 |
| Call, field or conversion initializer | 108 | 80 | 54 | mostly `to_int`/`bigint`; decided | — |
| Explicit `:int` / `:bigint` | 107 | 75 | 41 | intentional | — |
| Parameter, pattern, other | 104 | 71 | 52 | mixed | — |
| Loop over range with an `int` bound (`[0..ROBE_RINGS - 1)`) | 90 | 61 | 53 | no (measured equal) | — |
| Literal init, other writes | 78 | 62 | 51 | yes | B |
| Zip-loop counter or hidden index | 73 | 69 | 51 | yes, 5–19× | A1 |
| `$coalesce`/`$propagate` temps (`to_int(…) ?? 0`) | 52 | 37 | 27 | decided | — |
| `$clamp` slice temps | 39 | 35 | 27 | yes | A2 |
| Element of an `int` container | 35 | 30 | 25 | decided | — |
| Arithmetic result, then rewritten | 23 | 21 | 18 | yes | B |
| `min`/`max` | 16 | 13 | 13 | small | A2 |
| Other call initializer, then rewritten | 29 | 26 | 24 | yes | B |

Costly groups by function: A1 69, A2 149, A3 96, B 174; 394 distinct functions
in all (22%). Classification is by source pattern, so it is approximate (a
"counter" whose loop is a `loop cond {}` without a bound still qualifies for
A3 under the axiom). `if c {lit} else {lit}` bindings, common in the compiler,
don't occur in this corpus. Examples: `examples/netpong.dewy:346` and
`examples/dunes.dewy:244,279` (`loop i in 0.. and …`),
`examples/reaction_model.dewy:15–16,27` (`max(1 x-radius)`,
`field.height-1`), `tests/ladder/01_word_count` (`let lines = 0`).

## 6. Recommendation

| Step | What | Kind | Approval |
|---|---|---|---|
| 1 | A1: zip counters keep the range's type; hidden index and finite-partner `0..` counters stored as words | Bug fix | none |
| 2 | D1: name the `int` binding, its cause and fix-its in the `$no_hidden_costs` allocation diagnostic | Diagnostic text | none |
| 3 | A2: covering range decides `int` local storage (word / two words / tagged), starting with literal-branch `if`, `$clamp` temps and `int64 ± bounded` | Bug fix (documented behavior) | none |
| 4 | A3: counter-progress axiom covers `int` counter storage; off under `$no_assumed_bounds` | Natural extension | none; report it |
| 5 | B1: speculative word storage for unbounded accumulators, after the bound measurement | Compiler-only optimization | none; stop if under the bar |
| 6 | D2: editor inlay hint and "store as `int64`" quick fix | Editor | none |
| — | Revert `b579296f4`'s annotations in a branch; the flagship panel must be no worse | Acceptance gate for entry 15 | — |
| — | Any change to what unannotated bindings infer (B2), a non-failing report tag (D4) | Surface/semantics | David; not proposed |

## Discoveries outside this scope

- **Narrow fixed-width arithmetic doesn't follow the decided binding rule.**
  `u + 1` with `u:uint8` has type `uint8`, as do `i32 + 1` and `u64 + 1`, and
  `let r = u * 2` is a compile error ("cannot prove exact integer result fits
  uint8"). Only `int64` promotes to `int`. Under "unannotated bindings keep
  the covering type", `r` should be `int` with range `0..510`, stored as a
  word by A2, with no error. It's the opposite symptom from entry 15 (an
  error, not a slowdown), from the same split in `exact_int_result`. A2 makes
  a uniform rule cheap: every `intN` arithmetic result is `int` with range
  facts.
- **Annotating can lose speed.** In one micro-benchmark,
  `let h = n // 2` (unannotated, `int`) ran a `[0..h)` loop in 140 M
  instructions; `let h:int64 = n // 2` took 310 M. It looks like the `int64`
  annotation drops a range fact that removes the bounds check on
  `xs[n - 1 - i]`. Worth checking; I didn't diagnose it.
