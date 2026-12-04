# Bit arrays, round 1

## Summary

**Recommendation.** Make bit arrays a storage choice, not a new type. An
`array<bool>` whose length is known only at run time, or an array of any other
element type with exactly two values (`0|1`, `'#'|'.'`), is stored packed by
default: 64 elements per `uint64` word, least significant bit first. Reads and
writes marshal through shift and mask. Fixed-length arrays keep one byte per
element, because they can sit inside C structs. Value semantics, plus places
that cannot escape, hide the packing everywhere except raw pointers (`.ptr`).
There, an unannotated array is a compile error whose fix-it names the storage
to write.

David also asked for a choice of backing. The type option that already spells
representation (`int32<overflow='wrap'>`, `Instant<width=64>`,
`string<chars=T>`) is where it goes. David's Batch 6 decision (2026-11-09) already put storage layout
on the array type rather than in a metatag:

```dewy
array<bool>                                         # the compiler's choice: packed uint64 words today
array<bool packed=false>                            # one byte per element (C's bool[]); hot small arrays
array<bool packed=uint8>                            # packed in bytes; also uint16, uint32, uint64
array<bool packed=uint8 bit_order='msb_first'>      # file formats, network protocols
```

**New surface (all provisional, all still need the cold-read test):**
- `packed=` with the values `false`, `uint8`, `uint16`, `uint32` and `uint64`.
- `bit_order=` with `'lsb_first'` (the default) or `'msb_first'`.

The rest uses existing names:
- `.ptr` on an explicitly packed array is `ptr<W>` to the words.
- `transmute` converts between bits and words. This extends the existing
  bit-reinterpretation operator to arrays.
- `and`, `or` and `xor` apply element by element to bool arrays. `not xs`
  already works that way.
- `count(true)`, `any`, `all`, `=?`, `index_of` and selection fills become
  word-wide.

No new type names and no new member names.

**Measured** (desktop, user-space instruction counts, release builds; the
kernels are in `bench/`):

| Kernel | Bytes → packed words |
|---|---|
| Per-element access, Dewy (grid scan like day 3 / sieve) | **+15% / +104%** instructions |
| Per-element access, C -O2 (same kernels) | +54% / +116% instructions |
| `count(true)` over 10⁶ elements, Dewy | **14.7× fewer** instructions |
| L1 data misses (all kernels) | 1.8–2.3× fewer |
| Last-level data misses, sieve 10⁷ (Dewy) / 10⁸ (C) | 226× fewer / 3.0× fewer |
| Memory, `array<bool>` / `array<0\|1>` (today 8 bytes per element) | **8× / 64× smaller** |

Packing costs instructions wherever the data already fits in cache. It wins
when the array outgrows the cache, and on whole-array operations.

**Strongest counterargument.** Most bool arrays in practice are small and hot:
AoC grids, game flags, and the compiler's own 100 `array<bool>` sites. For
those, packing is pure cost: 15–116% more instructions per access, and a
read-modify-write on every store, for memory nobody misses. Julia made
`BitArray` the default and its performance guides tell people to switch to
`Vector{Bool}`. A C programmer comparing like for like sees Dewy lose on
exactly the dense-data loops the goals care about.

**My answer.**
- `packed=false` is the escape hatch.
- The default is a representation choice, so flipping it never touches source.
- The implementation round gates on the self-build panel: if automatic packing
  costs more than 1% there, flip the default to bytes and keep the options.

If David prefers predictability, take bytes as the default. The surface is
identical either way.

---

## 1. Today

| Type | Storage | Evidence |
|---|---|---|
| `array<bool>` | 1 byte per element | `size_of<bool>` = 1; 10⁸ elements → 100 MB peak memory |
| `array<0\|1>` | **8 bytes per element** (an integer literal union is stored as a 64-bit word) | `size_of<0\|1>` = 8; 10⁸ elements → 783 MB |
| `array<uint8>` | 1 byte | 100 MB at 10⁸ |
| `array<'#'\|'.'>` | 4 bytes (a tag) | `size_of` = 4 |
| `array<T length=[m n]>` (run-time m, n) | a handle to flat row-major data plus a shape; `reshape` reuses the data | LANGUAGE.md "Numeric arrays and matrices" |
| `array<T length=N>` (constant N) | inline, N × `size_of<T>`; may be a field of a C struct | [type_layout.dewy:253-261](../../../../compiler/type_layout.dewy:253), [checker_ffi_layout.dewy:25](../../../../compiler/checker_ffi_layout.dewy:25) |

