# Design round 1: warnings for other-language habits

Scratch folder: `~/dev/tmp/aoc/habit-warnings/`. Probes: `probes/`. Dogfood programs: `dogfood/` (`01`–`14`, all verified against `./tools/dewy` on master `874d71614`, plus the 2026-12-06 decision that ASCII `!` is a name character). Corpus false-positive checks ran across all 727 `.dewy` files in `compiler/`, `lib/`, and `examples/`.

---

## Summary

- **Q1 (Inventory):** **16** valid-Dewy habit traps across C/C++, Java, JS/TS, Python, Rust, Go, MATLAB, Lua, and shell are safe to warn on — every one reproduces silently today (or under the decided `!` identifier rule), produces **0 false positives** across 727 `.dewy` files, and has a clean local rewrite that both fixes the mistake and silences the warning. (Another **11** valid-Dewy habit warnings already ship in the compiler today; **12** real semantic differences cannot be warned on without false positives on idiomatic Dewy, notably `"${name}"` which appears 49 times in `compiler/`.)
- **Q2 (Default and opt-out):** **Default on, no opt-out metatags** — every warning is silenced locally by an unambiguous rewrite (spaces, parentheses, or the idiomatic spelling). Per-language opt-out tags fail because 14 of the 16 traps are shared across 4–8 languages, and per-warning tags bloat the metatag table for patterns with 0 real occurrences in 727 files. Under `$bulletproof`, habit warnings **stay warnings** (matching `x ?? 0 + 1`, `loop { ... }`, and `loop e in xs`), so adding a new habit warning in a future compiler never breaks old `$bulletproof` programs under the `$dewy.version` compatibility promise. In the editor, each warning offers **two** quick fixes: the habit fix (primary) and the keep-meaning silence rewrite (secondary).
- **Q3 (Spellings):** **No new spellings or metatags.** (Cold read skipped per the brief: *"Only if Q2 needs new metatags."*)
- **Strongest counterargument:** A programmer porting math formulas or generating Dewy code might still want one coarse escape hatch (e.g., `$habit_warnings = false`, mirroring `$prototype_warnings = false`) instead of rewriting sites locally; and a `$bulletproof` user might expect silent-bug traps like `if a =? 1 & b =? 2` or `0755` to fail compilation rather than warn. Both choices are additive and reversible before release.

### Question for David (D66)

#### D66 Q1 (b). Default-on habit warnings, silenced locally with no new metatags

Turn this on, and when a program writes one of the 16 valid-Dewy other-language traps (such as `x!=y`, `if a != b { ... }`, `x =? 1 & y =? 2`, `0xFF ^ 0x0F`, `a ^= b`, `--x`, `-7 % 3`, `[0; 10]`, `"a" .. "b"`, `0755`, misleading indentation after unbraced `if`/`loop`, `return` followed by an indented next line, unread mutation of a by-value container parameter, `a + b as T`, `1 << n + 1`, or a pure `a + b;` ending an unannotated function), the compiler emits a warning naming both what Dewy does and the likely fix. The editor offers two one-click quick fixes: the fix (e.g. `x not=? y`, `and`, `xor`, `fill(0 10)`, `0o755`, `{ ... }`) and the unambiguous rewrite that keeps Dewy's meaning and silences the warning (e.g. `x! = y`, `x =? (1 & y) =? 2`, `-(7 % 3)`, `[0 10]`, `755`). There are no per-language or blanket opt-out metatags, and these warnings remain warnings under `$bulletproof`.

```dewy
let perms = 0755               # warning: decimal 755; write `0o755` for octal, or `755` for decimal
if x =? 1 & y =? 2 { ... }     # warning: chained `x =? (1 & y) =? 2`; write `and`, or parenthesize
let buf = [0; 10]              # warning: 2-element array; write `fill(0 10)`, or `[0 10]`
x!=y                           # warning: assigns `y` to `x!`; write `x not=? y`, or `x! = y`
```

Keep habit warnings default on, silenced by local rewrites with no new opt-out metatags, and staying warnings under `$bulletproof`?

- **Rec:** yes. Across 727 real `.dewy` files every one of the 16 rules has 0 false positives, every rewrite makes the code clearer for future readers, 14 of 16 traps span 4–8 languages (making per-language tags untenable), and staying warnings under `$bulletproof` preserves the `$dewy.version` compatibility promise when new warnings are added later. **Unblocks:** implementing the `x!=y` warning and the full habit-warning set in one round, with no new metatag surface. **Reversible:** yes — adding a single coarse opt-out metatag or promoting selected warnings under `$bulletproof` later is purely additive.
- **You give up:** silencing a habit warning for a whole file or block without rewriting the ambiguous expression, and having `$bulletproof` reject these patterns as hard compile errors.

---

## Q1. Inventory of other-language habits

### Sources checked

