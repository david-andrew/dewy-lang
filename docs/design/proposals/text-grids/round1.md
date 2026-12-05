# Text grids, round 1: loops as arguments, strings as characters, checked or returned shape errors

Scratch: `~/dev/tmp/aoc/text-grids/` (`probe/` what runs today, `cold/` two cold reads, `dogfood/q1`
`q2` `q3` the programs and grades, `notes/` the working log). Compiler results are from master
`6be2b72d0` (2026-12-05) on this desktop; decisions read from `origin/master` `5930d0394`. The
dogfood programs were written and graded on paper (workers could not run commands in this
session); I ran every `.today.dewy` variant myself (`dogfood/q*/runs.md`).

## Summary

**Q1. A loop written as an argument is a stream.** `all(loop line in lines line.length =? size)`,
`(loop line in lines line.length =? size).all`, `sum(loop o in orders o.total)` and
`(loop w in words w).join(" ")` work, build no array, and `all`/`any` stop at the first answer, as
`and`/`or` do. It is `lazy loop` without writing `lazy`, in the one place a loop's values have
nowhere else to go. Brackets keep meaning an array that runs every step. Once `all(loop x in xs P(x))`
is known true (after `$runtime_assert`, `if not ... return`), every element satisfies `P` for the
prover; today David's `$runtime_assert all([...])` proves nothing.

**Q2. A string is its characters in a dotted operator, unless an array decides.** `"#..#" .=? "#"`
gives `[true false false true]`; `names .=? "bob"` still compares each name; a `char` stays one value.
A character is a grapheme (decided); `loop c in s` binds a `char` and `s.chars` is `array<char>`, which
fixes David's `to_chars`. Text to grid is `stack(loop line in lines line.chars)`.

**Q3. Put the handler on the call.** `stack(rows) or_throw`, `stack(rows) ?? fallback` and
`reshape(xs h w) or_throw` return `ShapeMismatch` instead of failing to compile; a bare `stack(rows)`
stays proven, like `xs[i]`. The handler picks the library's second overload whether or not the
obligation is provable, so types never depend on the prover. This is David's "two overloads", chosen
by the handler he already writes (his day-3 code has `.flatten.reshape(size size) or_throw`), not by a
parameter. Calling a shaped type, `array<char length=[size size]>(rows) or_throw`, is the checked
conversion D11 already decided, for when the target shape is known.

**New spellings:** none. Every form above is existing syntax that is an error today. New semantics
for David: implicit laziness of a loop argument (Q1), strings in dotted operators (Q2), and a handler
selecting an overload (Q3). One new name, `ShapeMismatch`, tested cold. `first(loop ...)` extends
the existing `xs.first`.

**Strongest counterargument, per question.**
- Q1: one pair of brackets decides which effects run: `all(loop s in xs check(s))` stops calling
  `check` at the first false, `all([loop s in xs check(s)])` calls it for every `s`. Python has the
  same split; Dewy can warn, because it knows a body's effects.
- Q2: the same operand means different things beside different partners: `s .=? t` pairs characters,
  `s.chars .=? t` compares each character with the whole `t`. The alternative, a compile error for a
  dotted operator on text alone (pointing at `.chars`), is simpler and gives up David's line.
- Q3: `or_throw` today only forwards; here it also chooses which `stack` runs, and
  `t = stack(rows); t or_throw` doesn't compile where `stack(rows) or_throw` does (the fix-it moves
  the handler).

| | Q1 | Q2 | Q3 |
|---|---|---|---|
| Programs dogfooded | 14 | 15 | 13 |
| Marks at 5, as drafted → with the changes below | 34/70 → 54/70 | 47/70 → 57/70 (rule A with the same fixes: 56) | best rival 196/225 → 222/225 (9 comparable programs) |
| Cold read | 3/3 readers on every Q1 line | 3/3 on rule B, both rounds | `stack(rows) or_throw` 3/3 (5,5,4); `on_mismatch=` and `strict_stack` read as "panics" |

## Questions for David

### TG1 (b). A loop written as an argument runs as a stream

`all(loop line in lines line.length =? size)` passes the loop to `all` as a generator: its body runs one
step each time `all` asks, and `all` stops at the first `false`, so later steps (and their effects)
don't happen. `[loop ...]` stays an array that runs every step. Anything that takes a `generator<T>`
takes a loop this way; `all`, `any`, `sum`, `product`, `min`, `max`, `first`, `join`, `sorted`, `set`
and `stack` gain that overload.

- **Rec:** yes. It is your first instinct, Python's and Julia's spelling, and all three cold readers
  read it as lazy and short-circuiting. Your early note says the same: "loops yielding values is a
  generator (regardless of number of elements loop would return)".
- **Unblocks:** `$runtime_assert all(loop ...)`, `(loop ...).all`, sums, maxima and joins without a
  throwaway array; `any(loop n in 1.. ...)` on infinite sources.
- **Reversible:** yes. Removing it makes these calls errors again; brackets are untouched.

