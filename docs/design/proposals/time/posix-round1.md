# POSIX timestamps, round 1: `time.from_posix` and `t.posix`

Epoch seconds are everywhere: JWT claims, `stat`, database columns, file headers, network protocols.
Today the only way in is label arithmetic by hand. This round dogfoods a small surface for it on thirteen
programs, compares a `Duration`-based alternative, and settles the shape.

## What the rules say today

- time.md: an `Instant` is nanoseconds on one TT-rate axis that counts leap seconds. UTC is a segment
  table: no coverage before 1961, rate-adjusted fractional offsets 1961-1971, integer leap steps from 1972,
  continuous from 20 May 2027. `1970-01-01T00:00:00 UTC` is `-220924791999918000` ns from J0.
- v5 §11: POSIX `timespec` is a codec that decodes on its own tick and origin; "leap/smear behavior governs
  inversion". POSIX days omit leap seconds, so a POSIX count is a UTC label count, not an epoch shift.
- `discussion_points.md` has nothing on epoch or Unix timestamps (only the unrelated `posix` platform
  feature).

## The final proposal

1. `time.from_posix(count unit=1s nanos=0)` gives the `Instant` of a POSIX count. `count` is any integer
   type. `unit` is a time quantity that is a constant whole number of nanoseconds (`1s`, `1ms`, `1us`,
   `1ns`); the default is `1s`. The count is `count * unit` label time since the UTC label
   `1970-01-01T00:00:00Z`, with every UTC day 86400 seconds long. `nanos` (named only) is added afterwards
   as that many axis nanoseconds, with no range check: `nanos=-1` or `nanos=1500000000` are plain
   additions.
2. Failures. A whole UTC label second before 1972 lands on a whole number of nanoseconds under every dated
   formula in the table, and `nanos` is added on the axis, so `OffGrid` cannot occur. The one failure is
   `OutsideCoverage` (a label before 1961-01-01, POSIX count below `-283996800`; with a smaller `unit` the
   same instant). A count wider than `int64` can also give `OutOfRange`. The result is plain `Instant` when
   the compiler can prove the count at or above the 1961 bound: a constant, an unsigned type, a refined
   type, or a guard (`if s <? -283996800 return ...`). Otherwise `Instant | OutsideCoverage`. A constant
   folds at compile time like `instant"..."`, and a constant before 1961 is a compile error.
3. `t.posix` is total and gives `[seconds nanos]` with `seconds:int64` (floor) and `nanos:int32` in
   `0..999999999`. Inside an inserted leap second (`23:59:60.x`) it repeats the previous POSIX second with
   the true fraction (what Linux does). Before 1961 it counts the instant's TT civil label (the total
   projection `in_zone` uses). It ends the task if the seconds do not fit `int64` (beyond 292 billion years;
   the overflow rule of time.md, removed by `$time.require_range`).
4. `t.posix_count(unit)` is the same, as one floor integer in `unit` (`t.posix_count(1ms)` for milliseconds).
   `unit` as in 1. It ends the task on an `int64` overflow, which for `1ns` means outside 1678-2262.
5. `t.strict_posix` is the careful twin of `t.posix`:
   `[seconds nanos] | InLeapSecond | OutsideCoverage | OutOfRange`. (The `strict_` prefix is D31 Q6.)
6. `from_posix` and `posix` take no `Duration`. The count is a label count, not an elapsed time.

Round trip: with `let [s n] = t.posix`, `time.from_posix(s nanos=n)` gives back `t` for every `t` from 1961 on that is
not inside a leap second.

## What changed between revisions

| Change | Why (program) |
|---|---|
| `nanos` named only | `from_posix(s 5)` read as milliseconds to one cold reader (7) |
| Added `unit=` | JavaScript, Java, Kafka and Go counts needed `ms // 1000` and `(ms % 1000) * 1000000` by hand (4, 12) |
| Added `posix_count(unit)` | the same, going out (4, 12) |
| `nanos` is an axis addition, not a label fraction | one rule instead of an era-dependent one; removes `OffGrid` (7) |
| `OffGrid` dropped from the failure set | whole label seconds are on grid in every era (11) |
| Result plain when the count is proven at or above 1961 | every unsigned header field and column otherwise carried a union that cannot happen (2, 6, 7) |
| `seconds:int64`, overflow ends the task | `int` seconds needed a conversion before every database write (6) |
| `strict_posix` gains `OutOfRange` | pairs with the overflow rule |
| Alternative B rejected | see below |

## Programs

Grades 1-5 on obvious, discoverable, concise, safe by default, complete (O D C S Co), against Python, Go,
Rust, TypeScript and Swift. "Pass 1" is the brief's original proposal; the program is shown in its final form.

### 1. Log stamp

