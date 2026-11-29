# Allen interval relations, round 1: `intervals.relation` and the collision question

The accepted design (v5 section 3) says Allen's 13 relations classify endpoint geometry only, and gives
empty and point operands their own results. This round fixes the library surface, dogfoods it on eleven
programs and grades it. Nothing here was compiled: the programs are written against LANGUAGE.md and
`lib/ranges.dewy`, and each assumption that needs a compiler check is marked "check".

## What exists today

- `Range<T>` holds `first`, `last`, `includes_first`, `includes_last`; `ranges.contains`, `ranges.is_empty`,
  `ranges.intersection(a b):>Range<T> | none` (respects both flags).
- `intervals.measure`, `same_set`, `union`, `difference` are Instant-only and grid-aware.
- No relation function. The question people ask most, "do these collide", is
  `ranges.intersection(a b) isnt? none`, which builds a range to answer a yes/no.

## The proposal (final, after the revisions below)

1. `intervals.relation(a b)` takes two ranges over the same ordered type (`Range<T>`, and integer
   ranges) and gives the relation of `a` to `b`, a literal union `intervals.Relation` of the 13 words:
   `'before' 'meets' 'overlaps' 'starts' 'during' 'finishes' 'equals'` and
   `'after' 'met_by' 'overlapped_by' 'started_by' 'contains' 'finished_by'`.
2. Geometry only. Only `first` and `last` are compared, by value. The inclusion flags never change the
   word: `[a..b)` meets `[b..c)`, and so does `(a..b)` with `(b..c)` even though `b` belongs to neither.
   Conditions for `a=(p,q)` against `b=(r,s)`: before `q<r`; meets `q=r`; overlaps `p<r<q<s`; starts
   `p=r, q<s`; during `r<p, q<s`; finishes `r<p, q=s`; equals `p=r, q=s`; each inverse swaps the operands.
3. Degenerate operands. Three kinds, by `first` and `last`:
   - empty (`is_empty`): the result is `EmptyOperand`.
   - point (`first =? last`, both included): a zero-length interval. Against a point or interval it uses the
     same 13 words, never `'meets'` or `'overlaps'`: point vs point is `'before'`, `'equals'`, `'after'`;
     point vs proper interval is `'before'`, `'starts'` (at its first), `'during'` (strictly inside),
     `'finishes'` (at its last), `'after'`; interval vs point is the inverse (`'after'`, `'started_by'`,
     `'contains'`, `'finished_by'`, `'before'`). This is v5's before/start/interior/end/after, spelled
     with words the type already has.
   - proper (`first <? last`): the 13-way rule above. `(a..a+1ns)` counts as proper though it holds no
     grid point: geometry, as with `is_empty`.
4. Result type. `relation(a b)` is `Relation | EmptyOperand`. `EmptyOperand` is an ordinary tag value
   in the union (like `none`), not a failure that must be handled: `relation(a b) =? 'meets'`,
   `relation(a b) in? ['before' 'meets']` and `not =?` compile and are false for an empty operand.
   (check: that `=?` and `in?` accept a union with a tag member without a `??`.) When both ranges are
   proven non-empty, by constants or by `if r.is_empty return/continue`, the result is a plain `Relation`,
   so an exhaustive `match` has 13 arms and no `EmptyOperand` arm. (check: the provisional proof
   rides on the refinement work for ordered fields; if it cannot, the union stays and programs 3 and 9
   add one `EmptyOperand` arm or a guard.)
5. Set questions are separate, total functions in `lib/ranges.dewy`, flags respected, empty-safe:
   - `ranges.intersects(a b):>bool`: they share a point; false if either is empty. Back-to-back
     `[a..b)` and `[b..c)` do not intersect.
   - `ranges.covers(outer inner):>bool`: every point of `inner` is in `outer`; an empty `inner` is covered.
   - `ranges.touches(a b):>bool`: they intersect, or share an end with no missing point between them.
     `[a..b)` touches `[b..c)`; `(a..b)` does not touch `(b..c)`. This is the merge test.
6. `'overlaps'` keeps Allen's meaning (a starts first, ends inside b) and the doc line says so with a
   pointer: "to ask whether two ranges collide, use `ranges.intersects`".

Two-question test, per choice. Geometry only: common path (classify, sort, schedule) is easy; adjusting
to a flag-aware answer is `intersects`, `covers`, `touches`, one call. Taken. Points use existing words:
the common path never sees a point; adjusting is nil. Taken. Union result with a tag, plain `Relation`
when proven: the common path (a test against one word) needs no handling; the exhaustive `match` path
is one guard away. Taken.

