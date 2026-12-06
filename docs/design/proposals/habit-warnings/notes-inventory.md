# Inventory notes: other-language habits in Dewy

Verified against `./tools/dewy` (master `874d71614`, plus the 2026-12-06 decision making ASCII `!` a name character) and checked for false positives across all 726 `.dewy` files in `compiler/`, `lib/`, and `examples/`.

## Summary of counts

- **13 warnable valid-Dewy habit traps** (new or extended), all with 0 false positives across 726 `.dewy` files and a clean local rewrite that both fixes the bug and silences the warning.
- **11 existing valid-Dewy habit warnings** already in the compiler today (same family, already default-on and self-silencing by local rewrite).
- **10 real valid-Dewy semantic differences** that *cannot* be warned on without breaking idiomatic Dewy (documented explicitly, with why).
- **Large set of already-error habits** (hint-only, never need an opt-out).

## Group A: New/extended valid-Dewy habit traps (warnable, 0 corpus false positives)

1. **`x!=y` (unspaced, `x` bound, `x!` unbound)** — *C/C++, Java, JS/TS, Python, Rust, Go, shell* (decided 2026-12-06).
   - Valid in statements, expression bodies `f = (x:int y:int) => x!=y`, match arms, and record literals `[x!=y]`. (In `if x!=y`, assignment returns `void`, which is already a type error.)
   - Dewy does: binds/assigns `y` to a new name (or record field) `x!`.
   - Local rewrite: `x not=? y` (inequality) or `x! = y` (spaces around `=` silence the warning).
2. **`if a != b { ... }` / `loop a != b { ... }` (spaced `!=` where `!` is an identifier immediately followed by `=` with no space)** — *C/C++, Java, JS/TS, Python, Rust, Go, shell* (consequence of `!` becoming a name char!).
   - Valid whenever `a` is `bool`: `if` takes `a` as its condition, `! = b` as its entire body, and `{ ... }` runs **unconditionally** after the `if`! (Verified by substituting identifier `z`: `if a z= b { printl("RAN") }` compiles cleanly and runs `{ ... }` unconditionally.) When `a` is non-`bool`, `if` gives a confusing type error instead of suggesting `not=?`.
   - Local rewrite: `a not=? b` (inequality) or `! = b` (space between `!` and `=`, or put on its own line, to silence).
3. **`x =? 1 & y =? 2`, `x >? 0 & y >? 0`, `x =? 1 | y =? 2` (unparenthesized `&` or `|` as an interior operand of a comparison chain)** — *MATLAB (`&`/`|` in `if`), C/C++/Java/JS/Python/Rust/Go (typo for `&&`/`||` or `and`/`or`)*.
   - Verified: `let x = 1; let y = 2; if x =? 1 & y =? 2` compiles with 0 warnings and evaluates to **`false`** (`1 =? (1 & 2) =? 2` -> `1 =? 0 and 0 =? 2`)! `x >? 0 & y >? 0` with `x=5, y=3` evaluates to **`false`** (`5 >? 0 and 0 >? 0`)!
   - Corpus hits: 0 / 726 files.
   - Local rewrite: `x =? 1 and y =? 2` (boolean conjunction/disjunction) or `x =? (1 & y) =? 2` (parentheses silence).
   - Related: `false & f()` / `true | f()` on `bool` operands is eager (does not short-circuit; verified: `false & boom()` prints `RAN`). Warning when `&`/`|` is used on `bool` values (`decisions.md` batch 10: "`and`, `or`, `not` in value expressions") suggests `and`/`or` (or `(a) & (b)`? Better: only warn when RHS has calls/effects or any `bool & bool` — check corpus first).
4. **`a ^ b` with based literals (`0x`/`0b`/`0o`) or unsigned integers (`uint*`), and any integer `a ^= b`** — *C/C++, Java, JS/TS, Python, Rust, Go*.
   - Verified: `0xFF ^ 0x0F` = `1253437565941484265163826019287109375`; `0b1010 ^ 0b1100` = `1000000000000`; `uint32(5) ^ uint32(3)` = `125`; `a = 3; a ^= 2` = `9`.
   - Corpus hits: 0 / 726 files (`^` in Dewy is used only on decimal/rational math like `2^256`, `(1/6)^2`, `10^scale`; `^=` has 0 real uses).
   - Local rewrite: `a xor b` / `a xor= b` (bitwise XOR), or `a = a ^ b` (for `^=`) / decimal base or `int(a) ^ b` / `(0xFF) ^ b` (to silence).
5. **`--x` and `++x` (adjacent prefix double minus / double plus)** — *C/C++, Java, JS/TS (prefix inc/dec), Lua (`--` comment before one ident)*.
   - Verified: `let x = 5; let y = --x` compiles silently and prints `5 5` (computes `-(-x)`, never mutates `x`). Same for `++x` (`+(+x)`).
   - Corpus hits: 0 / 726 files.
   - Local rewrite: `x -= 1` / `x += 1` (mutate), or `-(-x)` / `+(+x)` (parentheses silence).
