| Topic | Recommendation | Needs new surface? | Candidate names (provisional) |
|---|---|---|---|
| A type from a value | Keep `order = 'roygbv'`. Derive `Waypoint:type = literal_union(order)`. | One library function returning `type`, using ordinary call syntax. | `literal_union`, `union_of` |
| Refined text | Read `string<Waypoint>` once. Iteration and indexing then yield `Waypoint`. | One positional type argument on `string`. Reuse `T(text)`, `is?` and `ValidationError`. | Positional `string<T>` preferred. Named alternatives `chars=` and `alphabet=`. |
| Cycle length and load errors | Use `const NUM_COLORS = order.length` and top-level `or_throw`. | Both already decided. | None |

## 1. Derive the alphabet from the cycle

The first letter is the robot's starting position. Reordering the cycle changes the answer. On the current compiler, `set(order)` iterates as `roygbv`, `members(Waypoint)` enumerates `b g o r v y`, and `members(x)` for a binding whose only write is `'roygbv'` yields one whole string. Type-based `members` enumerates canonical alternatives. Value-based `members` enumerates the inferred domain of a binding, including later writes, and settles too late to form types during checking. Keep the ordered value as the source. [Language guide, inferred domains](../../../LANGUAGE.md) · [Literal unions and type reflection](../../../LANGUAGE.md)

**A. One comptime function (recommended).** These are three independent examples. A string supplies extended grapheme clusters, an array supplies whole elements, and a dictionary exposes its keys explicitly. A normal dictionary loop yields entries, so using `.keys` matters.

```dewy
order = 'roygbv'
Waypoint:type = literal_union(order)

const modes = ['slow' 'fast' 'slow']
Mode:type = literal_union(modes)          # 'fast' | 'slow', including the whole word

const rank = ['gold'->1 'silver'->2]
Medal:type = literal_union(rank.keys)     # 'gold' | 'silver'
```

The result is the same structural type as spelling each singleton and joining with `|`. Duplicates collapse in the type and remain in the source. One distinct element gives its singleton. An empty source gives `never`, the empty union. A cycle still needs a positive length to take a remainder. Use the existing representable literal types and their limits, including the restrictions on sparse integer unions. Reject an unsupported element at its source. For supported finite literal unions, `literal_union(members(U))` recovers `U`.

Require an exact compile-time value. A literal, a foldable expression or a binding initialized by one and provably never changed qualifies. David's unmodified `order` qualifies without `const`. An input-dependent initializer, a later write or a writable escape with unknown effects cannot define this type. An explicit `const` can make intent clear, but freezing a file read does not make its contents known at compile time.

Types are ordinary compile-time values in the design. Batch 7 already lets a loop bind a type through `members(Png | Jpeg)`, and `T.name` yields compile-time text. This needs three general capabilities. Evaluate a type-returning call in a type declaration, lift each supported literal value to its singleton type, and fold type union from `never`. Expose that singleton construction to library code. A userspace implementation can then iterate any supported finite collection. Build the domain only when requested, deduplicate while visiting the source once, and reuse its canonical union for iteration, indexing and coverage. Today's `():>type` function probe and computed alias were rejected, so this takes evaluator and checker work as well as a library definition. The archived reference calls types compile-time values in `archive/master-pre-restart`, `site/reference/src/types-and-conversions.md`, “Type Values and Aliases”; its `compile-time.md` describes ordinary evaluation. [Comptime design](../../../design/argparse_and_reflection.md) · [Batch 7](../../../design/decisions.md) · [David's notes on literal types](../../../../resources/discussion_points.md)

**B. Convert a set.** `Waypoint:type = set(order) as type` makes David's mathematical reading explicit. It works equally well as a design for `set(modes) as type` or `rank.keys as type`. It gives conversion to `type` a new meaning for sets, and makes callers construct a set even when iteration already supplies all the values. `order.chars as type` extends that ambiguity to arrays: the reader must guess between the array's type and the union of its contents. `type(set(order))` likewise reads as asking for `set<string>`. All three forms failed as computed type declarations today. Pick one public operation after cold reading; the candidates in the table are competing names.

**C. Start from the type.** `let counts:totaldict<Waypoint int> = [loop w in members(Waypoint) w->0]` is excellent when the domain alone matters. `order = members(Waypoint)` loses the original permutation. Starting from the type would require separate ordering information to solve this puzzle.

For A or B, a compile-time collection carries two distinct facts on demand. Any successful iteration or in-bounds index produces a member of its exact element domain. A *complete* iteration visits every member of that domain. The first types `order[pos]`; the second proves `[loop w in order w->0]` total under the separately decided comprehension rule. A filter, early exit or changed key expression needs its own coverage proof. Reading `counts[c]` then needs only `c:Waypoint`. The current compiler rejects even the unfiltered `members(Waypoint)` comprehension as potentially missing keys, and rejects assigning the binder from `loop c in 'roygbv'` to `Waypoint`. [Total dictionaries](../../../LANGUAGE.md)

