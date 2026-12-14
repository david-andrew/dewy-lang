# Roadmap

The single work queue, owned by the coordinator. [docs/GOALS.md](docs/GOALS.md)
says what Dewy must become; this file says what we do next. Git history is the
record of what landed: no "landed" lines here. At most one ROADMAP-only commit a
day; keep it under 150 lines. Accepted designs live in [docs/design](docs/design/).

## North star

| Measure | Now (2026-11-07) | Goal |
|---|---|---|
| Acceptance ladder, design surface | 189/189 (+1 held on D40) | all |
| Tier-4 flagship programs (1–5k lines each) | 7/7 pass | all pass |
| No traps by default | census 2,073 sites in 929 of 2,252 programs (11-21, `tools/compiler/census.py`), down from 3,600 on 10-26 | ordinary code proves without opt-ins |
| Compile throughput, single thread, default build, every processed line | flagships 701k lines/s total (12-06, moonshot slices) | 200–250k on every flagship |
| Hello-world compile | 7.5 ms (instruction-derived) | ≤20 ms |
| Kernels vs C -O2 (time, default, `bench` on redfox) | 21 of 32 at ≤1.2× (12-09, 1c4703b4b); worst lz_compress 1.76×, graph 1.57×, priority_queue 1.43×, push 1.36×, arena 1.33× | ≤1.2× |
| Quick / full suite | about 25 s / about 9.5 min at 4 workers | ≤30 s / ≤5 min |

Ladder: `python3 -m tools.core ladder` (`tests/ladder/ladder.json`). Compile:
`speed` (single-thread instructions; the gate) and `speed --cycles` for layout
changes. Wall clock only on a quiet pinned machine or a CI runner. Kernels:
`bench`.

## Next

1. **No traps: ordinary code proves** (top capability). Most remaining census
   sites truly lack program evidence, so diagnostics must name what to write.
   Dogfood rounds alternate discovery and fix. Coverage rounds on value layouts,
   refinements, concurrency, FFI, real arm64 (Pi 4), browsers and GPU are done (12-08);
   sweeps by domain (scripts, numeric, net, games, data structures, systems, text)
   continue.
2. **Compile speed** (goal 200–250k met on every flagship: 300–457k, 11-27). Moonshot toward 1M processed lines/s under way (Neon, plan in
   [moonshot-round1](docs/design/proposals/compile-speed/moonshot-round1.md)): it owns
   compiler storage/AST/IR layout, walk structure and code generation, including
   replacing the remaining Jo storage modules with Dewy. No other compile-speed work;
   route compiler changes in those areas around it. Then (David, 12-02): 1M lines/s in
   real wall time: same panel, processed lines and rules, whole-process wall on redfox
   (220k on 12-02, ~40 ms for the panel); Neon may pursue both goals in any order.
3. **Self-hosting** ([readiness](docs/design/self_hosting.md)): milestones 1 and 3
   done 11-24: Dewy runs the driver and every subsystem walk; the 609 frozen twins are
   deleted and the compiler bootstraps from C through the pinned source capsule
   (`bootstrap-seed/`). Jo keeps 94 live modules (state, storage, opcodes, platform).
4. **Runtime speed vs C:** full landings now gate kernel instructions
   (`bench --baseline`; waive with `bench: accept <reason>`). The push family is
   reopened: arena reached 1.42×; the last large saving needs an arena-residency
   proof. Default builds already inline known callbacks (checked 11-20). Dictionaries
   (12-06): codegen fusion + baseline fast paths landed (6c93651d8): dict_words 1.50×
   default / 1.45× release, graph 1.10×.
5. **Decided surface still to build** ([decisions.md](docs/design/decisions.md)):
   the rest of the time system (decided parts built 11-30; the rest waits on D29, D31,
   D35, D37, D47, D52); D17 done (one nesting level, 12-01); examples needing `$runtime_checks`: none of 32 (11-29: handle validity, `h in? c`
   contracts, stage 1; 2D and 3D physics ported to Dewy on Pools); `iterable<T>` (D4 Q5: anything `loop x in` accepts; type, call conversion, generics, lifetimes: days).
6. **Generators (D45) are decided and being built** (Neon, `~/dev/tmp/generators-v1/brief.md`;
   undecided edges are compile errors). **In David's other design rounds, build nothing:** D4 parallel (`select`, cancel
   scopes, metatag placement, `tasks`), D10 safety tags, D11 game APIs, D21
   packages. Remaining user-facing environment variables wait for their metatag
   names (inventory: 31 knobs, mostly `$window.*` under D11).
7. **First-class facilities for compiler workarounds** (David, 11-29; later design):
   [compiler_workarounds.md](docs/design/compiler_workarounds.md) lists hand-shaped
   patterns the speed work uses that a language or library facility could replace,
   e.g. self-recursive guards that only block inlining (~147 sites). Also later
   (David, 12-02, low priority): whether error-handling spellings should be uniform
   (`?? continue`/`?? break`/`?? return x` beside `or_throw`); fine as is for now.
8. **After the moonshot** (David, 12-01; not before it ends, since it owns codegen and
   storage layout): (a) more targets, at the current x86-64 compile speed and code
   quality, under the final target names (waits on D46); (b) cross-compiling from any
   host to any supported target; (c) fully bootstrapped in Dewy: no Jo modules left
   (94 today), the pure-Dewy build as fast as the fastest mixed build (extends item 3).
   ARM hosts (machine rules): a Pi 4B (3.8 GB; native host for self-builds) and a Pi 3B+ (light runs).

