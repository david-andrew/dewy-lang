number | guess | safety | confidence
--- | --- | --- | ---
1 | `read_grid` takes no arguments and returns a square int array; `side` is an existential chosen by the function, so the caller learns the size from the result. | Unclear whether the caller can use `side` in later lengths without unpacking it; nothing states a minimum size, so a zero-size grid looks possible. | 2
2 | Same as 1, but `side` is an int refined to at least 1 in the `for some` clause. | Guarantees a non-empty grid. Who checks the refinement at the call site is not shown. | 3
3 | Same as 1, with the refinement written inside the `some` binder instead of after `for some`. | Same guarantee as 2 if the placement is accepted; the two spellings of the bound may not mean the same thing. | 2
4 | Same as 1, with `for some side` and no refinement. | Size is existential with no lower bound, so an empty grid is allowed. | 3
5 | `read_grid` returns a square int array with `side` used but never bound. | `side` has no binding, so this is probably a compile error or an implicit binder whose rule is unstated. Nothing is guaranteed. | 2
6 | `widths` takes an array of strings with length `rows` and returns an int array of length `[rows cols]` for some `cols`. | Ties the result's row count to the input's length; the column count is hidden. Nothing says what happens when a line is empty or ragged. | 3
7 | A `let` binds `grid` with type `array<int length=[side side]>` from a call to `read_grid()`, with no `for some` at the call site. | `side` is free here, so the caller needs it in scope or the binding fails. Unclear whether the type checker infers it from the call. | 2
8 | `read_grid` returns a square int array whose `side` is refined to at least 1 in the bracket form. | Refinement is on the length binder directly, so it reads as a non-empty guarantee; whether it applies to the result or only the size is unstated. | 3
9 | Blank line; no content to read. | n/a | 5
