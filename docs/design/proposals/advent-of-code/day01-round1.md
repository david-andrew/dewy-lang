# Advent of Code day 1: design round 1

Covers the "might be nice" items and the open parts of the decided ones in
[day01-notes.md](day01-notes.md). Every invented name is **provisional**. Behaviour marked
"today" was run with `./tools/dewy`.

## Summary

| # | Topic | Recommendation | New surface? | Candidate names (for the cold read) |
|---|---|---|---|---|
| 1 | `or_break` / `or_continue` | Nothing new: `?? continue`, `?? break`, `?? return x` and `?? continue $label` already do it (D14) and work today. Teach them in "Errors as values", and make `or_continue` / `or_break` / `or_return` a "did you mean `?? continue`" diagnostic. | No (a diagnostic only) | none needed; if a keyword is still wanted: `or_continue`, `or_break`, `or_return` |
| 2 | Anonymous errors | A prelude error kind with a message, `Failure["not enough numbers"]`: one library line, no syntax. Callers match `is? Failure`; `main` prints `error: <message>` and gives its kind's code. Hold the `error"…"` shorthand (David's old notation) as an optional second step; reject per-site minted kinds. | Library name only (shorthand would be a new member) | leaf type: `Failure`, `Problem`, `GeneralError`, `MessageError`, `AdHocError`; shorthand: `error"…"`, `fail"…"` |
| 3 | Integer parsing under `int` | `int(text)`: the type's text reader. It is already open as **D48 Q1** (recommended there), already works today for `int`, `int64`, `uint8`, `float64`, `bool`, `rational`, `bigint`, and is what generic code and argparse need. `to_int` / `to_float` go in the same change, with no alias. `NotAnInteger` and `TooManyDigits` stay, as kinds of `ValidationError`. Radix as `int(text base=16)`. | No new syntax; `base=` is a new keyword argument | `int(text)` (D48 Q1); radix keyword: `base=`, `radix=`; considered: `int.parse`, `int.from`, `parse<int>` |
| 4 | `prod` naming | Rename to `product`, no alias; "did you mean" points `prod` to it. It pairs with `sum` and matches the full words of its family (`mean`, `median`, `variance`). Integer support as decided (`array<int>` gives an `int`). No real collision. | Rename | `product`, `prod` |
| 5 | Ignored possibly-failing results | Warning by default. The statement then behaves exactly like `A();` (the failure is dropped), and the warning names the three fixes. It becomes an error under **`$bulletproof`**, through D44 Q7's open `$no_discarded_failures`, widened to cover this case. No ladder rung below `$bulletproof` fits. The explicit discard is the attached `;` (decided, D10 Q2). | No (an existing open tag gets a wider meaning) | `$no_discarded_failures` (D44 Q7); alternatives: `$no_ignored_failures`, `$explicit_failures`, `$handle_all_failures` |

---

## 1. `or_break` / `or_continue`

**Today.** D14 (decisions.md, "`?? return x`, `?? break` and `?? continue`")
already lets the fallback of `??` and `??<E>` be `return x`, `break` or `continue`
(LANGUAGE.md, "Loops, text and optional values"). Labels work too (`continue $rows`).
All of the following run today:

```dewy
loop line in p"input".read_text.trim.split'\n' or_throw {
    value = to_int(line) ?? continue            # skip a bad line
    ...
}
v = to_int(s) ??<NotAnInteger> break             # only that kind; others stay in v
$rows
loop r in rows { loop c in r { v = to_int(c) ?? continue $rows } }
n = to_int(text) ?? return 0                     # or_return, in effect
```

`x ?? continue` is exactly what `x or_continue` would mean. Both take every
exception, `none` included, as `or_throw` does, and `Canceled` still leaves the
function (D4). So a new keyword would be a second spelling of an existing construct.

