# Advent of Code day 1, round 2: one-off errors (D57 Q1)

David's answer (2026-12-02): no `MessageError["…"]`. He likes `error"some message"`,
perhaps as sugar, and asks about `return error & [some_field_name="content …"]`: an
anonymous error you can make on the spot and give any extra content. This round works
out both directions and the two together. Every new form is **provisional**. "Today"
means it was run with `./tools/dewy`. Design C's programs, as written, are in
[day01-round2-programs/](day01-round2-programs/).

## Summary

| Design | Looks like | Grades (day 1 + 9 programs; O D C S Cm) | New surface | Recommendation |
|---|---|---|---|---|
| **A.** `error & [field=value …]` | `return error & [message="packet truncated" bit=r.pos]` | 0 of 10 at all 5. Concise is 3 for a plain message and 4 with fields (the `message=` label every time). Obvious is 4 for a plain message. | No syntax. It is D42 Q2's `&` (a failure combined with a plain record) applied to the unit value `error`, which already works today (`return error` exits 1). Needs: shape types like `error & [message:string]` in annotations, and the `main` rules below. | Take it as the general form. Once D42 Q2 is in, it exists anyway. |
| **B.** `error"msg"` | `return error"need at least 3 elves, found {n}"` | 6 of 10 at all 5. Complete is 4 wherever context is wanted (day 1's counts, BITS's bit, a pinned exit code, a file name), and p05 had to declare a kind (D4, C4). | `error(text)`: the reader of the builtin `error`, a new member. It gives `error & [message:string]`. | Take it as the shorthand for the commonest case. |
| **C.** Both: `error"msg" & [field=value]` | `return error"packet truncated" & [bit=r.pos]` | **10 of 10 at all 5** after six iterations (5 of 10 on the first pass). | A's rules plus B's reader. | **Recommended.** |
| D. Others | `error("msg" found=n)`, `fail"msg"`, interpolation that captures fields, `x ?? error"msg"` | Not graded | Each one invents a rule | Rejected, or later (§4) |

The rules that C needs (§1.3) are short:
- A one-off error's type is its shape. Two sites with the same fields make the same type.
- `main` prints `error: <message> (field=value …)` and exits 1. `& [exit_code=n]` pins a different code.
- Callers match with `is? error` or by fields (`is? error & [bit:int64]`), using D42's structural selectors.
- A selector that no error in the program can satisfy is a compile error.

---

## 1. Design A: `error & [field=value …]`

### 1.1 What it is, from existing rules

- **`error` is already a value.** `return error` compiles today. `main` prints `error: error`
  and exits 1 (probe `t4`). LANGUAGE.md: "A unit error is written with its name."
- **`&` on values is D42 Q2.** Each minted operand is its own facet, plain records merge, and a
  field is read from its unique provider. So `error & [message="…" bit=r.pos]` is the root
  `error` facet with a plain record `[message:string bit:int64]` beside it. No rule is new.
  Today the line fails with "operator & is not defined for error and [bit:int64 message:string]",
  because D42 Q2 isn't built yet (it also fails for two records).
