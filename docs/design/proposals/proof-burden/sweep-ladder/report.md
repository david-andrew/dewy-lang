# Ladder sweep: prover and inference gaps

This pass was read-only: I could not run commands, so every repro below is **unverified**. Obligation sites come from the `dewy check --obligations` output the coordinator supplied (22 of the 43 `$runtime_checks` files listed obligations). I read 26 more ladder programs for asserts and workarounds.

Buckets: G = prover gap, A = annotation present but did not flow, I = input fact, S = surface or library gap, D = diagnostic problem.

## Counts (obligation sites, primary bucket)

| Bucket | Sites | Notes |
|---|---|---|
| G | 45 | 101_ml_training 18, 108 8, 96 6, 102 3, 104 3, 11c 2, 25 2, 39c 1, 87 1, 99 1 |
| A | 4 | 101 Activations `n` |
| S | 3 | `find` result bound (107 ×2), regex literal group count (110) |
| I | 46 | 24 of these are the int64 word-rational "core" twins 86/88 (overflow is real); others are unannotated params or input |
| D | 0 | |
| intentional | 5 | 71 (2), 72 (1), 85 (2) |

- **About 21 of the 43 `$runtime_checks` files produced no obligations at all.** Their opt-in looks removable. The coordinator should confirm.
- Ambiguous items and whether an annotation resolves them:
  - Untyped NDArray params in 08c/39c: yes. The design twins with `length=[m n]` prove.
  - Unrefined record fields (`Sample.label`, `Rat.d`, `Token`, `Transfer`): yes, a field refinement resolves them (Token/Transfer need cross-record ties that can't be expressed).
  - Element domains (57): yes, `array<int64<(<? n)>>` as in 155/165.
  - Record `Change` lo/hi (185 `$clamp`s): no; that needs a cross-record tie.

## Sampled `$runtime_assert`s

- **Fact-establishing: 13.**
  - 57_astar: 18, 26, 83
  - 08_matrix_ops design: 5
  - 05_dijkstra: 13
  - 25_parallel_map: 22
  - 96 chacha: 125, 131
  - 96 design: 275
  - 86c: 24, 88c: 24 (gcd > 0)
  - 99 parser: 172, 291 (record invariants, I)
- **Contract checks: 3** (86/88: 17, 86: 43).
- **Test asserts: about 230** across 26 files. Examples: 01 (6), 57 (9), 08 (10), 39 (15), 68 (23), 71 (22), 86 (30), 88 (40), 87 (20), 45 (10).

## Site table

| File:line | Obligation / workaround | Bucket | Missing reasoning |
|---|---|---|---|
| 101 design:82:16, 83:16, 85:13, 85:51, 86:13, 86:54, 87:13, 87:53 (+ parts of 08c:5, 39c:8, 11, 13, 28, 33) | `X.data.length matches shape` | G1 | The NDArray representation invariant (data.length = product of the shape) is re-asked after every op instead of being a type invariant |
| 101:81:14, 82:15, 83:15, 146:25 (+ parts of 85–87, 147) | broadcast axis 0 / `transpose(x).length[1] =? dz1.length[0]` | A2 | `Activations:type = [h1:…length=[n HIDDEN]> …]`: `n` is free, so fields aren't tied to each other or to `forward`'s `x` rows |
| 101:147, 174, 175 ×2; 161 (guess) | `predict(..).length`, `r <? y.length[0]`, `guess <? counts.length[1]` | G3 | `predict` is declared `:>array<int64>`; its comprehension length n and element range [0, classes) are dropped |
| 101:143, 144 | slice index array within `x.length[0]` | G3/G7 | `shuffled` returns a permutation of [0..n); the element domain is lost through `:>array<int64>` |
| 96 design:260, 261, 301 | `rng.next(32).length =? 32`, `sha256(..).length =? 32` | G3 | Dependent or constant result length not exported |
| 96 design:275 (assert) | `keys.length =? 44` | G3 | `hkdf`: the loop exits with `okm.length >= length`, then `truncate(length)` gives exactly `length` |
| 25:20:36 (core+design) | `n+1` fits int64 | G3 | `work` sums 1000 terms in [0, 96]; the result range is lost through `:>int64` |
| 87:52:26 | `numerator+1` nonzero | G3 | `factorial` result ≥ 1 is lost through `:>int` |
| 99 parser:182:17 | lower bound of `i = opening+width` | G3 (likely) | `quote_width` result ≥ 0 |
| 108:76–79:40, 94:25, 112:18, 115:33, 116:32 | index upper bound | G4 | `names` is a 6-literal and `accounts = [loop _ in names …]`; the facts vanish after `concurrent {spawn…}` / `parallel` blocks; `shares` is a comprehension over [0..4) |
| 102:124:53 | `balances[name]` key in dict | G5 | Keys of `shares(people …)` equal `people` (loop insertion, through return), then copied into `balances` |
| 104:88 ×3 | `chances[7]`, `[2]`, `[10]` key in dict | G5 | `dice` inserts keys a+b for a, b in 1..6, so keys are {2..12} |
| 102:59, 60 | `owed[debtor]` key | G6 | Sentinel: `debtor ≠ ""` implies it was assigned from a key of `owed` |
| 05:13 (assert) | `u <? dist.length` | G6 | `u` is either −1 or a loop index of `dist`; after `if u <? 0 break` it is in range |
| 57:18, 26, 83 (asserts) | node in range | G7 | Arrays written only with in-range values or −1 (`open` entries, `parent`, returned `path`). An element-refinement annotation resolves this |
| 101:44:12 | reshape dims multiply to the element count ("unsupported symbolic op") | G12 | `[0..rows*cols)` length vs `reshape(.. rows cols)`: symbolic product. 138:41 passes with constant W, H |
| 101:155:76 | slice fits rank, `value.length[1] =? 2` | G | Shape of a 2-D slice `tx[[b..b+BATCH) [..]]` (columns from tx's type). Part I: last batch |
| 101:155:83 | `b+BATCH` fits int64 | G16 | `b < test.length`; array lengths leave ample int64 headroom |
| 112:104, 108 (guards) | `if log.rejected <? max_lines` | G15 | Relational counter: rejected ≤ lines ≤ max_lines |
| 96 sha2:174:43 | `counter ≤ 255` for uint8 | G15 | Trip count bounded by `length ≤ 255*DIGEST` and 32 bytes per iteration (deep) |
| 96 chacha:149:12 | `out.length =? 32` | G9 | 2×4 nested constant loops × 4 pushes. Single constant-loop pushes do work (45:48) |
| 96 channel:66:12 | `n.length =? 12` | G9 | `store64(@n …)` appends 8; no length summary for a callee on an `@place` |
| 96 chacha:131 (assert) | `k.length =? 32` | A | `key as array<uint8>` with `key:Key` (length 32): the cast drops the length |
| 11c:32:14, 32:37 | `.height` within int64 | G8 | `$runtime_assert(result.height =? 20.0)` at line 20 is not used as a fact (the local `duration` passes) |
| 39c:13:55 | `transpose(m).length[1] =? m.length[0]` | G | A library shape identity that holds for unknown shapes |
| 107:33, 77; dodges 186:17, 177:192 | slice upper bound; guards `hi >? 15` | S | `find` result ≤ receiver length (16 for HEX) is not in the signature |
| 110:27:21 | unpack exactly 2 from `m.groups` | S | A const literal regex with 2 groups gives `Match.groups` of unknown length |
| 186:16, 177:191 (`.get(i+1) ?? return none`) | dodge | G11 | Even length plus `i in [0, 2..len)` means `i+1 < len` |
| 45:23, 31 (redundant guards) | dodge | G14 | Facts implied by a true `valid(p h)` (bool helper) aren't available; only `$proof` calls export facts |
| 155:59, 139 (`min(255 …)`), 155:68 (`.get(cy*w+cx) ?? 0`) | dodge | G12 | `v ≤ top ⇒ (v*255+top//2)//top ≤ 255`; v in [min, max]; `cy<h, cx<w ⇒ cy*w+cx < w*h` (the last also needs an Image pixels/width×height tie: A) |
| 155:117, 118, 208; 177:45, 57; 101 data:58 | dodge `.get ?? 0` / guards | G3 | `histogram` declared `:>array<int>` hides `fill(0 256)`; `hash3`/`below` hide `% n` ranges |
| 155:209 | `busiest[$clamp ..3)` | G | Length of `[loop v in [0..256) v].sorted(...)` = 256 |
| 101 data:56 | `if j >=? order.length continue` | G | `order = [loop i in [0..n) i]`, so length is n and j < n |
| 155:84 | `min(255 …)` | G15 | Loop sum of area terms each ≤ 255 (deep) |
| 138:41 | `reshape([loop _ in [0..H*W) false] H W)` | A13 | `let walls:array<bool length=[H W]> = …` can't just say `fill`/`zeros`/a nested comprehension |
| 186:149, 188:150, 185:122, 177:200 | `argv[$clamp 1..]` | S | argv always contains the program name; its type could carry length ≥ 1 |
| 177:63 (`text.get(candidate+length)`) | dodge | G? | Linear: `at-candidate ≥ 1` and `at+length < len` imply `candidate+length < len` (unverified; may already prove) |
| 186:137 `w[$clamp 2..]` after `w.length <? 2 return` | dodge | ? | Probably redundant; try deleting it |
| 155:30, 138:144 `split(..).get(0) ?? ""` | dodge | redundant | Split's first element is already proven (177:204, 211; 188:19 index `[0]` directly) |
| 149:82–83 comment, `max(context 0)` | workaround | redundant | The author typed the params `context:int64`; using `Context` would remove it (155 shows argparse refinements do flow) |
| 101:14–15 comment | "tensor shape checks are not yet the caller's obligations: lib/std/nd.jo panics" | G1/A2 | The module-wide `$runtime_checks` reason |

Other sites are I: 102:24, 36 ×2, 127; 107:86; 108:10, 18 (×5); 11d:5; 31:5 (×2); 86c/88c overflow (23) and 86:38 (`Rat.d`, field refinement resolves); 99:289, 292 (Token fields); 101:37 (`Sample.label`, field refinement resolves); 08c, 39c untyped NDArray params (5).

## Distinct G/A gaps, ranked by site count (obligations plus dodges)

1. **G3: a declared result type hides the body's facts** (length, range, element domain), about 22 sites. Repros: `r01_result_length`, `r02_result_range`, `r03_result_dependent_length`. A human reads `predict` returning a comprehension over [0..n), or `fill(0 256)`, directly in the body. If it should not leak across modules, at least same-module or non-exported functions could export their result facts.
2. **G1: NDArray data/shape invariant re-asked**, about 15. Repro: `r04_ndarray_invariant`. Unambiguous: every NDArray satisfies it by construction.
3. **A2: shape variable in a record type not bound** (`Activations`), about 9. Repro: `r06_record_shape_var`. One name `n` across fields reads as one shared n, but the language may need `Activations<n>` (possibly a surface question).
4. **G4: local facts lost across `concurrent`/`parallel` blocks**, plus nested comprehension length, 8. Repros: `r05a_after_parallel`, `r05b_after_concurrent`, `r05c_nested_comprehension`. `names` is an untouched literal.
5. **G7: element domain of arrays written only with in-range values**, 5 (annotation resolves). Repro: `r09_element_domain`.
6. **G5: dict key set from construction**, 4. Repros: `r07a_dict_keys_return`, `r07b_dict_keys_local`.
7. **G12: nonlinear and symbolic products/divisions**, 4. Repros: `r10a_nonlinear_div`, `r10b_symbolic_product`.
8. **G15: relational counter / trip-count bounds**, 4. Repro: `r11_counter_bound`.
9. **S: `find` result not bounded by the receiver**, 4. Repro: `r12_find_bound`.
10. **S: argv nonempty**, at least 4. Repro: `r13_argv`.
11. **G6: sentinel/argmin flow**, 3. Repro: `r08_sentinel_argmin`.
12. **G9: length through nested constant loops, `@place` callees, and casts (A)**, 3. Repros: `r14a_nested_pushes`, `r14b_place_effect`, `r14c_cast_drops_length`.
13. **G11: parity of a stepped range**, 2. Repro: `r15_stepped_parity`.
14. **G14: bool-helper facts**, 2. Repro: `r16_bool_helper`.
15. **G8: asserted equality on a field not used**, 2. Repro: `r17_assert_field_fact`.
16. **A13: annotation doesn't direct the constructor**, 1 in the ladder plus the coordinator's examples. Repros: `r18a_zeros_annotation`, `r18b_nested_comprehension_annotation`.
17. Single sites:
    - transpose identity (`r19_transpose_identity`)
    - regex group count (`r22_regex_groups`)
    - `parallel_update` keeps length (`r23_place_update_length`)
    - linear relation (`r20_linear_relation`)
    - callee comprehension length (`r21_comprehension_length`)