- `resources/discussion_points.md`: no prior entry on habit-warning opt-outs; confirmed `x = y` returns `void`, `//` is floor division, `%` is floored modulo, `;` discards outside `[...]` and separates dimensions inside `[...]`, `&`/`|`/`~` share meaning with `and`/`or`/`not` at tighter precedence.
- `docs/LANGUAGE.md`: existing warning-silencing tag is `$prototype_warnings = false` (line 6540); `$bulletproof` promotes two specific safety/input warnings (`$no_implicitly_ignored_errors`, `$no_file_relative_argv_paths`, lines 6699–6700); existing habit/pitfall warnings (`x ?? 0 + 1` line 5540, `loop x in xs` line 5655, `match` bare arm line 6356) have no opt-out metatag and silence locally.
- `archive/master-pre-restart:site/reference/src/{lexical-structure,operators-and-precedence}.md`: confirmed `!` is a base identifier character, `return` takes a value only from its own line, and the precedence table (`~` 150, `^` 140, `* / // %` 130, unary `+-` 125, `+-` 120, `<< >>` 110, `..` 100, `&` 90, `|` 85, `??` 82, comparisons 80, `not` 75, `and` 70, `or` 60, `as` 50).
- `compiler/`: `habits.dewy`, `dewy_grammar.dewy` (`dn_operator_habit`), `dewy_reader.dewy` (`rd_dc_atom_mistake`, `rd_dc_def_habit`, `??` and `loop` warnings), `checks_thin.dewy`, `checks_thin_expr.dewy`, `checks_loop_copies.dewy`, `checks_index_hooks.dewy`, `checks_match_hooks.dewy`, `juxtapose.dewy`, `binary_operator_checks.dewy`, `checks_call_hints.dewy`, `call_argument_checks.dewy`, `lsp_fixes.dewy`.

### Group A: Valid Dewy with a different meaning — warnable (16 rules, 0 hits in 727 `.dewy` files)

Every case below compiles silently today (or under the decided `!` identifier rule), produces a different result from what the writer meant, has **0 false positives** in `compiler/`, `lib/`, and `examples/`, and has a local rewrite that both fixes the bug and silences the warning.