- **Its type** is the same expression in a type position, `error & [message:string bit:int64]`.
  Without `type of` nothing is minted, which matches LANGUAGE.md ("`Name:type = A & B` intersects
  record types without minting"). Today this is refused: "an intersection of records needs record
  types, found error". Allowing an error family as an operand is the one change to the type
  syntax.

It mirrors the declaration exactly: `NotEnough:type = type of error & [message:string]`
mints a name; `error & [message="…"]` builds a value of that shape with no name.

### 1.2 Questions from the brief

- **Type, hover, signatures.** It is a structural anonymous kind.
  - Hover on `take` shows `(@r:Reader n:int) :> int | error & [message:string bit:int64] | ValidationError`.
  - A written result gives the shape, or the whole family:
    `:>Packet | error & [message:string bit:int64] | ValidationError`, or just `:>Packet | error`.
    In p09 the recursive function needs a written result, and `| error` was enough.
  - Inferred results list every shape and don't fold one into another. A shape with more fields
    is not swallowed by `error & [message:string]`.
- **Same shape, same kind.** Yes. The identity is the family, the field names and the field
  types; field order doesn't matter, since records are name-ordered. `found=3` and
  `found=n:int64` are two shapes (`int` and `int64`), as two record literals would be.
- **How callers match.**
  - `is? error` matches every error, as it does today.
  - `is? error & [bit:int64]` matches an error with that field. It is D42's structural selector,
    which is taken: "A structural selector matches when one part has all of its fields."
  - The same goes for `??<error & [bit:int64]>`, `or_throw<…>` and match arms
    (`e:error & [bit:int64] =>`). Reading `e.bit` after the test needs one provider, as D42 says.
  - Selectors match declared kinds too. `is? error & [message:string]` is true for a
    `ValidationError`, because it has a `message`. In p05 that is a gain: one branch reports
    both the one-off errors and the reader's error.
- **Testing a field.** Narrow, then test: `if e is? error & [field:int] and e.field =? 1 …`.
  Values in selectors (`is? error & [field=1]`) are not proposed.
- **Exit code.** The root `error` pins 1, so every one-off exits 1 (Unix's general failure,
  and what Python, Rust's `main` and Go's `log.Fatal` give). One-offs never clash with each
  other. The compiler's existing rule hands out automatic codes skipping pinned ones
  (`checks_main.dewy`), so a declared kind never gets 1 while a one-off can reach `main`.
  - **Found today:** "two error kinds reaching main pin exit code 1". The emulation's shape
    kinds couldn't all pin 1, so the compiler must count every one-off as the single kind
    `error` in that check.
  - A declared kind that pins 1 itself shares it with the one-offs.
  - `& [exit_code=2]` pins another code, because an `exit_code` field already pins (LANGUAGE.md).
  - Combined with a named failure, D42 Q7's highest code wins, so the named kind's code wins
    over 1.
  - Round 1's 2/8/9 wander and the clash with argparse's 2 both go away: cli1 exits 1, and
    argparse's usage error keeps 2.
- **How `main` prints it.** `error: <message> (name=value …)`.
  - The kind name is left out, because there is none. The message comes first if there is a
    `message` string, then the other plain fields in name order, written as in a record
    (strings quoted), leaving out `exit_code`. Secrets print `<redacted>`, as everywhere.
  - Release and debug builds print the same. These fields were written at the raise site to be
    read in the report, unlike a declared payload, which stays debug-only as today.
  - A named kind with added context prints `error: NotEnough: few (found=2)`.
  - `"{e}"` and `string(e)` give the same text without the `error: ` prefix. Without that rule,
    p11's `"part 1: skipped, {p1}"` printed a record dump.
- **Declared kinds and families.**
  - A one-off is a direct member of the root `error` family. It is not a `FileError` or a
    `ValidationError`, so `:>T | FileError` doesn't accept it.
  - `K & [field=value]` works for any K that is a unit value (a family with no required
    fields). For a kind with required fields, build it first: `NotEnough["few"] & [found=n]`.
  - D42 Q3's rule that "a family is never returned bare" is a library rule. A library should
    keep declaring leaves, and one-offs are for programs and private helpers.
  - Two one-offs combined with `and` are two failures of one type (`error`). As D42 says, that
    is a compile error pointing to `ErrorStack`.
- **Adding context to a named error.** Yes, and nothing extra is needed.
  - `NotEnough["few"] & [found=n]` has type `NotEnough & [found:int]`. It is still a
    `NotEnough` for `is?`, `??<NotEnough>`, `match` and the exit code, and it carries `found`.
  - The more useful case is adding context on the way out. In `ctx_sumfiles`,
    `e:error => return e & [file=name]` keeps a `ValidationError` a `ValidationError` and adds
    the file name. This is Rust's `.with_context(…)`, written with `&`.
  - A plain field the error already has can't be given twice (merging two plain records with
    one field is an error). A field a minted facet already declares is reached with `as`
    (D42 Q2).