**Elsewhere.** Python: `try/except ValueError: continue`. Rust:
`let Ok(v) = s.parse::<i64>() else { continue };`. Go:
`if err != nil { continue }`. Swift: `guard let v = Int(s) else { continue }`.
Zig: `parseInt(...) catch continue` (same shape as Dewy's). Kotlin:
`s.toIntOrNull() ?: continue` (same shape).

### Designs

1. **Keep `?? continue` and make it discoverable** (recommended). Add one sentence
   and the example above to "Errors as values", which today never mentions it. An
   unknown name `or_continue`, `or_break` or `or_return` gives
   `did you mean '?? continue'?` (this is a natural extension of the existing
   "did you mean"). Risk: none new.
2. **`or_continue` / `or_break` / `or_return x` postfix keywords**, the same family
   as `or_throw`, with `or_continue<E>` and `or_continue $label`. Risk: two
   spellings for one meaning, against orthogonality (decided 2026-11-07), plus
   three new keywords.

**Recommendation:** design 1. No question for David unless he still wants the
keyword form.

---

## 2. Anonymous errors

**Today.** An error kind must be declared at module level:
`NotEnough:type = type of error & [message:string]`. David's commented-out line
`return "error not enough numbers in list"` can't work: a string is a success value.
His own earlier notes use `error"…"` / `error'…'` as an ad-hoc error
(discussion_points.md, `parse_float` and "Safe navigation by default").
`ValidationError`, `NetError` and `UnknownToday` already show the pattern of a
message-only error.

**Elsewhere.** Python: `raise ValueError("…")`. Rust: `anyhow::bail!("…")` /
`Err("…".into())`. Go: `errors.New("…")`, `fmt.Errorf`. Swift: a type must
conform to `Error`; there is no built-in message error. Zig: `error.NotEnough` is
minted where it is used, with no payload. Kotlin: `error("…")` throws an
`IllegalStateException`.

### Designs

1. **A prelude kind with a message** (recommended). The prelude declares
   `Failure:type = type of error & [message:string]` (provisional name). No syntax.
   It already works when a user declares it (prototype run, below).

   ```dewy
   let get_counts = () => {
       let counts: dict<int int> = []
       loop line in p"input".read_text.trim.split'\n' or_throw {
           value = int(line) or_throw
           counts[value] = (counts.get(value) ?? 0) + 1
       }
       if counts.length <? 3 return Failure["not enough numbers: {counts.length}"]
       counts
   }
   # type: () :> dict<int int> | Failure | ValidationError | FileError ...
   r = get_counts
   if r is? Failure printl"skipped: {r.message}"
   ```

   - **Type shown:** the kind's name, like any other kind.
   - **Callers match** it with `is? Failure`, `??<Failure>` or `or_throw<Failure>`.
   - **`main`** prints `error: Failure: not enough numbers: 2` today. Proposal: for
     this one kind, print only the message, `error: not enough numbers: 2`. It
     takes an exit code by the existing sequential rule (the prototype got 8, after
     the prelude's file errors), and `dewy build --exit-codes` lists it.
   - **What can go wrong:** two different one-off failures in one function look
     alike to callers, who can only read the text. That is the signal to declare
     a named kind, a one-line change; a caller still testing `is? Failure` where
     none can arrive is then flagged (as `??<E>` already flags a kind the value
     never holds).
2. **`error"…"` shorthand** that builds the same kind: `return error"not enough
   numbers"`. This is David's old notation and Kotlin's `error()`, and the word a
   newcomer tries first. Risks:
   - it makes `error`, a type, callable with text. Under D48's `T(text)` convention
     that means "read a `T` from text", which returns `T | ValidationError`, not
     the error itself;
   - hover then shows `Failure` where the source says `error`.

   A new member on a builtin, so it is David's call. It is reversible and can
   follow design 1 later.
3. **A kind minted at the use site** (Zig): `return error.NotEnough["…"]` creates
   `NotEnough` with no declaration, and the inferred type lists
   `error.NotEnough`. Each failure stays distinct and matchable. Risks: new syntax
   (minting through member access); a typo silently makes a new kind; exported
   functions get kinds that are declared nowhere. A one-line declaration costs
   almost the same.

**Recommendation:** design 1. Ask David only whether he also wants design 2's
`error"…"`.

Prototype (runs today with a user-declared `Failure`):
`error: Failure: not enough numbers: 3`, exit 8.

---

## 3. Integer parsing lives under `int`

**Today.**
- `to_int(text)` gives `int | NotAnInteger | TooManyDigits`, and `to_float`
  gives `float64 | none`.
- The type readers already exist and run: `int("42")`, `int64("x")`,
  `uint8("300")`, `float64("2.5")`, `bool`, `rational(text)`, `bigint(text)`, each
  `T | ValidationError` (LANGUAGE.md, "Command-line arguments"; argparse relies on
  them).
- `int("x")` gives `ValidationError[message="must be a whole number" input="x"]`.
- There is no radix argument: `int("ff" base=16)` is "int(...) takes one argument".
- `"17".to_int` works through UFCS; `"17".int` does not ("string has no field 'int'").
- Types do have members (`int64.max` runs), so `int.parse` would be possible.

**Already decided or open.**
- D48 Q1 (open, recommended) asks exactly this: give every builtin number type
  and `bool` `T(text)`, and remove `to_int` and `to_float` in the same change.
  `int(text max_digits=…)` keeps the digit limit, and `NotAnInteger` and
  `TooManyDigits` become kinds of `ValidationError`, so `??<TooManyDigits>` keeps
  working.
- D10 (2026-11-07) held the `int(text)` rename for D38. D48 Q1 notes that it
  changes a word, not a separator, so D38's answer can't change it.
- D11 Q3 covers user types (`__read__`).

**Elsewhere.** Python: `int("42")`, `int("ff", 16)`. Swift: `Int("42")` gives an
`Int?`, `Int("ff", radix: 16)`. Rust: `"42".parse::<i64>()`,
`i64::from_str_radix`. Go: `strconv.Atoi`, `ParseInt(s, base, bits)`. Zig:
`std.fmt.parseInt(i64, s, 10)`. Kotlin: `"42".toInt()`, `toInt(16)`.

### Designs

1. **`int(text)`, the type's reader** (recommended; D48 Q1).

   ```dewy
   value = int(line) or_throw                 # was to_int(line) or_throw
   value = int(line) ?? continue
   mask  = uint8(text) ??<TooManyDigits> 255
   ratio = float64(text) or_throw             # was to_float: none becomes ValidationError
   n     = int(text base=16) or_throw         # provisional keyword
   read  = <T>(text:string) => T(text)        # generic code, argparse, from_json
   ```

   - **Family:** every builtin number type, `bool`, `rational`, `bigint`, `Duration`,
     refined integers (`Level(text)`), literal unions, and user types through D11 Q3.
   - **Radix:** `base=` on the integer readers, in 2–36. Without it, text is
     decimal only, as today. It is the same keyword-argument style as
     `max_digits=`.
   - **UFCS:** there is no method form. `line.to_int` becomes `int(line)`, which is
     as short. Extending UFCS to type names (`line.int`) would read like a field
     and collide with record fields named like types; leave it out.
   - **What can go wrong:** `int(x)` now means "convert" for a number and "read"
     for text. Python and Swift live with this happily, and the result type
     differs (`int` versus `int | ValidationError`), so a mix-up is a type error.
2. **`int.parse(text)`**, a member on the type. It reads as David's note did, and
   types already have members. But `T(text)` must exist anyway for generic code
   and D11 shapes, and no aliases are allowed. `T.parse` would be a second
   protocol beside `__read__`.
3. **`parse<int>(text)`** (like `from_json<T>`). Generic-friendly, but it is a
   second spelling of `T(text)` and longer at the common site.

**Recommendation:** design 1. This topic is answered by approving D48 Q1. The
new part is `base=` (a natural extension; reversible).

---

## 4. `prod` / `product`

**Today.** `prod` exists for `array<float64>` and `array<int64>` only.
`prod(best)` with `best: array<int>` fails ("no version of 'prod' takes
(array<int>)"). `product` is unknown (it suggests `prod`). The family is
`sum`, `mean`, `median`, `variance`, `min`, `max`, `argmin`, `argmax`, `cumsum`,
`dot` and `norm`. There is no `cumprod`. David's 2023 dunder list wrote
`__prod__ … also prod(x)`.

**Elsewhere.** Python: `math.prod`. NumPy and Julia: `prod`. Rust:
`Iterator::product`. Haskell and Scala: `product`. Go, Swift, Zig and Kotlin:
none (`reduce`/`fold`). Python's `itertools.product` is the Cartesian product.

### Designs

1. **Rename to `product`** (recommended). It is the English pair of `sum`, and the
   rest of the family is mostly whole words (`mean`, `median`, `variance`).
   D38's pending rule allows abbreviations only from a fixed list, and D38 Q2
   prefers familiar words (Rust's `product`).
   ```dewy
   best = counts.keys.sorted(key=k=>counts[k] reverse=true)[..3)
   result = product(best)          # or best.product
   ```
   Collision check:
   - local names: `let product = a*b` is a common local (LANGUAGE.md uses it
     twice), but prelude names are shadowable, so that still works;
   - the Cartesian meaning: there is no Cartesian product in Dewy, so a future one
     should be named `cartesian_product`;
   - juxtaposed products (`2x`) and `*` on tensors: no clash, since those are
     operators, not this name. For a stack of matrices, `product` should mean the
     same as `sum` (elementwise over elements), not a matrix chain; document it.
2. **Keep `prod`**: a math name like `cumsum`, `argmax` and `divmod` (which D38's
   study keeps), and familiar to NumPy and Julia users. It costs a rename-free
   path, but `prod`/`variance` stays mixed.

**Integer support (implementation note):** `product(array<int>)` gives an exact
`int`. Fixed-width elements follow `sum`'s rule (their number type, with an
obligation that the exact product fits). Because that obligation is rarely
provable for products, the fix-it should suggest `array<int>`. The empty
product is 1.

**Recommendation:** design 1; reversible. Out of scope but noticed: `cumsum`
would then stand alone as an abbreviation.

---

## 5. Ignored possibly-failing results

**Today.**
- A `void | E` call as a non-final statement is an error: "this gives nothing when
  it succeeds and expresses Bad when it fails, which is not taken here: propagate
  the failure with `or_throw`, handle it (`match`, `is?`), or attach `;` to discard
  it" (multi_expressions.md, decided 2026-10-23).
- The explicit discard is the attached `;`. `A(1);` runs silently today (D10 Q2:
  "`;` is the way to drop a value", with no `$discardable_result`).

**David's decision:** a warning by default, and an error only under a stricter
mode.

**Elsewhere.**
- Rust: `#[must_use]` on `Result` is a warning, silenced with `let _ =`; with
  `#![deny(unused_must_use)]` it is an error. This is the same model.
- Go: an ignored `err` is legal; `errcheck` is a lint.
- Swift: a throwing call needs `try` (an error); `_ =` silences an unused result.
- Zig: ignoring an error union is an error.
- Python and Kotlin: exceptions propagate, so nothing can be ignored.

### What the warned statement does

- **W1, drop (recommended).** The statement behaves exactly like `A();`, plus a
  warning:

  ```
  warning: A can fail with Bad, and the failure is dropped here: propagate it
  with `or_throw`, handle it (`match`, `is?`), or attach `;` to drop it on purpose
  ```

  This matches David's reading ("which would be ignored"). It is uniform in
  every function, whatever its written result.
- **W2, propagate implicitly.** The statement behaves like `A() or_throw`, plus a
  warning. No failure is lost, and it is consistent with "expresses `E` when it
  fails" and with `Canceled` already leaving a function implicitly. Against it:
  - hidden control flow;
  - inferred error sets grow silently;
  - a function with a written result that can't hold `E` still needs the error,
    so the same statement is a warning in one function and an error in another;
  - the strict tag's name would no longer be about discarding.

### Which strict mode

The ladder is `$prototype`, `$runtime_checks`, the default, `$explicit_copies`,
`$no_hidden_costs`, `$explicit_allocation_failure` (assumptions.md, 2026-10-21).
The rungs are about traps and costs, and none is about failures you ignored:

- the default is ruled out by the decision;
- `$explicit_copies` and `$no_hidden_costs` are about copies, allocation and
  detach;
- `$explicit_allocation_failure` changes allocation's result type.

The bundle that fits is `$bulletproof`, the strictest-everything bundle (decided
2026-10-23). It already gathers this kind of rule: `$explicit_cancellation`
(D4 Q1) and the open `$no_discarded_failures` (D44 Q7: "an error for `race` or
`first_ok` to discard a loser's cleanup failure").

### Designs

1. **Widen D44 Q7's `$no_discarded_failures`** (recommended). Under it, an
   *implicit* drop of a failure is an error. That covers a `void | E` statement
   (this topic) and a raced loser's cleanup failure (D44 Q7). An explicit `;`
   stays allowed: writing `;` is the opt-in. It is in `$bulletproof`, and a module
   or function can also set it alone.
   ```dewy
   main = () => {
       $no_discarded_failures
       A()          # error under the tag; a warning without it
       A();         # fine: dropped on purpose
       B()
   }
   ```
   What can go wrong: the name was cold-read for the narrow meaning only, and a
   reader may think it also forbids `;`. Re-test it with the wider meaning.
2. **A new tag just for this** (`$no_ignored_failures`). That makes two tags for
   one idea, so no.
3. **Put it in `$no_hidden_costs` as well.** Systems code might want it, but an
   ignored failure is not a cost. Leave it to `$bulletproof` and the tag alone.

**Recommendation:** W1 + design 1. Natural extension of D44 Q7; reversible. The
warning covers only failure-only (`void | E`) statements: a statement whose
success carries a value already follows the multi-expression rules.

---

## Notes for the coordinator

- Topic 1 needs no decision. Topic 3 is D48 Q1 (add `base=`). Topics 2, 4 and 5
  carry the new names.
- Outside this round's scope:
  - `"17".int` gives "string has no field 'int'", where a hint pointing to
    `int("17")` would help once `to_int` goes;
  - `uint8("300") ?? -1` is a compile error (`-1` does not fit), which is
    correct, but a surprise for anyone porting from `to_int`;
  - `cumsum` naming if `product` lands.
