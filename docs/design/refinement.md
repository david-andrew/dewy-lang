# Milestone 22: refinement contracts and finite facts

Accepted design, 2026-10-20. Slices 1–6 are implemented.

## 1. Authority and observed starting point

`docs/GOALS.md` and the no-traps decision (2026-10-21, `decisions.md`) govern: by default an unproven obligation (index, slice, divisor, narrowing, refined argument) is a compile error with a fix-it; `$runtime_checks` (module, function or block) makes it a reporting runtime check and `$prototype` a check with a warning per site; `$no_hidden_costs` admits neither. The earlier position here, that ordinary code retains runtime checks and rejection belongs to the strict lane, is superseded. `$assert` and erased proofs still require static evidence in every lane. Refuted declared contracts remain errors. The library's own obligations (and Sloppy sources) keep their checks, charged to the `panics` effect.

Use `finite_facts.md` as algorithmic guidance, not evidence that its former implementation exists here. `idiomatic_facts.md` motivates reusable contracts without authorizing arbitrary predicate plugins. Reviewed architecture §2 and review §3 correctly require identities and separate content/length/storage/sharing invalidation; full storage/inference/parallel refactoring is unnecessary first.

Observed at this HEAD: `types.jo` interns concrete descriptors and structurally compares inference-bearing types; `units.jo` demonstrates erased qualifiers. `dewy_parse.jo:dw_type` accepts fixed `length=N`, but rejects general refinement syntax. `expr.jo:check_intrinsic` immediately proves and empties `$assert` operands; `check.jo:prove_assertion` falls from `sa_*` into `ct_run`. Scratch probes confirm closed helper evaluation succeeds, while guards and successful `$runtime_assert` do not prove symbolic parameter assertions. These are current observations, unlike the older ladder's initial-HEAD results.

`isolation.jo` already solves demanded ambient-isolation SCCs, including hidden helper edges. It explicitly does **not** prove purity, argument nonmutation, or no panic. `lower.jo` separately maintains `safe_index`, `nonneg_locals`, `positive_writes`, and `fp_scan`/`fp_begin`; fixed paths cache pointers and sometimes uniqueness as well as lengths. Their contracts cannot collapse into one Boolean “safe.” `semantic_contracts.md` also requires mathematical-integer semantics independent of representation; numeric proofs must not inherit Sloppy's wrapping implementation `int`.

## 2. Canonical contracts, transient evidence

Add `refine.jo` for predicate canonicalization/instantiation and `facts.jo` for analysis. Add `TK.refined`, with `elem=base TypeId`, `st=PredicateId`, no additional `TypeInfo` field. Existing hash/equality already include kind, elem and st. Intern alpha-normalized predicates separately; flattening nested qualifiers and sorting/deduplicating conjuncts is sufficient canonicalization, without theorem-equivalence checking. Preserve pointer-fast equality for concrete types. Propagate `TF_HAS_VAR`, substitute/zonk predicates with their base, and never mutate an interned predicate.

Predicate terms are `Self`, formal ordinal, record-field ordinal, lexical declaration identity, and their field/length projections. References to another binder include its binder environment identity; source spelling and AST addresses never define equality. Source spans live in declaration-use metadata. Runtime versions, intervals and proof witnesses never enter type interning. Concrete generic substitution must resolve type-dependent projections before publication. Keep declared storage contracts separate from inferred current-value qualifiers; unification solves base-type shape, while implication checking discharges refinements. Dependent callable contracts use alpha-normalized formal slots in a `ContractId` on `FnSig`; callable type identity must also include this contract, using a refined callable descriptor, without reusing `fn_.st` (already callable labels).

`representation_type` erases refinement wrappers while retaining units' dimension checks; layout, managedness, boxing and ABI delegate to the base. Dispatch selects the base overload, then checks obligations; refinements do not drive overload search. Ordinary inferred literals/lengths remain facts, not permanent assignment types. Existing fixed-array `length=N` representation stays fixed; inequalities qualify dynamic arrays. Aliases and nested `array<positive>` preserve logical qualifiers.

