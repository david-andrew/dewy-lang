line | guess | safety | confidence
---|---|---|---
1 | Returns a square n×n array; `?n` introduces a size the function body decides at runtime (existential), constrained n ≥ 0; caller learns n from the result | Promises shape (square, non-negative); body-chosen size | 4
2 | Takes an h×w array, returns h×n; h, w bound from the argument at call time; n unbound here — likely chosen by the body (or implicit/caller-generic, unclear) | Promises rows preserved; n ambiguous → slightly weaker | 3
3 | Square n×n; `let n` declares n as a fresh size fixed by the body when it runs, then reused | Promises square shape | 3
4 | Same as 1 without the ≥0 constraint: body supplies n at runtime, result square | Promises square shape | 4
5 | Generic over n: the caller (or inference at the call site) supplies n at compile time; returns n×n | Promises square of caller-chosen size; body must honor it (strong) | 4
6 | Returns any number of leading batch axes then a square n×n trailing pair; batch dims and n set by body | Promises trailing square only; leading rank open (weaker) | 3
7 | Binds g to load()'s result, asserting it is square k×k; k introduced at the binding, learned from the value at runtime (checked or proven) | Asserts/checks squareness; may insert a runtime check | 3
8 | Like 1 but without `?`: n declared inline with type int ≥0; probably still body-supplied, or maybe implicit generic param | Promises square, n ≥ 0 | 2
9 | Square n×n with n free: ambiguous — either implicit generic (caller/inference supplies n) or body decides; could be an error for unbound n | Promises square; who owns n unclear | 2
