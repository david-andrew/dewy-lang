# Rank-generic arrays (round 1)

Scratch: `~/dev/tmp/aoc/rank-generic/` (`probe/`, `twins/`, `dogfood/`, `cold/`). Compiler
results are from master `8d68f112b` (2026-12-04), `tools/dewy`, on this desktop.

## Summary

**Recommendation: write the rank-free shape as a rest pattern, `array<T length=[...dims]>`.**
It reuses the rest-parameter spelling inside the shape list that `length=[r c]` already uses.
`dims` is always the list of extents, `[100]` at rank 1 too, and `dims.length` is the rank.
That single form answers both problems:

```dewy
like      = (a:array<float64 length=[...dims]>) => zeros(dims...)          # any rank, 1-D included
normalize = (a:array<float64 length=[...dims]>):>array<float64 length=[...dims]> => ...
total     = (a:array<float64 length=[...]>):>float64 => sum(a)               # nothing to name
bmm       = (a:array<float64 length=[...batch m k]> b:array<float64 length=[...batch k n]>)
            :>array<float64 length=[...batch m n]> => ...                    # leading axes
mse       = (p:array<float64 length=[...dims]> t:array<float64 length=[...dims]>) => ...   # same shape, checked
Param:type = [name:string values:array<float32 length=[...]>]               # a field of any rank
```

- **`array<T>` stays 1-D, always**, generic code included. It is `array<T length=n>` with `n`
  unbound, and `xs.length` stays an int. Passing a 2-D array where `array<T>` is expected gets
  a fix-it: "`array<T>` is 1-D; for any rank write `array<T length=[...]>`".
- **`NDArray` becomes internal.** A user mention is an error that names the replacement. Error
  messages print `array<float64 length=[...]>`, not `NDArray<float64>`.
- **Problem 2 gets two answers, one per style of code:**
  1. *Annotated:* under a rank-free type, `a.length` is the shape list at every rank (it equals
     `dims`), so `zeros(a.length...)` and `zeros(dims...)` work at rank 1. Static types decide:
     `.length` is an int only when the type says 1-D. NumPy's `.shape` and Julia's `size`
     behave this way.
  2. *Unannotated:* **an integer spreads as one argument.** `like = (a) => zeros(a.length...)`
     on a 1-D `xs` becomes `zeros(xs.length)`, the 1-D form, and the caller gets a 1-D array
     back. Julia's `zeros(3...)` works the same way, because numbers iterate once there.

**New spellings:** one construct, the rest pattern `...name` (or bare `...`) as an element of
a `length=[ ]` shape, at most once per shape. Three of three cold readers read it correctly
in every snippet. The other two changes are semantics, not syntax. Integer spread and the
rank-free `.length` pass the two-question test, are reversible, and are implemented
provisionally and flagged.

**Strongest counterargument:** readers expect `array<float64>` to mean "any rank". All three
cold readers assumed a plain `array<float64>` parameter accepts a 480×640 image. That is also
David's early note ("Array is non-specific in the number of dimensions it has",
`resources/discussion_points.md` §unified naming). The other way to honour it is for
`array<T>` in a parameter to accept any rank. Then `xs.length` could not be an int for any
parameter, which breaks the ~everywhere 1-D code the brief keeps. This design keeps one type,
`array`, with the rank in `length=`: `array<T>` is the 1-D instance, and the fix-it covers the
first encounter. A second, smaller one: readers expected `a.length` under `[...]` to be `100`
at rank 1, not `[100]`. It can't be an int there, because the rank is unknown statically, so
the list is the only well-typed answer. Docs and hover must say it.

## 1. Inventory

**Where rank-free arrays are spelled today** (all `NDArray<T>`, the internal type):

| Where | Sites | Use |
|---|---|---|
| `tests/cases/**.dewy`, `tests/ladder/{08,39}` | ~30 files | parameters and results (`m:NDArray<float64>`, `:>NDArray<T>`), `@m:NDArray` (7), `array<NDArray<…>>` (2), `NDArray<T>?` (1), the record literal `NDArray<T>[data shape]` (4) |
| `tests/test_*.py`, `tests/fixtures/leaf_outputs` | ~12 files | embedded programs and expected messages that print `NDArray` |
| `docs/LANGUAGE.md` | 8 | 3545 (the rank-free parameter rule), 3610 (representation), 3057, 3775, 3849–3858 (GPU) |
| `lib/prelude/nd.dewy` | 10 | constructor result types; these become `array<T length=[...]>` or stay internal |
| `lib/std/nd.jo`, `lib/game/gpuarray.jo` | 85 | the implementation, internal, unchanged |
| `docs/design/proposals/**` | ~15 | history, unchanged |
| `examples/`, `bench/` | 0 | none |