Accepted contract atoms: integer bounds, nonzero/disequality, comparisons between named scalar/length terms, conjunctions, ordered chains, literal-range membership, field projections and existing tag tests. Support lambda, own-parameter/member and partial-operator spellings from the archived grammar, plus result-arm fact blocks. Canonical numeric atoms are intervals and `x-y>=c`; equality is two directions. Do not admit arbitrary arithmetic in annotation bounds. Assertions/guards additionally recognize checked affine addition/subtraction and literal scaling, including small weighted rows selected from source. This distinguishes accepted contract syntax from incomplete entailment.

Reject impure annotation expressions, opaque predicates, quantifiers, nonlinear products, arbitrary calls and cyclic dependent declarations with the offending span. Pure calls in guards/assertions contribute verified contracts, never presumed meanings. Unverified extern declarations export no checked theorem; reviewed intrinsic contracts use resolved binding identity, not pathname privilege. Deferred: sortedness, collection-wide correlations, abstract user predicates and trusted validators. Unrecognized executable assertions stay unknown. Numeric normalization uses resolved builtin identity, checked coefficient arithmetic, signed/unsigned domains and operation widths. Fixed-width expressions transfer mathematically; storage narrowing is a separate obligation. Explicit overflow policy operations retain their modular or saturating meaning. Length caps are target-indexed evidence, granted only where runtime representation guarantees them. Do not encode the archived unrestricted `addr`-addition claim as arithmetic closure.

## 3. Transfer at evaluation points

Use compact per-instance arrays over the existing checked tree, with structured edges for branches, short circuits, returns, breaks and continues. No second expression IR. `PointId` identifies evaluation events; `PlaceId` identifies a declaration-root plus field, constant index, stable selector ValueId, or unknown projection. Promote `lpath`'s integer parent representation; normalize checker narrowing aliases and element aliases to underlying places.

A state maps places to current **ValueIds**, including separate length terms. Every read captures an immutable evaluated value; writes create a new current value. Snapshot relations survive source writes when all their other endpoints survive. Storage and sharing epochs are independent prerequisites for pointer hoisting and uniqueness. Facts carry witness IDs and dependency versions; publication keys include instance/body revision, target and summary generation.

Transfer follows actual lowering order, including named arguments (`call_eval_order`), receiver, selectors, defaults, hooks and cleanup. In `use(a[i], mutate(@a))`, freeze the first argument and its facts before the second runs. Evaluate an assignment's RHS and target components in the compiler's specified order, check the captured replacement, then install it; never replay expressions. Constructor defaults see private earlier-field snapshots; publish destination facts before retiring temporaries. Successive actuals may invalidate links to current places while preserving evaluated arguments.

Invalidate by overlap:

- Replacement kills the place and descendants, including lengths/storage. Scalar or selector writes retire dependent selected routes.
- Element writes kill possibly equal selected elements; unequal selector identities alone prove nothing. Require established disequality to preserve another selection. Containing lengths survive; replacing an array-valued element kills its own length.
- Resize creates new length/content/storage versions. Known push/pop/clear transfer length equations and surviving bounds; growth may preserve indices but never element identity after insertion/removal. Reserve/detach/data access may retain lengths while invalidating storage. Copies retain value facts but invalidate uniqueness assumptions.
- `@` aliases/shared captures map to overlapping roots. Unknown raw provenance kills all potentially exposed regions; unsupported aliasing yields unknown rather than a guessed root.

Extend checked summaries with capped may-write/resize/expose regions and witnesses, initially conservatively killing every mutable actual plus exposed ambient roots. Isolation can exclude ambient interference only; it cannot exempt actuals. Unknown callbacks/externs are top over reachable regions. Include implicit equality/hash/format/drop calls and callback captures. Region sets saturate to “any reachable,” not unsound truncation. SCCs publish only after settlement; declarations with checked contracts support modular recursion, but compilation succeeds only after every body obligation is validated or checked. New or changed bodies invalidate dependent publications.

At joins, allocate merge ValueIds for current places; rename each predecessor into that frame and retain only universally supported facts, joining intervals by hull. Unreachable edges contribute nothing. Do not retain branch-local IDs or enumerate all term pairs. Repeated declarations have iteration-local identities; dominating scalar snapshots differ from current storage.