```dewy
log = (msg:string) => {
    let [s n] = now.nominal.posix
    printl"{s}.{n // 1000000 as string pad=3} {msg}"
}
```

5 5 5 5 5. Python `time.time()` (a float), Go `time.Now().Unix()`, Rust `SystemTime::now().duration_since(UNIX_EPOCH)`
with an `unwrap`, TypeScript `Date.now()`, Swift `Date().timeIntervalSince1970`. Four of five return a float
or can panic. `.nominal` is the existing way to wall time, and `.posix` is total, so no failure to handle.

### 2. File header with a `u32` timestamp

```dewy
read_header = (f:File):>[name:string saved:Instant] | IoError => {
    let name = f.read_string(16)?
    let secs = f.read_u32_le()?
    [name time.from_posix(secs)]
}
```

Pass 1: 4 5 4 3 5. `uint32` is never negative, but the pass 1 result still had `| OutsideCoverage`, which
forced `or_throw` for a case that cannot happen. After the proof rule: 5 5 5 5 5. Python
`datetime.fromtimestamp(secs, UTC)`, Go `time.Unix(int64(secs), 0)`, Rust
`DateTime::from_timestamp(secs as i64, 0).unwrap()`.

### 3. JWT `exp` and `iat` (compare as numbers)

```dewy
expired = (claims:Claims leeway:Duration):>bool =>
    claims.exp + leeway // 1s <=? now.nominal.posix.seconds
```

5 5 5 5 5. A claim is already an epoch count, so compare counts. No `Instant` is made, so no failure exists. The
same check in Go is `time.Now().Unix() > exp`; Rust and Swift need a conversion to a number; Python
`time.time() > exp`. This is the shape the library should make easy, and it is.

### 4. JWT claim shown to a person

```dewy
describe = (claims:Claims):>string => {
    let when = time.from_posix(claims.exp) ?? return "invalid exp"
    "expires {when}"      # expires 2023-11-14T22:13:20Z
}
```

Pass 1 was the same and graded 5 5 4 4 5 by the readers; final 5 5 4 5 5. The 4 on concise is inherent: `exp`
is an untrusted `int`, and before 1961 is a real failure the program must name. A JSON number can also be
fractional (RFC 7519): that goes through `quantize`, not `from_posix`. TypeScript
`new Date(exp * 1000).toISOString()` throws `RangeError` on garbage; Python `fromtimestamp` raises
`OverflowError` or `OSError`; the others return garbage dates silently.

### 5. JavaScript milliseconds from a message

```dewy
parse_event = (m:json) :>Event | ParseError => {
    let ms = m.get("ts").as_int64()?
    Event[at=time.from_posix(ms unit=1ms) ?? return ParseError["bad ts"] kind=m.get("kind").as_string()?]
}
```

Pass 1: 3 3 3 5 5, because the only spelling was `from_posix(ms // 1000 nanos=(ms % 1000) * 1000000)`, and
a negative `ms` needs floor division. With `unit=`: 5 5 5 5 5. TypeScript `new Date(ms)`, Go
`time.UnixMilli(ms)`, Python `datetime.fromtimestamp(ms / 1000, UTC)` (a float, rounds), Rust
`DateTime::from_timestamp_millis(ms)` (an `Option`), Swift `Date(timeIntervalSince1970: ms / 1000)`.

### 6. Database rows of epoch seconds

```dewy
load = (rows:array<[id:int64 created:int64]>):>array<[id:int64 at:Instant]> =>
    rows.map((r) => [r.id time.from_posix(r.created) ?? continue])

save = (db:Db at:Instant) => db.exec("insert into log(created) values (?)" at.posix.seconds)
```

Pass 1: 4 5 4 3 4. Reading was fine. Writing needed `int64(at.posix.seconds)` because the pass 1 seconds was
`int`. After `seconds:int64`: 5 5 5 5 5 on both lines. A corrupt row before 1961 is skipped visibly by `?? continue`,
as the program says. SQLite and Postgres ints are `int64`, so `int64` is the right type for the 80% path. Python
`datetime.fromtimestamp(row[1], UTC)` and `int(dt.timestamp())`, Go `time.Unix(created, 0)` and `t.Unix()`.

### 7. Binary protocol, seconds plus nanoseconds

```dewy
decode_stamp = (b:bytes):>Instant => {
    let s = b.u64_be(0)
    let n = b.u32_be(8)
    time.from_posix(s nanos=n)
}
```