| # | Code | Languages | Writer meant | What Dewy does | Bite rate | Fix / silence rewrites |
|---|---|---|---|---|---|---|
| 1 | `x!=y` (no spaces; `x` bound, `x!` unbound) | C/C++, Java, JS/TS, Python, Rust, Go, shell | `x not=? y` | Assigns `y` to a new binding (or record field, in `[x!=y]`) named `x!`; valid in statements, `f = (x y) => x!=y`, match arms, `[x!=y]` (decided 2026-12-06) | High | Fix: `x not=? y` · Silence: `x! = y` |
| 2 | `if a != b { ... }` / `loop a != b { ... }` (ident `!` immediately followed by `=`) | C/C++, Java, JS/TS, Python, Rust, Go, shell | `if a not=? b { ... }` | When `a:bool`, `if` takes `a` as condition, `! = b` as its body, and `{ ... }` runs **unconditionally**! (When `a` is non-bool, gives confusing `if` type error instead of suggesting `not=?`) | High | Fix: `a not=? b` · Silence: `if a { ! = b }` or `! = b` |
| 3 | `x =? 1 & y =? 2`, `x >? 0 & y >? 0`, `x =? 1 \| y =? 2` | MATLAB, C/C++, Java, JS/TS, Python, Rust, Go | `x =? 1 and y =? 2` / `or` | `&` (90) and `\|` (85) bind tighter than comparisons (80), which chain: `x =? (1 & y) =? 2` (`false` when `x=1, y=2`!) and `x >? (0 & y) >? 0` (always `false`!) | High | Fix: `and` / `or` · Silence: `x =? (1 & y) =? 2` |
| 4 | `a & b` / `a \| b` on `bool` operands (`false & f()`) | MATLAB, C/C++, Java, JS/TS, Python, Rust, Go | Short-circuiting `a and b` / `a or b` | Eager: `false & f()` calls `f()`! (Unidiomatic: `decisions.md` batch 10 reserves `&`/`\|` for types and bitwise masks) | Medium | Fix: `a and b` / `a or b` · Silence: bind RHS first if eager eval was wanted |
| 5 | `0xFF ^ 0x0F`, `0b1010 ^ 0b1100`, `u1 ^ u2` (both `uint*`), or any integer `a ^= b` | C/C++, Java, JS/TS, Python, Rust, Go | Bitwise XOR `a xor b` / `a xor= b` | Exponentiation: `0xFF ^ 0x0F` = $1.25 \times 10^{36}$, `0b1010 ^ 0b1100` = $10^{12}$, `uint32(5) ^ uint32(3)` = `125`, `a ^= 2` squares `a` | High | Fix: `a xor b` / `a xor= b` · Silence: `a = a ^ b`, decimal base (`255 ^ 15`), or `int(u1) ^ u2` |
| 6 | `--x`, `++x` (adjacent prefix double `-` / `+`) | C/C++, Java, JS/TS, Lua (`--` comment) | `x -= 1` / `x += 1` (or `#` comment) | Double unary `-(-x)` / `+(+x)` = `x`: silent no-op (`let y = --x` leaves `x` unchanged!) | High | Fix: `x -= 1` / `x += 1` · Silence: `-(-x)` / `+(+x)` |
| 7 | `-x % n`, `-x // n` (unparenthesized unary `-` before `%` or `//`) | Python, C/C++, Java, JS/TS, Rust, Go | `(-7) % 3` (= `2`), `(-7) // 2` (= `-4`) | Unary `-` (125) binds looser than `%`/`//` (130), so `-7 % 3` = `-(7 % 3)` = `-1` (differs from `let a = -7; a % 3` = `2`!) and `-7 // 2` = `-3` | High | Fix: `(-7) % 3` / `(-7) // 2` · Silence: `-(7 % 3)` / `-(7 // 2)` |
| 8 | `[val; count]` (2 elements separated by `;`, second an int) | Rust | `fill(val count)` | 1-D array of 2 elements `[val count]` (`[0; 10]` has length 2!) | Medium | Fix: `fill(0 10)` · Silence: `[0 10]` |
| 9 | `"a" .. "b"` (bare `..` between strings outside `[...]`, or length != 1) | Lua | `"{a}{b}"` (concatenation) | String interval `[a..b]` | Medium | Fix: `"{a}{b}"` · Silence: `["a".."b"]` |
| 10 | `010`, `0755`, `0644` (leading-zero integer of octal digits, not `0x`/`0b`/`0o`, not after `.`/`e`) | C/C++, Java, Go, shell, older JS/Python | Octal `0o10` (= 8), `0o755` (= 493) | Decimal `10`, `755` | Medium | Fix: `0o755` · Silence: `755` |
| 11 | Unbraced `if`/`else`/`loop` followed by 2+ indented lines, or `else` aligned to outer `if` | Python, C/C++, Java, JS/TS, Go | Both lines inside `if`/`loop`, or `else` on outer `if` | Only first line is the body; second indented line runs unconditionally! `else` binds to inner `if` | High | Fix: wrap body in `{ ... }` · Silence: align second line with `if`/`loop` |
| 12 | `return` followed by a newline and a more-indented expression | C/C++, Java, Rust, Go | Return the expression on the next line | `return` ends at the newline and returns `void`; next line is silently dead | Medium | Fix: `return (expr)` · Silence: `return;` and unindent |
| 13 | Unread mutation of a by-value container param (`xs.push(1)`, `xs[0] = 99`, `d[k] = v`) | Python, JS/TS, Java, Go | Mutate caller's array/dict | Mutates local copy and discards it; caller's collection is unchanged (extends existing `p.x += 1` / `loop e in xs` check!) | High | Fix: `@xs:array<T>` · Silence: read or return `xs` |
| 14 | `a + b as T`, `a // b as T` (unparenthesized arithmetic before `as T`) | Rust, TypeScript, Swift, C# | `a + (b as T)` / `a // (b as T)` | `as` (50) binds looser than arithmetic (120–130), so `1.5 + 2.5 as int64` = `(1.5 + 2.5) as int64` = `4` | Medium | Fix: `a + (b as T)` · Silence: `(a + b) as T` |
| 15 | `1 << n + 1` (unparenthesized `+`/`-` adjacent to `<<`/`>>`) | Go, Swift (and C/Rust/Python confusion) | `(1 << n) + 1` (Go) | `+` (120) binds tighter than `<<` (110): `1 << (n + 1)` (`1 << 2 + 1` = `8`, not `5`) | Low–Med | Fix: `(1 << n) + 1` · Silence: `1 << (n + 1)` |
| 16 | Pure (side-effect-free) final expression with `;` in unannotated function (`=> { a + b; }`) | C/C++, Java, JS/TS, Rust, MATLAB | Return `a + b` | `;` discards `a + b`, so function silently infers `:>void` (calls like `foo();` stay silent: 1,564 valid uses in `compiler/`) | High | Fix: drop `;` · Silence: annotate `:>void` or delete dead expr |

Two small extensions to **existing** warnings belong in the same implementation round:
- **Extend `??` precedence warning (`dewy_reader.dewy:2935`):** today `x ?? 0 + 1` warns (literal fallback), while `x ?? base + 1` (variable fallback) does not. Extending it to any simple fallback (`ident` or literal) catches `maybe ?? base + 1` (`06_js_template_and_coalesce.dewy`) with 0 hits in 727 files.
- **Enable regex `{4}` interpolation warning for Dewy (`checks_thin_expr.dewy:342`):** today `not files[...].is_dewy` disables it for `.dewy` files, so `"[0-9]{4}"` silently becomes `"[0-9]4"` (`10_shell_and_python_mixed.dewy`). Enabling it for Dewy (suggesting `r"[0-9]{4}"` or `"[0-9]\{4\}"`) has 0 false positives in 727 files (the 4 `\{digits\}` matches are `\u{...}` Unicode escapes).
- **Fix existing record-parameter hint (`checks_thin.dewy:368`):** `move = (p:Point) => { p.x += 1 }` already warns, but suggests `loop @e in xs` instead of `@p:Point`.

