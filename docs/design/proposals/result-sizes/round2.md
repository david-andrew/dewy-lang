# Values in the generic block · round 2

**Use `<T n:int>`.** `T` names a type. `n` names an integer value, which can be known only at runtime. Where the name occurs determines who supplies it. An argument axis supplies an input dimension. A dimension used only in the result comes from each successful return. If it occurs in both, the result must match the input. Keep the existing implicit input pattern.

```dewy
PositiveInt:type = int<(>=? 1)>
get_grid = <side:PositiveInt>():>array<0|1 length=[side side]> | error => {
    lines = p'grid.txt'.read_text.trim.split or_throw
    side = lines.length
    if side =? 0 return error"empty grid"
    let g:array<0|1 length=[side side]> = zeros(side side)
    # Validate and copy each row, as in the complete program.
    return g
}

g = get_grid() or_throw
n = g.length[0]
printl(g[0 0])
```

The only new declaration form is `name:Type` for a value inside the existing generic block. `<side:int<(>=? 1)>>` is its inline form. The inner `>` closes the refined integer type and the outer `>` closes the block. Prefer the named alias in a published signature when it makes the guarantee easier to recognize. The caller needs no new unpacking operation. [Complete file reader](r2/programs/01_grid.dewy) · [David’s decision, b3e4447d6](https://github.com/david-andrew/dewy-lang/blob/b3e4447d6/docs/design/decisions.md#L940)

## What the colon says

| Declaration | Reading |
|---|---|
| `<T>(x:T):>T` | One type parameter. The argument supplies its type and the result preserves it. |
| `<n:int>(a:array<int length=[n]>)` | One integer value. The actual array supplies it through its length, including when that length comes from a file. |
| `<T n:int>(a:array<T length=[n n]>):>T` | Two declarations separated by whitespace. The first axis supplies `n`, the second must equal it, and the elements supply `T`. |
| `<side:PositiveInt>():>array<int length=[side side]>` | The producer supplies the positive integer. The header promises a square on each success. Calling it twice may produce two different sizes. |

Capitalization is conventional. `<N:int>` still declares a value. Keep the existing `<E:Effect>` effect-row kind. In the archived design `<T of Bound>` constrains a **type**; `<n:Bound>` constrains a **value**. There is no need for a second way to declare an ordinary `T`.

One existing use of bare `<N>` matters. `Buffer<int64 3>` can bind `N` to the singleton type `3`; its integer is available as a compile-time constant. Fixed-layout buffers and queues use this today. A typed `<n:int>` admits a runtime integer. Being mentioned in a generic block does not make that integer available for a fixed-layout field or give each file size its own compiled function. A fixed-layout use still requires static evidence. For dynamic axes use the existing shaped `length=[n]` form.

David's earlier parameterization sketch already puts `t:type=untyped length:int=undefined` side by side. His notes give `T of SomeType` for a subtype constraint. The archived reference says “Type arguments are inferred from the arguments (and a contextual result type)” and shows a separate `<E:Effect>` kind. The current guide says an integer type argument is “a value carried in the type.” These precedents explain both the colon and the distinction between an instance constant and the runtime size in this decision. [Discussion notes](../../../../resources/discussion_points.md#L3704) · [Subtype spelling](../../../../resources/discussion_points.md#L4552) · [Current integer arguments](../../../../docs/LANGUAGE.md#L2611) · Archived reference at `archive/master-pre-restart:site/reference/src/types-and-conversions.md`, “Generic Functions”, and `functions-and-calls.md`, “Effect rows”.

## What supplies the value

**An occurrence that gives the value can bind it. Other occurrences impose requirements.** The value of `row.length` determines `n` in `length=[n]`. An inequality `i <? n` has many possible solutions, so it cannot determine `n` by itself.

- **Argument only.** In `read_at = <n:int>(row:array<int length=[n]> i:int64<i => 0 <=? i and i <? n>):>int => row[i]`, the caller proves the index against that row. At entry the body can read `n` and use the proved bound. If the sole input occurrence is an inequality, supply the value explicitly or add an input that determines it. An output computed later cannot discharge a precondition before the call.
- **Argument and result.** In `copy_square = <T n:int>(g:array<T length=[n n]>):>array<T length=[n n]> => g`, the result owes the original side. Returning a different square is an error. Capture the evaluated input's extent at entry. Rebinding an argument or writing through an `@` place cannot retroactively change that size.
- **Result only.** A direct returned axis determines the value on that success path. A 2×2 return and a 4×4 return both satisfy the unqualified square contract. A 2×3 return fails it. A 0×0 return fails a positive-square contract. A body can return a known square directly without writing `side = …`.
- **Two names with different suppliers.** In `<frames:int channels:int>(samples:array<int length=[frames]> names:string):>array<int length=[frames channels]>`, the input supplies `frames`. The body finds `channels`, perhaps from `names.length`. Provenance is per name, even inside one block.
- **Ordinary types.** Apply David's same source-of-information rule to `T`: an input typed `T` determines it, a body with a determinate result can establish a result-only `T`, and existing contextual inference can resolve otherwise ambiguous literals. Preserve ordinary type checking and joins. This size feature does not require returning values of arbitrary hidden machine representations.

For input patterns, keep `(grid:array<T length=[n n]>)` as the implicit form for a fresh `n`. The current parameter rules already give the body `n`. An existing visible `n` is checked for equality. Writing `<n:int>` explicitly declares the name in the function's signature scope, so an unrelated outer integer of the same spelling does not capture it. Use the declaration when it carries a refinement or introduces an output-only name. A result can reuse an input-bound dimension without declaring it again. An unknown word used solely in a written result remains a name error.

## Checking a return and reading it back

Normalize the positive-square interface to rank = 2, axis 0 = axis 1, and axis 0 ≥ 1 on the **actual success value**. The array's element type remains a separate ordinary check. Its descriptor already contains the witness, even for empty arrays. A flat `array<T length=[n]>` exposes the integer as `g.length`; for the square it is `g.length[0]`.

David's `side = lines.length` provides a candidate from the body. Where the body explicitly supplies the header name, check that the returned axis matches that reaching value. Thus setting `side = 3` and returning a 4×4 grid fails, while computing with a differently named local and returning a 4×4 grid supplies side 4. An early `return error"empty grid"` owes no witness. In particular, `side = lines.length` may yield zero **before** the guard. The annotation on an output supplies a proof obligation on successful return. Granting the body positivity at entry or immediately after that assignment would make an empty-file access unsound. Before the body has supplied an output value, reading it to allocate `zeros(side side)` is circular. Diagnose the read and suggest computing the extents first.

Apply the check to each explicit return, tail value, and forwarded success, including `or_throw` wrappers. Evaluate the result once. The witness is local to that returned value; a caller may copy it, compare it with another, or pass the array to a shaped parameter. An element store keeps the shape. Replacing the whole value invalidates facts about its old relationship to a saved size. A handle typed as returning any square cannot give its caller a positive lower bound unless the handle's contract contains it.

For this round require a recoverable occurrence, such as a whole axis. A supported expression in a *second* axis or in a scalar refinement can refer to that witness. Do not infer numbers by guessing solutions of inequalities or inverting an arbitrary expression. If a caller needs a separately computed value that the result does not carry, return it alongside the grid. **Both `return (grid side)` and `return grid, side` are decided, including mixed types.** The current return diagnostic is a compiler bug. A bracketed heterogeneous array is also available when one container is desired.

## D61

If D61 is adopted, `(a:array<T length=[...dims]>)` implicitly binds the list of extents. A result using `[...dims]` returns the same shape. The explicit form uses the very same declaration rule, e.g. `<T dims:array<int64>>`. A nullary reader with `<dims:array<int64>>():>array<int length=[...dims]>` supplies that list from its successful array. The rest occurrence says it is a list. Shape validity establishes that each extent is nonnegative.

With `[...batch m n]`, the prefix can be empty. Rank must be at least two. A repeated input-bound prefix means equality of the whole prefix in order; equal products are insufficient. A rank-generic result exposes the list as `g.length`, including rank one. Bare `...` names nothing. A scalar binding used as a rest, or a list used as a scalar axis, is a kind error. This composition does not depend on a second decision about the spelling inside the generic block. [D61 proposal](../../../../docs/design/proposals/rank-generic/round1.md)

## What `get_grid<5>()` should mean

**Recommend accepting it as an exact-result requirement.** For a body-produced `side`, it asks for the same evidence as the following receiving annotation. Read the file once; propagate its errors in the usual way.

```dewy
let g:array<0|1 length=[5 5]> = get_grid() or_throw
```

A declared singleton or other available proof discharges the requirement. A public promise of *some positive side* alone cannot do so. In the default mode diagnose the unproved call-site equality. Where existing `$runtime_checks` permits narrowing, check the successful result's extent. If a different size should be a recoverable file-format error, call `get_grid()`, inspect its side and return that error explicitly. The `<5>` adds neither a new error member nor a silent runtime check. It cannot feed 5 into the body before the file is read, alter the file reader's branches, or prove the outcome used to check itself. In contrast, an explicit 5 for an input-bound `n` must match the evaluated argument **before** invocation.

The competing answer is to reject explicit arguments for output-only values and use the receiving annotation above. That makes all explicit generic arguments inputs. The recommended reading keeps one existing call spelling and the same narrowing rules as an ordinary assignment. No general syntax for effectful expressions in angle brackets is needed to answer the literal case. For a mixed block such as `<T n:int>`, an explicit type prefix can leave the trailing body-supplied `n` to its result. Today's ordinary generic calls check explicit arity, so recognize omitted producer-supplied entries deliberately and preserve existing type-only arity rules.

## Eight programs and the cold read

The eight [proposed programs](r2/programs/) each have a runnable [counterpart](r2/baselines/). On `17f9370e0` all eight counterparts ran. The difference to the decision commit concerned only the ledger and open queue. Seven proposed programs encounter the pending generic syntax; the mixed group case encounters the explicit-return bug. Separate probes reproduced the comma-return parser bug, the existing generic arity check, and the missing positive bound after a checked file read. These are design scores; the run column describes the counterparts.

| Program | Current result | Dewy | Python | Go | Rust | TypeScript | Swift |
|---|---|---|---|---|---|---|---|
| [Positive file grid](r2/programs/01_grid.dewy) | Consumer prints `3`. An extra caller probe of `g[0 0]` fails on the lower bound. | 54555 | 55444 | 54354 | 54355 | 54344 | 54354 |
| [Copy an input-sized square](r2/programs/02_copy.dewy) | Ordinary `<T>` plus the implicit axis prints `[2 2]`. | 55555 | 55444 | 54454 | 54455 | 54444 | 54454 |
| [Index relative to a row](r2/programs/03_index.dewy) | Implicit `n` also proves the later index refinement. Prints `7`. | 55555 | 55544 | 55454 | 55455 | 55444 | 55454 |
| [Two successful return sizes](r2/programs/04_branches.dewy) | Prints `[2 2] [4 4]`. | 54555 | 55544 | 54454 | 54455 | 54444 | 54454 |
| [Input frame count, discovered channels](r2/programs/05_channels.dewy) | Prints `[3 2]`. | 54555 | 55444 | 54354 | 54355 | 54344 | 54354 |
| [Consume a five-wide tile](r2/programs/06_five.dewy) | Receiving annotation on a statically known square succeeds. A separate wrong-size consumer fails to compile. | 54555 | 55444 | 54454 | 54455 | 54444 | 54454 |
| [Return grid and side through failure handling](r2/programs/07_group.dewy) | One bracketed pair unpacks and prints `[3 3] 3`. Both decided group exits still fail. | 55555 | 55555 | 55555 | 55555 | 55454 | 55555 |
| [Decode and forward a rank-generic frame](r2/programs/08_dims.dewy) | Fixed-rank counterpart prints `[2 3]`. D61's arbitrary-rank form is a paper example. | 54555 | 55444 | 54354 | 54355 | 54344 | 54354 |

O/D/C/S/F are obvious, discoverable, concise, safe by default and complete, each scored 1–5. Against the same five baselines as round 1: Python can read an ndarray's shape directly; Go slices and Swift arrays expose runtime lengths; Rust can preserve checked square-ness with a validating value type; TypeScript tuple arity handles fixed dimensions. A runtime square with a public positive bound generally needs a checked wrapper or shape library in those comparisons. Dewy's advantage here is that one direct array result can carry the relationship into indexing. [Round 1's per-language comparisons](round1.md#dogfood-and-cold-read)

Only the new typed generic-block entries were cold-read. Three fresh readers saw five independently shuffled signatures. All distinguished the element type and integer side in the mixed example and understood the named positive-square guarantee. One explicitly assigned the zero-argument reader's side to the caller, one tentatively attributed it to the input being read, and the third described a size fixed for the call without clearly identifying its supplier. All three treated the list in the result-only `decode` as caller-supplied. Naming the scalar refinement helped legibility; it did not teach direction. That is the strongest objection. Keep David's spelling and teach it with `copy_square(g)` and `get_grid()` side by side, then show the latter reading its side from a file. The examples use the named alias for the public reader and retain a discoverability score of 4 where the source of a dimension needs explaining. [Reader inputs and guesses](r2/readers/)

## Implementation boundary and question for David

Read `name:Type` in the generic-binder reader while preserving `:Effect`, scoped type resolution, and the legacy singleton path. Record binder kind and source projection by declaration identity. Reuse the input shape prologue and the existing result-relative axis and refinement terms. Check the captured arguments first, the actual success value at return, and any caller-requested narrowing last. Keep dynamically recovered extents out of specialization keys. A fixed-rank header adds an indexed scan of its binder occurrences and ordinary proof queries only where obligations exist. For D61, project a rest slice on demand. Separately fix grouped early returns and comma sugar with heterogeneous payloads and error propagation. Cover both spellings and unpacking through `or_throw`. The relevant guide sections are **Functions and values**, the generic-declaration passages in **Records and collections**, and **Numeric arrays and matrices**. [Generic reader](../../../../compiler/dewy_reader.dewy#L13604) · [Constant type arguments](../../../../compiler/type_value_arguments.dewy) · [Shape contracts](../../../../compiler/nd_contract_ops.dewy) · [Explicit returns](../../../../compiler/checker_returns.dewy#L107)

**Question for David:** When a reader finds its own size, should `get_grid<5>()` require that its successful result has side 5? **Recommend yes**, using the same proof or opted-in check as a receiving `length=[5 5]` annotation. This settles explicit application without changing what gets read. Reversible before published APIs use it. The spelling recommendation for the requested review is `<n:int>`, `<T n:int>`, and `<side:PositiveInt>` with the ordinary inline refinement also available.
