# Cold read r62: where a member's precondition goes

Three readers with no context saw four member definitions inside `Queue<T>`, in shuffled order, with only these facts: `>?`/`<=?` compare, `:>` gives the return type, `<T>` before a parameter list makes a function generic, and bare names inside a type mean the instance's fields. They were asked what the `<…>` means, what a caller must do first, and their confidence (1–5).

| Snippet | Reader a | Reader b | Reader c |
|---|---|---|---|
| `pop = ()<length >? 0>:>T => items.pop()` | precondition, caller checks non-empty (3) | precondition (4) | precondition, "not confusable with generics" (4) |
| `pop = <length >? 0>():>T => items.pop()` | same, "placement ambiguous" (2) | "the generic position… odd", maybe a syntax error (2) | precondition, "briefly parse `length` as a type parameter" (3) |
| `skip = (n:int64)<n <=? length>:>void => …` | precondition on `n` (3) | precondition, `n` in scope (4) | "reads naturally as a where clause" (4) |
| `skip = <n <=? length>(n:int64):>void => …` | same (2) | "`n` is out of scope" (2) | first read `n` as a type parameter (2–3) |

All three read both positions as a precondition the caller must establish. The position after the parameter list was read with more confidence each time (3–4 against 2–3), and two readers named the generic-parameter reading as the trap of the leading position. Kept: after the parameter list. Dropped: before it.