6. **`-x % n` and `-x // n` (unparenthesized unary `-` directly before `%` or `//`)** — *Python (and C/Java/JS/Rust/Go where unary `-` binds tighter than `%` and `/`)*.
   - Verified: `-7 % 3` = **`-1`** while `(-7) % 3` = **`2`** and `let a = -7; a % 3` = **`2`**! `-7 // 2` = **`-3`** while `(-7) // 2` = **`-4`** and `let a = -7; a // 2` = **`-4`**!
   - Corpus hits: 0 / 726 files.
   - Local rewrite: `(-7) % 3` / `(-7) // 2` (negate first) or `-(7 % 3)` / `-(7 // 2)` (parentheses silence).
7. **`[val; count]` (exactly two elements separated by `;`, second an integer)** — *Rust (`[val; count]` array repeat)*.
   - Verified: `[0; 10]` compiles silently to a 2-element array `[0 10]` instead of 10 zeros.
   - Corpus hits: 0 / 726 files (idiomatic Dewy 1-D arrays use spaces `[0 10]`, never `;`).
   - Local rewrite: `fill(0 10)` (repeat) or `[0 10]` (2-element array without `;`, silences).
8. **`"a" .. "b"` (bare `..` between strings outside `[...]`, or non-single-char strings)** — *Lua (`..` string concatenation)*.
   - Verified: `"hello" .. "world"` compiles silently to the string interval `[hello..world]`.
   - Corpus hits: 0 / 726 files.
   - Local rewrite: `"{a}{b}"` (concatenation) or `["hello".."world"]` (bracketed interval silences).
9. **`010`, `0755`, `0644` (leading-zero integer literal of digits `0`–`7`, length >= 2, not `0x`/`0b`/`0o` and not after `.`/`e`)** — *C/C++, Java, Go, shell, older JS/Python*.
   - Verified: `010` = `10`, `007` = `7` (decimal, not octal 8 / 7).
   - Corpus hits: 0 / 726 files (excluding scientific exponent `e-07`).
   - Local rewrite: `0o755` (octal) or `755` (drop leading zero for decimal, silences).
10. **Misleading indentation after unbraced `if`/`else`/`loop` (two+ lines indented past header, or `else` aligned to outer `if`)** — *Python (indentation blocks), C/C++/Java/JS/Go (`goto fail` / dangling `else`)*.
    - Verified: `if false\n x = 1\n x = 2` sets `x = 2` unconditionally; `loop i <? 3\n i += 1\n printl(i)` prints `3` once; `if a\n if b\n ...\nelse\n ...` attaches `else` to inner `if b`.
    - Corpus hits: 0 / 726 files.
    - Local rewrite: wrap body in `{ ... }`, or align the following line with `if`/`loop` (silences).
11. **`return` followed by a newline and a more-indented expression** — *C/C++, Java, Rust, Go (wrapped return expression)*.
    - Verified: `add = (a:int b:int) => {\n return\n a + b\n}` compiles silently with 0 warnings and returns `void`!
    - Corpus hits: 0 / 726 files.
    - Local rewrite: `return (` ... `)` (start on the `return` line), or `return;` / unindent if bare return was meant.
