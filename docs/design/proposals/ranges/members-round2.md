# Ranges round 2: ranges count integers, intervals measure

Round 1 ([members-round1.md](members-round1.md)) proposed `r.length` and `r.reversed` on integer
ranges (D53). David's concern (2026-12-05): `[0..10]` produces 11 numbers but, read as an interval,
it is 10 long, so `.length` has no clean answer. His direction: ranges are strictly integer
sequences, a separate interval holds continuous sets, and `3.14159 in? [0..10)` is a compile-time
type error (settled). This round tests that direction and looks for concrete problems.

## Summary

**No blocker for the direction. There is one blocker for a spelling: `interval(0..10)`.**

- **The direction holds.** Once readers are told that ranges are integer sequences, all three
  cold readers say `[0..10].length` is 11, `(0..10).length` is 9 and `[0..10).length` is 10 (confidence 4–5).
  Without that rule, two of three said `[0..10].length` was 10. So the split is what makes
  `.length` readable, and an integer range already behaves this way: it stores first, step and
  count, `(0..10)` prints as `[1..9]`, and `(0..10) =? [1..9]` is true. A "distance between the ends"
  could not be defined on that value even if we wanted one.
- **Spelling blocker.** Today `interval(0..10)` parses as a call taking the closed `0..10`, and
  `interval(0..10]` does not parse. All three readers read `interval(0..10)` as the open
  interval. `interval[0..10)` parses today, the same way `set[...]` does. **Fix:** make `interval`
  a prefix glued to the range's own opening bracket, as `p"..."` and `date"..."` are glued to
  their quote, so `interval(0..10)` is the open interval.
- **Second spelling trap.** `interval` must be syntax, never a member or a function applied to a range value.
  The stored range `(0..10)` is already `[1..9]`, so `(0..10).interval` would give `[1, 9]`. All
  three readers expected `(0, 10)`.
- **Non-integer ends stay bare.** `[opening..closing)` of times and `[0.0..1.0)` are intervals
  because their ends are not integers. D15d ("anything taking an interval uses range syntax")
  is unchanged, and so is the time code. `interval[...]` is needed only to make an interval whose ends are
  integers.
- **Recommendation:**
  - `Range` (the old `IntRange`) is a sequence of integers, with `.length` (count) and `.reversed`
    (a lazy range).
  - `Interval<T>` (the old `Range<T>`) is a continuous set, with `.measure` and the D56 words.
  - `.length`, `.reversed` and `loop` on an interval are compile errors whose help names
    `.measure`.
  - Dates stay walkable, as a range of days.
- **Concrete costs of the settled type error**, all compile errors and never wrong answers:
  - `floor(x) in? [0..24)`: `floor` gives a float, even when the value is a whole number.
  - Generic numeric code such as `<T>(x:T) => x in? [0..1]` fails when T is a float.
  - One test and one LANGUAGE.md paragraph change.
- **Strongest counterargument.** `t in? [-40..60]` with a float `t` is a compile error, where
  Python's `-40 <= t <= 60` just works. Readers' first guess for `3.14159 in? [0..10)` was
  "false"; the error is safer than that, but it is a first-try failure that needs a fix-it
  (`[-40.0..60.0]` or `interval[-40..60]`).
- **Compound ranges belong in a later round.** Sketch: each kind gets its own set form, using
  `|`, `&`, `-` and `xor` as sets already do. A compound range iterates in ascending order and its `.length`
  is the total count; a compound interval has `.measure` and `in?`. One concrete trap: in a loop
  header `loop i in a | b` parses as `(i in a) | b` today, as it does for sets.

## 1. What ranges are in Dewy today

Probed on this HEAD.

