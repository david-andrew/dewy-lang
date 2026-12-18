# Library surface from domain sweep 11, round 1

Domain sweep 11 ported eighteen pure-Python stdlib modules (heapq, base64, urllib.parse, ipaddress, json.decoder, string.Template, quopri and others) and listed the library members and forms it missed.
This round checks each against the existing surface, tests the new names on readers with no context, and writes programs with the new forms.

## What was already there

| Sweep item | Existing spelling or decision | Outcome |
|---|---|---|
| `min(xs default=x)`, `max(xs default=x)` | D50 Q1 in open_decisions.md proposes exactly this (with `min_by`/`max_by`), dogfooded 49/50 | Dropped here; the sweep's textwrap port is new evidence for D50 |
| `\xNN` in `b"…"` | D71 Q4 in open_decisions.md proposes exactly this (`b'…'` too), dogfooded with 10 programs; `0x"ff00"` already spells all-hex bytes | Dropped as a new item; quopri and four programs below are new evidence for D71 Q4 |
| An iterator cursor (`iter`/`next`) | Generators' `.next` was cut from version 1 on purpose; a one-step pull is a loop that returns from its first step (decisions.md, generators Q4) | Dropped: the idiom below covers heapq.merge |
| A quoting form | Printing shows a string quoted only inside a structure (`["a\tb"]`); `$breakpoint` quotes strings; `fmt` has no quoting type; nothing gives one string's quoted form | New name, tested below |
| `text.is_ascii`, `int.bit_length` | Not present. D71 Q1 proposes `leading_zeros` on fixed-width integers only; `bit_length` also works on `int` | New names, tested below |
| A named group from a `Match` | Named groups are ruled a standard feature; no member reads one by name | New name, tested below |
| An anchored match at a position | `s.find(re start)` searches from `start`; `^` anchors to a line start, not to `start`; D73 Q1 makes `start` count characters | New name, tested below |

### The iterator idiom (item 7)

An `iterable<T>` parameter is borrowed, so it can't be kept in a generator that outlives the call; that is the design, not a gap.
The two shapes heapq.merge needs are both writable today:

```dewy
# sorted arrays: the cursor is an index
merge = (...runs:array<array<int>>):>generator<int> => lazy { … runs[i][pos[i]] … }

# generators: pull one value with a loop that returns from its first step
pull = <T>(@g:generator<T>):>T? => {
    loop x in g { return x }
    none
}
merge2 = (a:generator<int> b:generator<int>):>generator<int> => lazy {
    let ga = a
    let gb = b
    let x = pull(@ga)
    let y = pull(@gb)
    …
}
```

`merge2` runs today. Two problems turned up on the way, both bugs or messages rather than surface:
- an `array<generator<int>>` literal fails inside `lib/core/array.jo` with "cannot copy a generator", so an N-way merge over generators can't be written yet;
- pulling from a generator parameter inside `lazy` says "capture it explicitly" and offers `($capture a)`; the fix that works is rebinding it (`let ga = a`) first.

## Cold read

Three fresh readers, each given the entries shuffled, with only this context: `s` is `a"b<TAB>c`; `t` is `"ab 12 34"`, `re` is `regex(r"\d+")`, `pos` is 2 (the space); `m` is the match of `(?<year>\d{4})-(?<month>\d\d)` in `"due 2026-10-19"`; `k` is an `int64` holding 37.
Each said what the entry gives, what happens when it can't, and a confidence from 1 to 5.

