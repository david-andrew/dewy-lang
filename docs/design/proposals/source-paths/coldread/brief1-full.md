You are helping test whether code in a programming language explains itself. Answer from the code alone. Open no files and consult nothing beyond this message.

Context: Dewy is a compiled language aiming for Python-like ease and C-like speed. `x:T` annotates x with type T. `(params) => body` is a function. Arguments and parameters are separated by spaces, not commas. `f & g` joins two function literals into one overloaded function. `or_throw` passes a failure up to the caller; a trailing `;` discards a value. `"{x}"` interpolates x into a string.

Every snippet is a line in the file /home/ana/proj/tools/report.dewy. Ana runs it from her home folder: `cd /home/ana && dewy proj/tools/report.dewy data.csv`, so `argv[1]` is "data.csv".

The snippets, one per line:

1. `greet = (("") => "hello, stranger") & ((name:string) => "hello, {name}")`
2. `p"{working_dir}/summary.txt".write_text(report) or_throw;`
3. `let rows = p(argv[1]).read_text or_throw`
4. `fib = ((0) => 0) & ((1) => 1) & ((n:int) => fib(n - 1) + fib(n - 2))`
5. `let text = p"input.txt".read_text or_throw`
6. `describe = (0) => "zero"`
7. `p"{cwd}/summary.txt".write_text(report) or_throw;`
8. `let template = p"../templates/page.html".read_text or_throw`
9. `cell = ((".") => 0) & (("#") => 1)`
10. `let cfg = p("settings.toml").read_text or_throw`
11. `gcd = ((a 0) => a) & ((a:int b:int) => gcd(b a % b))`
12. `p"{current_dir}/summary.txt".write_text(report) or_throw;`

For each line write one line of answer, in this form:
`line number | for a path: the absolute file it reads or writes; for a function: what it returns for each kind of input, and what happens for an input no part accepts | anything a programmer must watch out for | confidence 1-5`

Guess even when unsure. Don't revise earlier guesses after seeing later lines. Reply with your answer lines only.
