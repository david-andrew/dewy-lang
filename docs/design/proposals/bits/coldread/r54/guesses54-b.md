x.swap_bytes | returns x with its four bytes in reversed order, so 0x12345678 becomes 0x78563412 and x = 0 gives 0 | confidence 5
x.popcount | returns the number of 1 bits in x, so 0x000000F0 gives 4 and x = 0 gives 0 | confidence 5
x.rotate_right(n) | returns x with its bits shifted right by n positions, with the bits falling off the low end wrapping to the top, so 0x00000001 with n = 1 gives 0x80000000 and x = 0 gives 0 | confidence 4
x.leading_zeros | returns the count of 0 bits above the highest 1 bit, so 0x00000100 gives 23 and x = 0 gives 32 | confidence 5
x.bit_count | returns the number of 1 bits in x, so 0x000000F0 gives 4 and x = 0 gives 0 | confidence 4
x.trailing_zeros | returns the count of 0 bits below the lowest 1 bit, so 0x00000100 gives 8 and x = 0 gives 32 | confidence 5
x.byte_swap | returns x with its four bytes in reversed order, so 0x12345678 becomes 0x78563412 and x = 0 gives 0 | confidence 4
x.rotate_left(n) | returns x with its bits shifted left by n positions, with the bits falling off the top wrapping to the bottom, so 0x80000000 with n = 1 gives 0x00000001 and x = 0 gives 0 | confidence 4
x.count_ones | returns the number of 1 bits in x, so 0x000000F0 gives 4 and x = 0 gives 0 | confidence 5
x.reverse_bytes | returns x with its bytes in reversed order, so 0x12345678 becomes 0x78563412 and x = 0 gives 0, though it could also mean reversing all 32 bits | confidence 3
