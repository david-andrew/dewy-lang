# First-class facilities for compiler workarounds, round 1

Provisional designs for the 11 entries of
[compiler_workarounds.md](../../compiler_workarounds.md).
Brainstorm, compare, recommend. Nothing here is a question for David yet; every
invented name is **provisional** and still needs a cold-read test.

The test for every facility below: rewrite the real sites in plain Dewy and the
flagship panel's instruction count is no worse than with the workaround. A
facility exists to keep today's speed while deleting the contortion.

## Summary

| # | Workaround | Recommended facility | Compiler-only or new surface | Effort |
|---|---|---|---|---|
| 1 | Impossible self-call guards to block inlining (~150 sites) | Cold inference + partial inlining; `$cold` and `$noinline` function tags for what inference misses | Mostly compiler; **2 new tags** (`$cold`, `$noinline`) | S (tags; IR flag exists) + M (inference) |
| 2 | Hand-split `*_slow`/`*_fast` pairs (88 `_slow` functions) | Same family as 1: `$cold` at the top of a rare branch or function; compiler outlines cold regions | Same 1 tag as 1 (`$cold` in a scope) | M |
| 3 | Raw string-header reads to avoid retain/release | Borrowed reads: an element read used only transiently never retains | Compiler-only | S–M |
| 4 | Header pokes for unique + in-capacity writes (`node_mk`, `put16`) | Partial-inline `push`, build records in place, and facts from `reserve` (capacity, uniqueness) | Compiler-only (`reserve` exists) | M |
| 5 | `.ptr` cursor loops, guarded by a lint | Length proofs for cursor loops + header hoisting via per-function write summaries | Compiler-only | L (shares the no-traps length stream) |
| 6 | Bit-packing by hand (`pos`, `op_ext`, `(tn<<8)\|fv`, raw flag numbers) | Range-refined fields stored narrow and packed; `set<literal union>` stored as a bit mask | Compiler-only (representation is ours); a `$packed` tag held back | M–L, bound first |
| 7 | Generation-stamped "seen" arrays | Library dense set/map with O(1) clear and touched-key iteration | Library; **new type names** | S |
| 8 | Pooled scratch arrays in globals | Static placement for non-escaping locals in non-reentrant functions (capacity retained); library pool as fallback | Compiler-only; library pool would need names | M |
| 9 | Hand-typed byte and token tables | `match` with constant arms lowered to a table load; `const` tables built by compile-time comprehension; `const totaldict` over a finite union as a dense array | Compiler-only | S–M |
| 10 | AVX2/SSE2 helpers matched by function name and file path | Now: `$intrinsic` library functions (no magic). Later: fixed-array dotted ops lowered to SIMD, then run-time CPU dispatch | Now compiler/library; later **new names** (mask members, dispatch condition) | S now; L later |
| 11 | Seven-local limits, globals hoisted into locals | Reuse loads across calls by write summaries; rematerialize instead of spill | Compiler-only | M |

**Shared facilities.**

- **Cold/inline tags and inference** (1, 2, and the fast path of 4). One
  metatag family on functions and scopes, plus automatic coldness and partial
  inlining. The IR already has a `noinline` flag (`ir_types.dewy:26`), set
  today only by Jo's `@noinline`.
- **Per-function write summaries** (3, 4, 5, 11). One analysis: which globals
  and array places a call may write, resize or share. With it the compiler can
  keep an array's data pointer and length in registers across calls, skip
  retain/release on transient reads, and know a buffer is still unique. This
  is what `tools/compiler/check_ptr_caches.py` checks by hand today, and it is
  the largest volume of workaround code (666 `let x = y.ptr` caches, the
  `ptr<array<T>>` globals, the header pokes).
- **Representation choice from facts** (6, 7, 9). The compiler picks storage
  from what types already say: ranges, finite unions, totality.

**Proposed order** (most workaround code removed soonest, cheapest first):

1. **10-now**: replace the name-and-path matching in `lower_functions.dewy` with
   `$intrinsic` declarations. Small, removes compiler magic, no surface.
2. **1 + 2**: partial inlining of runtime fast paths and cold inference
   (compiler), then `$cold`/`$noinline` implemented provisionally (reversible)
   and flagged. Deletes ~150 guard lines and most `_slow` splits.
3. **Write summaries**, then 3, 4 and 11 on top of them, then 5 with the length
   proofs. Biggest deletion (the `.ptr` caches, header pokes, the lint).
4. **9**: match-to-table and comprehension-built `const` tables.
5. **7 and 8**: library dense set (names to test), static placement for scratch.
6. **6**: measure first; then narrow fields and union bit sets.
7. **10-later**: SIMD on fixed arrays, then run-time dispatch with the targets
   work.

---

## 1. Impossible self-calls that block inlining

### The problem

Three variants, all making a function look recursive or non-leaf so the
inliner (`inline.jo`: leaves only, `INLINE_MAX = 40`) leaves it alone:

