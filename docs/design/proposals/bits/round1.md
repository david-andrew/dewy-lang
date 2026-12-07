# D71. Bits, endian buffers, `xor`, and byte escapes (round 1)

Design round addressing the three surface/library gaps found in the systems sweep (`~/dev/tmp/syssweep/report/README.md`, repros 04–06). Framed as **D71** (the next free item in `docs/design/open_decisions.md`).

---

## Summary

| Question | Kind | Recommendation | New / confirmed spellings | Strongest counterargument |
|---|---|---|---|---|
| **Q1. Bit helpers & endian byte buffers** | (a)/(b)/(c) | Keep the six bit names as width-exact fixed-width integer methods (`x.popcount`, `x.leading_zeros`, `x.trailing_zeros`, `x.rotate_left(n)`, `x.rotate_right(n)`, `x.byte_swap`) with static range facts; replace `bytes.read<T>(i)` and the old `lib/std/bytes.jo` panic helpers with `read_le<T>`, `read_be<T>`, `write_le`, `write_be`, `push_le`, `push_be` on `array<uint8>`. Remove the unapproved Sloppy-era free functions from the Dewy prelude. | `popcount`, `leading_zeros`, `trailing_zeros`, `rotate_left`, `rotate_right`, `byte_swap`; `read_le<T>`, `read_be<T>`, `write_le`, `write_be`, `push_le`, `push_be` (12 methods total; all 3/3 cold-read, conf 4–5). | Replaces David's 2026-10-23 `bytes.read<uint64>(i)` (bare `read` failed cold reading on endianness: readers guessed native-endian). Also `count_ones` tied `popcount` at 5/5/5 and is plain English beside `leading_zeros`/`trailing_zeros`; `append_le`/`append_be` tied `push_le`/`push_be` at 4/4/5. |
| **Q2. `xor` at the bitwise tier** | (b) | Keep `xor` at word precedence (65, below `=?`) with no new ASCII symbol, and make unparenthesized mixing of symbolic `|` with word `xor`/`xnor`/`and`/`nand` (`a xor b \| c`, `a \| b xor c`) a compile error with a fix-it. Keep `a & b xor c` allowed (`&` > `xor` matches C/Rust/Zig/Python and `and` > `xor`). | None (keeps `xor`; `a xor b` read 3/3 conf 5/5/5, while every ASCII symbol failed cold reading). | Writing `if (a xor b) =? 0` still needs one pair of parentheses where `a & b =? 0` and `a \| b =? 0` do not (1 site across 13 `xor` expressions in 10 systems programs). |
| **Q3. Byte escape `\xHH`** | (b) | Allow `\xHH` (exact two hex digits, `0x00`–`0xFF`, emitting one raw byte) in byte literals `b"..."` and `b'...'` only. Keep `\x` an error in text `string` literals, pointing to `\u{...}` for Unicode text and `b"..."` for raw bytes. | `\xHH` inside `b"..."` and `b'...'`. | Rust allows ASCII-only `\x00`–`\x7F` in text strings (for ANSI escapes like `"\x1b[31m"`), so refusing `\x` in `string` forces `"\u{1b}[31m"` in text; however, David explicitly rejected `\x` in `string` (`resources/discussion_points.md:3949`). |

Every new or confirmed name was tested cold with three fresh readers (shuffled orders, no repo context; `coldread/r54/`, `r55/`, `r56/`). All 10 dogfood programs (`~/dev/tmp/aoc/bits/dogfood/`) were verified runnable without `$runtime_checks` (`~/dev/tmp/aoc/bits/dogfood_run/`).

---

## Draft `open_decisions.md` entry (D71)

### D71. Bits, endian buffers, `xor`, and byte escapes

```dewy
const PNG_MAGIC:array<uint8 length=8> = b"\x89PNG\r\n\x1a\n"
let width = buf.read_be<uint32>(16)              # proven in bounds, explicit byte order
out.push_le(uint32(36 + data_size))              # appends 4 bytes, no runtime size arg
out.write_le(4 uint32(out.length - 8))           # overwrites in place, proven in bounds
let s0 = w.rotate_right(7) xor w.rotate_right(18) xor (w >> 3)
loop mask not=? uint64(0) {
    total += weights[mask.trailing_zeros]        # proven 0 <=? sq <? 64
    mask &= mask - uint64(1)
}
```

A sweep of 10 low-level systems programs had to hand-roll SWAR popcount, trailing-zero loops, 32-bit rotates, byte swaps, endian readers/writers, and work around missing `\xHH` escapes. Old Sloppy-era helpers in `lib/std/bytes.jo` (`popcount`, `rotate_left`, `byte_swap`, `get_le`, `put_le`, `append_le`) are still in the prelude undocumented: the bit helpers silently widen 8/16/32-bit values to 64 bits (so `uint32(0x80000000).rotate_left(1)` returns `0x100000000`, `uint32(0).trailing_zeros` returns `64`, and `uint32(0x12345678).byte_swap` returns `0x7856341200000000`), and the byte helpers panic on bounds/size so they fail to compile in default no-traps Dewy.

#### Q1 (a/b/c). Width-exact bit methods and typed endian buffer methods

