x.trailing_zeros | number of consecutive 0 bits starting from the least significant bit: x = 0x00000008 gives 3; x = 0 gives 32 | 5
x.byte_swap | x with the order of its four bytes reversed (endianness swap): 0x11223344 gives 0x44332211; 0 gives 0 | 5
x.bit_count | number of 1 bits in x (population count, though it could be misread as bit width): 0x000000F0 gives 4; 0 gives 0 | 3
x.rotate_left(n) | x's bits shifted left by n with the bits leaving the top wrapping to the bottom: 0x80000001.rotate_left(1) gives 0x00000003; 0 gives 0 | 5
x.count_ones | number of 1 bits in x: 0xFF00FF00 gives 16; 0 gives 0 | 5
x.reverse_bytes | x with its four bytes in reverse order, bits within each byte unchanged: 0x11223344 gives 0x44332211; 0 gives 0 | 5
x.leading_zeros | number of consecutive 0 bits starting from the most significant bit: 0x00000001 gives 31; 0 gives 32 | 5
x.popcount | number of 1 bits in x: 0x00000007 gives 3; 0 gives 0 | 5
x.swap_bytes | x with byte order reversed (full 4-byte endianness swap, not just adjacent pairs): 0x11223344 gives 0x44332211; 0 gives 0 | 4
x.rotate_right(n) | x's bits shifted right by n with the bits leaving the bottom wrapping to the top: 0x00000003.rotate_right(1) gives 0x80000001; 0 gives 0 | 5
