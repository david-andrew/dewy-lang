# Assumptions and their opt-outs

The bulletproof principle (decisions.md, 2026-10-23): every convenience axiom or
assumption the compiler makes has a metatag that turns it off and demands the
proof instead. This is the one list; the strictest configuration is intended
to turn every entry off through a library bundle. Spellings marked *pending*
await David, so that configuration is not yet fully enforceable.

| Assumption (default on) | Where | Opt-out metatag |
|---|---|---|
| A 64-bit counter or accumulator growing by a bounded amount per iteration or allocation cannot overflow | facts (fixed-width stores and open ranges; range starts within ±2^56 and constant steps within ±2^16 only, never narrow counters or an unsigned one counting down; a local array whose cells are each small, another cell, or a cell plus a step proven within ±2^16 counts as one accumulator, 2^47 stores from overflow, over a day of nothing else: compiler/facts_progress.dewy `fact_progress_note_table`); a `parallel` range of 2^63 or more values runs as 2^63 - 1 (lib/std/thread.jo) | `$no_assumed_bounds` |
| An array's length fits the target's `addr` range (2^48 native, 2^32 WebAssembly: positions are `addr` values) | facts (integer counters, and the exact sum of an array's bounded elements) | `$no_assumed_bounds` |
| Plain `Instant` and `Duration` arithmetic stays within 128 bits (±5.39×10²¹ years); leaving it is a reported environmental failure, and `checked_add` gives `OutOfRange` | lib/time/core.dewy | `$time.require_range` *pending* |
| Library-internal `assert`/`unreachable` are trusted invariants, not `panics` | effects (`panics`) | *pending* |
| Running out of memory (an array shape whose element count passes int64 included) and the runtime core (lib/core/rt.jo) are environmental, not `panics` | effects (`panics`) | *pending* (`$explicit_allocation_failure` covers allocation) |
| A failure of the environment inside the library (a graphics driver refusing a call, no pipes for the test runner, standard input ending before `input_int`/`input_float` get a number: `__environment_failure`) is environmental, not `panics` | effects (`panics`) | *pending* |
| Library code's own obligations stay runtime checks under a static user policy | facts policy | *pending* |
| The library's raw-memory code is trusted by the arena escape check | ownership (arenas) | *pending* |
| The library's own drop hooks (a lock guard releasing its word) cannot fail | ownership (hooks: compiler/ownership.jo) | *pending* |
| `$runtime_assert` within one module does not make that module's own callers `panics` (a scoping assumption, not an assumed bound: `$no_assumed_bounds` does not cover it) | effects (`panics`) | `$assume_local_asserts=false` (spelling provisional; `$bulletproof` includes it) |
| A path taken whole (from arguments, the environment, input or anywhere else) has no base to escape: the file-system operations' `$warn_if path isnt? SafePath` takes it as safe | contained paths (compiler/safe_paths.jo) | `$confine_external_paths` (spelling provisional; `$bulletproof` includes it) |
| `$no_deadlocks`: the scheduler is fair, local computation terminates, external peers cooperate | deadlock certificates (compiler/deadlock.dewy; safety_and_concurrency.md) | stated assumptions of the theorem |
| A foreign call or system call inside an audited adapter (`$audited_wait`, spelling provisional) waits only on the outside world, never on a task of the program | deadlock certificates (compiler/deadlock.dewy) | none: the audit is a person's claim, like `$unsafe`; write `$audited_wait` only in each adapter (never for a module, never in a bundle) |
| The bundled Pool's item positions follow its reviewed model: `pool[h]` and `__pool_index(pool h)` read `items` at h's position, `pool[h] = x` stores x there, `add(x)` appends x and gives the new handle the old length as its position while every earlier handle keeps its own, and removal or a write to the slot tables ends all positions. Matched by binding identity, not derived from `lib/std/pool.jo`'s body; the value facts of `pool[h]` (bounds of an item read back, an element of a stored array) rely on it. Memberships do not: Pool's membership summaries are derived from its body | facts (compiler/facts_pools.dewy `fact_pool_values`, FACT_POOL_POSITIONS) | *pending* (deriving it means reading a position as `__where[h.slot]`, the slot-table element the member pass already tracks) |
| (Withdrawn, 2026-11-07) The library's protocols (`serve`, `pipeline`: lib/prelude/protocols.dewy) wait only as documented | deadlock certificates | none needed: `$no_deadlocks` rejects them until a model-checking gate proves them |

When a new assumption is added anywhere in the compiler or library, it gets a
row here in the same change.

`$bulletproof` (library bundle, lib/directives.dewy) turns every row off together
with `$no_hidden_costs`, `$explicit_allocation_failure`, `$finite_floats` and
`$no_deadlocks`. Today it holds `$no_assumed_bounds`, `$assume_local_asserts=false` and
`$confine_external_paths`. Not yet enforceable: the rows marked *pending* (no
opt-out metatag exists to put in the bundle).

`$no_assumed_bounds` removes the axiom, restoring an ordinary obligation. Its
scope's policy decides an unproven site: `$runtime_checks` permits a check;
`$no_hidden_costs` rejects it. Thus `$bulletproof` demands compile-time proofs
by composition; the opt-out itself does not override the runtime-check policy.

## Decided rules

Moved here from the decisions ledger ([decisions.md](decisions.md)), which keeps
a pointer to each rule. The wording is David's.

### Safety configuration (2026-10-21)

- Safety configuration: orthogonal boolean metatags plus purpose-named,
  library-defined bundles. Docs present a loosest-to-strictest ladder:
  `$prototype`, `$runtime_checks`, the default (no traps), `$explicit_copies`,
  `$no_hidden_costs`, `$explicit_allocation_failure`. No numbered levels.
- Strict lane is `$no_hidden_costs`: a library-defined module bundle over
  function rows (`& no allocates`, …) plus `$explicit_copies` semantics; forbids
  hidden allocation, detach, implicit costly copies and `$runtime_checks`/
  `$prototype`; `$no_hidden_costs = false` opts a scope out. `$realtime` is
  reserved for a future stronger bundle (no blocks, bounded stack).

### Metatag names and the bundle (2026-10-23)

- Metatag names: `$no_assumed_bounds` disables the 64-bit counter progress
  axiom and any similar "can't happen in practice" bound, demanding real
  proofs. `$bulletproof` is the strictest-everything library bundle:
  `$no_hidden_costs`, `$explicit_allocation_failure`, `$finite_floats`,
  `$no_deadlocks`, `$no_assumed_bounds`, and every future opt-out listed in
  [assumptions.md](assumptions.md).

### Counter progress axiom and `$no_nan` (2026-10-23)

- Counter progress axiom: default on. A 64-bit counter or accumulator that
  grows by a bounded amount per iteration or allocation cannot overflow;
  32-bit and narrower counters get no axiom. An opt-out metatag (spelling
  pending David) disables it and requires a real proof.
- `$no_nan` and `$no_inf` do not assume incoming values: callers prove the
  relevant property, or it is checked under `$runtime_checks`.