| Entry | Reader 1 | Reader 2 | Reader 3 | Verdict |
|---|---|---|---|---|
| `"naïve".is_ascii` | false (5) | false (4) | false (5) | pass |
| `"".is_ascii` | true (4) | true (4) | true (5) | all expect true |
| `k.bit_length` | 6 (4) | 6 (3) | 6 (4) | pass |
| `k.bit_width` | 64, the type's width (3) | 6 (3) | leans 64 (2) | fail |
| `k.bits_needed` | 6 (4) | 6 (2) | 6, unsure of a sign bit (3) | pass, weaker |
| `k.significant_bits` | 6 (2) | 6 (2) | 6 (3) | pass, weak |
| `m.group("year")` | "2026" (4) | "2026" (3) | "2026" (5) | pass, best |
| `m.named["year"]` | "2026" (3) | "2026" (3) | "2026" (5) | pass |
| `m["year"]` | "2026" (3) | "2026" (3) | "2026" (5) | pass |
| `m.year` | "2026" (3) | "2026" (3) | "2026"; may clash with `start`, `text` (4) | pass, with a clash |
| `m.groups["year"]` | "2026" (3) | unsure groups is by name (2) | "2026"; groups may be positional (4) | weak |
| `m.named["day"]` (absent) | Missing or error (3) | Missing or error (2) | compile error if the pattern is known (3) | split |
| `t.match_at(re pos)` | Missing (3) | Missing (2) | Missing (4) | pass |
| `t.find(re pos anchored=true)` | Missing (3) | Missing (2) | Missing (4) | pass |
| `t.match(re pos)` | Missing (3) | Missing (3) | Missing; JS readers may expect a search (3) | pass, but `match` is a keyword |
| `t.find_at(re pos)` | "12", a search (3) | "12", a search (3) | leans "12" (2) | fail: read as a search |
| `t.find(re pos)` (today, control) | "12" (4) | "12" (2) | "12" (4) | correct |
| `s.quoted` | `"a\"b\tc"` (3) | `"a\"b\tc"` (3) | quoted; unsure it escapes (3) | pass |
| `s.repr` | `"a\"b\tc"` (4) | `"a\"b\tc"` (2) | quoted; Python's single quotes? (4) | pass |
| `s.debug` | `"a\"b\tc"` (3) | `"a\"b\tc"` (3) | quoted; might print (3) | pass |
| `fmt'q'(s)` | quoted (2) | quoted (1) | quoted (2) | fail on confidence |
| `s.literal` | quoted (3) | a regex-escaped form (2) | quoted (3) | fail |
| `s.escaped` | escapes, no quotes (3) | escapes, no quotes (2) | escapes, no quotes (3) | a different function |

Kept: `is_ascii`, `bit_length`, `group(name)` (with `named[…]` as the alternative), `match_at` (with `anchored=true` as the alternative), `quoted` (with `repr` as the alternative).
`m["year"]` passed but invites `m[0]`, which would mean the whole match in Python and the first group in Dewy's `groups`; `m.year` collides with `start`, `end` and `text`.
`quoted` is preferred over `repr` as the familiar word (D38 Q2); its one doubt, whether it escapes, is the documented behaviour.

## The forms

### Optional groups by pattern shape (the refinement)

For a literal pattern (or a constant holding one), `m.groups` is a tuple typed by the pattern:
- a group that takes part in every successful match is `string`;
- a group inside `?`, `*`, `{0,…}`, a lazy `??`, an optional enclosing group, or one branch of an alternation is `string?`, none when it took no part;
- a group under `+` or `{1,…}` is `string` (it holds its last repetition).

A run-time `Regex` gives `array<string?>`. A group's participation is a fact about the match, so the compiler also narrows by it:
- groups that always take part together (the same branch, none under its own `?` or `*`) narrow together: after `key isnt? none`, `value` is `string`;
- in an alternation whose every branch has a group and which is not itself optional, exactly one branch's groups take part: after `num` and `name` are none, `op` is `string`.

Named groups read through `m.group("name")`, typed the same way; they also count in `m.groups` by position.
A literal pattern without that name is a compile error; a run-time pattern gives `Missing` for an unknown name.
`replace(re "$2")` keeps substituting `""` for a group that took no part.

This is Swift's typed regex captures (`Regex<(Substring, Substring?)>`), plus the two narrowing facts, which Swift lacks.

### The sweep's form

Every group is `string?` (`Match.groups:array<string?>`), as Python, Rust and TypeScript type them.
Every read of a group that always takes part needs `?? ""` or a test.

## Dogfood programs

