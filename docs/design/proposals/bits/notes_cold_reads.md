# Cold-read results summary (r54, r55, r56)

Three fresh readers (distinct models, shuffled order per reader, no repo access).

## r54: Bit methods on fixed-width `x: uint32`
| Candidate | Reader A | Reader B | Reader C | Pass? |
|---|---|---|---|---|
| `x.popcount` | 1-bits (5) | 1-bits (5) | 1-bits (5) | YES (3/3, 5/5/5) — existing |
| `x.count_ones` | 1-bits (5) | 1-bits (5) | 1-bits (5) | YES (3/3, 5/5/5) |
| `x.bit_count` | 1-bits, width ambiguity (3) | 1-bits (4) | 1-bits (4) | Weak (3/4/4) |
| `x.leading_zeros` | MSB 0-bits, 0->32 (5) | MSB 0-bits, 0->32 (5) | MSB 0-bits, 0->32 (5) | YES (3/3, 5/5/5) — existing |
| `x.trailing_zeros` | LSB 0-bits, 0->32 (5) | LSB 0-bits, 0->32 (5) | LSB 0-bits, 0->32 (5) | YES (3/3, 5/5/5) — existing |
| `x.rotate_left(n)` | 32-bit rotl (5) | 32-bit rotl (4) | 32-bit rotl (5) | YES (3/3, 5/4/5) — existing |
| `x.rotate_right(n)` | 32-bit rotr (5) | 32-bit rotr (4) | 32-bit rotr (5) | YES (3/3, 5/4/5) — existing |
| `x.byte_swap` | 4B reverse (5) | 4B reverse (4) | 4B reverse (5) | YES (3/3, 5/4/5) — existing |
| `x.swap_bytes` | 4B reverse (4) | 4B reverse (5) | 4B reverse (4) | YES (3/3, 4/5/4) |
| `x.reverse_bytes` | 4B reverse (5) | could mean reverse bits (3) | 4B reverse (5) | Weak (5/3/5) |

Note: Every reader naturally expected 32-bit width (`0.leading_zeros = 32`, `0x80000001.rotate_left(1) = 0x00000003`, `0x12345678.byte_swap = 0x78563412`).

## r55: Endian byte-buffer methods on `buf: array<uint8>`
| Candidate | Reader A | Reader B | Reader C | Pass? |
|---|---|---|---|---|
| `buf.read_le<uint32>(i)` | 4B LE -> uint32 (5) | 4B LE -> uint32 (4) | 4B LE -> uint32 (5) | YES (3/3, 5/4/5) |
| `buf.read_be<uint32>(i)` | 4B BE -> uint32 (5) | 4B BE -> uint32 (4) | 4B BE -> uint32 (5) | YES (3/3, 5/4/5) |
| `buf.read<uint32>(i)` | native/probably LE (4) | default order (3) | native-endian (2) | NO — endianness misread as native (4/3/2) |
| `buf.read<uint32>(i byte_order='big')` | 4B BE -> uint32 (5) | 4B BE -> uint32 (4) | 4B BE -> uint32 (5) | YES (3/3, 5/4/5) |
| `buf.read<uint32>(i endian='big')` | 4B BE -> uint32 (5) | 4B BE -> uint32 (3) | 4B BE -> uint32 (5) | YES (3/3, 5/3/5) |
| `buf.get_le(i 4)` | uint32 or uint64 (4) | an integer (4) | u32 (4) | Type unclear (old lib returns signed int!) |
| `buf.get_be(i 4)` | uint32 or uint64 (4) | an integer (4) | u32 (4) | Type unclear |
| `buf.get_le_signed(i 4)` | int32 or int64 (4) | signed int (4) | i32 (4) | Type unclear |
| `buf.write_le(i v)` | overwrites 4B LE at i (4) | overwrites 4B LE at i (4) | overwrites 4B LE at i (5) | YES (3/3, 4/4/5) |
| `buf.write_be(i v)` | overwrites 4B BE at i (4) | overwrites 4B BE at i (4) | overwrites 4B BE at i (5) | YES (3/3, 4/4/5) |
| `buf.write(i v byte_order='big')` | overwrites 4B BE (4) | overwrites 4B BE (4) | overwrites 4B BE (5) | YES (3/3, 4/4/5) |
| `buf.put_le(i 4 v)` | overwrites 4B LE (4) | overwrites 4B LE (3) | overwrites 4B LE (5) | Misread (old lib silently grows!) |
| `buf.push_le(v)` | appends 4B LE (4) | appends 4B LE (4) | appends 4B LE (5) | YES (3/3, 4/4/5) |
| `buf.push_be(v)` | appends 4B BE (4) | appends 4B BE (4) | appends 4B BE (5) | YES (3/3, 4/4/5) |
| `buf.append_le(v)` | appends 4B LE (4) | appends 4B LE (4) | appends 4B LE (5) | YES (3/3, 4/4/5) |
| `buf.append_be(v)` | appends 4B BE (4) | appends 4B BE (4) | appends 4B BE (5) | YES (3/3, 4/4/5) |
| `buf.push_bytes(v)` | native/LE (2) | no conversion (3) | native-endian (2) | NO — endianness unclear (2/3/2) |

## r56: Bitwise XOR symbol candidates (`a OP b`, where `^` is power)
| Candidate | Reader A | Reader B | Reader C | Pass? |
|---|---|---|---|---|
| `a xor b` | XOR (5) | XOR (5) | XOR (5) | YES (3/3, 5/5/5) |
| `a ^^ b` | XOR / tetration (2) | logical XOR / power^power (2) | XOR (4) | NO (2/2/4, tetration confusion) |
| `a ^| b` | XOR (2) | XOR combined with OR (1) | XOR (3) | NO (2/1/3) |
| `a >< b` | XOR (2) | swaps/contrasts (1) | unequal (2) | NO (1/3, 2/1/2) |
| `a |& b` | unclear/XOR (1) | (a\|b)&b (2) | XOR (2) | NO (1/2/2) |
| `a ~| b` | NOR (3) | NOR (3) | NOR (4) | NO (NOR, 0/3) |
| `a <> b` | not equal (2) | not equal (4) | unequal (5) | NO (not equal, 0/3) |
| `a ~= b` | not equal / approx (2) | approx / not equal (2) | approx equal (3) | NO (0/3) |
| `a &~ b` | AND-NOT (4) | AND-NOT (4) | AND-NOT (5) | Control: AND-NOT (3/3, 4/4/5) |