Loops start with entry and backedge joins, including condition effects, zero trips, all continues and outward exits. Select candidates from entry facts, guards and assertion syntax, never assume an assertion's desired truth. Validate initiation and preservation on every advancing edge. Widen after two passes; permit at most eight widening and three narrowing passes with 4,096 speculative transfer steps shared by a loop nest. On exhaustion restart unstable components at top and perform final validation; no speculative proof survives. Iterator range evidence must describe the captured range and current source separately.

Bound each active state to 256 tracked terms, 256 relational rows, 32 weighted rows, and eight incident rows per tracked term; additional inference stays unknown. Sparse state deltas or bounded copies avoid copying a function-wide locals vector at every branch; ValueId/event tables themselves grow linearly with the body. Queries visit at most 128 expression nodes, 32 terms and 256 graph edges, using bounded weighted path relaxation without all-pairs closure. Cache answers within one state revision. Linear-ish cost follows from constant budgets per event/query; state caps bound joins and nested-loop speculation. Contract evaluation itself is never omitted when inference capacity runs out. The implementation API is `capture(expr,state)`, `transfer(event,state)`, `assume(branch,value,state)`, `entails(predicate,state)` and `join(edges)`; queries never mutate evidence. Store compact per-point obligation answers for lowering rather than retaining every state.

## 4. Executable boundaries and assertions

Record `Obligation(predicate, captured operands, point, origin, policy)` during checking. Analysis returns proven, refuted, or unknown with a reason. Internal policy is `RuntimeAllowed` versus `RequireStatic`, passed through module/function checking configuration; tests may set it through an internal harness. This adds no strict-lane syntax. Strict acceptance also requires final implementation/callee panic-cost accounting: an ordinary callee with fallback checks does not become no-panic because its returned facts are valid.

Refined arguments are checked after evaluating all actuals, immediately before invocation, against **captured** by-value arguments and current place arguments. Callee entry receives facts only for the values actually checked. By-value postconditions refer to entry snapshots; private parameter mutation must not turn a promise about the evaluated caller argument into a promise about its replacement. Place postconditions refer to post-call versions. Save results before cleanup, run defers, then verify postconditions against the final observable state. At the caller apply may-effects first, then install verified result/arm facts. Result narrowing activates conditional facts only while their result and dependencies remain valid. Keep existing union narrowing for member resolution; bind its synthetic aliases to the same semantic values and verify tag evidence at the point of use. This pass does not retroactively typecheck an arbitrary previously ill-typed access.

Inferred call summaries cross the same boundary without declared contracts. They activate on demand only for bodies whose local proof pass left an obligation unproven (keeping locally-proven bodies at zero extra cost, with separate summary and slice caches and bounded nesting depth and step budget). A demanded call's callee summary (one cached walk per callee and strictness; recursive calls meet the in-progress sentinel and get unknown) supplies the hull over every return of a sized (`array`, `string`, `dict`, `set`) result's length or a signed integer result's range, or of the one such member of a union or optional result, skipping returns whose tag excludes that member and preserving pass-through payloads whose projection already matches that exact member type. A guard callee (asserting, panicking, calling `never`, or calling a guard helper) also yields, per guard-typed parameter, the hull over every normal return of a by-value parameter's entry-snapshot length or range and an `@` parameter's exit length or range (none while `defer` or drop cleanup is pending; exposed writes inside the callee forget potentially aliased `@` parameters). Slice preparation registers guard calls as writers of demanded argument places, pulling only relevant guard calls into `fc_call`; the caller applies may-effects first, then installs verified argument and result facts (`facts_guards.dewy`, `facts_summaries.dewy`).

Fields, annotated locals, element types, structural conversions and generated constructors check every construction/store, including defaults and zero initialization. Missing initialization cannot mint `positive`. Validate a tentative updated aggregate before committing a dependent sibling-field write; reverse dependency lists find affected contracts. Lexical dependent annotations follow the archive's stable-bound restriction: reject mutable external dependencies rather than silently changing their meaning. Whole-record replacement checks the entire invariant.

Do not erase invariants through mutable access: refined storage cannot pass to an unrefined `@` formal or raw mutable view. Require an equivalent instantiated storage contract and stable dependencies, conservatively rejecting overlap/exposure until supported. Full-root record parameters retain field contracts. Checking only after a weaker callee returns is insufficient because callbacks could observe invalid intermediate fields. Immutable value forgetting is safe; mutable containers remain invariant under element-contract changes.