*Note on `x!=y` wording:* Dewy's inequality operator is `not=?`, not `!=`. So for `x!=y`, the fix rewrite is `x not=? y` and the silence rewrite is `x! = y` (with spaces around `=`).

### Existing valid-Dewy habit warnings already in the compiler (11)

Dewy already ships a whole family of default-on, self-silencing habit warnings — none has an opt-out metatag:

1. `x ?? 0 + 1` (`dewy_reader.dewy:2935`) — silence with `(x ?? 0) + 1` or `x ?? (0 + 1)`
2. `loop { ... }\n body` (`dewy_reader.dewy:9164`) — Rust infinite loop; silence with `loop true { ... }` or body on same line
3. `a[i ..]` (`checks_index_hooks.dewy:226`) — silence with `a[i [..]]` or `a[i..]`
4. `x(...)` where numeric local hides a function (`juxtapose.dewy:286`) — silence with `x * (...)`
5. `loop e in xs { e.hp -= 1 }` (`checks_loop_copies.dewy:138`) and copied local write (`checks_thin.dewy:368`) — silence with `loop @e in xs` or reading `e`
6. `match x { name => ... }` (`checks_match_hooks.dewy:53`) — silence with `_` or `name:T`
7. `p"{argv[1]}"` (`file_relative_paths.dewy:224`) — file-relative `p` vs `cwd`; silence with `p"{cwd}/{argv[1]}"` (promoted to error by `$no_file_relative_argv_paths` in `$bulletproof`)
8. `rgb(255 0 0)` / `hsv(180 ...)` (`checks_call_hints.dewy:21–28`) — Processing/CSS 0..255 and 0..360 vs 0..1
9. `random_int(1 6)` / `random(1 6)` (`call_argument_checks.dewy:318–323`) — exclusive upper bound vs inclusive
10. `now()` / bare `close` (`call_style.dewy:93,117`) — value vs void zero-arg call style
11. `x = ...` mutating a global declared *below* the function (`check.jo:557`) — silence with `let x` or moving global above

### Group B: Real valid-Dewy differences that CANNOT be warned on (would break idiomatic Dewy)

Warning on any of these fails the zero-false-positive rule:

1. **`"${name}"` (JS/TS/shell) and `"$name"` (shell/PHP):** `"${name}"` evaluates to `"$value"`. Empirically it appears **49 times in `compiler/`** (formatting Dewy `$tag` names like ``"`${name}` is a setting"``) and is the natural way to format currency (`"Total: ${price}"`). Cannot warn without taxing real Dewy code.
2. **`a / b` on integers gives `Rational` (C/Java/Rust/Go expect truncating int div):** `7 / 2 =? 3` is `false` (`7/2`). Most bugs (`xs[mid]`, `let m:int = a / b`, `x /= 2`) already fail typechecking with a `//` hint; warning on `int / int` breaks Dewy's rational arithmetic.
3. **`0..n` and `xs[a..b]` are inclusive (Rust expects exclusive):** `xs[0..xs.length]` and `loop i in [0..xs.length] { xs[i] }` already fail the bounds prover with a `)` hint; inclusive ranges are idiomatic Dewy.
4. **`[1 2\n 3 4]` is 2×2 (Python/C/JS/Rust wrapped 1-D list) and `[1; 2; 3]` is 1-D (MATLAB 3×1):** intentional Dewy array-literal rules (Batch 6); shape mismatches are caught by types.
5. **`a and b` / `a or b` on integers is bitwise (Python/JS/Lua `port or 3000`):** idiomatic Dewy (`(crc << 1) and 0xFF`, `decisions.md` batch 10).
6. **`let g = f` calls 0-arg `f()` (Python/JS/C function reference):** idiomatic Dewy (`let t = now`); passing `f` to a callable parameter already errors with an `@f` quick fix.
7. **`x = 2` in a function mutates a module-level `let x` declared above (Python creates local):** idiomatic Dewy (game `update` functions).
8. **`xs [0]` / `f (5)` (space before `[` or `(`):** `set_list(n [value])` appears **158 times in `compiler/`** as valid two-argument calls.
9. **`10s` / `1.0f` (C/Java/Rust numeric literal suffixes):** `10u`, `10L`, `10u8` already error; `10s` is idiomatic duration; `1.0f` only compiles if a numeric variable `f` is in scope (valid juxtaposition multiplication).
10. **`f"hello {x}"` when a function `f(string)` happens to be in scope:** without `f`, already errors with `"drop the f: every string interpolates"`.
11. **1-based indexing `xs[1]` (MATLAB/Lua) and runtime negative `a % b` (C/Java/JS/Rust/Go):** indistinguishable from idiomatic Dewy at compile time.
12. **`let s = {1 2 3}` (Python set literal):** valid Dewy multi-value block `(1 2 3)`; caught at set operations (`in?`).

