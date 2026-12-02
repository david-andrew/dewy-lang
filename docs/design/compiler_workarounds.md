# Compiler workarounds: candidates for first-class facilities

The compile-speed work writes some hand-shaped Dewy to get performance the
language can't yet express directly. Each entry is a pattern in the compiler's
own source that a language or library facility could replace, so that ordinary
code gets the same speed without the contortion. These are candidates to design
later, not decisions. Add an entry when a new workaround appears, with where it
was first seen. Provisional designs: [round 1](proposals/compiler-facilities/round1.md)
(entries 1–11), [round 2](proposals/compiler-facilities/round2.md) (entry 15).

| # | Workaround in the compiler source | What it's for | Candidate facility | First seen |
|---|---|---|---|---|
| 1 | An impossible condition that calls the function itself, e.g. `if b.length <? 0 {put16_slow(@b 0); return}` (about 147 sites); earlier versions used constant guards like `v <? -999999999999`, one of which fired on `INT64_MIN`; other variants are a call to an empty hook function (`fj_noinline_hook()`) and dead `<? -999999` guards around a null pointer | Makes the function recursive so the inliner leaves it out of line | A way to mark a function "never inline" (and "always inline") | 28 (`fa1165678`), 34 (`ef148c1d1`) |
| 2 | Hand-split `*_slow` / `*_fast` function pairs with the rare path moved out | Keeps hot functions small and spill-free | A "cold" or "unlikely" marking on a branch or function, with the compiler doing the outlining | 15 onward |
| 3 | Raw string-header prefix checks repeated across checker files | Avoids retain/release on a read-only look | The compiler eliding reference counting for borrowed reads | 4 (`067659410`), 13 |
| 4 | Reading array headers through raw pointers in `$unsafe` code (`(p as ptr<int64>) - 3`, checking refcount and capacity before writing in place) | An unchecked push or write when capacity and uniqueness are already known | Library calls such as "push within reserved capacity" and "is this array unique", proven safe by facts | 22 onward (`node_mk`, `put16`); batch 38 found plain `.push()` already inlines the unique-header fast path, so some hand-written pokes may be removable |
| 5 | `.ptr` raw-pointer loops in hot scanners (guarded by `tests/test_ptr_caches.py`) | Removes bounds checks and header reloads in loops | Proof-based check removal for cursor loops, or a checked slice/cursor type that compiles to a pointer walk | 2 onward |
| 6 | Bit-packing by hand: `(tn << 8) \| fv` keys, packed type flags, 13-bit tagged slots, a symbol id stored in a padding hole | Smaller hot records and fewer loads | Packed or bitfield record layouts | 2, 11, 30 |
| 7 | Generation-stamped "seen" arrays instead of clearing | O(1) reset of a visited set between walks | A library stamped-set or sparse-set type | 9 |
| 8 | Pooled scratch arrays kept in globals and reused across calls | Avoids allocation per walk | Scratch or arena allocation scoped to a pass | 9 |
| 9 | Hand-built byte lookup and jump tables (`RD_EXPR_MODE`, `PE_CONT`/`RD_CONT`) | Branch-free dispatch on a byte | Compile-time constant tables placed in read-only data, and dense `match` on bytes compiled to a table | 23, 30 |
| 10 | Runtime-gated AVX2/SSE2 scanning helpers in the runtime | Fast byte and line scanning | SIMD in the library with run-time CPU dispatch (the same gap the target-name dogfood found) | 26 (`91d56f599`) |
| 11 | Limiting a hot function to about seven locals, and hoisting globals into locals by hand | Avoids register spills | Better register allocation; nothing for the language | 21 |
| 12 | Module tables shared as `ptr<array<T>>` globals (`checker_expr.dewy:99`, `checker_literals.dewy:38`) | Avoids copy-on-write and uniqueness checks on shared tables | Per-function write summaries with the unique-global analysis, so a plain module-level array or `@` parameter is as fast | facilities round 1 |
| 13 | Hot/cold record split by hand (`NodeExt` behind `Node.op_ext`) | Keeps the hot record to one cache line | Automatic record splitting from access frequency (related to 6) | 20 (`a47d46ded`) |
| 14 | Index invariants kept by convention ("every `Node.name` indexes `names`") | Lets the checker skip bounds checks it can't prove | A field refinement tied to a table's length (related to 3 and 5) | facilities round 1 |
| 15 | Annotating hot code by hand to avoid accidental arbitrary-precision `int`: mixing `int64` (`.length`, counts) with wrapping word types, unannotated `let x = a - 1` or `if c {1} else {2}`, `min`/`max` with untyped literals, and zip loops (`loop i in [0..xs.length) and x in xs`) whose hidden counter defaults to `int`. 369 compiler functions were silently using `int` math | Keeps machine-word arithmetic in hot code | Better inference (a range bounded by an `int64` length counts in `int64`; literals adopt their partner's width), plus a diagnostic that names where a function falls back to `int` | 40 (`b579296f4`) |
| 16 | Module tables reached through global pointers (`xe_nodes`, `xl_nodes`) so standalone leaf tests can bind fake tables, instead of importing the real modules | Lets one module be tested in isolation, at the cost of an extra indirection on every hot access | A way to substitute a module or its globals in tests, without changing the production code path | 43 (`526096da5`); since 49 (`6a9804267`) release builds load through a never-reassigned global pointer directly and call bound function pointers directly, removing much of the cost but not the default-build cost or the hand plumbing |
