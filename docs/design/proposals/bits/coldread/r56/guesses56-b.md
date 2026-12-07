a >< b | swaps or contrasts a and b, so it yields a value that differs from a and b in position or sign | confidence 1
a |& b | combines a and b with OR and AND together, most likely (a | b) & b, giving a bitwise mix of both | confidence 2
a &~ b | bitwise AND of a with the bitwise NOT of b, clearing from a the bits that are set in b | confidence 4
a ~= b | approximate or tilde equality, true when a and b are close to equal, or not equal in a negated sense | confidence 2
a xor b | bitwise exclusive OR of a and b, giving 1 bits where exactly one of a and b has a 1 bit | confidence 5
a ~| b | bitwise NOR of a and b, the NOT of a OR b | confidence 3
a ^^ b | logical exclusive OR of a and b, or possibly a raised to the power of b raised again | confidence 2
a <> b | not-equal comparison, true when a and b differ | confidence 4
a ^| b | bitwise XOR combined with OR, a mixed bit operation on a and b | confidence 1