### Group C: Habits that are already compile errors (hint-only, never need an opt-out)

- **Operators/syntax:** `==`, `&&`, `||`, `**`, `x++`, `x--`, `<`, `>`, `<=`, `>=`, `:=`, `===`, `!==`, `~=`, `?.`, `a ? b : c`, `/* ... */`, `// comment` (unless 1 bound ident), `% comment`, `-- comment`, `&x`, `*p`, `^x`, `&^`, `->`, `::`, `0..=5`, `a = b = 1`, `if (x = 1)`, `if c; { ... }`.
- **Important follow-up for `!x` once `!` is a name char:** today `!x` hits `dn_operator_habit` as token `'bang'` and prints ``(`not x` negates, and `x not=? y` asks whether two values differ)``. Once `!` starts an identifier, `!done` will become an **unknown-identifier error** for `'!done'` — so `checks_hints.dewy` must detect a leading `!` when `done` is in scope and suggest `not done`!
- **Punctuation/literals/types:** commas `[1, 2]` / `f(1, 2)`, slices `xs[a:b]` / `[:]`, `{"a": 1}`, `"{x:.2f}"`, `f"..."` (no `f`), `10u8`/`10i64`/`10u`/`10L`, `xs[-1]`, `xs[0..xs.length]`, `[1 2] + [3 4]`, `[1 2] * 3`, `'a' + 1`.
- **Keywords/names:** `for`, `while`, `elif`, `def`, `fn`, `func`, `function`, `class`, `var`, `local`, `switch`, `try`/`except`/`catch`/`throw`/`raise`, `null`/`nil`/`None`/`undefined`, `True`/`False`, `in`/`is` without `?`, `self`/`this`, `append`, `len`, `str`, etc. (`compiler/habits.dewy`, `compiler/dewy_reader.dewy`, `compiler/checks_compare_hints.dewy`).

---

## Q2. Default, opt-out granularity, `$bulletproof`, and editor UX

### 1. Default on vs opt-in

**Recommend: default on.** Newcomers — and experienced programmers switching from C, Python, JS, or Rust — do not know which Dewy constructs diverge from their habits, so they will never know to opt into a metatag before getting burned. Every one of Dewy's 11 existing habit warnings is already default on.

### 2. Opt-out granularity

Weighing the four options:

1. **No opt-out metatag — local rewrite silences every warning (recommended).**
   - Every rule in Group A has **0 false positives across 727 real `.dewy` files**. Idiomatic Dewy never triggers them, so experienced Dewy users have nothing to turn off.
   - Every rule has a 1-step local rewrite (`x! = y`, `x =? (1 & y) =? 2`, `(-7) % 3` / `-(7 % 3)`, `a = a ^ b`, `-(-x)`, `[0 10]`, `["a".."b"]`, `755`, `{ ... }`, `return (...)`, `(a + b) as T`, `1 << (n + 1)`) that is *objectively clearer* for every future reader. Even a Dewy expert benefits from writing `x! = y` (which `dewy fmt` already produces) or `-(7 % 3)` rather than silencing a warning file-wide.
   - Matches all 11 existing habit/pitfall warnings in Dewy (`x ?? 0 + 1`, `loop { ... }`, `a[i ..]`, `loop e in xs`, `match` bare arm, etc.), none of which has an opt-out metatag. (`$prototype_warnings = false` is different: under `$prototype`, deferring 50 bounds proofs has *no* cheap local rewrite short of proving all 50.)
   - Follows Dewy's standing rule ("new syntax must be shown unavoidable") and is **reversible**: if a future warning ever lacks a clean local rewrite, a single opt-out tag can be added without breaking anything.
