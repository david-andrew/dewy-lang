# Mask Logic Design Round — Research Notes

## 1. Current State in Dewy (Verified with Compiler & Probes)

- **Boolean `not` / `~` ALREADY works on `array<bool>`**:
  - `not [true false true]` -> `[false true false]` (1-D, 2-D, packed 1-D, packed 2-D, `checker_logic.dewy:62`, `checks_value_hooks.dewy:265`, `lib/std/nd.jo:1402`).
  - `~[true false true]` -> `[false true false]`.
  - `not a .=? 2` -> `[true false true]` (because `not` prec 75 < `.=?` prec 80).
  - `~a .=? 2` -> error (`(~a) .=? 2`, because `~` prec 150 > `.=?` prec 80).
  - `not [1 2 3]` -> error (`expected bool, found array<int>`).
  - `not a` on `array<0|1>` -> error (`expected bool, found array<0 | 1>`).
- **Binary logic on arrays FAILS today**:
  - `a and b`, `a or b` on `array<bool>` -> error (`expected bool, found array<bool>`). Arrays are NOT truthy (`if a` is also a compile error).
  - `a xor b`, `a & b`, `a | b` on `array<bool>` -> error (`operator ^/&/| is not defined for array<bool> and array<bool>`).
  - `a .and b`, `a .& b`, `.not a`, `.~a` -> parse/field errors (`array<bool> has no field 'and'`, `expected a member name`, `expected an expression, found '.'`).
  - `a .* b` on `array<bool>` -> error (`operator * is not defined for bool and bool`). (`numeric .* bool` works via `__mask_mul`.)
  - Dotted comparisons do NOT chain: `2 .<=? xs .<=? 3` fails (`(2 .<=? xs) .<=? 3` compares bool with int).
- **Keywords and `.` member access**:
  - `and`, `or`, `xor`, `nand`, `nor`, `xnor`, `not` are reserved word operators (`rd_dc_word_operator`) and CANNOT name variables, parameters, or struct fields (`R:type = [and:int64]` and `R:type = [not:int64]` are compile errors).
  - Dewy ALREADY lexes `.not=?`, `.not<?`, `.not<=?`, `.not>?`, `.not>=?` (`dewy_lexer.dewy:1353-1364`).
  - Fields starting with those prefixes (`r.anderson`, `r.order`, `r.notify`) are ordinary identifiers; checking non-identifier-continuation after `.and`/`.or`/`.xor`/`.not`/`.nand`/`.nor`/`.xnor` avoids any clash.
  - `r .x` (space before `.`) currently parses as member access on the same line; `.+`/`.-` are already separate tokens from `.`.
  - Prefix dotted operators `.-xs` and `.+xs` ALREADY exist (`dewy_reader.dewy:1282`, `LANGUAGE.md:3841`).
- **Two-valued types (`0|1`, `'#'|'.'`)**:
  - Scalar `a:0|1`, `b:0|1`: `a and b`, `a or b`, `a xor b` ALREADY compile and preserve `0|1` (bitwise integer ops!).
  - Scalar `not a` / `~a` on `a:0|1`: returns `-2` (for `1`) / `-1` (for `0`) — two's complement integer bitwise NOT! By substitution invariance, `not 1` must remain `-2`; flipping `0|1` in-domain is `1 - a` or `a xor 1`.
  - Scalar `'#' and '.'` on `'#'|'.'`: compile error. String-literal unions are explicitly **unordered** (decisions.md:212), so neither `'#'` nor `'.'` is intrinsically true or false. Logic on `array<'#'|'.'>` converts via comparison (`grid .=? '#'`).
- **Counting and positions today**:
  - `xs.count(true)` / `count(xs true)` works on 1-D, N-D, and packed `array<bool>`.
  - `xs.count(f)` / `count(xs f)` works on 1-D, N-D, and packed arrays.
  - `count(mask)` (1-arg) FAILS today (`no version of 'count' takes 1 argument`).
  - `sum(mask)` ALREADY returns `int` (count of trues) on 1-D and N-D `array<bool>`, and `sum(mask axis=k)` works along an axis!
  - `any(mask)` / `mask.any` and `all(mask)` / `mask.all` ALREADY work (1-arg, `array<bool>` only) on 1-D, N-D, and packed arrays.
  - `xs.index_of(x)` returns first index (`int | Missing`; word-wide `tzcnt` on packed arrays).
  - `xs.find(f)` returns first matching element (`T?`); `xs.find_index(f)` returns first matching index (`int`).
  - No positions function (`argwhere` / `nonzero` / `where` / `positions`) exists yet.

