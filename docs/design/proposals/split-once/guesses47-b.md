cut | Returns the part of s before the separator, "a", possibly alongside the rest "b,c" as a group. | Likely returns s unchanged (with an empty remainder) or an error; unsure. | 2
split_first | Returns a group of two values: the text before the first separator "a" and the rest "b,c". | Returns an error (or the whole string and an empty rest). | 3
partition | Returns a group of three values: "a", the separator ",", and the rest "b,c" (Python-style). | Returns the whole string "a,b,c" followed by two empty strings. | 4
split_at_first | Returns a group of two values: "a" and "b,c", split at the first separator. | Returns an error, since the split failed. | 3
split_pair | Returns exactly two values, "a" and "b,c" (or possibly an error if there are more than two parts). | Returns an error because it cannot form a pair. | 2
split_once | Returns a group of two values, "a" and "b,c", splitting only at the first separator (Rust-style). | Returns an error (or none), as the split could not happen. | 4
split2 | Returns a group of two values, "a" and "b,c", splitting into at most 2 pieces. | Returns the whole string and an empty second piece, or an error. | 2