| Form | Type today | Members today | Under the split |
|---|---|---|---|
| `[0..n)`, `(0..10]`, `[a, b..c]` with integer ends | `IntRange`: first, step, count, direction; `(0..10)` prints `[1..9]` | none (`.length`, `.reversed`, `.first`, `.is_empty` are all "no field") | `Range`: `.length`, `.reversed` |
| `xs[1..3)`, `values[5, 3..0]`, `matrix[r 1..end]` | slice of an `IntRange` | (the result array's `.length`) | unchanged |
| `x in? [0..10)`, `int64<(in? (0..3))>` | comparisons on integer ends | — | unchanged for integer needles |
| `3.14159 in? [0..10)` (rational literal needle) | **true** today | — | compile error (settled) |
| `x in? (0..1]` with `x:float64` | already an error today ("contains takes (IntRange float64)") | — | compile error, better help |
| `[0.0..1.0)`, `(0.0..W)` | `Range<rational>` (prints `[0..1)`, `(0..10)`) | `.first .last .includes_first .includes_last .is_empty` | `Interval<rational>` |
| `[t0..t1)` of `Instant`/`Duration` | `Range<Instant>` | same, plus `intervals.measure/union/difference/same_set` | `Interval<Instant>` |
| `[d0..d1)` of `Date` | `Range<Date>`, loops by day (provisional) | same | stays walkable: a range of days |
| `["a".."n")` | `Range<string>`; `"cat" in? ["a".."z"]` is true (lexicographic) | same | `Interval<string>` |
| `float64<(in? [0.0..1.0])>` | "unsupported refinement term" | — | interval refinement once supported |
| `[0.0, 0.1..1.0]` | error ("only a range of integers has a step") | — | stays an error |
| `clamp(x lo hi)`, `random_int(lo hi)` | arguments, not ranges | — | unchanged |

### Census of uses that are not integer ranges

| Use | Sites | Under the split |
|---|---|---|
| Time intervals and the `ranges`/`intervals` libraries | lib/ranges.dewy, lib/prelude/ranges.dewy, lib/time/intervals.dewy; 9 test/example files (time_intervals ×2, coverweek ×5, ladder 136, examples/time_intervals), about 25 lines | Still written with bare brackets. The type is renamed (ladder 136 has 8 `Range<Instant>` mentions) and `ranges.*` becomes `intervals.*` |
| Date ranges that loop | ladder 136 line 100, coverlib/time_birthdays, strict_today's `AmbiguousToday[dates:Range<Date>]` | Stay ranges (whole days) |
| Text ranges | range/ordered_text_twin, internal_names/range_end (an error test) | Intervals |
| Decimal ends | 0 tests (one compiler comment) | Intervals |
| Fractional needle in an integer range | membership/float_range.dewy (its expected error is actually about `main`'s return type); LANGUAGE.md line 6306 | Compile error |
| Integer loops, slices, membership, refinements, `parallel` | hundreds | Unchanged |

The blast radius is about 15 files, nearly all time code that keeps its syntax.

## 2. The two meanings, and who wants which

| Wants the count of values | Wants the measure |
|---|---|
| Pagination `[0, size..total)`, frames `[0, 16..ms]`, AoC "how many IDs in `a-b`" (`hi - lo + 1`), DP tables, slices (`xs[r].length`) | Meeting length (ladder 136 `intervals.measure(r) / 1minute`), shift length (examples/time_intervals prints "shift length: {intervals.measure(shift)}"), histogram bin width, tolerance bands |
| Always on integer ends | Always on times, decimals or text |

No real program in the repo or the AoC folder wants the measure of an integer range. The one
place an integer "distance" appears is `hi - lo`, which programs write from the ends they already
hold. Both meanings exist, but they belong to different types, which is exactly the split.

## 3. Candidates

| Candidate | Verdict |
|---|---|
| **A. Split: `Range` counts (`.length`), `Interval` measures (`.measure`); `.length` on an interval is an error** | **Recommended.** Each word has one meaning. Cold readers read every form correctly once the rule is stated |
| B. `.length` means count on ranges and measure on intervals (Boost.ICL style) | Rejected. Two of three readers read `interval[0..10].length` as 10, and one called it an error. The same word would give 11 or 10 depending on a prefix |
| C. `.count` for count, `.width` for measure (round 1's fallback) | Not needed after the split. `xs.count(v)` already counts matches on arrays, and a slice has `.length` |
| D. No `.length` on ranges | Loses pagination and frames; `[loop i in r i].length` allocates |
| E. `.length` means measure | Impossible: `(0..10)` and `[1..9]` are equal values that would measure 10 and 8 |
| F. `.size` | A third synonym for length; read at confidence 2–3 |

Names checked first: `resources/discussion_points.md` leaves length/size naming as a TODO, but
writes `generator<int length=3>` and `array<T length=5>`, so a generator's `length` is its count;
`docs/design` already uses `intervals.measure`; `width` already means bit width
(`Instant<width=64>`).

## 4. Precedent

| Language | Count / measure |
|---|---|
| Python | `len(range(0, 10))` is 10; no real intervals in the standard library |
| Rust | `(0..10).len()` is 10 (`ExactSizeIterator`); `0.0..1.0` has `contains` but no `len` |
| Swift | `(0...10).count` is 11; `ClosedRange<Double>` has no `count` |
| Julia | `length(0:10)` is 11; IntervalSets.jl `width(0..10)` is 10, and its docs say `width(l..r) = length(l:r) - 1` |
| Kotlin | `IntRange` is a progression, so `(0..10).count()` is 11; floating ranges have no count |
| Haskell | `length [0..10]` is 11; `Data.Ix.rangeSize (0,10)` is 11 |
| Mathematica | `Length[Range[0,10]]` is 11; `Length[Interval[{0,10}]]` is 1 (the number of pieces); the measure is `Max - Min` |
| Boost.ICL | `size`/`cardinality` give the element count (infinite for continuous); `length` is upper minus lower |

Every library that has both gives them different names, and no continuous interval has a count.
Dewy's split matches Swift, Rust and Kotlin; the measure word comes from Dewy's existing `intervals.measure`.

## 5. The settled type error: concrete costs

`3.14159 in? [0..10)` is a compile error: an integer range holds only integers. Cases checked:

| Case | Result | Fix the help offers |
|---|---|---|
| `t in? [-40..60]`, `t:float64` | error (already today for a float variable) | `t in? [-40.0..60.0]` or `interval[-40..60]` |
| `3.0 in? [0..10)` and `x:rational = 6/2` | error: the type is not integer, even when the value is a whole number | `int64(x)` where it is proven whole, or an interval |
| `floor(t) in? [0..24)` | error: `floor` gives a float | ask about `t` itself (`t in? [0h..24h)`, `interval[0..24)`), or convert to an integer first |
| `in_unit = <T>(x:T) => x in? [0..1]` | error when called with a float `T` | `interval[0..1]` in the generic body |
| `x:float64<(in? [0..1])>` | error (such refinements are unsupported today anyway) | `float64<(in? interval[0..1])>` |
| `5s in? [0..10)` | error | `[0s..10s)`, already the way |
| `uint8`, `bigint` or `int32` needles | fine: they are integers | — |
| `1.5 in? [0..2]` in tests/cases/membership/float_range.dewy | its expected error changes | update the test |

Readers' default for `3.14159 in? [0..10)` was "false" (3 of 3, two adding "or a compile error").
A silent false would be the worst outcome (`if temp in? [0..100)` with a float temperature would
never be true), so the error should state both fixes.

## 6. `interval[...]`: spelling

| Spelling | Parses today | Cold read (3 readers) | Verdict |
|---|---|---|---|
| `interval[0..10)` | yes, like `set[...]` | interval of reals, 3/3 | keep |
| `interval(0..10)` | **as a call with the closed `0..10`** | open interval (0, 10), 3/3 | make `interval` a glued prefix so this is the open interval |
| `interval(0..10]` | **parse error** | — | the same fix |
| `(0..10).interval` | — | open (0, 10), 3/3, but the value is `[1..9]` | reject: a value has lost its written ends |
| `Interval[0..10)` | — | "a type name", confidence 2–3 | reject; `Interval<T>` is the type |
| `[0.0..10.0)` | yes | interval of reals, 3/3, confidence 2–3 | keep: it is an interval because its ends are not integers |

The prefix is read like `p"..."`: `interval` immediately followed by `[` or `(` starts an interval
literal whose first bracket is the range's own. So:
- `interval(a..b]` and `interval(a..b)` exist;
- `interval [0..1)` with a space is an error with a fix-it;
- a function cannot be named `interval`.

`interval[lo..hi)` with integer `lo` and `hi` gives an `Interval<rational>`, the same as
`[0.0..10.0)`. The ends are exact, so `3.14159 in?` compares exactly.

Two more points:
- Printing: `(0.0..10.0)` prints `(0..10)` today, which would read back as a range. An interval
  of numbers should print as `interval(0..10)`.
- Generic code: an `Interval<T>` parameter takes `[t0..t1)` directly; an integer-ended literal
  passed there needs the prefix, and the error says so.

## 7. Members

**`Range`** (integer sequence; Dates walk by day):
- `r.length`: the number of values, an exact `int`, 0 when empty.
- `r.reversed`: the same values in the opposite order, as a lazy range. `loop i in [0..n).reversed`
  is a falling counter with no storage. It reverses the walk, not a set: David's instinct holds,
  since nothing is materialized.
- `x in? r` for integer `x`, `loop`, `xs[r]`.
- Not proposed: `.first`/`.last` (an empty range has none, so they would be optional).

**`Interval<T>`** (continuous; `T` is a number, `Instant`, `Duration` or text):
- Kept: `.first`, `.last`, `.includes_first`, `.includes_last`, `.is_empty`, `x in? i`.
- `i.measure`: `last - first`, 0 when empty. Today this is `intervals.measure(i)`, which only
  takes instants and durations; the member works for any `T` with subtraction, and text has none.
  "Container ops are methods" applies, and cold readers read it as 10 for `interval[0..10)` and as
  a duration for times. `width` read the same way, but it already means bit width.
- D56's words: `relation`, `intersects`, `covers`, `touches`, `hull`, `intersection`, and the
  time `union`/`difference`/`same_set`, with one module named `intervals` (the generic `ranges` module is
  renamed). D56 is still open, so its names change with this decision.
- D56's set words also apply to integer ranges, with integer adjacency: `[3..5]` and `[6..8]`
  touch as integer sets but not as intervals, and AoC merges need the integer answer.
- `i.length`, `i.reversed` and `loop x in i` are compile errors, with help such as "an interval
  has no count; `i.measure` is its size". Two of three readers read `interval[0..10].length` as
  10, so it must not compile.

## 8. Dogfood

Fourteen programs, graded 1–5 on obvious, discoverable, concise, safe by default and complete
(O D C S Co), against Python, Go, Rust, TypeScript and Swift. New members are not implemented;
the old forms were probed on this HEAD.

### 1. Backward DP table (ladder 153)
```dewy
loop p in [0..pieces.length).reversed {
    loop t in [0..n].reversed { can[p][t] = ... }
}
```
5 5 5 5 5. Replaces `[pieces.length - 1, pieces.length - 2..0]`.

### 2. Pages
```dewy
pages = (total:int64 size:int64<(>? 0)>):>int => [0, size..total).length
```
5 5 5 5 5. Replaces `(total + size - 1) // size`.

### 3. Fresh IDs in overlapping inclusive spans (AoC style)
```dewy
total_fresh = (spans:array<[lo:int64 hi:int64]>):>int => {
    let total = 0
    let reach = int64.min
    loop s in spans.sorted(key=s => s.lo) {
        total += [max(s.lo reach + 1)..s.hi].length      # 0 when already covered
        reach = max(reach s.hi)
    }
    total
}
```
5 5 5 5 5. The inclusive `]` makes the count right with no `+ 1`, and an empty range clamps at
0 with no `max(0 ...)`. Under the measure reading this would be off by one per span, which is the
trap David described. (`reach + 1` at `int64.min` is in range.)

### 4. Section overlap (AoC 2022 day 4)
```dewy
let inside = intervals.covers(a b) or intervals.covers(b a)      # a, b: [lo..hi] integer ranges
let overlap = intervals.intersects(a b)
```
Pass 1: 5 4 5 5 4, because D56's words take only intervals. Change: they take integer ranges
too, with integer adjacency. After the change: 5 5 5 5 5. Today's comparisons remain fine.

### 5. Temperature band
```dewy
if t in? [-40.0..60.0] { log(t) } else { alarm(t) }     # t:float64
```
Pass 1 with `[-40..60]`: compile error. Change: the help offers both fixes. After the change:
4 5 5 5 5. The 4 is inherent to the settled rule: someone coming from Python tries integer ends
first. It costs a compile error, never a wrong answer.

### 6. Meeting minutes (ladder 136)
```dewy
minutes = (r:Interval<Instant>):>rational => r.measure / 1minute
```
5 5 5 5 5. `r.length` is an error that names `r.measure`. Today: `intervals.measure(r) / 1minute`.

### 7. Histogram of a float interval
```dewy
bin = (x:float64 band:Interval<rational> bins:int64<(>? 0)>):>int64 | none =>
    if x in? band min(int64(floor((x - band.first) / (band.measure / bins))) bins - 1) else none
```
Pass 1: 5 5 5 4 5. The divisor `band.measure` could be 0 for a single point. Change: the help
for a zero divisor names `band.measure >? 0`, and the program checks it. After the change: 5 5 5 5 5.

### 8. Animation frames
```dewy
let frames = [0, 16..duration_ms].length
```
5 5 5 5 5.

### 9. Hotel nights
```dewy
let nights = [checkin..checkout).length          # Dates: a range of days
```
5 5 5 5 5. This rests on Date ranges staying walkable (provisional today).

### 10. Sliding-window mean
```dewy
mean = (xs:array<float64> at:int64 k:int64<(>? 0)>) => {
    let r = [at..at + k)
    sum(xs[r]) / r.length                            # length k, proven > 0
}
```
5 5 5 5 5. `xs[r].length =? r.length` always: both are counts.

### 11. A float point inside an integer grid
```dewy
if p.x in? interval[0..W) and p.y in? interval[0..H) { cell = [int64(p.x) int64(p.y)] }
```
Pass 1 with `[0..W)`: compile error. The help offers `interval[0..W)` or `[0.0..W)`. After the change:
4 5 5 5 5, with the same inherent 4 as program 5.

### 12. A whole-number float
```dewy
let hour = floor(t / 1h)                 # a float, even when whole
if t in? [0h..24h) { ... }               # not `hour in? [0..24)`
```
4 5 5 5 5. Writing `floor(..) in? [0..24)` is a compile error. The fix is to ask the real
question of `t`, which is clearer anyway.

### 13. Generic unit check
```dewy
in_unit = <T>(x:T):>bool => x in? interval[0..1]
```
Pass 1 with `[0..1]`: correct for integers, an error for floats. After the change, 5 5 5 5 5, because
the interval accepts any number.

### 14. Countdown and edges
```dewy
loop i in [1..10].reversed { printl(i) }
[5..0].length                              # 0
(0..10).length                             # 9, and it prints [1..9]
```
5 5 5 5 5.

### Table

| # | Program | O | D | C | S | Co |
|---|---|---|---|---|---|---|
| 1 | backward DP | 5 | 5 | 5 | 5 | 5 |
| 2 | pages | 5 | 5 | 5 | 5 | 5 |
| 3 | fresh IDs | 5 | 5 | 5 | 5 | 5 |
| 4 | section overlap | 5 | 5 | 5 | 5 | 5 |
| 5 | temperature band | 4 | 5 | 5 | 5 | 5 |
| 6 | meeting minutes | 5 | 5 | 5 | 5 | 5 |
| 7 | histogram | 5 | 5 | 5 | 5 | 5 |
| 8 | frames | 5 | 5 | 5 | 5 | 5 |
| 9 | hotel nights | 5 | 5 | 5 | 5 | 5 |
| 10 | window mean | 5 | 5 | 5 | 5 | 5 |
| 11 | float in grid | 4 | 5 | 5 | 5 | 5 |
| 12 | whole-number float | 4 | 5 | 5 | 5 | 5 |
| 13 | generic unit | 5 | 5 | 5 | 5 | 5 |
| 14 | countdown, edges | 5 | 5 | 5 | 5 | 5 |

67 of 70 marks are 5. The three 4s all come from the settled type error: a float tested against
integer ends fails first and compiles once fixed. Python accepts it, and Rust and Swift reject it
as Dewy does (`(0..10).contains(&3.14)` is a type error in Rust).

## 9. Cold reads

Three fresh readers with no context, lines shuffled and names only. The kit is in this folder
(`cold/`, `cold3/`); `order.tsv` maps line numbers to snippets.

**Round A** (brief: ranges are used both for counting and as intervals):

| Snippet | Readers |
|---|---|
| `[0..10].length` | **10, 10, 11** (confidence 2, 2, 2) |
| `(0..10).length` | 9, 10, 9 |
| `[0..10).length` | 10 ×3 |
| `[0..10].count`, `[0..10).count`, `(0..10).count` | 11, 10, 9 ×3 (confidence 4–5) |
| `.width`, `.span`, `.measure` on `[0..10]` and `(0..10)` | 10 ×3 each (measure) |
| `[0..10].size`, `(0..10).size` | 11, 9 ×3 (confidence 2–3) |
| `(0.0..1.0].length` | 1.0 ×3 (measure) |
| `[start..finish).length` (times) | a duration ×3 |
| `xs[2..5).length` | 3 ×3 |
| `[0..10).reversed`, `loop i in [0..n).reversed` | 9 down to 0, n−1 down to 0 ×3 |

**Round B** (brief: a range is a sequence of integers, and Dewy also has intervals):

| Snippet | Readers |
|---|---|
| `[0..10].length` / `(0..10).length` / `[0..10).length` | **11 / 9 / 10 ×3** (confidence 4–5) |
| `interval[0..10].length` | 10, 10, "compile error (or 10)" |
| `interval[0..10).measure`, `.width` | 10 ×3 each |
| `3.14159 in? [0..10)` | false ×3 (two: "or a compile error") |
| `3.14159 in? interval[0..10)`, `5 in? interval[0..10)` | true ×3 |
| `interval(0..10)` | the open interval ×3 (it parses as a call today) |
| `(0..10).interval` | open (0, 10) ×3 (the value would be `[1..9]`) |
| `[0.0..10.0)` | an interval of reals ×3 (confidence 2–3) |
| `loop x in interval[0..1)` | compile error ×3 |
| `interval[0..10).reversed` | "compile error, or odd" ×3 |
| `[0..10) =? [0..9]` / `interval[0..10) =? interval[0..9]` | true / false ×3 |
| `[start..finish).measure` (times) | a duration ×3 (one: "no prefix needed, times are not integers") |

The names kept are those read correctly: `.length` on ranges (with the rule), `.reversed`,
`interval[...]` and `interval(...)` as glued prefixes, and `.measure`. Rejected: `.length` on
intervals, `.interval` as a member, and `Interval[...]` as a constructor.

## 10. Compound ranges and intervals (sketch; a later round)

Nothing in the old reference or `discussion_points.md` covers compound ranges. The old reference
gives sets `|`/`or` union, `&`/`and` intersection, `-` difference and `xor`, and LANGUAGE.md
keeps those operators for sets. `intervals.union`/`difference` already return an array of
pieces (`IntervalSet`).

```dewy
let open_days = [1..5] | [8..12]              # a range set: integers 1–5 and 8–12
open_days.length                             # 10
let gaps = [0..20) - open_days               # integers that are not open days
loop d in (open_days) { ... }                # ascending
let shifts = interval[9..12) | interval[13..17)        # an interval set
shifts.measure                               # 7
let free = [opening..closing) - lunch        # times: replaces intervals.difference
```

- **Each kind gets its own compound form,** because they differ where it matters:
  - `[0..5) | [5..10]` is `[0..10]`, since no integer is missing.
  - `interval[0..5) | interval(5..10]` is two pieces with 5 missing.
  - `[0..5) | (5..10]` is the integers 0–4 and 6–10.
- **Operators are the set operators, not `+`.** `|`, `&`, `-` and `xor` mean union, intersection,
  difference and symmetric difference, as they do on sets, and this agrees with `|`/`&` on types.
  `+` concatenates nowhere else, and `[0..3) + [0..3)` would be ambiguous.
- **A compound integer range** is a sorted set of disjoint runs. It iterates in ascending order,
  `.length` is the total count, `.reversed` walks downward, and `in?` and `xs[set]` work. Stepped
  operands are an error at first; direction is dropped, because a set has no order.
- **A compound interval** has `in?`, `.measure` (the sum), `.is_empty`, `.pieces` and `hull`. It
  absorbs `intervals.union`/`difference`. Allen's `relation` stays between single intervals.
- **Trap:** `loop d in a | b` parses as `(d in a) | b` today (probed, also for sets), so a
  compound needs parentheses or a name. That is a loop-header precedence question that sets
  already have.
- **Recommendation:** a later round. Nothing here constrains D53 except "a different type per
  kind", which the split already gives. It should be done together with D56, which it would simplify.

## Revised D53 text

The replacement for the "Questions at a glance" line:

```
  - D53 Q2, Q3: `interval[...]`/`interval(...)` for intervals with integer ends; `.length` and `.reversed` on ranges.
```
and under (c):
```
  - D53 Q4: `Range` (was `IntRange`), `Interval<T>` (was `Range<T>`), `i.measure`, one `intervals` module.
```

And the section:

---

### D53. Ranges count integers; intervals measure

```dewy
loop p in [0..pieces.length).reversed { ... }     # today: [pieces.length - 1, pieces.length - 2..0]
let pages = [0, size..total).length               # 10 for size 10, total 95
[0..10].length                                    # 11; (0..10).length is 9 and prints [1..9]
if t in? interval[0..1) { ... }                   # t:float64; `t in? [0..1)` is a type error
minutes = (r:Interval<Instant>) => r.measure / 1minute
```

Your direction (2026-12-05), taken: a range with integer ends is the sequence of integers it
produces, so `3.14159 in? [0..10)` is a compile-time type error. Ends that are not integers (`[t0..t1)` of
times, `[0.0..1.0)`, text) make an interval, as written today, so D15d and the time code are
unchanged. `interval[...]` is needed only for an interval with integer ends. Dates stay walkable, as a
range of days. A compound form for each kind (`[1..5] | [8..12]`, `interval[9..12) | interval[13..17)`)
is left for a later round.

Q1 (round 1's members question) is replaced by Q2 and Q3.

#### Q2 (b). `interval` is a prefix glued to the range's own bracket

```dewy
interval[0..10)        # 0 <= x < 10
interval(0..10)        # 0 < x < 10; today this is a call with the closed 0..10
interval(0..1]
```

Make `interval` a literal prefix, as `p"..."` is, so the bracket after it is the range's first
bracket? A stored range cannot be converted instead: `(0..10)` is already `[1..9]`, so
`(0..10).interval` would give `[1, 9]`.

- **Rec:** yes. **Reversible:** yes.
- **You give up:** a function named `interval`; `interval [0..1)` with a space is an error with a fix-it.
- **Unblocks:** float tests against integer ends (`x in? interval[0..W)`), generic numeric code.

#### Q3 (b). `.length` and `.reversed` on ranges only

Give a range `r.length`, the number of values (an exact `int`, 0 when empty), and `r.reversed`,
the same values walked the other way as a lazy range with no storage? On an interval, `.length`,
`.reversed` and `loop` are compile errors whose help names `i.measure`.

- **Rec:** yes. **Reversible:** yes, additive.
- **Unblocks:** ladder 153's descending bounds; pages and frames without ceiling division; AoC
  span counts without `hi - lo + 1`.

#### Q4 (c). Names

Use `Range` for the integer sequence (today `IntRange`) and `Interval<T>` for the continuous set
(today `Range<T>`)? `i.measure` would become a member (today `intervals.measure(i)`, instants and
durations only), and one `intervals` module would hold D56's words, which also take integer ranges with
integer adjacency. D56 Q1's `ranges.*` names change with this.

- **Rec:** yes. **Reversible:** yes (renames).

Dogfooded: 14 programs, 67 of 70 marks at 5. The three 4s come from the type error: a float
tested against integer ends fails until rewritten, where Python accepts it. Names tested cold, in two
rounds of three readers:
- Once ranges are introduced as integer sequences, `[0..10].length`, `(0..10).length` and
  `[0..10).length` read as 11, 9 and 10 by all three.
- `interval(0..10)` reads as the open interval by all three.
- `interval[0..10].length` reads as 10 by two of three, so it does not compile.

Design, census, programs and grades: [proposals/ranges/members-round2.md](proposals/ranges/members-round2.md).