## 2. Keep the validated input as text

**A. Give `string` a grapheme type (recommended).** `WaypointText:type = string<Waypoint>` means every extended grapheme cluster of the string belongs to `Waypoint`. This includes empty text. Require the argument's inhabitants to be one-grapheme strings; reject a mixed union containing an integer or a multi-grapheme word. A length condition can still impose a separate requirement. The existing `string<length >? 0>` succeeds today. `string<Waypoint>` parses as type application and fails because `string` takes no type arguments yet. The competing `string<chars=Waypoint>` and `string<alphabet=Waypoint>` use the named-option convention; `chars=` most closely matches `.chars`. The positional version adds no option word. [String refinements](../../../LANGUAGE.md) · [David's earlier string parameter examples](../../../../resources/discussion_points.md)

`WaypointText(raw)` scans the existing string and returns it on success, sharing its storage. For `o🙂r`, return `ValidationError` with the first bad grapheme `🙂` and zero-based grapheme position `1` in the message. Preserve the reader's `input` field. After `.trim`, positions refer to the trimmed text. A provably valid literal or an already refined input needs no scan. A refuted literal in a required shaped position gives a compile error. `if raw is? WaypointText { loop c in raw counts[c] += 1 }` scans once and narrows the original binding in the true branch. Storing `raw as WaypointText` requires proof. Use the reader when the caller needs the reason, so failure does not require scanning again. Replacing a plain binding kills its old proof; assignment to a declared `WaypointText` must meet its contract. The input remains an ordinary copy-on-write string. Iteration may produce a grapheme value per step; validation requires no array proportional to the input. [D11 Q1 decision](../../../design/decisions.md) · [String iteration](../../../LANGUAGE.md)

**B. Use a D11 validator and infer what its success proves.** The original shapes proposal used `shape=`. D11 Q2 now recommends `check=` over `valid_if=`; the spelling is still open. Its validator returns a problem message or `none`. Narrowing obligations and the fallible `T(text)` reader are decided. D11 alone establishes that this validator accepted this input. To type a later `counts[c]`, the checker would also need to prove that every successful path exhausts the same string, rejecting every out-of-domain grapheme. A validator checking only the first character, allowing an early successful return, or checking another string cannot give that fact. General validator analysis costs more and is harder to explain than declaring the element type. Keep D11 for rules such as “starts and ends at the same waypoint”, where even a valid substring can fail the whole-string rule. [D11 questions](../../../design/open_decisions.md) · [Original shapes proposal](../../../design/proposals/string-shapes/round1.md)

`string<s => all([loop c in s c is? Waypoint])>` expresses B's condition, but today a used annotation rejects the call as an unsupported predicate. It also specifies a boolean collection and supplies no failing position. `string & Waypoint` intersects the whole string with a singleton union, admitting just the six one-character words. `(& x)` is an operator section; neither it nor the established `int64 & ~0` quantifies over elements. [Refinement predicates](../../../LANGUAGE.md) · [Operator decision](../../../design/decisions.md)

### Part 2 under each design

Each header followed by the common solver is a complete proposed script. Both preserve the supplied counting algorithm. The headers differ only in how the program obtains the proof about every grapheme.

**A. Structural grapheme type**

```dewy
order = 'roygbv'
Waypoint:type = literal_union(order)
WaypointText:type = string<Waypoint>
text = WaypointText(p'input'.read_text.trim or_throw) or_throw
```

**B. Checked predicate with a verified success fact**

```dewy
order = 'roygbv'
Waypoint:type = literal_union(order)
waypoint_problem = (s:string):>string | none => {
    loop i in 0.. and c in s {
        if c isnt? Waypoint return "unexpected '{c}' at position {i} (expected one of {order})"
    }
    none
}
WaypointText:type = string<check=@waypoint_problem>
text = WaypointText(p'input'.read_text.trim or_throw) or_throw
```

**Common solver**

```dewy
const NUM_COLORS = order.length
let counts:totaldict<Waypoint int> = [loop w in order w->0]
loop c in text counts[c] += 1

pos = 0
let left:int = text.length
total = 0
loop left >? 0 {
    here = order[pos]
    total += NUM_COLORS * counts[here]
    left -= counts[here]
    counts[here] = 0
    if left =? 0 break
    k = 1
    loop counts[order[(pos + NUM_COLORS - k) % NUM_COLORS]] =? 0 k += 1
    pos = (pos + NUM_COLORS - k) % NUM_COLORS
    total += NUM_COLORS - k
    left -= 1
    counts[order[pos]] -= 1
}
printl"part 2: {total}"
```

The index proof needs only the positive constant cycle length, the initial zero, and the range of `% NUM_COLORS` on every later assignment to `pos`. After clearing `here`, a positive `left` guarantees another color is reachable because it counts the remaining instructions. The target program requires no assertion or runtime-check metatag. With the supplied explicit types and literal bounds substituted, this solver printed `6445`.

