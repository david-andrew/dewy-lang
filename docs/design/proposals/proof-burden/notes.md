# Working notes (scratch)

Direction (David, mid-round): main deliverable = G gaps (everything a human reads
unambiguously), ranked prover work items with repros; then S; scripting posture only
as short comparison. Sweep corpus + ladder.

## Findings so far (master c9b655df7)
- Day 1 G items (fact through return; assert in helper as postcondition): FIXED on master (exp/d1/ret.dewy, helper.dewy pass).
- Day 2 G items (literal char domain, const comprehension length, dict coverage, remainder selector, top-level const guards): FIXED on master by ~10 commits 12-02..12-03 (exp/d2/n_*.dewy pass).
- Day 3: each of 4 asserts discharges exactly one obligation (exp/d3o_*):
  A1 lines.length>?0 -> lines[0]  : I
  A2 size=?lines.length -> lines[r] : I (square assumption)
  A3 size*size<?int64.max -> fill count : S (fill+reshape workaround; zeros<int64>(r c) exists, undiscovered) + G (lines[0].length "no known range")
  A4 row.length=?size -> row[c] : I
  $runtime_checks -> reshape(cells size size) : G nonlinear (fill(0 n*m).length = n*m) + D (help suggests $runtime_assert that can't help; caret on 2nd size)
- zeros<0|1>(..) rejected: "expected NDArray<0|1>, found NDArray<int64>" (G/S: element-type param can't be literal union) exp/d3p/z3
- zeros(size size) assigned to array<0|1 ...> -> float64 mismatch (context type should pick element type: G inference) exp/d3p/zeros
- shape through unannotated return lost: exp/d3p/ret.dewy, ret2.dewy (data.length invariant lost), z4.dewy (grid.length[0] index fails)
- nested comprehension/literal [[1 2 3] [4 5 6]] -> array<int length=[n n]> rejected (D39 open)
- multivalue return (g size) -> "found never" (bug, not proof)
- `p1 or_throw` warns "write p1(): called for its side effect" (contradicts zero-arg rule? out of scope note)
- Corpus: dogfood 01..31 all have file-level $runtime_checks; 0 runtime_assert in dogfood; ladder 2413 runtime_assert in 196 files (mostly test asserts); .get( 166/76 dogfood, 469/114 ladder; $clamp 36/24, 106/52

## Probes (probes/*.dewy) — master
PASS (prover already strong): p01 str chars len, p02 sorted len, p03 comp len, p04 is_empty guard, p05 push-then-top,
p06 two-pointer, p07 binsearch, p09 neighbor guard inline, p10 window, p11 prefix sum, p12 median, p13 tuple,
p14 reversed, p15 ragged grid w/ per-row loop, p19 fill annotated elem, p22 record Grid, p24 get default,
p25 max nonempty comp, p27 shift idx, p30 string idx, p33 rows/cols, p36, p39 index_of, p41 neg mod, p42 enumerate,
p48b clamp inline, p51 parallel comps, p54 mean, p60 zeros from lines, p61, p65b (guard in callee), p65d (refine on earlier param length),
t01 []→push, t06 recursion, t07 memo, t10, t12, t14.
FAIL:
- p08/p21 bounds via predicate helper (local lambda / top-level fn) -> G: facts through bool-returning call
- p16 nested comp → shaped annotation (A), p17 nested literal → shaped (A), p18 zeros(n n) with array<int ...> annotation (A), z3 zeros<0|1> (A)
- p20 reshape(fill(0 rows*4) rows 4) fails even with constant factor -> G (product facts; fill length = count)
- p32 int64 grid element +1 -> ambiguous (element values unknown); annotation int resolves (if A fixed)
- p40 s.find(":") result not bounded by s.length (index_of on arrays works) -> G
- p44b int64 accumulator += l.length -> counter progress axiom not applied to bounded non-constant increment -> G
- p44c int64 += parsed int64 -> I/ambiguous (default int fine)
- p48/p56 return range of helper (min/max clamp; i % n) not summarized -> G (result facts relative to args)
- p55 counter n incremented ≤ once per iteration over lines -> n ≤ lines.length -> G
- p57 same pure fn on same arg → equal lengths -> G (low)
- p58/p59: zeros<int64>(h w) with h:int param -> int→int64 narrowing for a dimension -> S/G (size args should take int, OOM semantics as zeros doc says); with int64 params: h>=0 precondition -> needs precondition inference
- p62/p63/p64 precondition inference: helper `at(g r c) => g[r c]`, `second(xs) => xs[1]`, captured lambda get(i)=>xs[i]: all call sites in bounds -> G (infer requires-clause for non-exported fns; check at call sites)
- p65/p65c: refinement can't name a shape dimension bound by an earlier param (`length=[h w]` then `r:int64<(<? h)>`) -> A
- t02 `d = []` then `d[w]=0` (string w) inferred array -> T/G (underspecified literal not resolved by uses)
- t03 `best = none` then `best = x` -> binding type not covering later writes (annotation fixes) -> T
- t08 BFS over literal adjacency: worklist element domain -> G (low; real input → S Graph type)
- t09 split of literal strings then [a b] destructure -> G low; t13 input → I, S: destructure-or-error
- t15 [xs ; ys] with xs.length =? ys.length guard (ys comp over xs) -> needs $runtime_checks -> G (stack contract) [also diagnostics audit item 4]

## More (00:02)
- TOP-LEVEL SCRIPT CLUSTER: p70 (sorted key membership), p76c (lockstep pushes), 05_life today (loop-carried shape) fail at top level, pass inside main (p70b, p76, today_main/). Same code! 03_two_lists today_main passes w/o assert.
- p71c: `loop w in p'..'.read_text.trim.split or_throw` loses "whitespace-split pieces nonempty" (p71b with bound text passes) -> facts lost through method-on-union + or_throw chain. p71d split'\n' -> pieces may be empty: I.
- p72 / 09_brackets: `ch in? pairs` doesn't give `points[ch]` for a const dict with identical keys -> G
- p75 / 04_maze today: ∀ facts from a validation loop (every row length = cols) not recorded -> G (S `stack` covers)
- a06 param shape naming captured outer binding (rows cols) -> call-site can't prove -> A; 05 orig: "unsupported refinement term 'rows'"
- a09 fill(-1 3 4): D — diagnostic about game "fill color"; S: N-d fill
- a10 zeros(3 3) into array<bool ...> -> A
- a08 result shape annotation with refined int64 params: PASS
- programs/: 12 target programs; today/ variants; 02,06,07,08,09,10,12,01,03,11 run today with workarounds; 04 still fails today (∀ rows + int64 element overflow)

## Day 3 today, zero asserts (exp/d3r/today_zeros2.dewy, today_main.dewy) — runs, p1=2 on synthetic input
size = lines.length; grid = zeros<int64>(size size); one `if row.length not=? size error"..." or_throw`; p1 param length=[n n].
- param `length=[size size]` when a top-level `size` exists -> "unsupported refinement term 'size'" (A: dim name collides with outer binding instead of binding/using it)
- D: zeros mismatch message says NDArray (internal name), no fix-it to zeros<T>