### 1.3 What the compiler must do

1. **Values:** implement D42 Q2's `&` for an error value (including the unit `error`) with a
   record. That is part of D42 anyway.
2. **Types:** accept `F & [fields]` without `type of` when F is an error family, as a
   structural type. The same spelling works as a non-minting alias
   (`TooFew:type = error & [message:string found:int]`), which names a shape but not a kind.
3. **Identity:** intern each (family, sorted field names, field types) once per program. Field
   types widen literals as `let` does. Each shape gets a hidden runtime tag for `is?`, `match`
   and `main`'s report. The cost is O(f log f) per raise site.
4. **Selection:** a shape or declared kind satisfies `F & [R]` when it is in F and has every
   field of R at its type (D42 C1, existential). Exhaustiveness is unchanged: shapes are leaves
   of the static union, and an open `| error` still needs a catch-all arm.
5. **A global selector check (new, cheap):** a structural selector that no shape made in the
   program and no declared kind satisfies is a compile error naming the nearest one:
   "nothing has `bit:int`; `error & [message:string bit:int64]` has `bit:int64`". This runs
   once per selector over the interned shapes and kinds, O(S·f), and only where a selector is
   written. Today `is? [message:string]` against a union that can't hold it is already an error
   ("is not one of the types of …", probe `t5`). This extends the check behind an open
   `| error`, where a typo would otherwise never match and never complain.
6. **Exit codes:** the root `error` pins 1, and the uniqueness check treats all one-offs as
   that one kind. `dewy build --exit-codes` prints `1 error (one-off: error"…", error & […])`.
7. **Printing:** the `main` report, `"{e}"` and `string(e)` as in §1.2. D57 Q5's debug line
   becomes `dropped error: only 2 distinct values`.
8. **Hover and completion:**
   - On `error & […]` or `error"…"`, hover shows "`error & [message:string bit:int64]`: a
     one-off error (no declared kind); `main` prints its message and exits 1".
   - On a function, hover lists its shapes.
   - After `is?` or in a `match` on such a value, completion offers the shapes.
9. **Diagnostics:**
   - A lint for a field spelled within two edits of `message` on an error (`mesage`, `messge`).
   - A bare `error"…"` statement is "an error made and dropped: `return error"…"` to fail,
     `console.error"…"` to print".
   - `x ?? error"…"` keeps round 1's help, "did you mean `?? return error"…"`".

### 1.4 What can go wrong

| Risk | Example | What catches it |
|---|---|---|
| A typo in a field name makes a new shape | `error & [mesage="…"]` | The `message` near-miss lint; hover shows the shape; `main` still prints every field, so the text isn't lost; a selector `[message:string]` that nothing else satisfies is an error (§1.3.5). Shorthand `error"…"` can't misspell it. |
| A typo in a selector | `e:error & [bti:int64]` | The global selector check, even behind `:>… \| error`. |
| A field type differs by width | `bit=3` (`int`) at one site, `bit=r.pos` (`int64`) at another | Two shapes, both in hover; a selector for one is checked against the program and names the other. |
| Two unrelated failures share a shape | `error"no rows"` and `error"rating filter left 2 rows"` | Callers can tell them apart only by text, as with `MessageError`. The fix is to name a kind (one line), or to add a distinguishing field. |
| A selector is wider than the one-offs | `??<error & [message:string]> 0` also defaults `ValidationError` and file failures | It does what it says: "any error with a message". The decided hover on `??` lists what it covers. There is no selector for "one-offs only"; name a kind instead. |
| A library exports shapes | Adding a field at the raise site changes the type | A caller that wrote the exact shape stops compiling (visible); selectors on a subset keep working. D42 Q3's style rule keeps libraries on declared leaves. |
| A large value in a context field | `& [counts=counts]` with a huge dict | It prints as interpolation would. That's the writer's choice, as with Python's message text. |

