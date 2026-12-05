# Q2 dogfood: strings and characters

**Scope.** Dotted operators on text, `char` as a grapheme, `loop c in s`, `s[i]`, `s.chars` / `s as array<char>`, turning text into a grid with `stack(loop line in lines line.chars)`, and masks like `grid .=? '#'`.

**Method.** 15 programs (01–14, plus 01b), written on paper. This worker could not run commands, so all `.today.dewy` files are **not run**. Per the coordinator's update, **rule B is the main design** and the programs are written in B's form, with A's spelling in comments. Four columns are graded:

- **B**: as specified and as cold readers read it, 3/3.
  - A `char` operand is one value: `c .=? '#'` is a bool.
  - A lone string acts as its characters: `s .=? '#'` gives one bool per character, and `s .=? t` compares character by character with a length obligation.
  - Beside an array operand, a string is one element: `names .=? s`.
- **B+**: B plus the fixes recommended at the end.
- **A**: the draft. Text is one value, and a dotted operator whose operands are all text is a compile error pointing at `.chars`.
- **A+C**: A plus rule C and the fix-it order (Changes 1 and 2), with A's scope stated (generic instances).

**Grades** are five digits: obvious, discoverable, concise, safe by default, complete. Each is judged against Python, Go, Rust, TypeScript and Swift; 5 means as good as the best peer or better. Swift is the closest peer, since its `String` is a collection of grapheme `Character`s (`s.map { $0 == "#" }`).

## Results

| # | Program | Description | B | B+ | A | A+C | Change notes |
|---|---|---|---|---|---|---|---|
| 01 | day03-strict | David's day 3: reject anything but `#`/`.` with `[row, col]`; checked square shape | 55555 | 55555 | 55555 | 55555 | no dotted op on text alone |
| 01b | day03-strict-typed | same with D58 `string<chars=Tile>`; element type `Tile` | 44555 | 44555 | 44555 | 44555 | the 4s are D58's two new concepts, not Q2 |
| 02 | day03-trusting | `walls = stack(loop line in lines line .=? '#')` after one `all` assert | 55555 | 55555 | 54555 | 54555 | B accepts David's first try; A needs one round trip |
| 03 | rsvp-names | `names .=? "bob"`, `answers .=? "yes"`, `names .=? who` | 54455 | 55455 | 54455 | 55455 | the slip `name .=? "bob"` needs a fix-it that says `=?`; concise 4 is no dotted `and`/`count` (not Q2) |
| 04 | box-ids-hamming | AoC 2018 d2p2; `count(a .not=? b)` | 55545 | 55555 | 54545 | 54555 | `a.chars .not=? b` is silently all-true under both rules; rule C rejects it |
| 05 | unicode-names | ≤10 graphemes shown, ≤32 bytes stored on a boundary, flags, é vs e+◌́ | 54453 | 54454 | 54453 | 54454 | grapheme equality undecided; byte count is long-winded |
| 06 | map-tile-positions | roguelike: positions of `@`, `$`, `D`; floor count | 54444 | 54454 | 54444 | 54454 | `grid .=? tile` (a config string) silently empty unless rule C; no mask→positions (not Q2) |
| 07 | password-policy | AoC 2020 d2; `count(pw .=? letter)`, `pw[i] =? letter`, `char(x) or_throw` | 54555 | 55555 | 55545 | 55555 | B is *safer* here: the slip `letter = "a:"` becomes a length error, where A's `.chars` form is silent |
| 08 | dna | GC via `.in? "GC"`, mutations, reverse complement over `string<chars=Base>` | 54554 | 55555 | 55554 | 55555 | B pairs both sides of `.in?`; needs the container rule. `join` should keep `chars=` |
| 09 | wordle | `Word = string<length=5>`; `guess .=? answer` proven by the type | 55555 | 55555 | 54555 | 54555 | B's best case |
| 10 | log-levels | `levels .=? "ERROR"`, per-service counts; slip `level .=? "ERROR"` | 53455 | 55455 | 54455 | 55455 | under B the slip gives a length error that never says `=?` |
| 11 | generic-helpers | `where_eq<T>(column:array<T> value:T)`; `matching<T>(a b) => a .=? b` | 45555 | 45555 | 55533 | 55555 | under B, `matching`'s result type is `bool` or `array<bool>` depending on `T` (loud at the caller; inherent) |
| 12 | glyph-rows | 2-D sheet; blank columns, `grid .=? bar.chars` row broadcast | 35535 | 45555 | 55535 | 55555 | `grid .=? "#####..#.."` silently false under both; under B the same string alone is per character |
| 13 | xmas-search | AoC 2024 d4; `grid[r c] =? word[k]`, diagonals joined | 55455 | 55455 | 55455 | 55455 | concise 4 is bounds tests (not Q2); `word[k]` must be O(1) for ASCII |
| 14 | rule-b-edges | config tile map written to hit B's edges | 23524 | 44555 | 44424 | 54455 | see the B failure list below |