```dewy
# elf_format.dewy:10: self-call behind a length that can't be negative
put16_slow=(@b:array<uint8> v:ElfWord):>void=>$unsafe {
    if b.length <? 0 {put16_slow(@b 0); return}
    b.push(uint8((v & 255) & 0xff))
    b.push(uint8(((v >> 8) & 255) & 0xff))
}

# checker_call_services.dewy:165: a constant guard (an earlier one fired on INT64_MIN)
call_head_slow=(n:CDWord expected:CDWord):>CDWord=>$unsafe {
    if n <? -999999 {return call_head_slow(0 expected)}
    ...

# binary_operator_checks.dewy:52: an indirect call through a global hook
let br_noinline_hook:<():>void>=@br_noinline_noop
br_warn_update_float=(n:int64 a:int64 b:int64):>void=>$unsafe {
    if n <? 0 {br_noinline_hook()}
    ...   # builds and emits a rare warning
```

The author wants "this function is rare, keep it out of its callers so they
stay small". Every guard costs a compare and a branch, the `-999999` form was
a real bug, and the hook form adds an indirect call the facts can't see
through.

### Prior thinking

- Jo already spells it `@noinline` (`checks_type_hooks.dewy:358`); its error
  says "small functions are put inline automatically; @noinline keeps one
  out" and lists no `@inline`. Dewy has no spelling.
- Batch 8 (2026-11-11): a tag on a single construct prefixes it; batch 9
  (2026-11-12): a scope-wide setting sits at the top of its scope. `$warn_if`
  already prefixes a function declaration.
- Codegen-gap round 1, item 7, designs partial inlining (fast prefix inlined,
  remainder outlined, O(body) per helper, cached) with a 1–2% bound.
- `docs/design/self_hosting.md:126`: "a byte-load helper missed inlining": the
  opposite need exists but is rare.

### Other languages

- C/GCC: `__attribute__((noinline, cold, always_inline))`; `cold` also lays
  the body in `.text.unlikely` and predicts calls to it as not taken.
- Rust: `#[inline(never)]`, `#[inline(always)]`, `#[cold]`.
- Zig: `noinline fn`, `callconv(.Inline)`, `@branchHint(.cold)` (0.14).
- Swift: `@inline(never)`, `@inline(__always)`. Go: `//go:noinline`.
- Julia: `@noinline`, `@inline`. Odin: `@(cold)`, `#force_inline`.

### Designs

**A. Automatic (compiler).** Three cooperating pieces:

1. *Cold inference.* The library marks its never-returning and diagnostic
   calls cold once (`panic`, failed `$runtime_assert`, the compiler's own
   `fatal`/`warn`/`ice`). A block whose every path reaches a cold call is
   cold; a function whose entry is cold-dominated is cold. Bottom-up over the
   call graph, O(IR) per function, once.
2. *Never inline cold into hot*; lay cold blocks at the function's end.
3. *Partial inlining* of fast prefixes (codegen-gap item 7).

```dewy
br_warn_update_float=(n:int64 a:int64 b:int64):>void=>{
    ...
    warn(nodes[n].pos "a number with a fraction ...")   # warn is cold: so is this function
}
```

Cost: one pass over IR already built for the inliner; block reordering is
linear. Risk: inference only knows what the library marks; `call_head_slow`
is rare for reasons only its author knows.

**B. Function tags (new surface).** `$cold` (rare: never inlined into a caller,
calls to it predicted not taken, optimized for size) and `$noinline` (kept out
of line, no other claim; for frames you want to see in a profile, or a
benchmark harness). Both prefix the declaration as `$warn_if` does.

```dewy
$cold
call_head_slow=(n:CDWord expected:CDWord):>CDWord=>{ ... }
```

Cost: the reader accepts two more prefix tags; lowering sets the existing
`ir.noinline` flag; `$cold` also feeds layout. Effectively free at compile
time. Risk: tags rot as code changes. A wrong `$cold` costs speed, never
correctness, so it fails safe.

**C. Always-inline (`$inline`).** Only if a site needs it. None of the 147
sites do; they all keep something out. Hold it back; a recursive `$inline`
would have to be an error.

### Recommendation

A, then B with only `$cold` and `$noinline`. **New surface: two metatags**,
reversible, so implement provisionally and flag. `$inline` waits for a real
site. Delete every guard and `*_noinline_hook` global in the same series.

---

## 2. Hand-split `*_slow` / `*_fast` pairs

### The problem

88 `*_slow` functions (45 files), plus `*_rare` and `*_fast` variants. The
author moves the rare path to a second function so the hot one stays small,
inlinable and spill-free:

```dewy
# checker_literals.dewy:258: a hand-inlined fast path, then the rest
xl_check_int=(n:XLWord expected:XLWord):>XLWord=>$unsafe {
    let hdr=(xl_nodes as ptr<ptr<int64>>)[0]
    let nd=(((hdr as ptr<uint8>) + 24) as ptr<Node>) + n
    ...
    if not xl_exact_measure[0] and hdr[0] =? 1 {
        if expected =? 0 { ...; return initial }
        ...
    }
    xl_check_int_slow(n expected initial)   # half the logic again, with the slow cases
}

# node_store.dewy:225, checker_call_resolve.dewy:487 (rfc_finish_rare): same shape
```

