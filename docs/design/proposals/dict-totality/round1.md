# Should `dict` be total by default? Round 1

## Summary

The survey found **59 total, 9 deliberately sparse or missing in rejection fixtures, 1,169 open or outside the supported finite domain, and 1 demonstrated case that wanted totality**. These are written type sites plus a sample of inferred test constructions. In the libraries, examples, benchmarks, site, and AoC code alone, the mix is **15 total, 0 sparse, 55 open, and 1 wanted total**. The site, benchmark, examples and library rows alone are 50 open out of 52 sites. Day 2's dogfood set was selected to exercise finite domains. Treat its counts as evidence for finite-domain ergonomics.

| Option | Verdict | Surface change | Names |
|---|---|---|---|
| A. Current types and better diagnostics | Recommend. Ordinary `dict` already proves coverage for some complete comprehensions. `totaldict` states the invariant at construction and across interfaces. | None | `dict`, `totaldict` |
| B. Rename the types | Reject. A strict rename gives the common open-map case the longer spelling. A conditional rename gives `dict<K V>` two contracts. | Rename both types and choose literal inference rules | `dict`, provisional `partialdict` |
| C. One `dict`, coverage inferred | Use its local behavior, which mostly exists. Keep the explicit contract for callers and long-lived bindings. | Remove `totaldict` in the pure design. No added syntax. | `dict` |
| D. Coverage on the dictionary type | Coherent if Dewy later needs a family of dictionary coverage contracts. Extra spelling for one invariant today. | One named type option | Provisional `coverage='total'` |

**Recommendation.** Keep A. Teach one path from a proven complete literal or comprehension to a direct local lookup, then show `totaldict` when a missing entry should fail at construction or be forbidden by a parameter, return, or field. Take D58's exact-constant and exhaustive-comprehension rules as given. The strongest counterargument is David's local editing experience. He wrote the ordinary container and supplied all keys, yet had to discover another name and duplicate the initialization. The narrowed-text version of his complete comprehension now runs with ordinary `dict` in this checkout. Plain literal tables and merge results still have proof gaps. A total-by-default annotation would make omitted entries fail at the initializer, even before a read. An explicit `totaldict` annotation already gives that behavior where the caller wants that promise.

## Survey

| Scope | Total (a) | Sparse (b) | Open or unsupported (c) | Wanted total (d) | Sites |
|---|---:|---:|---:|---:|---:|
| Library Dewy sources | 0 | 0 | 23 | 0 | 23 |
| Examples | 0 | 0 | 2 | 0 | 2 |
| Benchmarks | 0 | 0 | 6 | 0 | 6 |
| Site Dewy code blocks, landing examples and playground | 2 | 0 | 19 | 0 | 21 |
| AoC solutions, dogfood and probes | 13 | 0 | 5 | 1 | 19 |
| Tests, all written type sites | 42 | 5 | 1,042 | 0 | 1,089 |
| Tests, inferred constructors in sampled paths | 2 | 4 | 72 | 0 | 78 |
| **Total** | **59** | **9** | **1,169** | **1** | **1,238** |

- Counted one site per written `dict<…>` or `totaldict<…>`, including parameters, returns, nested type arguments and explicit constructors. A typed initializer contributes its type sites. Counted separately the unannotated `[key -> value]` literals and comprehensions, including inline arguments. Reads, loops, copies and method calls use their existing site. Site prose and non-Dewy code, commented hover output, and copies of the same AoC files in scratch are excluded. File path references from the playground count with their original example.
- Typed test sites were counted across the tracked test tree and classified by key domain, inspecting uncommon key types and finite constructors. The inferred test sample covers `tests/cases/dictionary`, `finite_dict_coverage`, `text_collection_length`, `dogfood/51_adventure.dewy` and `tests/legacy_corpus/e2e/{dict*,total_dicts}.dewy`. These selected tests overrepresent dictionary behavior and deliberate failure. Counts are site counts, so a signature and an initializer for the same logical table can both contribute.
- Full finite literals and covering comprehensions are (a), including `let` values that start full and can subsequently lose a key. A `totaldict` parameter counts as a total contract. Three of the nine (b) sites deliberately omit entries to test rejection. `bool` is mathematically finite, and the one map listing both boolean keys counts as (a), even though the current explicit type does not admit bare `bool`. Bucket (c) includes four unconstrained generic test key sites and two rejected total annotations with an unsupported domain (`string` and a wide integer refinement). Ordinary unrefined integer types serve as open keys in this survey, including fixed-width integers for which the compiler exposes no practically enumerable domain by default.
- (d) requires evidence that presence should already be proven. A zero fallback for an unseen word, a missing per-room exit, and a token mix that only renders observed kinds all model real absence. Day 1's adapter-gap histogram is a plausible second finite use after narrowing the key to the valid gaps, but its explicit zero handling has legitimate sparse semantics. D58's projection probe first builds an ordinary dictionary with inferred text keys and separately requests a finite contract. It is counted once as open and once as a total contract request.
- The compiler's own Dewy sources, outside the user-code totals, add 987 written type sites. One is a finite table populated lazily under runtime checks and then indexed as complete (`fz_op_codes`). The other 986 use open or unconstrained keys. This corroborates the open-key case in a large program without making compiler bookkeeping the basis of the decision. [Compiler instruction codes](../../../../compiler/fused_ir.dewy:14)