**5s out of 70** (01b excluded):

| Rule | 5s |
|---|---|
| B as specified | 47 |
| B+ | 57 |
| A as drafted | 44 |
| A+C | 56 |

With their fixes the two are tied. B wins obvious and concise for per-character work; A wins generic consistency and reversibility. B without its fixes is not safe to ship (program 14).

## B's failure cases (looked for hard)

Each case gives the code, what B does, how loud it is, and the fix.

1. **A char array meets a whole string: silent.** The code is `s.chars .=? t`, `grid .=? "#.#"` or `grid .=? cfg.wall` (programs 04, 06, 12, 14c).
   - **What B does:** beside an array, the string is one element, so each char is compared with all of `t`. The result is all false whenever `t` isn't one grapheme.
   - **Why it is worse under B:** the same string alone compares per character, so `"#.#" .=? row` and `row.chars .=? "#.#"` silently disagree. A has the same hole without that contrast.
   - **Fix: rule C.**
2. **`.in?` pairs its container up (08, 14d/e).**
   - **`line .in? "#."`:** both lone strings act as characters, so `line[i] in? "#."[i]` pairwise. It is loud (a length error), but the 80% meaning is "each char is one of these".
   - **`line .in? ['#' '.']`:** an array is present, so `line` is one element. That gives `[line in? '#', line in? '.']`, substring tests that are **silently wrong**. The same happens under A.
   - **Fix:** the right side of `.in?` is always one container and is never broadcast (NumPy `isin`; Julia needs `Ref`). Then both spellings mean "each char is in the set".
3. **The result type depends on `T` in generic code (11).** `matching<T>(a:T b:T) => a .=? b` gives `bool` for `int` or `char`, and `array<bool>` for `string`. The caller's `if matching(x y)` fails for strings only. This is loud at the caller and inherent to B.
   - **Rejected fix:** making text one value inside generic instances. It would break the decided substitution invariance, since inlining would change the meaning.
   - **Documented only:** "dotted operators on a `T` that may be text give per-character results". `array<T>`-parameter helpers (the common case) are unaffected.
4. **`char` versus `string` decides the rank.**
   - **Typing:** `s[0]` and `'#'` are chars (scalar), while `s[0..1)`, `s.trim` and `cfg.get("k") ?? "#"` are strings (per character). So `t .=? '#'` with a one-grapheme `t:string` gives `array<bool length=1>`, not `bool` (14h).
   - **Facts must not retype:** B is only sound if flow facts never retype a value. `if t.length =? 1` must leave `t` a `string`; only declaring it (`let k:char = t`) or `is? char` makes it a char. If the prover's facts could make `t` a `string<length=1>` (= `char`) after a guard, adding a guard would change a result's rank. **This must be confirmed** with whoever owns facts; if facts retype, B needs "char-ness by declared type only".
   - **How loud:** a rank mismatch usually fails at the use (`if`, a typed `let`), so it is loud, but the message must explain it.
5. **`f.(s)` function broadcasting (14f).** If `f.(lone string)` follows the operators, then:
   - `trim.(line)` maps over characters and returns `array<string>`.
   - `printl.(s)` prints one character per line.
   - `to_int.(line)` on `"123"` gives `[1 2 3]`, not 123. Handy for digit puzzles, a trap when `.split(",")` was forgotten.

   Mostly loud, but `printl` and string-accepting sinks take anything. **Fix:** `f.(lone text)` is a compile error with fix-its `f(s)` or `f.(s.chars)`. It is reversible: allowing it later is additive.
