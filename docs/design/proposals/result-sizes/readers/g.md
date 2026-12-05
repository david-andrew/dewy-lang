number | guess | safety | confidence
1 | Function returning a 2-D int array; height and width are fixed by the function body when it runs (existentially chosen), caller learns they exist and may bind them. | Guarantees a rectangular shape; leaves sizes unknown (could be 0). | 4
2 | Returns an N-D array: any number of leading batch axes, then two equal "side" axes; `some` marks each size as chosen by the callee at run time. | Guarantees last two axes equal and rank ≥2; sizes unconstrained (maybe 0); batch rank unknown. | 3
3 | Caller declares grid as square side×side; `side` bound by this declaration from the returned value (or must already exist and match). | Guarantees square; if read_grid's result isn't provably square, compile error or runtime check — unclear which. | 3
4 | Returns a square grid whose side is chosen by the callee, guaranteed positive. | Guarantees square and non-empty, so grid[0][0] safe; side only known at run time. | 4
5 | Binds side to the length of axis 0 of grid. | Safe read; no guarantee about other axes unless grid's type says so. | 4
6 | Returns a square positive-side grid or an error value; `for some` scopes over the whole result, side meaningful only on success. | Caller must handle error before indexing; success path non-empty and square. | 4
7 | Returns array with variadic batch axes then square side×side; callee picks batch shape and side. | Square trailing axes guaranteed; side may be 0 (no PositiveInt). | 4
8 | Inline form: first axis introduces side (positive) via `some`, second axis reuses it; same meaning as line 4. | Square, non-empty. | 3
9 | Same as line 1 with two separate `for some` clauses; height and width independently chosen by callee. | Rectangular; dims may be zero. | 4
10 | Like line 6 but binding placed after the union; ambiguous whether `| error` belongs to the type or to the PositiveInt constraint (side:PositiveInt | error?). Likely intended as square grid or error. | Probably same as 6; parse ambiguity is the risk. | 2
