# Q1 dogfood: a loop as an argument is a stream

None of this was run: commands were blocked in this session. Each `NN-*.today.dewy` beside its program is marked "not run" and the coordinator will run them. Every proposed-form judgement below is on paper, against the draft design. Grades are five digits: **obvious, discoverable, concise, safe by default, complete**. Each is scored 1–5 against Python, Go, Rust, TypeScript and Swift.

| # | Program | What it does | Grade | After change | Change |
|---|---|---|---|---|---|
| 01 | sonar-sweep | AoC 2021 d1: zip a list with its tail, count rises; window sums | 44454 | 55455 | `count` reduction (new name, flag) |
| 02 | calorie-counting | AoC 2022 d1: `max(... sum(...) default=0)`; top 3 needs brackets | 54555 | 55555 | `sorted(loop ...)` accepts a stream |
| 03 | door-code-short-circuit | `any` over `1..` with an expensive body; the "which n" case | 54352 | 55555 | `first(loop ...)` (natural extension, flag) |
| 04 | config-side-effects | validator body prints; bare vs bracketed `all`/`any` | 33535 | 44545 | warn on effects in a bare loop passed to all/any/first; `lazy loop` silences |
| 05 | day3-grid-fact | David's day 3: `if not all(...) return`, `stack`, shaped grid, raw indexing | 54554 | 54554 | none: the guard loop stays the form that says where the input is bad |
| 06 | seat-map-indexing | all() fact proves `rows[y][x]` and neighbour reads | 34435 | 44455 | warn when `and` zips two integer ranges |
| 07 | weather-user-function | bare loop to own `array<float64>` helper; own `generator<T>` helper | 45453 | 55455 | targeted fix-it; array argument fits `generator<T>` (flag) |
| 08 | csv-table-join | `max(... default=4)` column width, `(loop ...).join(", ")` | 54555 | 54555 | none |
| 09 | access-log-early-exit | `set`, `sum`, `any`, `max`; parse with `or_throw` | 34352 | 55555 | allow exits inside loop arguments to library reductions |
| 10 | arena-min-max | filtered `min` with `default=`, unfiltered `max`, several values per step | 44454 | 55455 | no `default=` needed when the stream is proven nonempty |
| 11 | sprite-atlas-assert | `$runtime_assert all(loop ...)` then proven pixel indexing | 55554 | 55555 | failure message names the false conjunct and its values |
| 12 | parsing-edges | keyword rule, lambda in body, `.all` vs `all()`, varying-count call | 44545 | 44555 | a body followed by another argument is a parse error |
| 13 | tile-map-stack | `stack(loop r in rows r.chars)`, border `all`, find the player | 54553 | 54555 | `first` (as 03) |
| 14 | passports-dict-keys | `if not all(loop k in REQUIRED k in? d) continue` proves `d["byr"]` | 54555 | 54555 | none (prover breadth: see issue 9) |

Overall, the core is right. A bare loop argument reads the way David wanted, it costs no allocation, and anyone who knows Python generator expressions already understands it. It shines on filters, zips, nesting and several values per step: `max(loop elf in elves sum(loop c in elf.split'\n' int(c) ?? 0) default=0)` has no clumsy part. For a plain predicate, the `xs.all(x => P(x))` that works today is just as short. The weak points are around the edges, not the core. The worst is that the most common AoC line, `sum(loop l in lines int(l) or_throw)`, is an error. Next, the most common reason for an infinite source ("find the first n") has no reduction. Last, one pair of brackets silently decides which side effects happen.

## Per-program notes

**01 sonar-sweep.** `sum(loop a in depths and b in depths[1..] if b >? a 1)` works, but "count" spelled as a sum of 1 reads like a trick. Python: `sum(b > a for a, b in zip(d, d[1:]))`. Rust: `d.windows(2).filter(|w| w[1] > w[0]).count()`. Swift: `zip(d, d.dropFirst()).filter { $0 < $1 }.count`. The depths still go in brackets, which is right: they are indexed and sliced twice. They are also parsed with `or_throw`, which only works eagerly. Change: `count(loop ... b >? a)` counts the true values. Under 5 on obvious and concise until then. `count` is a new name, so it needs a cold naming test.

