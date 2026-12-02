# Dogfood: Advent of Code day 1 design round

Fifteen programs in [day01-programs/](day01-programs/): twelve Advent-of-Code puzzles and
three CLI tools. Every one runs today with `./tools/dewy` on its sample input
(all answers match the puzzle examples). Where an item isn't built
yet, it is emulated:

- `MessageError` is declared in each file;
- `product` is a local overload group;
- `int_base(t b)` stands for `int(t base=b)`;
- `fail"…"` stands for the `error"…"` shorthand.

`demo_w1_drop.dewy` emulates item 5's dropped failure with `;`.

The grades are for the round's surface as the real version would read, with
the emulation removed. Friction that has nothing to do with the round (mostly
index-bound proofs) is listed separately at the end and isn't in the grades.

## Grades

Columns: O obvious, D discoverable, C concise, S safe by default, Cm complete.
Items: 1 `?? continue/break/return`, 2 `MessageError` (2s = the `error"…"`
shorthand), 3 `int(text)`/`base=`, 4 `product`, 5 a bare failing statement.

| Program | Items | O | D | C | S | Cm | Below 5 because |
|---|---|---|---|---|---|---|---|
| p01_calories (blank-line groups, top 3) | 2 3 4 | 5 | 4 | 5 | 5 | 4 | D: nothing leads from `error("…")` to `MessageError`. Cm: `product` of `.length`s (`int64`) fails to compile under the round's "sum rule"; `int` failure at `main` doesn't say which text |
| p02_palette (hex colours) | 1 2 3 | 5 | 4 | 5 | 5 | 5 | D: the block fallback `?? { skipped.push(line); continue }` works but isn't documented |
| p03_binary (AoC 2021/3, base 2) | 2 3 5 | 4 | 5 | 5 | 3 | 5 | A bare `check_widths(rows)` would warn and drop the failure. On bad input the run then panics later in `ones` with no hint (demo_w1_drop) |
| p04_trees (grid, scenic product) | 2 3 4 | 5 | 5 | 5 | 5 | 5 | |
| p05_passwords (AoC 2020/2) | 2s 3 | 4 | 4 | 5 | 5 | 5 | Built with `error"…"`, matched with `is? MessageError`: two names for one kind |
| p06_sonar (stdin, `read_line() ?? break`) | 1 2 3 | 5 | 4 | 5 | 5 | 5 | D: `?? break` is found only by reading or by the proposed did-you-mean |
| p07_sections (ranges, report file) | 2s 3 5 | 4 | 3 | 4 | 3 | 4 | `path.write_text(…)` (`int \| FileError`) as a statement is an error whose only help is `;`, which silently drops the failure. The safe spelling is `or_throw;` |
| p08_adapters (AoC 2020/10) | 2 3 4 | 5 | 5 | 5 | 5 | 5 | (`product` of two counts is contrived; `a*b` is what one writes) |
| p09_bits (AoC 2021/16 BITS decoder) | 2 3 4 | 5 | 5 | 5 | 5 | 5 | The recursive signature `:>Packet \| MessageError \| ValidationError` needs the kind's name, which a named prelude kind gives |
| p10_toboggan (slopes, product) | 2 4 5 | 4 | 5 | 5 | 3 | 5 | Same as p03: the validator called bare |
| p11_trebuchet (AoC 2023/1) | 1 2 3 | 5 | 5 | 5 | 5 | 5 | `int(line[i]) ?? continue`; part 1 reports `is? MessageError` and goes on |
| p12_gears (AoC 2023/3) | 3 4 | 5 | 5 | 5 | 5 | 5 | |
| cli1_wc (argparse, many files) | 1 2 | 5 | 4 | 5 | 5 | 4 | The fallback block can't name why a file failed. `MessageError`'s sequential exit code here is 2, the same as argparse's usage error |
| cli2_nums (0x/0o/0b numbers) | 2 3 4 | 5 | 5 | 4 | 5 | 4 | Reading `0xff`/`1_000` (Dewy's literal forms) takes 7 lines of prefix handling. Python: `int(w, 0)`; Go: `ParseInt(w, 0, 64)` |
| cli3_column (CSV column stats) | 2s 3 4 5 | 4 | 4 | 5 | 4 | 4 | `index_of(name) ?? fail"…"` is a type mismatch (it must be `?? return fail"…"`), and the message doesn't suggest the fix. `write_text(…) or_throw;` as in p07 |

## Findings

### 1. `?? continue` / `?? break` / `?? return`

The most used item: 9 of 15 programs, and it never got in the way.
`int(c) ?? continue`, `read_line() ?? break` and
`int(text) ?? return MessageError["line {n}: '{text}' is not a depth"]` read as
well as Kotlin's `?: continue` and Zig's `catch continue`. They are shorter than
Rust's `let … else { continue }` and Swift's `guard let … else`, and much shorter
than Python's try/except and Go's `if err != nil`. No program wanted
`or_continue`.

Three things came up:

- **The block fallback.** `x ?? { skipped += 1; continue }` (p02, cli1, cli3) is
  the form you need when a skip also counts or logs. It works today, but
  LANGUAGE.md lists only `return x`, `break` and `continue`.
- **The fallback block can't see the error.** In cli1, "cannot read FILE"
  couldn't say *why*. That needs `if x is? error {…}` instead. Noted, not proposed.
- **A kind on the right of `??` is a mismatch.** `x ?? MessageError[…]` gives
  "expected int64, found MessageError". The fix is `?? return MessageError[…]`,
  and the message should say so.

### 2. `MessageError` (and `error"…"`)

Used in 14 of 15 programs, with no friction in the declared-kind form.
`return MessageError["need at least 3 elves, found {n}"]` is as short as
Python's `raise ValueError(…)` and Rust's `bail!(…)`, and shorter than Swift
(no built-in message error) or a Go sentinel.

`is? MessageError` and the union narrowing `is? MessageError | ValidationError`
then `.message` worked first time.

- **`main` printing only the message** is confirmed right. Today's output,
  `error: MessageError: no column 'cost'; …`, carries the kind's name as noise.
- **The exit code wanders.** By the sequential rule it was 9, 8 or 2 depending
  on the program. In cli1 it equals argparse's usage code 2, and in cli2 the
  `ValidationError` took 1. A one-off failure has no meaning a script could
  branch on, so it should pin `exit_code=1`, the Unix "general failure".
- **Interpolation shows the whole record.** `"{e}"` prints
  `MessageError[message="…"]`. Python's `str(e)` is the message. An `__as__`
  giving the message would match what `main` prints. Optional; it is a natural
  extension.
- **The shorthand `error"…"`** (p05, p07, cli3) is the most concise form, and it
  is what a newcomer types first: today `error("negative")` fails with
  "too many arguments (expected 0)". Three costs showed up:
  1. The kind still has to be named in signatures (p09's recursion needs
     `:>… | MessageError | …`) and in tests (`is? MessageError`). So the shorthand
     adds a second name; it doesn't remove one.
  2. `f"…"` is call syntax, so `error"…"` *is* `error(text)`. Next to D48's
     `int(text)` ("read an int from text"), `error(text)` would construct instead
     of read. That is the clash the round predicted, and it is real at every
     call site, not only in theory.
  3. Hover shows `MessageError` where the source says `error`.

  Grading both ways gives the declared form O5 D4 C5 S5 Cm5 and the shorthand
  O4 D5 C5 S5 Cm4. The difference is small. The did-you-mean below closes most
  of the discoverability gap without the second name.

### 3. `int(text)` and `base=`

Used in 13 programs. `int(line)`, `int(c) ?? continue`, `float64(cell)` and
`int(bits base=2)` read as Python and Swift do. `base=` was never misread (it
is Python's keyword). Rejecting a `0x` prefix when `base=` is given matches
Rust, Go and Swift.

- **The failure at `main` doesn't name the text.** It prints
  `error: ValidationError: must be a whole number`. The text is in `input`, but
  `main` prints only `message`, so an AoC run never says which line was bad
  (p01 with `2x`). `input_int` already says `'2x' is not a whole number`; the
  readers should put the text in the message the same way. This is part of the
  D48 change, so it belongs in this round.
- **Surrounding whitespace is rejected** (`int(" 5")`, `int("5 ")`), as in
  Rust, Go and Swift, though Python strips it. Strict is right, and the
  message could say "has spaces around it".
- **Reading Dewy's own literal forms** (`0xff`, `0b1010`, `1_000`) isn't
  covered. cli2 spent 7 lines on prefixes. This is a possible follow-up
  (Python `base=0`, Go base 0), not for this round.

### 4. `product`

Used in 8 programs. `product([loop v in views v.dist])`, `product(dists)` and
the gear ratio read naturally and pair with `sum`. Nobody reached for `prod`.

**The finding that changes the round:** the commonest AoC products are of
*lengths and counts*, and `.length` is `int64`. Examples: p01's group sizes and
AoC 2021/9's "multiply the sizes of the three largest basins". Under the
round's "fixed-width elements follow `sum`'s rule (an obligation that the exact
product fits)", `product(sizes)` doesn't compile: the emulation hit
"cannot prove exact integer result fits int64". As the round itself says, a
product's bound is almost never provable. Today even `sum` of runtime lengths
fails, with help that says to write the loop by hand.

### 5. A bare possibly-failing statement

Four natural cases came up:

- the validators `check_widths(rows)` (p03) and `validate(rows)` (p10);
- the writer `write_report(path lines)` (p07);
- David's `p1()` / `A()` in `main`.

In all four the wanted fix was `or_throw`, never a drop.

Under W1, p03 on a ragged input warns at compile time and then dies with
`panic: string index out of bounds in ones`, far from the cause and with no
mention of the validator's message (demo_w1_drop). The warning does appear on
every `./tools/dewy` run, so W1 is still Rust's acceptable model. Its proposed
text already puts `or_throw` first, which is right.

Two adjacent gaps:

- **A failing statement that also gives a value** stays a hard error, and its
  help offers only `;`. The everyday case is `path.write_text(s)` (`int |
  FileError`). `;` silently drops the `FileError`, so the error steers people
  into the unsafe spelling. The safe one is `or_throw;` (p07, cli3), which
  works but which no one would guess.
- **A bare `void | E` statement** would only warn, while a bare `int | E` one is
  an error. That inconsistency will surprise people.

## Recommended changes to the round

1. **Topic 1:** keep it as it is.
   - Add the block fallback (`?? { …; continue }`) to the same LANGUAGE.md
     sentence.
   - Keep the did-you-mean for `or_continue`, `or_break` and `or_return`.
   - When the right side of `??` is an error kind, add the help "did you mean
     `?? return E[…]`?"
2. **Topic 2:** adopt `MessageError` as recommended, plus three small changes:
   - pin `exit_code=1`;
   - `main` prints only the message (as proposed);
   - optionally, `__as__` gives the message so `"{e}"` matches.

   Hold `error"…"`. Add a diagnostic instead: `error("…")` and `error"…"` get
   "to fail with a message, return `MessageError["…"]`". If David still wants
   the shorthand, the item should say plainly that it is `error(text)` (a call),
   that it constructs where `int(text)` reads, and that the type stays
   `MessageError`.
3. **Topic 3:** approve D48 Q1 with `base=` (strict, no prefix). In the same
   change, put the text in the readers' messages (`'2x' is not a whole number`)
   so that `main`'s report is useful. Note reading Dewy literal syntax as a
   later question.
4. **Topic 4:** rename to `product` as recommended, but replace the
   implementation note: **`product` of any integer array gives `int`** (exact,
   with no obligation), and floats give their own type. The "sum rule" makes
   the main use case a compile error. (The same question for `sum` goes to the
   coordinator, below.)
5. **Topic 5:** keep W1 and `$no_discarded_failures`, plus two changes:
   - give the value-carrying case's existing error (`path.write_text(s)`) the
     same help, with `or_throw;` first and `;` last, so the help stops
     recommending a silent drop;
   - re-test the tag name with the wider meaning, as the round already plans.

   Optional, reversible, and David's call: in debug builds, a failure dropped by
   a *warned* statement (not by an explicit `;`) prints one line on standard
   error when it happens, for example `p03.dewy:45: check_widths failed, dropped:
   row 2 has 3 bits, expected 4`, and the program continues. That keeps "dropped"
   semantics but removes p03's silent-then-panic failure.

## Other friction (for the coordinator, not this round)

- **Facts from a callee's guard don't reach the caller.** This is David's
  `get_counts` note. It forced `$runtime_checks` or restructuring in 6 of 15
  programs (`rows[0]` after a validator, `js[...]` after `read_chain`).
- **`sum` of a runtime `array<int64>` doesn't compile** (for example, a list of
  lengths). The help says to write the loop by hand.
- **`loop i in 0.. and c in line`:** `i` isn't bounded by the finite partner, so
  `line[i..]` fails the int64 conversion (p11).
- **A suggestion the compiler then rejects.** It suggests
  `:>[first:int second:bool]` with `let [first second] = …`, then rejects the
  positional literal `[n false]` for that anonymous record. Results with several
  values must also share one type.
- **`else { loop … }`** as a block's last statement gives "a loop used as a value
  is not yet supported" when the value isn't used (p09).
- **`error: FileNotFound` at `main` doesn't name the path.** Debug runs don't
  print the full payload, although LANGUAGE.md says `-g` does, and `-g` is not
  a CLI flag.
- **A panic trace shows a frame named `op`** (`called from op (…:44)`).
- **Mixed-up evaluation order.** `r.pos + (take(@r 15) or_throw)` reads `r.pos`
  before `take` mutates it (correct left-to-right order, and a trap I fell
  into). A lint for "read of a place that a later operand mutates through `@`"
  might be worth it.