### TG2 (b). A string is its characters in a dotted operator, unless an array decides

`"#..#" .=? "#"` gives `[true false false true]`. With no array among the operands, a `string` works
character by character (two strings need equal lengths, proven or checked like two arrays); a `char`
stays one value. With an array among them, a string is one element: `names .=? "bob"` compares each
name.

With it come errors for the corners that would otherwise be silent: `row.chars .=? "#.#"` (each
character against a whole string), a union holding text with no array beside it, `f.(s)` over text
alone, and `stack` of strings; each error names the fix.

- **Rec:** yes. Your expectation, your old `__vectorize__` sketch (it loops over the left operand, which
  for text is its characters), and 3/3 cold readers on every case in two rounds. Alternative: text is
  always one value and a dotted operator on text alone is an error pointing at `s.chars .=? "#"` (Julia;
  MATLAB's `"..."` strings). It scored the same in the dogfood (56 vs 57 of 70) and is the safer bet if
  you want to keep the choice open: going from it to this one later only gives meaning to errors, while
  the reverse breaks programs.
- **Unblocks:** masks and character comparisons straight from text: `stack(loop l in lines l .=? '#')`,
  Hamming distance `sum(a .not=? b)`.
- **Reversible:** only toward the alternative by breaking programs (see above); today's silent `false`
  goes either way.

### TG3 (b). A handler on the call returns the shape failure

`stack(rows) or_throw` gives the caller a `ShapeMismatch` when rows differ, and `stack(rows) ?? g`
defaults; `reshape(xs h w) or_throw` likewise. Without a handler, `stack(rows)` must be proven, as
today. The library writes the two overloads; `or_throw`, `??`, `??<E>` and `?? return` written directly
on the call choose the fallible one, always, so a type never depends on what the prover managed. If
you take this, `max(xs) ?? 0` (Swift's spelling, D50's case) and D31 Q6's `strict_` twins could use the
same rule later; not proposed here.

- **Rec:** yes. Your spelling (`.reshape(size size) or_throw`), the cold readers' (3/3 at 5, 5, 4), and
  the dogfood winner (209/225 alone, 222 beside the type call). Rejected: a parameter
  (`on_mismatch='error'`, 2/3 readers took it for a panic), twins (`strict_stack`, 2/3 "panics";
  `try_stack`), a call-site metatag, an annotation that admits the failure (worst in the dogfood), and
  "prove it if you can, else the result includes the failure" (a type that changes as the prover
  improves).
- **Unblocks:** reading any rectangle from text in one line; `reshape` of run-time dimensions; your
  day-3 attempt as written.
- **Reversible:** yes; it only gives meaning to calls that are compile errors today.

Name tested cold: `ShapeMismatch` (2 of 3 readers took it to cover unequal rows, a wrong row length and
a wrong row count, at confidence 4; `Ragged` and `RaggedRows` read as unequal rows only,
`DimensionMismatch`, Julia's name, missed unequal rows).

---

## Q1. A loop as an argument

### What a loop produces today

| Position | Today |
|---|---|
| statement | runs; its values go to the enclosing sink |
| `[loop ...]` | an array; every step runs |
| `lazy loop ...` | a `generator<T>`; no reduction takes one (`no version of 'all' takes (generator<bool>)`) |
| argument `all(loop ...)`, receiver `(loop ...).all`, binding `x = loop ...` | "Dewy does not yet support a loop used as a value" |

`all`/`any`/`sum`/`min`/`max` take arrays (`max(3 5 7)` also works; `all(true false)` and `sum(1 2 3)`
don't); `xs.all(f)` takes a predicate; `join` is a method of `array<string>`. Decided rules in play:
"A loop expresses its body's values"; values of varying count are taken "only by a collector or an
unpacking" (multi_expressions.md); "No loop shorthand: write `lazy loop i in xs i^2`" (batch 11).

The workaround is worse than it looks: `$runtime_assert all([loop l in lines l.length =? size])`
gives the prover nothing. With run-time `lines`, a following shaped ascription still fails "cannot
prove ... each comprehension row has length size" (probe `q3d`, `q3e`), while the hand-written
`loop l in lines if l.length not=? size return ...` proves it (`q3f`). The diagnostic's suggestion,
`$runtime_assert each comprehension row has length size`, isn't Dewy.

What already works: a function taking `generator<bool>` written in Dewy short-circuits, terminates on
`1..`, and skips the remaining effects (probe `x1`: `all_g(lazy loop ...)` prints two of three
"checking" lines). The library half of the design is ordinary code.

### Peers

| Language | Spelling | Storage | Stops early |
|---|---|---|---|
| Python | `all(len(l) == size for l in lines)` | none (generator expression, its parentheses dropped as a sole argument) | yes |
| Julia | `all(length(l) == size for l in lines)` | none | yes |
| Rust | `lines.iter().all(\|l\| l.len() == size)` | none | yes |
| Swift | `lines.allSatisfy { $0.count == size }` | none | yes |
| TypeScript | `lines.every(l => l.length === size)` | none | yes |
| Go | `for` with an early `return false` | none | yes |

### The design

```dewy
$runtime_assert all(loop line in lines line.length =? size)   # no array; stops at the first false
(loop line in lines line.length =? size).all                  # the same call
total  = sum(loop o in orders o.total)
widest = max(loop w in words w.length default=0)              # D50's default=, if taken
title  = (loop w in words w.capitalized).join(" ")
key    = first(loop n in 1.. if valid(door n) n)              # an infinite source needs no default
bytes  = sum(loop f in fields int(f[4])) or_throw             # the first bad field ends the sum
sorted_totals = sorted(loop e in elves sum(e))
rows   = [loop line in lines line.chars]                      # brackets: an array, every step runs
```

1. Values of varying count fit a `generator<T>` parameter. A loop written directly as an argument,
   or parenthesized as a method's receiver, is passed as a generator, exactly as `lazy loop` would be.
   A call whose count varies (`squares(3)`) fits too: it runs first, as every call does. An array
   fits a `generator<T>` parameter by yielding its elements, so a program's own stream helper takes
   arrays as `sum` does.
2. `all`, `any`, `sum`, `product`, `min`, `max`, `first`, `join`, `sorted`, `set` and `stack` take a
   generator as well as an array. `all` stops at the first `false`, `any` at the first `true`, `first`
   at the first value.
3. Failures travel in the stream, as the generator rules already say: a reduction over
   `generator<T | E>` gives its result or the first `E` (`sum(loop f in fields int(f[4])) or_throw`).
   `or_throw` inside the loop ends the stream with that failure, which the reduction returns.
   `return` and `break` out of the enclosing function from inside a loop argument are errors: the body
   runs inside the callee. (The dogfood suggested allowing them when the callee is a library reduction,
   which is inlined anyway; that splits library and user callees, so it isn't proposed.)
4. Without `default=`, `min`, `max` and `first` need a nonempty stream, the obligation `max(xs)` has
   today. A loop with no filter over a proven-nonempty source proves it; an unbounded source with no
   `break` (`1..`) can only end by yielding, so `first` needs nothing.
5. The loop runs to the closing parenthesis; a top-level `name=` starts a keyword argument. A further
   positional argument is a parse error with the fix-it `f((loop ...) x)`, never two values per step.
6. A parameter of type `array<T>` doesn't take a bare loop: "this loop is a stream; collect it with
   `[loop ...]`". The fix-it "declare the parameter `generator<T>`" appears only when the callee uses
   the parameter as a single loop source.
7. Once `all(loop x in xs P(x))` is known true (after `$runtime_assert`, `$assert`,
   `if not all(...) return/break/continue`, or inside `if all(...) {...}`), every element of `xs` as it
   is then satisfies `P`: the fact the hand-written validation loop gives today
   (`fact_validated_close`). The bracketed form and `xs.all(x => P(x))` give it too. It reaches fields of
   record elements (`t.pixels.length =? 256`, which the validation loop doesn't today: `dogfood/q1`
   program 11) and constant elements (`all(loop k in REQUIRED k in? fields)` proves `fields["byr"]`).
8. Diagnostics: a bare loop whose body has visible effects (printing, I/O, `@` writes) passed to
   `all`, `any` or `first` warns that later steps may not run; `lazy loop` says it is meant and silences
   it, brackets run every step. A failed `$runtime_assert all(...)` reports the step and the false
   conjunct with its values (`step 2: t.h =? 16 is false (t.h = 8)`), not the whole element.

Short-circuiting is the semantics, not an optimization: the program can see it (effects, infinite
sources), and every peer and every cold reader expects it.

Rejected: **fusion only** (keep `all([loop ...])`, compile it without the array): no storage, but
every step still runs, infinite sources hang, and David's form stays an error. **A rest parameter**
(`all(...flags:bool)`, so the loop's values become arguments, matching how `f(pair())` spreads):
consistent with multivalues but eager, so `any(loop n in 1.. ...)` never ends. **Bare loop = `[loop ...]`**:
breaks substitution (`f(1 2 3)` vs `f([1 2 3])`). **`all(lazy loop ...)`**: works with only the
library half, but David dislikes it, and in argument position the `lazy` says nothing a reader
doesn't already assume (cold read, part 3).

### Dogfood

14 programs, `dogfood/q1/`. Grades: obvious, discoverable, concise, safe by default, complete.

| # | Program | Drafted | With changes | What changed it |
|---|---|---|---|---|
| 01 | sonar sweep: count rises, window sums | 44454 | 55455 | counting is `sum` of bools (no `count` added) |
| 02 | calorie counting: `max(... sum(...) default=0)`, top three | 54555 | 55555 | `sorted` takes a stream |
| 03 | door code: expensive body over `1..` | 54352 | 55555 | `first(loop ...)` |
| 04 | config validator whose checks print | 33535 | 44545 | effects warning; one pair of brackets still carries meaning (inherent) |
| 05 | day 3: guard, `stack`, shaped grid | 54554 | 54554 | `if not all(...)` can't name the bad line; the guard loop stays the located form |
| 06 | seat map: the all() fact proves `rows[y][x]` | 34435 | 44455 | a cross product written as `y in ... and x in ...` zips (outside this design; reported) |
| 07 | own `average(xs:array<float64>)` given a loop | 45453 | 55455 | targeted fix-it; arrays fit `generator<T>` |
| 08 | CSV column width, `(loop ...).join(", ")` | 54555 | 54555 | some will try `join(loop ... sep=", ")` |
| 09 | access log: `set`, `sum`, `any` with parsing | 34352 | 55555 | failures flow through the stream |
| 10 | arena: filtered `min` with default, unfiltered `max` | 44454 | 55455 | nonempty rule |
| 11 | sprite atlas: assert, then unchecked pixel reads | 55554 | 55555 | conjunct and values in the failure |
| 12 | parsing edges: keyword rule, lambda in body | 44545 | 44555 | a body followed by another argument is an error |
| 13 | tile map: `stack`, border `all`, find the player | 54553 | 54555 | `first` |
| 14 | passports: all() proves dictionary keys | 54555 | 54555 | depends on the prover reaching constant elements |

The 4s left are outside this design (located error messages, `and` zipping ranges), or the inherent
cost of brackets carrying meaning, which the warning reduces and Python shares. Peers: Python is as
short everywhere except where it needs `next(...)` for `first`; Rust and Swift need closures; Go needs
a loop per question. Proving the fact afterwards (05, 06, 11, 14) is something none of them can do.

### Cold read

Part 3 of round 1 (`cold/result.md`): `all(loop ...)` read as no array and stopping at the first false
by 3/3; the infinite `any` terminates (3/3); the printing body stops at the first mismatch (3/3);
`all([loop ...])` builds an array (3/3) and runs every step (2/3).

### Implementation plan (one round)

1. Reader (`compiler/dewy_reader.dewy`, `rd_dc_loop_value` and the argument path): a `loop` as a call
   argument or a parenthesized receiver reads as the `lazy` loop node; the body ends at `)` or a
   top-level `name=`; a further positional is a parse error with the fix-it.
2. Checker: a lazy-loop argument is `generator<T>`; prefer a generator overload over an array one; an
   array argument fits a generator parameter; the targeted `array<T>` error; `return`/`break` inside is
   an error.
3. Library (prelude): generator overloads of `all any sum product min max first join sorted set`, as
   loops with early exits (probe `x1` is the shape), forwarding `E`; the nonempty obligation.
4. Lowering: a fresh lazy-loop argument consumed by one of these is inlined and fused (the existing
   "local non-escaping generator pipelines fuse" path), so `all(loop ...)` allocates nothing; a test
   under `$no_hidden_costs` holds it.
5. Prover (`compiler/facts_elements.dewy`): at an `all(...)` whose truth is asserted or guarded, add the
   per-element projections `fact_validated_close` adds for the validation loop, plus record fields of
   elements. Demand-driven (only at an asserted or guarded `all`), O(incident rows) as today; measure on
   the flagship panel.
6. Diagnostics: the effects warning; the assertion's step/conjunct message; replace the non-Dewy help
   `$runtime_assert each comprehension row has length size` with `$runtime_assert all(loop r in rows r.length =? n)`.
7. Tests: `tests/cases/loop_argument/` (one file per rule).
8. LANGUAGE.md: "Loops, text and optional values" (the paragraph "A loop expresses its body's values"),
   "Generators" (a loop argument is lazy), "Records and collections" (the `any`/`all` paragraph), and
   the `$runtime_assert` paragraph (the fact).

---

## Q2. Strings as characters

### What happens today

- `"#..#" .=? "#"` prints `false`: dotted operators treat a string as one value, silently.
- A character is a grapheme (decided: "graphemes as the default `chars`"; LANGUAGE.md: "String length,
  indexing, slicing and iteration use extended grapheme clusters"). `char` = `string<length=1>` is
  decided today but not on master.
- `s.chars` exists and keeps its length fact (`s.chars.length =? s.length` is proven);
  `s.chars .=? "#"` gives `[true false false true]`.
- `loop c in s` binds a `string`, so `let x:string<length=?1> = c` fails "cannot prove `c.length <=? 1`"
  (probe `t6`): David's `to_chars` complaint.
- `s as array<char>` and `s as array<uint32>` don't exist. The old reference lists them: "Explicit
  array views expose lower-level representations: `array<uint8>` contains UTF-8 code units;
  `array<uint32>` contains Unicode scalar values; `array<grapheme>` contains grapheme values", and
  "`char` is an alias for the same semantic type".
- No `stack`; today a grid is a shaped ascription of a comprehension after a validation loop
  (`probe/w1.dewy` runs the strict day-3 read that way).

Peers: Swift's `String` is a collection of grapheme `Character`s (`s.map { $0 == "#" }`); Python, Go,
Rust and TypeScript iterate code points or bytes; Julia broadcasts a string as one value
(`collect(s) .== '#'`); MATLAB broadcasts `'...'` char arrays per character but `"..."` string scalars as
one value. David's old `__vectorize__` sketch (discussion_points.md) is
`default = <T U V>(lhs:T op:(T U):>V rhs:U):>V[] => [loop i in lhs op(i rhs)]`: it loops over the left
operand, which for text means its characters.

### The design

```dewy
"#..#" .=? '#'                     # [true false false true]: a string alone is its characters
guess .=? answer                   # per character; the lengths are an obligation (proven by string<length=5>)
names .=? "bob"                    # an array decides: one bool per name
c .=? '#'                          # c:char is one value: a bool
loop j in 0.. and c in line ...    # c:char
walls = stack(loop line in lines line .=? '#')     # array<bool length=[n w]>
chars = stack(loop line in lines line.chars)       # array<char length=[n w]>
```

1. With no array among its operands, a dotted operator works on each `string` operand character by
   character; a `char` stays one value. Two strings need equal lengths, proven or checked like two
   arrays. Whether an operand is a `char` comes from its type as written or inferred, never from a fact
   (`if t.length =? 1` doesn't turn `t` into a `char`), so a guard never changes a result's rank.
2. With an array among the operands, a string is one element (`names .=? "bob"`).
3. A dotted `=?` or `not=?` between `char` elements and a string that isn't one grapheme is a compile
   error with fix-its `t.chars` (pair the characters) and `char(t) or_throw` (one character):
   `row.chars .=? "#.#"` would otherwise compare each character with the whole string and be silently
   all false.
4. With no array operand, an operand whose type is a union holding text (`d.get(k) .=? '#'`) is an
   error: narrow it first. A function broadcast over text alone, `f.(s)`, is an error for now (fix-its
   `f(s)`, `f.(s.chars)`): `int.(line)` and `printl.(s)` per character are traps. `stack` of strings is an
   error with the fix-it `line.chars`.
5. When two strings' lengths can't be proven equal, the message leads with the likely slip:
   "`=?` compares two strings as one value", then the per-character fixes.
6. A character is a grapheme; `loop c in s` binds a `char`; `s[i]` is a `char` (`s.get(i)` a `char?`);
   `s.chars` is `array<char>` with `s.length` elements; `s as array<char>` is the same value (the
   reference's view; teach `.chars`). Characters compare exactly, with no normalization (`'é'` and
   `'e'` + U+0301 differ), as Python, Rust and Go do; a normalizing member is a later name.
7. Text to grid: `stack(loop line in lines line.chars)`, with Q1's guard or Q3's handler for the rows'
   lengths.

The day-3 read, strict and trusting (`dogfood/q2` 01 and 02):

```dewy
# strict: only '#' and '.', reported with the position; square
main = () => {
    lines = p'input'.read_text.lines or_throw
    size = lines.length
    loop i in 0.. and line in lines {
        if line.length not=? size return error"line {i} has {line.length} characters; expected {size}"
        loop j in 0.. and c in line                                   # c:char
            if c isnt? '#' | '.' return error"unexpected `{c}` at [{i}, {j}]: expected `#` or `.`"
    }
    walls = stack(loop line in lines line .=? '#')                    # array<bool length=[size size]>, proven
    p1(walls) or_throw;
    p2(walls) or_throw;
}

# trusting: stop if it isn't square; anything but '#' is floor
main = () => {
    lines = p'input'.read_text.lines or_throw
    $runtime_assert all(loop line in lines line.length =? lines.length)
    walls = stack(loop line in lines line .=? '#')
    p1(walls) or_throw;
    p2(walls) or_throw;
}
```

`p1`/`p2` take `walls:array<bool length=[n n]>` and test `walls[r c]` where David wrote
`grid[r c] =? 1`; the `$runtime_assert i <? grid.shape[0]` he complained about goes away, since
the shape is in the type. (A `0|1` grid would need mask assignment, `grid[walls] = 1`, which doesn't
exist yet: outside this round.)

Rejected: **text is always one value, and a dotted operator on text alone is a compile error** pointing
at `.chars` (rule A). With rule 3 added it scores the same (56 vs 57 of 70) and is simpler: no rank that
depends on `char` versus `string`, no generic flip. It loses David's line and the cold readers' reading,
and in the AoC 2020 day 2 slip (`letter = "a:"`) its `.chars` form is silently wrong where B's
character compare is a loud length error. **Reversibility favours A:** moving from A to B later only
gives meaning to errors; B to A breaks programs. If David wants to keep the door open, take A with rule
3 now. Also rejected: a conversion spelled `array<char>(s)` (a type call is a checked conversion; this
one can't fail).

Left as documented behaviour: in generic code, `matching = <T>(a:T b:T) => a .=? b` gives a `bool`
for `char` or `int` and an `array<bool>` for `string`; loud at the caller, inherent to B.

### Dogfood

15 programs, `dogfood/q2/` (01b excluded from the totals, its 4s being D58's). B as specified, B with
rules 3 to 5 (the design above), A (text one value, error on text alone), A with rule 3.

| # | Program | B | Design | A | A + rule 3 |
|---|---|---|---|---|---|
| 01 | day 3 strict, position reported, checked square | 55555 | 55555 | 55555 | 55555 |
| 02 | day 3 trusting: `stack(loop line in lines line .=? '#')` | 55555 | 55555 | 54555 | 54555 |
| 03 | RSVP: `names .=? "bob"`, slip `name .=? "bob"` | 54455 | 55455 | 54455 | 55455 |
| 04 | box IDs (AoC 2018 d2): Hamming distance | 55545 | 55555 | 54545 | 54555 |
| 05 | Unicode names: graphemes, byte limits, flags | 54453 | 54454 | 54453 | 54454 |
| 06 | roguelike: positions of `@`, `$`, `D` | 54444 | 54454 | 54444 | 54454 |
| 07 | password policy (AoC 2020 d2) | 54555 | 55555 | 55545 | 55555 |
| 08 | DNA: GC content, reverse complement | 54554 | 55555 | 55554 | 55555 |
| 09 | Wordle: `string<length=5>` makes `guess .=? answer` proven | 55555 | 55555 | 54555 | 54555 |
| 10 | log levels: `levels .=? "ERROR"` | 53455 | 55455 | 54455 | 55455 |
| 11 | generic helpers over text | 45555 | 45555 | 55533 | 55555 |
| 12 | glyph sheet: blank columns, row broadcast | 35535 | 45555 | 55535 | 55555 |
| 13 | XMAS word search (AoC 2024 d4) | 55455 | 55455 | 55455 | 55455 |
| 14 | config tile map written to hit B's edges | 23524 | 44555 | 44424 | 54455 |
| | **5s of 70** | 47 | 57 | 44 | 56 |

The 4s left: counting trues and `and` between masks (03, 06, 10: a `count` reduction and dotted `and`
on bools are outside this round), byte length spelled `(s as array<uint8>).length` (05), generic code
over text (11), `char` versus `string` rank (14). Peers: Swift matches Dewy on graphemes; Python, Go,
Rust and TypeScript get flags and accents wrong by default, and Python's and Rust's Hamming distance
silently truncates on unequal lengths where Dewy's is an obligation (04). Today-variants that ran:
02 (trusting grid via comprehension), 03, 04, 05 and 11 (`dogfood/q2/runs.md`).

### Cold read

Round 1: `"#..#" .=? "#"` read as per character by all three (two added "or a compile error"; nobody
expected today's single `false`); `names .=? "bob"` per name (3/3); `.chars .=? "#"` and
`as array<char>` (3/3). Round 2 tested rule B directly: `c .=? '#'` one bool, `s .=? '#'` per
character, `s .=? t` per character with lengths to prove, `names .=? s` per name: 3/3 on every line.

### Implementation plan (one round)

Assumes `char` (decided today) lands first.

1. String iteration, `s[i]`, `s.get(i)` give `char`; `s.chars` returns `array<char>` keeping its length
   fact (prelude, `lib/std/graphemes.jo` / the `chars` member).
2. Dotted operators (`compiler/binary_operator_checks.dewy` and the broadcast lowering): with no
   array operand, `string` operands become their grapheme sequence (streamed, no copy), the result
   having `s.length` elements (so `stack(loop l in lines l .=? '#')` is proven after the length guard);
   the length obligation for two strings; rules 3 to 5 as diagnostics.
3. `s as array<char>` (`compiler/checker_cast.dewy`), equal to `.chars`.
4. `stack` (shared with Q3), rejecting string rows.
5. Internal, measured on a 141×141 grid kernel: an "all single-byte graphemes" flag so `s[i]` is O(1)
   for ASCII text, and one byte per cell for an ASCII `array<char>`.
6. Tests: `tests/cases/text_broadcast/`, `tests/cases/char_iteration/`.
7. LANGUAGE.md: the text section ("String length, indexing, slicing and iteration use extended
   grapheme clusters", and the `text.chars` sentence) and the dotted-operator paragraph in "Numeric
   arrays and matrices".

---

## Q3. A shape you can't prove

### What exists for "proof or value"

| Mechanism | Example | What the caller writes |
|---|---|---|
| obligation, compile error with fix-its | `xs[i]`, `reshape(xs h w)`, shaped ascription | a guard, `$runtime_assert`, or `$runtime_checks` (panic) |
| sibling member returning a value | `xs.get(i)` gives `T \| none` | another name per operation |
| prefix twin (D31 Q6, open) | `strict_today` gives `Date \| AmbiguousToday \| UnknownToday` | another name; `strict_add` read cold as overflow checking |
| a parameter removing the obligation (D50, open) | `max(xs default=0)` | the fallback |
| a type called as a function (D11, decided 2026-11-07) | `Action(s)`, `Sku(text)`, `int(text)` give `T \| ValidationError` | "`let a:Action = s` and `s as Action` require proof; narrowing never panics at run time, and `Action(s)` returns the failure as a value" |
| call-site metatag | `xs[$clamp a..b)` | changes what the obligation means |
| handlers | `or_throw`, `??`, `??<E>` | operate on values; `5 or_throw` is accepted, `x ?? 0` on a non-optional is an error (probes `u1`, `u2`) |

Today: a guard `if w*h not=? pixels.length return ...` proves run-time `reshape` (`dogfood/q3`
04 ran: `60`); the validation loop proves the shaped ascription; `$runtime_checks` panics "expected row
1 to have length 3, found 2"; `stack` and the array type call don't exist (`array<int length=3>(xs)`
doesn't parse); unbound names in a result type already work
(`:> array<bool length=[h w]> | error`, probe `y1`). Peers: NumPy raises `ValueError` (and before 1.24
silently built an object array); Julia's `stack` throws `DimensionMismatch`; Rust ndarray returns
`Result<_, ShapeError>` from `from_shape_vec` and `stack`; Swift and Go check by hand.

### The design

```dewy
grid = stack(loop line in lines line.chars) or_throw    # rows that differ: ShapeMismatch to the caller
grid = stack(rows) ?? fallback                           # or a default
img  = reshape(pixels h w) or_throw                      # h*w must equal pixels.length
grid = stack(rows)                                       # no handler: proven, as xs[i] is
if not all(loop r in rows r.length =? w) return BadInput[...]
grid = stack(rows)                                       # proven by the guard
chars = array<char length=[size size]>(loop line in lines line.chars) or_throw   # known target shape (D11)
```

1. A library operation whose obligation can be checked declares a second overload returning
   `T | ShapeMismatch` with the same parameters. This round: `stack` and `reshape`.
2. `or_throw`, `or_throw<E>`, `??`, `??<E>` and `?? return/break/continue` written directly on the call
   pick it, always, provable or not. Nothing else does: not an annotation, not a `return`
   (`stack(rows) or_throw` inside a function already forwards to its result).
3. Anywhere else the proven overload is used; an unproven obligation is a compile error, with fix-its
   in this order: add `or_throw`; check first with `all(loop ...)`; the type call when a target shape is
   in view; `$runtime_assert`.
4. The handler reaches only the call whose value it receives: `sum(stack(rows)) or_throw` uses the
   proven `stack`, and the fix-it moves the handler (`sum(stack(rows) or_throw)`). It doesn't reach
   `xs[i]` or `x as uint8`; those keep their fix-its (`xs.get(i)`, `uint8(x)`).
5. A handler on a call that is proven anyway still picks the fallible overload (the type can't depend
   on the prover); a hint says the `or_throw` can't fire.
6. `ShapeMismatch` is a kind of `ValidationError` with `.index` (where the first differing row sits;
   none for a wrong count), `.axis`, `.expected`, `.found`, and no element data in its message:
   `ShapeMismatch: row 4 has 9 elements; the rows before it have 10`.
7. `stack` of nothing is 0×0, or 0×w when every row is known to have length w.
8. The type call of a shaped array (decided by D11, implemented here only if the round has room)
   checks the row count and each row length, from nested rows, a stream of rows or an array of the same
   rank; a flat array to a 2-D type is a compile error pointing at `reshape`.
9. A lint: `rows.flatten.reshape(h w)` checks only the total, so rows of 9 and 11 pass for a 10×10
   grid (David's day-3 route; Rust's `from_shape_vec` has the same hole). It warns and offers `stack`.

### Dogfood

13 programs, `dogfood/q3/`, each with the key line in every candidate: P (the type call alone), A
(`on_mismatch=`), B (`strict_stack`), C (always-fallible `stack(rows) or_throw` returning `| Ragged`), D
(annotation), H (this design).

| Candidate | Total over the 9 programs every candidate can express (max 225) |
|---|---|
| P type call only | 193 |
| A parameter | 171 |
| B twin | 178 |
| C always fallible | 196 |
| D annotation | 156 |
| H handler picks | 209 |
| H + type call + the changes above | 222 |

| # | Program | P | H + type call |
|---|---|---|---|
| 01 | day 3, square grid | 54555 | 55555 |
| 02 | CSV, width from the header | 44354 | 55555 |
| 03 | any rectangle (AoC loader) | 23254 | 55555 |
| 04 | PGM image, run-time w×h | 54455 | 55555 |
| 05 | stack 2-D frames into `[t h w]` | 34355 | 55555 |
| 06 | `LxWxH` lines into three ints | 43454 | 54555 |
| 07 | library returns `Level \| ShapeMismatch` | 55555 | 55555 |
| 08 | map in the source, proven while compiling | 55555 | 55555 |
| 09 | sudoku board, nested conversion | 54555 | 54555 |
| 10 | skip malformed log rows, stack the rest | 33355 | 55555 (prover: a filtered comprehension gives "every element: P") |
| 11 | pad ragged rows to the widest | 33355 | 55555 (prover: `max` bound, `pad_end` length) |
| 12 | throwaway transpose script | 23254 | 55555 |
| 13 | kernel that may be 3×3 or 5×5 | 43354 | 44455 |

The type call alone can't say "some rectangle": programs 03, 05 and 12 need an emptiness check and
`rows[0].length` before it. H fills exactly that hole; the type call stays best where the shape is
known (07: `Level(...)` gives `[12 16]`, not `[h w]`). C taxes proven calls with a dead error
(08); A, B and D never win a program. Left below 5: 06 (Python's `l, w, h = map(int, ...)` converts
elements; element conversion in the type call is a later question), 09 (calling a type alias is learned
from the fix-it), 13 (two allowed shapes; `is?` with a shaped type would help).

### Cold read

Round 1 (`cold/result.md`, part 1): `stack(rows) or_throw` C (returns a failure) at 5, 5, 4;
`array<...>(rows) or_throw` the same; plain `stack(rows)` was read as fallible (the compile error's
first fix-it is that `or_throw`); `on_mismatch='error'` and `strict_stack` read as panicking by two of
three. Round 2: `?? empty_grid`, `reshape(...) or_throw` and `stack(frames) or_throw` 3/3; the guard
then `stack` compiles (3/3); `sum(stack(rows)) or_throw` doesn't cover `stack` (2/3). Part 2: the
failure names (summary, TG3).

### Implementation plan (one round)

1. Overload resolution (`compiler/checker_call_resolve.dewy`): a call whose value goes straight into
   `or_throw`/`??`/`??<E>` prefers, among otherwise equal overloads, the one whose result adds a failure;
   any other context prefers the one without. O(1) per call: one flag from the parent node.
2. Library: `stack` (array or stream of rows, N-D frames included; the proven form's obligation is
   "every row has the first row's shape") and the fallible twins of `stack` and `reshape`;
   `ShapeMismatch` with its fields.
3. Diagnostics: the fix-it order; the moved-handler fix-it; the "can't fire" hint; the
   flatten-then-reshape lint.
4. If the round has room: the shaped type call (D11) for arrays, same rank only; otherwise its own task.
5. Tests: `tests/cases/stack/`, `tests/cases/shape_handlers/`.
6. LANGUAGE.md: "Numeric arrays and matrices" (the `reshape` paragraph: `stack`, handlers),
   "Errors as values" (a handler on a call picks its checked form), "Making code prove" (the fix-it list).

---

## Taken without asking (implementing the design, or natural extensions)

- `loop c in s` binds a `char`, `s[i]` is a `char`, `s.chars` is `array<char>` with `s.length` elements
  (decided: graphemes; `char` = `string<length=1>`).
- `s as array<char>`: the old reference's view beside `array<uint8>` and `array<uint32>`.
- The all() fact (Q1 rule 7); the nonempty rule for `min`/`max`/`first`; failures in streams;
  `first(stream)` as `xs.first`; arrays fit `generator<T>`; `sorted`/`set`/`stack` take streams.
- `ShapeMismatch`'s fields; empty `stack`; the lint; the shaped type call (D11).
- Characters compare exactly (no normalization); internal ASCII fast paths for `s[i]` and `array<char>`.

## Outside this round (found, not acted on)

- No reduction counts true values: `sum` of bools does, but 9 of 15 Q2 programs and two Q1 programs
  reached for `count(mask)`; `xs.count(true)` exists. A name question if wanted.
- No dotted `and`/`or` between bool masks (D59 deferred it) and no mask-to-positions (`argwhere`).
- If a dotted `in?` is ever added, its right side should be one container, never broadcast
  (`line .in? "#."` means "each character is one of these").
- `join` over `string<chars=T>` pieces should keep `chars=T` (D58 extension).
- `and` zipping two integer ranges silently gives the diagonal when a cross product was meant
  (written twice by one dogfooder); worth a warning.
- `[loop row in CONST.split ...]` over constant text doesn't fold the row count (`dogfood/q3` 08).
- `loop r in m` over a 2-D array leaks `__sequence0.length.length` into a diagnostic (probe `t2`).
- `sum([sq(3)])` where `sq` ends in a loop is rejected ("only one is taken here", probe `r6`).
- Mask assignment `z[mask] = 1` isn't supported (probe `t1`); David's ideal `grid[string_grid] = 1`.
- Ascribing a named nested array to a shaped type fails; only a literal comprehension converts (`t5`).
- The prover misses facts the dogfood kept needing: a filtered comprehension's elements satisfy the
  filter; `max(...)` bounds every element; `pad_end(w)`'s length.
- David's `get_grid = <size>():> array<...>` (a size parameter filled from the body) is a separate
  question; unbound names in a result type already work (`y1`), which may be most of it.