12. **Unread mutation of a by-value container parameter (`xs.push(1)`, `xs[0] = 99`, `d["a"] = 1`)** — *Python, JS/TS, Java, Go (reference-semantics lists/slices/maps)*.
    - Verified: `bump = (xs:array<int>) => { xs.push(1) }`, `set0 = (xs:array<int>) => { if xs.length >? 0 { xs[0] = 99 } }`, `put = (d:dict<string int>) => { d["a"] = 1 }` all compile silently with 0 warnings and leave the caller's collection untouched! (Record parameter `p.x += 1` already warns via `checks_thin.dewy:368`, though its hint says `loop @e in xs` instead of `@p:Point`.)
    - Local rewrite: `@xs:array<int>` (mutate caller's place) or read/return `xs` (silences).
13. **`a + b as T` / `a // b as T` (unparenthesized arithmetic before `as T`)** — *Rust, TypeScript, Swift, C# (`as` binds tighter than arithmetic)*.
    - Verified: `let a:float64 = 1.5; let b:float64 = 2.5; a + b as int64` = `4` (`(a + b) as int64`); `7 // 2 as float64` = `3.0` (`(7 // 2) as float64`).
    - Corpus hits: 0 / 726 files.
    - Local rewrite: `a + (b as T)` or `(a + b) as T` (parentheses silence).
14. **Trailing `;` on a pure (side-effect-free) final expression of an unannotated function (`add = (a:int b:int) => { a + b; }`)** — *C/C++, Java, JS/TS, Rust, MATLAB*.
    - Verified: `add = (a:int b:int) => { a + b; }` compiles silently with 0 warnings and infers `:>void`. (Calls with `;` like `foo();` are idiomatic — 1,564 hits in `compiler/` — so this fires only on pure expressions.)
    - Local rewrite: remove `;` to return `a + b`, or delete the dead expression / annotate `:>void`.
15. **Bonus small extension to existing `??` warning:** `x ?? d + 1` (currently `dewy_reader.dewy:2935` warns only when fallback is a literal `x ?? 0 + 1`, not a variable `x ?? d + 1`).

## Group B: Real valid-Dewy differences that CANNOT be warned on cleanly (false positives on idiomatic Dewy)

- **`"${name}"` (JS/TS/shell) and `"$name"` (shell/PHP):** `"${name}"` occurs **49 times** in Dewy's own compiler (printing `$tag` names) and is the natural way to format currency (`"Total: ${price}"`). Warning on it fails the zero-false-positive rule.
- **`a / b` on integers gives `Rational` (C/Java/Rust/Go expect truncating int div):** `xs[mid]`, `let m:int = a / b`, `x /= 2` already error with a `//` hint; warning on `int / int` generally would break Dewy's rational math.
- **`0..n` and `xs[a..b]` are inclusive (Rust expects exclusive):** `xs[0..xs.length]` and `loop i in [0..xs.length] { xs[i] }` already fail the bounds prover with a `)` hint; inclusive `0..n` and `xs[a..b]` are idiomatic Dewy.
- **`[1 2\n 3 4]` is 2×2 (Python/C/JS/Rust wrapped 1-D list) and `[1; 2; 3]` is 1-D (MATLAB 3×1):** intentional Dewy array-literal rules (Batch 6).
- **`a and b` / `a or b` on integers is bitwise (Python/JS/Lua truthy fallback):** idiomatic Dewy (`(crc << 1) and 0xFF`).
- **`let g = f` calls 0-arg `f()` (Python/JS/C function reference):** idiomatic Dewy (`let t = now`); passing `f` to a function parameter already errors with `@f` quick fix.
- **`x = 2` in a function mutates module-level `let x` (Python creates local):** idiomatic Dewy when `x` is declared above (games); globals declared *below* already warn (`check.jo:557`).
- **`xs [0]` / `f (5)` (space before `[` or `(`):** `foo(n [value])` occurs 158 times in `compiler/` as legitimate two-argument calls.
- **`1.0f` / `10s` (numeric literal suffixes):** `10u`, `10L`, `10u8` already error; `10s` is idiomatic duration; `1.0f` only compiles if a numeric variable `f` is in scope (valid math juxtaposition).
- **`f"hello {x}"` when a function `f(string)` is in scope:** without `f`, already errors with `"drop the f"`.
- **1-based indexing (`xs[1]`, MATLAB/Lua) and runtime negative `%` (`a % b`, C/Java/JS/Rust/Go):** indistinguishable from idiomatic Dewy at compile time.
- **`1 << n + 1` (Go only; Dewy matches C/Python/JS/Java/Rust):** 0 hits in corpus; could optionally be warned as parenthesize `1 << (n + 1)` vs `(1 << n) + 1`, though low bite rate (Go-only).
- **`let s = {1 2 3}` (Python set literal):** valid Dewy multi-value block; caught at set operations (`in?`).

## Group C: Already errors (hint-only, never need an opt-out)

- Operators/tokens: `==`, `!x` (needs unknown-ident hint once `!` is a name char!), `&&`, `||`, `**`, `x++`, `x--`, `<`, `>`, `<=`, `>=`, `:=`, `===`, `!==`, `~=`, `?.`, `a ? b : c`, `/* */`, `// comment` (unless 1 valid ident), `% comment`, `-- comment`, `&x`, `*p`, `^x`, `&^`, `->`, `::`, `0..=5`, `a = b = 1`, `if (x = 1)`.
- Punctuation/literals/types: commas in calls/arrays `[1, 2]` / `f(1, 2)`, slices `xs[a:b]` / `[:]`, `{"a": 1}`, `"{x:.2f}"`, `f"..."` (no `f`), `10u8`/`10i64`/`10u`/`10L`, `xs[-1]`, `xs[0..xs.length]`, `a + b` / `a * 3` on arrays, `'a' + 1`.
- Keywords/names: `for`, `while`, `elif`, `def`, `fn`, `func`, `function`, `class`, `var`, `local`, `switch`, `try`/`except`/`catch`/`throw`/`raise`, `null`/`nil`/`None`/`undefined`, `True`/`False`, `in` (no `?`), `is` (no `?`), `self`/`this`, `append`, `len`, `str`, `int` (when `int64`), etc. (`compiler/habits.dewy`, `compiler/dewy_grammar.dewy`, `compiler/dewy_reader.dewy`, `compiler/checks_compare_hints.dewy`).

## Bonus out-of-scope discoveries (for report only)

1. `printl(a =? b as int)` crashes at runtime with `panic: crashed: memory access at 0x18` (likely `bool as int` lowering bug).
2. `record_param_mut` (`move = (p:Point) => { p.x += 1 }`) warns with the loop-copy hint (`xs[i].hp -= 5`, `loop @e in xs`) instead of suggesting `@p:Point`.
3. `or_throw_prec` (`parse("10") + 1 or_throw`) gives a spurious time-zone `fold`/`gap` hint on `int | error + int`.
4. `rust_incl_eq` (`loop i in 0..=5 i`) gives an unrelated iterator-place error (`bind the iterator first...`) instead of a `0..=5` -> `[0..5]` hint.