The split duplicates logic (`xl_check_int_slow` repeats the fast case's
writes), and the two halves must agree.

### Prior thinking

As entry 1; the facility is the same family. Codegen-gap item 7 already
names `__alloc_z`/`__alloc_slow` as the pattern to automate.

### Other languages

- GCC/LLVM: hot/cold splitting and partial inlining (`-fpartial-inlining`,
  LLVM `HotColdSplitting`), driven by `cold`, `__builtin_expect`, profiles.
- C++20 `[[likely]]`/`[[unlikely]]` on statements; Rust `core::hint::cold_path`
  (nightly) and `likely`/`unlikely` intrinsics; Zig `@branchHint(.cold)` inside
  the branch's block, the same placement as below.

### Designs

**A. `$cold` at the top of a scope (new surface, same tag as entry 1).**
Batch 9's rule already says a setting at the top of a scope covers that scope.
The compiler outlines a cold region into its own function when it is large
enough to hurt the caller's registers, and always moves it to the end.

```dewy
xl_check_int=(n:XLWord expected:XLWord):>XLWord=>{
    let node=@nodes[n]
    let initial=xl_int_default(n)
    if expected =? 0 and not xl_exact_measure {
        node.type=int32(initial); node.flags |= 384; return initial
    }
    if needs_coercion(expected initial) {
        $cold
        return xl_coerce_literal(n expected initial)   # or the body itself, inline
    }
    ...
}
```

Cost: region outlining needs live-in/live-out sets for the region (the
backend has liveness); outlining is release-only, while default builds just
reorder blocks. Linear in the region.

**B. Branch-probability inference only (compiler).** Ball–Larus heuristics:
loop back edges taken, paths to cold calls not taken, error-union returns not
taken. Removes the need in common cases, but the checker's slow paths are rare
for domain reasons the compiler can't see.

**C. A library `likely(cond)`.** An identity function the compiler treats
specially. Rejected: compiler magic on a name, and it reads as a run-time
operation.

### Recommendation

B always on, plus A for the rest. **New surface:** the same `$cold` tag as
entry 1, allowed at the top of a block. If David prefers one tag per meaning,
the block form could stay compiler-inferred only; the function form covers
most of the 88 sites, since their slow halves are already functions.

---

## 3. Raw string-header reads to avoid retain/release

### The problem

Reading `names[nm]` retains the string and releases it after a one-byte look,
so the author reads the header:

```dewy
# checker_assignment_decls.dewy:147: "does the name start with '$' and have ≥ 6 bytes?"
let hdr=(names.ptr as ptr<ptr<uint8>>)[nm]
if hdr =? (uint64(0) as ptr<uint8>) or (hdr as ptr<int64>)[1] <? 6 or hdr[24] not=? uint8(36) {return t}
...
if not starts_with(names.ptr[nm] "$chain") {return t}

# checker_expr.dewy:253: "is it `$…` or `__…`?"
let hdr=(xe_names[0].ptr as ptr<ptr<uint8>>)[nid]
if hdr not=? (uint64(0) as ptr<uint8>) {
    let nlen=(hdr as ptr<int64>)[1]
    if nlen >=? 2 { let b0=hdr[24]; if b0 =? 36 or (b0 =? 95 and hdr[25] =? 95) {return true} }
}
```

46 `as ptr<ptr<uint8>>)[` sites, 41 in `checker_expr.dewy`. The author wants
`name.starts_with("$")` at the cost of two loads and a compare.

### Prior thinking

- GOALS: "Sharing is either unobservable or written in the source." The old
  reference (`arrays-and-containers.md`): "The compiler may implement an
  unobservable copy as a move, borrowed read, shared immutable backing
  storage..." Already decided: this is the compiler's job.
- `ownership.md`: every owning boundary picks `Borrow`, `CopyInit`, `MoveInit`
  or adoption; "Borrow requires a checked nonescaping read/stability proof."
- Standing: immutable shares aren't copies.

### Other languages

- Swift: ARC optimizer removes retain/release pairs around borrowed uses
  (`guaranteed` parameters, OSSA). Rust: `&str` borrows, no count at all.
- Lobster and Koka (Perceus): compile-time RC elision, borrowed parameters
  inferred.

### Designs

**A. Borrowed element reads (compiler).** An element read whose result is used
only by non-escaping, non-mutating operations (a borrowed receiver, `.length`,
indexing, comparison) and with no write to the container before its last use
is a borrow: no retain, no release. Within one expression, no call intervenes
and the proof is local. Across statements, the write summaries (shared with
4, 5, 11) say whether a call may write `names`.

```dewy
decl_observed=(s:AssignmentDeclWord t:AssignmentDeclWord):>AssignmentDeclWord=>{
    let name=names[nodes[s].name]      # borrowed: no retain
    if not name.starts_with("$chain") {return t}
    ...
```

