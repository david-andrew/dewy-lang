You are helping test whether names in a programming language are self-explanatory. Answer from the names alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.

Context: Dewy is a compiled language aiming for Python-like ease and C-like speed. File paths have type `Path` (written `p"sales.csv"`, distinct from `string`). Records are typed structs like `Sale:type = [name:string price:float64]`. Collections are `array<T>` and `dict<K V>`, and lazy sequences are `generator<T>`. Calls that can fail return their result or an error value. In the calls below, `x` is the input to read, and `sales` is `array<Sale>`.

For each call in the names file named in your task, write one line to the output file named in your task:
`call | what it does and what it returns (eager array, lazy generator, string, or file write), one sentence | whether x reads as CSV text, a file Path, or either (write n/a for writes) | confidence 1-5`

Guess even when unsure. Don't revise earlier guesses after seeing later names. Write only your output file; change nothing else. Your final message: the output path.