**02 calorie-counting.** Part 1 is a clean 5. Part 2 is the "brackets are right" case: the totals are kept, sorted and sliced. The first thing I tried was `sorted(loop ...)`, and it hits the array<T> error. `sorted` builds a new array anyway, so taking a stream costs nothing extra, the same as `set` and `stack`. Change: `sorted` (and any library function whose job is to build a new collection from all of its input) takes a stream. Discoverable 4 → 5.

**03 door-code-short-circuit.** `any(loop n in 1.. ok(key n))` terminates and skips the expensive steps. That's the design working. But the puzzle asks *which* n, and nothing returns it, so you are back to `loop n in 1.. { if ok(key n) { ...; break } }`. Python: `next(n for n in count(1) if ok(n))`. Rust: `(1..).find(|&n| ok(n))`. Change: `first(loop ...)`, under the same `default=` rule as `min`/`max`. An infinite source can only end by yielding, so it needs no default and gives `T`. A finite one needs `default=` or a nonemptiness proof. `xs.first` already exists on arrays, so this is a natural extension, but the infinite-source rule is new semantics: flag it. Concise and complete go 3/2 → 5.

**04 config-side-effects.** `all(loop s in settings check(s))` prints one complaint and `all([loop s in settings check(s)])` prints three. Both are correct and the design states it, and Python has the same trap. But a reader can't tell whether the brackets were deliberate, and a "remove the needless allocation" cleanup silently changes the output. Dewy knows effects (effect rows), so it can do better than Python. Change: warn when a bare loop whose body has visible effects (printing, I/O, `@` writes, `$capture @`) goes to a short-circuiting reduction (`all`, `any`, `first`). Writing `lazy loop` says "I mean it" and silences the warning. Brackets say "run every step". This uses only existing constructs. Obvious and safe 3 → 4. It can't reach 5: one pair of brackets still carries the meaning.

**05 day3-grid-fact.** With the design, David's main becomes: the guards, then `chars = stack(loop line in lines line.chars)`, then `grid:array<bool length=[size size]> = chars .=? "#"`. The `$runtime_assert i <? grid.shape[0]` he complained about is gone, and raw `lines[r][c]` indexing is proven. Three gaps remain:
- `if not all(...) return error"grid is not square"` can't say which line. The located form is still `loop i in 0.. and line in lines if line.length not=? size return error"line {i} ..."`, and it proves the same fact. Document both and leave it.
- The character check is a second pass, and the fact `every c: c is? '.'|'#'` does not narrow the element type. So David's `match c` still needs its `_ =>` arm. A natural extension: an all() fact of the form `x is? U` narrows the elements of a collection built from those values (`array<'.'|'#' ...>`). Report only.
- My first draft wrote `loop r in [0..size) and c in [0..size)`, which is the diagonal (see 06).

**06 seat-map-indexing.** The fact from `all(loop r in rows r.length =? w)` has to reach `rows[y][x]` inside a nested loop argument, and `rows[y+dy][x+dx]` under a range guard. That's the indexing the brief asked about, and the design covers it. The real hazard: I wrote `loop y in [0..h) and x in [0..w)` for the cross product, in two programs. `and` zips. The code type-checks, proves, and gives a wrong answer. A loop argument wants a single expression, which pushes you toward one header. The correct nesting, `sum(loop y in [0..h) { loop x in [0..w) ... })`, ends in `}})`. Change: warn when `and` zips two integer ranges. Two lockstep index ranges are almost never meant (`i` used twice is the diagonal). Obvious and safe 3 → 4.

**07 weather-user-function.** `average(loop r in log if ... r.temp)` against `average(xs:array<float64>)` is the error the brief asked me to judge. The error is right: the collection would be a hidden allocation, and `average` needs `.length`. But the draft's two fix-its are not equally good, and here "take generator<T>" is wrong. The compiler can tell, because the parameter is used for more than one `loop x in xs`. Changes:
- Offer the generator fix-it only when the callee uses the parameter solely as one loop source.
- The reverse direction is worse. My own `spread(xs:generator<float64>)` can't take `temps`, an array, without `temps...`. A program's own stream helper should take arrays the way `sum` does. Recommend: an array argument fits a `generator<T>` parameter by yielding its elements. That's a semantic choice, so flag it.