### What keeps the grapheme type?

| Expression on `s:string<Waypoint>` | Result and proof |
|---|---|
| `loop c in s`, `s[i]`, `s.get(i)` | `Waypoint`, `Waypoint` with the usual bounds proof, and `Waypoint | none` respectively. |
| `s.chars` (also `s.chars()`) | Explicitly collects an `array<Waypoint>`. Plain iteration streams. |
| `s.trim`, `s.trim(chars)`, contiguous grapheme slice `s[a..b)` | `string<Waypoint>`. They remove whole graphemes at the ends. An empty result still qualifies; a positive-length fact may be lost. |
| `s.split` or `s.split(sep)` | Pieces keep the type when every cut is known to fall on a grapheme boundary. Whitespace splitting walks whole graphemes. Ordinary separator search can cut inside one, so default its pieces to `string` without that proof. |
| `s + t`, interpolation, `join` | Dewy rejects `+` on text. For `"{s}{t}"` or a join, retain an alphabet only if all pieces and separators fit and their joins preserve it. This holds for the six ASCII letters. Otherwise widen to `string`; the caller can validate the result explicitly. |

Two counterexamples ran on the current compiler. `'e'` and a stand-alone combining acute each have length one, and interpolating them together **also** gives length one, a new grapheme. Splitting that result on `'e'` returns an empty piece and the stand-alone combining mark. Marking every split or join as preserving its input alphabet would let an invalid key reach a total dictionary. Slicing at known grapheme boundaries avoids that problem. [String operations](../../../LANGUAGE.md) · [Text concatenation](../../../LANGUAGE.md) · [Unicode grapheme boundary rules](https://www.unicode.org/reports/tr29/#Grapheme_Cluster_Boundary_Rules)

### Language comparisons

- Python's `Literal` lists alternatives; its static typing specification disallows arbitrary computed expressions as literal parameters. [Typing specification](https://typing.python.org/en/latest/spec/literal.html#illegal-parameters-for-literal-at-type-check-time)
- TypeScript can read a literal tuple's element union with `(typeof arr)[number]` after `as const`; template literal types can decompose literal strings, while external text still needs a runtime guard. [Indexed access](https://www.typescriptlang.org/docs/handbook/2/indexed-access-types.html) · [Template literal types](https://www.typescriptlang.org/docs/handbook/2/template-literal-types.html)
- Rust declares enum variants explicitly. A checked wrapper borrowing `&str` can carry validated text without copying the input. [Enums](https://doc.rust-lang.org/reference/items/enumerations.html) · [String slices](https://doc.rust-lang.org/std/primitive.str.html)
- Swift's `String` iterates by extended-grapheme `Character`; an enum with raw values has a failable initializer for converting an external value. [Strings and characters](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/stringsandcharacters/) · [Enumerations](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/enumerations/)
- Zig allows an ordinary function with a `comptime` argument to return `type`. This is the precedent for making literal-union construction a library call. [Language reference](https://ziglang.org/documentation/master/#Generic-Data-Structures)
- Nim accepts constant expressions through `static[T]` and passes types through `typedesc`; macros can generate declarations when a value must supply enum case names. [Nim manual](https://nim-lang.org/docs/manual.html#special-types-static-t)

## 3. Cycle length, load errors and a short program that checks today

`const NUM_COLORS = order.length` supplies the modulus, a full lap and the starting point for backward distances. The named constant should prove exactly what its literal proves. Substituting it in the supplied array-based program currently loses the bounds proof at `order[pos]`. The top-level `or_throw` probe also still requires an enclosing function. Both decisions are already made. [David's follow-up](day02-notes.md)

Here is a shorter, executable part 2 using today's language. Each move can earn a full lap. Moving from one color to another loses the distance traveled *backwards* around the cycle. Any route must reach the furthest requested color backwards from the start. Visiting all requested colors in backward order, taking repeats together, attains exactly that loss. This lets the program validate and score in one pass, using the puzzle's distinct ASCII color labels.

```dewy
const order = 'roygbv'
main = () => {
    text = p"input".read_text.trim or_throw
    loss = 0
    loop i in 0.. and c in text {
        j = order.find(c) ?? return ValidationError["unexpected '{c}' at position {i}" text]
        if j >? 0 loss = max(loss order.length - j)
    }
    printl"part 2: {text.length * order.length - loss}"
}
```

This program and the supplied part 2 both printed `6445` for the 1,075 instructions. The short program printed `0` for empty input, `18` for `rrr`, and `15` for `vvg`. It rejected `o🙂r` at position `1`. The score formula also matched exhaustive move selection for all 924 multisets of up to six instructions. This version validates during scoring; the proposed headers additionally give callers a reusable validated string type. [Supplied part 2](day02-part2.dewy)