Turn this on, and every fixed-width integer (`uint8`–`uint64`, `int8`–`int64`, and their `<overflow='wrap'|'saturate'>` variants) has six width-exact methods: `x.popcount`, `x.leading_zeros`, `x.trailing_zeros` (each returning `int64` with static fact `0..W`, or `0..W-1` when `x not=? 0`), and `x.rotate_left(n)`, `x.rotate_right(n)`, `x.byte_swap` (each returning `x`'s exact type and overflow policy; `n >=? 0`, wrapping modulo `W`). Calling them on unsized `int` is a compile error asking for a fixed width. On `array<uint8>`, `buf.read_le<T>(i)` / `buf.read_be<T>(i)` load, `buf.write_le(i v)` / `buf.write_be(i v)` overwrite in place (both proving `0 <=? i` and `i + sizeof(T) <=? buf.length`), and `buf.push_le(v)` / `buf.push_be(v)` append, for `uint8`/`int8`/`uint16`/`int16`/`uint32`/`int32`/`uint64`/`int64`/`float32`/`float64` (and `<overflow=...>` integers), with optional `<T>` on `write_*`/`push_*` for literals (`out.push_le<uint32>(16)`). This replaces bare `buf.read<T>(i)` (2026-10-23) and removes the old `lib/std/bytes.jo` free functions (`get_le`, `put_le`, `append_le`, etc.) from Dewy with a hint.

- **Rec:** yes. **Unblocks:** zero-boilerplate binary parsers/builders, crypto/hash mixing, bitboards, bitsets, and hardware `popcnt`/`tzcnt`/`lzcnt`/`rol`/`ror`/`bswap` lowering without `$runtime_checks`. **Reversible:** yes, before release (changing names is mechanical).
- **Tested cold** (three readers, `r54` and `r55`): all six bit names read 3/3 (conf 4–5); `read_le`/`read_be` (5/4/5), `write_le`/`write_be` (4/4/5), and `push_le`/`push_be` (4/4/5) all read 3/3 unambiguously. Bare `buf.read<uint32>(i)` (4/3/2) and `buf.push_bytes(v)` (2/3/2) failed cold reading: readers took them for native-endian rather than little-endian. `count_ones` tied `popcount` (5/5/5) if you prefer plain English beside `leading_zeros`/`trailing_zeros`; `append_le`/`append_be` tied `push_le`/`push_be` (4/4/5).
- **You give up:** bare `buf.read<uint64>(i)` without `_le`, and calling `popcount`/`leading_zeros` on unsized `int`.

#### Q2 (b). Keep `xor` at word precedence and reject unparenthesized `|` mixed with `xor` or `and`

Turn this on, and `xor` stays at word precedence (65, below `=?`), with no new ASCII operator symbol; writing `a xor b | c`, `a | b xor c`, `a and b | c`, or `a | b and c` without parentheses becomes a compile error with a fix-it (`|` binds tighter than `xor` and `and`, silently inverting standard precedence `and > xor > or`). `a & b xor c` stays allowed because `&` > `xor` matches both C/Rust/Zig/Python and Dewy's own `and` > `xor`; `a xor b =? 0` already errors with the fix-it `(a xor b) =? 0`.

- **Rec:** yes. **Unblocks:** eliminates the silent misparse of `a xor b | c` (`1 xor 1 | 1` evaluates to `0` today instead of `1`) without inventing an unreadable symbol or breaking boolean `a =? 0 xor b =? 0`. **Reversible:** yes — a symbol can still be added later without breaking code.
- **Tested cold** (three readers, `r56`): `a xor b` read 3/3 (conf 5/5/5); every ASCII symbol failed (`^^` 2/2/4 with tetration confusion, `^|` 2/1/3, `><` 2/1/2, `|&` 1/2/2, `~|` read as NOR, `<>` and `~=` read as not-equal/approx).
- **You give up:** writing `a xor b =? 0` without parentheses around `a xor b`.

#### Q3 (b). `\xHH` hex byte escape in byte literals only

Turn this on, and `b"..."` and `b'...'` accept `\xHH` (exact two hex digits, `0x00`–`0xFF`) to emit one raw byte, so mixed ASCII/binary headers write `b"\x89PNG\r\n\x1a\n"`, `b"\x7fELF"`, and `b'\xff'`. In text `string` literals (`"..."`, `'...'`), `\x` stays a compile error with a targeted message pointing to `\u{...}` for Unicode text or `b"..."` for raw bytes, matching your note that strings are Unicode codepoints, not raw bytes.

- **Rec:** yes. **Unblocks:** arbitrary raw bytes `0x80`–`0xFF` and control bytes inside `b"..."` and `b'...'` (today `b"\u{80}"` emits two UTF-8 bytes `[194 128]`, so raw `0x80`–`0xFF` cannot be written in a byte literal at all). **Reversible:** yes (relaxing text strings to allow ASCII `\x00`–`\x7F` later is additive).
- **You give up:** writing `"\x1b[31m"` in a text `string` (write `"\u{1b}[31m"` in text, or `b"\x1b[31m"` in bytes).

---

## Q1. Bit helpers and endian byte buffers

### What exists today (codebase & probes)

1. **`lib/std/bytes.jo` (Sloppy-era, undocumented, never approved for Dewy):**
   - `popcount`, `leading_zeros`, `trailing_zeros`, `rotate_left`, `rotate_right`, `byte_swap` take only `(x: int | u64)` and are callable as methods via UFCS (`tests/test_bit_ops_uint64.py` tests `uint64` and `int64` only).
   - Empirical probes (`~/dev/tmp/aoc/bits/probe2_types.dewy`, `probe3b_edges.dewy`) show silent wrong results on every width other than 64 bits:
     - `uint32(0xF0F0).leading_zeros` -> **`48`** (should be `16`); `uint8(0x80).leading_zeros` -> **`56`** (should be `0`).
     - `uint32(0).trailing_zeros` -> **`64`** (should be `32`).
     - `uint32(0x80000000).rotate_left(1)` -> **`0x100000000`** (`uint64`! Should be `uint32(1)`). Same for `uint32<overflow='wrap'>`.
     - `uint32(0x12345678).byte_swap` -> **`0x7856341200000000`** (defaults `size=8`! Should be `0x78563412`).
     - `63 - bb.leading_zeros` fails to compile in default Dewy (`cannot prove 63 - bb.leading_zeros fits in int64`) because the prover has no range fact for `leading_zeros` (`probe` on `05_bitboard.dewy`).
   - `get_le`, `get_be`, `get_le_signed`, `get_be_signed`, `put_le`, `put_be`, `append_le`, `append_be` all panic in `__bytes_check`/`__bytes_room` (`lib/std/bytes.jo:46-54`):
     - Every call fails to compile in default no-traps Dewy (`error: calling get_le may panic`, `probe3a_getle.dewy`).
     - Under `$runtime_checks`, `get_le(buf 0 8)` returns a **negative signed `int`** (`-8022091884544108936`) when bit 63 is set, because Sloppy's `int` was signed 64-bit (`probe3b_edges.dewy`).
     - `put_le` silently resizes the buffer on out-of-bounds offsets, contradicting Dewy's no-traps bounds model.
2. **`bytes.read<uint64>(i)` (approved 2026-10-23, `docs/design/decisions.md:193`, `docs/LANGUAGE.md:6346`):**
   - Already implemented in `compiler/expr_routes.dewy:66`, `compiler/facts.jo:829`, `compiler/lower.jo:368`, `lib/std/dewy.jo:126`.
   - Statically proves `0 <=? i` and `i + width <=? bytes.length` in default no-traps Dewy and lowers to an unaligned load.
   - Missing: big-endian, signed integers (`int16`/`int32`/`int64`/`int8`), floats (`float32`/`float64`), `<overflow=...>` integer types, in-place writes, and appends.
3. **Dewy method convention (`docs/LANGUAGE.md`, `decisions.md`):**
   - Value operations on numbers are methods (`x.abs`, `x.floor`, `x.ceil`, `x.round`, `x.gcd(y)`, `x.pow(n)`, `v.norm`), dropping parentheses when zero-arg (`hits.trailing_zeros` in `docs/design/proposals/compiler-facilities/round1.md:857`). Free functions are reserved for multi-operand / symmetric math (`min(a b)`, `max(a b)`, `mod(a b kind=...)`).
   - Reinterpretation stays infix `x transmute T` (`docs/design/precision_inference.md:127`).

### Specification

**Fixed-width integer bit methods** (available on `uint8`, `uint16`, `uint32`, `uint64`, `int8`, `int16`, `int32`, `int64`, and their `<overflow='wrap'>` / `<overflow='saturate'>` variants, width `W ∈ {8, 16, 32, 64}`):

```dewy
let x:uint32 = 0x80000001
x.popcount          # int64: 2,  fact 0 <=? r <=? 32
x.leading_zeros     # int64: 0,  fact 0 <=? r <=? 32 (and <? 32 when x not=? 0)
x.trailing_zeros    # int64: 0,  fact 0 <=? r <=? 32 (and <? 32 when x not=? 0)
x.rotate_left(1)    # uint32: 0x00000003 (preserves exact type & overflow policy)
x.rotate_right(1)   # uint32: 0xC0000000 (preserves exact type & overflow policy)
x.byte_swap         # uint32: 0x01000080 (preserves exact type & overflow policy; identity on 8-bit)
```

- **Exact bit width**: every operation uses `x`'s type width `W` (signed types use their `W`-bit two's-complement bit pattern, matching Rust, Zig, and `tests/test_bit_ops_uint64.py`).
- **Return type & facts**:
  - `popcount`, `leading_zeros`, `trailing_zeros` return `int64` (matching `.length` and `.count(true)`, eliminating Rust's ubiquitous `as usize` casts) with static interval facts `[0, W]`, tightened to `[0, W - 1]` for `leading_zeros` and `trailing_zeros` when the prover knows `x not=? 0`. Thus `board[mask.trailing_zeros]` inside `loop mask not=? 0`, `63 - bb.leading_zeros`, and `uint8(x.popcount)` all prove automatically.
  - `rotate_left(n)`, `rotate_right(n)`, `byte_swap` return `x`'s exact type (including `<overflow='wrap'>` / `<overflow='saturate'>`).
  - `rotate_left(n)` and `rotate_right(n)` require `n >=? 0` (proven or unsigned, matching Dewy's shift rule; negative literals are compile errors) and reduce `n` modulo `W`, so they never trap.
  - Calling any of the six on unsized `int` is a compile error with a fix-it (`convert to a fixed width first, e.g. uint64(x).leading_zeros`).

**Endian byte-buffer methods on `array<uint8>`** (for `T ∈ {uint8, int8, uint16, int16, uint32, int32, uint64, int64, float32, float64}`, plus integer `<overflow='wrap'|'saturate'>`):

```dewy
let w = buf.read_le<uint32>(i)        # loads 4 LE bytes at i; proves 0 <=? i and i + 4 <=? buf.length
let s = buf.read_be<int16>(i)         # loads 2 BE bytes as signed int16
let f = buf.read_be<float32>(i)       # loads 4 BE bytes as IEEE-754 float32
buf.write_le(i w)                     # overwrites 4 LE bytes at i; proves 0 <=? i and i + 4 <=? buf.length
buf.write_be(i cksum)                 # overwrites 2 BE bytes at i (width from cksum:uint16)
buf.write_le<uint32>(4 out.length - 8) # optional <T> when value is an unsized int/float expression
out.push_le(channels)                 # appends 2 LE bytes (width from channels:uint16); 1 capacity check
out.push_be<uint16>(0x1234)           # optional <T> for literals
```

- Unsized integer/float literals passed to `write_le`/`write_be`/`push_le`/`push_be` without `<T>` (e.g. `out.push_le(16)`) are a compile error asking for a width (`out.push_le<uint32>(16)` or `out.push_le(uint32(16))`), never silently guessing 8 bytes.
- Old Sloppy-era free functions (`get_le`, `get_be`, `get_le_signed`, `get_be_signed`, `put_le`, `put_be`, `append_le`, `append_be`) are removed from the Dewy prelude with a diagnostic pointing to `read_le<T>`/`read_be<T>`, `write_le`/`write_be`, `push_le`/`push_be`.

### Cold read results (`r54`, `r55`)

**`r54` (bit methods on `x: uint32`, 3 fresh readers):**

| Candidate | Reader A | Reader B | Reader C | Verdict |
|---|---|---|---|---|
| `x.popcount` | 1-bits (5) | 1-bits (5) | 1-bits (5) | **Pass (5/5/5)** — existing |
| `x.count_ones` | 1-bits (5) | 1-bits (5) | 1-bits (5) | **Pass (5/5/5)** — plain-English alt |
| `x.bit_count` | 1-bits, width ambiguity (3) | 1-bits (4) | 1-bits (4) | Dropped (3/4/4) |
| `x.leading_zeros` | MSB 0s, 0→32 (5) | MSB 0s, 0→32 (5) | MSB 0s, 0→32 (5) | **Pass (5/5/5)** — existing |
| `x.trailing_zeros` | LSB 0s, 0→32 (5) | LSB 0s, 0→32 (5) | LSB 0s, 0→32 (5) | **Pass (5/5/5)** — existing |
| `x.rotate_left(n)` | 32-bit rotl (5) | 32-bit rotl (4) | 32-bit rotl (5) | **Pass (5/4/5)** — existing |
| `x.rotate_right(n)` | 32-bit rotr (5) | 32-bit rotr (4) | 32-bit rotr (5) | **Pass (5/4/5)** — existing |
| `x.byte_swap` | 4B reverse (5) | 4B reverse (4) | 4B reverse (5) | **Pass (5/4/5)** — existing |
| `x.swap_bytes` | 4B reverse (4) | 4B reverse (5) | 4B reverse (4) | Pass (4/5/4) |
| `x.reverse_bytes` | 4B reverse (5) | could mean reverse bits (3) | 4B reverse (5) | Dropped (5/3/5) |

Every reader spontaneously gave 32-bit answers (`0.leading_zeros = 32`, `0x80000001.rotate_left(1) = 0x00000003`, `0x12345678.byte_swap = 0x78563412`).

**`r55` (endian byte-buffer methods on `buf: array<uint8>`, `v: uint32`, 3 fresh readers):**

| Candidate | Reader A | Reader B | Reader C | Verdict |
|---|---|---|---|---|
| `buf.read_le<uint32>(i)` | 4B LE → uint32 (5) | 4B LE → uint32 (4) | 4B LE → uint32 (5) | **Pass (5/4/5)** |
| `buf.read_be<uint32>(i)` | 4B BE → uint32 (5) | 4B BE → uint32 (4) | 4B BE → uint32 (5) | **Pass (5/4/5)** |
| `buf.read<uint32>(i)` | native/probably LE (4) | default order (3) | native-endian (2) | **Failed** — endianness misread as native |
| `buf.read<uint32>(i byte_order='big')` | 4B BE → uint32 (5) | 4B BE → uint32 (4) | 4B BE → uint32 (5) | Pass (5/4/5), verbose when repeated |
| `buf.read<uint32>(i endian='big')` | 4B BE → uint32 (5) | 4B BE → uint32 (3) | 4B BE → uint32 (5) | Pass (5/3/5) |
| `buf.write_le(i v)` / `write_be(i v)` | overwrites 4B LE/BE (4) | overwrites 4B LE/BE (4) | overwrites 4B LE/BE (5) | **Pass (4/4/5)** |
| `buf.push_le(v)` / `push_be(v)` | appends 4B LE/BE (4) | appends 4B LE/BE (4) | appends 4B LE/BE (5) | **Pass (4/4/5)** — matches `array.push` |
| `buf.append_le(v)` / `append_be(v)` | appends 4B LE/BE (4) | appends 4B LE/BE (4) | appends 4B LE/BE (5) | Pass (4/4/5) — alt |
| `buf.push_bytes(v)` | native/LE (2) | no conversion (3) | native-endian (2) | **Failed (2/3/2)** |
| `buf.get_le(i 4)` / `put_le(i 4 v)` | return type unclear (4) | return type unclear / overwrites (3) | u32 / overwrites (4–5) | **Dropped** — misreads old resize/signed-`int` behavior and runtime `size` panics |

### Alternatives weighed

- **Keep `buf.read<T>(i)` (LE default) + `byte_order='big'`:** preserves David's 2026-10-23 spelling, but bare `read<uint32>(i)` read as native-endian cold (4/3/2), big-endian network parsers become noisy (`buf.read<uint16>(0 byte_order='big')` six times in a row), and there is no clean bare-append twin (`push_bytes` failed 2/3/2).
- **Per-width method names (`read_u32_le`, `write_i16_be`, …):** requires 48 method names across 8–10 types × 3 verbs × 2 endiannesses vs 6 generic methods.
- **Rust-style `v.to_le_bytes` / `uint32.from_le_bytes(buf[i..i+4))`:** repeats offset `i` twice, constructs temporary 4-byte arrays, and was never needed in any of the 10 dogfood programs once `read_le/be`, `write_le/be`, and `push_le/be` exist.

---

## Q2. `xor` at the bitwise tier

### Prior art & evidence from the codebase

- **Precedence table** (`docs/LANGUAGE.md:1792-1800`, `compiler/dewy_grammar.dewy:35-41`, old reference `operators-and-precedence.md`):
  - Symbolic logic (above `=?` at 80): `~` (150), `&` (90), `|` (85).
  - Word logic (below `=?` at 80): `not` (75), `and`/`nand` (70), `xor`/`xnor` (65), `or`/`nor` (60).
- **Standing rule** (`docs/design/decisions.md` batch 10): "`&`/`and`, `|`/`or` and `~`/`not` are each the same operator … differs only in precedence and in which one is idiomatic where."
- **Already diagnosed (`probe7a_xor_eq.dewy`, `compiler/binary_operator_checks.dewy:364`):** `a xor b =? 0` ALREADY fails to compile with a clear fix-it:
  > `` `xor` joins two truth values or two integers, not uint32 and bool, and a test binds tighter than it: to test a mask, group it first, `(a xor b) =? 0`; to test an integer, compare it, as `x not=? 0` ``
- **Hidden silent bug discovered (`probe7b_xor_pipe.dewy`):**
  ```dewy
  let a:uint32 = 1; let b:uint32 = 1; let c:uint32 = 1
  let r1 = a xor b | c   # TODAY: silently parses as a xor (b | c) = 0, NOT (a xor b) | c = 1!
  ```
  Zero warnings, zero errors! Because `|` (85) binds tighter than `xor` (65), mixing `|` with `xor` (or `and` at 70) silently inverts the universal `and > xor > or` / `& > ^ > |` precedence. Meanwhile, `a & b xor c` (`&` at 90 > `xor` at 65) matches C/Rust/Zig/Python and Dewy's own `and > xor`.
- **Empirical count across 10 dogfood programs:** out of 13 `xor` expressions (CRC32, bytecode VM, SHA-256 `ch`/`maj`/`sigma`, SwissTable SWAR/hash, CPU ALU overflow), **12 of 13 needed zero extra parentheses over C/Rust/Zig** (`e & f xor ~e & g`, `a & b xor a & c xor b & c`, `c >> 1 xor 0xEDB88320`, `(crc xor b) & 0xFF`, `((a xor res) & (b xor res))`). Only 1 expression (`(got xor want) =? W32(0)`) needed an extra pair.
- **Repository check (`git grep`):** 0 files in `compiler/`, `lib/`, `tests/`, `examples/`, `bench/` write unparenthesized `a xor b | c` or `a | b xor c`; every existing site already parenthesizes it.

### Options weighed

1. **Move `xor` above `=?` (prec 87, between `&` and `|`):** **Rejected — causes silent corruption.**
   - `a =? 0 xor b =? 0` would parse as the chained comparison `a =? (0 xor b) =? 0`: for `a = 0, b = 0`, `(a =? 0) xor (b =? 0)` is `false`, while `a =? (0 xor b) =? 0` compiles without error and returns **`true`**!
   - `a and b xor c` would parse as `a and (b xor c)` (inverting boolean algebra `and > xor`).
   - Breaks Batch 10's law that all word logic operators bind below comparisons, and breaks D68's dotted `.xor` vs `.and`.
2. **Add an ASCII symbol at prec 87 (between `&` and `|`):** **Rejected — every ASCII symbol failed cold reading (`r56`).**

| Candidate | Reader A | Reader B | Reader C | Verdict |
|---|---|---|---|---|
| `a xor b` | XOR (5) | XOR (5) | XOR (5) | **Pass (5/5/5)** |
| `a ^^ b` | XOR / tetration (2) | logical XOR / power^power (2) | XOR (4) | **Failed (2/2/4)** — tetration confusion |
| `a ^| b` | XOR (2) | XOR combined with OR (1) | XOR (3) | **Failed (2/1/3)** |
| `a >< b` | XOR (2) | swaps/contrasts (1) | unequal (2) | **Failed (1/3, 2/1/2)** |
| `a \|& b` | unclear/XOR (1) | `(a\|b)&b` (2) | XOR (2) | **Failed (1/2/2)** |
| `a ~\| b` | NOR (3) | NOR (3) | NOR (4) | **Failed (0/3, NOR)** |
| `a <> b` | not equal (2) | not equal (4) | unequal (5) | **Failed (0/3, not equal)** |
| `a ~= b` | not equal / approx (2) | approx / not equal (2) | approx equal (3) | **Failed (0/3)** |
| `a &~ b` | AND-NOT (4) | AND-NOT (4) | AND-NOT (5) | Control: AND-NOT (3/3) |

   (Non-ASCII `⊕` violates Dewy's ASCII-operators rule, `docs/LANGUAGE.md:6285`.)
3. **Keep `xor` at prec 65 + reject unparenthesized `|` mixed with `xor`/`xnor`/`and`/`nand` (Recommended):**
   - Zero new syntax; keeps `xor` (5/5/5 cold read) and D68's `.xor` cleanly aligned.
   - `a xor b | c` and `a | b xor c` become a compile error:
     > `` `|` binds tighter than `xor`, so `a xor b | c` reads as `a xor (b | c)`: add parentheses (`(a xor b) | c` or `a xor (b | c)`), or write `a xor b or c` ``
   - Same for `|` mixed with `and`/`nand`/`xnor`.
   - `a & b xor c` and `a & b or c` stay valid without parentheses (`&` > `xor` > `or` agrees everywhere).

---

## Q3. Byte escape `\xHH`

### Prior art & evidence from the codebase

- **David's explicit note (`resources/discussion_points.md:3949`):**
  > "strings should not have a `\x` escape at all. Strings conceptually should just be a sequence of unicode codepoints, thus allowing `\x` in strings is smuggling in data representations when the representation should be agnostic until encoded to something like utf-8, etc."
- **Current behavior (`compiler/literals.dewy:181`, `compiler/dewy_reader.dewy:2582`, `probe4_bytes_lit.dewy`):**
  - `b"..."` (`array<uint8>`) and `b'...'` (`uint8`) run through the same `literal_unescape` as `string`.
  - `b"\u{7f}"` produces `[127]` (1 byte), while `b"\u{80}"` produces **`[194 128]`** (2-byte UTF-8), and `b'\u{80}'` errors (`b'...' is one byte, and this holds 2`).
  - There is currently **no way** to put a raw byte `0x80`–`0xFF` inside `b"..."` or `b'...'`.
  - Pure-hex `0x"89504e470d0a1a0a"` already exists for all-hex byte arrays, but cannot mix readable ASCII tags (`PNG`, `ELF`, `RIFF`) with raw bytes.

### Specification

```dewy
const PNG_MAGIC = b"\x89PNG\r\n\x1a\n"    # [0x89 0x50 0x4E 0x47 0x0D 0x0A 0x1A 0x0A]
const ELF_MAGIC = b"\x7fELF"              # [0x7F 0x45 0x4C 0x46]
const DEL:uint8 = b'\x7f'                 # uint8(127)
const HI:uint8  = b'\xff'                 # uint8(255)
```

- **In `b"..."` and `b'...'`:** `\xHH` requires exact two hexadecimal digits (case-insensitive) and appends the single raw byte `0x00`–`0xFF`. Bad digit count or non-hex digits error: `` `\x` escape needs two hex digits ``. UTF-8 text and `\u{...}` inside `b"..."` keep working as today; if `b'\u{80}'` produces >1 byte, the existing single-byte error adds a hint (`for raw byte 0x80, write b'\x80'`).
- **In `string` (`"..."`, `'...'`):** `\x` remains a compile error (honoring `resources/discussion_points.md:3949`), with a targeted error:
  - `` `\x` is only for byte literals (`b"..."` / `b'...'`): for a Unicode character in text, write `\u{7f}`; for raw bytes, write `b"..."` ``

---

## Dogfood (10 realistic systems programs)

Target programs live in `~/dev/tmp/aoc/bits/dogfood/01_base64.dewy` through `10_cpu_flags.dewy`. Runnable counterparts (minimal shims only for the unimplemented proposed features, zero `$runtime_checks`) live in `~/dev/tmp/aoc/bits/dogfood_run/` and all 10 compile and pass their exact test vectors via `./tools/dewy`.

Graded 1–5 against **C, Rust, Zig, Go, and Python**:

| # | Program | Features exercised | Verified output (`./tools/dewy`) | Obvious | Discoverable | Concise | Safe by default | Complete |
|---|---|---|---|---:|---:|---:|---:|---:|
| 01 | `01_base64.dewy` | `b"\x00\x10..."`, `b'\x7f'`, `b'='`, masks/shifts | `ABCDEFGHIJKLMNOP 17` | 5 | 5 | 5 | 5 | 5 |
| 02 | `02_crc32.dewy` | `push_le`, `read_le<W32>`, `xor`, `b"\xde\xad"`, `b'\xde'` | `cbf43926 19` | 5 | 5 | 4* | 5 | 5 |
| 03 | `03_bytecode_vm.dewy` | `read_le<W32>` (signed `int32`), `read_le<uint16>`, `push_le(int32)`, 32-bit `rotate_left`, `popcount`, `b"\x01\x0f..."` | `3 12` | 5 | 5 | 5 | 5 | 5 |
| 04 | `04_png_wav_header.dewy` | `b"\x89PNG\r\n\x1a\n"`, `read_be<uint32>`, `read_le<uint16/uint32/int16>`, `push_be`, `push_le`, `write_le` in-place patch | `1920x1080 wav=2/44100/8 s0=-1000` | 5 | 5 | 5 | 5 | 5 |
| 05 | `05_bitboard.dewy` | `popcount`, `trailing_zeros` (`[0..63]` fact proves `weights[sq]`), `leading_zeros`, `byte_swap` vertical flip | `mob=8 top=44 score=224 flip_mob=8 flip_top=52` | 5 | 5 | 5 | 5 | 5 |
| 06 | `06_varint_leb128.dewy` | `leading_zeros` size predictor, `b"\xe5\x8e\x26"`, `b"\xc0\xbb\x78"`, ULEB128/SLEB128 | `624485 3 10 3` | 5 | 5 | 5 | 5 | 5 |
| 07 | `07_sha256_mix.dewy` | 32-bit `rotate_right` preserving `W32`, `read_be<W32>`, `push_be`, `e & f xor ~e & g`, `b'\x80'` | `ba7816bf 8f01cfea` (FIPS 180-4) | 5 | 5 | 5 | 5 | 5 |
| 08 | `08_net_packet.dewy` | IPv4+UDP `read_be<uint16/uint32>`, `push_be`, `write_be(10 cksum)`, 16-bit `byte_swap`, `b"\x45\x00"` | `5353->53 len=4 cksum=1497 swap=3500` | 5 | 5 | 5 | 5 | 5 |
| 09 | `09_swiss_probe.dewy` | SWAR 8-slot `read_le<W64>`, `trailing_zeros` (`[0..63]` fact), `xor`, `b"\x80..."`, `b'\x80'` | `sum=8555 miss=-1` | 5 | 5 | 5 | 5 | 5 |
| 10 | `10_cpu_flags.dewy` | 8-bit `rotate_left`/`rotate_right`/`popcount` on `W8`, `xor`, `b"\x7f\x01\x80\xff\x03"` | `add=80/c0 xor=7f/00 rol=01/01 ror=81/85` | 5 | 5 | 5 | 5 | 5 |

\* **49 of 50 marks at 5.** The one 4 (`02_crc32`, Concise) is the explicit trade-off of Q2: testing `(got xor want) =? W32(0)` needs one pair of parentheses where C/Rust/Zig/Go/Python do not, accepted because every ASCII symbol failed cold reading and moving `xor` silently breaks boolean `a =? 0 xor b =? 0`.

**Highlights vs peer languages:**
- **vs Rust:** `weights[bb.trailing_zeros]` and `64 - v.leading_zeros` need zero `as usize` casts and zero runtime bounds checks; `buf.read_be<uint32>(16)` beats `u32::from_be_bytes(buf[16..20].try_into().unwrap())`.
- **vs Go:** methods work uniformly on all signed/unsigned widths and floats (no `math/bits.OnesCount8`/`RotateLeft32` + `encoding/binary.BigEndian.Uint32` + manual `int32` casts).
- **vs C/Zig:** unaligned loads/stores are safe and bounds-proven without `memcpy` or `@ptrCast`; 8/16/32/64-bit `rotate_left`/`rotate_right` never trigger UB on count ≥ width.
- **vs Python:** static width & overflow policies (`W32`, `W8`) without `struct.unpack` format strings or `& 0xFFFFFFFF` masking noise.

**Dogfood iteration catches fixed during the round:**
1. Running `05_bitboard.dewy` directly caught that `63 - bb.leading_zeros` fails to prove without `[0..W]` / `[0..W-1]` interval facts — motivating the fact-engine specification in Q1.
2. Running `09_swiss_probe.dewy` caught that `m.ctrl.read<uint64>(base)` fails to parse today (chained field + generic method call; verified in `probe8_field_generic.dewy`) — folded into the implementation plan below.

---

## Implementation plan (sized for one round)

Demand-driven, O(1) per call site, zero cost on programs that do not use bit/endian helpers or `\x` escapes.

1. **Q1 — Fixed-width bit methods:**
   - `lib/std/dewy.jo`: add width-exact helpers `__dewy_popcount_{8,16,32,64}`, `__dewy_clz_{8,16,32,64}`, `__dewy_ctz_{8,16,32,64}`, `__dewy_rotl_{8,16,32,64}`, `__dewy_rotr_{8,16,32,64}`, `__dewy_bswap_{16,32,64}` (no panics; shift counts masked mod `W`).
   - `compiler/expr_routes.dewy` & `compiler/checker_call_services.dewy`: route `.popcount`, `.leading_zeros`, `.trailing_zeros`, `.rotate_left(n)`, `.rotate_right(n)`, `.byte_swap` on fixed-width integer receivers (any overflow policy); preserve exact receiver type on rotates/byte_swap; check `n >=? 0` on rotates; reject unsized `int` with fix-it.
   - `compiler/facts_numeric.dewy` (or `compiler/facts_arrays.dewy`): attach interval `[0, W]` to `__dewy_popcount_*`, `__dewy_clz_*`, `__dewy_ctz_*`, tightened to `[0, W - 1]` for `clz`/`ctz` when receiver fact excludes `0`.
   - `compiler/prelude.jo` / `compiler/checker_call_services.dewy`: hide old `lib/std/bytes.jo` `get_le`/`get_be`/`get_le_signed`/`get_be_signed`/`put_le`/`put_be`/`append_le`/`append_be` from Dewy with a helpful migration hint (keep internal `.jo` visibility if needed by `lib/`).
2. **Q1 — Endian byte-buffer methods:**
   - `lib/std/dewy.jo`: add `__dewy_read_{le,be}_{u8,i8,u16,i16,u32,i32,u64,i64,f32,f64}`, `__dewy_write_{le,be}_{...}`, `__dewy_push_{le,be}_{...}` (one unaligned load/store + byte swap for BE; one reserve/len update per `push_*`).
   - `compiler/expr_routes.dewy` & `compiler/checker_call_services.dewy`: extend `dewy_byte_read` to `read_le<T>` / `read_be<T>` (replace bare `read<T>` with a hint pointing to `read_le<T>`/`read_be<T>`); add `dewy_byte_write` (`write_le`/`write_be`, optional `<T>`) and `dewy_byte_push` (`push_le`/`push_be`, optional `<T>`).
   - `compiler/facts.jo`, `compiler/facts_arrays.dewy`, `compiler/facts_slice_prep.dewy`, `compiler/surface_names.dewy`, `compiler/panic_inventory.dewy`: register the read/write helpers so `0 <=? i` and `i + width <=? bytes.length` prove statically.
   - `compiler/lower.jo` & `compiler/lower_group.dewy`: inline unaligned load/store for `read_{le,be}` and `write_{le,be}`.
   - `compiler/dewy_reader.dewy`: fix chained field + generic method parsing (`m.ctrl.read_le<W64>(base)`).
3. **Q2 — Mixed `|` and `xor`/`and` guard:**
   - `compiler/dewy_reader.dewy` or `compiler/binary_operator_checks.dewy`: track parenthesized expressions (one AST flag or direct syntax check in `dewy_reader.dewy`) and emit a compile error with fix-it whenever unparenthesized `|` is a direct operand of `xor`/`xnor`/`and`/`nand` (or vice versa).
4. **Q3 — `\xHH` escape in byte literals:**
   - `compiler/literals.dewy` & `compiler/dewy_reader.dewy`: pass `bytes_mode:bool` into `literal_string_text` / `literal_unescape`; emit raw byte `0x00`–`0xFF` for `\xHH` when `bytes_mode = true`; emit targeted `\u{...}` / `b"..."` error on `\x` when `bytes_mode = false`; add `\xHH` hint when `b'\u{80}'` yields >1 byte.
5. **Docs & tests:**
   - `docs/LANGUAGE.md`: update **Functions and values** (fixed-width bit methods, operator mixing rule around lines 1698–1810) and **Literals / Strings / Byte literals** (lines 6245–6360, plus cross-reference byte literals from top-level Literals).
   - Update `tests/test_bit_ops_uint64.py` and `tests/cases/byte_read/*`, and add focused test files in `tests/cases/bits_endian/` (8/16/32/64-bit signed/unsigned/wrap bit methods + prover facts, LE/BE read/write/push, mixed `|`/`xor` error, `\xHH` in `b"..."`/`b'...'` vs error in `"..."`).

### Discoveries outside scope

- **Chained generic method parsing (`probe8_field_generic.dewy`):** `m.buf.read<uint64>(0)` fails to parse today (included in the Q1 implementation plan above because real structs with byte-array fields hit it immediately).
- **Whitespace in `0x"..."` (`probe4_bytes_lit.dewy`):** `0x"52494646 00"` currently fails with `invalid based-string digit`, although the old reference (`literals.md`) documented whitespace separators.
- **Hardware bit-instruction lowering (future perf round):** lowering `__dewy_popcount_*`/`clz`/`ctz`/`rotl`/`rotr`/`bswap` directly to x86-64 (`POPCNT`/`LZCNT`/`TZCNT`/`ROL`/`ROR`/`BSWAP`), ARM64 (`CNT`/`CLZ`/`RBIT`/`ROR`/`REV`), and Wasm (`popcnt`/`clz`/`ctz`/`rotl`/`rotr`) is a clean follow-up once D71's surface is accepted.
- **`docs/LANGUAGE.md` discoverability (syssweep Rank 7):** byte literals (`b'a'`, `b"..."`) and `bytes as string | none` are buried at line 6352; cross-referencing them from the top-level Literals section is folded into step 5 above.
