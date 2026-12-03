# Judge B

**Verdict:** keep the status quo with changes
**Confidence:** 4

## Changes

1. Keep `dict` partial and `totaldict` the exhaustive contract. Do not rename, and do not make `dict<K V>` total exactly when `K` is finite.
2. Reject `totaldict.remove`, and reject lending a `totaldict` mutably to a plain `dict` parameter. Both let a key disappear and then panic on a total read.
3. A local literal that lists every key of a finite domain should prove the same later reads as an exhaustive comprehension. It does not.
4. When that proof fails and the key type is already finite, name `totaldict` in the diagnostic. Today the note is only a guard or `.get`.

## Reasons

1. The common map is open, so the short name stays partial. `lib` has 21 `dict<` occurrences and no `totaldict`, all `int64` or `string` (`lib/physics.dewy:223`, `lib/new/dewy/story.dewy:36`). `bench` has 6, all open (`bench/dict_words.dewy:10`, `bench/graph.dewy:13`). Tests are about 1162 `dict<` against 46 `totaldict<`. A strict rename spells word counts and the physics contact maps as `partialdict`.
2. Totality is the extra proof, and the name should say so (`docs/design/decisions.md:326`). The fare parameter needs that promise (`programs/a-status-quo/10_fare_policy.dewy:2`). David's comprehension already proves coverage: `programs/probes/17_d58_literal_text_source.dewy` printed `1 2 1 0 2 0` from a plain `dict<Waypoint int>` with no membership test. `partialdict` would mark the ordinary map.
3. "Total iff `K` is finite" still leaves the holes and ties the contract to `K`. A six-key literal cannot index an arbitrary `Waypoint` (`judge-b/literal_param.dewy`, `judge-b/literal_from_array.dewy`). `remove` on a `totaldict` returns, then the total read panics (`programs/probes/01_deletion_contract_remove.dewy`). Lending `@table` to `@d:dict` and calling `clear` panics the same way (`programs/probes/06_total_widened_place.dewy`). Only `pop` and `clear` are special-cased (`compiler/call_shape_queries.dewy:97`). A generic `@d:dict<K V>` would ban `remove` for some `K` only, on top of a domain cutoff that already rejects bare `bool` and `uint8`. Sparse finite maps (exits, a lane you pop) would still need a second spelling.

## What the round missed

The recommendation is right. The case against a rename is stronger than the writeup, and one objection is aimed at the wrong variant.

- Option B was not dogfooded. The twelve grades compare A with C. Word count, graphs, memos and inventories are where a strict rename gets longer, and they were graded only under the spelling they already have.
- "1 wanted total" is the leftover workaround at `docs/design/proposals/advent-of-code/day02-solution.dewy:24`. The 13 `totaldict` annotations under `day02-programs/` are the same demand, filed as bucket (a) once the name was known. The headline 59 against 1,169 is mostly the test row (1,089 sites).
- Library 23 does not match this tree (21, all open). Bench 6 and the AoC row do: 13 `totaldict`, four open maps, the unannotated `raw` literal in `dictionary_projections.dewy:3`, and one wanted. The site cell (2 total, 19 open) does not: the total examples are `site/static/index.html:238` and `site/reference/src/arrays-and-containers.md:220`, and the open code examples in `site/` sources are a handful. The direction holds.
- Conditional totality is not worse for the open-key path; those maps would keep `dict`. The objections that hold are generics, the eligibility cliff, and sparse finite maps.
- The comprehension path is real (probe 17). A full literal is not, and the error never mentions `totaldict` unless the key is a text conversion or the receiver is a constant text table (`compiler/witness_ops.dewy:1232`). `judge-b/literal_param.dewy` and `judge-b/incomplete_param.dewy` got only the guard and `.get` notes.

No new name.