### 1.5 Grades (design A)

Columns: O obvious, D discoverable, C concise, S safe by default, Cm complete. Programs are
round 1's (`day01-programs/`), plus David's day 1 and `ctx_sumfiles` (a new one, for context on
a named error). Grades assume the §1.3 diagnostics; before them S was 4 everywhere (typos in
`message`).

| Program | O | D | C | S | Cm | Below 5 because |
|---|---|---|---|---|---|---|
| day01 (David's) | 5 | 5 | 4 | 5 | 5 | `message=` written out |
| p01 calories | 4 | 5 | 3 | 5 | 5 | A one-line message takes `error & [message="…"]`; `&` on what reads as a type, for "fail with this text" |
| p03 binary | 4 | 5 | 3 | 5 | 5 | Same, three times |
| p05 passwords | 5 | 5 | 4 | 5 | 5 | `message=` |
| p07 sections | 4 | 5 | 3 | 5 | 5 | As p01 |
| p09 BITS | 5 | 5 | 4 | 5 | 5 | `message=` |
| p11 trebuchet | 5 | 5 | 4 | 5 | 5 | `message=` |
| cli1 wc | 4 | 5 | 3 | 5 | 5 | As p01 |
| cli3 column | 5 | 5 | 4 | 5 | 5 | `message=` |
| ctx_sumfiles | 5 | 5 | 4 | 5 | 5 | `message=` |

Conciseness is the only gap that can't be closed inside A. Python's `raise ValueError("…")`,
Rust's `bail!("…")` and Go's `errors.New("…")` all take just the text. Closing it is design B,
so iterating on A leads to C.

---

## 2. Design B: `error"msg"`

### 2.1 What it is

`error"…"` is a string-prefix call, so it is `error("…")`: the reader of the builtin
`error`, giving `error & [message:string]`. `error'…'` interpolates as any prefix call does
(both quote kinds interpolate in Dewy). `error(text)` with a runtime string works too.

### 2.2 How it fits D48's `T(text)` and string-prefix calls

Round 1 objected that "under D48, `T(text)` reads a `T` from text, so `error(text)` would
build an error where `int(text)` parses one". Rechecked:

- **Both build a T from its text.** `int("42")` is the int whose text is `42`;
  `date"2026-01-01"` and `p"a/b"` are the date and the path written as text. An error's text
  is its message: what `"{e}"` and `main` print (§1.2). So `error"x"` is the error whose text
  is `x`, and `string(error"x")` is `x`. That is the reader convention: `T(text)` reads what
  printing a T writes.
- **It can't fail.** Every text is some error's message. `int(text)` gives
  `int | ValidationError`; `error(text)` gives just the error.
- **What stays odd:** the success of `error(text)` is a failure value. So `error(t) ?? x`
  always falls back, and `error"x" or_throw` always forwards (Python's `raise`, written as an
  expression). Generic code over `T(text)` never has `T = error` in practice (argparse fields
  are values).
- **Not to be confused with `console.error`** (stderr logging, a method on `console`, not a
  prelude name). A bare `error"…"` statement gets the diagnostic in §1.3.9.
- **Round 1's other objections no longer hold.** "Signatures and `is?` would still say
  `MessageError`": they now say `error` or `error & [message:string]`, so there is one name.
  "Hover shows `MessageError` where the source says `error`": hover shows
  `error & [message:string]`.

### 2.3 Sugar or a special case

It is sugar: an ordinary prelude reader whose result is design A's shape. A special case (a
literal form that isn't a call) would forbid `error(msg)` with a runtime string, and string
prefixes are calls everywhere else. Under B alone, though, the shape types and the
`main`/selector rules of §1.3 are still needed, because `error & [message:string]` is B's type.
So **B costs almost everything A costs.** And once D42 Q2 lands, B can't stop `error & […]`
from working.

### 2.4 Grades (design B)

| Program | O | D | C | S | Cm | Below 5 because |
|---|---|---|---|---|---|---|
| day01 | 5 | 5 | 5 | 5 | 4 | The counts can only go into the text |
| p01, p03, p07, p11, cli1, cli3 | 5 | 5 | 5 | 5 | 5 | |
| p05 passwords | 5 | 4 | 4 | 5 | 5 | Reporting the field takes a declared `FieldError`, which is what David wanted to avoid. Nothing leads from `error"…"` to it |
| p09 BITS | 5 | 5 | 5 | 5 | 4 | The bit goes into the text, so the per-line report can't show it apart from the message |
| ctx_sumfiles | 5 | 5 | 5 | 5 | 4 | Can't pin exit 2 for the usage error, or add the file name to a forwarded error, without declaring kinds |

---

## 3. Design C: both (recommended)

`error"msg"` for the 80% case, `error"msg" & [field=value]` when there is context, and
`error & [field=value …]` when there is no message. Everything is one shape type and one set of
rules. David's day 1, as written in C:

```dewy
let get_counts = () => {
    let counts: dict<int int> = []
    loop line in p"input".read_text.trim.split'\n' or_throw {
        value = int(line) or_throw
        counts[value] = (counts.get(value) ?? 0) + 1
    }
    if counts.length <? 3 return error"need 3 distinct values, found {counts.length}" & [counts=counts]
    counts
}
# hover: () :> dict<int int> | error & [message:string counts:dict<int int>] | ValidationError | FileError
# short input:  error: need 3 distinct values, found 2 (counts=[12 -> 2 7 -> 2])   exit 1
```

BITS (p09). The context is a field, the caller reads it, and the signature names no kind:

```dewy
let take = (@r:Reader n:int) => {
    if r.pos + n >? r.bits.length return error"packet truncated" & [bit=r.pos]
    ...
}
let packet = (@r:Reader):>Packet | error => { ... }
...
match decode(line.trim) {
    pk:Packet => printl"{line.trim}: versions {pk.versions}, value {pk.value}"
    e:error & [bit:int64] => printl("{line.trim}: bad packet at bit {e.bit}: {e.message}" file=stderr)
    e:error => return e
}
# 9C01410802: bad packet at bit 40: packet truncated      (emulation, today)
```

Context on a named error, and a pinned code (`ctx_sumfiles`):

```dewy
if argv.length <? 2 return error"usage: sumfiles FILE..." & [exit_code=2]
...
match load(p(name)) {
    nums:array<int> => { total += sum(nums) }
    e:NotEnough => printl("{name}: skipped, {e.message}" file=stderr)
    e:error => return e & [file=name]      # still a ValidationError, now with the file
}
```

### 3.1 Iterations

The first pass had 5 of 10 programs at all 5. Each change below fixed one gap, and all are
in §1.2–1.3:

1. **cli3 Cm 4 → 5.** `main` printed only the message, so `& [columns=names]` was lost in the
   report (emulation: `error: …: no column 'cost'`). Now `main` prints the plain fields:
   `error: no column 'cost' (columns=["item" "qty" "price"])`.
2. **p11 O 4, C 4 → 5.** `"{p1}"` printed a record dump. Now `"{e}"` gives `main`'s text:
   `part 1: skipped, no digits (line=2 text="eightwothree")`.
3. **p09 S 4 → 5.** Behind `:>Packet | error`, a misspelled selector (`[bit:int]`) would never
   match and never complain. Fixed by the global selector check.
4. **p05 D 4 → 5.** Nothing showed which shapes `parse_policy` gives. Now hover lists them,
   and completion after `is?` offers them.
5. **p03 C 4 → 5.** The first draft wrote `error"row {i+1} has …" & [row=i+1]`, and the report
   said the row twice. Guidance, with no language change: put in the message what a person
   reads, and add a field for what code reads or what the message leaves out. Nothing read
   `row`, so it went.
6. **S everywhere.** Added the `message` near-miss lint.

### 3.2 Grades (design C, after the iterations)

| Program | O | D | C | S | Cm | Notes |
|---|---|---|---|---|---|---|
| day01 | 5 | 5 | 5 | 5 | 5 | `& [counts=counts]` carries what David's `$runtime_assert` message printed |
| p01 calories | 5 | 5 | 5 | 5 | 5 | |
| p03 binary | 5 | 5 | 5 | 5 | 5 | |
| p05 passwords | 5 | 5 | 5 | 5 | 5 | `is? error & [field:int]` then `is? error`: two branches instead of round 1's two kinds |
| p07 sections | 5 | 5 | 5 | 5 | 5 | `& [line=n]` |
| p09 BITS | 5 | 5 | 5 | 5 | 5 | |
| p11 trebuchet | 5 | 5 | 5 | 5 | 5 | |
| cli1 wc | 5 | 5 | 5 | 5 | 5 | Exits 1; argparse keeps 2 |
| cli3 column | 5 | 5 | 5 | 5 | 5 | |
| ctx_sumfiles | 5 | 5 | 5 | 5 | 5 | |

**Against other languages:**
- **Python:** `raise ValueError(f"…")` is as short. Fields need a class or positional `args`,
  and callers catch by class.
- **Go:** `fmt.Errorf("…")` is as short. Fields need a struct with `Error()`, and callers use
  `errors.As`.
- **Rust:** `bail!("…")` is as short. Fields need an enum or struct, and callers downcast or
  match.
- **TypeScript:** `throw Object.assign(new Error("…"), {bit})` is David's idea almost literally,
  but untyped: `catch (e)` gets `unknown`, and `"bit" in e` is unchecked.
- **Swift:** there is no built-in message error; a conforming type is needed.

C is as short as the shortest of these for a message. It is the only one that gives typed
fields with no declaration, and the only one where a caller can match on them with the
compiler checking the match.

### 3.3 Runs

All 10 programs run today in all three designs, with these emulations (`r2/mk_emu.py`):
- each shape is a minted kind;
- `error"…"` is a shim `error = (m:string) => …`, which shadows the call while `is? error` and
  `e:error` still name the type;
- `int(t base=b)` and `product` are shims;
- `$runtime_checks` stands in for facts across calls (day 1).

Answers match the puzzle examples and the error paths fire.

What the emulation can't show:
- The report prints a kind name and only the message.
- Shapes other than the plain message take sequential codes (9, 10) instead of 1, because of
  the check found above.
- `e & [file=name]` on an existing error isn't built, so that line forwards `e` unchanged.
- Today `Canceled` must be named in the `match` (D44).

---

## 4. Other designs considered

| Design | Looks like | Why not |
|---|---|---|
| Keyword arguments to the reader | `error("only {n}" found=n)` | The shortest form with fields, but no other call takes arbitrary keywords. That would be a special case, where `& […]` reuses a record literal and D42's `&`. |
| A failing call that returns | `fail"msg"` | Hidden control flow. `return error"…"` says it leaves. |
| Interpolation that captures fields | `error"only {n} values"` gives a field `n` | Field names would come from expressions (`{counts.length}`?), which is magic, and renaming a variable would change the type. |
| Replace a failure on the spot | `names.index_of(name) ?? error"no column"` | Rust's `.ok_or(…)?`. Today `??`'s right side must fit the success type (probe `t8`: "expected int64, found Bad"). `?? return error"…"` does the job now. A possible later question, not needed here. |
| A kind minted per site | `error.NotEnough["…"]` | Rejected in round 1. Structural shapes give the same "no declaration" with nameable types. |
| `MessageError` | | Out, per David. |

---

## 5. For the cold read (provisional forms)

Give these shuffled, with no context, to three fresh readers:
- `return error"only {n} values"` (read correctly by 3 of 3 in round 1, confidence 3–4; "some
  would expect it to throw")
- `return error & [message="only {n} values" found=n]`
- `return error"only {n} values" & [found=n]`
- `return NotEnough["few"] & [found=n]`
- `return e & [file=name]` (inside `e:error => …`)
- `if r is? error & [found:int] …`
- `return error"usage: tool FILE" & [exit_code=2]`

Ask for each: what it builds, whether it leaves the function, what a caller can do with it,
and what `main` would print.

## 6. Notes for the coordinator

- **The `&`/`and` idiom.** The standing idiom is `&` in types and `and` in values (decisions,
  batch 10). David wrote `&` here, and the form mirrors `type of error & […]`, so the
  recommendation keeps `&`. `and` means the same and compiles. If an idiom line is wanted: "`&`
  when adding fields (a record on the right), `and` when combining failures".
- **Outside scope, noticed:**
  - The reader's message doesn't name the text yet (`line 4: must be a whole number`, p05);
    that is D57 Q3, being built.
  - `is? error` doesn't remove `Canceled` from a union, so `sum(nums)` after an `is? error`
    exit failed with `Canceled | array<int>` (D44 Q1's "inferred, never written").
  - A guard on `args.length` doesn't reach `args[1..]` because `args` is a call each time;
    `let argv = args` works.
  - Today `let error = …` shadows the builtin `error` silently.

---

## 7. Draft replacement for D57 Q1

#### Q1 (b). One-off errors: `error"…"` and `error & […]`

```dewy
if counts.length <? 3 return error"need 3 distinct values, found {counts.length}"
take = (@r:Reader n:int) => {
    if r.pos + n >? r.bits.length return error"packet truncated" & [bit=r.pos]
    ...
}
match decode(line) {
    pk:Packet => printl(pk.value)
    e:error & [bit:int64] => printl"bad packet at bit {e.bit}: {e.message}"
    e:error => return e
}
# error: need 3 distinct values, found 2         exit 1
# error: packet truncated (bit=40)               exit 1
```

**How it works:**
- **`error & [field=value …]`** is your anonymous error. It is the unit `error` combined with a
  record by D42 Q2's `&`, so it needs no rule of its own.
- **`error"…"`** is the common case, `error & [message="…"]`. `error(text)` is the error whose
  text is that message, as `date"…"` is the date written as text.
- **The type is the shape**, `error & [message:string bit:int64]`, with no declared name. Two
  sites with the same fields make the same type. A written result gives the shape, or just
  `| error`.
- **Callers match** with `is? error`, or by fields with D42's structural selectors
  (`is? error & [bit:int64]`). A selector that no error in the program can satisfy is a compile
  error, so a typo can't hide behind `| error`.
- **`main`** prints the message, then the other fields, and exits 1. `& [exit_code=2]` pins
  another code. Numbered kinds skip 1 while a one-off can reach `main`, so round 1's 2/8/9
  codes and the clash with argparse's 2 are gone.
- **Context on a named error:** `NotEnough["few"] & [found=n]`, or `e & [file=name]` on the way
  out, keeps the kind and its code.

Take both forms, with these rules?

- **Rec:** yes. **Reversible:** yes.
- **Unblocks:** one-off failures with a message and any extra context, written where they are
  raised, with nothing declared (your day 1 note); adding context to any error as it is
  forwarded.
- **You give up:**
  - Callers can tell two one-offs of one shape apart only by their text. Name a kind when they
    need to.
  - `is? error & [message:string]` also matches declared kinds that have a message; there is
    no selector for "one-offs only".
- **Not recommended:**
  - `error"…"` alone: context then needs a declared kind.
  - `error & […]` alone: a plain message costs `message=` every time.
  - `error("…" found=n)`: no other call takes arbitrary keyword arguments.

Dogfooded: David's day 1 and 9 programs, all at 5 after six changes, now in the rules above.
Not yet tested cold (forms listed in [day01-round2.md](proposals/advent-of-code/day01-round2.md) §5).
Design: [proposals/advent-of-code/](proposals/advent-of-code/).
