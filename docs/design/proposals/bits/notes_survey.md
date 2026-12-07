# Survey notes: bits and bytes for systems code

## 1. Existing helpers and probes

### `lib/std/bytes.jo` (Sloppy-era, undocumented, never approved for Dewy)
Functions present in `lib/std/bytes.jo` and indexed in `compiler/prelude.jo`:
- `popcount(x: int | u64) -> int`
- `leading_zeros(x: int | u64) -> int`
- `trailing_zeros(x: int | u64) -> int`
- `rotate_left(x: int | u64, n: int) -> int | u64`
- `rotate_right(x: int | u64, n: int) -> int | u64`
- `byte_swap(x: int | u64, size: int = 8) -> int | u64`
- `get_le(b: u8[], at: int, size: int) -> int`
- `get_be(b: u8[], at: int, size: int) -> int`
- `get_le_signed(b: u8[], at: int, size: int) -> int`
- `get_be_signed(b: u8[], at: int, size: int) -> int`
- `put_le(b: mut u8[], at: int, size: int, v: int | u64)`
- `put_be(b: mut u8[], at: int, size: int, v: int | u64)`
- `append_le(b: mut u8[], v: int | u64, size: int)`
- `append_be(b: mut u8[], v: int | u64, size: int)`

### Empirical probe results (`./tools/dewy`)
1. `popcount`, `leading_zeros`, `trailing_zeros`, `rotate_left`, `rotate_right`, `byte_swap` compile without `$runtime_checks`, BUT are silently broken for every width other than 64 bits:
   - `leading_zeros(uint32(0xF0F0))` returns `48` (should be `16` for 32-bit); `leading_zeros(uint8(0x80))` returns `56` (should be `0`).
   - `trailing_zeros(uint32(0))` returns `64` (should be `32`).
   - `rotate_left(uint32(0x80000000) 1)` returns `0x100000000` (a `uint64`!) instead of `uint32(1)`. Same for `uint32<overflow='wrap'>`.
   - `byte_swap(uint32(0x12345678))` defaults `size=8` and returns `0x7856341200000000` instead of `0x78563412`.
   - `popcount(int64(-1))` returns `64` (interprets signed as 64-bit two's complement).
2. `get_le`, `get_be`, `get_le_signed`, `get_be_signed`, `put_le`, `put_be`, `append_le`, `append_be` ALL FAIL to compile in default no-traps Dewy: `error: calling get_le may panic at lib/std/bytes.jo:47:66`.
   - Even under `$runtime_checks`, `get_le(buf 0 8)` returns a negative signed `int` (`-8022091884544108936`) for `0x90ABCDEF12345678` because Sloppy's `int` was signed 64-bit!
   - Also takes runtime `size: int` (panic if not 1/2/4/8) instead of a typed width.
3. `bytes.read<uint64>(i)`, `bytes.read<uint32>(i)`, `bytes.read<uint16>(i)` ALREADY EXIST in Dewy (`docs/LANGUAGE.md:6346`, `compiler/expr_routes.dewy:62`, `compiler/facts.jo:829`, `compiler/lower.jo:368`, `lib/std/dewy.jo:126`):
   - Little-endian unaligned load on `array<uint8>` without `$unsafe`.
   - Statically proven `0 <=? i` and `i + width <=? bytes.length` (works in default no-traps Dewy!).
   - Currently ONLY supports `uint16`, `uint32`, `uint64` (no `int16`/`int32`/`int64`, no `float32`/`float64`, no big-endian, no write/push counterpart).
4. Numeric method convention in Dewy (`docs/LANGUAGE.md`, `decisions.md`):
   - Value methods exist on numbers: `x.abs`, `x.floor`, `x.ceil`, `x.round`, `x.gcd(y)`, `x.pow(n)`, `x.reciprocal`, `v.norm`. Zero-arg value-returning methods drop parentheses (`x.abs`, `x.trailing_zeros` in `proposals/compiler-facilities/round1.md:857`).
   - Free functions are used for multi-operand / symmetric / math-notation operations: `min(a b)`, `max(a b)`, `mod(a b kind=...)`, `abs(x)` (also works as free function).
   - Container operations are methods: `bytes.read<uint32>(i)`, `xs.push(...)`, `xs.count(true)`.
   - Type reinterpretation is `x transmute T` (decided 2026-10-22; no `.bitcast`/`.wrap` method spellings).

## 2. `xor` precedence
- `docs/LANGUAGE.md:1776` & `compiler/dewy_grammar.dewy:25-49`:
  - `~` (prefix, 150) > `^` (140) > `* / // %` (130) > unary `+ -` (125) > `+ -` (120) > `<< >>` (110) > `,` (105) > `..` (100) > `in` (95) > `type of` (91) > `&` (90) > `|` (85) > `??` (82) > comparisons `=? <? ...` (80) > `not` (75) > `and nand` (70) > `xor xnor` (65) > `or nor` (60) > `as transmute` (50) > `or_throw` (48)
- `decisions.md` Batch 10 (standing):
  - "`&`/`and`, `|`/`or` and `~`/`not` are each the same operator... each pair means exactly the same thing and differs only in precedence and in which one is idiomatic where. The idiom: `&`, `|`, `~` in type expressions (`E1 & E2`, `??<~Canceled>`); `and`, `or`, `not` in value expressions (`e1 and e2`). Bitwise work on integers may use the symbols for their tighter precedence (`~flags & 3`, LANGUAGE.md)."
- `xor` has NO symbolic counterpart at the `&`/`|` tier (between 90 and 85, i.e. precedence ~87).
- Habit warning `hw_check_power_xor` (`compiler/habit_warnings.dewy:232`) flags `^` with hex/binary literals, both `uint*`, or `^=` and suggests `xor`.
- D68 (open) proposes dotted `.and`, `.or`, `.xor`, `.&`, `.|`, `.~` at their scalar precedences.
- Old reference (`operators-and-precedence.md`) had `<<<`, `>>>`, `<<!`, `!>>` reserved in the precedence table alongside `<<`, `>>`; `resources/discussion_points.md:2984-2992` also mentioned `__lrotate__` (`>>>`), `__rrotate__` (`<<<`), `__xor__` (`xor`), and line 1222 used `xor` for overloading.
- Real pain in the compiler itself: `compiler/zip.dewy`, `compiler/arm64_encode.dewy`, `compiler/x64_emit.dewy`, `compiler/checked_eval.dewy` all need defensive parens around `xor` inside `&`, `|`, `<<`, `=?` (e.g., `((p xor r) & (q xor r)) <? 0`, `0x54000000 | (a_pend_cc xor 1)`, `(c xor int64(x)) & 255`).

## 3. Byte escapes (`\xHH`)
- `resources/discussion_points.md:3949` (David's explicit note!):
  - "strings should not have a `\x` escape at all. Strings conceptually should just be a sequence of unicode codepoints, thus allowing `\x` in strings is smuggling in data representations when the representation should be agnostic until encoded to something like utf-8, etc."
- `decisions.md:169`:
  - "Escapes: an unknown escape of a letter or digit (`\N`) is an error; any ASCII punctuation may be escaped to itself (`\}`, `\{`, `\'`, `\"`, `\\`)."
- `docs/LANGUAGE.md:6245-6250` & `6352-6359`:
  - Strings support `\uHHHH`, `\u{H..HHHHHH}`, `\n \r \t \a \b \v \f \0`, ASCII punctuation escapes.
  - Byte literals `b'a'` (`uint8`) and `b"abc"` (`array<uint8>`) currently run through the SAME `literal_string_text` / `literal_unescape` (`compiler/dewy_reader.dewy:2582`, `compiler/literals.dewy:181`).
  - Empirical probe: `b"\u{7f}"` -> `[127]` (1 byte), `b"\u{80}"` -> `[194 128]` (2 bytes, UTF-8!). So there is NO way to write a raw byte `0x80..0xFF` inside `b"..."` or `b'...'`!
  - `0x"..."` exists for pure-hex byte arrays (note: spaces inside `0x"..."` currently give `invalid based-string digit` even though old reference `literals.md` documented whitespace).
