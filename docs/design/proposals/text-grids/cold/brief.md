You are helping test whether code in a programming language explains itself. Answer from the code alone. Do not open any files, search, or consult anything else. Guess even when unsure. Answer the parts in order and don't revise earlier answers after seeing later parts.

Context: Dewy is a compiled language aiming for Python-like ease and C-like speed, safe by default. `x:T` annotates x with type T. `array<T>` is an array of T values; `array<T length=[a b]>` is a two-dimensional array of a rows by b columns. `char` is a one-character string. Arguments are separated by spaces, not commas. Dewy has no exceptions: failures are returned as values, and `or_throw` after an expression passes a returned failure on to the caller. `=?` is equality.

PART 1. In every line, `rows` is an array of arrays of characters (one inner array per line of a text file read at run time), and `n` is an int known only at run time.

1. let grid = try_stack(rows)
2. let grid = array<char length=[n n]>(rows)
3. let grid = stack(rows) or_throw
4. let grid = stack(rows on_mismatch='error')
5. let grid = rows as array<char length=[n n]>
6. let grid = stack(rows)
7. let grid:array<char length=[n n]> | ShapeMismatch = stack(rows)
8. let grid = array<char length=[n n]>(rows) or_throw
9. let grid:array<char length=[n n]> = rows
10. let grid = strict_stack(rows)

For each line write: `number | what the line does | what happens if the rows don't all have the same length: A = the program does not compile unless the compiler can prove the lengths, B = it crashes/panics at run time, C = it returns a failure value for the caller to handle, D = something else (say what) | confidence 1-5`

PART 2. Each line converts `rows` (as in part 1) into an n-by-n grid; the comment gives the result type, where the name after `|` is the failure returned.

1. let grid = array<char length=[n n]>(rows)   # array<char length=[n n]> | WrongShape
2. let grid = array<char length=[n n]>(rows)   # array<char length=[n n]> | Ragged
3. let grid = array<char length=[n n]>(rows)   # array<char length=[n n]> | ShapeMismatch
4. let grid = array<char length=[n n]>(rows)   # array<char length=[n n]> | DimensionMismatch
5. let grid = array<char length=[n n]>(rows)   # array<char length=[n n]> | BadShape
6. let grid = array<char length=[n n]>(rows)   # array<char length=[n n]> | RaggedRows

For each line write: `number | which of these the failure name suggests it covers: (i) one row longer or shorter than the others, (ii) all rows the same length but not n, (iii) not exactly n rows | confidence 1-5`

PART 3. Now `loop x in xs body` is Dewy's for-loop, and `[loop x in xs body]` collects the body's value from every step into an array (a comprehension). `lines`, `words` and `names` are arrays of strings, `orders` an array of records with a `total` field, `size` an int, `is_prime` a function, and `1..` an unbounded range 1, 2, 3, .... Dotted operators such as `.+` and `.=?` apply element by element to arrays. `s.chars` is a string's characters.

1. printl("#..#" .=? "#")
2. max(loop w in words w.length default=0)
3. all(loop line in lines line.length =? size)
4. names .=? "bob"
5. any(loop n in 1.. is_prime(n) and n >? 1000)
6. (loop line in lines line.length =? size).all
7. "#..#" as array<char>
8. all([loop line in lines line.length =? size])
9. sum(loop o in orders o.total)
10. printl("#..#".chars .=? "#")
11. (loop w in words w.upper).join(" ")
12. all(loop line in lines { printl(line) line.length =? size })

For each line write: `number | what it computes or prints | does it build an array in memory (yes/no/maybe) | does the loop body keep running after the answer is known (for lines with all/any/max/sum), or n/a | confidence 1-5`

Reply with the three parts' lines only, under headings PART 1, PART 2, PART 3.