## Revisions and why

Pass 1 was `relation` alone, returning `Relation | Place | EmptyOperand` with `Place` = `'start'`,
`'interior'`, `'end'`, and "do they collide" written `intersection isnt? none`.

1. Dropped `Place`. Programs 3 and 9 had to match three words no proper range can give. Points map to
   `starts`, `during`, `finishes` and inverses, which carry the same information.
2. Added `ranges.intersects` and `ranges.covers`. Program 1 (booking), 8 (every A within some B) and 10
   used them in every line. `intersection isnt? none` scored 3 on discoverable (nobody searches
   "intersection" for "collide") and builds a range to throw it away. `during` scored badly for
   "inside a window": it is strict, so an event sharing a window's first minute is `'starts'`, not `'during'`.
   The right question is `covers`.
3. Added `ranges.touches` after program 5. Merging sorted bands with `relation(cur next) not=? 'before'`
   merged `(1..5)` and `(5..9)` into `(1..9)`, wrongly including 5. Geometry-only is right for the
   relation, but merging needs flags, so the flag-aware merge test is its own function.
4. EmptyOperand became a plain tag, not a failure. As a failure, program 2's one-line `=? 'meets'` needed
   `?? false`, which hides exactly the case the type exists to show.
5. Made the plain `Relation` overload depend on non-emptiness only, not properness: points are allowed
   because they have defined words.

## Programs and grades

O obvious, D discoverable, C concise, S safe by default, Co complete (1-5). Final versions first;
"pass 1" lists the score before the revision where it changed. Peers in brief under each.

### 1. Room booking conflicts

```dewy
import p"@lib/ranges.dewy" as ranges

conflicts = (booked:array<Booking> want:Range<Instant>):>array<Booking> =>
    booked.filter((b) => ranges.intersects(b.when want))

let want = [instant"2026-12-01T09:00:00Z"..instant"2026-12-01T10:00:00Z")
loop b in conflicts(room.bookings want) printl"clash with {b.who} at {b.when}"
```

Grade O5 D5 C5 S5 Co5. Pass 1: O4 D3 C4 (`intersection isnt? none`; empty wanted range read as "no conflict" with
no hint). A booking ending at 10:00 and one starting at 10:00 do not clash, by the flags. Python: `a.start <
b.end and b.start < a.end` by hand, or pandas `Interval.overlaps`; Go and Rust and TypeScript: the same hand
comparison, wrong at the boundary when written with `<=`; Swift: `Range.overlaps` (half-open only).

### 2. Shift handoff

```dewy
handoff_ok = (a:Shift b:Shift):>bool => intervals.relation(a.hours b.hours) =? 'meets'

loop i in [1..shifts.length)
    if not handoff_ok(shifts[i-1] shifts[i]) printl"gap or overlap before {shifts[i].who}"
```

Grade O5 D5 C5 S5 Co5. An empty shift gives `EmptyOperand`, so `=? 'meets'` is false: reported, not
accepted. Python/Go/Rust/TS: `a.end == b.start`; Swift: `a.upperBound == b.lowerBound`. None says what an
empty or reversed shift does; here it is a defined result.

### 3. TV listing overrun

```dewy
check = (shows:array<Show>) => {
    loop i in [1..shows.length) {
        let a = shows[i-1].slot
        let b = shows[i].slot
        if a.is_empty or b.is_empty continue
        match intervals.relation(a b) {
            'before' => printl"gap before {shows[i].title}"
            'meets' => void
            'overlaps' | 'contains' | 'started_by' | 'equals' => printl"{shows[i].title} starts too early"
            else => printl"listing out of order at {shows[i].title}"
        }
    }
}
```

Grade O5 D5 C4 S5 Co5. Pass 1 C3: a `EmptyOperand` arm and three `Place` arms. Concise 4: the `else` arm is
honest, because "out of order" is several relations, but a union `|` of arms needs the 13 words known. Inherent: a
listing check has no shorter statement of "any of these six". Python/Go/Rust: nested `if a.end > b.start`
chains, no named cases; TS the same; Swift the same.

### 4. Gap finding

```dewy
gaps = (day:Range<Instant> meetings:array<Range<Instant>>):>array<Range<Instant>> => {
    let sorted = meetings.sorted(key=(m) => m.first)
    let free = [day]
    loop m in sorted free = free.flat_map((f) => intervals.difference(f m))
    free
}
```