Generic templates retain binder contracts; concrete instances substitute once and analyze once. Calls never specialize on current intervals. Callable conversion must establish target preconditions imply implementation preconditions, and implementation guarantees imply target guarantees; unknown implication rejects conversion, avoiding runtime wrapper synthesis initially.

For unknown executable obligations, emit a dominating runtime check before store/call/access, or after return cleanup; no success fact precedes the check. Evaluate operands once. Refuted declared refinements fail compilation; primitive-operation failures follow the lane policy above. Division tracks zero and separate machine-lowering hazards (including signed minimum divided by -1), preserving specified floor/wrapping semantics. Index checks additionally validate pointer/representation requirements before dereferencing.

Retain the constant `sa_*` fast path and general `comptime.jo` evaluation for closed compile-time requests. Symbolic `$assert` operands must survive `check_intrinsic`; queue them and query the fact state later. Never run `ct_run` on an open runtime value or convert proof-budget exhaustion into comptime execution. Compile-time execution remains allowed to be unbounded. Symbolic assertions must contain pure fact terms or checked pure calls; isolation alone cannot authorize erasure of a call. Proven assertions erase; unknown/refuted assertions error. `$runtime_assert` success applies the tested condition's surviving facts, with short-circuit effects and later operand mutation accounted for; messages do not establish evidence. Preserve existing failure reporting and reject proven-false assertions.

Checked `$proof` follows the archived subset: direct statement calls, pure fact-term arguments, acyclic proof dependencies, assertions/branches/bare returns/proof calls only; no loops, runtime calls, globals, defaults, place parameters or unsafe assumptions. Check preconditions and every normal-exit proposition before erasing definitions/calls. No runtime fallback is legal for erased arguments or bodies. Verify absence of emitted proof symbols/calls.

`$prototype` scope remains David's decision. Represent deferred executable obligations internally with origins; they may produce ordinary runtime checks, never static evidence or relaxed proofs. Keep the existing explicit unsupported-surface diagnostic until scope is settled. Program 09's checked helper is shippable independently; milestone 22's prototype surface remains explicitly OPEN.

## 5. Unknowns with witnesses

Return `UnknownReason` plus the smallest retained evidence chain: missing lower/upper bound, invalidation event, predecessor lacking evidence, unsupported operation, possible wrap, unsettled callee or budget exhaustion. Keep bounded predecessor/witness links and one tombstone per invalidated tracked route, not entire historical states. A consistent valuation satisfying known constraints but violating a requested condition can be shown as a **possible** witness; incomplete solving must never label it a real execution.

For program 07, strict mode should report at `xs[i]`: “index is not in bounds”; notes: `i=0`; `xs.length=0 after clear` (pointing to `clear`); “the earlier i<length fact described the pre-clear value.” For an unknown resizing call, say instead “cannot prove index”; show the established guard, the call/summary path invalidating length, and which bound remains missing. Ordinary mode retains its runtime check; adding `$assert` requests the same static diagnostic. Golden cases distinguish refuted, unknown, unsupported syntax and exhausted budget, including generic-instantiation and contract-declaration spans. Repair suggestions mention a current guard, stronger checked contract or explicit runtime assertion; `$assert` is never suggested as new evidence.

## 6. Cost budget: measured baseline, judged additions

**Measured this round:** cached compiler SHA-256 `4f50a036498ccceba407439485105887b9b1a4f460176b5a2fa25725ecb4e7f9`; all 161 packaged compiler/library files matched HEAD. One fresh default single-emitter build of the earlier architecture pass's unchanged 22,005-line synthetic input used **1,339,685,858 user instructions**, 181,134 reported nodes, 1,166 functions, plus 37,268 implementation lines. The inherited perf counter was unmultiplexed; counter plus compiler were the two processes. This is a baseline sample, not an optimization measurement. Host: Intel i7-6700, Linux x86-64; build mode default, emitter/thread counts one. Commands/artifacts remain in scratch. The earlier pass's 1.348 G and ROADMAP's 1.322 G checkpoints are different baselines.

