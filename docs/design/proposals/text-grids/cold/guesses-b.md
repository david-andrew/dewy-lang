PART 1
1 | Attempts to stack `rows` into a 2D array, binding `grid` to the stacked array or a returned failure value | C | 4
2 | Attempts to construct an `n`-by-`n` 2D array from `rows` and bind it to `grid` (or a returned failure value) | C | 2
3 | Stacks `rows` into a 2D array `grid`, passing any returned failure on to the enclosing caller via `or_throw` | C | 5
4 | Stacks `rows` into a 2D array `grid` with mismatch handling explicitly set to `'error'` | B | 3
5 | Casts/converts `rows` to `array<char length=[n n]>` using `as` and binds it to `grid` | B | 3
6 | Stacks `rows` into a 2D array `grid` (returning a failure value into `grid` if `stack` is fallible) | C | 2
7 | Stacks `rows` into `grid`, explicitly annotating `grid` as either `array<char length=[n n]>` or a `ShapeMismatch` failure value for local handling | C | 5
8 | Attempts to construct an `n`-by-`n` 2D array from `rows`, passing any returned failure on to the enclosing caller via `or_throw` | C | 5
9 | Declares `grid` with fixed dimensions `[n n]` and initializes it directly from `rows` without a conversion or cast | A | 4
10 | Stacks `rows` into a 2D array `grid` using a strict variant that disallows ragged rows | B | 2

PART 2
1 | (i), (ii), (iii) | 4
2 | (i) | 5
3 | (i), (ii), (iii) | 4
4 | (ii), (iii) (unclear whether jagged rows in (i) are covered) | 3
5 | (i), (ii), (iii) | 4
6 | (i) | 5

PART 3
1 | Either fails to compile (`"#..#"` is a string, not an array, needing `.chars`), or prints `[true, false, false, true]` if strings act as char arrays | maybe | n/a | 2
2 | Computes the maximum string length in `words`, or `0` if `words` is empty | no | no (answer isn't known until all elements are visited) | 4
3 | Computes whether every string in `lines` has length equal to `size` (`true`/`false`) | no | no | 4
4 | Computes a boolean array indicating for each element of `names` whether it equals `"bob"` | yes | n/a | 5
5 | Computes whether there is any integer `>= 1` that is prime and `> 1000` (returns `true` at `1009`) | no | no | 5
6 | Computes whether every string in `lines` has length equal to `size` (`true`/`false`) | maybe | no (stops early if `(loop ...)` is a lazy stream; yes if `loop` evaluates eagerly before `.all`) | 2
7 | Converts the string `"#..#"` into a 4-element `array<char>` (`["#", ".", ".", "#"]`) | yes | n/a | 5
8 | Collects `line.length =? size` for every `line` into a boolean array, then computes whether all elements are `true` | yes | yes | 5
9 | Computes the sum of `o.total` across all records `o` in `orders` | no | no (answer isn't known until all elements are visited) | 4
10 | Converts `"#..#"` to its character array, compares each char to `"#"`, and prints the resulting boolean array `[true, false, false, true]` | yes | n/a | 5
11 | Uppercases every word in `words` and joins them with `" "` into a single string | maybe | n/a | 3
12 | Prints each `line` and tests `line.length =? size`, returning `true` if all lines match `size` (stopping printing once a mismatch is found) | no | no | 4
