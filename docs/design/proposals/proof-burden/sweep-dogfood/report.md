# Dogfood prover-gap sweep (read-only pass)

Method. I could not run commands, so everything here comes from reading the code. All repros are unverified; the coordinator runs them and records the error text.
- Step 1 classifies the compiler's `--obligations` list for the 31 dogfood files that use `$runtime_checks` (01–31, 68, 78, 79 and the fixture behind 80). I counted 185 sites; the coordinator's total was 186, so I probably miscounted one.
- Step 2 covers 12 sampled programs from 32–151 that use `.get(`, `??` or `$clamp` heavily. There, failure handling that is legitimate (input parsing, `get ?? default` on keys that really may be missing, peek past the end) is not counted. A site is counted only when it dodges a proof a human would not need, or when it is an ambiguous invariant.

Buckets:
- **G**: prover gap.
- **A**: annotation didn't flow.
- **S**: surface or spelling gap.
- **I**: genuinely unknown, or a real hazard.
- **D**: diagnostic problem.

## Counts

| | G | A | S | I | D (primary) |
|---|---|---|---|---|---|
| Step 1 obligations (185) | 58 | 0 | 28 | 99 | 0 |
| Step 2 workaround sites (55) | 28 | 0 | 10 | 17 | 0 |

**Step 1, I (99):**
- 22 are int64 overflow on unconstrained values, which is a real hazard.
- 31 are data or input: VM program, Lisp source, event log, file bytes, argv.
- 46 are function preconditions or cross-function invariants that can't be proved locally.

**Step 1, S (28):**
- 14 need a matrix or fixed-length type.
- 9 need a length-preserving function type.
- 5 need parsing straight to int64.

**D (secondary only):**
- 26:31/34/41 report "fact budget exhausted" on a trivial loop counter.
- 01:42:28 and 25:22:5 report "unsupported symbolic op".
- 03:76:29 reports "predecessor lacks evidence".

All four name prover internals rather than anything the user can act on.

**A:** none seen. Annotations at the natural place that I did see work (142 `let pos:int64<(>=? 0)> = 0`, 147 element refinements, 78 `array<int length=[r c]>`). The obligation list can't show A, because A failures are compile errors, not obligations.

## Step 1 table (G and S in full; I grouped)

