You are helping test whether names in a programming language are self-explanatory. Answer from the names alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.

Context: Dewy is a compiled language aiming for Python-like ease and C-like speed. Function arguments are space-separated (`f(a b)`). `buf` is a byte array (`array<uint8>`), `i` is a byte offset, and `v` is a `uint32` value. On arrays, `xs.push(elem)` appends one element and `xs.extend(other)` appends another array.

For each entry in the names file named in your task, write one line to the output file named in your task:
`entry | what it does (byte order, what type it returns if any, and whether it overwrites at i or grows/appends to buf), one sentence | confidence 1-5`

Guess even when unsure. Don't revise earlier guesses after seeing later names. Write only your output file; change nothing else. Your final message: the output path.