**Judgment:** dormant overhead should be 0.5–2 M instructions (0.04–0.15% now; 0.13–0.5% of the 400 M target): demand flags set during existing checking, sparse obligations, no new body traversal/state allocation in functions without consumers. Before consolidation this synthetic has no explicit refinement consumers. After migration its ordinary loops must use a cheap interval/range mode during existing traversals, with full relational/loop search still demanded only by contracts, assertions or strict checking; the dormant estimate is conditional on that design, not free analysis of 181k nodes. For a same-size refinement workload with 25k active events and 4k queries, budget about 17.5 M: 25k×300 + 4k×2,000 + 2 M setup. Allow an initial **12–30 M** range (0.9–2.2% now, 3–7.5% of target), not a forecast for arbitrary predicates. Near-budget graphs/loops can cost more and must be measured separately. Discharge cheap obligations without graphs; allocate relational state on demand; free function scratch promptly.

Consolidation must replace walks: migrate `positive_bound`/`positive_writes`, `safe_index`, length snapshots and nonnegative facts to point queries. Feed `fp_begin` semantic length/index answers, but retain storage/escape/uniqueness checks; later share its effect event collection and remove duplicate `fp_scan` traversal only after equivalence tests. Never OR an invalidated new proof with an unchecked legacy result.

Implementation gates: seven alternating baseline/candidate fresh single-worker samples after warmup, identical root/library counts, default and release kernel instructions within +3%; dormant aggregate increase ≤1% against the fixed reference, not compounded per slice. Profile active refinements separately; savings from removed scans must be measured, not booked in advance. Keep check-only/build answers identical. No repository tests or implementation changes were made this round.

## 7. Six delivery slices

1. **Precise pilot: scalar facts and assertions.** Own new `facts.jo`, assertion hooks in `expr.jo`/`check.jo`, finalization in `main.jo`, internal policy harness and new dedicated tests. No refinement parser, relational loops, fields or optimization migration. Analyze only demanded straight-line/branch scalar bodies; support builtin comparisons, intervals/nonzero, captured values, scalar assignment, early exits and runtime-assert success. Conservatively forget mutable/exposed roots at calls and changing terms at loops. Queue symbolic assertions through the checking/helper fixed point, after `isolation_reset`; run the same finalizer for `check` and build before lowering. Acceptance: scalar extractions of 05's guarded division and 09's runtime-assert/static-assert boundary; these are pilot goldens, not full-program milestone credit. Also test early-return guards, joins losing one-sided evidence, and unchanged closed helper assertions. Negatives: write-after-guard, later condition operand mutating the tested scalar, shared capture call, unsupported nonlinear assertion. All must diagnose unknown/refuted correctly; no symbolic erased operand has runtime effects. Assert this against default and release IR; leave ordinary bounds optimization untouched. Target 600–1,000 compiler lines, 3–5 engineer-days, judged. Stop/review if dormant overhead exceeds 1%.

2. **Canonical scalar refinements and boundaries.** Own `refine.jo`, `dewy_parse.jo`, `types.jo`, signature/coercion hooks and dedicated tests; judged budget 1–2 weeks. Add parser/type qualifier/substitution, parameters/results/locals, obligation/check lowering and generic/callable compatibility. Acceptance: 05's quotient/share; golden positive-result, refuted constant, unknown ordinary runtime failure versus strict rejection, `int8` wrap and uint64 endpoints. Test mutation in later actuals, entry-snapshot returns, recursive contracts and distinct binder identities.

3. **Lengths, fields and invariant authority.** Own projection/aggregate checking in `facts.jo`, `check.jo`, `expr.jo`, qualifier layouts and dedicated tests; judged budget 2–3 weeks. Add projections, target-aware `addr`, dynamic length contracts, aggregate construction and mutation checks. Acceptance: 06 append, 28 score/turn fields and save copies; ordinary 07 retains its check, internal strict 07 rejects. Golden sibling-bound writes, defaults, structural conversion, refined element aliases, weaker `@` rejection, equal selectors, parent replacement, element-versus-containing-length, reserve/detach and snapshotting callbacks. Program 28's unbounded fixed-width increments require runtime invariant checks if overflow is unproved.

