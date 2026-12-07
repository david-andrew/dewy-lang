You are helping test whether names and keyword options in a programming language are self-explanatory. Answer from the names alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.

Context: Dewy is a compiled language with named keyword arguments (`f(x key=val)`). `p"data.csv"` is a file `Path`, `text` is a `string` holding CSV text, `Sale:type = [name:string price:float64]`, and `csv.dicts(...)` returns `array<dict<string string>>`.

For each call in the names file named in your task, write one line to the output file named in your task:
`call | what it does — specifically, whether the first line of input is treated as data or as a header row (or for csv.read, what input it reads) | any ambiguity you see (or "none") | confidence 1-5`

Guess even when unsure. Don't revise earlier guesses after seeing later names. Write only your output file; change nothing else. Your final message: the output path.
