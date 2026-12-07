You are helping test whether operators and calls in a programming language explain themselves. Answer from the expressions alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.

Context: Dewy is a compiled language aiming for Python-like ease and C-like speed. Comparisons end with `?` (`=?`, `>=?`, `<=?`). A leading dot on an operator broadcasts element by element (`.+`, `.*`, `.>=?`, `.<=?`). `and`, `or`, `xor`, `not` are logical operators on `bool` and bitwise on integers; `&`, `|`, `~` are the same operators at tighter precedence (above comparisons). Arrays are not truthy (`if xs` is a type error). `xs.length` is the element count (or `[rows cols]` for 2-D).

In every snippet: `xs` is a 1-D array of numbers, `img` is a 2-D array of numbers, `m1` and `m2` are same-shape arrays of `bool`, `flags` is an array of `uint32`, and `lo`, `hi`, `bit` are scalars.

For each line in the names file named in your task, write one line to the output file named in your task:
`expression | what it means and what it returns (or whether it looks like an error / precedence bug), one sentence | anything a programmer might misread or watch out for | confidence 1-5`

Guess even when unsure. Don't revise earlier guesses after seeing later lines. Write only your output file; change nothing else. Your final message: the output path.