## 2. Existing Decisions & Prior Art in Repo

- `docs/design/tensors.md`:
  - "Dot operators (Julia-style, with cues from MATLAB) broadcast: `a .* b`, `m .+ row`, and `f.(xs)` vectorizes any function."
  - "Plain operators work where the meaning without broadcasting is obvious: `a + b` on same-shape arrays is elementwise, and `A * B` is matrix multiply. Shapes are checked at compile time. Comparisons are the exception: plain `<?` on two arrays orders them as Python lists do (lexicographically, one `bool`), and `a .<? b` compares element by element."
- `docs/design/decisions.md` Batch 10:
  - "`&`/`and`, `|`/`or` and `~`/`not` are each the same operator: each pair means exactly the same thing and differs only in precedence and in which one is idiomatic where. The idiom: `&`, `|`, `~` in type expressions; `and`, `or`, `not` in value expressions. Bitwise work on integers may use the symbols for their tighter precedence (`~flags & 3`, LANGUAGE.md)."
- `docs/design/decisions.md` D59:
  - Packed storage on `array` (`packed=uint8|uint16|uint32|uint64|false`, `bit_order=`). "Element-wise `and`/`or`/`xor` on bool arrays is a later round."
  - In `bit-arrays/round1.md` §4: "`a and b`, `a or b`, `a xor b`; dotted `.and` etc. to broadcast — natural extension: `not xs` already maps over a bool array, and `and`/`or`/`xor` are already the bitwise operators on integers."
- `docs/design/decisions.md` D66 (habit warnings):
  - `x =? 1 & y =? 2` warns (`&` binds tighter than comparisons; write `and`). Same rule extends cleanly to `a .>=? lo .& a .<=? hi` -> `.and`.
- `docs/design/proposals/text-grids/round1.md` lines 398, 567–569:
  - 9 of 15 Q2 programs and 2 Q1 programs reached for `count(mask)`; `xs.count(true)` exists.
  - Program 06 (roguelike) needed positions of `@`, `$`, `D` (`argwhere`).

## 3. Design Questions to Resolve via Dogfood + Cold Read

### Q1: Element-wise logic
- Dotted logic operators: `.and`, `.or`, `.xor`, `.nand`, `.nor`, `.xnor`, `.not` (word precedence, below `.=?`), plus `.&`, `.|`, `.~` (symbol precedence, above `.=?`), plus compound assignments `.and=`, `.or=`, `.xor=`, `.&=`, `.|=`.
  - Broadcasts on `array<bool>`, `array<int*>`/`array<0|1>` (bitwise), `array<set<T>>`, and user types overloading `__and__` etc.; fuses in `dot_template`; never short-circuits.
- Key choice to weigh carefully:
  - **Option A (Both: plain same-shape on `array<bool>` + dotted broadcast)**:
    - Plain `and`/`or`/`xor`/`nand`/`nor`/`xnor`/`not` (and `&`/`|`/`~`, `and=`/`or=`/`xor=`/`&=`/`|=`) work element-wise on **same-shape** `array<bool>` (matching existing `not m`, `tensors.md`, and D59's `bit-arrays/round1.md`). Scalar+array or stretched shapes require the dot (`.and`). Does NOT short-circuit.
  - **Option B (Dotted only)**:
    - All element-wise logic uses `.and`/`.or`/`.xor`/`.not` (and `.&`/`.|`/`.~`). Plain `and`/`or`/`xor`/`not` stay scalar-only (removing today's `not m` on bool arrays for orthogonality).
- Must test both in dogfood AND cold read (`m1 and m2`, `m1 .and m2`, `.not m`, `not m`, `m1 .& m2`, `img .>=? lo .and img .<=? hi`, `img .>=? lo and img .<=? hi`)!

### Q2: Counting and positions
- Sub-question 2a: `count(mask)` (1-arg on `array<bool>` and streams of `bool`) vs `mask.count(true)` / `sum(mask)` only.
  - Watch the UFCS trap: `mask.count` might read as `mask.length` (Swift/C#)! Must test `count(mask)`, `count(xs .>? 0)`, `mask.count` cold!
- Sub-question 2b: Positions function for `array<bool>` (1-D -> `array<int64>`, 2-D -> `array<array<int64 length=2>>`, N-D -> `array<array<int64 length=R>>`, any-rank -> `array<array<int64>>`, all indices proven in bounds!) vs comprehensions only.
  - Candidate names to cold-read: `argwhere`, `nonzero`, `where`, `positions`, `true_positions`, `indices_where`, `positions_where`, `true_indices`, `find_all`, `locate`.