Pass 1: 3 4 4 3 5. The call was `from_posix(s n)`, and one reader read `n` as milliseconds; and `s:uint64`
never proved the bound, so a union remained. Now `nanos=` is required by name and an unsigned count is
proven: 5 5 5 5 5. (A `uint64` above `int64` is `OutOfRange`: the one failure left, listed in rule 2. An unsigned
64-bit count could be refined `<=? int64.max`; a real header uses `u32`, as in 2.) Go
`time.Unix(int64(s), int64(n))`, Rust `UNIX_EPOCH + Duration::new(s, n)`, Python `datetime.fromtimestamp(s + n/1e9, UTC)`.

### 8. HTTP cache with `stat` mtime

```dewy
fresh = (path:string max_age:Duration):>bool => {
    let st = fs.stat(path) ?? return false
    let mtime = time.from_posix(st.mtime_sec nanos=st.mtime_nsec) ?? return false
    now.nominal - mtime <? max_age
}
```

5 5 4 5 5. The 4 on concise is outside this proposal: `fs.stat` should hand back an `Instant` itself, and then no
conversion line exists. Reported, not acted on. Python `os.path.getmtime(path)` is a float; Go
`info.ModTime()` is a `time.Time`.

### 9. Sorting events from several sources

```dewy
let events = [
    Event[at=time.from_posix(1700000000) kind="seconds"]
    Event[at=time.from_posix(1700000000123 unit=1ms) kind="millis"]
    Event[at=instant"2023-11-14T22:13:20.5Z" kind="text"]
]
let ordered = events.sort_by((e) => e.at)
```

5 5 5 5 5. Everything becomes an `Instant` at the edge and compares exactly; the constants fold, so there are no
`or_throw`s. Python needs `datetime` and `tz` on all three or it raises on the comparison; TypeScript compares
numbers of mixed unit by hand.

### 10. Round trip

```dewy
round_trips = (t:Instant):>bool => match t.strict_posix {
    [s n] => time.from_posix(s nanos=n) =? t
    InLeapSecond | OutsideCoverage | OutOfRange => true   # no POSIX name for it
}
```

5 5 5 5 4. The 4 on complete is inherent: a count cannot name a leap second or a year before 1961, and the
careful twin says so instead of inventing an answer. `t.posix` alone would silently repeat a second, which a
round-trip test must not accept. Python and Go cannot express the second at all; Rust and Swift have no
leap-second model.

### 11. Data before 1970

```dewy
const landing = time.from_posix(-14182940)        # a compile-time Instant: 1969-07-20T20:17:40Z
let late = time.from_posix(-283996801)            # error: before 1961, no UTC label exists
```

5 5 5 5 5 for the first line: a negative count is ordinary, and the constant folds to the reference value in
time.md (`-235107732425406200` ns). The second is a compile error with a fix-it (read the count as a TT civil
label through `time.science`). For runtime counts the union is the 1900-style data case (born in 1890, stored
as a Unix timestamp):

```dewy
born = time.from_posix(-2398291200) ?? return "before 1961"   # OutsideCoverage, visible
```

4 5 4 5 3. Completeness 3 is inherent to the design and judged right. Python, Java, Go and JavaScript accept 1890 by
extending UTC backwards, which gives an answer a few seconds from the real one and hides that no clock agreed on
"UTC" then. Here `OutsideCoverage` is one visible value, and a historian uses a calendar `Date` instead (the
data is a date, not an instant). Two-question test: pre-1961 stamps are rare (1), and the adjustment is a `??`
or a `Date` (2), so the failure stays.

### 12. Microseconds and nanoseconds (Kafka, Go `UnixNano`)

```dewy
let us = time.from_posix(msg.timestamp_us unit=1us)
printl"{us.posix_count(1ns)}"       # a Go-style UnixNano string
```

Pass 1: 3 3 3 5 5 (no spelling; `us * 1000` through `nanos` overflowed `int32`-minded readers). Final 5 5 5 5 5 for
`unit=`. The second line ends the task for an instant outside 1678-2262 (rule 4); Go's `UnixNano` instead
returns an undefined wrapped value there, so this is the safer behavior. Rust `timestamp_nanos_opt()`,
Python `time.time_ns()`.

### 13. Leap-second log

```dewy
let t = utc"2016-12-31T23:59:60.5".nominal
printl(t.posix)                       # [1483228799 500000000]: same second as 23:59:59.5
match t.strict_posix {
    [s n] => printl"posix {s}.{n}"
    InLeapSecond => printl"leap second, no POSIX name"
    OutsideCoverage | OutOfRange => ()
}
```

5 5 5 5 4. Complete 4 is inherent: POSIX has no name for the leap second. `.posix` gives the Linux answer, and
`strict_posix` reports that there is none; each is the one right behavior for its use (a log line must be total;
a verifier must not guess). Python and Go repeat the second without saying so; Java has `Instant` leap smear only.

## Alternatives considered

**B: `from_posix(since:Duration)` and `t.posix` as a `Duration` since the epoch.** Rejected for output and for
input.

