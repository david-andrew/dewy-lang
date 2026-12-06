You are helping test whether names in a programming language are self-explanatory. Answer from the names alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.

Context: Dewy is a compiled language aiming for Python-like ease and C-like speed. Each name below is a method on a text value `s`, called with one separator argument, e.g. `s.NAME(",")`. A function can return several values as a group, unpacked like `(a b) = f()`, and a call that can fail returns its result or an error, which `or_throw` passes on to the caller.

For each name in the names file named in your task, write one line to the output file named in your task:
`name | what it returns for s = "a,b,c" and separator ",", one sentence | what happens when the separator isn't in s | confidence 1-5`

Guess even when unsure. Don't revise earlier guesses after seeing later names. Write only your output file; change nothing else. Your final message: the output path.