**What works today** (`probe/`):

| Probe | Result |
|---|---|
| `zeros([5]...)`, `reshape(v 4)` | a rank-1 `NDArray`, `.length` is `[5]` |
| `let s:array<float64> = rank1` | converts; `s.length` is `5`. `array<float64 length=[n]>` accepts both representations |
| `array<T>` ← 2-D | obligation `x.length.length =? 1`, unprovable |
| `NDArray<T>` ← flat 1-D | rejected: "expects NDArray<float64>, found array<float64>". No rank-free parameter accepts 1-D input today |
| `like = (a) => zeros(a.length...)` on 1-D | error: "`...` spreads a container … (found int64)" (David's case) |
| `zeros(b... 3 4)` | works: spread mixes with other arguments |
| `product(dims)` | works (the element count) |
| `ndim(xs)` on a flat 1-D array | error, no overload (should be 1) |
| `array<float64 length=[...]>` | parse error |

**What the checker and prover need** (`twins/`, today's `NDArray` versions of the dogfood):

| Fact | Needed by | Today |
|---|---|---|
| shape equality of two parameters (repeated `dims`) | `mse`, `add` | missing: `pred .- target` asks for broadcast compatibility (t12) |
| rank ≥ 1, and `a.length` ≡ `dims` | `dims[0]`, `print_tensor` | missing: `a.length[0]` is unproven (r4) |
| `a[i ..]` with `0 <=? i <? dims[0]` gives shape `dims[1..]` | `print_tensor` | missing (t01) |
| element count = `product(dims)` (the storage invariant, already a type invariant) | `min`/`max` after `if product(dims) =? 0` | missing: the guard doesn't discharge "`a.data` nonempty" (t03b), and the message names the internal `a.data` |
| each extent ≥ 0 | spreads into `zeros` | present (`__nd_dims`) |
| fixed trailing names: `m` = `a.length[end - 1]` | `bmm`, `add_bias` | new, the same as fixed shapes today |
| a result shape returned to the caller | `normalize(img)[0 0]` | present for `[m n]` results; extend to rest |

Every fact is local to a binding that uses the rest pattern, at O(rank) per use. Nothing runs
where no rank-free type is written, so the compiler's own build doesn't change.

## 2. Precedent

- **NumPy:** `ndarray` is rank-free; `a.shape` is always a tuple (`(100,)` at rank 1), and
  `len(a)` is the first axis. Typing: `NDArray[np.float64]` carries no rank. gufunc
  signatures write leading axes as `(...,m,n)`.
- **Julia:** `Array{T,N}`, and `AbstractArray{T}` leaves `N` free. `Vector{T}` = `Array{T,1}`.
  `size(a)` is always a tuple; `length(a)` is the element count. Numbers iterate once, so
  `zeros(3...)` works.
- **Rust `ndarray`:** `ArrayD<T>` (`IxDyn`) is rank-free, `Array1`/`Array2` fix the rank.
  `.dim()` is a `usize` at rank 1 and a tuple at rank 2 (Dewy's `.length` split), and
  `.shape()` is always a slice. Generic code copies a shape with `raw_dim()`.
- **C++ `mdspan`:** the rank is always static (`dextents<size_t, N>`); generic code is a
  template over `Extents`. It has no runtime rank.
- **MATLAB:** every array is at least 2-D; `size(a)` is always a vector, so
  `zeros(size(a))` is rank-generic.
- **Python typing / jaxtyping:** `Array[*Shape]` (`TypeVarTuple`) and
  `Float[Array, "*batch h w"]`. A variadic shape binder with fixed trailing axes is this
  design's `[...batch h w]`.
- **Futhark:** the rank lives in the type (`[n][m]t`), and functions can't be rank-polymorphic.
- **Mojo:** `Tensor[dtype]` has a runtime rank and `.shape()`; `LayoutTensor` is static.

Two lessons. Every rank-free design has a shape value that is always a list. Where a 1-D view
gives an int (Rust's `.dim()`, Dewy's `.length`), a list-valued alternative sits beside it.
Dewy gets it from the static type rather than a second member.

## 3. Problem 1: naming "any rank"

| Candidate | Example | Cold read | Two-question test | Verdict |
|---|---|---|---|---|
| **R: rest pattern** | `array<T length=[...dims]>`, `[...]`, `[...batch m n]` | 3/3 correct on all five lines, confidence 3–5 | common path easy; adjusting (name it, fix trailing axes) straightforward | **recommended** |
| K: `rank=` option | `array<T rank=n>` | 3/3 read "n is the rank", confidence 2–5; one reader preferred it | gives the rank but not the shape, so `.length` is still needed and still int-or-list. A new option word | rejected: needs R anyway for the shape |
| B: bare name binds the shape | `array<T length=dims>` | split: two of three read it as 1-D (`length=n` already means a 1-D count), one as the whole shape. "The meaning seems to hinge on the name alone" | ambiguous with `array<int64 length=3>` | rejected |
| D: two dots | `array<T length=[..]>` | 3/3 read it as a typo | `..` is a range and a full slice | rejected |
| E: `array<T>` means any rank | `(a:array<float64>)` | 3/3 *assumed* this already | `xs.length` could no longer be an int in a parameter | rejected (see the counterargument) |
| F: keep `NDArray` public, or rename it (`tensor<T>`) | `(a:tensor<float64>)` | not tested | a second array type, against "one array type, shape in the type" (tensors.md) | rejected |

Rules for R:

- `...name` binds the extents it covers, as `array<int64<(>=? 0)>>`. Bare `...` binds nothing.
  At most one rest per shape; fixed names may come before or after it (`[...batch m n]`,
  `[c ...spatial]`).
- The rest takes zero or more axes, and the whole array has at least one: `[...dims]` is
  rank ≥ 1, and `[...batch m n]` is rank ≥ 2 with `batch` possibly `[]`. Dewy has no 0-D arrays
  (`randn()` is a scalar).
- A repeated name is an equality, as `[m n]`/`[n p]` already are: `[...dims]` on two parameters
  means the same shape; on the result, the caller gets that shape back.
- It works wherever a shape works: parameters, results, `let`, record fields, tuple elements.
  A field's rest binds nothing outside the field, so fields write `[...]`.
- Under R, `a.length` is the shape list (≡ `dims`), and indexing needs as many indexes as the
  proven rank (`if dims.length =? 2 a[i j]`), as `NDArray` does today.

`array<T>` stays 1-D. A rank-free value narrows to a fixed rank by a guard, a `match` arm, an
annotated `let` under `$runtime_checks`, or the call that returned it (`normalize(img)` is
2-D because `img` was).

## 4. Problem 2: spreading a 1-D `.length`

| Option | `like = (a) => zeros(a.length...)` on 1-D | Annotated rank-generic code | Cost | Verdict |
|---|---|---|---|---|
| **S1: an integer spreads as one argument** | works | works | one rule in `checks_thin.dewy:388`; cold readers read `zeros(n...)` as `zeros(n)` when allowed, never as anything else (they doubted that it's legal) | **take it, provisional** |
| **S2: under R, `.length` is always the list** | n/a (no annotation) | works, and `dims` ≡ `a.length` | falls out of R: the rank is unknown, so it's the only well-typed choice | **take it** |
| S3: a member that is always a list (`.lengths`, `.extents`, `.dims`) | works | works | a second spelling of the shape, against "`.length` is the shape" | rejected |
| S4: 1-D `.length` is always a list | works | works | breaks `xs.length` everywhere | ruled out by the brief |
| S5: `zeros_like(a)` / `similar(a)` | sidesteps it | sidesteps it | more names; spread already exists | not needed |

Why both S1 and S2: David's case has no annotation. Each unannotated lambda is instantiated
per argument type, so the 1-D instance sees an int `xs.length`. S1 fixes exactly that
instance, and S2 makes annotated code consistent. S1 is limited to integers: strings and
arrays are already containers, and other scalars stay an error ("`...` spreads a container
or an integer extent"). Nothing else is spread by accident, because the callee's parameter
types still check the arguments.

## 5. Dogfood

Twelve programs in `dogfood/`. Grades: obvious, discoverable, concise, safe by default,
complete, 1–5, against NumPy, Julia, Rust `ndarray`, TypeScript and Swift (TS and Swift have
no native N-D arrays, so Dewy is at least their equal). Grades assume this round's plan.

| # | Program | Uses | Grades | Notes |
|---|---|---|---|---|
| 01 | `print_tensor`, recursive | `[...dims]`, `dims.length`, `a[i ..]` | 55555 | needs the `a[i ..]` shape fact; discoverable 4 → 5 with the `array<T>` fix-it |
| 02 | `like`, typed and untyped | S1, S2 | 55555 | untyped is 3 on completeness without S1 |
| 03 | `normalize` | result `[...dims]`, `product(dims)` guard | 55555 | the guard is the real obligation (`min` of nothing); NumPy raises at run time instead |
| 04 | `mean`/`variance` | `product(dims)` as the element count | 54555 → 55555 | iterated: a did-you-mean on `.size`/`numel`/`count` → `product(a.length)` |
| 05 | batched matmul | `[...batch m k]`, `reshape(out batch... m n)` | 55555 | needs the prefix rest and the reshape shape fact |
| 06 | per-channel bias | `[...lead c]` with `[c]` | 55555 | trailing-axis broadcast is proven from `c` |
| 07 | save/load any rank | rank-free result, `match` to narrow | 55554 → 55555 | iterated to a `match` arm; binding extents in an arm (`v:array<float32 length=[a b c]> => …a…`) parses today but binds no names, a follow-up |
| 08 | checkpoint record of mixed rank | field `[...]`, `product(p.values.length)` | 45555 | `.length` is `[64]` for the rank-1 parameter; readers who know 1-D `.length` is an int expect `64`. This is inherent and matches NumPy and Julia. It stays a 4, stated |
| 09 | argmax as a multi-index | `dims` passed on as a list | 55555 | |
| 10 | `pad` every axis | rank-generic block write | 55553 | needs index spread, `out[[loop d in dims [p..p+d)]...] = a`. A follow-up (spread in an index, as in a call) |
| 11 | threshold mask, any rank | `f.(a)`, result `[...dims]` of `0\|1` | 55455 | `((x) => …).(a)` can't infer `x` over an N-D array today (`twins/t11`); a separate inference bug |
| 12 | `mse` with a shared shape | repeated `dims` | 55555 | a mismatched call is a compile error naming both shapes |

Under 5 after iteration: 08 (inherent, the counterargument), 10 and 11 (gaps outside this
design, follow-ups below).

## 6. Cold read

Kit as `~/dev/tmp/naming-1107/`: 13 snippets, shuffled, three fresh readers with no context
beyond the brief (`cold/brief.md`, `names-shuffled.txt`, `key.tsv`, `guesses-{a,b,c}.md`).

| Snippet | a | b | c | Reading |
|---|---|---|---|---|
| `count_axes = (a:…length=[...dims]>) => dims.length` (img) | 2 ✓4 | 2 ✓3 | 2 ✓5 | correct |
| `like = (a:…length=[...dims]>) => zeros(dims...)` (xs) | zeros(100) ✓4 | ✓3 | ✓4 | correct; c: "works where the untyped version looks doubtful" |
| `scale … :>array<float64 length=[...dims]>` | ✓4 | ✓4 | ✓5 | correct |
| `add` with `[...dims]` twice (img, xs) | rejected ✓3 | ✓4 | ✓4 | correct: equal shapes required |
| `last_two … [...batch m n]` ([8 3 480 640]) | ✓4 | ✓3 | ✓5 | correct: batch [8 3] |
| `total = (a:…length=[...]>) => sum(a)` | ✓3 | ✓4 | ✓4 | correct |
| `shape_of = (a:…length=[...]>) => a.length` (xs) | 100 | 100 | 100 ("surprising: type depends on rank") | **expected int; S2 says `[100]`** |
| `count_axes … rank=n` | ✓3 | ✓2 | ✓5 | correct; c preferred it |
| `shape_of … length=dims` | 1-D only | whole shape | "very ambiguous" | **misread: rejected** |
| `total … length=[..]` | typo | parse error | typo | **rejected** |
| `total = (a:array<float64>) => sum(a)` (img) | any rank | any rank | any rank, doubted | **misread: the counterargument** |
| `make = (n:int64) => zeros(n...)` | error, else zeros(5) | zeros(5) if allowed | error, else zeros(5) | meaning never misread; legality doubted |
| `like = (a) => zeros(a.length...)` (xs) | error, else zeros(100) | same | same: "breaks or special-cases on 1-D" | confirms the problem; S1's meaning is the one readers give |

Names tested: `[...dims]`, `[...]`, `[...batch m n]` pass. `rank=` reads correctly but isn't
needed. `length=dims` and `[..]` fail.

## 7. Implementation plan (one round)

Owned: `compiler/dewy_reader.dewy` (shape reading near 12587), the shape checks
(`nd_contract_ops.dewy`, `refine_*`, `checker_returns.dewy`, `slice_checks.dewy`),
`checks_thin.dewy` (spread), `type_format.dewy`, `checks_thin.dewy:138` and
`numeric_library_types.dewy` (the `NDArray` name), `lib/prelude/nd.dewy`, new test files, the
`NDArray` test rewrites, and the LANGUAGE.md sections listed in §1.

1. **Read** `...name` / `...` as one element of a `length=[ ]` shape, at most once. Anything
   else, such as two rests, a rest outside `length=`, or `[..]`, is an error with a hint.
2. **Type:** a shape with a rest is the internal rank-free array with these facts: rank ≥ the
   fixed count (and ≥ 1), `name` ≡ the covered slice of `a.length`, fixed names ≡ their axes
   counted from the nearer end, `.length` typed `array<int64<(>=? 0)>>`. A flat 1-D argument
   becomes a rank-1 view sharing its buffer, with no copy.
3. **Calls:** a repeated rest name is a shape-equality obligation on the caller, as fixed names
   are now. A rest result gives the caller the argument's shape, so `normalize(img)` is
   `[480 640]` and a 1-D argument comes back as 1-D (the existing rank-1 → flat conversion).
4. **Prover facts** (demand-driven, O(rank) per use): element count = `product(dims)`, linked
   to nonemptiness for `min`/`max`/`argmax`; `a[i ..]` with `0 <=? i <? dims[0]` and rank ≥ 2
   gives `dims[1..]`; reshape and spread results keep the spread list's facts. Show that the
   flagship panel doesn't change.
5. **Spread:** an integer spreads as one argument (provisional; flag it for David).
6. **`NDArray` internal:** a mention in user code is an error with a fix-it to
   `array<T length=[...]>`. `type_format` prints that spelling. Rewrite the ~42 test files and
   the 4 `NDArray<T>[data shape]` literals (to `reshape(data dims...)`). LANGUAGE.md 3545
   ("An N-D type written without a shape…") becomes the rest rule, and 3610/3849–3858 lose the
   internal name.
7. **Diagnostics:** passing an N-D array to `array<T>` offers `array<T length=[...]>`. `ndim`
   of a flat 1-D array is 1 (bug). "`a.data` is nonempty" is phrased as
   "`a` has at least one element (`product(a.length) >? 0`)". Hover shows a rank-free
   `.length` as `array<int64>`.
8. **Tests** in new files: the 12 dogfood programs (10 and 11 trimmed to what this round
   covers), the twins' failures as positive tests, and negative tests (mismatched `dims`, rank 0,
   two rests, `NDArray` in user code).

Gates: the quick suite per commit; the full suite, bootstrap and fixed point at the end. The
compiler doesn't use rank-free code, so expect identical instruction counts.

**Follow-ups, not this round (reported, not acted on):**

- Spread in an index, `out[ranges...] = a`: rank-generic block writes (dogfood 10). A natural
  extension of call spread.
- `match` arms that bind extents like parameters (dogfood 07).
- Inferring a lambda's parameter type in `f.(a)` over an N-D array (dogfood 11, `twins/t11`).
- `t[1 ..]` on a 2×2×2 array reports `.length` `[1 2 2]`; it looks like the indexed axis isn't
  dropped (`probe/r1`).
- Error messages still naming `NDArray`/`.data` in the proof-burden backlog (D2 there) close
  with step 6.
