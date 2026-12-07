.not m1 | Negates each boolean in m1 and returns a boolean array of the same shape. | The dot may look like member access but indicates broadcasting. | confidence 5
m1 .and m2 | Computes elementwise logical AND and returns a same-shape boolean array. | Both arrays must have matching shapes. | confidence 5
not m1 | Looks like a type error because plain not accepts a bool or integer rather than an array. | A programmer may expect implicit elementwise negation. | confidence 4
m1.count | Likely returns the number of true elements in m1 as an integer. | It could instead mean total element count or an uncalled method; length already supplies total size. | confidence 3
.~flags .& bit | Complements each uint32 flag then bitwise-ANDs each result with bit, returning an integer array. | Complement happens before masking; this does not necessarily return booleans. | confidence 5
count(m1) | Likely counts true elements and returns an integer. | Count could plausibly mean array length rather than number of true values. | confidence 3
flags .& bit .=? 0 | Tests whether each flag has none of the bits in bit set and returns a boolean array. | Tight bitwise precedence makes this compare the masked flags to zero. | confidence 5
img .>=? lo and img .<=? hi | Looks like a type error because scalar and is applied to two boolean arrays. | It visually resembles an elementwise inclusive range test, but needs broadcasting on and. | confidence 4
img .>=? lo .& img .<=? hi | Looks like a precedence bug because the tight .& combines lo and img before the comparisons. | A programmer may mistake it for the elementwise conjunction of two range comparisons. | confidence 5
m1 and m2 | Looks like a type error because plain and does not accept boolean arrays. | It could be mistaken for elementwise conjunction or an implicit reduction. | confidence 4
m1 .xor m2 | Returns a same-shape boolean array that is true where exactly one input is true. | XOR differs from inclusive OR when both inputs are true. | confidence 5
m1.count(true) | Counts occurrences of true in m1 and returns an integer. | The explicit argument makes the value being counted clearer than a bare count. | confidence 5
count(xs .>=? lo) | Likely returns the number of xs elements greater than or equal to lo. | This relies on count counting true values rather than all elements of the comparison array. | confidence 4
img .>=? lo .and img .<=? hi | Returns a boolean image marking elements inclusively between lo and hi. | This assumes broadcast and retains the logical operator's lower precedence than comparisons. | confidence 5
