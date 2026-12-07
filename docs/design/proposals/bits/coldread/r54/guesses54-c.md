x.reverse_bytes | Returns the four bytes of x in reverse order, so 0x12345678 becomes 0x78563412. | 5
x.count_ones | Returns the number of 1 bits in x, so 0x0000000B gives 3 and 0 gives 0. | 5
x.leading_zeros | Returns the number of consecutive zero bits from the most significant end, so 0x0000000B gives 28 and 0 gives 32. | 5
x.rotate_left(n) | Returns x with its bits rotated left by n places, wrapping the most significant bits around to the least significant end, so 0x80000001 rotated left by 1 gives 0x00000003. | 5
x.swap_bytes | Returns x with the order of its four bytes reversed, so 0x12345678 becomes 0x78563412. | 4
x.trailing_zeros | Returns the number of consecutive zero bits from the least significant end, so 0x00000028 gives 3 and 0 gives 32. | 5
x.popcount | Returns the number of set bits, so 0x0000000B gives 3 and 0 gives 0. | 5
x.byte_swap | Returns x with its byte order reversed, so 0x12345678 becomes 0x78563412. | 5
x.rotate_right(n) | Returns x with its bits rotated right by n places, wrapping the least significant bits around to the most significant end, so 0x80000001 rotated right by 1 gives 0xC0000000. | 5
x.bit_count | Returns the number of 1 bits in x, so 0x0000000B gives 3 and 0 gives 0. | 4
