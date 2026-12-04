# Cold read: bit-array option names

Three context-free readers were given the snippets in `cold-read-names.txt` (shuffled, names only) and asked what each option does to memory layout, what to watch out for, and their confidence (1–5).

| Line | Spelling | Read correctly | Notes |
|---|---|---|---|
| 4 | `packed=uint64` | 3 of 3 (4, 5, 4) | 64 per word, ceil(n/64) words |
| 3 | `packed=false` | 3 of 3 (4, 5, 3) | one byte per element |
| 7 | `bit_order='msb_first'` | 3 of 3 (4, 5, 5) | element 0 in the high bit |
| 2 | `first_bit='high'` | 3 of 3 (3, 4, 4) | correct, less confident |
| 5 | `bit_order='big'` | 3 of 3 (3, 4, 3) | all three flagged confusion with byte endianness |
| 6 | `word=uint8` | 2 of 3 | one reader took it as one byte per bool |
| 1 | `store=uint32` | 1 of 3 | two readers took it as 32 bits per bool |
| 8 | `transmute<array<uint64>>(seen)` | 3 of 3 (3, 4, 3) | all named the length change and aliasing |

Kept: `packed=`, `bit_order='msb_first'`. Rejected: `store=`, `word=`, `bit_order='big'`.

## Raw guesses

### Reader a

1 | `store=uint32` stores each bool in its own 32-bit word (0 or 1), not packed into bits; 32 flags occupy 128 bytes | four bytes per flag, so index i is at byte 4*i; mixing this with bit-packed bools will not match bit-for-bit | 4
2 | `packed=uint8` packs 8 bools per byte, and `first_bit='high'` puts element 0 in bit 7 of the first byte (then bit 6, …, bit 0), so 16 flags occupy 2 bytes | bit 0 of the value is the last flag in that byte; shifting or masking as if element 0 were the low bit reads the wrong flag | 3
3 | `packed=false` turns packing off, so each bool is a separate addressable slot (one byte, value 0 or 1); 64 flags occupy 64 bytes | much larger than a bitset; code that assumes 8 flags per byte will overrun or mis-index | 4
4 | `packed=uint64` packs bools into 64-bit words, 64 flags per word, in declaration order; storage is ceil(n/64) words | n is only known at run time, so the last word may be only partly used; the unused bits and which end of the word holds element 0 are not spelled out here | 4
5 | `packed=uint8` packs 8 bools per byte, and `bit_order='big'` lays them out big-endian within each byte (element 0 toward the high end of the byte); 16 flags occupy 2 bytes | "big" is easy to read as byte endianness rather than bit order inside the byte; a reader on a little-endian machine can reverse the wrong thing | 3
6 | `word=uint8` groups the bools into 8-bit words, one bit per flag, so 8 flags fill one byte | unlike an explicit bit-order option, which bit inside the byte is flag 0 is not stated; a partial last word is possible when the length is not a multiple of 8 | 3
7 | `packed=uint8` packs 8 bools per byte, and `bit_order='msb_first'` puts the first flag in the most significant bit of each byte, then the next flags toward the least significant bit; 16 flags occupy 2 bytes | flag 0 is bit 7, so a mask of 1 tests the last flag in the byte; serializing these bytes to a format that numbers bits from the low end swaps every flag | 4
8 | `transmute<array<uint64>>(seen)` reinterprets the bytes of the packed bool array as an array of uint64 values, with no conversion; each storage word of `seen` becomes one uint64 | the result length is the number of 64-bit words, not n; a leftover partial word, the bit order inside each word, and aliasing the same memory as both bools and integers can make a later bool write change a uint64 bit the caller did not mean | 3


### Reader b

