1 | returns "hello, stranger" for `""`, "hello, {name}" for any other string `name`; for non-string inputs, no matching overload / runtime error | `""` matches before `name:string` if ordered, or overlap | 4
2 | /home/ana/summary.txt (written) | working_dir must be defined in scope; trailing semicolon discards return value | 4
3 | /home/ana/data.csv (read) | argv[1] must exist and be accessible; read failure propagates via or_throw | 5
4 | returns 0 for 0, 1 for 1, and `fib(n-1) + fib(n-2)` for any other integer `n`; for non-int inputs or negative integers, no matching overload or infinite recursion/stack overflow | negative integers cause infinite recursion / stack overflow | 5
5 | /home/ana/input.txt (read) | relative path is resolved against current working directory /home/ana | 5
6 | returns "zero" for 0; for any input other than 0, no matching overload / runtime error | function only handles 0 and crashes on any other input | 5
7 | /home/ana/summary.txt (written) | cwd must be defined in scope; trailing semicolon discards return value | 4
8 | /home/templates/page.html (read) | relative path goes up one directory from /home/ana to /home | 5
9 | returns 0 for "." and 1 for "#"; for any other input, no matching overload / runtime error | only accepts exact strings "." and "#" | 5
10 | /home/ana/settings.toml (read) | relative path resolved against /home/ana | 5
11 | returns `a` when second argument is 0; recursively calls `gcd(b, a % b)` for `(a:int, b:int)`; for inputs no part accepts (e.g. single arg, non-ints), no matching overload / type error | parameters separated by spaces; negative numbers or non-ints may cause issues | 5
12 | /home/ana/summary.txt (written) | current_dir must be defined in scope; trailing semicolon discards return value | 4
