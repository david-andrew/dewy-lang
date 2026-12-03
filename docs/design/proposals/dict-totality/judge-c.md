# Judge C: Should Dewy's `dict` be total by default?

**Verdict:** keep the status quo with changes:
1. Infer coverage on full finite plain-`dict` literals (`const` and `let`), matching exhaustive comprehensions and the archived spec.
2. Allow proved-total local `dict<K V>` values to pass by value to `totaldict<K V>` parameters, and preserve coverage across merges (`total | partial`).
3. Fix the `totaldict` diagnostic hint to trigger on finite-keyed `dict<K V>` lookups (not only `CV.set_text` widening into `dict<string V>`), naming missing keys or the invalidating mutation.
4. Close the two `totaldict` soundness holes: reject `.remove(...)` and forbid lending `@t:totaldict<K V>` to mutable `@d:dict<K V>`.
5. Admit `bool` and `never` (per D58) as finite `totaldict` key domains.

**Confidence:** 4 / 5

## Three strongest reasons

1. **Open keys dominate even unbiased small user programs (~90%+).** Spot-checking the repo confirms the round's raw counts (`lib/` 23, `examples/` 2, `bench/` 6, `compiler/*.dewy` ~988 code sites, `tests/` ~1,093 written sites), and isolating `tests/cases/dogfood/` (~150 small standalone programs) yields **179 `dict<` vs 3 `totaldict<`** (at least ~170 open-key even if ~8 fixed string tables like `tests/cases/dogfood/135_resistor_bands.dewy:5` become finite under D58). A strict rename makes `dict<string int>` an error on the 80%+ path (`docs/design/decisions.md:317`) while `dict` is already trap-free by default.
2. **David's Day 2 pain is already solved locally by inference on plain `dict`.** Running `judge-c/day2_plain_dict.dewy` (David's `docs/design/proposals/advent-of-code/day02-solution.dewy:24-40` pattern with `let counts:dict<Waypoint int> = [loop w in waypoints w->0]` and zero `$runtime_assert`s) compiles and outputs `counts=["r" -> 3 ...]` / `total=54` today (since commit `52e41a202`), alongside `probes/17_d58_literal_text_source.dewy`. Finishing literal inference and diagnostics removes the friction without changing the default type.
3. **The strongest alternative — conditional totality (`dict<K V>` total iff `K` is finite, like TypeScript's `Record<K, V>`) — breaks on Dewy's bounded integers, generics, and key-type tightening.** Finite-key maps skew ~10:1 total over sparse, so conditional totality is genuinely tempting. In Dewy, however, "finite" is a compiler cutoff (`distance >? 4096` in `compiler/refine_keys.dewy:41`), and Dewy encourages bounded integer refinements (`int<0..100>`): making finite `K` default-total turns ordinary sparse bounded-int maps (`let seen:dict<int<0..100> bool> = []`) into compile errors and exposes a 4096-vs-4097 cliff in the default `dict` contract. It also breaks generic parametricity (`entries:dict<K V>=[]` in `tests/cases/dogfood/14_containers.dewy:32`) when instantiated with a finite `K`, and makes tightening a key type (`dict<string string>` -> `dict<Direction string>`, `tests/cases/dogfood/51_adventure.dewy:9`) unexpectedly forbid empty initialization and `.remove`. Even TypeScript keeps `Map<K, V>` unconditionally partial.

## What the round got wrong or missed

- **Survey composition and survivorship bias:** Lumping all 1,089 `tests/` sites together hid the best unbiased small-program sample already in the repo (`tests/cases/dogfood/`, 179 `dict<` vs 3 `totaldict<`). It also under-discussed survivorship bias: `totaldict` is newer, under-suggested by diagnostics, and tedious before D58 (`union_of`), so ~8 dogfood constant tables used `dict<string V>` instead. Even adjusting for them, open keys still exceed 90%.
- **Under-steelmanned conditional totality:** Dismissed it in four lines (`round1.md:87`) without weighing the ~10:1 finite-key ratio or TypeScript `Record<K, V>`, and missed its sharpest Dewy-specific failure: sparse bounded-integer maps colliding with `refine_keys.dewy:41`'s 4096 cutoff and generic containers (`14_containers.dewy:32`).
- **Missed contradictions in today's inference/bridge:** Verified that even `const table:dict<Key int> = ['a'->1 'b'->2]` fails direct `table[k]` (`judge-c/const_literal_local.dewy`) despite coercing to `totaldict` (`probes/11_full_const_move_to_contract.dewy`), while an exhaustive comprehension `let table:dict<Key int> = [loop k in keys k -> 1]` passes direct `table[k]` yet fails passing to a `totaldict` parameter (`judge-c/plain_comp_mutable_to_total.dewy`). Both were already specified in `archive/master-pre-restart:site/reference/src/arrays-and-containers.md`.
- **Missed the diagnostic bug's exact cause:** `round1.md:153` noted the `totaldict` hint was missing on finite-key failures without finding why: `compiler/witness_ops.dewy:1232` gates the hint on `CV.set_text` (widening `Key` to `string`), so `dict<Key int>` indexed by `Key` never suggests `totaldict`.
- **Dogfood grading:** Graded intended A/C designs (not current behavior, where `probes/01_deletion_contract_remove.dewy` and `probes/06_total_widened_place.dewy` compile and panic at runtime via `compiler/call_shape_queries.dewy:97` and `compiler/checker_call_convert.dewy:613`) and did not dogfood conditional totality.

## New names

None; keep `dict` and `totaldict`.