Fourteen programs, in [domainsweep11-r1/](domainsweep11-r1/).
Each is written with the proposed features. A line ending in `#P` and the feature numbers needs a proposed feature; the `#T` lines after it are today's spelling of the same thing, and `#A` notes what the sweep's all-optional form would need there.
Today's form of every program (each `#P` line replaced by its `#T` lines) compiles and runs without `$runtime_checks`; the `#P` lines are the only ones not compiled.

Feature numbers: 1 `is_ascii`, 2 `bit_length`, 4 `m.group(name)`, 5 `match_at`, 6 `quoted` or `\xNN` in `b"…"`, 8 optional groups.

| Program | What it is | Features |
|---|---|---|
| p01_numscan | json.scanner's number scanner: anchored at a position, optional fraction and exponent | 5, 8 |
| p02_template | string.Template.substitute: four alternation branches, one an empty group | 4, 6, 8 |
| p03_logscan | log levels per host; four required groups and an optional module | 6, 8 |
| p04_urlsplit | urlsplit by RFC 3986's pattern: `http://h/?` (empty query) against `http://h/` (none) | 1, 6, 8 |
| p05_semver | semantic versions: optional pre-release and build | 6, 8 |
| p06_png | PNG chunk writer and reader with CRC-32 | 6 (bytes) |
| p07_dns | DNS query encoder tested against a known packet | 6 (bytes, quoted) |
| p08_quopri | quoted-printable encoder with binary test data | 6 (bytes, quoted) |
| p09_cidr | IPv4 networks with `/prefix` or `/netmask` | 2, 6, 8 |
| p10_ini | INI reader: one alternation for headers, pairs and comments | 4, 6, 8 |
| p11_lexer | calculator tokenizer, one alternation tried at each position | 4, 5, 6, 8 |
| p12_grep | grep with a pattern given at run time | 6, 8 |
| p13_msgpack | MessagePack encoder against the specification's byte strings | 6 (bytes) |
| p14_duration | `1h30m` durations, where an absent part counts as zero | 6, 8 |

### What today's spellings cost

- **p04** needs five lines to rebuild "did this part take part" from the URL's text, and the rebuild is wrong for a `?` inside a fragment. With optional groups it is one destructuring line.
- **p11**: the first draft of today's version left out the `m.start =? at` test after `find`, and printed `name:a name:b` for `a $ b`, silently skipping the `$`. `match_at` can't make that mistake, and `find` from each position is quadratic on a long input.
- **p02**: string.Template's `invalid` group is empty when it takes part, so today it is told apart from a group that took no part only by elimination.
- **p03**: a skipped line printed as `'garbage	line'` hides its tab; `.quoted` shows `"garbage\tline"`.
- **p09**: a hand-written bit-length loop.
- **p06, p07, p08, p13**: binary test data mixed with text needs spreads such as `[b"caf"... 0xc3 0xa9 b" costs "... 0xa3 b"5"...]`. `0x"…"` is fine for all-hex constants; the mixed ones are where `\xNN` pays.

### Extra lines under the sweep's form

From the `#A` notes, the sweep's all-optional form adds a `?? ""` or a test for a group that can't be none: p01 1 (`integer`), p03 4 (time, host, level, message), p04 1 (`path`), p05 3 (major, minor, patch), p09 1 (the octet loop), and p10 and p11 1 each (`value`, `op`) against the refinement after its iteration.
That is 12 lines across the 14 programs. p02, p12 and p14 read only groups that may be none, so the two forms write them alike.

## Grades

Obvious, discoverable, concise, safe by default and complete, 1–5, against Python, Go, Rust, TypeScript and Swift.