4. **Joins, loops and consolidation.** Own `facts.jo`, `isolation.jo` region summaries, `lower.jo` adapters and dedicated tests; judged budget 2–3 weeks. Add difference/selected affine facts, bounded loop validation and effect-region transfer; retire duplicate numeric/bounds walkers. Acceptance: full 05/06, strict 04/07 and ordinary counterparts; 30's dependent `find` helper (whole application still needs independent `sort(key=...)`). Golden zero-trip, continue-before-step, condition resize, delayed dependency, nested loop exhaustion, loop-carried alias, wrapped counter and a resizing hidden formatter. Compare bounds-check IR and COW behavior in default/release.

5. **Checked proofs and conditional results.** Own proof parsing/checking, fact-arm transfer and erasure hooks; judged budget 1–2 weeks. Ship 08, proof erasure, union-arm evidence, imported/generic contracts. Reject cycles, proof-as-value, effectful arguments, unsafe/prototype deferral and missing exit proofs. Check branch-specific facts do not escape opposite arms or result reassignment.

6. **Diagnostics and milestone integration.** Own fact diagnostics, new goldens and ladder integration; judged budget 3–5 days excluding surface decisions. Stabilize witness goldens, complete application extractions and cost gates; adopt approved prototype scope only after David decides. Run focused/quick per compiler commit; full suite, independent bootstrap and fixed point at batch boundary. Never count unsupported-feature rejection as a soundness pass. Milestone 22 remains incomplete until its strict harness and approved prototype acceptance are satisfied.

The critical prerequisites are deferred symbolic assertions, one evaluation-order adapter, alias-normalized places, and checked-summary publication. Highest soundness risks are invariant laundering through `@`, stale actual/source substitution, cleanup changing postconditions, loops retaining speculative facts, and conflating storage with length. Outside scope: strict/prototype spelling decisions and general invariant authority remain coordinator/David work; program 30's sort API is a separate capability.

## Decided rules

Moved here from the decisions ledger ([decisions.md](decisions.md)), which keeps
a pointer to each rule. The wording is David's.

*Later than this document's "ordinary code retains runtime checks" (no traps by
default, 2026-10-21; see [no_traps.md](no_traps.md)): unproven obligations are
compile errors unless `$runtime_checks` is on.*

### Invariants and brands

- Invariants: types declare invariants; construction proves them (or checks
  them under `$runtime_checks`) and mutating methods re-establish them. Richer
  properties ("sorted", "validated") are brands minted only by trusted
  validators; later, user-defined validators via compile-time code. Public
  interfaces use written contracts; inferred facts stay private.

### Deferred

- Index-typed refinements: deferred until real code needs them.

### Partial operators (2026-10-23)

- Refinements prefer partial operators (decided 2026-10-23): where a refinement
  is a single comparison or test against the value, the idiomatic spelling is
  the reference's partial operator (`b:int64<(>=? a)>`), not a lambda
  (`b:int64<v => a <=? v>`); docs, examples, diagnostics and fix-its use it.

## Self-length refinements

