# Today-variants, run by the coordinator (master 6be2b72d0, this desktop)

| File | Result |
|---|---|
| 01-day03-grid.today | `8` after fixing the writer's `0..n` (inclusive) to `[0..n)` |
| 04-pgm-reshape.today | `60`: a `w*h not=? pixels.length` guard proves `reshape` with run-time dimensions today |
| 06-tuple-from-split.today | `101` after replacing the removed `to_int` with `int` |
| 08-constant-game-map.today | error: "cannot prove ... the comprehension produces 3 rows" for `[loop row in MAP.split ...]` over a constant text: constant `split` isn't folded into a row count (prover gap, outside this round) |

Also checked (probe/y1.dewy): unbound dimension names in a result type already work:
`load = (lines:array<string>):> array<bool length=[h w]> | error => ...` compiles and runs. So a
grid loader's signature needs no new `_` spelling; the report's issue 1/change 5 applies only to the
type call written inside an expression, which H covers (`stack(rows) or_throw`).