A heap array is a pointer-sized handle
([type_layout.dewy:230](../../../../compiler/type_layout.dewy:230)).
The element stride is the element's own size.

**There is no packed storage anywhere.**
- `set<T>` is an insertion-ordered hash set. Its iteration order is part of its
  meaning, so a bitset can never represent it.
- `lib/` has no bitset. A scalar `popcount` exists.
- The compiler packs bits by hand because nothing else does:
  [compiler_workarounds.md](../../../../docs/design/compiler_workarounds.md)
  item 6.

The day 3 grid is `array<0|1 length=[n n]>`, so it uses 64 times the memory of
a bit grid.

The old design has two neighbours:
- `0b"…"` packed based strings decode to bytes, most significant bit first,
  with zero padding on the right. They work today: `0b"101100011"` is
  `[177 128]`.
- In discussion_points.md, David listed `uint1` among the unsigned types and
  noted that `0b"…"` "could cast to … uint1".

Both fit this design (see §4) but neither is needed for it.

## 2. Automatic or explicit?

**Automatic.** A separate `bitarray` type would split every library function
in two and would answer a question the representation answers by itself.
value_semantics.md already says "Representation stays use-dependent. Two values
with the same Dewy type may use different machine layouts." The question is only where
packing can be seen.

| Where packing could show | Hidden? | How |
|---|---|---|
| `@xs[i]` element places, `let c = @xs[i]`, `const v = @xs[i]` (C++'s `vector<bool>` proxy problem) | **yes** | A place is not a value. It cannot be returned, stored or captured, and its ABI is internal. A bit place lowers to (word address, bit index) and writes back with read-modify-write. `@?` compares the pair. Inside the callee the parameter still has type `bool`, so no proxy type ever exists in the language. |
| Two places into the same word in one call (`swap(@xs[3] @xs[4])`) | **yes** | The places are distinct. Each write is its own read-modify-write of the shared word. Sequential code cannot interleave them. |
| Read slices at a bit offset (`xs[5..70)`) | **yes** | A slice is a value. It is copied and realigned to bit 0 with a funnel shift per word. |
| Mutable slice borrows (`f(@xs[..mid) @xs[mid..])`) | **yes** | The internal place carries a bit offset. |
| `parallel @x in bits` (neighbouring bits race; neighbouring bytes don't) | **yes** | The scheduler chooses the split points, so it rounds them to whole words. Indexed writes to a captured array inside `parallel` are already rejected. |
| Disjoint mutable slices given to concurrent branches (`parallel_range(2 …)`) | **yes, with a cost** | The two edge words can be shared. Writes through such a slice use atomic `and`/`or` on the edge words (first version: on every write). Only speed changes. |
| `.ptr` to C | **no: this is the leak** | C's `bool *` is one byte per element. `.ptr` on an automatically stored `array<bool>` is a compile error. The fix-it says to write `packed=false` for C's `bool[]`, or `packed=uint64` (8/16/32) for C bit words, where `.ptr` is `ptr<uint64>`. |
| C structs with `bool flags[16]` | **yes, by rule** | Fixed-length arrays keep one byte per element unless `packed=` is written, so `size_of` and every C-layout record stay as they are. |
| `size_of` | **yes** | A heap array is still one handle; fixed arrays are unchanged. |
| `$lend` | n/a | Accepts only `array<uint8>`. |
| SIMD | **yes** (speed only) | Whole-array operations get faster: 64 lanes per scalar word. Mixing a packed mask with numeric lanes needs bit-to-lane expansion: free as AVX-512 masks, a few instructions per 32 lanes on AVX2. |
| `=?`, hashing, printing, JSON | **yes** | Bits past the length are always zero, so equality and counting compare whole words. |
| Debugger, GPU upload | **yes** (tooling) | The pretty-printers and `.to(device)` decode the layout. |

The one leak is `.ptr`, and the natural opt-out is the type option, not a
`$layout` tag. David's Batch 6 decision says storage layout "would be a property of
the array type, not a metatag." `$layout` does not exist.

### The backing choice (David's addendum)

| Option (provisional) | Meaning | Why someone needs it |
|---|---|---|
| no option | The compiler chooses: packed `uint64`, least significant bit first, for run-time-length arrays of two-valued elements; bytes for fixed arrays. A value keeps its storage when that avoids a copy. | The 80% path |
| `packed=false` | One byte per element (`bool`, or `uint8` for a two-valued type). `.ptr` is `ptr<bool>`. | Hot small arrays; C `bool[]` |
| `packed=uint8\|uint16\|uint32\|uint64` | Packed into that word type. Guaranteed. `.ptr` is `ptr<W>`, and `transmute` to and from `array<W>` is allowed. | C bit words (`cpu_set_t`, `fd_set`), hardware registers, I/O |
| `bit_order='lsb_first'\|'msb_first'` | Element 0 is the word's least or most significant bit. Requires `packed=W`, since an order means nothing without a word. | Bit streams (PBM, ISO 8583, MSB-first network fields) vs C bit masks |
| *(rule, no option)* An N-D array with `packed=W` starts each row on a whole word, with zero padding. Automatic storage never pads. | | Every bitmap format pads rows (PBM pads to bytes), so `img transmute array<uint8>` is the file's pixel data |

**Bit order is defined on word values, not memory bytes.** For a byte stream,
use `packed=uint8`. Wider words are integers, and their byte order on the wire
is the serializer's business (`read<uint64>` is little-endian), as it is today.

**Conversions:**
- Two storages of the same element type hold the same values. Assigning one to
  the other repacks, and that copy is visible to `$explicit_copies`.
- `=?` compares elements.
- A parameter that writes no storage accepts any storage and is specialized per
  storage, so library code never copies to convert.
- An `@` parameter that writes a storage requires exactly that storage.

**`transmute`:**
- `bits transmute array<W>` gives `ceil(n / bits(W))` words.
- `words transmute array<bool packed=W …>` gives `words.length × bits(W)`
  elements. With a shaped target (`length=[h w]`), it checks the word count.
- Both directions are free when the source is unique (the buffer moves), and a
  counted copy otherwise.

**Considered and dropped:**
- A byte-order option, since words are values.
- Alignment beyond the word, which belongs to the general layout-as-representation
  work in safety_and_concurrency.md.
- Atomic storage types (Rust `bitvec`'s `BitStore`): the compiler owns the
  splits.

**Name candidates for the cold read:**
- for the backing: `packed=uint64` (Pascal and Ada say `packed`), `word=uint64`
  and `store=uint64`;
- for the order: `bit_order='msb_first'`, `bit_order='big'` (numpy and
  `bitarray` say big/little) and `first_bit='high'`.

## 3. Performance

Kernels are in [bench/](bench/) and
`run.sh` reproduces them. Every kernel is a byte-per-element `array<bool>`
against a hand-packed `array<uint64>` running the same algorithm. The Dewy
versions use `$runtime_checks`; the C versions are `-O2`.

The grid kernel is day 3 part 1: count squares with four set corners, at 30%
density. The sieve is a plain sieve of Eratosthenes. Instruction counts come
from the desktop perf counter. Cache misses come from a cache simulator using
this host's cache geometry, so they do not depend on load. Wall time was not
used.

| Kernel | Bytes | Packed | Ratio |
|---|---|---|---|
| Sieve 10⁶, Dewy | 111.8 M | 228.6 M | 2.04× |
| Sieve 10⁸, Dewy | 12.46 G | 25.39 G | 2.04× |
| Sieve 10⁶ / 10⁸, C | 14.0 M / 1.505 G | 29.8 M / 3.255 G | 2.12× / 2.16× |
| Grid 300 / 1000, Dewy | 112.2 M / 3.950 G | 130.0 M / 4.559 G | 1.16× / 1.15× |
| Grid 300 / 1000 / 3000, C | 29.0 M / 0.999 G / 26.6 G | 43.9 M / 1.535 G / 41.1 G | 1.52× / 1.54× / 1.54× |
| `count(true)` per pass over 10⁶, Dewy | 5.30 M | 0.36 M (`popcount` per word) | **0.068×** |

| Simulated misses | Bytes D1 / last level | Packed D1 / last level |
|---|---|---|
| Sieve 10⁷, Dewy | 8.84 M / 4.44 M | 3.78 M / **19.6 K** |
| Sieve 10⁸, C | 102.4 M / 100.1 M | 51.9 M / 33.2 M |
| Grid 1000, C (fits the last level either way) | 18.0 M / 17 K | 10.0 M / 3.4 K |

**Reading the numbers:**
- A read costs shift, load, shift and mask. A write is a read-modify-write, so
  the store-heavy sieve doubles.
- Dewy's existing per-access overhead (bounds checks) shrinks the grid's
  relative cost to 15%.
- A last-level miss costs about 100–300 cycles. Once the byte array outgrows
  the last-level cache (around 10⁷ elements here), 67 M avoided misses outweigh
  1.75 G extra instructions.
- In cache, packing loses.

**When to pack:**
- Run-time-length arrays: packed by default, subject to the panel gate below.
- Fixed arrays: bytes. They are small, and they may be C struct fields.
- Hot small arrays: `packed=false`. That is an annotation, which is the
  standing rule's escape hatch.

The compiler could later choose bytes by itself for non-escaping locals whose
length is proven small. That is an optimization with its own upper-bound
measurement, not part of round 1.

Ways to narrow the per-access gap, worth measuring in the implementation:
- `bt reg, reg` after the load: one instruction instead of shift and mask.
- Hoisting the word load out of `loop c in [0..w)` row scans.
- Word-at-a-time `loop x in bits`.

## 4. Operations

| Operation | Spelling | Status |
|---|---|---|
| popcount | `xs.count(true)` | exists; becomes word `popcount` |
| any / all | `any(xs)`, `all(xs)` | exist; word compare |
| equality | `xs =? ys` | exists; word compare |
| not | `not xs` | exists, already element by element; word `not` plus a tail mask |
| and / or / xor of whole arrays | `a and b`, `a or b`, `a xor b`; dotted `.and` etc. to broadcast | **natural extension**: `not xs` already maps over a bool array, and `and`/`or`/`xor` are already the bitwise operators on integers. Today they are errors. |
| find first set | `xs.index_of(true)` | exists; becomes `tzcnt` per word |
| iterate set bits | `loop i in 0.. and b in xs if b {…}`, `[loop i in 0.. and b in xs if b i]` | exist; the compiler recognizes the pattern and lowers it to `tzcnt` / clear-lowest-bit |
| range fill | `xs[a..b) = true` | exists; becomes a word fill with two edge masks |
| strided fill | `xs[a, a+k..] = true` (sieve) | exists |
| masked selection | `img[mask] = 0.0`, `img[mask]` | exist |
| comparisons make masks | `img .>? 0.5` | exists; would produce packed storage |
| shift (bit-parallel stencils such as Life) | `[fill(false k)... xs[..n-k)...]` works; a word-wise `xs.shifted(k)` would be **new** | *defer*: no dogfood program needed it |
| words in and out | `transmute`, `.ptr` | §2 |
| literal | `0b"10110"` into an `array<bool>` gives exactly 5 elements | natural extension of David's `0b"…"` / `uint1` note; low priority |

The only candidate new name is `shifted`, and it is deferred.

## 5. Precedent

- **Python `bitarray`**: a packed C type with `endian='big'` as the default, `&|^~`, `count`, `tobytes`.
- **numpy `bool_`**: one byte; `np.packbits`/`unpackbits` (`bitorder='big'` by default) convert to and from bytes.
- **MATLAB `logical`**: one byte per element; no packed form.
- **Julia `BitArray`**: `UInt64` chunks, least significant bit first; the default for `falses(n)` and broadcast comparisons; `Vector{Bool}` for bytes. Its slow element access is a recurring complaint.
- **C++ `vector<bool>`**: a packed specialization whose `operator[]` returns a proxy, so `&v[0]` is not `bool*`; widely regretted. `bitset<N>`: fixed-size, with `count`, shifts and `&|^`.
- **Rust `bitvec`**: `BitVec<T: BitStore = usize, O: BitOrder = Lsb0>`; `Msb0` for I/O; atomic store types for sharing; `as_raw_slice` exposes words; `Vec<bool>` stays bytes. This is the closest model for the options.
- **Zig**: bools in packed structs take one bit; `std.bit_set` picks Integer, Array or Dynamic sets; `PackedIntArray(u1, n)` has an endian option; `[N]bool` is bytes.
- **Odin `bit_set[E; u16]`**: a set over an enum or range with an optional backing integer; `+ - & |`, `in`, `card`.
- **Pascal `packed array of boolean`, Ada `pragma Pack`**: packing as a property of the array type, spelled "packed".

Dewy takes Julia's default without the proxy, and gives every value of a
two-valued type the same storage. The options follow `bitvec`'s store and
order, and the word "packed" comes from Pascal and Ada.

## 6. Dogfood

Fifteen programs are in [dogfood/](dogfood/).
Eleven use only today's surface and run today. Because the packing is
invisible, today's compiler checks their semantics. P09 and P14 also show the
proposed `and`/`xor`. P10–P13 use the provisional options: P10 runs today
without its option, and P11–P13 are design only.

The five marks are obvious, discoverable, concise, safe by default and
complete, compared against Python, Go, Rust, TypeScript and Swift.

| # | Program | O | D | C | S | Cmp | Notes |
|---|---|---|---|---|---|---|---|
| 01 | Day 3 grid, unchanged (`array<0\|1 length=[n n]>`) | 5 | 5 | 5 | 5 | 5 | No edits. 1 bit per cell instead of 64. |
| 02 | Sieve with `composite[i*i, i*i+i..] = true` | 5 | 4 | 5 | 5 | 5 | A Python user writes a loop first; the stepped fill is nicer once found. |
| 03 | BFS `visited` on a 2-D grid | 5 | 5 | 4 | 5 | 5 | `reshape(fill(false h*w) h w)`: no shaped `fill` (see "outside scope"). |
| 04 | Game of Life on a torus | 5 | 5 | 4 | 5 | 4 | `g.count(true)` **panics** on a 2-D array today; same shaped-fill issue. |
| 05 | Image threshold mask, `img[not fg] = 0.0` | 5 | 5 | 5 | 5 | 5 | |
| 06 | Per-entity flags in a frame loop | 5 | 5 | 5 | 5 | 5 | `count(true)`, `any`, `all`, set-bit loop. |
| 07 | Bloom filter | 5 | 5 | 5 | 5 | 5 | The bit part is perfect. The hash's modulus needed `$runtime_checks`, which is unrelated. |
| 08 | Seat coverage, `booked[a..b) = true`, `index_of(false)` | 5 | 5 | 5 | 5 | 5 | |
| 09 | Dense sets: intersection, union, difference | 5 | 5 | 5 | 5 | 5 | With `a and b`. Today's comprehension rates 5/4/3/5/4. |
| 10 | N-Queens, hot tiny flags, `packed=false` | 4 | 3 | 5 | 5 | 5 | You only know to write it from a profile or the guide. |
| 11 | PBM P4 write and read, `packed=uint8 bit_order='msb_first'` | 4 | 4 | 5 | 5 | 5 | Needs the row-padding rule; without it, a per-row loop (C 4). Array `transmute` must be learned. |
| 12 | `sched_getaffinity` cpu mask, `packed=uint64`, `.ptr` | 5 | 5 | 5 | 4 | 5 | The fix-it on `.ptr` leads straight to the option. Safe is capped by FFI itself. |
| 13 | ISO 8583 bitmap, MSB first, `transmute` both ways | 5 | 4 | 5 | 5 | 5 | Array `transmute` must be learned. |
| 14 | Fingerprint Hamming distance, `(a xor b).count(true)` | 5 | 5 | 5 | 5 | 5 | Today: a comprehension (C 4). |
| 15 | `'#'\|'.'` char grid packs automatically | 5 | 5 | 5 | 5 | 5 | Two-valued types generally. |

**Marks under 5, and the next iteration:**
- **D3 on P10 (`packed=false`).** `dewy analyze` should point out a packed
  array whose accesses dominate a hot loop and suggest `packed=false`. That is
  a diagnostic, not surface. Better still, the compiler could choose bytes for
  proven-small locals.
- **D4 on P11/P13 (array `transmute`).** The guide's FFI and bytes sections
  should show it. If the cold read finds it obscure, the fallback is a member
  pair such as `.words` / `from_words`, which would be new names.
- **C4 on P03/P04 and Cmp4 on P04.** These are a shaped `fill` and the 2-D
  `count` panic, which are outside this scope.

P11 rates 5 for concise only with the row-padding rule, which is part of this
proposal.

## Implementation plan (one round)

**Acceptance criteria:**
1. `array<bool>` and run-time-length arrays of two-valued element types are
   packed (`uint64`, least significant bit first). All 15 dogfood programs give
   the same output as today.
2. P10–P13 compile and run with their options. P12 really calls
   `sched_getaffinity`, and P11 produces a PBM that a reference decoder reads.
3. `.ptr` on automatic storage is a compile error with the fix-it shown in P12.
4. Benchmark: the bench kernels above as `array<bool>` reach within 10% of the
   hand-packed instruction counts; `count(true)` reaches ≥10× fewer than bytes.
5. **Gate:** the flagship self-build panel is instruction-neutral (≤1%). If it
   is not, and `packed=false` on the compiler's hot sites doesn't fix it, flip
   the default to bytes, keep the options, and report.

**Owned areas:**
- Array options in the type checker, next to `length=`.
- [type_layout.dewy](../../../../compiler/type_layout.dewy):
  fixed arrays with `packed=`.
- Element load and store lowering, plus ND indexing (`nd_slices.dewy`,
  `lower_storage.dewy`, `lower_primitives.dewy`) on x64, arm64 and wasm.
- The array runtime in `lib/core/array.jo`: fill, push, pop, slice, extend,
  copy, equality, hash, print, count, any, all, `not`.
- The bit place ABI.
- Parallel split rounding.
- `.ptr` / FFI checks (`checker_ffi_layout.dewy`) and array `transmute`
  (`checker_cast.dewy`).
- Debugger pretty-printers.
- New test files only.

**Order:**
1. Storage and get/set.
2. Runtime helpers.
3. Places and slices.
4. Options, `.ptr` and `transmute`.
5. Parallel.
6. Fast paths: `count`, `any`/`all`, `=?`, `index_of`, range fill.

Commit each step.

**Non-goals:**
- `and`/`or`/`xor` on arrays (a separate small round after David agrees).
- Set-bit loop recognition.
- Packing small-domain types into 2 or 4 bits.
- A compiler-chosen byte layout for small locals.
- `shifted`.
- `0b"…"` into bool arrays.
- GPU bool arrays.

**Budget:** one implementation round, about a day. Stop and report after step 4
if the panel gate fails.

**Reversible:**
- The default storage needs no source change.
- Option names are provisional until the cold read.
- The row-padding rule and array `transmute` are provisional semantics, flagged.

## Discoveries outside scope

- An integer literal union element (`0|1`, `0|1|2`) is stored in 8 bytes.
  Narrowing it to the smallest integer is an independent 8× memory win for
  every such array.
- `xs.count(true)` on a 2-D `array<bool length=[h w]>` panics at run time
  ("shape 6x6 where a 1-D one is expected"). It should work or be a compile
  error.
- `sum` of an `array<bool>` returns `true`. numpy and MATLAB users expect a
  count.
- `a xor b` on bool arrays reports "operator ^ is not defined", but the
  spelling the user wrote is `xor`.
- There is no shaped `fill`: `zeros(r c)` exists, but `fill(false h w)` is an
  error, so 2-D bool grids need `reshape(fill(false h*w) h w)` plus
  `$runtime_checks`.
- `let frontier = [[0 0]]` infers `array<array<int>>`, so later assigning an
  `array<array<int64>>` to it fails.