Decided by David, 2026-11-06 (D17, #138). An array can require that its elements are valid indexes of itself. Union-find, tries, permutations and entity arrays need this, and it removes their bounds checks. This section is the design; the rest of this document's rules apply unless it says otherwise.

### Spelling

The binding's own name appears in the refinement of its direct element type:

```dewy
let parent:array<int64<(<? parent.length)>> = [0]   # each entry indexes parent itself
parent.push(parent.length)                          # still valid: arrays only grow
Forest:type = [parent:array<int64<(<? parent.length)>>]
find = (@parent:array<int64<(<? parent.length)>> x:int64):>int64 => { ... }
```

The binding can be a `let` or `const`, a named record's field or a function's parameter, and the name takes priority over any outer binding with that name. An anonymous record's field and a lambda's parameter are declaration errors for now. Only `name.length` may be written, with an optional constant offset (`<=? p.length`, `<? p.length - 1`). It may only be an upper bound, because growth must preserve the contract: a contract that growth could break (`>? p.length`, `not=? p.length`) is a declaration error. Any other position is also a declaration error: a nested array (`array<array<int64<(<? g.length)>>>`), a tuple, an optional element or optional array, a fixed array (write the constant bound instead), a type alias, a result type or a callable type's parameter (these last ones have no binding to name). The element base is `int64` or an alias or refinement of it, such as `addr`. `uint64` is excluded because lengths compare with it through a separate biased interval, so `xs[xs[i]]` could not prove its bound.

**Provisional: an upper bound on a signed element also means nonnegative.** `int64<(<? parent.length)>` also requires `>=? 0`, unless the contract states its own lower bound. D17 calls these elements valid indexes, and its example only proves `parent[parent[i]]` if they are. A sentinel is still easy to write: `int64<v => -1 <=? v and v <? next.length>` admits `-1`, and such an element needs a guard before it indexes.

**Not supported:** a self-length contract combined with a length contract on the same array (`array<int64<(<? p.length)> length >=? 1>`) is a declaration error. Dependent elements are limited to the array's own length and, in a record, a sibling array's length bounding a field's array elements or dictionary values (`next:array<int64<(<? nodes.length)>>`, `edges:dict<string int64<(<? terminal.length)>>`). The bound can also be on the elements of a field's lists (`edges:array<array<int64<(<? names.length)>>>`): the field's contract is one atom, every element of every element (term kind 9) op the sibling's length, and each list's storage is the type a sibling-bounded field has (`refined(array<B>, {every element op sibling.length + c})`), so a store, push, insertion or loop through `g.edges[i]` takes the sibling route with the list's place standing for the field. A read of the field projects the bound on its lists (FACT_SIB_NESTED); a list read from it holds the ordinary sibling bound. Each operation checks only what it adds: one value for a push, insertion or element store, every element of a list stored, pushed or extended whole, and every element of every list for construction, replacement and, under `$runtime_checks`, a shrink of the sibling. There is no general dependent-element system: a sibling's length named deeper than that (`array<array<array<…>>>`), or a contract between the levels, is a declaration error, which points to a constant length. A flat sibling-bounded field may carry its own length contract (`tail:array<int64<(<? names.length)> length =? head.length>`), one predicate holding both; a list field may not yet, since a run that grows the bounding sibling and the lists together (`names.push(n); edges.push([])`, with `length =? names.length`) cannot keep the lists' bound to its closing check.

### Representation

The contract belongs to the array value, not to any one element, so it is one type on the array:

`refined(array<B>, { every element op self.length + c })`

`B` is the element type with the self-length atom removed, including any literal atoms and the lower bound above. The atom uses a new term kind, "an element of the value", on its left side. There is no binder name in the predicate, so every self-length `array<int64>` with the same `c` has one interned type. This has three consequences:

- `@parent` to a parameter with the same contract is exact type equality, on the ordinary route (`arg_finish_rest`). `p = q` between two self-length arrays needs no element proof.
- The contract is a property of the array value alone. It mentions no other place, so it cannot go stale when something else changes, and a private candidate that keeps the contract keeps it wherever it is published.
- It uses the existing outer-refinement route, the one `array<int64 length <? 3>` uses. Reading a binding through `representation_type` gives a plain `array<B>`. `let c = p`, by-value generics (`T = B`), slices and `map` therefore forget the contract, which is sound, and code that does not know about the contract sees an ordinary array. Every mutable route is already guarded by `refine_storage` and `ref_storage_contract`: an unrefined `@` formal, raw `data(xs)` and mutable slices are all rejected.

The element route stays on the same authority: `refine_storage` of an element of such an array returns the transient element type `refined(B, { self op holder.length + c })`. Stores, element aliases and `@xs[i]` therefore go through the same checks as `array<positive>`. That type's holder term has no meaning outside a store. A store's refinement conversion carries the holder place in its `.b` operand, and a conversion with no holder is unproven, never assumed.

### What each store proves

Let `n` be the length before the operation.

| Operation | Obligation | Notes |
|---|---|---|
| `let p:… = [a b c]`, `p = [...]` | each element `op` the literal's length | Uses the literal's element inventory. A constant outside the range is refuted. `[]` holds vacuously. |
| `= fill(0 n)` and other values with a known element hull | a uniform value or hull valid for any nonempty array | From the existing hull, uniform-copy and element-below facts. A comprehension is not proved yet: build with `push(p.length)`. |
| `p = q`, `R[p=q]`, by-value argument | `q` holds the contract | Holds if `q`'s value is known to hold it, as when `q` is such a place or an unchanged snapshot of one. A slice, a `map` result or an unchecked call result is unproven. |
| `xs[i] = v`, `xs[i] += d`, `let e = @xs[i]`, `loop @e in xs`, `let a = @xs` | `v op xs.length + c`, read after the right-hand side runs | `xs[i] = g(@xs)` checks against the length `g` left. Every selector in the route must be free of calls (names, literals, arithmetic, lengths and element reads), because the value is checked before the selector runs and a call could change the array in between. Otherwise it is a compile error asking for a named place. A record in a dictionary is selected through a call, so it is rejected too. Pattern stores (`[xs[0] xs[1]] = ...`) do not parse. |
| `xs.push(v)` | `v op n + 1 + c` | In place, with no candidate: the existing elements stay valid because the length only grew, so a push is not O(n). |
| `xs.insert(v at)` | `v op n + 1 + c` | Checked after both operands run, then done on a private candidate. Existing elements keep their values, so they stay valid. |
| `xs.extend(ys)` | every `y op n + ys.length + c` | Proved when `ys` holds the same contract, because its elements are below its own, shorter length. Otherwise unproven: push each element. |
| `xs.reserve(k)` | none | The length does not change. |
| `xs.clear()` | none | Vacuous at length 0. |
| `xs.swap(i j)` | none, beyond the bounds of `i` and `j` | In place. A swap keeps the length and the set of values. |
| `reverse`, `sort`, `sort_by`, `sort_with` | none | In place, as `swap`: a permutation keeps the length and the set of values, whatever a callback does, because the call holds the array while the callback runs. A key callback's parameter is an element, so it is below the array's length. |
| `xs.pop()`, `xs.pop(i)`, `xs.truncate(k)` | every remaining element `op` the new length | **Shrink.** See below. |
| `xs.resize(k)` | rejected | It would create elements by zero initialization, which refined elements never allow. |
| `xs .+= d` | every element of the result | The new whole array is unproven unless its values are known. |
| raw `data(xs)`, a mutable slice, `@xs` to a weaker `@` formal, `@xs[i]` to a plain `@` formal | rejected | The existing route rejects them. |

### Shrinking

Making an array shorter can invalidate elements that were valid: in `[2 0 1]`, a `pop` leaves a `2` that no longer indexes anything. The compiler has no fact about the largest remaining element, so a shrink that does not end at length 0 is unproven, and that is a compile error. The exceptions are values the facts already bound: a hull or a uniform value survives a shrink, because it never depended on the length. The diagnostic says why and names the three fixes: `clear()`, rebuilding into a new binding, or `$runtime_checks`. Under `$runtime_checks`, the operation runs on the private candidate and a loop checks every remaining element before anything is published, so it is O(n) and its cost is visible. A failure leaves the array unchanged.

### Moves and aliases

The contract is on the storage, and `refine_storage` follows element aliases to the underlying `.index`, so `let e = @xs[0]; e = 5` is an ordinary element store against the current length of `xs`. `@xs[i]` to a plain `@x:int64` is rejected by the existing mismatch check. `@xs` to `@ys:array<int64>` is rejected the same way. Captured variables in closures use the same types and routes. A move changes nothing, because the contract travels with the value's type at the destination, and a destination without the contract only reads. The array value is the whole of the contract's dependency, so no other binding's mutation can invalidate it.

### How reads get the fact

`ref_assume` on a place's contract records a projection on the value: every element of this value is at most `length + k`, where `k` normalizes `<?` and `<=?` and the offset. Any write gives the place a new value, so the fact cannot outlive the value. A place with the contract gets the projection again because every write to it was checked (`fact_holds_contract`). An element read in `fact_project` adds the row `v - length(value) <= k`. The `0 <= v` half comes from `B`. So `xs[xs[i]]` proves its bound with the ordinary machinery, and `let j = xs[i]; xs.pop(); xs[j]` fails because `j`'s row names the old length.

### Cost

The feature adds no work to programs that do not use it. A flag set when the first such type is made guards the new branches in `refine_storage` and `fact_project`. A store is one comparison, the same as any refined element. A read adds one indexed projection lookup and one difference row, O(1). Literal proof is O(elements), capped by the existing inventory. Reads and stores do no work per element of the array. Only `$runtime_checks` on a shrink, or a whole-array value with no static proof, runs an O(n) loop, in the helper `__first_element_above`. A dependent record whose sibling could bound this array's length publishes a whole candidate instead, so `push` on such a field is unproven rather than in place.
