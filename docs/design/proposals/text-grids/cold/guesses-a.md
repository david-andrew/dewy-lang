PART 1
1 | attempts to stack `rows` into a 2D array without propagating failure | C | 4
2 | constructs an `n`-by-`n` 2D char array from `rows` without `or_throw` (binding `grid` to the result or failure union) | C | 3
3 | stacks `rows` into a 2D array and propagates any failure to the caller via `or_throw` | C | 5
4 | stacks `rows` into a 2D array with `on_mismatch='error'` | B | 3
5 | casts/converts `rows` to `array<char length=[n n]>` using `as` | B | 2
6 | stacks `rows` into a 2D array, leaving any returned failure in `grid` | C | 4
7 | stacks `rows` into `grid`, explicitly typed as `array<char length=[n n]> | ShapeMismatch` | C | 5
8 | constructs an `n`-by-`n` 2D char array from `rows` and propagates any failure via `or_throw` | C | 5
9 | directly assigns `rows` (dynamic lengths) to `grid` typed as fixed `array<char length=[n n]>` | A | 4
10 | strictly stacks `rows` into a 2D array without allowing mismatched lengths | B | 2

PART 2
1 | (i), (ii), (iii) | 4
2 | (i) | 5
3 | (i), (ii), (iii) | 4
4 | (ii), (iii) | 4
5 | (i), (ii), (iii) | 4
6 | (i) | 5

PART 3
1 | compares `"#..#"` element-wise to `"#"` and prints `[true, false, false, true]` (or fails to compile if `.=?` rejects strings and requires `.chars`) | maybe | n/a | 2
2 | computes the maximum string length in `words`, or `0` if `words` is empty | no | no (answer only known at the end) | 4
3 | computes whether every `line` in `lines` has length equal to `size` | no | no | 4
4 | computes a boolean array indicating which elements of `names` equal `"bob"` | yes | n/a | 5
5 | computes whether there is any integer `n >= 1` that is prime and greater than `1000` | no | no | 5
6 | computes whether every `line` in `lines` has length equal to `size` | no | no | 3
7 | converts the string `"#..#"` into an `array<char>` of its 4 characters | yes | n/a | 4
8 | builds a boolean array of `line.length =? size` for all `lines`, then computes whether all are true | yes | yes | 5
9 | computes the sum of `o.total` over all `o` in `orders` | no | no (answer only known at the end) | 5
10 | extracts the characters of `"#..#"` (`['#', '.', '.', '#']`), compares each to `"#"`, and prints the resulting boolean array | yes | n/a | 4
11 | uppercases each `w` in `words` and joins them with `" "` into a string | no | n/a | 3
12 | prints each `line` and computes whether every `line` in `lines` has length equal to `size`, stopping on the first mismatch | no | no | 4