1 | Uses `uint32` as the backing storage for the 32 `bool` elements—likely bit-packed into a single 4-byte `uint32` word (32 bools per word), though `store=uint32` could also be misread as storing each bool in a 4-byte `uint32` (128 bytes total). | Ambiguous whether `store=` means bit-packed backing word or per-element representation; bit order within the word is unspecified; if bit-packed, you cannot take a normal pointer/reference to an element. | 3
2 | Bit-packs the 16 `bool` elements into `uint8` bytes (2 bytes total), placing index 0 at the highest (most significant, bit 7 / `0x80`) bit of byte 0 and counting down toward bit 0. | Index 0 being the MSB is the reverse of standard `1 << i` bit-indexing, which can cause off-by-mirror bugs in bitwise interop; elements are not byte-addressable. | 4
3 | Disables bit-packing so each of the 64 `bool` elements is stored as a separate addressable byte (64 bytes total, 1 byte per bool) for fast direct access. | Uses 8x more memory than a bit-packed bool array (64 bytes vs 8 bytes); may not be directly compatible with packed `array<bool>` APIs without conversion. | 5
4 | Bit-packs `n` `bool` elements into `uint64` backing words (64 bools per 8-byte word, occupying `ceil(n / 64) * 8` bytes of payload). | When `n` is not a multiple of 64, the last `uint64` has unused trailing padding bits; 8-byte alignment; individual `bool` elements cannot have ordinary pointers/references taken. | 5
5 | Bit-packs the 16 `bool` elements into 2 `uint8` bytes in big-endian bit order (index 0 at bit 7 / `0x80` of byte 0, descending to bit 0). | `'big'` is easy to confuse with byte endianness (irrelevant for `uint8` bytes); MSB-first bit numbering differs from `1 << i` conventions. | 4
6 | Bit-packs the 8 `bool` elements into `uint8` backing words (1 byte total for 8 bools), setting the underlying storage word type to `uint8`. | `word=` doesn't explicitly say "packed" (relies on knowing bool arrays are bit-packed or that `word=` enables packing); bit order within the byte is implicit; elements are not individually addressable. | 4
7 | Bit-packs the 16 `bool` elements into 2 `uint8` bytes with index 0 at the most significant bit (bit 7 / `0x80`) of byte 0 and subsequent elements moving toward the LSB. | Opposite of LSB-first (`1 << i`) bit numbering if interoperating with external bitmasks or formats; individual `bool` elements are not byte-addressable. | 5
8 | Reinterprets (zero-copy bit-cast) the `uint64`-packed backing storage of `seen` as an `array<uint64>` of length `ceil(n / 64)` without copying data. | Unsafe reinterpretation: trailing padding bits in the last `uint64` when `n % 64 != 0` may be undefined or break invariants if written; aliasing/ownership hazards if `seen` and `words` share memory; array length changes from `n` to `ceil(n / 64)`; exposed word values depend on bit order and endianness. | 4


### Reader c

1 | `store=uint32` likely stores each bool as a 32-bit integer slot rather than a compact bit; 32 bools use roughly 128 bytes, perhaps with additional alignment. | This is larger than a byte-per-bool representation; exact layout/alignment is unclear. | 3
2 | `packed=uint8 first_bit='high'` likely packs eight bools into each byte, with the first array element assigned to the high (most significant) bit; 16 bools use 2 bytes. | Bit order matters when reading bytes, interoperating, or transmuting; `first_bit` meaning is inferred. | 4
3 | `packed=false` likely disables bit packing, storing each bool in its ordinary per-element representation (probably one byte); 64 bools use about 64 bytes. | Ordinary bool size and alignment aren't specified. | 3
4 | `packed=uint64` likely stores 64 bools per 64-bit word; a runtime-sized array uses about ceil(n/64) words, or 8*ceil(n/64) bytes. | Runtime length may leave unused bits in the final word; packing means individual bits aren't independently addressable as bytes. | 4
5 | `packed=uint8 bit_order='big'` likely packs bools into bytes, most-significant bit first; 16 bools use 2 bytes. | `big` may describe bit order or byte order; this is ambiguous for multibyte storage. | 3
6 | `word=uint8` likely sets the storage word for bool elements to 8 bits, so each bool occupies a byte; 8 bools use 8 bytes, not bit-packed. | `word` could instead indicate a packing unit; the snippet does not make that clear. | 2
7 | `packed=uint8 bit_order='msb_first'` likely packs bools into bytes, with the first element in the most significant bit; 16 bools use 2 bytes. | Bit ordering matters for byte-level interoperability and is easy to misread. | 5
8 | `transmute<array<uint64>>(seen)` likely reinterprets the existing bool array's storage as an array of 64-bit integers without converting elements; with `seen` packed into 64-bit words, this may expose each packed word directly. | Requires compatible size/layout and alignment; if the packing differs, the view could be invalid or unsafe, and the apparent element count may differ. | 3

