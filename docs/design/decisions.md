# Decisions

David's standing decisions on Dewy's surface and semantics. This file is the
ledger: a decision that has an owning design doc keeps one or two lines here
(the decision, its date, a link), and the full rule lives in that doc, in the
section linked. ROADMAP.md lists them in one line each.

## Owned by a design doc

- No traps by default (2026-10-21; supersedes "ordinary code keeps runtime
  checks"): every partial operation is proven, handled as a value, or checked
  with `$runtime_assert`; `$runtime_checks` is the production opt-in; runtime
  failures leak no data (2026-10-23).
  [no_traps.md](no_traps.md#decided-rules)
- Safety configuration (2026-10-21, 2026-10-23): orthogonal boolean metatags and
  library bundles on a loosest-to-strictest ladder; `$no_hidden_costs` is the
  strict lane; `$bulletproof` is the strictest bundle; the counter progress
  axiom and `$no_nan`. [assumptions.md](assumptions.md#decided-rules)
- The `panics` effect (2026-10-23): inferred, visible in rows, forbidden by
  `& no panics`. [effects.md](effects.md#decided-rules)
- Concurrency (2026-10-21; spellings provisional), `Send`/`Sync`, `secret<T>`
  and the multi-lock spelling (2026-10-23):
  [safety_and_concurrency.md](safety_and_concurrency.md#decided-rules).
  Deadlock freedom (adopted direction, 2026-10-23):
  [safety_and_concurrency.md](safety_and_concurrency.md#deadlock-freedom-adopted-direction-2026-10-23).
- Tensors (Q7, 2026-10-21): one `array` type with shape in the type, dot
  broadcasting, contiguous N-d literals; `end`/`new` reserved; `\` continues a
  line (2026-10-23); GPU placement is explicit and mixing devices is an error.
  [tensors.md](tensors.md#decided-rules)
- Allocation (Q4) and resources: an implicit context allocator, infallible
  unless `$explicit_allocation_failure`; no blanket exhaustion guarantee.
  [resource_exhaustion.md](resource_exhaustion.md#decided-rules)
- Fixed-width integers (2026-10-22; supersedes "`intN`/`uintN` wrap"):
  arithmetic is exact, storing is the proven narrowing, overflow policy is a
  type parameter; `transmute` for reinterpretation.
  [precision_inference.md](precision_inference.md#fixed-width-integers-2026-10-22)
- Inference precision: decimal literals adapt to context, exact rationals stay
  the default (2026-10-23), unannotated bindings keep the covering type
  (uniform precision, common parent).
  [precision_inference.md](precision_inference.md#decided-rules)
- Multi-expressions (2026-10-23; restores the reference), substitution
  invariance, unpacking, parameter patterns, `:>(int64 int64)`.
  [multi_expressions.md](multi_expressions.md)
- Juxtaposition multiplication (2026-10-23; restricted, type-directed rule,
  replaces the reference's general one; no spaced units).
  [juxtaposition.md](juxtaposition.md)
- Contained paths (2026-10-23): `SafePath`, `root.confine(p)` and the bool
  guard `root.contains(p)`, traversal warnings scoped by construction, no
  source/sink markers. [contained_paths.md](contained_paths.md)
- Refinements and invariants: partial operators are the idiom (2026-10-23);
  index-typed refinements deferred. [refinement.md](refinement.md#decided-rules)
- Ownership, places and closures: lifecycle hooks, places from handles
  (round 6), place-returning methods `:>@T`, closure capture writes
  (`$capture`). [ownership.md](ownership.md#decided-rules)
- FFI (`$extern`, `$export`, `$unsafe`), `$target` names and the `$build`
  namespace (2026-10-23). [self_hosting.md](self_hosting.md#decided-rules)
- Compiler architecture: lazy loading with no library image, and the compile
  speed framing (A: strangler-fig migration, tracks A to C).
  [compiler_architecture.md](compiler_architecture.md#decided-rules)
- Time: `month`/`year` combine only with real dates; long-term direction in
  [time.md](time.md).

## Standing decisions without a design doc


- `int`: arbitrary precision with word storage where proven. `intN`/`uintN` arithmetic is exact (see Fixed-width integers above).
- Zero-argument calls may omit or include the parentheses.
- A bare function name calls; `@fn` is the handle.
- Boolean metatags accept `$tag`, `$tag = true`, `$tag = false`.
- Follow the reference: `+` never concatenates (strings use interpolation or
  `join`; containers `[xs... ys...]`; array `+` is reserved for elementwise
  math); bindings must be initialized before reads; `d.keys` is an
  insertion-ordered set; conversions preserve value (`uint64(x)` proven, or
  checked under `$runtime_checks`; raw bits need an explicit spelling); declared
  effect rows are contracts callers see.
- `$shadowable const` (module top level): inner scopes and importers may shadow
  it, and a plain `max = 3` there makes a new binding. The prelude uses it (no
  special prelude rule). Shadowing replaces the whole overload family; other
  consts can't be shadowed (the error suggests `let`).
- Loops: `loop x in xs` iterates the entry value (mutating `xs` is allowed and
  unseen); `loop x in @xs` iterates the place live (worklists). Changing the
  length of a by-value iterated container is a compile error with both fix-its.
  Steerable traversal belongs in the iterator protocol.
- Floats (Q8): strict IEEE 754 by default (NaN, ±Inf, signed zero and
  subnormals are values; no reassociation or FMA contraction; deterministic
  reduction order; value-preserving float→int; sorting by totalOrder).
  Orthogonal opt-ins: `$fast_math`, `$no_nan`, `$no_inf`, and the bundle
  `$finite_floats`.
- Imports (Q24, following the reference): `import p"x.dewy"` with no selection
  splats the module's top-level bindings (collisions are errors);
  `import p"x.dewy" as name` gives a namespace; selective imports pick names.
- Spelling policy (round 4): Dewy does not religiously enforce one spelling per
  operation. An extra spelling is allowed when it is well justified (e.g. a short
  form for a very common operation); unjustified aliases are avoided.
- Search results: `index_of` and `find` return `int | Missing`. `Missing` is a
  specific exception value, not `none` or -1.
- `main` returns `void | errors`. The error set is inferred unless annotated (an
  annotation fixes the order and documents it); no main special case. Scripts
  needing a code call `exit(n)`. Success exits 0. An error reaching `main` is
  printed and exits with a code assigned 1, 2, 3, … in the declaration order of
  the error kinds, up to 100 (101 is a failed runtime check). An error type may pin its code with an `exit_code`
  member. `dewy build --exit-codes` prints the table.
- Console: the prelude `console` object has `print`/`printl` and `info`
  (stdout), `warn`/`error` (stderr, coloured on a terminal) and `debug`
  (stderr, compiled out of release). Prelude `print`/`printl` are `$shadowable
  const` aliases of `console.print`/`console.printl`. The general form is
  `print(x file=stream)`, with `stdout`/`stderr` in the prelude; no
  `eprint`/`eprintl`. Colour only when the stream is a TTY; respect `NO_COLOR`
  and `FORCE_COLOR`/`CLICOLOR_FORCE`; program override, e.g.
  `console.color='auto'|'always'|'never'`.
- Slices follow no-traps: `xs[a..b)` must be proven in bounds. Explicit clamping
  is an in-index metatag, `xs[$clamp a..b)` (Python-style truncation).
- Helpers: adopt `is_empty`, prefix/suffix removal, graphemes as the default
  `chars`, `count(value)`, `lines`, `trim_start`/`trim_end`. `any`/`all` without
  a predicate apply only to `array<bool>` (idiom: `all(xs .>? 0)`). Drop `zip`
  (compound loops and `[A B]` cover it).
- `T?` fields default to `none` implicitly.
- Comparing a union with one of its members (`back =? n`) is plain true/false.
- No separate tuple concept: `[int64 string]` is an array type with per-position
  element types; a const array is a "tuple".
- Byte literals: `b'a'` is a `uint8`, `b"abc"` a byte array.
- `%` stays floored, with no mode metatag; alternatives are explicit: `mod(a b kind=…)` (below).
- Rounding: human-oriented types (rational, decimal, int division results)
  round half away from zero (`round(2.5)=3`, `round(-2.5)=-3`); floats follow
  IEEE ties-to-even. Both take `ties=` to override.
- Units (round 5): display is automatic, picking a sensible unit per kind, with
  likely display units chosen for derived expressions; `x as unit` overrides
  and converts (`l as inches`). Offset units do what people expect: `20°C` is a
  point, but read as a delta when added to or subtracted from a point
  (`start + 20°C`); point − point = delta; scaling works in the value's own
  unit. `(20°C as °F)` converts as a point (68°F), but as a delta (36°F) when
  used as a delta: infer delta-ness from use, or document the rule. Rational
  dimension exponents are allowed (V/√Hz), so `sqrt` of odd powers is valid.
- Offset units (amends round 5's "infer delta-ness from use"): a temperature
  written directly as an operand next to a point is a difference
  (`t + 20°C`). Computed and input values (readings, parsed or loaded
  values, results involving points) are points; adding two, comparing a
  point with a difference, and scaling a point are compile errors with
  fix-its (for averages: `mean[t1 t2]`; or subtract to form a difference).
  Point versus difference lives in the type, so `as °F` converts each
  correctly (a 20° difference is 36°F). Named differences have no dedicated
  spelling (no `Δ`): a difference is a subtraction of two points
  (`25°C - 5°C`) or plain kelvin (`5K`).
- Literal-only temperature bindings (amended 2026-10-23): a binding holding
  only temperature literals (`let rise = 20°C`) takes its kind from all of its
  uses, decided once per binding as in precision inference, so a use site
  never reinterprets it. A use only a difference allows (`t + rise`,
  `t -= rise`, `rise*2`, comparing with a difference) makes it a difference
  when no use needs a point (`rise <? t`, `rise - t`); uses either kind
  allows (`t - rise`) don't decide, and an undecided binding is a point.
  Conflicting uses warn, naming both; the binding stays a point (what a
  temperature written in a unit is, and what an undecided one is) and each
  difference use reads it as a difference, as it would the literal.
- Quantities print without a space: `1500m`, `20°C`.
- Iterator control: bind the iterator and loop over its place:
  `let w = tree.walk` then `loop node in @w { if skip?(node) w.skip_children }`;
  also `w.seek(i)`. A one-line binding form may come later (`as` is conversion).
- `mod(a b)` is a free function with `kind='floor'` (default, same as `%`),
  `'euclid'` or `'trunc'`. Not `rem`, not a method.
- Indexed iteration is always `loop i in 0.. and x in xs`: no `enumerate`, no
  `indexed`.
- File helpers are `Path` methods: `p.copy_to(q)`, `p.rename(q)`, `p.make_dirs`,
  `p.walk`, `p.glob"*.dewy"`, `p.size`, `p.modified`, `p.chmod(...)`; `env`
  stays in the prelude.
- An ambiguous partial application of an overloaded function is a compile error
  asking for an annotation.
- Printing details: approved as provisionally implemented.
- Tests: one process per `$test`; `--json` stays provisional.
- Escapes: an unknown escape of a letter or digit (`\N`) is an error; any ASCII
  punctuation may be escaped to itself (`\}`, `\{`, `\'`, `\"`, `\\`).
- `and=`/`or=` short-circuit: `a and= f()` means `a = a and f()`.
- `main` is optional: without it a file runs top to bottom as a script; with it,
  `main` runs automatically exactly once; an explicit top-level `main()` call is
  an error (recursion inside `main` is fine).
- A splat import that shadows a prelude name warns, naming both sources; the
  warning goes away when the name is selected explicitly or the module is
  imported `as`. Splat imports stay.
- Big-int parsing limit: `to_int(s max_digits=…)`, default about 1M digits,
  returns an error value beyond it (as Python did for CVE-2020-10735);
  conversion in both directions is subquadratic.
- The current compiler's implementation language is Sloppy (`.jo` is its file
  extension); docs and diagnostics name it accurately, never "Jo".
- Follow-ups (decided 2026-10-23): the site tagline is "Python-like ease.
  C-like speed. Safer than Rust.", backed by a page of concrete differences. The
  game library's vector magnitude is `v.norm` (MATLAB/Julia/NumPy term;
  extends to `v.norm(p=1)` and matrix norms); the free `length(v)` is removed,
  and `.length` means element count everywhere.
- Decided 2026-10-23 (answers, corrections, batch 13 and the small batch; the
  multi-expression, juxtaposition, path, place, metatag and fixed-width rules are
  in the owning docs above):
  - `regex(p)` returns `Regex | RegexError`; literal patterns are checked at
    compile time.
  - `s.byte_slice(a b)` (proven char boundaries) and `b.read<uint64>(i)`
    (proven in bounds, no `$unsafe`).
  - The float and net provisional sets are approved.
  - Delimited-argument calls `f[…]` and `printl'…'` are approved.
  - `to_int` returns a specific error kind saying why it failed (unparsable, too
    many digits, …) instead of `none`.
  - `??` defaults any exception value as well as `none` (`to_int(s) ?? 0`); the
    editor hover shows which failures a `??` covers.
  - Defaulting specific errors: `x ??<Missing|ParseError> 0` defaults only the
    listed exception types (and `none` if listed); other errors pass through.
    Plain `x ?? 0` defaults any exception and `none`.
  - Loops have exactly one form, `loop <condition> <body>`, and are not
    whitespace sensitive; an infinite loop is `loop true <body>`. The
    provisional "`loop { … }` loops forever" rule is removed.
  - No local precedence exception for `loop c in s as array<uint8>`. Operator
    precedence starts from the archived Python implementation's table, adjusted
    only where it would confuse; deviations are reported to David.
  - Precedence of `as` versus `in` is exactly the archived Python parser's; no
    special case for `loop c in s as …` (write `loop c in (s as array<uint8>)`).
  - Enums: string-literal unions are unordered from the user's perspective;
    internal numbering is a representation detail and must not leak across
    subset/superset unions.

## Ledger


- Bulletproof principle (David, 2026-10-23): "I want to be able to write an
  actually bulletproof program that accounts for every eventuality, with the
  compiler enforcing it." Every convenience axiom or assumption has a metatag
  that turns it off and demands the proof instead. They are tracked in one list
  ([assumptions.md](assumptions.md)) so the strictest configuration can be a
  library bundle.
- Compile speed: 250k lines/s single-threaded in the default build (200k
  minimum), on representative code. Parallelism is a bonus.
- Compile-speed metric (decided 2026-10-22): the goal stands at 200–250k lines/s
  single-threaded, default build, for every flagship (dunes and 101 included).
  Throughput counts EVERY source line the compiler processes for the build: the
  user's lines, plus the library lines it reaches after lazy pruning, plus
  generic-instance work charged to the lines that cause it (as Jai counts).
  Companion numbers: library fan-out (reached library lines and instantiated
  bodies per program), pushed down by the closure diet (pay-as-you-go runtime
  pieces, instances shared by representation); and hello-world latency ≤20 ms
  (tightened from ~50 ms). A user-only column may be reported, but the gated
  number counts all lines. Rejected: a per-machine library index (a precomputed
  cache) and making the game prelude an explicit import (it stays implicit and
  is made cheap by laziness). The library index scan must be near-free
  (memchr-class, no tokenizing what isn't reached).
- License and trademarks (decided 2026-10-22): the whole project (compiler,
  tools, standard library and runtime, docs, examples, VS Code extension) is
  Apache-2.0 WITH LLVM-exception (SPDX `Apache-2.0 WITH LLVM-exception`; the
  text is LLVM's LICENSE.TXT verbatim, in `LICENSE`). Why: the explicit patent
  grant with patent retaliation; one license, not a dual license, so there is
  no election gap; no attribution burden on compiled Dewy programs, since the
  LLVM exception covers the runtime and library portions embedded in object
  code; GPLv2 compatibility through the exception. No NOTICE file, so
  redistributors' section 4(d) obligations stay minimal, and no per-file
  headers. Toolchain packages ship the root `LICENSE` (never a NOTICE), plus
  `lib/std/unicode/LICENSE.txt` and `lib/game/assets/OFL.txt`. Trademark policy
  ([TRADEMARKS.md](../../TRADEMARKS.md)): "Dewy" and its logos are David
  Samson's trademarks. Accurate references, "written in Dewy"/"for Dewy" and
  redistributing unmodified official releases are free. Modified versions and
  forks need a different name and logo, must not imply official status, and
  may say "based on Dewy". "Dewy-compatible" requires passing the official
  conformance suite (acceptance ladder and test suite) for a stated version,
  named in the claim. Use in the name or branding of another language,
  implementation, distribution or product needs written permission.
- Versions: the language stays 0.0.0; the extension gets patch bumps only, at
  most one release a day.
- The open-question pass is complete (2026-10-21). Anything not covered follows
  the provisional-default rule: a recommendation plus reversibility,
  implemented provisionally and flagged.
- Approved provisional calls (2026-10-21): bundle definitions
  `$name = { $setting … }` with `$default_row` inside bundles; every failed
  runtime check (`$runtime_checks` and `$prototype`) exits 101, and `main`'s
  sequential error exit codes are capped at 100 so they never collide; `sorted`
  on sets returns an array; module-level `let x:T` with no value is allowed when
  `main` provably assigns it before any read; forbid-only rows check the body
  while callers see the inferred effects; distinct `@` parameters are disjoint
  for the solver; regex `find` returns `Match | Missing`.
- David's decisions of 2026-11-01 (batch 1; questions D1–D5 in
  [open_decisions.md](open_decisions.md)):
  - Import cycles (#140): allowed, under the rule "as if everything were one
    big file": a program that would work as one file must not break when split
    into modules, for declarations and module-level code alike. Initialization
    is ordered by dependency, as in one file; the only error is one a single
    file would also have (a genuine value cycle, or a use before
    initialization), and it names the chain. Considered: keep rejecting cycles
    that contain a `.dewy` module; allow cycles of declarations only. Reasons:
    maximum ergonomics, and splitting a file must never change its meaning.
    Design: [modules.md](modules.md).
  - Compile-speed target (#126c): every flagship reaches at least 200k
    lines/s. Considered: the panel aggregate reaching 200k with the worst
    flagship only tracked. Reasons: it is the honest reading of the goal, and
    the slowest flagships (the compiler itself, a systems program) are the
    workloads that matter.
  - Failed sends and new queues (#105 D3a–c), from
    [proposals/concurrency/stage4/](proposals/concurrency/stage4/):
    - D3a: a failed send returns `void | Unsent<T>`, with `.value` (the exact
      payload offered) and `.reason` (`Full`, `Closed`, `Busy` or
      `Canceled`); `Channel.send` returns this too. Considered: keeping
      `void | Closed | Canceled`. Reason: a failed send must never lose the
      value.
    - D3b: `spsc<T N>` with a consuming `.split` (no parentheses: zero-argument
      calls drop them everywhere) and the channel verbs.
    - D3c: `mpmc<T>(capacity)`; a non-waiting attempt that collides with
      another task returns `Busy`, rather than a misleading `Empty`.
  - Callbacks passed into parallel code (#114): inferred. A function that
    passes a callback parameter into parallel code gets "this argument must be
    parallel-safe" in its signature, checked at call sites like effects. An
    optional `$parallel_safe` only enforces the contract on exported APIs and
    is rejected on a function that takes no callback. Considered: requiring a
    tag before a function may pass a callback into `parallel`. Reason: no
    colored-function-style requirements on ordinary code.
  - On hold for one cohesive parallel/concurrent surface proposal
    ([proposals/concurrency/unified/](proposals/concurrency/unified/)):
    `select` (#105 D3d), `[concurrent x in xs …]` (#118), and any new loop- or
    capture-shaped concurrency construct. Reason: these should be designed
    together, not one construct at a time.
  - No legacy: Dewy has no users yet, so a design change keeps no
    compatibility shims, deprecation paths or old-form-to-new-form
    diagnostics; change it and update the tests and docs. "Use X instead"
    errors for spellings that never shipped are removed. Fix-its that teach
    Dewy over Python or C habits stay. Reason: there is nothing to migrate.
- Batch 2 from [open_decisions.md](open_decisions.md) (David, 2026-11-06):
  - **How questions are asked** (standing): a semantic question reaches David
    only if it fails one of two tests: (1) the common 80% path is easy,
    ergonomic and fast; (2) when the common path doesn't fit, adjusting it is
    straightforward. If both pass, the semantics are good and only the syntax is
    his to review. Reason: most questions asked him to arbitrate semantics that
    these tests already settle.
  - **Safety default direction** (standing, #108): vanilla Dewy doesn't need to
    be near `$bulletproof`, but a lot or all unsafety is opted into, not opted
    out of, unless there are strong, stated reasons for the reverse. Every tag's
    name must say what it does (safer or less safe, more or less proof, assume
    or ensure). Common crashes aren't possible unless opted in. Considered: the
    8 `$library.require_*`/`$prove_*` opt-outs as proposed; rejected as unclear
    and as requiring you to remember to opt out. Redesign:
    [proposals/bulletproof/](proposals/bulletproof/). Very large `parallel`
    ranges (D10h): `$no_assumed_bounds` rejects an unproven range of 2^63 or more
    values, with no new tag.
  - **Time core**, from [proposals/time/](proposals/time/):
    - `Instant` and `Duration` are 128-bit nanoseconds (D6). Considered: 64-bit,
      which covers only 1685–2269. Reasons: the 10,000-year priority;
      `width=64` stays available for compact columns.
    - `now` is a `ClockReading`: `now - start` is monotonic, `now + 5s` is a
      monotonic deadline, `.nominal` is the wall `Instant` (D7). Considered:
      subtraction on the wall clock, which lies when the wall clock is adjusted.
    - Time literals are checked at compile time and can't fail (D8).
    - `1day` and `1week` are calendar periods (D9), with good errors pointing to
      the right form. Considered: durations, which would make `1day` equal
      `24hour` and break substitution invariance.
    - `Gregorian` names the default calendar, since Dewy converts nothing
      implicitly. Considered: `ProlepticGregorian`.
    - Relative waits count actual time, with active/awake time opt-in.
    - Default rule data is pinned to the Dewy version, not a year. Considered:
      `rules_2026`.
    - If a zone-dependent operation has no explicit zone, the compiler warns which
      zone it assumed; `$time.zone = 'America/New_York'` is the explicit form.
    - `age` is explicit about which date is which, and `date - date` is a natural
      spelling. Considered: `birthdate.age(on=…)`, which relies on remembering an
      arbitrary order.
    - Separate `Appointment`, `Occurrence`, `Event` and `Observation` records,
      and v5's new names: provisional.
  - **Language version instead of editions:** a program declares the version it
    was written for, e.g. `$dewy.version = '0.1.0'`. Any current or later compiler
    compiles it as that version, warnings may mention later changes, and modules
    with different versions interoperate. Reason: "I want to be able to compile
    my old programs 100 years later." Considered: `$edition = 2026` and
    `$build.edition`.
  - **Loop copies stay writable** (D12, #139): writing to the copy in `loop x in xs`
    isn't an error, since changing the local copy can be exactly what's wanted, as
    when looping over integers. Considered: an error naming `loop @x in xs`.
  - **`[]` is an underspecified literal** (D13, #141): like `1`, it takes its type
    from context (an empty dict, array or possibly object). Considered: an array
    always, with a dict special case.
  - **`?? return x`, `?? break` and `?? continue`** (D14, #142), including with
    `??<E>` for narrower errors.
  - **Writing to a tuple slot at a runtime index** (D16, #137) is allowed whenever
    the operation is valid for every position it could reach, e.g. `t[i] += 1` on
    `[int64 int64|float64]` is fine and on `[int64 int64|string]` is an error.
    Considered: only when every position has the same type.
  - **Self-length refinements** (D17, #138): wanted, e.g.
    `array<int64<(<? parent.length)>>`.
  - **`from` stays a reserved keyword everywhere** (D18, #144). Considered: a
    contextual keyword.
  - **Formatting** (D19): `pad_center` is added (#134). Nested `"{x:<{w}}"` is
    rejected as brand-new syntax not patterned after anything in Dewy; dynamic
    formats use a higher-order format function
    (`resources/discussion_points.md`, "Format string specifiers") (#135). Width-only
    formats add no digits, so a rational `120` under `{x:>7}` prints `    120`
    (#136). `rational("19.99")` prints `19.99`.
  - **No `if let`** (D20, #143).
  - **Function types are idiomatically grouped with `()`** (D22 note): e.g.
    `f:(int:>int)` and `report:(array<int> :>void)`. `<>` stays valid: it is `()`
    that also constrains the inside to be types.
  - **`spsc` details** (D23, #146): `let [tx rx] = spsc<Message 64>.split`, without
    the redundant `()`. `$__consume__` is fine. The other calls are implementation
    choices, made for ergonomics, least surprise and fewest bugs.
  - **A program function hiding a library method warns, naming both** (D24).
    Considered: changing lookup; staying silent.
  - **Start-up reads** (D25): the first call to a function requires every value in
    its body to be defined by that point, or it's a compile error, even on a branch
    that wouldn't run. The exception would be a future compile-time exclusion (for
    OS or environment code). Considered: discarding proven-dead branches; a run-time
    check.
  - **Directions:** insulation R-values and anything computed with them must be
    effortless in units and interoperate with all other units. Metatags direct
    allowed resource use at a high level (e.g. single core).
  - Taken under the two-question test, without David's review (either can be
    overturned): `$capture @x` of an outer variable inside a task is a compile
    error (D26); `spawn` bodies infer their result so `or_throw` works (D27).
  - **Time zone with none given** (D15a): chosen at compile time, so you can say
    exactly the behavior you want. `$time.zone = 'America/New_York'` pins the whole
    program to one zone; `$time.zone = 'system'` uses the zone of the machine running
    the program; `$time.zone = 'build'` pins the build machine's zone. Rules are pinned
    at build unless `$time.zone_source = 'host'`. Unspecified means the running
    machine, with a warning naming the assumption. Considered: only pinning the name
    at build, which would make a binary built in New York report New York's date in Tokyo.
  - **What `$dewy.version` promises** (D15b): once Dewy has settled and has a first
    release, a program tagged with a compiler version always compiles with that
    version or any later compiler; all future compilers know how all past versions
    worked. Before that, the no-legacy rule stays. If an old version turns out to have
    a serious security problem, the program still compiles, with a very obvious warning
    and the steps to fix it. Considered: rare breaking changes for security, as in some
    other languages. No declaration compiles as the current version, with a warning and
    a fix-it that inserts one.
  - **Anything taking an interval uses range syntax** (D15d), so the bounds are
    unambiguous: `[a..b)`. Considered: `interval(a b)`, with a default to remember.
  - **UI direction:** a declarative layout interface like
    [Clay](https://github.com/nicbarker/clay). Nothing is built yet.
- Batch 3 from [open_decisions.md](open_decisions.md) (David, 2026-11-07):
  - **Names are tested cold** (standing): a proposed tag or member name is shown to
    models with no context, which guess what it does; names they read wrongly are
    replaced. Reason: names that need explaining fail their job.
  - **Parallel surface** (D4, partial; [proposals/concurrency/](proposals/concurrency/)):
    - Accepted: the three shapes, i.e. the loop `parallel x in xs { … }`, the
      comprehension `[parallel x in xs f(x)]` and the block `parallel { … }`;
      `tasks`; and the removals (`concurrent`, `spawn`, `concurrent g`,
      `spawn(g)`, `cancel(g)`, `TaskGroup`, `parallel_map`, `parallel_range`,
      `parallel_update`, the `select { … }` grammar).
    - Accepted: items may wait, including on each other, with the strategy
      inferred (C1). `or_throw` in an item leaves the enclosing function as it
      does anywhere, canceling the siblings; errors otherwise stay per-item
      values (C3).
    - Accepted: `select` is a library call paired with `match` (C5). Its
      signature is still being designed.
    - Directions, being designed in a v3 proposal:
      - metatags go in namespaces with unambiguous names (`$window` is too common
        a word), e.g. `$parallel.window = 8`;
      - `tree` in `sum` is a keyword-only argument;
      - an easy way to filter out error cases in general, e.g.
        `[parallel n in ns check(n) ?? void]`, only where dropping a value is coherent;
      - block items may depend on earlier ones, with the dependency graph worked
        out;
      - compute-only work runs to completion by default, and opting into
        cancellation is easy;
      - ranges should work wherever a sequence is enough;
      - no callback-style `op.then(f)`.
  - **Dates** (D15c): `age(born on=today)`, with `on` defaulting to today, and
    `Date - Date` gives a `Period`.
  - **`strict_today`** (D15e) is the careful form of `today`, returning
    `Date | AmbiguousToday | UnknownToday`; the separate `today_support` query is
    gone. Considered: `possible_todays`, `today_range`, `pedantic_today`.
  - **Safety defaults** (D10, partial; [proposals/bulletproof/](proposals/bulletproof/)):
    - Accepted: with no tags, ordinary failures (end of input, no display, bad
      files, no entropy) are values, not crashes. On success `window` should give a
      handle. Random bytes for non-security use should be separate from
      cryptographic ones that can fail.
    - `$no_deadlocks` means what it says (Q4). `serve` and `pipeline` lose their
      trusted status until a library gate proves them.
    - Names that stay: `$finite_floats`, `$prototype`, `$unsafe`, `$bulletproof`.
    - Removed: `$verify_protocols`, `$explicit_environment_failure`,
      `$explicit_graphics_failure`, `$prove_finite_inputs`.
    - Directions: permissions use the word `allow`, and should say what they
      allow (instead of `$panic_on_unproven`). Tags about a function's
      arguments go in an `$args.` namespace. Float constants should be intuitive
      for newer programmers.
- **Formatting** (D19e, David, 2026-11-07): `fmt` is the only formatter, a higher-order
  function taking a single pattern string (`f` is too common a name). The pattern narrows
  the input type the result accepts, so `fmt'.2f'` formats numbers and a mismatch is a
  compile error. It is used in interpolation as `printl'result is {fmt'.2f'x}'`, and
  idiomatically pre-built: `f0 = fmt'.2f'`. `{x:.2f}` is not valid Dewy, and
  `format(x spec)` goes too. Considered: keeping `{x:spec}` as shorthand.
  ([resources/discussion_points.md](../../resources/discussion_points.md), "Format
  string specifiers".)
- **D26 and D27 closed** (2026-11-07): the parallel v4 design carries both
  ([proposals/concurrency/unified/](proposals/concurrency/unified/)). A
  `group.spawn` task can't write outer variables, and `or_throw` in a spawned lambda
  forwards to its inferred result.
- Batch 4 from [open_decisions.md](open_decisions.md) (David, 2026-11-07):
  - **Orthogonality and context** (standing):
    - Spellings should be orthogonal unless there is a good reason not to be. "In general we should be striving for orthogonality where we can unless there's good reason to not be orthogonal."
    - Behavior should not depend on context unless there is a good reason. "In general I don't want to be introducing context sensitivity unless there's a good reason for it."
  - **`;` is the way to drop a value** (D10 Q2). Calls keep returning useful values (a handle from a call that starts something, the path from a write), and a statement that ignores one writes `;`, as the multi-expression rules already say. The earlier decision that a callback whose result is `void` only by context drops its values stands.
    - Considered: a `$discardable_result` contract on functions (receipts) whose results a statement could drop silently; and making writes return `void`.
    - Reason: "I don't want to allow there to be some special case just to skip `;` if `;` is the obvious way to suppress the value." Receipts would make the meaning of a statement depend on which function it calls.
    - [proposals/bulletproof/](proposals/bulletproof/), [proposals/integration/](proposals/integration/)
  - **`@(m.lock)` is the idiom** for the place a zero-argument method gives (D10 Q1). Inside `@( … )` the expression is ordinary, so a zero-argument method is called as it is everywhere else. `@(m.lock())` stays legal, and `@m.lock` is the method handle.
    - Considered: keeping the ownership doc's "write the optional parentheses".
    - Reason: the no-parentheses style then holds everywhere, with no exception for places.
    - [proposals/bulletproof/](proposals/bulletproof/)
  - **Narrowing never panics at run time** (D11 Q1). `let a:Action = s`, `s as Action`, and passing or returning text where a literal union or shaped type is expected are proven obligations, like `x as uint8`. `Action(s)` reads text and gives the failure as a value (`Action | ValidationError`).
    - This replaces LANGUAGE.md's "any other string is checked when the program runs".
    - Considered: keeping the run-time check.
    - Reason: "If that's just making some value fit within some narrower type, absolutely yes there should never be a runtime panic."
    - [proposals/string-shapes/](proposals/string-shapes/)
  - **`$parallel_safe` is deleted** (D22). Whether a callback is parallel-safe is inferred, shown in hover, printed signatures and generated docs, and checked at each call.
    - Considered: keeping it as an optional contract on exported functions (2026-11-01), or renaming it `$race_free`.
    - Reason: since items may wait, the tag means only race-free, and inference already enforces that with no tag.
    - [proposals/concurrency/unified/](proposals/concurrency/unified/)
  - **One rounding keyword, `rounding=`** (D31 Q3). It replaces `ties=` on `round`, and `round`, `quantize`, time's `round` and `fmt` share it.
    - Values: `'nearest_away'`, `'nearest_even'`, `'nearest_toward_zero'`, `'nearest_up'`, `'nearest_down'`, `'floor'`, `'ceil'`, `'toward_zero'` and `'away_from_zero'`.
    - The per-type defaults are unchanged: exact values round half away from zero and floats half to even, and `fmt` follows them.
    - `ties=` keeps only `select`'s fairness.
    - Considered: keeping `ties=` on `round` and using `rounding=` only for directed modes; and the spelling `half_up`, which cold readers read both as "toward +∞" and as "away from zero".
    - Reason: directed modes aren't tie rules, and one keyword with one meaning is easier to find.
    - [proposals/time/](proposals/time/)
  - **`x or_throw<E>` forwards only the failures matched by `E`** and leaves the rest in the value (D4 Q2), mirroring `??<E>`.
    - Considered: `or_throw_only<E>`, which cold readers read correctly, where all three read `or_throw<E>` as "throw an `E`".
    - Reason: orthogonality with `??<E>`. The docs teach the two together.
    - [proposals/concurrency/unified/](proposals/concurrency/unified/)
  - *Replaced on 2026-11-13 by "`Canceled` is no longer special in `??`" below: `??` and `or_throw` treat `Canceled` like any other failure; `??<~Canceled>` keeps it.* **`Canceled` passes through `??`** (D4 Q1). `??`, `?? void`, `?? return/break/continue` and `??<E>` (unless `E` names `Canceled`) don't default it, and a collector never holds it; it leaves the function as `or_throw` would. A program that wants Ctrl-C for itself catches it explicitly (`catch_ctrl_c`, D4 Q4).
    - Considered: `??` defaulting `Canceled` like any other failure, which turns Ctrl-C into a default value and lets a receive loop spin after cancellation.
    - Reason: Ctrl-C must never become a default value or a silent exit 0.
    - **Follow-up requested by David:** a metatag in `$bulletproof` that makes this explicit. The proposal is `$explicit_cancellation` (D4 Q1, open, name not yet cold-read).
    - [proposals/concurrency/unified/](proposals/concurrency/unified/)
  - **Entry points** (direction; it reshapes D31 Q2):
    - Only the `main` of the file given to the `dewy` command runs: `dewy somefile.dewy` runs `somefile.dewy`'s `main`, even if it imports files that define their own `main`. So any library file can carry a `main` as a local test script, like Python's `if __name__ == '__main__'` without the guard.
    - Program-wide settings (`$program.*`, the time-zone settings included) may be set at the top of the entry file, or inside a `main` function in any file. Inside a non-entry file's `main`, they apply only when that file is the entry, so a library can set up its own test configuration.
    - Considered: settings only at the top of the main file (the earlier `$program.*` rule); and D15a's freedom for modules and scopes to set their own zone when the main file sets none.
    - Reason: a library's own test run should need no separate file, and a library should never pick the zone of a program that imports it.
    - [proposals/integration/](proposals/integration/), [proposals/time/](proposals/time/)
  - **Naming style is studied separately** (D10 Q3): snake_case or Julia-style joined words. The proposed renames (`starts_with`/`ends_with` for `startswith`/`endswith`, `set_permissions` for `chmod`, `int(text)` and `float64(text)` for `to_int` and `to_float`) wait for that study. [proposals/bulletproof/](proposals/bulletproof/)

---
  - **Supersedes in this file:** "`??` defaults any exception value" gains "except
    `Canceled`, which passes through unless named"; `??<E>` covers `Canceled` only when
    `E` names it; D14's `?? return/break/continue` and batch 3's C3 follow the same rule;
    rounding's `ties=` becomes `rounding=`; the optional `$parallel_safe` sentence
    (2026-11-01) goes; D15a's module and scope clause gives way to the entry-point rule.
  - **Calling another file's `main`** (David, 2026-11-07): `main` is an ordinary
    function, so it can be imported and called. If a running `main` reaches, possibly
    transitively, another `main` that sets a program-wide `$program.*` tag differently,
    that is a compile error naming both settings. No way to ignore conflicting inner tags
    is added: calling another file's `main` is unidiomatic outside rare cases such as test
    libraries. Considered: a call-site override that ignores the callee's tags.
- Batch 5 (David, 2026-11-08), from D4:
  - **The right design, not what exists** (standing): "the decider should be what is
    the right design for dewy... not stay locked into some legacy design that is
    suboptimal because it happens to be what is there at the moment." A proposal never
    argues from "Dewy has no X today".
  - **No environment variables** (standing) unless truly unavoidable; settings are
    metatags in source. `DEWY_MAX_CORES` is dropped. Per-environment settings are
    idiomatically either a separate entrypoint file per environment that sets the tags
    and then imports and calls the program, or one entrypoint with a function per
    environment that sets them, where `main` calls the right one.
  - **Zero-argument calls** (standing; refines "zero-argument calls drop their
    parentheses"): a zero-argument call that returns `void`, made for its side effects,
    keeps `()` (`numbers.close()`); a call that gives a value drops them (`now`,
    `xs.length`). Reason: it should be clear that a side effect happens.
  - **`$explicit_cancellation`** (D4 Q1): yes, and `$bulletproof` includes it. Where
    `Canceled` would pass through a `??`, `?? void` or collector silently, it's a
    compile error with a fix-it to `or_throw<Canceled>`.
  - **`main = (app:BackgroundTasks)`** (D4 Q3): yes for now; how it combines with
    command-line arguments is being designed.
  - **Names accepted** (D4 Q5): the `$parallel.*` metatags, `sum(xs grouping=)`,
    `iterable<T>`, `available_cores`, `ticker`/`tick.next`, `partition_failures`, `Task`
    with `.stop`, `.wait`, `.running` and `.error`, `ch.drain`, `sleep(until=t)`, and
    `select`'s `timeout=`, `ties=` and `Sent`.
  - Being redesigned ([proposals/concurrency/unified/](proposals/concurrency/unified/)):
    - how `select` tells same-typed waits apart;
    - Ctrl-C, `check_cancel` and `protect_from_cancel` as visible scopes;
    - whether cancellation is an effect row;
    - where a metatag that applies to a construct is written (before it, like a label,
      or first line inside);
    - where `tasks` comes from.
- Batch 6 (David, 2026-11-09), array literal separators (his proposal):
  - **`;` by context, not spacing.** Directly inside an array literal or comprehension
    `[…]`, `;` separates dimensions; everywhere else, including record and dict
    literals, `{…}` blocks and `(…)` groups inside an array, it discards the value
    before it. Attached versus unattached `;` no longer matters. To discard inside an
    array, open a group: `[1 (2;) 3 4]` is `[1 3 4]`; `[1 2 (f();) ; 3 4]` is 2×2.
    Index and slice brackets and type arguments are not array context. A `[…]` is a
    record if it has a `name=` field, a dict if it has a `->` entry, otherwise an array.
  - **Separator levels.** Each gap between elements has a level: a space is 0; one line
    break or `;` is 1; one blank line or `;;` is 2; k−1 blank lines or k semicolons is k.
    A gap holding several separators takes the highest. The lowest level present in the
    literal is dimension 0 and each higher level is the next dimension, so a one-per-line
    list is 1-D, `[1 2⏎3 4]` is 2×2, `[1; 2; 3]` is 1-D, and rows separated by blank
    lines stack into a third dimension. Skipped levels (`[1 2 ;; 3 4]`) are an error.
    The line breaks after `[` and before `]` are not gaps; comment-only lines are
    ignored; a break inside a nested bracket or after a binary operator is not a gap;
    the formatter preserves blank lines inside arrays. A wrapped 1-D list needs `\` at
    each line end (or one item per line).
  - **Shape order:** outermost first, as NumPy (`length=[2 3]` is 2 rows of 3). Storage
    layout (row- or column-major) would be a property of the array type, not a metatag.
  - **Dewy keeps true 1-D arrays**; a literal never becomes a 1×N or N×1 matrix by
    accident. Considered: Julia's scheme (`;` is dimension 1, space and `;;` are
    dimension 2, `[1 2 3]` is 1×3) and a fixed "space is dimension 0" rule; both lose
    1-D one-per-line lists or need a special case.
  - Open as D39 ([proposals/array-literals/](proposals/array-literals/)): whether
    bracketed nests are arrays of arrays or n-D, and how comprehensions interact.
- Batch 7 (David, 2026-11-09), from D4 ([proposals/concurrency/unified/](proposals/concurrency/unified/), `select-v6-round11.md`):
  - **Remove friction, even if the compiler works harder** (standing): "if there's
    something that seems like it could work, even if the compiler needs to work a bit
    harder, I think it's usually worth it (and if it also hurts performance, it ought
    to also come with a warning)." Said of choosing settings by a run-time value (D4 Q7,
    being redesigned).
  - **Dewy files are `.dewy`** (standing): design examples import `.dewy` modules
    (`import p"@lib/std/tasks.dewy" as task`), even while the standard library is
    written in Jo.
  - **`select` arms match by type** (D4 Q8): `select(...)` takes the operations and
    returns the union of their outcomes plus `Canceled` (and `Timeout` with
    `timeout=`); same-typed waits merge into one arm. Sources are told apart by David's
    source-qualified members: `<heart.Tick>`, `line:stderr.string`, `<commands.Closed>`,
    a named wait `<(@reserve).Closed>`, and the explicit selector `heart.<Tick>`. A
    qualified arm is allowed only on a `match` written directly on the call that
    prepared the waits; elsewhere arms match by plain type. Replaces v5's one-field
    record labels. Considered: record labels; marker types per source; a
    `type of string` wrapper.
  - **Sends and drains** (Q11, Q12): `out.send(job timeout=50ms)` gives
    `void | Unsent<Job> | Canceled`; `@out.reserve` gives a `Reserved<Job>` whose
    `permit.send(job)` can't fail; sends inside `select` are withdrawn.
    `loop item in merged(@a.receive @b.receive stop_when_idle=30s) or_throw { … }`
    drains until every channel closes, with `or_throw` after a loop's iterable.
  - **`race` and `first_ok`** (Q13): `race` takes any number of calls or a spread,
    returns the first result and cancels and joins the rest (`race(@load.(sources)...)`);
    `first_ok` returns the first success. Considered: `first_success`.
  - **Names** (Q14): `Closed<T>`, `Unsent<T>`, `Tick`, `CtrlC`, `receive(timeout=)`.
    `task.CtrlCListener` is accepted with the caveat that the Ctrl-C scope is being
    redesigned (below).
  - **`$named[...]`** (Q15): a metatag backed by an ordinary comptime function that
    spreads one member per type, `[$named[Png Jpeg Gif]...]`; `Waitable<R>` builds
    `heart.Tick` and friends with it. Considered: a plain `named([…])` function, which
    misled a cold reader.
  - **`heart.types`** (Q16) is everything a source can produce. Considered: `outcomes`.
  - **Member clashes** (Q17): when a generated member clashes with an existing one, the
    existing member wins for ordinary reads, with a warning; a source-qualified arm made
    ambiguous by the clash is an error offering `heart.<Tick>`. Considered: warning only
    (an added field could silently widen an arm).
  - **Cleanup** (direction): `defer` stays for now. A later design pass looks for
    cleanup that doesn't rely on remembering a second step (`defer <expr> {…}`, a value
    that cleans itself up, a `with`-like scope).
  - Being redesigned: Ctrl-C, task groups and protection as blocks where `return`,
    `break` and `or_throw` act on the enclosing function as usual (Q4); settings chosen
    by a run-time value, so one entry file with a function per environment works (Q7).
- Batch 8 (David, 2026-11-11), from D4:
  - **Tie order in `select`** (D4 Q9): `priority='fair' | 'index'` replaces `ties=` (batch 5);
    `'index'` takes the written waits in argument order, deadline last. `Sent` is withdrawn
    with sends inside `select`. Considered: `'listed'` (cold read 4/4/3 against `'index'`'s
    4/4/2); David prefers `'index'`.
  - **Metatags prefix what they attach to** (D4 Q6), as the general rule: a tag or label that
    applies to a construct is written before it (a loop, a block, a statement, a declaration,
    entry `main`); a module header sits at file start or after the initial imports. Replaces
    containing-scope placement and the first-line-inside-`parallel` exception. Whether
    program settings stay fixed at compile time is D4 Q7.
  - **Ctrl-C and other signals** (D4 Q4, direction): not new syntax. Catching Ctrl-C should
    be something done in parallel with the regular work, for example
    `parallel { work(); loop { signals.ctrl_c.next(); printl"KeyboardInterrupt" } }`, and the
    same shape should handle any external signal. "Work largely within the existing design,
    utilize Dewy's strengths and style" rather than inventing syntax. The names
    (`signals.ctrl_c`, `.next()`) and how the handler stops when the work is done are open.
    The `inline` scope-block proposal (`proposals/scope-blocks/`) is not taken.
- Batch 9 (David, 2026-11-12), from D4 and D40:
  - **Signals as event sources** (D4 Q4): accepted. `@lib/std/signals.dewy` gives `ctrl_c`,
    `sigterm`, `sighup`, `sigwinch`, `sigusr1`, `sigusr2`, `ctrl_break` and `console_close`;
    `loop _ in signals.ctrl_c { … }` in a `parallel` block with the work. The first wait takes
    the signal over until its block ends; `.observe` watches without taking it over; once only
    signal listeners remain, their sources close and the loops end. The REPL races `readl`
    against `signals.ctrl_c.next`. David asked why the loop needed `or_throw`: it forwarded
    `SignalUnavailable` (no console, or a target without signals). Taken (two-question test):
    an unavailable signal source never fires, since nothing can send that signal, so there is
    no `SignalUnavailable` and the loop needs no `or_throw`. Cancellation leaves the loop as it
    leaves any wait. [proposals/signals/](proposals/signals/)
  - **Settings scoped to a function** (D4 Q7, Q19): a setting that applies to a function is
    written at the top of that function's body, and a setting at the top of a file applies to
    the whole file. It applies to the function's calls, everything they call and the tasks they
    start, so one entry file with a function per environment works, chosen at run time by
    `main`. No whitespace decides what a setting applies to: blank lines carry no meaning here
    (whitespace stays significant only in a few well-known places, such as juxtaposition and
    n-D array literals). Considered: a setting prefixing the next declaration, with a blank line
    ending the file header (rejected for depending on spacing). This narrows batch 8's prefix
    rule: scope-wide settings sit at the top of their scope; tags on a single construct (a loop,
    a statement) still prefix it. The rest of the run-time settings design stands (caps only
    tighten, `$runtime_checks` fixed at compile time, `$fast_math = flag` compiles both bodies).
    [proposals/runtime-settings/](proposals/runtime-settings/)
  - **`$memory_left`** (D4 Q18): the bytes a call can still allocate under the tightest memory
    cap in force, as a metatag rather than a function (`memory_left` read correctly cold).
  - **`defer`** (D40 Q5), provisional: kept, but only for one-off actions that can't fail and
    don't `return`, `break` or `or_throw`; library resources never need it. David wants strong
    examples of where it earns its keep. [proposals/cleanup/](proposals/cleanup/)
  - **`()` is an unscoped block, `{}` a scoped one** (David, standing; one of Dewy's original
    designs, recorded here): the two are interchangeable for expressions. Names declared inside
    `{ … }` stay inside; names declared inside `( … )` are visible after it. A call can even be
    written `my_fn{arg1 arg2 true 'something'}`; that is unidiomatic unless something must be
    declared inside the argument list. So `parallel ( … )` is the form whose bindings are used
    after the block (`parallel ( let config = load_config or_throw; let sounds = load_sounds
    or_throw )`, then `config` and `sounds`), and `parallel { … }` keeps its names inside. This
    replaces D4's exception where top-level `let`s escaped a `parallel { … }` block. With D40 Q2,
    an owner bound in `parallel ( … )` belongs to the enclosing block.
  - **A cleanup failure is the function's result** (D40 Q1): **reopened 2026-11-25**, see D40 Q1
    in [open_decisions.md](open_decisions.md). As first recorded: yes. If a file's final flush or
    close fails, that failure is what the function returns. Condition from David: no hard-to-
    follow nonlocal behavior; the language, highlighting and hover show what extra work runs at
    cleanup and which failures it can add. Still open: timing (Q2), combining failures (Q3), and
    a visible exit for a cleanup failure on `break`, `continue` or an inner block's end.
    [proposals/cleanup/](proposals/cleanup/)
  - **`$__abandon__`** (D40 Q4): yes, for a value whose cleanup throws its work away (a
    transaction rolls back, a child process is stopped); the work takes effect only through an
    explicit `commit`, `wait` or `stop()`. **Dunder metatags are functions you assign**, like
    Python's dunder methods, not tags placed before another method:
    `Transaction:type = [handle:DbHandle  $__abandon__ = ():>void | DbError => db_rollback(handle)]`.
    The same form applies to `$__drop__ = ():>void => …`, replacing the tag-before-method form.
  - **Databases** (direction): David dislikes SQL and wants a Dewy-native database interface
    built from plain functions, methods and Dewy types, without SQL or relational cruft, that
    covers the major uses of databases and plugs into Dewy's safety and typing. It may start
    backed by SQLite; the long-term goal is a pure Dewy database. SQL databases are still
    supported first-class (a valuable use case), but the Dewy-native interface is the idiomatic
    one, emphasized in docs and examples. Examples of the native design don't lean on SQL strings. A
    design round is queued.
- Batch 10 (David, 2026-11-13):
  - **`&`/`and`, `|`/`or` and `~`/`not` are each the same operator** (standing): each pair means
    exactly the same thing and differs only in precedence and in which one is idiomatic where.
    The idiom (standing): `&`, `|`, `~` in type expressions (`E1 & E2`, `??<~Canceled>`);
    `and`, `or`, `not` in value expressions (`e1 and e2`). Bitwise work on integers may use the
    symbols for their tighter precedence (`~flags & 3`, LANGUAGE.md). A value built like a type,
    such as an anonymous error with fields (`error"…" & [bit=n]`, batch 13), also uses `&`
    (David, 2026-12-02: it reads as a type expression even though it is a value). Likewise operator sections
    such as `(& x)` are an existing feature (refinements use them), not a new one.
  - **Combining failures, David's design** (direction; replaces D42's `ErrorGroup` proposal as
    the starting point, still to be designed in detail and compared):
    - `e1 & e2` combines two failures; its type is `E1 & E2`, and a match arm can name it
      (`<E1 & E2>`). It is an unordered set: no order is kept.
    - `v as T` takes one part out of a combined value (`result as E1`), for any combined
      value, not only errors. A field present in several parts is reached through `as`.
    - Two failures of the same type (`e1a & e1b`) are a compile error pointing to the error
      stack: `type of error & array`, ordered, whose `__and__` pushes and returns the stack.
    - Errors carry metatag members such as where they occurred and stack traces, produced on
      demand: demand-driven at compile time, not stored when nothing reads them.
    - `or_throw` stays as it is for now; `or_throw(& previous)` is the shape if combining on
      forward is wanted later.
    - Open: whether `??<E>`/`or_throw<E>` match only an exact type or a combination whose parts
      are all covered (a handler for `E1` must not silently swallow the `E2` in `E1 & E2`); how
      cancellation interacts (David asked to see the D4 Q1 reasoning again); whether libraries
      should give distinct error types per operation (`FileWriteFailed & FileCloseFailed`) so
      automatic cleanup combines naturally, with the stack for genuine repeats.
  - **`Canceled` is no longer special in `??`** (David, 2026-11-13; reverses batch 4's D4 Q1
    rule that `Canceled` passes through `??`): `??` and `or_throw` treat `Canceled` like any
    other failure. To handle everything except some type, invert the type with `~` (`~` is
    `not`, as `&` is `and`): `x ??<~Canceled> 0` defaults every failure except cancellation.
    Reason: Ctrl-C is handled in parallel with the work (`loop _ in signals.ctrl_c`, batch 9),
    so ordinary code shouldn't need to watch for `Canceled`; and exceptions to Dewy's general
    rules must earn their keep and be unavoidable. Still to settle in the errors round: type
    complement `~E` in handler types, what `$explicit_cancellation` checks now, and the
    cancellation spin case (`let job = jobs.receive ?? continue` keeps waking after a cancel;
    the fix is `??<~Canceled> continue`, possibly with a compiler warning on such loops).
- Batch 11 (David, 2026-11-25), from D45 ([proposals/generators/](proposals/generators/),
  [answers-r4.md](proposals/generators/answers-r4.md)):
  - **Multivalues are ordinary structural values** (standing; replaces the 10-23 rule that an
    eager binding holds a fixed number of values, and the round 4 recommendation built on it):
    `x = (42 "hello" true)` has type `(int string bool)`, and `fn2(x)`, `fn2(fn1())`,
    `fn2((fn1))` and `fn2((42 ("hello" true)))` are the same call. Unions of different widths
    are valid types: `let args = if c (42 "hello") else (0 "" false)` has type
    `(int string) | (int string bool)` and fills `fn3 = (a:int b:string c:bool=true) => …`.
    `if verbose (timestamp user_id)` gives `(Timestamp UserId) | void` to optional parameters.
    Brackets still make one array value: `fn4(if c [1 2] else [3 4 5])` doesn't match `fn4`'s
    parameters. Reason: uniformity. If `f2(f1())` works, then `x = f1(); f2(x)` must work too,
    and a storable multivalue must take part in the type system like any other structural type.
    Making the varying-width case an error would only add `...` spreads and `[]` wrapping.
    Rejected: the fixed-width rule.
  - **No loop shorthand:** write `lazy loop i in xs i^2`, not `lazy i in xs i^2`.
  - **Version 1 generators don't produce places.** To revisit later: look for compelling cases
    and compare yielding a place with other ways to get the same result.
  - **`length=` and a generator `.next` are cut from version 1.** To revisit later: a generator
    type that promises at least some number of values, among other uses.
  - **Names:** `lazy` and `generator<T>`, with no `failure=` argument. A failure travels as one
    of the generator's values, as in `generator<int64 | ReadFailed>`, and the generator documents
    which failures end it and which it yields while it keeps going. Reason: failures arrive
    through the same path as items anyway.
  - **A loop over a generator never ends its owner** (round 4 Q3 replaced): in
    `let g = lazy (10 20); loop x in g { break }; [g...]`, the variable `g` still owns the
    generator after the loop, so `[g...]` is `[20]`. A generator is cleaned up when its owner
    goes away, like any value. A temporary written in the loop header is owned by the loop, so it
    is cleaned up at the `break`. No `@` is needed. Rejected: ending the generator at a `break`
    when the loop names it without `@`.
  - **One-token reads use a loop that returns from its first step** (Q4), not a generator
    `.next`, provisionally. The three outcomes stay separate: an item runs the body, a clean end
    falls through, and a failed pull leaves at `or_throw`. Existing iterators keep their `next`.
  - **`defer` inside a lazy body** (Q5, D40 Q5): kept provisionally for cleanup that can't fail.
    It runs when the generator finishes, when the consumer stops early, when the stream fails and
    when it is cancelled. A record owed even if the body never starts uses a value with a
    `$__drop__` hook, created by the generator's function.
  - **Spreading a generator into fixed parameters** (Q8) is allowed only when the compiler can
    see exactly what it produces and that nothing else has pulled from it (`add(lazy (20 22)...)`).
    Across a function boundary, pass a multivalue. Long term, a generator type should be able to
    promise how many values remain, and slicing should take values lazily
    (`(g:generator<int64 length>=?2>) => add(g[0..2)...)`) without draining the generator into
    an array.
- Batch 12 (David, 2026-11-25), from D45 ([proposals/generators/](proposals/generators/)):
  - **One value per advance** (Q1): `lazy (1 (2 3) 4)` gives four values, as its collector
    `[1 (2 3) 4]` does, so commas stay meaningless. A multivalue is yielded as one step only where
    that is unambiguous, as in `fib = ():>generator<(int int)> => { … lazy loop i in 0.. { (l r) … } }`.
    Everywhere else, multivalues spread out into a sequence of single values. There is no special
    support for some cases, such as an array of multivalues, for now. Rejected: one group per
    advance.
  - **Who reports a generator's failed close** (Q6): not decided here; folded into reopened D40 Q1
    in [open_decisions.md](open_decisions.md).
- Batch 13 (David, 2026-12-02), from D57 and D48 Q1, after Advent of Code day 1
  ([proposals/advent-of-code/](proposals/advent-of-code/)):
  - **`product` replaces `prod`** (D57 Q2): multiplies all elements, the partner of `sum`. An
    integer array of any width gives an exact `int` with nothing to prove; an empty array gives 1.
    No alias: `prod` gets a "did you mean". Rejected: keeping `prod` (all three cold readers
    also read it as "production").
  - **Builtin types read text, with `base=`** (D57 Q3, approved with D48 Q1): every builtin
    number type and `bool` read text as `T(text)` (`int(line)`, `int64(text)`, `float64(text)`);
    `to_int` and `to_float` go in the same change, with no alias. `int(text max_digits=…)` keeps
    the digit limit, and `NotAnInteger` and `TooManyDigits` become kinds of `ValidationError`.
    `int(text base=16)` takes bases 2 to 36 and is strict, like Rust, Go and Swift: no `0x`
    prefix and no `_`. Reading Dewy's own literal forms is a later question. Rejected:
    `int.parse`, `int.from`, `parse<int>`, `radix=`.
  - **Debug builds report a dropped failure** (D57 Q5): a failure dropped by a warned bare call
    (not by an explicit `;`) prints one line on stderr where it happens, and the program
    continues. Release builds stay silent at run time. The compile-time warning (David's
    decision on day 1: a bare call that may fail is a warning by default) is printed in every
    build mode and in the editor.
  - **`$no_implicitly_ignored_errors`** (D57 Q4), in `$bulletproof`: a bare call that may fail
    (the default warning's case) is a compile error. Passing the error on (`or_throw`), handling
    it, or discarding it explicitly with `;` (D10 Q2) stays allowed. Rejected: `$no_ignored_errors`,
    `$no_discarded_errors` and `$no_unhandled_errors` (every cold reader took them to ban the
    explicit `;` too) and `$no_unhandled_exceptions`. D44 Q7's tag for `race`'s discarded losers
    should share this name.
  - **One-off errors: `error"…"` and `error & […]`** (D57 Q1, decided later the same day):
    `error & [field=value …]` is an error with any fields and no declared name; `error"…"` is
    `error & [message="…"]` (`error(text)` builds it, as `date"…"` reads a date), and `&` binds
    after it (`error"packet truncated" & [bit=r.pos]`). The type is the shape
    (`error & [message:string bit:int64]`): two sites with the same fields share it, and a result
    type writes the shape or just `| error`. Callers match with `is? error` or by fields with
    D42's structural selectors (`e:error & [bit:int64]`); a selector no error in the program can
    satisfy is a compile error. `main` prints the message, then the other fields, and exits 1;
    `& [exit_code=n]` pins another code, and numbered kinds skip 1 while a one-off can reach
    `main`. `&` also adds context to a named error (`NotEnough["few"] & [found=n]`, `e & [file=name]`),
    keeping its kind and code. The value form uses `&`, not `and`: it reads as a type
    expression and mirrors the declaration (David). Rejected:
    `MessageError["…"]`, either form alone, and `error("…" found=n)`. Dogfooded and tested cold.
- **Top-level `or_throw`** (David, 2026-12-02, following
  [Advent of Code](proposals/advent-of-code/)). The entry file is an implicit
  `main`: its top-level `or_throw` reports a failure and exits just as `main`
  would. David chose this over requiring an explicit `main` because “it’s what
  I naturally was reaching for”. The import rule is provisional and reversible:
  importing a file with a top-level `or_throw` is a compile error, because a
  library initializer must not exit its importer. The file can still run as
  the entry point, or expose the fallible work through a function.
- **Bit arrays: `packed=` and `bit_order=` on `array`** (D59, David, 2026-12-04,
  following [bit arrays](proposals/bit-arrays/) after Advent of Code day 3). A bit
  array is a storage choice on `array`, not a new type:
  `array<bool packed=uint64>`. `packed=uint8|uint16|uint32|uint64` packs bits into
  that word type; `packed=false` writes out the default, one byte per element.
  It applies to any element type with exactly two values (`bool`, `0|1`,
  `'#'|'.'`). `bit_order='lsb_first'|'msb_first'` requires `packed=W` and
  defaults to `'lsb_first'`, matching C masks (`1 << i`). Indexing, loops,
  slices, `count`, `any`, `all` and `=?` read the same; whole-array operations
  go word-wide. A packed N-D array starts each row on a whole word. `.ptr` is
  `ptr<W>`, and `transmute` converts to and from `array<W>`. The default stays
  bytes (two-valued types take one byte): packing costs 15–104% more
  instructions per access while data fits in cache and wins only on large
  arrays and whole-array operations. Rejected: a separate bit-array type,
  packing by default (Julia's choice), `store=` and `word=` (misread cold as
  bytes per element), `bit_order='big'` (confusable with byte endianness), and
  `first_bit='high'` (read correctly, less confidently). Dogfooded and tested
  cold. Element-wise `and`/`or`/`xor` on bool arrays is a later round.
- **Shaped constructors take one argument per dimension** (D60, David,
  2026-12-04, following [fill shape](proposals/fill-shape/) after Advent of
  Code day 3). `fill(0 h w)`, `zeros(h w)`, `zeros<int64>(h w)`, `ones`,
  `rand`, `randn` and `reshape(xs h w)` keep one argument per dimension, at
  any rank, each family one declaration (a 1-D count form plus a rest
  parameter) rather than an overload per rank. A shape value is passed with
  the existing spread (`zeros(img.length...)`, `zeros(dims...)`).
  `reshape(values [2 3])` goes, so every shaped constructor reads the same. A
  shaped annotation supplies the shape when the call leaves it out
  (`let g:array<0|1 length=[h w]> = zeros()`). Rejected: one shape parameter
  (`zeros([h w])` or `length=[h w]`; it matches the type and `grid.length` but
  adds brackets to the ~570 of ~590 calls that spell dimensions out) and a
  keyword-only `length=` (taxes every 1-D `fill(false n)`). Dogfooded and
  tested cold. Open, as a separate problem: spreading a 1-D array's
  `.length` (an int) breaks rank-generic code such as `zeros(a.length...)`.
- **Mixed literals, array ordering, recursive unions** (David, 2026-12-05,
  following an Advent of Code practice sweep):
  - **A mixed literal is a tuple.** `[d int(n)]` (a `string` and an `int`)
    gets per-position types, `[string int]`, consistent with "no separate
    tuple concept". To append to it, annotate the intended shape, e.g.
    `array<string|int>` or `[string int...]`: the compiler can't guess which.
  - **Arrays order lexicographically.** `<?`, `sorted`, `min` and `max` on
    arrays compare element by element, a shorter prefix first, as Python
    lists and Dewy strings do. Element-wise comparison stays the dot form
    (`a .<? b`). Values with no natural order are rejected, and the caller
    says how to arrange them (`key=`).
  - **Recursive union aliases** such as `Packet:type = int | array<Packet>`
    are allowed, under the existing rule that a recursive type must admit a
    finite value.
- **Ranges are integer sequences** (David, 2026-12-05, following
  [range members round 2](proposals/ranges/members-round2.md)). A range with
  integer ends is the sequence of integers it produces, not a continuous
  interval: `5 in? [0..10)` is true and `3.14159 in? [0..10)` is a
  compile-time type error. Continuous intervals are a separate kind with their
  own operations; ranges whose ends aren't integers (times, `[0.0..1.0)`,
  text) are intervals as written today. The spelling for an interval with
  integer ends, the members (`.length`, `.reversed`, `.measure`) and the type
  names are open as D53 Q2–Q4. Compound (multi-segment) ranges and intervals
  are a later round.
- **Advent of Code day 3, second pass** (David, 2026-12-05):
  - **Bare literal arms** (D49 Q3, following
    [friction round 1](proposals/friction/round1.md)). A literal (string,
    integer, `true`, `false`, `none`) or a `|` of literals on the left of a
    `match` arm, inside sequence patterns too, is shorthand for `<"…">`:
    `"." => 0`. A bare name that hides a value in scope becomes an error, since
    it would read as a comparison. Rejected: always requiring `<>`. Whether a
    function parameter may also be a bare literal is a later round.
  - **`stack`** (D39 Q2, following
    [array literals round 2](proposals/array-literals/round2.md)) combines
    nested arrays along a new leading axis: `stack(rows)`, so a grid read as
    rows needs no `flatten` and `reshape`. Rejected: `stack_rows` (suggests two
    dimensions only). Whether a length mismatch is a compile-time error, a
    returned error, or the caller's choice is open, together with the same
    question for `reshape`.
  - **`char`** is the prelude name for `string<length=1>`, as in his earlier
    notes.
  - **`string<length=1>`** is accepted as well as `string<length=?1>`:
    `length=` on a string fixes its length as it does on an array.
- **Paths, literal parameters, several return values, values in the generic
  block** (David, 2026-12-06, on D62 and D63; proposals
  [result sizes](proposals/result-sizes/) and
  [source paths](proposals/source-paths/)):
  - **`p"…"` is always relative to the file it's written in**, interpolated
    run-time text included; `p"{cwd}/…"` is relative to the working
    directory. One rule, because people get this wrong when it varies.
    A path built from command-line arguments with no reference point is a
    warning (amended 2026-12-06, not an error) that explains `p` starts at the
    file and suggests `p"{cwd}/{argv[1]}"`. `p(text)` stays valid, also with
    the warning for `argv`; `p"{text}"` is the preferred style. A metatag in
    `$bulletproof` makes it an error (the name is D65).
    Rejected: a separate `Path(text)` for run-time text that starts in the
    working directory (inconsistent behavior to make it feel convenient). A
    built program keeps the folder it was built in, as the round proposed.
  - **`cwd`** names the working directory (his spelling).
  - **A literal can be a parameter**, with no extra parentheses:
    `fib = (0 => 0) & (1 => 1) & ((n:int) => fib(n - 1) + fib(n - 2))`.
    Dictionary pairs use `->`, so `0 => 0` is unambiguous; parentheses never
    carry meaning. Rejected: requiring `(0) => 0` outside a `match`.
    Provisional and unasked: a family picks its member by the argument's value
    at run time when it isn't known while compiling.
  - **Several values return as they bind**: `return (grid size)` and
    `return grid, size` (`,` is sugar for the parenthesized group) work, as
    `grid, size = grid, size` does, by the rule that an expression behaves the
    same across a function boundary as directly. Values in a group may have
    different types.
  - **The generic block holds values as well as types**: a result whose size
    the function finds is written with a value parameter, along the lines of
    `get_grid = <side:PositiveInt>():>array<0|1 length=[side side]> | error`.
    A generic parameter is chosen by whatever uses it: the caller when an
    argument has its type, the function itself when only the result does.
    Generic values may take part in refinements. The exact spelling inside
    the block is a short review. Rejected: `for some n` after the result
    ("not Dewy at all"), and a bare unbound name in the result
    (`():>array<0|1 length=[side side]>`), which appears from nowhere or reads
    as an outer `side`.
- **Values in the generic block: spelling** (D62 Q2, David, 2026-12-06,
  following [result sizes round 2](proposals/result-sizes/round2.md)).
  `<T of parent>` constrains a type to a subtype of `parent`; `<n:int>` (or
  `<side:PositiveInt>`, `<side:int<(>=? 1)>>`) declares a value of that type;
  a bare `<x>` is generic either way, a type or a value depending on how it's
  used. Each is supplied by whatever uses it: an argument at entry, each
  successful return when only the result uses it, and the result must match
  the input when both do. A parameter's shape pattern keeps binding a fresh
  name implicitly. Rejected: requiring every value to be annotated.
- **An explicit value for a size the function finds is an error** (D62 Q3,
  David, 2026-12-06). With `get_grid = <side:PositiveInt>():>array<0|1
  length=[side side]> | error`, `get_grid<5>()` would ask for a 5×5 result,
  but the 5 can't reach into the body that reads the file, so the call is a
  compile error saying `side` is chosen by `get_grid`'s body and can't be
  constrained there (the fix: annotate the receiving binding,
  `let g:array<0|1 length=[5 5]> = get_grid() or_throw`). Rejected: treating
  it as a checked requirement on the result.
- **`ShapeMismatch`** (D64 Q4, David, 2026-12-06, following
  [text grids](proposals/text-grids/round1.md)) is the failure when nested
  rows or a reshape's dimensions don't fit, replacing D39's provisional
  `Ragged`. Rejected: `Ragged`/`RaggedRows` (read as unequal rows only),
  `DimensionMismatch` (missed unequal rows). Also accepted with it: `loop c in
  s` binds a `char`, `s.chars` is `array<char>`, and `s as array<char>`.
- **Identifier characters are the original set** (David, 2026-12-06): the
  character sets of the earlier parser (`dewy/parser/t0.py` before
  `e0eca0cf6`): names start with ASCII letters, Greek letters (with `ϵ`),
  `ℂℕℤℚℝℙℍ𝔼𝕊𝕋𝔽𝔾ℵℒ`, or `_ ‾ ! ° µ` (`µ` names the same binding as `μ`);
  continue with those and digits; and may carry decorations: sub- and
  superscripts, `℠™©®` and primes `′″‴⁗`. Other non-ASCII characters are not
  name characters. Don't extend the set without a good reason. Which Unicode
  math operators (`⋅ ∧ ∘ ⊕ ⊗ ∇ ∑ …`, his list in `resources/discussion_points.md`,
  "Math symbols for methods") join the language is a later design question,
  together with the extra name characters he had considered in the same file:
  Latin `ÆØÞßæøþẞ`, `‽¢£¥€§†‡※`, units `℃℉℥ℨ` and the Greek variants
  `ϕϖϗϰϱϴ`.

- **`!` is a name character; decorations may lead** (David, 2026-12-06):
  ASCII `!` stays in the name set as the earlier parser had it (`n!`, `x!`).
  The C habit `x!=y` would then assign to a new name `x!`; when `x` is bound,
  `x!` is not, and `x!=y` is written without spaces, the compiler warns and
  suggests `x != y` (spaces silence the warning). Considered: leaving `!` out
  to avoid the trap; rejected because `x != y` with spaces is as likely and
  has no trap, and the warning catches the rest. Decorations (sub- and
  superscripts, primes, `℠™©®`) may come before the first letter, as in the
  earlier parser: `²x` is a name, a decoration alone (`²`) is not.

- **Warnings for other-language habits** (David, 2026-12-06; D66): valid Dewy
  that another language's habit would misread (`0755` is decimal,
  `x =? 1 & y =? 2` reads as `x =? (1 & y) =? 2`, `[0; 10]` is two elements,
  unspaced `x!=y` assigns to `x!`, …) gets a warning by default. Each warning
  names the likely fix and a rewrite that keeps Dewy's meaning; either
  silences it, and the editor offers both. One metatag turns them all off:
  `$no_habit_warnings` (his name). They stay warnings under `$bulletproof`.
  Considered: an opt-in tag per language (`$I_was_a_c_programmer`); rejected
  because the people who need the warnings wouldn't know to opt in, and most
  habits come from several languages at once (`x!=y` is C, Java, JavaScript,
  Python, Rust and Go). Also considered: no tag at all, or a tag per warning.
  Proposal: [proposals/habit-warnings/round1.md](proposals/habit-warnings/round1.md).
- **`!` is a decoration** (David, 2026-12-06; D66 Q2): `!` joins the
  decorations (sub- and superscripts, primes, `℠™©®`) rather than the
  ordinary name characters. A name needs a character that isn't a
  decoration, so `!` alone is not a name: `x != y` is an error whose hint
  points to `not=?` (Dewy has no `!=`), while `n!` and `x!` are names. This
  replaces the earlier entry's "`!` stays in the name set"; its `x!=y`
  warning stands, and suggests `x not=? y` to compare or `x! = y` to keep
  the assignment. Considered: `!` as an ordinary name character, under which
  `if a != b { … }` with a `bool` `a` would run its block every time.
- **`readl` reads a line; the rest of console input lives on `console`**
  (David, 2026-12-07; D72 Q5): `readl` is the global input counterpart of
  `printl`. It reads one line of standard input without its line break and
  gives `string | InputFailure` (`EndOfInput | FileError | Canceled`), so
  `name = readl or_throw` works; `readl"name? "` shows the prompt first
  (provisional). When standard input is a terminal, `readl` is a proper
  line editor with what people expect of one: cursor movement, the usual
  editing shortcuts, and history of earlier lines; piped input is read plainly.
  The REPL's planned line editing builds on the same editor. `input`, `input_int`, `input_float`, `read_line` and
  `read_stdin` stop being globals and move onto `console`, freeing `input` as
  a local name. Considered: no global reader at all, everything on `console`
  (the round's recommendation); keeping `input` global as in Python.
  Proposal: [proposals/prelude-globals/round1.md](proposals/prelude-globals/round1.md).
- **A rest parameter names its container** (David, 2026-12-14): the type after
  `...xs:` is the container the arguments arrive in, not their element type:
  `total = (...xs:array<int>):>int`, and in a function type
  `apply = (g:(...xs:array<int>:>int)) => g(1 2 3)` (one parameter needs no
  parentheses of its own). The container is one of the built-in ones:
  `array<T>`, `set<T>`, and `iterable<T>` for access with no storage.
  Written arguments still give an array its fixed length. Replaces
  `...xs:int`, which named the element type and fixed the container to an
  array. A program's own type built from rest arguments is held (David,
  2026-12-14; D83): rest parameters stay regular containers. The candidate,
  if it is ever needed, is a rest field, `Bag:type = <T>[...items:array<T>]`
  ([proposals/library-authors/rest-built-types-r1.md](proposals/library-authors/rest-built-types-r1.md));
  a type's body is its constructor, so such a type can do work there when built.
- **A member's condition on its instance goes in its parameter list** (David,
  2026-12-14; D82): bare is the usual form, `pop = (length >? 0):>T => items.pop()`,
  and `<…>` around a condition is allowed the way extra parentheses are, where it
  clarifies: `pop = (<length >? 0>):>T`, for example beside overloads, where a bare
  item could read as dispatch (`0 => 0` is `(_:0) => 0`). A single name in `<…>` is
  never a condition: `(<value>)` and `(<value:int>)` stay position-only, so a
  condition that is one name is written out, `close = (open =? true):>void`. The
  caller proves it, as for built-in `xs.pop()`; the instance's fields and members
  are in scope; on a mutating member it is checked when the call starts, as a `@`
  record parameter's condition is; a condition may relate parameters
  (`swap = (i:int64 j:int64 i not=? j)`), while a condition on one parameter stays
  on that parameter's type. Hover and errors print the bare form. Considered: after
  the list, `()<length >? 0>:>T`, rejected because a call's conditions live inside
  its parameter list; before it, `<length >? 0>()`, which reads as generics; a
  `$requires` metatag; inferring it from the body; and `<name>` as a condition,
  which would overlap position-only parameters. Proposals:
  [proposals/library-authors/receiver-conditions-r1.md](proposals/library-authors/receiver-conditions-r1.md),
  [proposals/library-authors/receiver-conditions-r2.md](proposals/library-authors/receiver-conditions-r2.md).
