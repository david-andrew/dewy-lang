# D68. Element-wise logic on boolean arrays (round 1)

Follow-up to D59 (bit arrays), the numeric sweep (`01_bool_mask_ops.dewy`, `08_life.dewy`, `12_threshold_mask.dewy`), and D64 (text grids).

## Summary

**Recommendations**

| Question | Kind | Recommendation | Reversible? |
|---|---|---|---|
| **Q1. Element-wise logic** | (b) new surface + changes today's `not m` | Add the dotted broadcast forms of all logical/bitwise operators: `.and`, `.or`, `.xor`, `.nand`, `.nor`, `.xnor`, `.not`, `.&`, `.|`, `.~` and compound `.and=`, `.or=`, `.xor=`, `.&=`, `.|=`, each at its scalar precedence. Plain `and`/`or`/`xor`/`not` stay scalar (today's `not m` on `array<bool>` becomes an error pointing to `.not m`). | Yes — adding plain same-shape `and`/`or`/`xor`/`not` later is purely additive. |
| **Q2a. Counting trues** | (b) keep existing | Keep `mask.count(true)` (plus `mask.count(false)`, `xs.count(pred)`, `sum(mask)`). Do **not** add 1-arg `count(mask)` / `mask.count`. Add a targeted diagnostic on `count(bool_array)` pointing to `mask.count(true)`. | Yes — adding 1-arg `count(mask)` later is purely additive. |
| **Q2b. Mask positions** | (b/c) new library function | Add `true_indices(mask)` (also callable as `mask.true_indices`) on `array<bool>`: returns `array<int64>` for 1-D and `array<array<int64 length=R>>` (list of `[r c]` pairs in row-major order) for rank `R >= 2`, with all indices proven in bounds and word-wide `tzcnt` lowering on packed arrays. | Yes — additive library function and name. |

**New spellings (every one tested cold in `r48` and `r49`)**

- Dotted word logic: `.and`, `.or`, `.xor`, `.nand`, `.nor`, `.xnor`, prefix `.not`, and compound `.and=`, `.or=`, `.xor=` (precedence below `.=?`, matching scalar word logic).
- Dotted symbol logic: `.&`, `.|`, prefix `.~`, and compound `.&=`, `.|=` (precedence above `.=?`, matching scalar symbol logic).
- Library function: `true_indices(mask)` / `mask.true_indices`.

**Strongest counterarguments**

1. **Dotted-only vs. plain same-shape `and`/`or`/`xor`/`not` on `array<bool>`.** Today `not m` already works on `array<bool>` (1-D, N-D, and packed), `docs/design/tensors.md` says *"Plain operators work where the meaning without broadcasting is obvious: `a + b` on same-shape arrays is elementwise"*, and D59's `bit-arrays/round1.md` §4 sketched `a and b` on same-shape bool arrays with `.and` for broadcasting. Under dotted-only, `img .>=? lo .and img .<=? hi` and `born = .not cur .and n .=? 3` carry dots even when shapes match, and today's `img[not fg] = 0.0` becomes `img[.not fg] = 0.0`.
   *Why dotted-only still wins round 1:* (a) in the cold read (`r48`), all three fresh readers read every dotted form (`.and`, `.xor`, `.not`, `.&`, `.~`, `img .>=? lo .and img .<=? hi`) at confidence 4–5, and all three predicted `m1 and m2`, `img .>=? lo and img .<=? hi`, and `not m1` are type errors; (b) it matches `.-xs` (unary `-` on arrays is already an error), `.<?`, and 1-D `.+`/`.-`; (c) it keeps one invariant for booleans: plain `and`/`or` always short-circuits, dotted `.and`/`.or` never short-circuits; (d) it is strictly reversible (plain same-shape `and`/`or`/`xor`/`not` can be added later without breaking any code, whereas removing it later breaks code).
2. **Keeping `mask.count(true)` vs. adding 1-arg `count(mask)`.** In D64's text-grids round, 9 of 15 programs reached for `count(mask)` to mirror `any(mask)`/`all(mask)`, and inline expressions like `(xs .>=? lo .and xs .<? hi).count(true)` need parentheses around the mask.
   *Why keeping `mask.count(true)` still wins:* in Dewy, UFCS makes 1-arg `count(mask)` callable as `mask.count`, which failed the cold read (confidence 3, 3, 2; all three warned it collides with `.length`, and one read it as an unfinished call/error). Even `count(m1)` drew `.length` warnings from all three readers (4, 3, 3), while `m1.count(true)` passed 3/3 at confidence 5, 5, 4, and `valid.count(false)` counts false entries without allocating a negated mask.

---

## Prior art and existing Dewy rules

Relevant passages checked before proposing spellings:

- **`docs/design/decisions.md` (Batch 10, standing):** "`&`/`and`, `|`/`or` and `~`/`not` are each the same operator: each pair means exactly the same thing and differs only in precedence and in which one is idiomatic where. The idiom: `&`, `|`, `~` in type expressions; `and`, `or`, `not` in value expressions. Bitwise work on integers may use the symbols for their tighter precedence (`~flags & 3`, LANGUAGE.md)."
- **`docs/design/decisions.md` (D59):** Packed storage `packed=uint8|uint16|uint32|uint64|false` applies to any two-valued element type (`bool`, `0|1`, `'#'|'.'`). "Element-wise `and`/`or`/`xor` on bool arrays is a later round."
- **`docs/design/decisions.md` (D66, habit warnings):** `x =? 1 & y =? 2` warns because `&` binds tighter than comparisons and suggests `and`.
- **`docs/design/decisions.md` (enums, 2026-10-23):** "string-literal unions are unordered from the user's perspective; internal numbering is a representation detail and must not leak across subset/superset unions."
- **`docs/design/decisions.md` (helpers):** "`any`/`all` without a predicate apply only to `array<bool>` (idiom: `all(xs .>? 0)`)."
- **`docs/design/tensors.md`:** "Dot operators (Julia-style, with cues from MATLAB) broadcast: `a .* b`, `m .+ row`, and `f.(xs)` vectorizes any function. Plain operators work where the meaning without broadcasting is obvious: `a + b` on same-shape arrays is elementwise, and `A * B` is matrix multiply."
- **`docs/LANGUAGE.md` (§1811, §3776–3848):** "Broadcast operators (`.+`, `.*`, `.<?`, ...) bind like their scalar forms." "`.-values` negates each element; `.+values` applies unary plus. ... Other dotted prefix operators remain unsupported." "In an elementwise product a `bool` counts as 1 or 0, so `xs .* (xs .>? 0.0)` keeps the positive elements."
- **`resources/discussion_points.md` (lines 2990–3026):** Lists `__and__`, `__or__`, `__xor__`, `__nand__`, `__nor__`, `__xnor__`, `__not__`, and `__vectorize__ // a .op b`.
- **Archived reference (`archive/master-pre-restart:site/reference/src/operators-and-precedence.md`):** Establishes the exact two-tier precedence split (`~` > `^` > `*` > `+` > `&` > `|` > comparisons > `not` > `and`/`nand` > `xor`/`xnor` > `or`/`nor`), with the note: "Word-`not` sits just above `and`, below the comparisons — the same symbol/word split — so `not x =? y` is `not (x =? y)` and `not a and b` is `(not a) and b`, while `~flags =? 0` is `(~flags) =? 0`."
- **Probed behavior today (`probes/`):**
  - `not [true false]` and `~[true false]` already broadcast on 1-D, 2-D, and packed `array<bool>` (`compiler/checker_logic.dewy:62`, `lib/std/nd.jo:1402`). `not a .=? 2` returns `[true false true]`. `not [1 2 3]` and `not a` on `array<0|1>` are errors.
  - `a and b`, `a or b`, `a xor b`, `a & b`, `a | b` on `array<bool>` are all compile errors today; arrays are not truthy (`if a` is also a compile error).
  - `a .and b`, `a .& b`, `.not a`, `.~a` fail to parse/typecheck today.
  - `a .* b` on `array<bool>` fails (`operator * is not defined for bool and bool`).
  - Dotted comparisons do not chain (`2 .<=? xs .<=? 3` fails as `(2 .<=? xs) .<=? 3`), making element-wise conjunction essential for range tests.
  - Scalar `a:0|1`, `b:0|1`: `a and b`, `a or b`, `a xor b` already preserve `0|1`; `not a` returns `-2`/`-1` (two's-complement integer NOT).
  - `and`, `or`, `xor`, `nand`, `nor`, `xnor`, `not` are reserved keywords and cannot name fields (`R:type = [and:int64]` is a compile error).

---

## Q1 (a/b). Element-wise logic: dotted word and symbol operators

Turn this on, and every logical/bitwise operator gets its dotted broadcast twin at its scalar precedence:

```dewy
# Boolean masks: word forms bind below comparisons — no extra parentheses
in_band  = img .>=? lo .and img .<=? hi
born     = .not cur .and n .=? 3
survive  = cur .and (n .=? 2 .or n .=? 3)
valid    = .not is_nan.(xs) .and xs .>=? 0.0
cell_ok  = row_ok[.. new] .and col_ok[new ..]      # N-D broadcasting
active   = enabled .and cell_ok                    # scalar broadcast
selected .or= pinned[new ..]                       # compound broadcast update

# Integer bitwise masks: symbol forms bind above comparisons — no extra parentheses
is_active = flags .& ACTIVE .not=? 0
read_only = flags .& (READ | WRITE) .=? READ
inverted  = .~flags .& masks
toggled   = flags .xor WRITE
flags .&= ~DIRTY

# Two-valued arrays
let a:array<0|1 length=[2 2]> = [1 0; 1 1]
let b:array<0|1 length=[2 2]> = [1 1; 0 1]
both:array<0|1 length=[2 2]> = a .and b            # bitwise 0|1 -> 0|1
flipped:array<0|1 length=[2 2]> = a .xor 1         # .not a is bitwise ~ (-2/-1)
walls = tiles .=? '#'                              # '#'|'.' has no truth order; compare first
```

### Exact rules

1. **Operator set and precedence.** Each dotted form keeps the exact precedence and associativity of its scalar twin (`compiler/dewy_grammar.dewy`):
   - Tight (symbol) tier, **above** comparisons (80): prefix `.~` (150), infix `.&` (90), infix `.|` (85).
   - Loose (word) tier, **below** comparisons (80): prefix `.not` (75), infix `.and` / `.nand` (70), infix `.xor` / `.xnor` (65), infix `.or` / `.nor` (60).
   - Compound assignment (10): `.and=`, `.or=`, `.xor=`, `.&=`, `.|=`.
   - Just like scalar `&`/`and`, `|`/`or`, `~`/`not`, each symbol/word pair is the same operation differing only in precedence and idiom.
2. **No short-circuiting.** Dotted operators evaluate all array and scalar operands once, left to right, before the element-wise pass (just like `.+`, `.*`, and `f.(xs)`). A guard in the left mask never suppresses evaluation or proof obligations in the right operand (`xs .not=? 0 .and (100 .// xs) .>? 5` still requires proving `xs` is nonzero). Plain `and`/`or` on scalar `bool` always short-circuit; dotted `.and`/`.or` never do.
3. **Operands and two-valued types.**
   - **`array<bool>`** (1-D, N-D, fixed, or `packed=`): element-wise boolean logic, broadcasting scalars and size-1 axes. Adjacent dotted operations and calls fuse into one loop via `dot_template` (zero intermediate mask allocations). Same-shape packed arrays with matching `packed=`/`bit_order=` lower word-wide (`and`/`or`/`xor`/`not` + tail mask).
   - **Integer arrays, including `array<0|1>`**: element-wise bitwise logic, matching scalar `and`/`or`/`xor`/`not`/`&`/`|`/`~`. For `0|1`, `.and`/`.or`/`.xor` preserve the `{0, 1}` domain so assigning to `array<0|1>` proves cleanly. `.not`/`~` on `0|1` remains two's-complement integer NOT (`-1`/`-2`), preserving substitution invariance with scalar `not 1 =? -2`; assigning `.not a` to `array<0|1>` fails narrowing with a hint suggesting `a .xor 1` or `1 .- a` (or `array<bool>`).
   - **Other two-valued unions (`array<'#'|'.'>`)**: string-literal unions are unordered (decisions.md), so neither member is intrinsically true or false. Logic on `array<'#'|'.'>` is a type error whose hint points to comparing first (`tiles .=? '#'`).
   - **Generic / custom types**: any element type supporting scalar `__and__`/`__or__`/`__xor__`/`__not__` (including `array<set<T>>`) works automatically through `dot_template`.
   - **Scalars**: `true .and false` gives `false`, matching `1 .+ 2` and `.-5`.
4. **Lexing, spacing, and clashes.**
   - `and`, `or`, `xor`, `nand`, `nor`, `xnor`, `not` are already reserved keywords and can never name variables, parameters, or struct fields.
   - The lexer recognizes `.and`, `.or`, `.xor`, `.nand`, `.nor`, `.xnor`, `.not` only when not followed by an identifier continuation character (and checks `.not=?`/`.not<?`/`.not<=?`/`.not>?`/`.not>=?` first, plus `=` for `.and=`/`.or=`/`.xor=`). So `x.order`, `x.norm`, `x.notify`, `x.not_found`, `x.anderson` remain ordinary member accesses.
   - `.not` followed by whitespace and `=?`/`<?`/`<=?`/`>?`/`>=?` (`a .not =? b`) merges to `.not=?` etc., matching scalar `a not =? b`.
   - `.not` is prefix-only (infix power `0`), so a new line starting with `.not m` starts a new expression rather than continuing the previous line. Infix `.and`/`.or`/`.xor`/`.&`/`.|` on a new line continue the previous expression, matching `.+` and `.-`.
   - An unspaced `x.and y` still lexes as `x .and y` (matching `x.+y` and `x.=?"#"`), and `x.and` alone is a syntax error expecting the right operand.
5. **Plain operators on arrays and diagnostics.**
   - Plain `m1 and m2`, `m1 or m2`, `m1 xor m2`, `m1 & m2`, `m1 | m2`, `not m1`, `~m1` on `array<bool>` are compile errors whose fix-it points to the dotted form (`.and`, `.or`, `.xor`, `.not`, …). This replaces today's special case where `not m1` / `~m1` worked without a dot on `array<bool>`, making `not` match unary `-` (`.-xs` works, `-xs` is an error).
   - Writing `.&` or `.|` between dotted comparisons (`img .>=? lo .& img .<=? hi`) triggers a habit warning/diagnostic (extending D66): *`.&` binds tighter than comparisons; write `.and` to combine masks, or parenthesize `(img .>=? lo) .& (img .<=? hi)`*.
   - `bool .* bool` remains an error (numeric `.*` `bool` stays for zero-masking numbers, `xs .* mask`); its error on `bool .* bool` points to `.and`.

### Alternative considered (for David's call)

Allow **plain** `and`, `or`, `xor`, `nand`, `nor`, `xnor`, `not` (and `&`, `|`, `~`, `and=`, `or=`, `xor=`, `&=`, `|=`) on **same-shape** `array<bool>` (keeping today's `not m` and matching `tensors.md`'s same-shape `a + b` rule and D59's `bit-arrays/round1.md` §4), while dotted `.and`/`.or`/`.xor`/`.not` broadcast across scalars and stretched axes. Scalar + array (`flag and mask`) stays an error under both options.

**Question for David (D68 Q1):** Add the dotted logic operators (`.and`, `.or`, `.xor`, `.nand`, `.nor`, `.xnor`, `.not`, `.&`, `.|`, `.~` and compound assignments) at their scalar precedences, and require the dot for all element-wise logic (replacing today's undotted `not m` on `array<bool>` with `.not m`)?

- **Rec:** yes (dotted-only). Unanimous in the cold read (3/3 on every dotted form; 0/3 expected undotted forms to work), fully orthogonal with `.-xs` and `.<?`, and preserves a clean short-circuit rule for `and`/`or` on booleans.
- **Unblocks:** D59's deferred word-wide bit-array logic, Game of Life, image band-pass masks, NaN/outlier data cleaning, histogram bins, and bitwise flag filtering without `1 .* m1 .* m2` workarounds or NumPy-style parentheses.
- **Reversible:** yes — allowing plain same-shape `and`/`or`/`xor`/`not` later is purely additive.

---

## Q2a. Counting true elements: keep `mask.count(true)`

Turn this on, and counting trues stays `mask.count(true)` (or `count(mask true)`), with `mask.count(false)` for false entries, `xs.count(pred)` for predicates without building a mask, and `sum(mask)` / `sum(mask axis=k)` for numeric totals and per-axis counts. Calling 1-arg `count(mask)` on a `bool` array reports: *`count` takes the value or predicate to count: write `mask.count(true)` (or `sum(mask)`).*

```dewy
n   = in_band.count(true)       # word-wide popcount on packed arrays
bad = valid.count(false)        # no negated mask allocated
pos = xs.count((>? 0))          # predicate directly, no mask allocated
per_col = sum(in_bins axis=0)   # already works along an axis
```

### Why not 1-arg `count(mask)` / `mask.count`

- In Dewy, any 1-arg free function `count(mask)` is also callable as the zero-arg method `mask.count`.
- In cold read `r48`, `m1.count` failed: confidence 3, 3, 2; all three readers warned it reads like `.length` (Swift/C#), and one read it as an unfinished call or error. Even `count(m1)` got confidence 4, 3, 3 with all three warning of `.length` confusion.
- By contrast, `m1.count(true)` passed 3/3 at confidence 5, 5, 4.
- Across the 13 dogfood programs, `mask.count(true)` / `valid.count(false)` scored 5 on every axis in 12 of 13 programs (only inline `(xs .>=? lo[b] .and xs .<? hi[b]).count(true)` in program 07 cost 1 point on conciseness, where `sum(in_bins axis=0)` already solves the whole histogram at once).

**Question for David (D68 Q2a):** Keep `mask.count(true)` (no 1-arg `count(mask)` / `mask.count`) and point 1-arg `count(bool_array)` errors to `mask.count(true)`?

- **Rec:** yes. `mask.count` failed the cold read on `.length` confusion, while `mask.count(true)` already exists, already runs word-wide `popcount`, and gives `mask.count(false)` for free.
- **Unblocks:** nothing blocked; avoids introducing a `.length` footgun.
- **Reversible:** yes — adding 1-arg `count(mask)` later is additive.

---

## Q2b (b/c). Mask positions: `true_indices(mask)`

Turn this on, and `true_indices(mask)` (or `mask.true_indices`) returns the positions where a `bool` array is `true`, in row-major order, with every returned index proven in bounds:

```dewy
primes   = is_prime.true_indices           # 1-D array<bool> -> array<int64>: [2 3 5 7 ...]
bad_at   = true_indices(.not valid)        # 1-D -> array<int64>: [1 3 4 7]
idx      = in_c.true_indices               # 1-D; any(in_c) proves idx is non-empty -> pts[idx 0]
peak_idx = peaks.true_indices .+ 1         # elements proven in [0..peaks.length) -> xs[peak_idx]
dragons  = true_indices(grid .=? 'D')      # 2-D array<bool length=[h w]> -> array<array<int64 length=2>>
loop [r c] in fg.true_indices { ... }      # unpacks [r c], both proven 0 <=? r <? h, 0 <=? c <? w
```

### Exact rules

1. **Return type mirrors `.length` by rank:**
   - 1-D `array<bool>` (length `n`): `array<int64>`, ascending, every element proven `0 <=? i <? n`.
   - Rank-`R` `array<bool length=[d1 ... dR]>` (`R >= 2`): `array<array<int64 length=R>>` (e.g. `array<[int64 int64]>` for 2-D), row-major order, coordinate `k` proven `0 <=? coord[k] <? d_{k+1}`.
   - Any-rank `array<bool length=[...]>` (D61): `array<array<int64>>` (coordinate lists of length `mask.length.length`), matching `mask.length` being `array<int64>` at unknown rank.
2. **Prover facts.**
   - `true_indices(mask).length <=? total_elements(mask)`.
   - `any(mask)` proves `not true_indices(mask).is_empty` (so `min`/`max`/`mean(pts[idx 0])` need no second check after `if any(in_c)`).
   - Every element is proven in bounds for indexing any same-shape array, eliminating `$runtime_checks` on `pts[idx 0]` and `xs[peak_idx]`.
3. **Bool-only.** Passing a non-bool array (e.g. `array<int>`) is a compile error suggesting `true_indices(xs .not=? 0)` (matching `any`/`all`).
4. **Performance.** On packed `array<bool packed=W>`, lowers word-wide via `tzcnt` / clear-lowest-bit (`w & (w - 1)`), 64 bits per word, with no brittle comprehension pattern matching needed.
5. **Earned by the dogfood.** 7 of 13 realistic programs needed mask-to-positions (sieve, AoC/roguelike map, bad-sample reporting, k-means row selection, flag matches, peak indices, 2-D foreground bounding box). Without it, 1-D needs `[loop i in 0.. and b in mask if b i]`, 2-D needs binding `let [h w] = mask.length` plus a nested comprehension, arbitrary rank cannot be expressed at all, and the prover loses element bounds.

**Question for David (D68 Q2b):** Add `true_indices(mask)` (also `mask.true_indices`) returning `array<int64>` for 1-D and `array<array<int64 length=R>>` for N-D?

- **Rec:** yes, named `true_indices`. Won the cold read 3/3 on both 1-D and 2-D at the highest confidence (5, 5, 4), reads naturally as both free call and method (`mask.true_indices`), and pairs with `index_of`.
- **Unblocks:** prime extraction, AoC/grid entity lookup, 1-D mask-to-row-index selection for 2-D matrices, peak/outlier reporting, and word-wide set-bit iteration on packed arrays.
- **Reversible:** yes — library addition and renameable.

---

## Cold-read results

Two rounds, three fresh readers each, candidates shuffled per reader, zero prior context (`coldread/r48/` and `r49/`).

### Round `r48`: logic operators and counting

| Expression | Reader a | Reader b | Reader c | Result |
|---|---|---|---|---|
| `m1 .and m2` | element-wise AND, bool array (5) | element-wise AND, bool array (5) | broadcasts logical AND, bool array (4) | **3/3** (5, 5, 4) |
| `m1 .xor m2` | element-wise XOR, bool array (5) | element-wise XOR, bool array (5) | broadcasts XOR, bool array (4) | **3/3** (5, 5, 4) |
| `img .>=? lo .and img .<=? hi` | 2-D in-range mask, no parens (5) | 2-D in-range mask, no parens (5) | 2-D in-range mask, no parens, eager (4) | **3/3** (5, 5, 4) |
| `.not m1` | element-wise NOT, bool array (4) | element-wise NOT, bool array (5) | broadcasts logical NOT, bool array (4) | **3/3** (4, 5, 4) |
| `flags .& bit .=? 0` | `(flags & bit) == 0`, bool array (5) | `(flags & bit) == 0`, bool array (5) | `(flags & bit) == 0`, bool array (4) | **3/3** (5, 5, 4) |
| `.~flags .& bit` | `(~flags) & bit`, `uint32` array (4) | `(~flags) & bit`, int array (5) | `(~flags) & bit`, `uint32` array (3) | **3/3** (4, 5, 3) |
| `img .>=? lo .& img .<=? hi` | precedence bug (4) | precedence bug (5) | precedence bug (4) | **3/3 caught trap** |
| `m1 and m2` | type error, use `.and` (3) | type error, plain `and` rejects arrays (4) | type error, doesn't broadcast (3) | **0/3 read as valid** |
| `img .>=? lo and img .<=? hi` | type error, use `.and` (4) | type error, needs broadcast (4) | type error, doesn't broadcast (3) | **0/3 read as valid** |
| `not m1` | type error, use `.not` (3) | type error, plain `not` rejects arrays (4) | type error, needs leading dot (3) | **0/3 read as valid** |
| `m1.count(true)` | counts `true`s (5) | counts `true`s (5) | counts `true`s (4) | **3/3** (5, 5, 4) |
| `count(xs .>=? lo)` | counts `>= lo` (4; mild `.length` note) | counts `>= lo` (4; `.length` note) | counts `>= lo` (4; `.length` note) | **3/3** (4, 4, 4) |
| `count(m1)` | counts `true`s (4; `.length` risk) | counts `true`s (3; `.length` risk) | counts `true`s (3; `.length` risk) | **3/3**, all warned `.length` |
| `m1.count` | counts `true`s / `.length` confusion (3) | counts `true`s / `.length` confusion (3) | unfinished call / error / `.length` (2) | **Failed** (3, 3, 2) |

Key takeaways: zero readers misread `.and` as member access; all three got the precedence of both tiers (`.and` below `.=?`, `.&` above `.=?`) right on first sight; all three expected plain `and`/`not` on arrays to be errors; `m1.count` failed on `.length` confusion.

### Round `r49`: mask-to-positions names

| Candidate | 1-D read (a / b / c) | 2-D read (a / b / c) | Conf (a, b, c) | Verdict |
|---|---|---|---|---|
| **`true_indices`** | `[1 3]` / `[1 3]` / `[1 3]` | `[r c]` pairs × 3 | **5, 5, 4 (14)** | **Winner** (clean free call & method) |
| `indices_where` | `[1 3]` × 3 | `[r c]` pairs × 3 | 5, 4, 4 (13) | Good free call; dangling as method |
| `true_positions` | `[1 3]` × 3 | `[r c]` pairs × 3 | 4, 5, 4 (13) | Strong runner-up |
| `where_true` | `[1 3]` × 3 | `[r c]` pairs × 3 | 4, 4, 4 (12) | Solid |
| `positions_where` | `[1 3]` × 3 | `[r c]` pairs × 3 | 4, 4, 4 (12) | Solid |
| `argwhere` | `[1 3]` or `[[1] [3]]` / `[[1] [3]]` / `[[1] [3]]` | `[r c]` pairs × 3 | 4, 5, 4 (13) | **Rejected**: 1-D misread as 2-D `[[1] [3]]` |
| `nonzero` | `[1 3]` / `[1 3]` / `([1, 3],)` | 2 parallel arrays × 3 | 3, 5, 4 (12) | **Rejected**: 2-D misread as `(rows, cols)` |
| `where` | `[1 3]` / `[1 3]` / `([1, 3],)` | 2 parallel arrays × 3 | 3, 4, 4 (11) | **Rejected**: 2-D misread as `(rows, cols)`; ternary clash |
| `positions` | `[1 3]` × 3 | `[r c]` pairs × 3 | 3, 4, 3 (10) | Lower confidence |
| `find_all` | `[1 3]` × 3 | `[r c]` pairs × 3 | 3, 3, 3 (9) | Low confidence; clashes with element-returning `find` |
| `indices` | `[1 3]` or `[0 1 2 3]` / `[1 3]` / `[1 3]` | `[r c]` or all 9 | 2, 3, 2 (7) | **Rejected**: ambiguous with all valid indices |

---

## Dogfood

13 realistic programs in `~/dev/tmp/aoc/mask-logic/dogfood/target/`, with today-runnable workarounds in `dogfood/today/` (all 13 today-variants compiled and ran via `./tools/dewy`). Graded 1–5 on **O**bvious, **D**iscoverable, **C**oncise, **S**afe by default, and **Cmp**lete against Python (NumPy), Go, Rust (ndarray), TypeScript, and Swift.

| # | Program | Today (O/D/C/S/Cmp) | Rec: dotted + `count(true)` + `true_indices` | Alt: +plain same-shape + `count(m)` | Notes |
|---|---|---|---|---|---|
| 01 | Image band-pass threshold & ROI mask | 3/3/3/5/3 | **5/5/5/5/5** | 5/5/5/5/5 | Beats NumPy's `(img >= lo) & (img <= hi)` (no parens). |
| 02 | Conway's Game of Life (2-D bool grid) | 2/2/2/5/2 | **5/5/5/5/5** | 5/5/5/5/5 | Replaces `1 .* (not cur) .* (n .=? 3)` workaround from `08_life.dewy`. |
| 03 | Sieve of Eratosthenes (`packed=uint64`) | 5/4/4/4/5 | **5/5/5/5/5** | 5/5/5/5/5 | `is_prime.true_indices` beats NumPy's `np.nonzero(p)[0]` and drops the comprehension. |
| 04 | AoC / roguelike 2-D text grid & entities | 2/2/2/5/3 | **5/5/5/5/5** | 5/5/5/5/5 | `treasure.true_indices` eliminates `let [h w]` + nested loop; `.or`/`.and` validate tiles cleanly. |
| 05 | Data cleaning (NaN, Inf, outlier masks) | 4/4/3/5/4 | **5/5/5/5/5** | 5/5/5/5/5 | `.not is_nan.(xs) .and ...` fuses in one pass; `valid.count(false)` avoids negating to count bad items. |
| 06 | K-means assignment & centroid update | 4/4/4/4/4 | **5/5/5/5/5** | 5/5/5/5/5 | `in_c.true_indices` feeds `pts[idx 0]` with proven bounds and non-emptiness after `any(in_c)` (no `$runtime_checks`). |
| 07 | Histogram bins (1-D & 2-D broadcast) | 2/2/2/5/3 | **5/5/4/5/5** | 5/5/5/5/5 | The one 4 (C): inline `(xs .>=? lo[b] .and xs .<? hi[b]).count(true)` needs parens; `sum(in_bins axis=0)` is 5/5/5/5/5. |
| 08 | 2-D row/col broadcast & scalar toggle | 2/2/2/5/3 | **5/5/5/5/5** | 5/5/5/5/5 | `[4 1] .and [1 3]`, `enabled .and cell_ok`, `selected .or= pinned[new ..]`. |
| 09 | Bitwise flag filtering (`array<uint32>`) | 4/4/3/5/4 | **5/5/5/5/5** | 5/5/5/5/5 | `flags .& ACTIVE .not=? 0` and `.~flags .& masks` need fewer parens than C, NumPy, Go, Rust, TS, and Swift. |
| 10 | Dense bitsets (`packed=uint64`), Hamming | 4/4/3/5/4 | **5/5/5/5/5** | 5/5/5/5/5 | Word-wide `.and`, `.or`, `.xor`, `.not`, `.and=`, `.or=`, `.count(true)`. |
| 11 | 1-D signal peak detection | 2/2/2/4/3 | **5/5/5/5/5** | 5/5/5/5/5 | `peaks.true_indices .+ 1` proven in bounds for `xs[peak_idx]`; beats NumPy's `np.nonzero(peaks)[0] + 1`. |
| 12 | 2-D foreground bbox & sparse COO | 3/3/3/4/3 | **5/5/5/5/5** | 5/5/5/5/5 | `fg.true_indices` gives row-major `[r c]` pairs ready for `loop [r _] in coords`. |
| 13 | Two-valued `array<0|1>` & `array<'#'|'.'>` | 3/3/3/4/3 | **5/5/5/5/5** | 5/5/5/5/5 | `0|1` preserves `0|1` under `.and`/`.or`/`.xor`; `.xor 1` flips; `'#'|'.'` compares via `.=? '#'`. |
| | **5s of 65** | **13 / 65** | **64 / 65** | **65 / 65** (before cold-read penalty) | |

The single 4 under **Rec** (program 07, inline `(expr).count(true)` vs `count(expr)`) is the honest cost of avoiding `m1.count`'s `.length` ambiguity; `sum(in_bins axis=0)` already avoids it for histograms. Under **Alt**, `m1 and m2`, `not m1`, and `m1.count` all failed cold read `r48`.

---

## Implementation plan (one round)

Demand-driven (touches only expressions containing dotted logic tokens or `true_indices`), O(AST size) per expression, zero cost on programs that don't use them.

1. **Lexer, tokens, grammar, reader:**
   - `compiler/dewy_tokens.dewy`, `compiler/dewy_lexer.dewy`: add `dot_and`, `dot_or`, `dot_xor`, `dot_nand`, `dot_nor`, `dot_xnor`, `dot_not`, `dot_amp`, `dot_pipe`, `dot_tilde`, `dot_and_assign`, `dot_or_assign`, `dot_xor_assign`, `dot_amp_assign`, `dot_pipe_assign`. Word forms require a non-identifier byte after the keyword (after checking `.not=?`/`.not<?`/etc. and `=` for compound forms).
   - `compiler/dewy_grammar.dewy` (and frozen twin `dewy_grammar.jo` if applicable): assign exact scalar precedences (`dot_tilde` prefix 150, `dot_amp` 90, `dot_pipe` 85, `dot_not` prefix 75, `dot_and`/`dot_nand` 70, `dot_xor`/`dot_xnor` 65, `dot_or`/`dot_nor` 60, compound assigns 10).
   - `compiler/dewy_reader.dewy` (and `compiler/dewy_node_rare.dewy`): parse prefix `.not` / `.~` (with `NF_BROADCAST`), merge `.not` + comparison token (with space) to `.not=?` etc., lower `.nand`/`.nor`/`.xnor` as `.not (a .and/.or/.xor b)`, and lower dotted binary and compound logic forms into broadcast nodes.
2. **Checker and fusion:**
   - `compiler/dotted_checks.dewy`: extend `dot_base_op` and `dot_template` to handle unary `.not`/`.~` and binary `.and`/`.or`/`.xor`/`.&`/`.|` (emitting eager scalar ops inside the element template so adjacent dotted comparisons/calls fuse into one loop). Preserve integer literal-union domains (`0|1`) on element temporaries `__b{tag}e{k}` so `array<0|1>` `.and`/`.or`/`.xor` stay `array<0|1>`.
   - `compiler/checker_assigns.dewy`, `compiler/checker_compound_values.dewy`, `compiler/checks_assign_hooks.dewy`: support `.and=`, `.or=`, `.xor=`, `.&=`, `.|=` on arrays and selections (eager, no short-circuit).
   - `compiler/checker_logic.dewy`, `compiler/binary_operator_checks.dewy`: replace today's plain `not`/`~` broadcast on `array<bool>` with a clear fix-it pointing to `.not`/`.~`; add fix-its on plain `and`/`or`/`xor`/`&`/`|` and `bool .* bool` pointing to `.and`/`.or`/`.xor`; add a hint when `.not` on `array<0|1>` fails narrowing to `array<0|1>` (suggesting `.xor 1` or `1 .- a`); add a hint on `array<'#'|'.'>` logic pointing to `.=? '#'`.
   - `compiler/habit_warnings.dewy`: extend D66's `&`-vs-comparison warning to `.&`/`.|` next to dotted comparisons (`.=?`, `.>=?`, …).
   - Diagnostic on 1-arg `count(bool_array)` pointing to `mask.count(true)`.
3. **Packed word-wide fast paths & `true_indices`:**
   - `lib/core/array.jo`, `lib/std/dewy.jo`, `lib/std/nd.jo`:
     - Word-wide packed helpers (`__pnd_and`, `__pnd_or`, `__pnd_xor`, `__pnd_not` and 1-D packed twins) dispatched when shapes and `packed=`/`bit_order=` storage match; tail bits masked after `.not`/`.nand`/`.nor`/`.xnor`.
     - `true_indices` overloads for 1-D `array<bool>`, fixed/packed 1-D `array<bool>`, N-D `array<bool length=[...]>`, and packed N-D `array<bool>` (using `tzcnt` / `w & (w - 1)` on packed storage).
   - `compiler/facts_library.dewy` / `compiler/facts_arrays.dewy`: propagate `true_indices(mask)` bounds (`0 <=? i <? mask.length` for 1-D, per-axis bounds for N-D, length `<=? total`, non-empty when `any(mask)`).
4. **Tests & docs:**
   - New test directories: `tests/cases/mask_logic/` (1-D, N-D, scalar broadcast, packed, `0|1`, `'#'|'.'`, bitwise `uint32`, compound assigns, precedence, fusion, habit warnings, diagnostics) and `tests/cases/true_indices/` (1-D, 2-D, 3-D, packed, empty, prover bounds).
   - `docs/LANGUAGE.md`:
     - "Operators and precedence" (~line 1776–1815): note dotted logic operators (`.and`, `.or`, `.xor`, `.nand`, `.nor`, `.xnor`, `.not`, `.&`, `.|`, `.~`) and their precedence/non-short-circuiting.
     - "Arrays" (~line 2963, ~line 3071): update packed bit-array word-wide list (`not` -> `.not`, add `.and`/`.or`/`.xor`/`true_indices`), document `true_indices` beside `index_of`/`count`/`any`/`all`.
     - "Dotted operators" (~line 3776–3848): add dotted logic operators, unary `.not`/`.~` (updating "Other dotted prefix operators remain unsupported"), and compound `.and=`/`.or=`/`.xor=`/`.&=`/`.|=`.

## Outside this round (found, not acted on)

- **`xs[peak_idx]` on `array<rational>` fails** (`11_peaks_today`): `__pick_indices` in `lib/core/array.jo:256` creates refined elements via unchecked zero initialization when indexing an `array<rational>` with an index array.
- **Broadcast element temporaries drop `0|1` domains** (`13_two_valued_today`): `let both:array<0|1 length=[2 2]> = a .* b` fails to prove bounds because `__b1e0` loses `a`'s `0|1` literal-union range inside `dotted_checks.dewy`. (Fixing this for logic ops in step 2 will also benefit `.*`.)
- **Unary `.-a` on a new line attaches to the previous statement as binary subtraction** (`probes/84_newline_prefix_dot_minus.dewy`): because `dot_minus` is both infix and prefix, `a = [1 2]\n.-a` parses as `a = [1 2] .- a`.
- **Dotted shifts `.<<` / `.>>`**: natural bitwise companions to `.&` / `.|` / `.~` on integer arrays; deferred as out of scope.
- **`mask.count(true axis=k)`**: `sum(mask axis=k)` already counts trues along an axis; adding `axis=` to `count` is a natural later extension if wanted.