2. **Per-language opt-out tags (`$c_warnings = false`, `$python_warnings = false`, …) — reject.**
   - 14 of the 16 traps are shared across 4–8 languages (`x!=y`, `!=`, `&`/`|` in comparisons, `^`/`^=`, `--x`/`++x`, `-x % n`, `0755`, misleading indentation, `return\n expr`, unread container-param write, `a + b as T`, `1 << n + 1`, pure `expr;`). Only two (`[0; 10]` Rust, `"a" .. "b"` Lua) belong to one language.
   - Because of that overlap, turning off `$c_warnings = false` either leaves `x!=y` and `^` firing (because Python, Java, JS, Rust, and Go also have them — forcing users to disable 6+ language tags!) or silently suppresses Python/Rust/JS warnings too (contradicting the tag's name). It also embeds an unbounded list of third-party language names into Dewy's core metatag namespace.
3. **Per-warning opt-out tags (`$octal_warnings = false`, `$xor_warnings = false`, …) — reject.**
   - Adds 16+ metatags to a compiler that currently has ~40 built-in metatags for the entire language (`compiler/directive_ops.dewy`), for patterns that occur 0 times in 727 files, and encourages keeping cryptic syntax instead of writing the clearer form.
4. **One coarse opt-out tag (e.g., `$habit_warnings = false`) — fallback only.**
   - Avoids the overlap problem of per-language tags and the bloat of per-warning tags, and mirrors `$prototype_warnings = false`. Still unnecessary given 0 corpus hits and clean local rewrites, so recommend **none** and keep this as the clean fallback if David wants a file-level escape hatch for generated code.

### 3. Behavior under `$bulletproof`

**Recommend: stay warnings under `$bulletproof`.**

- `$bulletproof` enforces **runtime soundness and eventuality coverage**: no traps, no hidden allocations/copies, no deadlocks, no ignored errors (`$no_implicitly_ignored_errors`), no unconfined or unbased paths (`$confine_external_paths`, `$no_file_relative_argv_paths`). Every tag in `lib/directives.dewy` turns off a runtime assumption or closes an unhandled failure path.
- Habit warnings are **syntax/idiom disambiguations**, the same tier as `x ?? 0 + 1`, `loop { ... }`, `a[i ..]`, `match` bare arm, and `loop e in xs` — all of which stay warnings under `$bulletproof`.
- **Decisive reason (`$dewy.version` 100-year promise):** If `$bulletproof` promoted habit warnings to compile errors, then adding a new heuristic habit warning in a future compiler version would **break existing `$bulletproof` programs** unless every warning were version-gated. Keeping them as warnings lets future compilers add better habit detection freely without ever breaking compilation.

### 4. Editor presentation and quick fixes

Dewy's LSP (`compiler/lsp_fixes.dewy`) already turns warning messages into VS Code `quickfix` code actions (`p"{cwd}/..."`, `loop @x in xs`, `float64` growth). Each habit warning should:

1. Show as a **warning** (yellow squiggle) on the exact offending token/span, with a concise message stating what Dewy does and both rewrites.
2. Offer **two** `quickfix` actions in `textDocument/codeAction`:
   - **Primary (preferred):** apply the likely intended fix (e.g. `Change 'x!=y' to 'x not=? y'`, `Change '&' to 'and'`, `Change '^' to 'xor'`, `Change '[0; 10]' to 'fill(0 10)'`, `Change '0755' to '0o755'`, `Wrap body in '{ ... }'`, `Mark '@xs' to update caller`).
   - **Secondary:** apply the unambiguous rewrite that keeps Dewy's meaning and silences the warning (e.g. `Add spaces: 'x! = y'`, `Parenthesize: 'x =? (1 & y) =? 2'`, `Rewrite as 'a = a ^ b'`, `Write '[0 10]'`, `Drop leading zero: '755'`, `Parenthesize: '-(7 % 3)'`, `Align line with 'if'`).

---

## Q3. Spellings

No new metatags or spellings are proposed under Q2's recommendation, so no cold read is needed.

If David prefers the single coarse opt-out fallback (Option 4 in Q2), a brief follow-up cold read using `~/dev/tmp/naming-1107/` should test candidate spellings patterned after `$prototype_warnings = false` (such as `$habit_warnings = false`, `$other_language_warnings = false`, `$syntax_habit_warnings = false`) before naming it.

---

## Dogfood

14 runnable programs in `~/dev/tmp/aoc/habit-warnings/dogfood/`: 10 written as newcomers from C, Python, MATLAB, Rust, Lua, JS/TS, Java, Go, and shell write them (`01`–`10`), plus 4 idiomatic Dewy control programs (`11`–`14`). Every program was run with `./tools/dewy`; all 14 exited `0`.

**Iteration during dogfood:** On the first pass, Go's `1 << 2 + 1` in `08_go_slice_and_octal.dewy` was left unwarned (scoring 4 on *safe by default* / *complete*). Checking the 727-file Dewy corpus showed **0** unparenthesized `<<`/`>>` + `+`/`-` expressions, so adding rule #15 (`1 << (2 + 1)` vs `(1 << 2) + 1`, like Clang's `-Wshift-op-parentheses`) raised `08` to 5/5 with 0 false positives. Similarly, running `10_shell_and_python_mixed.dewy` revealed that `checks_thin_expr.dewy:342` had gated off `"[0-9]{4}"` for `.dewy` files, and running `06` revealed `dewy_reader.dewy:2935` skipped variable fallbacks (`maybe ?? base + 1`); both were added to the round with 0 corpus false positives.