| Program | Obvious | Discoverable | Concise | Safe | Complete | Notes |
|---|---|---|---|---|---|---|
| p01 | 5 | 5 | 5 | 5 | 5 | `match_at` is Python's `pattern.match(s, pos)`; Go has no anchored-at-position call |
| p02 | 5 | 5 | 5 | 5 | 5 | the `invalid` empty group finally differs from no match |
| p03 | 5 | 5 | 5 | 5 | 5 | required groups need no handling, unlike Python's typed stubs, Rust's `Option` and TypeScript's `undefined` |
| p04 | 5 | 5 | 5 | 5 | 5 | Go returns `""` and needs `FindStringSubmatchIndex` to tell; here it's the type |
| p05 | 5 | 5 | 5 | 5 | 5 | |
| p06 | 5 | 5 | 5 | 5 | 5 | `b"\x89PNG\r\n\x1a\n"` as in Python, Rust, Go and C |
| p07 | 5 | 5 | 5 | 5 | 5 | the expected packet is one literal |
| p08 | 5 | 5 | 5 | 5 | 5 | |
| p09 | 5 | 5 | 5 | 5 | 5 | `bit_length` is Python's; Go `bits.Len`, Rust `BITS - leading_zeros`, Swift `bitWidth - leadingZeroBitCount` |
| p10 | 5 | 5 | 5 | 5 | 5 | 4 for concise before the iteration: `value` is in `key`'s branch but needed `?? ""` |
| p11 | 5 | 5 | 5 | 5 | 5 | 4 for concise before the iteration: the last branch's `op` needed `?? ""` |
| p12 | 5 | 5 | 5 | 5 | 5 | a run-time pattern is all `string?`, as in every peer |
| p13 | 5 | 5 | 5 | 5 | 5 | |
| p14 | 5 | 5 | 5 | 5 | 5 | none and `""` mean the same here; `int(g ?? "0")` is shorter than today's test |

70 of 70 marks at 5 after one iteration. Before it, p10 and p11 had 4 for concise; the iteration added the two narrowing facts (groups that take part together, and exactly one branch of a non-optional alternation), which are prover facts, not surface.
The sweep's all-optional form, graded on the same programs, loses concise on p01, p03, p04, p05, p09, p10 and p11 (3 or 4) and obvious on p03 and p05 (a required group typed as maybe absent reads as a pattern bug).

## Recommendations

1. `text.is_ascii`: true when every byte is below 0x80, and true for `""`. All three readers expected true for empty text, as Python and Rust give, though `is_alpha` and its family are false for empty text. The difference goes in the guide beside the family.
2. `x.bit_length` on `int` and every fixed-width integer: the bits needed for `abs(x)` without leading zeros (0 for 0; Python's rule for negatives). On a fixed width it is proven in `0..width`, and for `x >=? 0` it is `width - x.leading_zeros` (D71 Q1).
3. `m.group("name")` for a named group, typed as `groups` is. A literal pattern without that name is a compile error; a run-time pattern gives `Missing`. Alternative: `m.named["name"]`.
4. `s.match_at(re pos)`: a match that starts exactly at `pos` (default 0), or `Missing`. `pos` counts as `find`'s start does (characters under D73 Q1). Alternative: `s.find(re pos anchored=true)`. Not `find_at` (read as a search) and not `match` (a keyword). Considered: `\G` in the pattern (PCRE, Java, .NET), which keeps the anchoring out of the call but isn't in RE2-family engines, and json's scanner reuses its patterns for searches.
5. `x.quoted`: the text as Dewy writes it inside a structure, with double quotes and escapes (`"a\"b\tc"`), so control characters and quotes in a message stay visible. Every type has it, giving the form the value prints with inside an array, so generic code (graphlib's `node {node!r}`) quotes text and prints numbers as numbers. Alternative: `repr`.
6. Optional groups by pattern shape, as above, replacing today's `""` for a group that took no part. The two narrowing facts and the typed `groups` tuple are taken as compiler work; the tuple also carries the group count that cost the sweep 8 "group count not in the type" errors when a `Match` passed through a callback or helper.

## Found on the way (not this design)

- A recursive function with an inferred return type that reads a field of its own `or_throw` result (`g((parse("ab") or_throw).address)`) crashes at run time ("memory access at 0x18"); an explicit return type fixes it.
- `file.get_be(at 4)` is a `uint64`, and nothing knows it is below 2^32.
- An `array<generator<T>>` literal fails inside `lib/core/array.jo`.