6. **Strings inside other values (14g, opt).**
   - **Records, dicts, sets and tuples** aren't array operands. B must say a string inside them is never split, and that "array operand" means `array` only; `d.values` is an array, so its strings are elements.
   - **`string | none` operands:** `d.get(k) .=? '#'` must be decided. One value? Per character after `??`? Then narrowing flips the meaning. **Fix:** a dotted operator with no array operand and a union holding text is an error: "narrow first".
   - **`stack(lines)` of strings:** if `stack` keeps strings whole, `stack(lines) .=? '#'` is a silently all-false `array<string>` compare. **Fix:** `stack` rejects string rows with fix-it `line.chars`. Accepting them as characters (`grid = stack(lines)`, David's "load text, get `array<char>`") is a later, additive choice.
7. **Slips on two scalars give length errors (03, 07, 10).** `name .=? "bob"`, `level .=? "ERROR"`, `password .=? letter` (a string) are all loud under B, but the message is about unequal lengths. **Fix (wording only):** when B's character-by-character compare can't prove equal lengths, lead the message with "`=?` compares the two strings as one value", then "`char(t) or_throw` compares each character with one character".
8. **Spelling hazards are mixed.** `"Mr. " .+ names` prefixes each name, but `"Mr. " .+ name` is a character-wise length error: loud. `s .<? "m"` is per character and fine.

**Where B is better than A:** David's first try works (02). Per-character work needs no `.chars` (04, 08, 09). And in 07 the slip is *loud* under B (unequal lengths) but silent under A's `.chars` form. B's no-array mode turns "compare with a whole string" into a length obligation, and that is a safety gain.

## Per-program notes

- **01 strict.** `loop j in 0.. and c in line` binds `c:char`, compared with `'#'`. Python's `enumerate` version is the same length and checks no shape. Swift `for (j, c) in line.enumerated()`. The mask is one line, `grid .=? '#'`. p1/p2 take `array<bool>`, so David's `grid[mask] = 1` isn't needed; if `0|1` is required, mask assignment is the missing piece (not Q2). A B-only shortcut, `if not all(line .in? "#.")` (with the container rule), checks a row but loses the column.
- **01b typed.** `Row(line)` gives D58's "found 'x' at position 4", prefixed with `row {i}:`. The element type `Tile` makes a later `match` total.
- **02 trusting.** `stack(loop line in lines line .=? '#')`. Python `[[c == '#' for c in l] for l in lines]`, NumPy `np.array([list(l) for l in lines]) == '#'`, Swift `lines.map { $0.map { $0 == "#" } }`. Dewy is shorter than all of them and gives a shaped type.
- **03 names.** `names .=? "bob"` gives `[false true false true]` under every rule. Swift `names.map { $0 == "bob" }`.
- **04 Hamming.** `count(a .not=? b)` after a length guard. Python `sum(x != y for x, y in zip(a, b))` and Rust `a.chars().zip(b.chars()).filter(|(x, y)| x != y).count()` both silently truncate on unequal lengths. Dewy is shorter and safer.
- **05 Unicode.** Graphemes make the 80% path right: `.length`, `name[0..10)`, `loop c in s`, and a flag or ZWJ family is one char. Python, Go, Rust and TypeScript get these wrong by default; Swift doesn't.
  - **Byte length:** `(c as array<uint8>).length` is the only byte spelling, and it is clumsy (Swift `s.utf8.count`, Go `len(s)`).
  - **Equality:** is `'é' =? 'e'+U+0301`? This is undecided (issue 4 below). `c.is_flag` and the `\u{301}` escape are assumptions.
- **06 map.** `positions(grid .=? '$')` needs a hand-written helper (Julia `findall`, NumPy `argwhere`; not Q2). `grid .=? cfg_tile` with a `string` tile is silently empty when the tile isn't one grapheme; rule C demands `char(tile) or_throw`, which is the right validation. Naming `w` from row 0 before the checked grid is a Q3 matter.
- **07 passwords.** `count(p.password .=? p.letter)` (B) and `(pw[lo-1] =? letter) not=? (pw[hi-1] =? letter)`. The `letter:char` record field already rejects `"a:"`; an untyped local doesn't. Under B the plain form errors on lengths; under A (or B with `.chars`) it is silent until rule C.
- **08 DNA.** `count(dna .in? "GC")` needs the `.in?` container rule under B. `complement`'s `:>Dna` needs `join` over `Base` chars to keep `chars=Base`, a natural extension of D58's "trims and slices keep `chars=`".
- **09 Wordle.** `string<length=5>` proves both lengths, so `guess .=? answer` needs no guard. This is the best case for B. Swift `zip(guess, answer).map { $0 == $1 }`.
- **10 logs.** `levels .=? "ERROR"` and `services .=? s` are the Julia/NumPy column-mask idiom. The single-value slip needs the `=?` fix-it under both rules.
- **11 generic.** `where_eq<T>(column:array<T> value:T)` is identical for `string`, `char` and `int` under both rules. The scalar helper is B's inherent flip (failure case 3).
- **12 glyph rows.** `grid .=? bar.chars` broadcasts `[10]` over `[5 10]`. `all(grid[.. c] .=? '.')` finds blank columns. NumPy is equal; the other peers need nested loops.
- **13 XMAS.** `grid[r c] =? word[k]` and `join(loop k in [-1..1] grid[r+k c+k]) in? ["MAS" "SAM"]` read naturally. Grapheme indexing must be O(1) on ASCII (issue 5).
- **14 B edges.** As specified, B is silent at c, e and g, and h has a surprising rank. With the fixes, only h's rank remains, which is B's inherent "string, not char" rule.

## Design issues found (ranked)

1. **Silent all-false when chars meet a whole string (under both rules).** This is the worst hole; it needs rule C whatever is chosen.
2. **`.in?` broadcasts its container.** It is silent in one spelling and a confusing error in the other. It needs the container rule (both rules; it also changes `.in?` for numeric arrays, so David should hear it).
3. **B needs four more rules stated, or it has silent or surprising corners:**
   - facts never retype a string as a char;
   - unions holding text are an error without an array operand;
   - `f.(lone text)` is an error for now;
   - `stack` rejects string rows for now.
4. **Grapheme equality is undecided (05).** Swift uses canonical equivalence; Python, Rust and Go compare exactly.
   - **Recommended: exact.** It is fast, hashes consistently, and passes both tests: text is normally NFC, and adjusting means normalizing once. So it can be taken.
   - **Normalizing for input** needs a member, and only that member's name goes to David.
5. **Performance of `s[i]` and `.chars`.** Grapheme indexing on UTF-8 is O(i), and fat chars cost about 16 bytes per cell. Strings need an "all single-byte graphemes" flag for O(1) `s[i]`, and ASCII `array<char>` needs one byte per cell. These are internal choices; measure them on a 141×141 grid kernel.
6. **B's generic flip is inherent (11).** It is loud, and documented rather than fixed.
7. **The two-scalar slip's diagnostics** need `=?` first, under both rules.
8. **Minor.** `s.chars` and `s as array<char>` are the same value. Teach `.chars`; the view stays for the reference's conversions.

**Discoveries outside Q2 (not acted on):**

- **No count of true values.** `count(mask)` was used in 9 programs, and no Q1 reduction counts trues.
- **No dotted `and`/`or` between masks** (03, 10).
- **No mask→positions** (06).
- **Character-class members are unknown** (`is_digit`, `is_flag`).
- **`join` with no separator** is assumed to concatenate.
- **Checked grids need the width named from row 0** (06, 13; for Q3).

## Changes recommended

1. **Rule C (both rules; natural extension, no syntax).** A dotted `=?` or `not=?` between `char` elements and a `string` operand not proven to be one grapheme is a compile error. The fix-its are `t.chars` (character by character) or `char(t) or_throw` (one character). Literals like `'#'` are chars, so `grid .=? '#'` is unaffected.
   - **Fixes:** 04, 06, 12 and 14c.
   - **Adopt.**
2. **`.in?`'s right operand is one container, never broadcast.** This changes broadcast semantics for `.in?`, so it goes to David as a semantic note.
   - **Fixes:** 08 and 14d/e.
   - **Reversible** before release.
   - **Adopt.**
3. **For B: state the four rules in issue 3.** Each is reversible toward allowing more.
4. **Diagnostic wording.** The two-scalar slip leads with `=?`.
5. **D58 extension: `join` keeps `chars=T`.**
6. **State grapheme equality as exact**, and **build the ASCII fast paths** (issues 4 and 5).

**Recommendation: adopt B with changes 1–4 (B+).** Its meaning is what cold readers read 3/3, and David's own first attempt works. In no-array mode it is *safer* than A's `.chars` habit: a whole-string compare becomes a length obligation, which makes 07 loud. With rule C and the `.in?` rule, B+ has no silent case found in 15 programs. Its remaining cost is one inherent, loud flip (generic `T` over text) and the `char`-versus-`string` rank rule.

The honest caveat is reversibility. A → B is additive, while B → A breaks programs. If the facts-don't-retype rule can't be guaranteed, fall back to A+C, which scores the same (56 vs 57) and can grow into B later.