| # | Program | Origin | Runs today (`./tools/dewy`) | Warnings under proposal | False pos. | Opt-out cost | Obv | Disc | Conc | Safe | Comp | Notes vs Python / Go / Rust / TS / Swift |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01 | `01_c_bitflags_xor.dewy` | C | `rc=0`, 0 warn (`perms=755 toggled=3331788543 acc=4096 count=5 next=5`) | 4 warnings (#10 `0755`, #5 `^` hex, #5 `^=`, #6 `--count`) | 0 | 0 (1-click fixes) | 5 | 5 | 5 | 5 | 5 | Beats C/Python/JS (all silent on at least one); matches Rust/Swift safety |
| 02 | `02_python_indent_and_mod.dewy` | Python | `rc=0`, 0 warn (`ran=10 wrap=-1 q=-3 items=["a"]`) | 4 warnings (#11 indent, #7 `-7 % 3`, #7 `-7 // 2`, #13 `tags.push`) | 0 | 0 | 5 | 5 | 5 | 5 | 5 | Catches Python indent + copy-param + unary-mod traps simultaneously |
| 03 | `03_matlab_conditions_semi.dewy` | MATLAB | `rc=0`, 0 warn (`ok=false hit=no`) | 3 warnings (#3 `x >? 0 & y >? 0`, #3 `1 =? 1 & 2 =? 2`, #16 `w * h;`) | 0 | 0 | 5 | 5 | 5 | 5 | 5 | Prevents silent chained-bitwise `false` and accidental `void` return |
| 04 | `04_rust_array_as_loop.dewy` | Rust | `rc=0`, 0 warn (`len=2 total=4 frac=3.0`) | 3 warnings (#8 `[0; 10]`, #14 `a + b as int64`, #14 `7 // 2 as float64`) | 0 | 0 | 5 | 5 | 5 | 5 | 5 | Catches Rust repeat-array and `as`-precedence traps cleanly |
| 05 | `05_lua_concat_and_or.dewy` | Lua | `rc=0`, 0 warn (`greeting=[hello ..world] chosen=8120`) | 1 warning (#9 `"hello " .. "world"`); `port or 3000` unwarned (Group B) | 0 | 0 | 5 | 5 | 5 | 4 | 4 | `port or 3000` is idiomatic bitwise OR in Dewy (decided batch 10); Rust/Go/Swift avoid via type error |
| 06 | `06_js_template_and_coalesce.dewy` | JS/TS | `rc=0`, 0 warn (`hi $ada \| side-effect \| n=11 ok=false`) | 2 warnings (`??` var ext, #4 `false & check()`); `"hi ${user}"` unwarned (Group B) | 0 | 0 | 5 | 5 | 5 | 4 | 4 | Warning on `"${x}"` would break 49 compiler strings and currency (`13`); unavoidable without escaping `\$` |
| 07 | `07_java_return_and_dangling.dewy` | Java/C | `rc=0`, 0 warn (`status=guest m=0`) | 3 warnings (#12 `return\n`, #11 dangling `else`, #13 `counts[k] = 1`) | 0 | 0 | 5 | 5 | 5 | 5 | 5 | Matches Clang `-Wmisleading-indentation` + JS/Swift return hygiene |
| 08 | `08_go_slice_and_octal.dewy` | Go | `rc=0`, 0 warn (`mode=644 nums=[9 8 7] bits=8`) | 3 warnings (#10 `0644`, #13 `xs[0] = 0`, #15 `1 << 2 + 1`) | 0 | 0 | 5 | 5 | 5 | 5 | 5 | After iteration adding #15, catches all 3 Go traps with 0 corpus hits |
| 09 | `09_bang_neq_habits.dewy` | C/Py/JS/Rust/Go/sh | `rc=0`, 1 unused warn (`ran=true`; simulates `!` via `z`) | 2 warnings (#1 `x!=y`, #2 spaced `if a != b { ... }`) | 0 | 0 (`x! = y`) | 5 | 5 | 5 | 5 | 5 | Crucial catch: spaced `if a != b { ... }` silently ran block unconditionally when `a:bool` |
| 10 | `10_shell_and_python_mixed.dewy` | Shell/Py | `rc=0`, 1 existing warn (`pts=1 re=[0-9]4 sum=3`) | 3 warnings (existing loop copy, enabled `"[0-9]{4}"`, #11 loop indent) | 0 | 0 | 5 | 5 | 5 | 5 | 5 | Enabling `literal_interpolation_warning` for Dewy closes regex gap |
| 11 | `11_idiomatic_math_and_units.dewy` | Idiomatic | `rc=0`, 0 warn (`p=1024 half=7/2 mod=2 div=-4 g=[2 2]`) | **0 warnings** | **0** | 0 | 5 | 5 | 5 | 5 | 5 | `2^10`, `7/2`, `(-7)%3`, `[1 2; 3 4]`, `[1 -2]`, `0..4` all silent |
| 12 | `12_idiomatic_bitwise_and_masks.dewy` | Idiomatic | `rc=0`, 0 warn (`perms=493 has=true masked=86 x=240 acc=19`) | **0 warnings** | **0** | 0 | 5 | 5 | 5 | 5 | 5 | `0o755`, `flags & 0x0F =? 0x0B`, `and 0xFF`, `xor`, `xor=` all silent |
| 13 | `13_idiomatic_strings_and_calls.dewy` | Idiomatic | `rc=0`, 0 warn (`Total: $42 tag: $runtime_checks`) | **0 warnings** | **0** | 0 | 5 | 5 | 5 | 5 | 5 | Currency `"${price}"`, metatag ``"`${tag}`"``, `touch(5);`, `['a'..'z']`, copy-and-return all silent |
| 14 | `14_idiomatic_places_and_casts.dewy` | Idiomatic | `rc=0`, 0 warn (`buf=10 total=4 items=["a" "b"]`) | **0 warnings** | **0** | 0 | 5 | 5 | 5 | 5 | 5 | `@tags`, `(a + b) as int64`, `fill(0 10)`, `not=?` all silent |

Every score below 5 (`05`, `06`) is an explicit, verified tradeoff against Dewy's own idiomatic surface (`a or b` on ints; `"${tag}"` and `"${price}"` in strings) — not a gap in the opt-out design.

---

## Implementation plan (sized for one round)

All checks are local, demand-driven, O(1) at each parsed/checked node, and add **zero** new passes or hot-path allocations.

1. **Lexer / parser checks (`compiler/dewy_lex.dewy`, `compiler/dewy_lexer.dewy`, `compiler/dewy_reader.dewy`, `compiler/dewy_grammar.dewy`):**
   - Implement the decided `!` name-character change; emit warning #1 (`x!=y` unspaced when `x` is bound and `x!` is not) and warning #2 (ident `!` immediately followed by `=` with no space, e.g. `if a != b { ... }`).
   - Add unknown-ident hint in `compiler/checks_hints.dewy` for leading `!name` when `name` is in scope (`not name`).
   - Emit parser warnings for:
     - #3 unparenthesized `&`/`|` inside a comparison chain;
     - #6 adjacent prefix `--x` / `++x`;
     - #7 unparenthesized unary `-` directly over `%` or `//`;
     - #8 two-element `[a; b]` where `;` separates two items and `b` is integer-shaped;
     - #9 bare `"a" .. "b"` string range outside `[...]` (or multi-char strings);
     - #10 leading-zero octal-digit integer literals (`010`, `0755`);
     - #11 misleading indentation after unbraced `if`/`else`/`loop` and dangling `else` aligned with outer `if`;
     - #12 `return` followed by a newline and a more-indented expression;
     - #14 unparenthesized arithmetic directly left of `as T`;
     - #15 unparenthesized `+`/`-` adjacent to `<<`/`>>`;
     - Extend `dewy_reader.dewy:2935` (`??` precedence) to simple identifier fallbacks (`x ?? d + 1`).
2. **Typechecker checks (`compiler/binary_operator_checks.dewy`, `compiler/checker_assigns.dewy`, `compiler/checks_thin.dewy`, `compiler/checks_thin_expr.dewy`, `compiler/checks_loop_copies.dewy`, `compiler/checker_body_results.dewy`):**
   - #4 `bool & bool` / `bool | bool` (suggest `and`/`or`).
   - #5 integer `^=` and `^` with `0x`/`0b`/`0o` literal or two `uint*` operands (suggest `xor`/`xor=`).
   - #13 unread mutation (`push`, `pop`, `insert`, `remove`, `clear`, `extend`, `xs[i] = ...`, `d[k] = ...`) on a by-value container parameter (and fix `checks_thin.dewy:368` so record-parameter writes suggest `@p:T`, not `loop @e in xs`).
   - #16 pure final expression discarded with `;` in an unannotated function body.
   - Enable `literal_interpolation_warning` (`checks_thin_expr.dewy:342`) for `.dewy` files with Dewy's escape syntax (`r"[0-9]{4}"` / `"[0-9]\{4\}"`).
3. **Editor quick fixes (`compiler/lsp_fixes.dewy`):**
   - Add two-action `quickfix` entries (primary habit fix + secondary keep-meaning silence rewrite) for each of the 16 warnings.
4. **Docs (`docs/LANGUAGE.md`):**
   - Add one short paragraph under **Directives** (near `$prototype_warnings`, line 6540) noting that warnings for common other-language traps are on by default, stay warnings under `$bulletproof`, and are silenced locally by writing the unambiguous form.
   - Mention the `x!=y` and `!` rules where identifiers/comparisons are introduced.
5. **Tests:** Add focused test files under `tests/` (one for parser/checker habit warnings + silence rewrites, one for LSP dual quick fixes, plus verifying `python3 -m tools.core test --quick` stays green with 0 new warnings on the self-hosted compiler).

---

## Out-of-scope discoveries (found while probing; not acted on)

1. `printl(a =? b as int)` crashes at runtime with `panic: crashed: memory access at 0x18` (`probes/as_prec_cmp.dewy`).
2. `move = (p:Point) => { p.x += 1 }` warns with the loop-copy message (`loop @e in xs`) instead of suggesting `@p:Point` (`probes/record_param_mut.dewy`, `compiler/checks_thin.dewy:368`).
3. `let n = parse("10") + 1 or_throw` emits an unrelated zoned-time `fold`/`gap` hint on `int | error + int` (`probes/or_throw_prec.dewy`).
4. `loop i in 0..=5 i` emits an unrelated iterator-place error (`bind the iterator first...`) instead of a `0..=5` -> `[0..5]` hint (`probes/rust_incl_eq.dewy`).