Grade O5 D4 C5 S5 Co4. This uses the existing `difference`, not `relation`, and rightly so: relations name
how two ranges sit, not what is left over. D4: a reader looks for `gaps` or `free`. Co4: `difference` is
Instant-only, so a Date or number band has no equivalent (outside this round; reported). Python/Go/Rust/TS:
a hand loop with a cursor; Swift likewise. Nothing in the five has set difference on ranges.

### 5. Merging numeric bands

```dewy
merge = (bands:array<Range<rational>>):>array<Range<rational>> => {
    let out = []
    loop b in bands.sorted(key=(r) => r.first) {
        if out.length >? 0 and ranges.touches(out[out.length-1] b)
            out[out.length-1] = widen(out[out.length-1] b)
        else out.push(b)
    }
    out
}
widen = (a:Range<rational> b:Range<rational>):>Range<rational> =>
    ranges.hull(a b)
```

Grade O5 D4 C4 S5 Co4. Pass 1 S3: `relation(cur next) not=? 'before'` merged `(1..5)` with `(5..9)`.
`touches` fixes it. C4/Co4: `ranges.hull` (the smallest range holding both, flags taken from the
outer ends) is needed and does not exist; it is the one gap left in this round (listed as a new name).
D4: the merge needs two names (`touches`, `hull`), inherent to the task. Python: `intervaltree` or by hand;
Go: by hand, floats lose `5` exactly; Rust: `itertools` merge by hand; TS: by hand; Swift: by hand
on `ClosedRange`, where open ends cannot be said.

### 6. Version ranges and numeric bands

```dewy
supported:array<Range<rational>> = [[1/1..2/1) [2/1..3/1) [3/1..4/1)]
classify = (want:Range<rational>):>text => {
    loop s in supported
        if ranges.covers(s want) return "inside {s}"
    if supported.any((s) => ranges.intersects(s want)) "straddles a boundary" else "unsupported"
}
```

Grade O5 D5 C5 S5 Co5. `covers` answers "inside this band, shared ends allowed", which `'during'` does not.
Python: tuples and hand comparison, floats; Go/Rust/TS: the same; Swift: `ClosedRange.contains(range)`
only for closed ranges. Dewy keeps exact rationals, so `1.1` versus `11/10` never disagree. (check: `rational`
bounds are `Range<rational>`.)

### 7. Leave requests

```dewy
clashes = (req:Range<Date> blackouts:array<Range<Date>>):>array<Range<Date>> =>
    blackouts.filter((b) => ranges.intersects(req b))

let req = [date"2026-12-23"..date"2027-01-03")
loop b in clashes(req blackouts) {
    let shared = ranges.intersection(req b) ?? continue
    printl"{shared} is blocked"
}
```

Grade O5 D5 C5 S5 Co5. `intersection` stays for "show me the overlap"; `intersects` for the
yes/no. A half-open request ending on a blackout's first day does not clash, which is what a person means.
Python: `date` pairs, hand check; Go: `time.Time` hand check; Rust: `chrono`, hand check; TS and Swift: same.

### 8. Audit: every deploy within some maintenance window

```dewy
outside = (deploys:array<Range<Instant>> windows:array<Range<Instant>>):>array<Range<Instant>> =>
    deploys.filter((d) => not windows.any((w) => ranges.covers(w d)))
```

Grade O5 D5 C5 S5 Co5. Pass 1 C3 D3: `relation(d w) in? ['during' 'starts' 'finishes' 'equals']`, four words
spelling one idea, and a window whose first minute starts the deploy (`'starts'`) was missed by the first
draft that used `'during'` alone. Python/Go/Rust/TS: `w.start <= d.start and d.end <= w.end`, easy to
get the inequality wrong; Swift: `ClosedRange.contains` partial.

### 9. Calendar day view

```dewy
placement = (e:Range<Instant> day:Range<Instant>):>text => {
    if e.is_empty or day.is_empty return "skip"
    match intervals.relation(e day) {
        'before' | 'after' | 'meets' | 'met_by' => "skip"
        'during' | 'starts' | 'finishes' | 'equals' => "inside"
        'overlaps' | 'finished_by' => "continues from the previous day"
        'overlapped_by' | 'started_by' => "continues to the next day"
        'contains' => "spans the whole day"
    }
}
```