9. **REPL comfort (lowest priority; David, 12-06: not before other work is clear and quota is
   plentiful):** (a) rich multi-line editing like recent Python REPLs: move to any earlier line of
   an incomplete expression and edit it (research the best UX: Python 3.13, prompt_toolkit,
   fish, Julia; don't just copy "read while incomplete"), with a way to force a new line when the
   expression looks complete (ideally Ctrl+Enter, made to work in terminals; trailing `\` as the
   fallback); (b) syntax highlighting of input.

## Decided (David; full text in [docs/design/decisions.md](docs/design/decisions.md))

- `int` is arbitrary precision; `intN`/`uintN` wrap. Decimal literals are exact
  unless the context is float64. Zero-argument calls may omit parentheses. A
  bare function name calls; `@fn` is the handle.
- No traps by default; `$runtime_checks` is the production opt-in; `$prototype`
  is for development. Boolean metatags accept `$tag`, `=true`, `=false`.
- The strict lane is `$no_hidden_costs` (library bundle); `$realtime` is reserved.
- Compile target: 250k lines/s single-threaded, default build; every flagship
  at least 200k (#126c, 11-01).
  Fresh compiles only, no library image; hello-world ~50 ms guardrail.
- Concurrency: the adopted direction; `parallel`; `concurrent {…}`/`spawn`;
  `& no blocks`; `Canceled`; `Atomic<T>` with optional orders (provisional).
  Stage 4 (11-01): `Unsent<T>` sends, `spsc<T N>`, `mpmc<T>(n)`, inferred
  parallel-safe callbacks; `select` and `[concurrent …]` on hold for one
  cohesive proposal.
- Import cycles behave as one big file (11-01). No legacy: design changes
  keep no shims or old-form diagnostics.
- GPU: placement follows data; mixing devices is a compile error.
- Follow the reference: no `+` concatenation; initialize before reading;
  `d.keys` is a set; value-preserving conversions; declared rows are contracts.
- `$shadowable const` at module top level; the prelude uses it.
- Loops iterate the entry value; `loop x in @xs` iterates the place live.
- Inference keeps precision; `end` and `new` are reserved.
- Tensors: one `array`, shape in the type, dot broadcasting ([tensors](docs/design/tensors.md)).
- Safety bundles ladder: `$prototype` → `$runtime_checks` → default →
  `$explicit_copies` → `$no_hidden_costs` → `$explicit_allocation_failure`.
- Allocation: implicit context allocator; OOM ends the process unless
  `$explicit_allocation_failure`. Floats: strict IEEE; `$fast_math`,
  `$no_nan`, `$no_inf`, `$finite_floats`.
- FFI: `$extern`/`$export` metatags, `ptr<T>`, unsafe boundary; blocking `net`.
  `$target` with canonical names; imports splat unless `as name`.
- `index_of`/`find` → `int | Missing`; `main` returns `void | errors` with
  sequential exit codes; `console` object; `print(x file=stderr)`.
- Slices proven or `xs[$clamp a..b)`; helpers adopted, `zip` dropped;
  `T?` fields default to `none`; tuples are per-position arrays; `b'a'`.
- Floored `%`; human types round half away from zero, floats IEEE (`ties=`).
- Hooks preserve value; move hooks can't fail; no `move` syntax yet.
- Spelling: extra spellings allowed when well justified; no unjustified aliases.
- Units: automatic display, `as unit` overrides; offset points/deltas by use;
  rational exponents. Time: one timeline plus layers ([time](docs/design/time.md)).
- Invariants with trusted-validator brands; resources via practical limits.
- `wrap<uint8>(x)`; `f transmute uint64`; `mod(a b kind=…)`; iterator control
  via `let w=…` and `loop x in @w`; `loop i in 0.. and x in xs` (no `enumerate`).
- `@(m.method)` places from handles; sibling literals keep positional types;
  uniform precision (string unions, int ranges); `main` optional, runs once.
- `$build` record; `Path` file methods; inferred `Send`/`Sync` with
  `$send=false` opt-outs; escapes; short-circuit `and=`/`or=`.
- Versions: language 0.0.0; extension patch bumps, at most one release a day.

## Open questions for David

The open-question pass is complete (2026-10-21). New questions carry a
recommended answer, what it unblocks and whether it's reversible; reversible
ones are implemented provisionally and flagged. Deferred until real code needs
them: index-typed refinements.

Each held ladder program's note names the question that holds it.

## Tried and rejected (an idea family ends after one failed pilot)

- Compile: pooled syntax children; scratch reuse; cold-call register weighting;
  entry guards; liveness rescue; word-at-a-time hashing, SSE equality and
  emission; broad inlining-cost changes; selective default passes; compact IR;
  aggregate forwarding; local check-traversal fixes; overload-plan caching
  (2.79% ceiling); x64 interval stream (1.9%); fork-based lowering alone;
  worker instance reconciliation as piloted; effects slice 3 consolidation
  (+28% self-build).
- Runtime: null-trap param lowering; dictionary micro-pilots (graph is
  memory-bound; only contiguous adjacency is left); inferred scope regions
  (1.18× upper bound); lambda-lifting (environments already on the stack).