Representative source

| Bucket | Line |
|---|---|
| (a) | `let counts:totaldict<Waypoint int> = ['r'->0 'o'->0 'y'->0 'g'->0 'b'->0 'v'->0]` [David's part 2](../../../../docs/design/proposals/advent-of-code/day02-part2.dewy:8) |
| (a) | `const costs:dict<Waypoint int> = [loop w in waypoints w -> 3]` [Coverage test](../../../../tests/cases/finite_dict_coverage/constant_array.dewy:3) |
| (a) | `choices:totaldict<Setting array<string>> =` [Website settings validator](../../../../site/static/index.html:238) |
| (b) | `exits:dict<Direction string>` and `['north'->"hall"]` [Room schema](../../../../tests/cases/dogfood/51_adventure.dewy:9), [room initializer](../../../../tests/cases/dogfood/51_adventure.dewy:89) |
| (b) | `let counts:dict<Kind int> = []` followed by a zero fallback and a report over observed kinds [Text normalizer](../../../../tests/cases/dogfood/65_text_normalizer.dewy:94) |
| (c) | `let counts: dict<int int> = []` uses keys discovered in input [David's day 1](../../../../docs/design/proposals/advent-of-code/day01-solution.dewy:2) |
| (c) | `let edges:dict<int64 array<int64>>=[]` for sparse vertex IDs [Graph benchmark](../../../../bench/graph.dewy:13) |
| (c) | `let dist:dict<Point int64> = [start->0]` [Pathfinder dogfood](../../../../tests/cases/dogfood/28_pathfinding.dewy:65) |
| (c) | `let counts:dict<string int64>=[]` [Word-count benchmark](../../../../bench/dict_words.dewy:10) |
| (d) | `let counts: dict<Waypoint int> = [loop w in waypoints w->0]`, then `$runtime_assert i in? counts` [David's original day 2](../../../../docs/design/proposals/advent-of-code/day02-solution.dewy:24) |

## Current contract and implementation

- `dict<K V>` admits any subset of `K`. `d[k]`, updates and `pop(k)` need membership evidence. A guard, earlier store, observed key, or coverage fact can provide it. `get` returns an optional value, and `get` of an optional value can distinguish a missing key from a present `none`. A proof of coverage only applies once the query key has type `K`. [Language guide](../../../../docs/LANGUAGE.md:929), [optional values](../../../../docs/LANGUAGE.md:3272)
- `totaldict<K V>` is represented as a refinement of the same map. The supported domain includes string-literal unions and bounded integer refinements with at most 4096 steps per interval. The checker admits full literals, supported exhaustive comprehensions, already total values and some exactly initialized constants. The diagnostic already suggests `totaldict` at some unproven reads and offers narrowing for a known constant table with open text keys. [Domain enumeration](../../../../compiler/refine_keys.dewy:8), [coercion](../../../../compiler/refine_rare.dewy:76), [coverage](../../../../compiler/map_coverage.dewy:119), [lookup diagnostic](../../../../compiler/witness_ops.dewy:1216)
- Local inference and an explicit contract were already described in the archived reference (`archive/master-pre-restart:site/reference/src/arrays-and-containers.md`, around line 87). `resources/discussion_points.md` and the current design docs yielded no prior `partialdict` spelling. The standing decisions favor the right design and no migration shims. D58's coverage rules add no dictionary name. Its `union_of` and `chars=` questions cover deriving the domain and typing the input. Derive a domain from the table when the table defines it. Declare an independent domain when a missing protocol case or transition should be an error. [Decision ledger](../../../../docs/design/decisions.md:311), [design rule](../../../../docs/design/decisions.md:539), [D58](../../../../docs/design/open_decisions.md:2377)

An open-key table with finite storage can give a value for every string only by introducing another behavior, such as a default function. A default read produces an answer for an absent key. A coverage invariant guarantees a stored entry for every admitted key, so membership, enumeration, updates and `length` all reflect it. Choosing `0`, `none`, a freshly allocated list or an arbitrary value for a missing entry changes those semantics. All options here keep absence and defaults explicit.

## Options

The examples use the typed `order` and validated `program` from David's part 2. The open-key case uses the word-count pattern from the benchmark and playground.

### A. Keep `dict` and `totaldict`

```dewy
let counts:totaldict<Waypoint int> = [loop w in order w -> 0]
loop w in program counts[w] += 1

let words:dict<string int> = []
loop w in text.split(' ') words[w] = (words.get(w) ?? 0) + 1
```

- For an ordinary local table, `let counts:dict<Waypoint int> = …` can already infer coverage from this construction. The explicit total annotation pins the requirement and gives errors for missing entries before any read. Teach both, and have a failed proof name the missing keys or the construction or mutation that makes them uncertain. If `K` is open, show `.get` and a membership guard. A known fixed table can also expose its finite key type and narrow caller input once.
- Insertion into a plain map proves that key. Insertion at a valid key in a total map updates an existing slot. A plain map can delete and keeps just the surviving facts. A declared total map must forbid every key-removing route, including `remove`, `pop` even with a default, `clear`, an incomplete whole-value overwrite and lends to a callee that may remove keys. Replacement with another total value is fine. Treat mistakes in enforcing this as invariant bugs independently of names.
- Right-biased merge gives the union of input keys. When both operands have valid keys of the same `K`, either total operand suffices. Combined proof of two sparse operands is also valid if every key is covered. An optional value of `none` in the right map replaces the value and still leaves the key present. Use a complete construction or handle missing separately where this transfer is unavailable. A loop over the exhaustive source with exactly one entry per member has the direct comprehension path. A loop driven by incoming data, filtered, or allowed to exit early needs a coverage proof or remains partial.
- An API taking either kind accepts a plain `dict<K V>` by value and uses `.get`, a guard or entry iteration. An API that requires every key takes `totaldict<K V>`. Mutable lends use the full contract and need to preserve it. The common case is the shortest named type and obvious absence handling. The adjustment is one existing annotation when completeness needs enforcement. A successful proof removes the membership obligation. It still uses the ordinary map lookup. Keep proof analysis demand-driven and leave any dense storage optimization to a separate measured choice.

### B. Give the names to the opposite types

```dewy
let counts:dict<Waypoint int> = [loop w in order w -> 0]
loop w in program counts[w] += 1

let words:partialdict<string int> = []
loop w in text.split(' ') words[w] = (words.get(w) ?? 0) + 1
```

- In the strict version `dict<string int>` fails as a type. Arbitrary-word maps, graphs, caches and generic containers use provisional `partialdict`. Open literals can infer that type. The nominal guarantees have A's mutation and merge rules. A sparse finite table is spelled `partialdict<Lane string>`. That type permits any subset, including all keys. Build an incrementally filled table as `partialdict`, then prove coverage at a `dict` boundary. Both forms are accepted by a read-only/general parameter typed `partialdict`, and a mutable total borrow needs the total contract.
- A conditional version could make `dict<string int>` partial and `dict<Waypoint int>` always exhaustive, with `partialdict` only for finite domains with holes. This saves the common open spelling but makes `@d:dict<K V>` change mutation rules with `K`. It also makes the compiler's domain eligibility boundary observable in the default contract. A map that gets a more precise key type can require a different name or gain a ban on `remove`. This conditional variant is worse for the common path and harder to adjust.
- The strict version optimizes a small but real use and makes omissions hard to miss there. Its cost is on the common path. The longest name now describes how almost everyone builds an ordinary dictionary. This judgment follows the workload and the generic rules, independent of any update to existing source files.

### C. One `dict`, with coverage as a fact

```dewy
let counts:dict<Waypoint int> = [loop w in order w -> 0]
loop w in program counts[w] += 1

let words:dict<string int> = []
loop w in text.split(' ') words[w] = (words.get(w) ?? 0) + 1
```

- Literal/comprehension coverage, addition, merge and definite stores can prove direct reads. A join keeps facts true on every incoming path. A possible deletion kills the coverage fact and any possibly removed member. `pop(k)` requires presence, then makes that key absent. Deletion changes the flow facts of that value while `dict<K V>` remains its static type. By-value copies keep independent facts. Calls with unknown `@` effects discard affected facts.
- A plain parameter accepts either shape and still needs membership evidence. With no surface contract, `fare_of(policy:dict<Rider int> rider:Rider)` cannot promise a plain `int` by bracket lookup. It can return `int?`, accept a fixed record, move the lookup to the caller, or use a function returning a known fare for each rider. A per-key membership contract would cover one lookup. The straightforward existing refinement spelling did not prove the indexing operation in this probe. A guard inside the helper works today. These adjustments change the interface or add explicit handling. Inferring a public contract from current call sites couples its meaning to callers, and can fail for library functions, function values and separate modules.
- The open-key and small local paths are ergonomic. With a deliberately exhaustive table, forgetting a key fails only when a later read demands coverage. A record field or callback signature has nowhere to declare the same dictionary invariant. C already exists as the local half of A. Removing the explicit promise gains little in the common path and makes this adjustment expensive.

### D. A named coverage contract on `dict`

```dewy
let counts:dict<Waypoint int coverage='total'> = [loop w in order w -> 0]
loop w in program counts[w] += 1

let words:dict<string int> = []
loop w in text.split(' ') words[w] = (words.get(w) ?? 0) + 1
```

- `coverage='total'` is provisional. The named generic argument uses an existing form. Its accepted option and meaning would be new. The ordinary `dict<K V>` type always admits partial values. Exact literals, exhaustive comprehensions and sound merge or loop coverage can establish the contract. Total fields and writable parameters forbid operations that could lose entries. A plain by-value parameter accepts either with the weaker promise. A mutable borrow must preserve its original coverage requirements.
- This makes the coverage promise resemble an array length contract and gives the common open case the same ergonomic path as A and C. The fallback is to omit the option where absence is intentional. The option is longer for the same one bit of meaning. An intersection spelling would also need a language-level predicate and an unambiguous rule for attaching it to the map. There is no second use here that earns a new spelling. A three-field config with differently typed fields is an ordinary record. Sparse overrides and data-driven lookup still merit the dictionary.

## Precedent

- Python `dict` is sparse. `defaultdict` can insert on a missing subscript and `Counter` reads missing counts as zero. Both make defaulting convenient. [Python collections](https://docs.python.org/3/library/collections.html#collections.defaultdict)
- Go maps return the value type's zero for an absent key, and the comma-ok form distinguishes absence. [Go specification](https://go.dev/ref/spec#Index_expressions)
- TypeScript `Record<FiniteUnion,V>` requires the named properties, `Partial<Record<…>>` makes them optional, and `noUncheckedIndexedAccess` adds `undefined` to undeclared index-signature reads such as an open `Record<string,V>`. [Utility types](https://www.typescriptlang.org/docs/handbook/utility-types.html), [checked index access](https://www.typescriptlang.org/tsconfig/noUncheckedIndexedAccess.html)
- Rust `HashMap::get` returns `Option` and `entry` supports insertion and updates. The `enum-map` crate separately provides an array-backed `EnumMap` with a value for every enum key. [HashMap](https://doc.rust-lang.org/std/collections/struct.HashMap.html), [enum-map](https://docs.rs/enum-map/latest/enum_map/)
- Swift's ordinary dictionary subscript returns an optional. The `default:` subscript supports readable fallbacks and in-place counting. [Dictionary](https://developer.apple.com/documentation/swift/dictionary), [default subscript](https://developer.apple.com/documentation/swift/dictionary/subscript(_:default:))
- Java's `EnumMap` restricts keys to one enum and still supports empty maps and removal. Kotlin/JVM can use that same Java class and Kotlin can enumerate an enum through `entries`. [Java EnumMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html), [Kotlin enum entries](https://kotlinlang.org/docs/enum-classes.html)
- Zig uses `std.EnumArray` for a value per enum member and `std.EnumMap` for a potentially sparse enum-keyed table with optional lookup. [Zig standard library source](https://github.com/ziglang/zig/blob/master/lib/std/enums.zig)
- Haskell `Data.Map` offers total lookup functions such as `lookup` and `!?` by returning `Maybe`. Plain `!` is partial. An exhaustive function `K -> V` can encode a full finite table. [Containers map guide](https://github.com/haskell/containers/blob/master/containers/docs/map.rst)
- Lean's `Fin n` carries its bound. A function `Fin n → V` assigns a value to every index and can model a total finite table with no missing-key result. [Lean finite natural numbers](https://lean-lang.org/doc/reference/latest/Basic-Types/Finite-Natural-Numbers/)

## Dogfood

See [status-quo programs](programs/a-status-quo/) and [inference-only programs](programs/c-inference/). Each pair implements the same task with fixed sample data. The fare-policy pair exposes the interface difference directly. The programs focus on maps, so waypoint input is already validated. Separate edge probes exercise the current checker.

Scores are in the order **obvious / discoverable / concise / safe by default / complete**. A 5 means the straightforward code meets the task with the stated promises. A 4 means there is a small cost to spell, find or prove. A 3 means there is an extra runtime check, a weaker interface, or a materially different representation. The scores describe the intended designs. They assume the total contract is enforced, including deletion and mutable lends. The run results below show where the current checker diverges.

| Program | A | C | What drove the scores |
|---|---|---|---|
| 01 Waypoint counts | 5/4/5/5/5 | 5/4/5/5/5 | A names the invariant. C relies on the exact order proving all keys. Both report zero-count colors, and both need an example in the guide. |
| 02 Word count | 5/5/4/5/5 | 5/5/4/5/5 | A single explicit defaulted increment handles insertion. The final missing-word read should still return zero. |
| 03 Config overlay | 5/4/4/5/5 | 5/4/5/5/5 | A enumerates the finite domain and consults sparse overrides. C's intended right-biased merge can retain the defaults' key coverage automatically. |
| 04 Adjacency list | 5/5/4/5/5 | 5/5/4/5/5 | A guard and store initialize a bucket. Missing edges give degree zero. The graph's node IDs come from data. |
| 05 Quote memo | 5/5/5/5/5 | 5/5/5/5/5 | `get`, early return and one store. The lending `@` shows the only shared place. |
| 06 Inventory | 5/5/5/5/5 | 5/5/5/5/5 | A missing SKU is distinct from a row with stock. Shipping all items removes the row. |
| 07 Door states | 5/4/5/5/5 | 5/4/5/5/4 | A demands every transition even if a future caller never reads a new state. C checks only the operations that require the key. |
| 08 Severity histogram | 5/4/5/5/5 | 5/4/5/5/5 | `members(Severity)` builds every bin. No per-update presence test. The enumeration order is explicit in both. |
| 09 Review queue | 5/5/5/5/5 | 5/5/5/5/5 | Known lanes may have no pending item. A successful pop leaves the lane vacant. |
| 10 Fare policy | 5/4/5/5/5 | 4/5/4/4/3 | A rejects an incomplete fare policy at the call. C's `get` is trap-free but accepts an incomplete policy and moves error handling into every client that expected a fare. |
| 11 Optional contacts | 5/4/5/5/5 | 5/4/5/5/4 | The table always has both channels and explicitly stores `none` for a disabled channel. A makes that schema persistent. |
| 12 Roster from input | 5/4/4/5/5 | 5/4/4/5/5 | A runtime list can omit shifts. Both group the input, report completeness separately and show a missing assignment explicitly. |

Refinements tried in this round

- Starting bins from a known ordered collection shortens the waypoint constructor and keeps cycle order. `members` shortens the severity constructor when the user has no order of their own. This improves the literal version in both options. The existing `totaldict` hint appears in some cases. It did not appear in the failed finite-key examples here. Give it also when the receiver domain itself is finite and include the reason coverage is unproven.
- The word count uses one assignment from `get` and an explicit zero. The adjacency list needs a stored mutable adjacency list, so it still uses a guard and an insert. A default read alone cannot supply that place. The roster's optional output reflects genuinely unassigned shifts.
- The overlay tries a right-biased merge and the explicit exhaustive construction. The fare-policy version of C tries an optional return. A record or exhaustive function can restore its guarantee when the structure itself is fixed. Both change how clients provide the policy. A still carries the promise on a caller-supplied dictionary.

### Five-language comparison

These are the idioms used as comparators for the grades. They are design comparisons of the same workload.

| Task | Python | Go | Rust | TypeScript | Swift |
|---|---|---|---|---|---|
| 01 Waypoints | `Counter(program)` plus iteration over the ordered alphabet shows zeroes. Domain validation is separate. | Fixed array with validated character-to-index mapping, or a map whose open reads default to zero. | Parse an enum, then use an array or `EnumMap`, and keep the cycle sequence separately. | `Record<Waypoint, number>` checks that every bin is seeded. Runtime text still requires validation. | A failable enum parser and a defaulted subscript count entries. `allCases` includes zeroes in the report. |
| 02 Words | `Counter(text.split())` expresses the whole count. | `m[w]++` uses the zero behavior for unseen keys. | `*m.entry(w).or_default() += 1` is one insertion/update. | `m.set(w, (m.get(w) ?? 0) + 1)` expresses the default. | `m[w, default: 0] += 1` is a single defaulted update. |
| 03 Config | `defaults \| overrides` is short. A malformed input key can still become an extra entry. | Copy defaults, overlay incoming entries and validate keys. A typed struct is more explicit for a fixed schema. | Keep defaults in a struct or `EnumMap`, apply sparse overrides by iterating. | Use `Record<Setting,number>`, `Partial<Record<Setting,number>>` and object spread. | `merging` with a right-wins closure handles both maps, though subscript reads still produce optionals. |
| 04 Graph | `defaultdict(list)` makes bucket updates short and inserts on missing access. | `m[u] = append(m[u], v)` works because absent slices read as nil. | `entry(u).or_default().push(v)` gives the stored vector. | Use `Map<string,string[]>` and get a bucket or make and insert one. | `m[u, default: []].append(v)` updates the stored list. |
| 05 Memo | `if x in cache` then subscript, or `lru_cache` for pure functions. | Use comma-ok so a cached zero remains a hit. | `entry(x).or_insert_with(...)` computes only on a miss. | `Map.get` with an `undefined` check, then `.set`. | `if let hit = cache[x]` keeps zero distinct from absence. |
| 06 Inventory | Guard for sufficient stock, then use `get` and `del` or `pop`. | Use comma-ok and `delete`. Copying a map binding shares storage. | `get_mut` or `entry` distinguishes a vacant stock item. | `Map.get` and `Map.delete` keep SKU absence explicit. | Use optional lookup and `removeValue(forKey:)`. Copying preserves value semantics. |
| 07 Doors | A `match` on an enum or a dict with external completeness checking. | A switch on a named integer enum accepts omissions unless checked separately. | An exhaustive `match` or an `EnumMap` constructor gives every transition. | A `Record<Door, Door>` flags a missing key at declaration. | An exhaustive enum `switch` avoids partial dictionary lookup. |
| 08 Severity | `Counter` plus a loop over all enum cases fills the report. | An array indexed by contiguous enum values gives dense bins. A case list drives the report. | `EnumMap<Severity, usize>` gives one slot per key. | Initialize an exhaustive `Record`, or validate the result of dynamic construction. | `CaseIterable` with a dictionary reports all cases, but reads remain optional. |
| 09 Queue | `dict.pop(lane, fallback)` is a direct sparse removal. | Lookup with comma-ok, then `delete`. | `remove(&lane).unwrap_or(...)` returns the item or default. | Get the item before `Map.delete`, which returns a boolean. | `removeValue(forKey:) ?? fallback` is direct. |
| 10 Fares | A runtime-validated map or a `TypedDict` with named required fields. | A struct with named fields supports safe field reads, with zero values permitted for uninitialized fields. | `EnumMap<Rider, u32>` or an exhaustive fare function carries the promise across calls. | `Record<Rider, number>` states the required keys in the parameter. | A policy struct with an enum switch carries the promise. A `Dictionary` lookup stays optional. |
| 11 Contacts | `dict` needs a sentinel or membership test to distinguish missing from stored `None`. | `map[Channel]*string` with comma-ok distinguishes a missing key from nil. | Total storage over `Option<String>` gives exactly one optional per channel. | `Record<Channel, string \| null>` distinguishes `null` from an absent property. | Use an enum switch or record of optionals. A dictionary subscript over optional values has an outer optional for key presence. |
| 12 Roster | Dict comprehension with an explicit completeness check. | Populate a map, then use comma-ok for both known shifts. | Collect into `HashMap<Shift, Person>` and check both keys. | `Partial<Record<Shift, Person>>` models unfilled slots. | Build a dictionary and handle missing shifts through the optional subscript. |

### Verification


Ran both versions of all 12 tasks against checkout `821cc996b`, using one shared test slot. All 12 A programs produced the expected output. Nine C programs did too. The C targets for 03, 07 and 11 were rejected at their first unproven read. They exercise a merged table, an exhaustive constant literal, and an exhaustive mutable literal with optional values, respectively. These programs model C's intended coverage. Three rewrites using ordinary `dict` and exhaustive comprehensions also ran and matched their expected outputs. [Overlay](programs/c-inference/03_config_overlay_today.dewy), [state machine](programs/c-inference/07_door_state_machine_today.dewy), [optional contacts](programs/c-inference/11_optional_contacts_today.dewy) The fare-policy prototype uses `get` and therefore runs with the current compiler while showing the weaker C interface.

| Check | Observed in the current checkout |
|---|---|
| Day 2's construction | The coverage probe built the waypoint array from the original asserted literal text and counted by typed waypoint with an ordinary `dict`. The expected six counts printed, with no map membership assertion. [Waypoint probe](programs/probes/17_d58_literal_text_source.dewy) |
| Mutation of declared total maps | Direct `pop` was rejected. Direct `remove` on `totaldict` succeeded and a subsequent lookup through a total parameter panicked. Passing `@table` to a plain mutable `dict` parameter also allowed a clear and a later panic. Passing by value and removing from the copy left the original key intact. Key-preserving entry places must remain usable. [Remove](programs/probes/01_deletion_contract_remove.dewy), [pop](programs/probes/02_deletion_contract_pop.dewy), [mutable argument](programs/probes/06_total_widened_place.dewy), [value argument](programs/probes/15_by_value_widening.dewy) |
| Coverage after a mutation | Removing a key from a plain map built by an exhaustive comprehension invalidated a subsequent arbitrary-key read. The diagnostic pointed at the mutation. [Plain map deletion](programs/probes/03_plain_inference_after_remove.dewy) |
| Literal and boundary | A fully annotated constant plain map converted to `totaldict`. A mutable plain map with the same initializer failed conversion to a total parameter. A separate local plain-literal read also failed. The covered comprehension is currently the reliable inference path in these programs. [Exact constant](programs/probes/11_full_const_move_to_contract.dewy), [mutable argument](programs/probes/04_proved_local_conversion.dewy), [local literal](programs/probes/10_plain_full_literal_local.dewy) |
| Merge and loop fill | Merging two complementary finite maps failed to prove the resulting read. Merging a declared total map and a compatible partial map failed conversion back to `totaldict`. Filling an initially empty map in a statement loop and reading arbitrary `k:Key` failed too. A direct exhaustive comprehension works for this construction. [Complementary merge](programs/probes/05_finite_merge_index.dewy), [merge with total input](programs/probes/13_total_plus_partial.dewy), [loop fill](programs/probes/08_loop_fill_dynamic_read.dewy) |
| Domains and D58 | The unannotated string-key literal accepted insertion of a new key. Explicit total annotations rejected `string`, bare `bool`, bare `uint8` and `never`. The last is a missing case for the vacuous empty-domain design of D58. The exact *untyped* constant with two keys and two values failed conversion, while the already typed constant passed. Agreement with the target key and value domains needs to be proved from the initializer under D58. [Open literal](programs/probes/09_unannotated_open.dewy), [boolean](programs/probes/07_boolean_contract.dewy), [empty domain](programs/probes/18_empty_domain.dewy), [exact untyped constant](programs/probes/16_d58_exact_untyped_const.dewy) |

The two key-removing paths are demonstrated invariant bugs under A, B and D. The checker currently special-cases `pop` and `clear` on a declared total receiver, and also specifically permits a total mutable place to pass to the plain map representation. Enforce the total contract on all mutating paths, while keeping value-only writes and safe entry places. Keep D58's coverage work in its own scope. [Member dispatch](../../../../compiler/call_shape_queries.dewy:97), [mutable argument conversion](../../../../compiler/checker_call_convert.dewy:608)
