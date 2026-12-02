# Cold read 4: one-off errors (D57 Q1)

Three readers with no context got the seven forms below, shuffled, and said what
each builds, whether it leaves the function, what a caller can do with it, and
what `main` prints.

| Form | Read correctly | Confidence | Notes |
|---|---|---|---|
| `return error"only {n} values"` | 3/3 | 4, 5, 5 | |
| `return error"only {n} values" & [found=n]` | 3/3 | 4, 4, 5 | two readers asked whether `&` binds after `error"…"` |
| `return error & [message="only {n} values" found=n]` | 3/3 | 3, 3, 4 | one reader thought plain `"…"` doesn't interpolate; one was surprised that `&` joins a type and a record value |
| `return NotEnough["few"] & [found=n]` | 3/3 | 3, 4, 5 | readers asked whether it is still a `NotEnough`: it is |
| `e:error => return e & [file=name]` | 3/3 | 3, 3, 5 | readers asked whether `e`'s own kind survives: it does |
| `if r is? error & [found:int] { … }` | 3/3 | 4, 4, 5 | |
| `return error"usage: tool FILE" & [exit_code=2]` | 3/3 | 3, 3, 4 | all three expected exit code 2; two weren't sure `main` honours it |