Grade O5 D5 C4 S5 Co5. The match is exhaustive with no `else`: adding a relation later is a compile error
here. Concise 4: 13 words in 5 arms; inherent, since the 13 cases are the question. Pass 1 S4 C3: an `EmptyOperand`
arm. 'meets' and 'met_by' read as "skip", which is right because an event ending at midnight is not
in today (flags aside). Python: a comparison pyramid on four booleans; Go/Rust/TS the same; Swift the same.

### 10. Lane assignment and sorting by relation

```dewy
lanes = (events:array<Event>):>array<array<Event>> => {
    let out:array<array<Event>> = []
    loop e in events.sorted(key=(x) => x.when.first) {
        let lane = out.find_index((l) => not ranges.intersects(l[l.length-1].when e.when))
        if lane is? none out.push([e]) else out[lane].push(e)
    }
    out
}
```

Grade O5 D5 C5 S5 Co4. Relations are not an order, so "sort by relation" means sort by `first`
(then `last`); `relation` is for classifying neighbours after sorting. Co4: ties on `first` need a second
key and the callback form `key=` takes one value (check: tuple keys). Inherent: a total order on ranges
would hide the flag question, so none is proposed. Python/Go/Rust/TS/Swift: sort by start, hand loop.

### 11. Form input that may be empty or a point

```dewy
describe = (a:Range<Instant> b:Range<Instant>):>text =>
    match intervals.relation(a b) {
        EmptyOperand => "one of the ranges is empty"
        'equals' => "same range"
        r:intervals.Relation => "{r}"
    }
```

Grade O4 D5 C5 S5 Co5. Obvious 4: a reader must know `EmptyOperand` is a value, not a failure to
catch. Inherent in having an honest degenerate result. A point range prints as its Allen word with no
special case. Python/Go/Rust/TS/Swift: none define relations on empty or reversed input; they return a
number or a wrong boolean.

### Summary

Fifty-five marks after revision: forty-six are 5. The nine below 5 are inherent: program 3 C4 and
9 C4 (a 13-way question has 13 words), 4 D4 and Co4 and 5 D4, C4, Co4 (`difference` is Instant-only; merging
needs `hull`), 10 Co4 (no total order on ranges), 11 O4 (a degenerate result has to be named).

## Alternatives considered

- Return `Relation` and fail on empty with `EmptyOperand` as a failure tag. Rejected: it forces `??` onto
  the common one-word test and hides the answer the type exists to give.
- Separate type for proven ranges (`NonEmptyRange`) with a constructor. Rejected: new name, new
  conversion in every program; the guard proof already exists as a mechanism.
- Point words `'start'`, `'interior'`, `'end'` (pass 1). Rejected: three words no proper range can
  give, in every exhaustive match.
- Make `'overlaps'` mean "intersects" (Python/Swift habit). Rejected: loses Allen's meaning and the 13-way
  partition, and flags matter for "intersect".
- A flag-aware relation (a relation of the sets). Rejected: v5 says geometry only; sets get `intersects`,
  `covers`, `touches`, `same_set`.
- A total order on ranges for `sorted` without a key. Rejected: hides which end breaks ties.
- Put `relation` in `ranges` rather than `intervals`: it is generic over `T`, and `intervals` is
  Instant-only today. Left as the brief's name; the module split is the designer's call.

## New names needing a cold-read test

Beyond `intervals.relation`, `intervals.Relation`, the 13 words and `EmptyOperand`:

- `ranges.intersects(a b)`: share a point (candidate alternatives: `collides`, `overlap_with`).
- `ranges.covers(outer inner)`: `inner` entirely inside `outer`, shared ends allowed (alternatives:
  `contains_range`, `encloses`).
- `ranges.touches(a b)`: intersect or abut with no missing point (alternatives: `adjacent_or_overlapping`,
  `connected`).
- `ranges.hull(a b)`: smallest range holding both (alternatives: `span`, `bounds`).
- The meaning of the existing word `'starts'`, `'during'`, `'finishes'` for a point against an interval
  (not a new word, a new use; test whether readers expect it).

## Names tested cold

Two rounds, three fresh readers each, names only. All three read `intervals.relation` and each of the 13
words with its exact endpoint condition, and `EmptyOperand` as "an operand is empty". All three warned
that `'overlaps'` is only the one-sided partial case, which led to `ranges.intersects`. `intersects`,
`covers` and `hull` read correctly at confidence 4 to 5; `touches` read correctly at confidence 3, two
readers unsure whether an overlap also touches (it does).