Peer: Python just works (`statistics.mean(r.temp for r in log)`). Rust needs `.collect::<Vec<_>>()`. Complete 3 → 5.

**08 csv-table-join.** `width = max(loop r in rows r[0].length default=4)` and `(loop r in rows r[0]).join(", ")` both read well. Python: `max((len(r[0]) for r in rows), default=4)`, with an extra pair of parentheses Dewy doesn't need. `", ".join(r[0] for r in rows)`. The prover has to carry `r.length =? 3` from the guard into a later statement loop's `r` and into a nested loop argument. Discoverable 4: some people will try `join(loop ... sep=", ")`, and the error should point at the method form.

**09 access-log-early-exit.** This is the worst one. `bytes = sum(loop f in fields int(f[4]) or_throw)` is what everyone writes, and the draft makes it an error, since `return`, `break` and `or_throw` are banned in a loop argument. The fallback is either brackets, which allocate an array only to sum it, or `?? 0`, which silently counts bad input as zero: the unsafe choice becomes the convenient one. Python raises through the generator. Rust: `.map(|s| s.parse()).sum::<Result<i64,_>>()?`. Change: library reductions are lowered in place at the call (they have to be anyway, to cost nothing). An exit in the loop body is then an ordinary exit of the caller, run where it is written. Keep the error only for a program's own `generator<T>` callee, with the fix-it `[loop ...]`. Also, `max(loop f in fields int(f[3]) ?? 0 default=0)` puts two different "otherwise" values side by side. That's legal and minor, but it reads badly.

**10 arena-min-max.** `min(loop f in party if f.alive f.hp default=0)` is good. The draft doesn't say what `max(loop f in party f.speed)` with no `default=` does. Change: without `default=`, the stream must be proven nonempty, the same obligation `max(xs)` has today. It's proven when the source is proven nonempty and every step yields (no filter, no `continue`). Otherwise it's a compile error with the fix-it `default=`. `max(loop f in party { f.hp f.speed } default=0)` (several values per step) works and is nice. Counting is again `sum(... if f.alive 1)` (see 01).

**11 sprite-atlas-assert.** `$runtime_assert all(loop t in atlas t.w =? 16 and t.h =? 16 and t.pixels.length =? 256)` then `t.pixels[y*16 + x]` with no check. This is the best case in the set. Python and Go can't prove anything, and Rust can't avoid the bounds checks without `unsafe`. One detail: "reports the first failing element" here would print a record holding 256 pixels. The message should give the step number and the conjunct that failed with its operand values, as `$expect` does: `step 2: t.h =? 16 is false (t.h = 8)`. Complete 4 → 5.

**12 parsing-edges.** The keyword rule (`... it.name.length default=0`) reads correctly cold. A lambda inside the body (`it.tags.count(t => t =? "camp")`) is safe because it sits inside its own parentheses. The danger is `report(loop it in stock it.name "; ")`. If that ever parses as two values per step and `sep` has a default, it silently interleaves `"; "` into the names. Change: a bare loop body followed by another positional expression is a parse error with the fix-it `report((loop ...) "; ")`. A survey note suggests `[loop x in xs x 9]` doesn't parse today, so pin that down as a rule. `sum(squares(10))` (a call whose count varies) works. But `any(candidates())` over a function that expresses values without `lazy` runs every step first, which will surprise people who think of it as a generator. A note in the guide is enough.

**13 tile-map-stack.** `tiles = stack(loop r in rows r.chars)` then `walls = tiles .=? "#"`, and the border check `all(loop c in [0..w) walls[0 c] and walls[h-1 c])`, are both 5s. "Where is the player" needs `first` again: `(pr pc) = first(loop r in [0..h) { loop c in [0..w) if tiles[r c] =? "@" (r c) }) ?? return error"no player"`. Edge case: `stack` of zero rows has no width unless a fact supplies it (`=? size`). The design should say what `stack` of an empty stream gives.

