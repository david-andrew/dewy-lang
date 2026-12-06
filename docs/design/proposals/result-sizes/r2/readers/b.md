1. `decode` (line 1)
   - Header: a generic function over `dims: array<int64>`, taking `data: array<uint8>`, returning `array<uint8>` whose length is the dims, or an `error`.
   - Name denotes: a function (the `=` plus `<...>(...)` shape).
   - Value comes from: `data` and `dims`, supplied at call time.
   - Guarantee/safety: can fail with `error`; output shape should follow `dims`.
   - Confidence: 3/5.

2. `corner` (line 2)
   - Header: a generic function over `T` and `n: int`, taking a square `grid` of `T` (`n` by `n`) and a `fallback: T`, returning `T`.
   - Name denotes: a function.
   - Value comes from: a grid element or the `fallback`, at call time.
   - Guarantee/safety: always returns a `T`, no error type; probably picks a corner cell and uses the fallback when it can't.
   - Confidence: 3/5.

3. `read_grid` (line 3)
   - Header: a function with no arguments, whose type parameter `side` is an int constrained to `>= 1`, returning a square `int` array or `error`.
   - Name denotes: a function.
   - Value comes from: unclear; probably input read at call time, since no arguments are passed.
   - Guarantee/safety: the constraint on `side` is enforced by the type; `error` can occur.
   - Confidence: 2/5.

4. `copy_square` (line 4)
   - Header: a generic function over `T` and `n: int`, taking a square `grid` of `T` and returning a new square `grid` of the same size.
   - Name denotes: a function.
   - Value comes from: the argument, copied at call time.
   - Guarantee/safety: no error type; the output has the same shape as the input.
   - Confidence: 4/5.

5. `read_grid` (line 5)
   - Header: a function with no arguments, taking `side` of named type `PositiveInt`, returning a square `int` array or `error`.
   - Name denotes: a function; `PositiveInt` probably names a type alias for a positive int.
   - Value comes from: unclear; probably input read at call time.
   - Guarantee/safety: positivity presumably comes from the named type; `error` can occur.
   - Note: this name is already used on line 3 in the same file, so the two declarations clash or one shadows the other; I can't tell which the reader expects.
   - Confidence: 2/5.