| prog | line | obligation | bkt | missing reasoning |
|---|---|---|---|---|
| 02 | 57:18, 67:25, 68:29 | rows[0], row[3], row[4] | G (weak) | csv_rows(DATA) on a constant literal isn't evaluated, so header.length=5 is unknown |
| 03 | 18:48, 20:37, 43:17, 75:37 | text[pos] lower | G | field `pos:int=0` is only ever `+=` by non-negative amounts, so pos≥0; no field invariant is inferred |
| 03 | 65:19, 65:26, 76:22, 76:29 | pos→int64 conversion | G | same field invariant; also min(x, len) ≤ len |
| 03 | 65:12, 76:15 | slice lower/ordered/upper | I (with G parts) | lower bound is the field invariant; 76 ordered needs "loop only increments p.pos, so p.pos≥start"; the upper bound (pos≤len) is genuinely interprocedural |
| 05 | 91:5, 100:15 | accounts["carol"] key | G | key inserted by the callee bank.open(owner); no effect summary |
| 06 | 12, 13, 14, 32 | width≠0, cells index, rows[0] | I | ragged or empty rows are really possible; 14 also needs yy*w+xx < h*w (nonlinear) |
| 07 | 60, 66×2, 74×2 | nested-array matrix indexing | S | `array<float64 length=[n m]>` would remove these |
| 07 | 24:13 | s[n//2-1] | I | an empty array really fails; with a nonempty guard this becomes the parity gap |
| 09 | 41:47 | word[key.length+1..] ordered | G | startswith("{key}=") implies length ≥ key.length+1. A literal prefix works: 142:54 `startswith("x")` then `count[1..]` passes |
| 09 | 72:71 | [..end-2] ordered | G | endswith("ms") implies length ≥ 2, carried through the last split word |
| 09 | 68:20 | list[end] | G | every dict value is created as [] and pushed to straight away, so values are nonempty |
| 13 | 9:5 | books[isbn] key | G | bool predicate: available(c, isbn) is true only if isbn is in c.books |
| 13 | 33:32 | books["111"] key | G | key inserted in the callee add_book |
| 16 | 24:15 | table[x&0xFF] upper | G | array built by 256 pushes in a counted loop; the length isn't carried through the return (the param also needs a length annotation) |
| 16 | 48:26 | v<<8 fits uint32 | G | loop-carried bit width: after i bytes, v < 2^(8i) |
| 16 | 79:34, 80:37 | at→int64 | G | accumulator += 9+n with n≤255 over ≤65535 iterations has a bounded range |
| 17 | 49:5 | stack.pop() nonempty | G | push, then a recursive call that never shrinks @stack below its entry length (inductive effect summary) |
| 18 | 13:13 | rest-value | G | value comes from a constant dict (1..1000) and the guard rest≥value holds |
| 18 | 32:17, 33:12 | total→int64 | G | ±v (≤1000) per character over the text length (accumulator bound) |
| 19 | 13×3, 40, 53 | b.cells[i] upper | S | field `cells:array<string>` has a 9-element default but no length; needs a `length=9` field annotation (probe_board_len) |
| 19 | 20:13 | `let [a c d] = line` | G | every inner array of the constant LINES literal has length 3 |
| 19 | 21×3 | cells[a] | G | elements of the constant LINES are in 0..8 (also needs cells length 9) |
| 23 | 33:25 | t[i+1..close) ordered | G | find(needle, start) returns ≥start, and t[i] isn't the needle |
| 24 | 22:21 | line[eq+1..] ordered | G | find() result < length (strict) |
| 24 | 26×2, 50 | int(value)→int64 | S | parse straight to int64 |
| 25 | 34:26 | divisor top≠0 | G | dict values come from (get??0)+1, so all are ≥1 and their max is ≥1 |
| 25 | 65:42 | next_id→int64 | G | a +1 counter bounded by the iteration count |
| 26 | 31:43, 34:60, 41:51 | i/start→int64 | G (+D) | `i += 1` once per element of `loop ch in src`, so i < src.length; the message says "fact budget exhausted" |
| 26 | 50:19, 56:20 | tokens[at] lower | G | field at:int64=0 is only incremented |
| 28 | 38, 55, 119 | g.cells[r][c] | S | Grid record with redundant rows/cols fields; a 2D type or computed properties would fix it |
| 28 | 68:29, 71:27, 100:40, 103:28 | dist[p], best[p] key | G | lockstep: every element pushed to the queue/heap was inserted into the dict in the same block |
| 28 | 71:27, 100:48 | +1 fits / expanded→int64 | G | counter bounded by the iteration count |
| 28 | 103:44 | g.cells[n.r][n.c] | G (+S) | elements returned by neighbors() are in bounds; no postcondition is inferred for returned arrays |
| 29 | 64:16 | body[colon+1..] | G | find() result < length |
| 29 | 68:20 | words[0] | G | split() of a non-empty trimmed string has ≥1 element |
| 29 | 84:21, 91:32 | words[1] | G | the bool variable `has_arg` carries the fact; `has_arg and len≠2` returned earlier, so has_arg implies len=2 |
| 29 | 89:25 | int→int64 | S | parse to int64 |
| 30 | 10:58, 14, 15, 16, 17:5, 40:40, 46×2, 53:13 | elementwise lengths, y[1], unpack | S | function type Deriv can't say "result has the same length as y" |
| 30 | 63:69, 63:95, 64:12 | y[0], y[1] | G | rk4_step returns `y .+ ...`, so its result has the same length as y; no return-length summary and no loop-carried length |
| 30 | 40:47, 40:67 | divisor mass | G | an immutable let constant (0.5kg) captured by a closure loses its value facts |
| 31 | 35:22, 36:13 | coin→int64, left-coin | G | elements of the constant COINS literal are in 5..100 |
| 31 | 112:45 | int→int64 | S | parse to int64 |
| 78 | 32:65 | grid[seat.row col] | G | the Seat returned by find_run has row<r and col<c; no postcondition is inferred for returned records |
| I, grouped | | | I | 01×2, 02:86×2 (negative --top), 06×4, 07:24 and 07:49, 08×2 (parser vs token invariant), 09:86, 10×2 overflow, 12×6 (room-exit data invariant), 14 (capacity 0 is a real bug), 16×9 (file bytes, helper preconditions, records.length≤65535, name≤255), 17:46, 19×4 (depth overflow, best_move -1), 20×2, 22×11 (event-log keys, balance overflow), 24:103, 25×7, 26×9 (Lisp arity, frame indices), 27, 28×3, 29×16 (VM stack, labels, overflow), 30:85, 31×5 overflow, 68:74 (needs a shared-length param annotation, see probe_shared_len), 79×3 (needs samples length ≥3), 80 (deliberate) |

## Step 2 table (workaround sites that dodge a proof)

Sampled programs: 88, 37, 53, 40, 147, 123, 106, 59, 90, 142, 107 and 141. Program 90 had no dodges; all of its uses are legitimate.

| prog | line | workaround | bkt | missing reasoning |
|---|---|---|---|---|
| 88 | 121, 122, 124 (×4) | `a.get(1) ?? ""` in a sorted_with lambda | G | every element of rows has length = header.length ≥ 4; the same fact works in `loop r in rows` (126: r[1]) but doesn't reach callback parameters |
| 88 | 59–61 (×3) | `fmt("<{width}")(text) ?? text` | S | needs a pad(text, width, align) or fmt with a width argument |
| 37 | 87, 106 | `units_by.get(p) ?? []`, `price_n.get(p) ?? 1` | G | lockstep: a set and a dict (or two dicts) filled in the same iteration; this is top-level script code |
| 37 | 63 / 57 | `ranked[$clamp 0..3)` / `get ?? 0.0` accumulate | S | take(n) / a defaulting accumulate |
| 53 | 63, 65 | `TSP_PER.get(s.unit) ?? 0` plus guards size>0, step≠0 | G | s.unit comes from constant STEPS, which are keys of constant TSP_PER; its values (1, 3, 48) and steps (1/4, 1/2) are nonzero |
| 40 | 20 | `template[$clamp open+2..close)` | G | close = find("}}", open), and template[open..open+2) = "{{", so close ≥ open+2 |
| 40 | 93 | `line[$clamp eq+1..]` | G | find() result < length |
| 40 | 84 | `line[$clamp 1..line.length-1)` | I | genuine: the line "[" passes both startswith("[") and endswith("]"), and the slice would be inverted |
| 147 | 30, 127, 131 | `>= f.size.length` guard, `ids.get(n) ?? continue`, `names.get(root) ?? "?"` | G | lockstep parallel collections: parent/size pushed together in add_node, and ids/names filled together |
| 147 | 62, 71, 77, 85, 87 | trie index guards | I | trie invariant next.length = 27·nodes (nonlinear), not local |
| 123 | 47, 48, 62, 68, 118 | `0 <= target < g.needs.length`, `users.get(t) ?? []`, `names.get(t) ?? ""` | G | intern() returns names.length before pushing names/needs/users together (lockstep plus callee return) |
| 123 | 63, 85, 89, 98, 101, 100 | graph-id guards | I | ids stored in needs/users are valid; an element refinement like 147's `array<int64<(<? n)>>` might express it |
| 123 | 125 | `cycle.get(0) ?? "?"` | G | the returned path[first..] from a found index is nonempty (return length) |
| 106 | 61 | `COLUMNS[$clamp c..c+1)` | G | c is between two find() results on COLUMNS, returned through a tuple |
| 106 | 80 | `int(token) ?? 0` after token.is_digit | G | is_digit implies the parse succeeds |
| 142 | 33 | `int(word[cut..]) ?? 0` | G | the loop proved every char in word[cut..] is a digit, so the parse succeeds |
| 142 | 86, 87, 127 | `CONSUME.get(s.name) ?? 0` etc. | S | Stitch.name was checked in parse_stitch, but the record field is a plain string; a literal-union name type would fix it |
| 59 | 28, 48 | `if i + j <? out.length` | G | i from `loop i in 0.. and x in a` is < a.length; then linear: i+j < a.len+b.len-1 |
| 59 | 44 | `if shift >=? q.length break` | G | rest.length only decreases (trim returns ≤ its input length), so shift ≤ the initial shift < q.length |
| 59 | 17 | `a.get(i) ?? 0` | S | zero-padding zip (legitimate idiom) |
| 107 | 60 | `if at >=? row.length break` | G | find_run returns start with start+n-1 < row.length (callee return) |
| 107 | 115 | `who[$clamp ..1)` in the else of `if who.is_empty` | G | not is_empty implies length ≥ 1, inside an if-expression in a comprehension |
| 107 | 98 | triple bounds guard | S | seats is array<array<array<string>>>; needs a fixed-shape 3D array type |
| 107 | 71 | `LETTERS[$clamp seat.at..)` | I | Seat.at < 4 is not part of the Seat type |
| 141 | 19–20 | `if value >? 0xFFFFFFFF return none` | G | 4 iterations of value*256+n with n≤255 give value < 2^32 (bit-width loop) |
| 141 | 145 | `v.id not in? by_id` | I | data flows through channels |

The coordinator also observed that top-level script code proves less than the same code inside main: lockstep pushes, sorted key membership and loop-carried shapes all fail at top level and pass in main. Program 37 is top-level throughout.

## Distinct G gaps, ranked by sites (step 1 + step 2)

1. **Lockstep and parallel-collection invariants: 14 sites** (28×4; 37×2; 147×3; 123×5).
   - Two collections are always grown together (queue and dict; names, needs and users; parent and size; set and dict), so membership or length in one implies it in the other.
   - Unambiguous: they are inserted in the same block. For record fields (Forest, Graph) a public constructor could break it, but in every program the values are built locally.
   - Repros: `worklist_membership.dewy`, `lockstep_parallel.dewy`, `lockstep_record.dewy`.
2. **Facts through calls (no callee summaries): 13 sites.**
   - Dict key inserted in the callee: 05×2, 13 (`callee_dict_insert`).
   - Bool predicate postcondition: 13 (`predicate_postcondition`).
   - Bounds on returned records or array elements: 78, 28:103, 107:60, 106:61 (`return_bounds`, `find_run_return`).
   - Returned length equals argument length: 30×3, 123:125 (`return_length`).
   - Mutable-argument effect: 17 (`callee_effect`).
   - Unambiguous: reading the callee body settles it. The callee is in the same file and not generic.
3. **Field monotonic / non-negative invariant: 10 sites** (03×8, 26×2; also part of 03:65/76 and 08×2).
   - The field starts at 0 and is only incremented.
   - Ambiguity: the field is public (`Parser[t at=-1]`). Whether an annotation at the natural place resolves it is probed by `probe_field_refined.dewy` (`at:int64<(>=? 0)> = 0`, the spelling 142 uses for a local). If it does, this item becomes "annotation exists; inference could still see it".
   - Repro: `field_monotone.dewy`.
4. **Loop-carried integer bound into int64: 10 sites** (counters: 26×3, 25, 28×2; bounded-step accumulators: 16×2, 18×2).
   - `let i = 0` is an `int`; storing it in an int64 field needs iteration count × step.
   - Unambiguous: a +1 counter per element of a collection is < length. The accumulator in 16 has an explicit numeric bound (≤ 65535·264).
   - Repros: `counter_to_int64.dewy`, `accumulator_bound.dewy`.
5. **Element domain or shape of constant literal collections: 9 sites** (18, 19×4, 31×2, 53×2).
   - Elements of COINS, NUMERALS, LINES and STEPS, and keys and values of constant dicts.
   - Probe: does annotating the element type resolve it? (`probe_coins_annot.dewy`)
   - Repros: `const_literal_domain.dewy`, `nested_literal_shape.dewy`, `const_dict_keys.dewy`.
6. **Bounds on find() results: 5 sites** (24, 29, 23, 40×2).
   - find() result < length, find(x, start) ≥ start, and no overlap with a known prefix.
   - Repros: `find_strict.dewy`, `find_start.dewy`.
7. **String predicates: 4 sites.**
   - startswith or endswith with an interpolated or derived prefix implies a length: 09×2.
   - is_digit (or a loop that proved digits) implies int() succeeds: 106, 142.
   - Repros: `string_predicate_length.dewy`, `digits_parse.dewy`.
8. **Element facts not reaching callback parameters: 4 sites** (88).
   - Repro: `callback_element_facts.dewy`.
9. **Constant folding of a pure library call on a literal: 3 sites** (02). This is weak: requiring a check is defensible.
   - Repro: `const_fold_csv.dewy`.
10. **Zipped index counter plus linear bound: 2 sites** (59). `loop i in 0.. and x in a` should give i < a.length.
    - Repro: `zip_index_bound.dewy`.
11. **Loop bit-width bound: 2 sites** (16:48, 141:19).
    - Repros: `bitwidth_loop.dewy`, `bitwidth_pack.dewy`.
12. **Bool variable carrying a condition: 2 sites** (29). Repro: `bool_var_condition.dewy`.
13. **Captured immutable constant in a closure: 2 sites** (30). Repros: `closure_constant.dewy`, `closure_constant_units.dewy`.
14. **Collection value invariant: 2 sites** (09: values nonempty; 25: values ≥1). Repros: `dict_values_nonempty.dewy`, `dict_value_domain.dewy`.
15. **Single sites:**
    - split() of a non-empty trimmed string is nonempty: 29. Repro `split_nonempty.dewy`.
    - Length from pushes in a counted loop, carried through the return: 16. Repro `push_loop_length.dewy`.
    - Parity (n even and n>0 implies n≥2): workaround at 68:34. Repro `parity.dewy`.
    - not is_empty implies length ≥1 inside an if-expression: 107. Repro `isempty_ifexpr.dewy` (suspected; may pass).
    - Loop-carried monotone decrease through trim(): 59:44. No separate repro; it is covered by `return_length`.

## Ambiguities and annotation probes

All probe_* files should PASS if the annotation resolves the ambiguity.

| ambiguity | sites | annotation at the natural place | probe |
|---|---|---|---|
| Public field could be set negative | 03, 26, 08 | `at:int64<(>=? 0)> = 0` | probe_field_refined.dewy |
| Record field length vs its default | 19×5 | `cells:array<string length=9>` | probe_board_len.dewy |
| Two params with unrelated lengths | 07:49, 68:74 | `xs:array<float64 length=n> ys:array<float64 length=n>` | probe_shared_len.dewy |
| Element type of a constant literal | 31, 18 | `COINS:array<int64> = [...]` | probe_coins_annot.dewy |
| Function-typed param's result length | 30×9 | none exists (S: a length-preserving function type) | — |
| Graph ids stored in nested arrays | 123×6 | element refinement as in 147 (`array<int<(<? names.length)>>`) | not written |
