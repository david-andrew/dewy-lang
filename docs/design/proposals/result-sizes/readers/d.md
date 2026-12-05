number | guess | safety | confidence
---|---|---|---
1 | Caller supplies `rows` (from the input's length); the function picks `cols` when it returns, one value shared by every row. Result is a rows×cols int array | Guarantees a rectangular result whose rows match the input; callers don't know cols ahead of time. Says nothing about cols ≥ 1 | 4
2 | Function picks `side` (≥1) when it returns; result is side×side. `some` marks that the callee chooses it | Guarantees square and non-empty; caller learns side only from the value | 4
3 | Same shape as 2, but without `some` it's unclear who binds `side`: it reads like a caller-supplied generic, which makes no sense for a zero-argument function | Square and ≥1 if bound; ambiguous ownership could hide a mistake | 2
4 | Square result; `side` appears out of nowhere, so it's either an implicit generic (caller's) or implicitly existential | Square only; no lower bound, so an empty 0×0 grid is allowed | 2
5 | Variable declaration: the caller names `side` here and binds it from whatever read_grid returns, so later code can use `side` | Square guaranteed by the type (checked or proven at the call); no ≥1, so empty allowed | 3
6 | Function chooses `side` (≥1) at return; the `for some` clause after the type declares the existential and its bound | Square, non-empty; clearest about who supplies it | 5
7 | Same as 6 with no bound on side | Square, but may be 0×0 | 4
8 | `some` inside the length list introduces side existentially, and the second `side` reuses it; callee picks | Square; no bound, may be empty. Easy to misread `some side side` as two names | 3