**14 passports-dict-keys.** `if not all(loop k in REQUIRED k in? fields) continue` then `fields["byr"]` with no `get`. That's a big win over today's `fields.get("byr") ?? ""` chains, and Python only "wins" by raising `KeyError`. It depends on the prover instantiating the ∀ fact at constant elements of a constant array. That's not in the draft's wording ("every x in xs: P(x)"), so test it.

## Design issues found (ranked)

1. **Exits are banned inside loop arguments.** `sum(loop l in lines int(l) or_throw)` is the 80% AoC parse line, and the ban pushes people to `?? 0` (silently wrong) or brackets (allocation). Library reductions are lowered in place, so the exit is free to allow.
2. **There is no `first` (find).** `any` answers whether, not which. Finding the first n on an infinite source is the main reason to write one (03, 13). `count` is the same kind of gap (01, 10).
3. **One pair of brackets decides which side effects run (04),** with no diagnostic, and a cleanup that drops "needless" brackets changes behaviour. Effects are known statically, so warn.
4. **`min`/`max`/`first` without `default=` are unspecified.** Proposal: a nonemptiness obligation, proven for an unfiltered loop over a nonempty source.
5. **Library and user functions are asymmetric (07, 02).** An array can't be passed to one's own `generator<T>` parameter, and the fix-it for an `array<T>` callee can suggest the wrong fix. `sorted` should take a stream, as `set` and `stack` do.
6. **`and` zips, and it's tempting to use it as a product inside one-expression loop arguments (06).** I made the mistake twice. It's silent and wrong.
7. **A bare body followed by another argument has to be an error (12),** never several values per step.
8. **`if not all(...) return error` loses the location (05).** The guard loop stays the located form; document that. `$runtime_assert` should name the false conjunct and its values (11).
9. **The prover needs breadth, or the fact is useless in practice.** The fact has to reach:
   - a later statement loop's element (08),
   - a nested loop argument (06, 08),
   - `rows[y]` for a computed `y` (06),
   - a record's fields (11),
   - constant elements of a constant array, for dictionary keys (14),
   - narrowing to a literal union (05, an extension).
10. **The empty `stack` width is unspecified (13).** And `?? 0 default=0` side by side reads poorly (09).

## Changes recommended

| Change | Kind | Unblocks | Reversible | Adopt |
|---|---|---|---|---|
| Allow `return`/`break`/`continue`/`or_throw`/`?? return` in a loop argument to a library reduction, run where written (lowered in place); keep the error for a program's own `generator<T>` callee | semantics | 09, every parse-and-reduce | yes | **yes** |
| `first(loop ...)` → `T`; `default=` or a nonemptiness proof for finite sources; an infinite source needs neither | natural extension of `xs.first`; flag | 03, 13 | yes | **yes** |
| No `default=` → the stream must be proven nonempty (no filter, nonempty source), else an error with the fix-it `default=` | semantics (fills a gap) | 10 | yes | **yes** |
| Warn: bare loop with visible effects passed to `all`/`any`/`first`; `lazy loop` silences | diagnostic | 04 | yes | **yes** |
| `array<T>` callee fix-it: offer `generator<T>` only if the parameter is used solely as one loop source | diagnostic | 07 | yes | **yes** |
| A body followed by another positional argument is a parse error; fix-it parenthesizes the loop | parse rule | 12 | yes | **yes** |
| `$runtime_assert all(...)` failure: step number, the false conjunct, operand values | diagnostic | 11 | yes | **yes** |
| Warn when `and` zips two integer ranges | diagnostic | 06 | yes | yes |
| An array argument fits a `generator<T>` parameter (yields its elements) | semantics; flag for David | 07 | yes | yes, provisional |
| `sorted(loop ...)` (and other collection-building library calls) take a stream | natural extension | 02 | yes | yes |
| `count(loop ... cond)` counts true values | **new name**: cold naming test first | 01, 10 | yes | after the naming test |
| An all() fact of the form `x is? U` narrows the element type of what is built from those values | natural extension | 05 (drops `_ =>`) | yes | later; report only |

Names were not cold-tested (`first`, `count`). These programs were not dogfooded on a running compiler: every judgement above is on paper.