- Output. A `Duration` is an elapsed time. `t.posix` is a UTC label count, which omits the 27 leap seconds since
  1972. So `a.posix - b.posix` and `a - b` differ across a leap second, and the first is a number that
  looks like elapsed time and is not. That is exactly the silent bug time.md exists to prevent ("arithmetic
  ignores leaps" is stated for labels on purpose, and the type for the label count is an integer).
- Input. `from_posix(ms*1ms)` is concise but takes any `Duration`, including `now - start`, with no
  complaint. The `unit=` form gives the same millisecond case in the same length and accepts only integers,
  which is what these counts are on the wire.
- Cost. The whole benefit of B (`t.posix // 1s`, `t.posix.ticks(1s)`) is covered by `t.posix.seconds` and
  `posix_count(unit)`, and neither can be fed to a deadline.

**Both (overloads on int and `Duration`).** Rejected: two ways to say one thing, and the second one carries the
elapsed-time confusion. Discoverability is no better.

**`from_posix` total, reading pre-1961 as a TT label (as `posix` does).** Rejected for input: bad data would
silently turn into an instant. The round trip is not hurt, since `strict_posix` reports `OutsideCoverage`. Easy to
add later as one fix-it if 11 proves common.

**`nanos` as a label fraction.** Rejected: era-dependent and the source of `OffGrid`.

**`from_unix` and `.unix`.** Rejected by the cold read (unexplained aliases).

**`posix` as a record with `.ms`, `.us` members.** Rejected: more names, and a method form is the same as
`posix_count`.

## Two-question test

- `from_posix` plain for proven counts, union otherwise: the common path (a header field, a constant, a
  guarded input) has no failure to handle, and an unproven JSON number meets one visible `??`. Adjusting is the
  existing guard or fallback. Taken.
- `.posix` total: a stamp for a log line or a database must never fail. Taken; the careful twin is for
  verifiers.
- Leap second repeats the previous second in `.posix`: matches Linux, and `strict_posix` is one name away.
  Taken.
- Pre-1961 `.posix` as a TT label: the one guess, already accepted for `in_zone`. Provisional with it.
- `nanos` added on the axis, `unit` constant-only: internal rule choices, reversible.

## Grade summary

| Program | Pass 1 | Final |
|---|---|---|
| 1 Log stamp | 5 5 5 5 5 | 5 5 5 5 5 |
| 2 `u32` header | 4 5 4 3 5 | 5 5 5 5 5 |
| 3 JWT compare | 5 5 5 5 5 | 5 5 5 5 5 |
| 4 JWT shown | 5 5 4 4 5 | 5 5 4 5 5 |
| 5 JS milliseconds | 3 3 3 5 5 | 5 5 5 5 5 |
| 6 Database rows | 4 5 4 3 4 | 5 5 5 5 5 |
| 7 Binary protocol | 3 4 4 3 5 | 5 5 5 5 5 |
| 8 `stat` mtime | 5 5 3 5 5 | 5 5 4 5 5 |
| 9 Sorting | 5 5 5 5 5 | 5 5 5 5 5 |
| 10 Round trip | 5 5 4 5 3 | 5 5 5 5 4 |
| 11 Pre-1970 | 4 5 4 5 3 | 4 5 4 5 3 |
| 12 Micro/nanoseconds | 3 3 3 5 5 | 5 5 5 5 5 |
| 13 Leap-second log | 5 5 5 5 4 | 5 5 5 5 4 |

Remaining sub-5 marks: 4 (concise, untrusted input must be named), 8 (outside this proposal), 10 and 13
(a count cannot name a leap second), 11 (no UTC before 1961 by design). All are inherent to the data or owned by
another API.

## New names beyond `from_posix`, `posix`, `strict_posix`, `InLeapSecond`

For a cold read:

- `posix_count` (as in `t.posix_count(1ms)`): read as an integer count in that unit?
- `unit` (named argument of `from_posix`, `from_posix(ms unit=1ms)`): read as the unit of `ms`?
- `nanos` (named argument, no longer positional; seen already in the brief but not cold-read as a named argument).
- `OutsideCoverage` and `OutOfRange` already exist and are reused.

## Names tested cold

Two rounds, three fresh readers each, names only. Every reader read `time.from_posix(seconds nanos)`,
`t.posix` (a pair of whole seconds and nanoseconds), `from_posix(count unit=1ms)`, `nanos=`,
`t.posix_count(1ms)` and `t.strict_posix` (fails inside a leap second) correctly, at confidence 3 to 4.
`time.from_unix` and `t.unix` were read as unexplained aliases, and `.unix`'s type was unclear (confidence 2),
so they were dropped. One reader worried a positional second argument could be milliseconds, which made
`nanos` named-only.