Cost: a def-use walk per managed read, O(uses); summaries amortized over the
build. Risk: a missed write (through an alias the summary doesn't see) would
free a live string. Summaries must be conservative for indirect calls.

**B. Constant-argument specialization of `starts_with`** (compiler):
`s.starts_with("$")` with a constant becomes a length check and a byte compare,
by inlining. Falls out of partial inlining in entry 1.

**C. Index invariants (out of scope here).** `names[nm]` still needs a bounds
proof; the real fact is "every `Node.name` is an index into `names`". A field
refinement tying an integer field to a table's length would discharge it.
Reported as a discovery, not designed here.

### Recommendation

A + B. **Compiler-only**, no new surface.

---

## 4. Header pokes for unique, in-capacity writes

### The problem

```dewy
# node_store.dewy:213: push a Node, return its index
node_mk=(@store:array<Node> kind:NK pos:int64):>int64=>$unsafe {
    let sp=store.ptr
    let sh=(sp as ptr<int64>) - 3          # [refcount length capacity]
    let idx=NodeWord(sh[1])
    if sh[0] =? 1 and idx <? NodeWord(sh[2]) {
        sh[1]=int64(idx + 1)
        let dst=sp + idx
        mem_set(dst as ptr<uint8> 0 size_of<Node>)
        dst[0].kind=kind; dst[0].pos=pos
        return int64(idx)
    }
    node_mk_slow(@store kind pos)
}

# elf_format.dewy:15 (put16/32/64): the same for bytes, writing a uint16 at once
# checker_expr.dewy:1126: `if (p - 3)[0] =? 1 { __set_len(buf 0); xe_args_pool.push(buf) }`
```

The author wants `store.push(Node[kind=kind pos=pos])` to cost a unique check,
a capacity check, two stores and a length bump, with growth out of line.

### Prior thinking

- GOALS: "a unique buffer can be mutated in place after one check"; COW is
  the default and stays.
- `ownership.md`: "Hook results initialize fresh storage directly."
- `$lend(@bytes reserve=n)` already reserves and raw-writes bytes under a
  loan, and checks `set_length` against the reservation.
- Release builds already have a unique-global analysis
  (`lower_uniqueness.dewy`, extended in `91d56f599`).
- A public "is this unique" query would make sharing observable, against
  GOALS.

### Other languages

- Rust: `Vec::push` inlines its fast path; `reserve` then `push`;
  `spare_capacity_mut`; `Rc::get_mut` (uniqueness as `Option`).
- Swift: `isKnownUniquelyReferenced`, `reserveCapacity`; the optimizer hoists
  uniqueness checks out of loops.
- C++: `emplace_back` builds in place.

### Designs

**A. Make the plain spelling fast (compiler).** Partial-inline the runtime's
`push` (entry 1); build a record literal directly in the destination slot
(no temporary, zero only fields the literal doesn't set); `let i = xs.length;
xs.push(...)` needs nothing more.

```dewy
node_mk=(@store:array<Node> kind:NK pos:int64):>int64=>{
    let index=store.length
    store.push(Node[kind=kind pos=pos])
    index
}
```

**B. Facts from `reserve` (compiler; existing method).** After
`b.reserve(n)` the facts engine knows "unique, and capacity ≥ length + n"
until a call that may share or resize `b` (write summaries). The next `n`
pushes compile to stores.

```dewy
put16=(@b:array<uint8> v:ElfWord):>void=>{
    b.reserve(2)                  # one check, cold growth
    b.push(uint8(v & 0xff))       # no check
    b.push(uint8(v >> 8))         # no check; may merge into one 16-bit store
}
```

Cost: two facts per array place (`unique`, `spare ≥ k`), killed by calls whose
summary may touch the place; O(1) per push. Risk: a fact surviving a call
that shares the buffer (e.g. stores it in a global) would write into a shared
buffer. The summary must count "may share" as well as "may write".

**C. Expose uniqueness (`xs.is_unique`).** Rejected: makes sharing observable.

### Recommendation

A + B. **Compiler-only**; `reserve` already exists.

---

## 5. `.ptr` cursor loops

### The problem

666 `let x = y.ptr` caches, kept honest by `tests/test_ptr_caches.py`, a lint
that flags a cached pointer used after a call that might reallocate.

```dewy
# dewy_lex.dewy:118: a checked span, then a raw pointer
dx_bytes=(source:string start:int64 stop:int64):>ptr<uint8>=>{
    $runtime_assert 0 <=? start and start <=? stop and stop <=? (source as array<uint8>).length
    (source as array<uint8>).ptr
}

# dewy_lex.dewy:277: scan to the next interesting byte
let ltab=dx_lazy_p      # table pointers hoisted from globals
let cls=dx_cls_p
loop i <? st { c=p[i]; k=ltab[c]; if k not=? 0 {break}; i+=1 }

# lexer_scan.dewy:740: relies on a sentinel byte after the text
loop p[i] =? 32 {i += 1}
```

The author wants no bounds checks (the loop condition already bounds `i`),
the data pointer and length loaded once, and the table base in a register.

### Prior thinking

- GOALS and `no_traps.md`: partial operations are proven from facts; the
  compiler must "prove its indexes the way the no-traps work asks of user
  code" (codegen-gap item 3, length half: ≤3.31% panel, 6.93 points under
  GCC-quality code).
- Structural round 2, item 1: "Summarize guarded, unit-stride cursor loops."
- LANGUAGE.md: `loop i in [0..n)` and guards prove indexes; slices
  `xs[a..b)` are proven like indexes; an index by a `uint8` into a
  `length=256` table is always in bounds.
- `idiomatic_facts.md`: facts should come from the algorithm's own questions.

### Other languages

- Rust: iterators and slices remove checks; LLVM hoists `len` loads when
  `noalias` says nothing writes the `Vec`.
- Swift: bounds-check hoisting; Go: "prove" pass removes checks after
  `if i < len(s)`; Julia: `@inbounds` (opt-out, unsafe).
- Zig: slices with `[*]T` many-pointers; sentinel-terminated slices
  `[:0]const u8` make a NUL a type fact.

### Designs

**A. Proofs plus header hoisting (compiler).** Prove `p[i]` from `i <? st` and
a fact `st <=? xs.length` (from a slice, a guard or a `$runtime_assert`).
Keep the data pointer and length of `xs` in registers across the loop when the
write summaries of the loop's calls don't touch `xs`. Delete the lint.

```dewy
dx_lazy_end=(text:array<uint8> i0:int64 stop:int64):>int64=>{
    $runtime_assert stop <=? text.length         # or a slice: text[i0..stop)
    let i=i0 + 1
    loop i <? stop {
        let k=LAZY[text[i]]                     # const table: both indexes proven
        if k not=? 0 {break}
        i+=1
    }
    ...
```

Cost: the loop summaries of structural round 2 plus a write-set query per
call in the loop; linear in the loop body. Risk: summaries for indirect calls
and callbacks must be conservative, or a resize leaves a stale pointer.

**B. Sentinel facts for strings (compiler + runtime contract).** If every
string's buffer guarantees a readable zero byte at `length`, a scan that stops
on a non-zero byte class needs no bound check. Risk: slices and views don't
have the sentinel; the fact must stay with whole strings only. Measure before
committing to the runtime contract.

**C. A cursor type (library).** `text.cursor(start stop)` with `.peek`,
`.advance`, `.at_end`, compiled to a pointer walk. Adds names and a second way
to iterate; only worth it if A fails on real loops.

### Recommendation

A, with B only after a bound. **Compiler-only.** This is the no-traps length
stream; the summaries are shared with 3, 4 and 11.

---

## 6. Bit-packing by hand

### The problem

```dewy
# util_ops.dewy:100 and every `pos >> 40`: file index in the high 24 bits
util_mkpos=(file:UtilWord off:UtilWord):>int64=>(file << 40) | off

# node_store.dewy:75, 413: op in the low 8 bits, cold-field index in the high 24
op_ext:uint32=0
let e=NodeWord(store.ptr[NodeWord(n)].op_ext >> uint32(8))

# facts_slice_prep.dewy:1291: (node, flags) pairs as one int64 each
fp[fi]=(tn << 8) | fv

# checker_literals.dewy:265: flags as raw numbers
nd[0].flags |= 384
```

The author wants smaller hot records, one load for two fields, and arrays of
small pairs without padding. A hot/cold field split (`NodeExt`, behind
`op_ext`) is also done by hand.

### Prior thinking

- The old reference, `numeric-types.md`: `int`/`uint` semantics "do not
  silently change to machine-width overflow because a compiler chooses a
  compact representation". Compact representation is already the compiler's
  choice.
- Rule 6 and memory: internal representations are ours to choose.
- Refinements and `nat`/`addr` carry ranges; literal unions are finite; C
  layout is only promised for `$extern` records.
- Nothing decided about packed or bitfield layouts.

### Other languages

- C: bitfields, layout implementation-defined. Zig: `packed struct` backed by
  an integer, with `u3`/`u24` fields. Odin: `bit_field`.
- Rust: no bitfields (crates `bitflags`, `modular-bitfield`); niche
  optimization packs enums into spare bits. Swift does the same for enums
  automatically.

### Designs

**A. Range-refined fields stored narrow (compiler).** A field whose type
bounds its range is stored in that many bits, and adjacent narrow fields pack
into one word. The program says what values are possible; the compiler picks
the bits.

```dewy
Pos:type=[file:nat<(<? 1 << 24)> offset:nat<(<? 1 << 40)>]      # 8 bytes
Node:type=[kind:NK op:Op ext:nat<(<? 1 << 24)> ...]              # kind+op+ext share a word
let marks:array<[node:nat<(<? 1 << 56)> flags:uint8]>=[]          # 8 bytes per element
```

Cost: layout once per record type; loads become shift-and-mask. Risks: a
place `@node.ext` to a packed field must become a get/set pair, not an
address; two parallel tasks writing neighbouring packed fields race on one
word, so a record written by more than one task stays unpacked (or the checker
treats the word as the unit). Only records without C layout.

**B. Flags as a set of a literal union (compiler; existing construct).**
`set<'checked' | 'stmt' | 'private'>` with a finite element type is stored as
a bit mask; `flags.add('checked')` is an OR.

```dewy
NodeFlag:type='checked' | 'literal' | 'stmt' | ...
node.flags.add('checked')       # was: flags |= 128
```

Cost: representation choice for `set<U>` with a finite `U`; trivial
operations. Risk: iteration order of a set is first-seen today; a bit set
iterates by member order. Needs a rule (member order is natural for flags).

**C. `$packed` tag on a record (new surface).** Forces minimum size, and is an
error if a field's range is unknown. Hold back until A shows a site that
needs forcing.

### Recommendation

Measure first: these packings are already done by hand, so the facility buys
readability at equal speed, and A must match the hand layout on the panel. Then
A + B, **compiler-only**. C only if a site needs it.

---

## 7. Generation-stamped "seen" arrays

### The problem

```dewy
# facts_slice_prep.dewy:322: a map from node to flags, reset in O(1)
fact_mark_touch=(n:SlicePrepWord):>void=>$unsafe {
    if mark_stamp_p[n] =? mark_gen {return}
    mark_stamp_p[n]=mark_gen
    mark_flags_p[n]=uint8(0)
    mark_head_p[n]=int32(-1)
    fsp_mark_touched.push(int32<overflow='wrap'>(n))   # to iterate what was touched
}

# effect_scan.dewy:567: with the wraparound handled by hand
es_seen_gen += 1
if es_seen_gen >=? (EffectScanWord(1) << 36) {
    es_seen_gen=1
    loop i in [0..effect_seen.length) {effect_seen.ptr[i]=0}
}

# facts_compare.dewy:178: `if seen_g[ra] =? gen {...}`
```

The author wants a set or map over dense integer keys with O(1) clear, O(1)
membership, and iteration over the keys touched since the clear.

### Prior thinking

- Fact-state round 1, candidate 5: "Generation counters instead of clears."
- Memory: container operations are methods; no compiler magic, library on
  reusable primitives.

### Other languages

- Briggs–Torczon sparse set (1993); LLVM `SparseSet`, `SparseMultiSet`.
- Rust: `fixedbitset`, `bit-set` (clear is O(n/64)). Zig:
  `std.DynamicBitSet`. Go, Swift: none in the standard library.

### Designs

**A. Library dense set and map (new names).** Keys are naturals below a
capacity that grows on demand. `.clear()` bumps a generation; wraparound,
growth and the touched list live inside.

```dewy
let marks=DenseMap<uint8>()         # provisional name
marks.clear()                      # O(1)
if n not in? marks {marks[n]=0}
loop n in marks.keys {...}         # touched since the clear, in touch order
```

Cost: library code only; speed depends on its methods inlining (entry 1).
Risk: `in?` on a key past capacity must be `false`, not a trap.

**B. Pick the representation of `set<nat>` automatically.** Rejected for now:
the representation would depend on usage patterns the compiler can't see
(dense or sparse keys).

### Recommendation

A, **library, with new type names** for a cold-read test (candidates:
`DenseSet`/`DenseMap`, `StampedSet`, `IndexSet`). Small.

---

## 8. Pooled scratch arrays in globals

### The problem

```dewy
# facts_joins.dewy:719: take seven buffers, and put them back on every exit
let left=fj_left_pool; fj_left_pool=[]; left.clear()
let right=fj_right_pool; fj_right_pool=[]; right.clear()
... (5 more)
if a.differences.length =? 0 and b.differences.length =? 0 {
    fj_left_pool=left; fj_right_pool=right; fj_merged_pool=merged
    fj_chg_l_pool=chg_l; fj_chg_r_pool=chg_r; fj_chg_idx_pool=chg_idx; fj_pairs_pool=pairs
    return s
}
...   # and again at the end

# checker_expr.dewy:1096: a pool of argument arrays, returned only when unique
let xe_args_pool:array<array<int64>>=[]
```

33 such globals. The author wants a fresh empty array per call that keeps its
capacity from the last call, with no allocation.

### Prior thinking

- Decided placement order (ownership model): static sizing, then arenas,
  then heap.
- `$allocator(@scratch) expression` with `Arena` is implemented. It doesn't
  fit here: inside it, outer variables may only receive plain data, and these
  functions write fact state outward.
- Escape and last-use analysis exist (ownership slices 1–3, `copies.jo`).

### Other languages

- Zig: allocators passed explicitly; `ArrayList.clearRetainingCapacity`.
- Rust: `Vec::clear` keeps capacity; `thread_local!` scratch buffers by hand.
- Go: `sync.Pool`. Odin: `context.temp_allocator`. Jai: temporary storage.

### Designs

**A. Static placement with retained capacity (compiler).** A local array that
doesn't escape, in a function that is never re-entered (not in a recursive
cycle, not reachable from a callback or a second task), gets one per-thread
buffer: emptied at entry, capacity kept. That is "static first" applied to
buffers.

```dewy
fj_join=(a:FactState b:FactState):>FactState=>{
    let left:array<int64>=[]      # no allocation after the first call
    let right:array<int64>=[]
    ...
    if a.differences.length =? 0 and b.differences.length =? 0 {return s}
```

Cost: uses existing escape facts and the call graph's recursion components;
O(locals). Risks: memory held at its high-water mark forever (cap it, or give
it back at idle); re-entry through a callback must be ruled out
conservatively, or the buffer would be shared by two activations.

**B. Arena for the pass.** Existing surface, wrong fit (above).

**C. A library pool whose leases return on drop (new names).** `let left =
pool.take()`; the lease's `$__drop__` hook puts the buffer back on every exit.
Explicit, works where A can't prove non-reentry.

### Recommendation

A, **compiler-only**. C as the explicit fallback if a hot site can't be
proven; it would need names.

---

## 9. Hand-built byte and token tables

### The problem

```dewy
# dewy_reader.dewy:149: dispatch mode per token, typed by hand by "frozen ordinal"
# 1=unconditional stop, 2=dot, 3=lparen, 4=lbrack, 5=plus/minus, ...
const RD_EXPR_MODE:array<uint8 length=128>=[
      9   3   1   4   1   0   1   0   1   0   2   0   1   0   5   5 \
    ...
match RD_EXPR_MODE[op_ord] { <1> => ... <9> => ... <2> => ... }

# parser_expr.dewy:139: read the token's ordinal through a raw pointer, mask to stay in bounds
if ExprWord(PE_CONT[int64(((tp + 1) as ptr<uint32>)[0]) & 127]) <=? minprec {

# lexer_scan.dewy:178: LX_CLS, 256 hand-typed classes; dewy_lex.dewy:73: dx_cls_arr again
```

The tables duplicate facts about the token union and byte classes as numbers
that drift silently when a token is added. The author wants one load per
lookup, from read-only data.

### Prior thinking

- `const` exact arrays (`array<uint8 length=256>`) exist and live in
  read-only data; a `uint8` index into one is proven.
- `totaldict<K V>` over a finite key is total; a `const` total dictionary
  proves every lookup (LANGUAGE.md 3138).
- Compile-time execution runs ordinary checked code; `members(U)` iterates a
  literal union at compile time.
- Self-hosting hot-path round 1: an exhaustive `match` on a literal union
  already compiles to a jump table, "followed by a constant assignment per
  arm".

### Other languages

- GCC/LLVM: switch-to-lookup-table when every case yields a constant.
- Zig: `comptime` blocks build arrays; `std.enums.EnumArray`.
- Rust: `const fn` tables, `match` lowered to tables; Jai: `#run`.

### Designs

**A. `match` with constant arms becomes a table (compiler).** A dense `match`
on a `uint8` or a literal union whose arms are all constants lowers to one
load from a read-only table.

```dewy
continues=(t:DewyToken):>uint8=>match t {
    'plus' | 'minus' => 81
    'dot' | 'lparen' => 255
    ...
    _ => 0
}
if tok.space and continues(tok.symbol) <=? minimum {...}   # one load after inlining
```

**B. `const` tables built by a compile-time comprehension (compiler).**
Already legal surface; the work is evaluating it once and emitting read-only
data.

```dewy
const CLASS:array<uint8 length=256>=[loop b in [0..256) byte_class(uint8(b))]
const CONT:totaldict<DewyToken uint8>=[loop t in members(DewyToken) t -> continues(t)]
```

**C. A `const totaldict` over a finite union is a dense array.** Indexed by
the member's ordinal; no hash, no bounds check.

Cost: comptime evaluation once per build (a few hundred calls); table
lowering is linear in arms. Risk: comptime cost if a table is large; it is
bounded by the key domain.

### Recommendation

A + B + C, **compiler-only**, no new surface. Then delete the hand tables and
the raw ordinal reads.

---

## 10. Run-time gated SIMD helpers

### The problem

```dewy
# lower_functions.dewy:186: the lowering recognizes a function by name and file path
if LFnWord(nodes.ptr[decl].name) =? line_scan_id {
    let sf=pos_file(nodes.ptr[decl].pos)
    if ... files.ptr[sf].path.endswith("/line_table.dewy") ... {
        ir.raw_mem = true; ir.noinline = true;
        if want_cpu_flag { e_if(rt_global("__cpu_avx2")); emit('findb' ... -4); e_else(); ... }

# lower_functions.dewy:146: same for byte searches from lib/core/str.jo (find_bytes_set)
# line_table.dewy:44: the fallback body bootstrap, debug, arm64 and wasm run
```

The author wants fast byte search and line scanning, with AVX2 chosen at run
time in one binary. The way it's done is compiler magic: a function's body is
replaced because of its name and file.

### Prior thinking

- Memory and rule 6: no compiler magic; build on reusable primitives.
- `$intrinsic` (LANGUAGE.md 5074) declares a function the compiler provides.
- Targets round 1, §10 (out of scope there): run-time CPU dispatch for
  hand-written intrinsics, "`if cpu.has('avx2') {...}` compiling its arm with
  the feature on", is a separate feature; dogfood program 03 scored 4 for
  lacking it. Vectorized loops already dispatch at run time.
- `$target.features` (targets proposal) folds at compile time only.
- Dotted operators work element-wise on arrays (`.+`, `.*`).

### Other languages

- Rust: `std::simd` (nightly), `#[target_feature(enable = "avx2")]` plus
  `is_x86_feature_detected!`. C/GCC: `target_clones` (ifunc dispatch).
- Zig: `@Vector(32, u8)`, `@reduce`; Odin: `#simd[32]u8`; Swift: `SIMD32<UInt8>`.
- Mojo: `SIMD[DType.uint8, 32]` as a first-class type. Julia: LLVM vectors,
  per-CPU sysimages.

### Designs

**A. Now: `$intrinsic` library functions (no new surface).** Declare
`find_byte`, the byte-set search and `line_starts` as intrinsics in the
library; the compiler provides their bodies per target, AVX2 gate included.
Same code as today, without matching names and paths.

**B. Later: SIMD on fixed arrays (compiler + library).** `array<uint8
length=32>` with dotted comparisons gives a mask; the backend keeps such
values in vector registers. Mask operations need names.

```dewy
let chunk:array<uint8 length=32>=text.load32(i)         # provisional
let hits=(chunk .=? b'\n').bits                         # provisional: mask to uint32
if hits not=? 0 {return i + hits.trailing_zeros}
```

**C. Later: run-time dispatch.** A condition whose arm is compiled with the
feature on and chosen once at start (the targets item). Or automatic: any
function using vector-width operations is compiled twice and dispatched by
a pointer patched at start, as vectorized loops already do.

### Recommendation

A now (**compiler/library, no new surface**, small). B and C after the
targets work; both need **new names** (mask members, the dispatch condition).
Prefer the automatic form of C.

---

## 11. Seven-local limits and hand-hoisted globals

### The problem

```dewy
# lexer_scan.dewy:731
# Tight register-resident scan loop: 5 live locals (p, i, lim, sl, cls) plus c0
# fit in the 6 callee-saved registers; ... no short-lived locals cross any call.
lex_scan_loop=(p:ptr<uint8> i0:LexScanWord lim:LexScanWord cls:ptr<uint8>):>void=>$unsafe {

# checker_vardecls.dewy (f170037a4): vd_nodes[0].ptr[s].b, .a, .pos → one hoisted pointer
let np=vd_nodes[0].ptr
let b=VWord(np[s].b)
let fl=VWord(np[s].flags)

# dewy_lex.dewy:277: `let ltab=dx_lazy_p; let cls=dx_cls_p` copies globals to locals
```

The author wants loop state in registers and each global or array header
loaded once, not after every call.

### Prior thinking

- Regalloc round 1: live-range splitting can recover at most 0.45%; the
  traffic comes from values live across calls. Proposed remedies:
  rematerialize cheap values, shrink live values, inline fast paths.
- The workaround entry itself: "nothing for the language".

### Other languages

- LLVM/GCC: GVN and LICM reuse loads across calls when alias analysis says the
  callee doesn't write the location (`readonly`, `noalias`, mod/ref summaries).
  Rematerialization in the allocator.

### Designs

**A. Load reuse across calls by write summaries (compiler).** A global, or an
array's data pointer and length, survives a call whose summary says it isn't
written. The plain spelling becomes as fast as the hoisted one.

```dewy
let b=vd_nodes[s].b         # header loaded once; later reads reuse it
let fl=vd_nodes[s].flags    # no call in between writes vd_nodes
```

**B. Rematerialize instead of spill (compiler).** Constants, global addresses
and loads of unwritten globals are re-done at the use instead of occupying a
callee-saved register across calls. Bound it per regalloc round 1 first.

### Recommendation

A + B, **compiler-only**. A is the same write-summary analysis as 3, 4 and 5.

---

## Discoveries outside the 11

- **Globals as `ptr<array<T>>`** (`checker_expr.dewy:99`, `checker_literals.dewy:38`):
  modules share the node and type tables through raw pointers to dodge COW
  and the unique checks. Write summaries plus the unique-global analysis
  should make a plain module-level array (or an `@` parameter) as fast; worth
  its own workaround entry.
- **Hand hot/cold field split** (`NodeExt` behind `Node.op_ext`): automatic
  record splitting is a possible facility, related to 6.
- **Index invariants** ("every `Node.name` indexes `names`"): a field
  refinement tied to a table's length would discharge most of the checker's
  bounds checks; related to 3 and 5.
