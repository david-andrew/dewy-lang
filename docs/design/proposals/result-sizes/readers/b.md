line | guess | safety | confidence
--- | --- | --- | ---
1 | A zero-argument `load` returning an int array whose length is some `n`, constrained to be non-negative. `n` is not bound in the signature, so its value is presumably fixed by whoever calls `load` (or inferred at the call site). | Promises the length is non-negative. | 2
2 | A zero-argument `load` returning an int array whose shape is a spread of a `batch` value, with `n` repeated. Unclear where `batch` and `n` come from; likely from an outer scope. | Unclear; could promise a square shape, or could weaken it. | 1
3 | `load` takes an int `n` from its caller and returns a square `n` by `n` int array. Caller supplies `n` on each call. | Promises the result is square, with its size fixed by the argument. | 4
4 | Like line 1, but the length is an optional or unknown `n` with a non-negative bound. The `?` likely means a nullable or unknown bound. | Non-negative length promised; the `?` may weaken the exact size. | 2
5 | `load` returns a square `n` by `n` int array with no parameter, so `n` is free and presumably supplied from an enclosing scope or the caller's context. | Promises square shape, but the size is not checked here. | 2
6 | `load` returns an array whose length is `let n n`, a local binding written inside a type. Probably a stray or experimental form, unclear what it means. | Unknown. | 1
7 | `crop` takes an `h` by `w` int array and returns an `h` by `n` int array. Keeps the row count and changes the column count; `n` is supplied by the caller or elsewhere, not visible here. | Promises the row count is preserved. | 3
8 | A local `g` declared as a `k` by `k` int array and initialised by calling `load()`. `k` comes from `load`'s result shape at this call, so the value is fixed at the moment of the call. | Promises `g` is square; the match between `k` and `load`'s shape is checked at this line. | 2
9 | A zero-argument `load` returning an array with an optional or unknown leading length `?n` and trailing length `n`. Like line 2 and 4 but with a `?` on the leading dimension. | Weakens: the leading size may be unknown. | 2
10 | Blank line, no snippet. | None. | 5
