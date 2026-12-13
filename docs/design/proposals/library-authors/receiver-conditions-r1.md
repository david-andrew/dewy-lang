# Receiver preconditions on members: dogfooding report

All code is on paper (nothing implemented). Syntax for existing Dewy follows docs/LANGUAGE.md.
Assumptions used throughout: a condition on the receiver is checked at the call site against
facts the compiler holds about the receiver's fields; a mutating member is called as `q.pop()`
with `q` a mutable place; a mutation (`push`, `pop`) updates or kills the facts it touches.
Each error text is what the compiler would plausibly print.

Candidates:
- A: `pop = <length >? 0>():>T => ...` (condition bracket before the parameter list)
- B: `$requires length >? 0` line before the member
- C: inferred: unproven field conditions in the body become the contract
- D (mine): the refined view. The conditional members live in a record that is intersected with the
  refined receiver type, using only `&`, refinements and ordinary members:
  `Ready:type = <T>PQueue<T length >? 0> & [ pop = ... ]`. Callers get `pop` on a value
  once `if q.length >? 0` has narrowed `q` to the refined type.

---------------------------------------------------------------------------------------------

## 1. Priority queue pop / peek (the mutating + read-only pair, #12 is folded in here)

```dewy
# A
PQueue:type = <T>[items:array<T> = []
    length = ():>int64 => items.length
    push = (x:T):>void => items.push(x)
    peek = <length >? 0>():>T => items[0]
    pop  = <length >? 0>():>T => items.pop()
]
# B
    $requires length >? 0
    peek = ():>T => items[0]
    $requires length >? 0
    pop = ():>T => items.pop()
# C
    peek = ():>T => items[0]        # body needs items.length >? 0 -> contract "length >? 0"
    pop = ():>T => items.pop()      # same
# D
PQueue:type = <T>[items:array<T> = []
    length = ():>int64 => items.length
    push = (x:T):>void => items.push(x)
]
Ready:type = <T>PQueue<T length >? 0> & [
    peek = ():>T => items[0]
    pop = ():>T => items.pop()
]
```
Client (same for A/B/C; D identical because narrowing gives the member):
```dewy
drain = <T>(@q:PQueue<T>):>void => {
    loop q.length >? 0 { printl"{q.pop()}" }       # fact holds each iteration; pop kills it, loop re-tests
}
first_or = (q:PQueue<int64>):>int64 => if q.length >? 0 { q.peek() } else { -1 }
```
Mistake: `top = (q:PQueue<int64>) => q.pop()`
- A/B: `error: q.pop() needs q.length >? 0, and nothing proves it here. Check first: if q.length >? 0 { ... }`
- C: the same text, plus a note "contract inferred from pop's body (items.pop())".
- D: `error: PQueue<int64> has no member pop. Ready<int64>.pop needs q.length >? 0; check it first.`
Note `$requires` and the bracket both let the compiler show the exact line in hover:
`pop<length >? 0>():>T`.

Scores (obvious/discoverable/concise/safe/complete): A 3/3/5/5/5, B 4/4/4/5/4, C 2/5/5/4/4, D 3/2/3/5/4.

## 2. Ring buffer

The author's real contract is `count >? 0`, not a fact the body proves: `items[head]` really needs
`head <? items.length`, which only the private invariant `count >? 0` implies.
```dewy
RingBuffer:type = <T>[items:array<T> head:int64 = 0 count:int64 = 0
    full = ():>bool => count =? items.length
    # A
    take = <count >? 0>():>T => { let x = items[head]; head = (head + 1) % items.length; count -= 1; x }
    put  = <count <? items.length>(x:T):>void => { items[(head + count) % items.length] = x; count += 1 }
    # B: $requires count >? 0 / $requires count <? items.length  (one line each, above)
    # C: body needs head <? items.length for items[head]; the inferred contract is "head <? items.length",
    #    a private-field fact no client can name or usefully prove.
    # D: Filled:type = <T>RingBuffer<T count >? 0> & [ take = ... ]
]
```
Client: `if rb.count >? 0 { rb.take() }`.
Mistake: `rb.take()` on a fresh buffer -> A/B: `error: rb.take() needs rb.count >? 0`. C: `error: rb.take() needs rb.head <? rb.items.length (inferred; head and items are private)`. This is the key failure of C: inference reports an internal fact, not the author's intent.
Also the `put` precondition `count <? items.length` shows a condition referring to two fields, which A/B/D state directly.

Scores: A 3/3/5/5/5, B 4/4/4/5/5, C 1/3/5/2/1, D 3/2/3/5/3 (two refined views `NotFull`, `NotEmpty` needed, awkward).

## 3. Stack top

```dewy
Stack:type = <T>[items:array<T> = []
    push = (x:T):>void => items.push(x)
    top  = <items.length >? 0>():>T => items[items.length - 1]     # A (or `length` shortcut if length is a member)
    # B: $requires items.length >? 0
    # C: body index items.length - 1 needs items.length >? 0 : inferred, good
    # D: Nonempty:type = <T>Stack<T items.length >? 0> & [ top = ():>T => items[items.length - 1] ]
]
```
Client: `if s.items.length >? 0 { printl s.top }`; with `s.push(1)` first, the compiler knows length >=? 1 so `s.top` needs no check (requires `push` to carry a result fact; this is the same need in every candidate).
Mistake: `s.top` on `Stack<int64>[]` -> `error: s.top needs s.items.length >? 0` (hover on `top`: `top<items.length >? 0>():>T`).

Scores: A 4/3/5/5/5, B 4/4/4/5/5, C 3/5/5/4/4 (here inference is accurate), D 3/2/3/5/4.

## 4. Deque with both ends

```dewy
Deque:type = <T>[items:array<T> = []
    # A
    front = <items.length >? 0>():>T => items[0]
    back  = <items.length >? 0>():>T => items[items.length - 1]
    pop_front = <items.length >? 0>():>T => items.remove(0)
    pop_back  = <items.length >? 0>():>T => items.pop()
    # B: four `$requires items.length >? 0` lines  (repetition)
    # C: all four inferred
    # D: Nonempty<T> = Deque<T items.length >? 0> & [ front, back, pop_front, pop_back ]  -- four members, ONE condition
]
```
Four members share one condition. This is where B repeats itself most, A repeats the bracket, and D wins on conciseness (the condition is written once). C wins too but silently.
Client: `loop d.items.length >? 0 { visit(d.pop_front()) }`.
Mistake: `d.back` on possibly-empty -> `error: d.back needs d.items.length >? 0`.

Scores: A 3/3/4/5/5, B 4/4/3/5/5, C 3/5/5/4/4, D 3/2/5/5/4.

## 5. Tokenizer cursor peek / advance

```dewy
Cursor:type = [text:string pos:int64 = 0
    at_end = ():>bool => pos >=? text.length
    peek    = <pos <? text.length>():>char => text[pos]                       # A
    advance = <pos <? text.length>():>char => { let c = text[pos]; pos += 1; c }
    # B: $requires pos <? text.length  (x2)       C: inferred from text[pos] (also needs 0 <=? pos, known from field type)
    # D: Live:type = Cursor<pos <? text.length> & [ peek = ..., advance = ... ]
]
```
Client:
```dewy
read_word = (@c:Cursor):>string => {
    let start = c.pos
    loop c.pos <? c.text.length and c.peek() =? ' ' ... 
```
(simplified)
```dewy
skip_spaces = (@c:Cursor):>void => loop c.pos <? c.text.length { if c.peek() =? ' ' { c.advance() } else break }
```
`c.advance()` kills `pos <? text.length` (pos grew), loop re-tests, correct. In `if c.peek() =? ' ' { c.advance() }` the fact still holds from the loop head.
Mistake: calling `c.advance()` twice in a row after one test -> `error: c.advance() needs c.pos <? c.text.length; the previous c.advance() changed pos`. All of A/B/C/D report this; C's wording is identical but must note "inferred".

Scores: A 3/3/5/5/5, B 4/4/4/5/5, C 3/5/5/4/4, D 2/2/3/5/3 (the narrowing is lost on every `advance`, so D must re-narrow constantly).

## 6. Bank account close (equality condition)

```dewy
Account:type = [balance:int64 = 0 open:bool = true
    deposit = (n:int64<(>? 0)>):>void => balance += n
    close = <balance =? 0>():>void => open = false          # A
    # B: $requires balance =? 0       C: body writes `open = false` and needs nothing -> NO contract at all
    # D: Empty:type = Account<balance =? 0> & [ close = ... ]
]
```
C is wrong here: the body never needs `balance =? 0`; the business rule is invisible to the compiler. C cannot express any author intent that the body does not use. A/B/D can. This is the decisive case for any explicit spelling.
Client: `if acct.balance =? 0 { acct.close() }`. Mistake: `acct.close()` -> `error: acct.close() needs acct.balance =? 0`.

Scores: A 4/3/5/5/5, B 5/4/4/5/5, C 1/1/5/1/1, D 3/2/3/5/4.

## 7. Matrix determinant

```dewy
Matrix:type = <T>[rows:int64 cols:int64 data:array<T>
    determinant = <rows =? cols>():>T => ...                # A
    # B: $requires rows =? cols
    # C: the body would loop `i <? rows` and read data[i*cols+j]; nothing forces rows =? cols,
    #    unless the author writes `assert`. Not inferable.
    # D: Square:type = <T>Matrix<T rows =? cols> & [ determinant = ... ]
]
```
Square-ness is the best argument for D: `Square<T>` is a type a client may also name in its own signatures (`inv = (m:Square<float>)`), and the same refinement can carry `inverse`, `trace`, `det`. With A/B each member repeats the condition, but the free-function form (`m:Matrix<T rows =? cols>`) already works for client-side signatures.
Client: `if m.rows =? m.cols { m.determinant }`. Mistake: `m.determinant` on a 2x3 literal -> error `m.determinant needs m.rows =? m.cols; here rows is 2 and cols is 3` (a refuted obligation, stated as refuted).
Scores: A 4/3/5/5/5, B 5/4/4/5/5, C 1/1/5/1/1, D 4/3/4/5/5.

## 8. Non-empty window mean

```dewy
Window:type = [samples:array<float64> = []
    add = (x:float64):>void => samples.push(x)
    mean = <samples.length >? 0>():>float64 => samples.sum / samples.length         # A
    # B: $requires samples.length >? 0        C: division by length: inferred `samples.length not=? 0`
    #    (stronger than the author wants for an empty window; see problem 5 below)
    # D: Filled:type = Window<samples.length >? 0> & [ mean = ... ]
]
```
Client: `w.add(x)` then `w.mean` with no check: `add` must guarantee `samples.length >? 0` (needs the `:>void<samples.length >? 0>`-style result projection that LANGUAGE.md describes for `@xs`; same in every candidate).
Mistake: `Window[].mean` -> `error: Window[].mean needs samples.length >? 0 (empty here)`.

Scores: A 4/3/5/5/5, B 4/4/4/5/5, C 2/5/5/3/3 (inferred as `not=? 0`, differs from the intended `>? 0`), D 3/2/3/5/4.

## 9. Graph start_node

```dewy
Graph:type = [nodes:array<Node> = [] edges:array<Edge> = []
    start_node = <nodes.length >? 0>():>Node => nodes[0]            # A
    # B: $requires nodes.length >? 0   C: inferred   D: Seeded:type = Graph<nodes.length >? 0> & [ start_node = ... ]
    # note: the result could be narrowed: start_node: ():>Node<(in? nodes)> -- orthogonal
]
```
Client: `if g.nodes.length >? 0 { bfs(g.start_node) }`. Mistake: `g.start_node` in a function taking a plain `Graph` -> `error: g.start_node needs g.nodes.length >? 0`. Hover on a call site `g.start_node` should show the unproven condition and offer `if g.nodes.length >? 0`.

Scores: A 4/3/5/5/5, B 4/4/4/5/5, C 3/5/5/4/4, D 3/2/3/5/4.

## 10. Generic member: type parameter plus condition

```dewy
Queue:type = <T>[items:array<T> = []
    # A: member-level type parameter U, then the condition, in ONE bracket (existing rule)
    map_first = <U items.length >? 0>(f:(T):>U):>U => f(items[0])
    # B
    $requires items.length >? 0
    map_first = <U>(f:(T):>U):>U => f(items[0])
    # C: map_first = <U>(f:(T):>U):>U => f(items[0])      (inferred)
    # D: Ready = <T>Queue<T items.length >? 0> & [ map_first = <U>(f:(T):>U):>U => f(items[0]) ]
]
```
Client: `if q.items.length >? 0 { q.map_first((x) => x * 2) }`. Mistake: passing a condition that mentions the generic result, `map_first<U items.length >? 0>` called with `q` unproven -> the error mentions the condition only; U is inferred from `f`.
A is the direct payoff of the "type args and conditions share a bracket" rule: no new concept. But a reader sees `<U items.length >? 0>` and must know the second part is a condition (same as `PQueue<T length >? 0>` in types, so learnable). `<length >? 0>` with no type parameter is the new form (see problem 1).

Scores: A 4/4/5/5/5, B 4/4/4/5/5, C 3/5/5/4/4, D 3/2/3/5/4.

## 11. Member with two conditions

```dewy
Session:type = [connected:bool = false queue:array<Msg> = [] capacity:int64 = 8
    send = <connected =? true and queue.length <? capacity>(m:Msg):>void => queue.push(m)         # A
    # B: $requires connected =? true and queue.length <? capacity
    # C: body (queue.push) needs nothing; `connected` rule is invisible -> NO contract (fail)
    # D: Open:type = Session<connected =? true and queue.length <? capacity> & [ send = ... ]
]
```
Mistake: `s.send(m)` where only `connected` was checked -> `error: s.send(m) needs s.queue.length <? s.capacity; proven: s.connected =? true`. The error should print the conjunct that is missing, not the whole condition. Same in A/B/D. A is acceptable with `and`; the bracket gets long, which is the `$requires` form's strength (a line of its own reads better when the condition is long).

Scores: A 3/3/4/5/5, B 5/4/5/5/5, C 1/1/5/1/1, D 2/2/2/5/4.

## 12. Mutating pop next to read-only peek, and a condition mentioning a parameter and the receiver

```dewy
Inbox:type = <T>[items:array<T> = [] limit:int64 = 100
    peek = <items.length >? 0>():>T => items[0]
    pop  = <items.length >? 0>():>T => items.remove(0)                       # mutates: kills items.length >? 0 after
    at   = (i:int64<0 <=? i <? items.length>):>T => items[i]                 # existing: parameter condition names the receiver
    nth_or_peek = <items.length >? 0>(i:int64<0 <=? i <? items.length>):>T => items[i]  # both
]
```
With A, receiver and parameter conditions occupy different brackets: `<items.length >? 0>(i:int64<0 <=? i <? items.length>)`; with B the two are on two different lines and one reads "requires" for the receiver and the parameter bracket for the argument, which is a good split. With C, the parameter condition is ALREADY the one case where inference exists (parameter conditions are explicit), so mixing explicit params and inferred receiver is inconsistent. D: `i`'s condition lives in the refined view and requires the intersection to carry both, fine.
Aliasing: `pop` takes the place mutably; after it, `peek` is not callable until re-tested. `q.pop(); q.peek()` -> `error: q.peek() needs q.items.length >? 0; q.pop() may have emptied it`. Good in all.

Scores: A 3/3/4/5/5, B 4/4/4/5/5, C 2/4/5/3/3, D 3/2/3/5/4.

---------------------------------------------------------------------------------------------

## Average scores (12 programs)

| | obvious | discoverable | concise | safe | complete |
|---|---|---|---|---|---|
| A bracket before params | 3.5 | 3.1 | 4.8 | 5.0 | 5.0 |
| B `$requires` metatag | 4.3 | 4.0 | 4.0 | 5.0 | 4.9 |
| C inferred | 2.1 | 3.8 | 5.0 | 2.9 | 2.8 |
| D refined view (`&`) | 2.9 | 2.1 | 3.2 | 5.0 | 3.9 |

(Exact means of the per-program grades above.)

## Comparison with Python, Go, Rust, TypeScript, Swift

| Language | How `pop` on empty is handled | Gap vs Dewy |
|---|---|---|
| Python | `IndexError`/`ValueError` at run time; docs state it in prose | A/B put it in the signature and make it a compile error |
| Go | slice index panic, or `(T, bool)` returned by the author | Dewy gives the 80% path (`if q.length >? 0`) and no bool plumbing |
| Rust | `Option<T>` (`Vec::pop`) or panic (`vec[0]`); no way to say "non-empty" without a newtype | D resembles the newtype (`NonEmpty<T>`) approach; A/B are lighter |
| TypeScript | `undefined` or throw; the types cannot say it | strictly better |
| Swift | `Optional` (`popLast`) or trap (`removeLast`); `precondition` calls in the body | `$requires`/A are Swift's `precondition` made static; C has no analogue |

Every other language either forces `Option` handling on every caller (the "Option tax") or fails at
run time. Dewy's stated contract plus an ordinary `if` is the best path of the six, as long as the contract is explicit.

## Problems found

### Candidate A (bracket before the parameter list)
1. Generic-bracket ambiguity. `<T>(...)` is a type-parameter list and `<length >? 0>(...)` has no type
   parameter. A reader (and a parser) must tell `<T>` (all names) from `<length >? 0>` (condition) by seeing `>?`
   after the first token. A type parameter named like a field (`<length>` vs `<length >? 0>`) is fine only if
   a lone name always means a type parameter. Also `<U length >? 0>` reads left to right: type name, then a
   condition whose first token is a field name. Same rule as `PQueue<T q.length >? 0>`, so consistent, but a newcomer
   will first read `<length >? 0>()` as "a generic function called with ..." The result bracket `:><a <=? b>`
   precedent helps only for people who have seen it.
2. Hover and docs read well (`pop<length >? 0>():>T`), but the bracket sits before the arguments, so signature help
   for `q.pop(` loses the condition unless the editor shows the whole signature. Documentation must print the
   bracket on every member that has one.
3. Conditions on a parameter that mention the receiver live in the next bracket (`<items.length >? 0>(i:int64<0 <=? i <? items.length>)`).
   Two brackets with receiver fields in both can look redundant; fine but wordy for members like `nth`.

### Candidate B (`$requires`)
1. Name confusion with `$warn_if`: a hard error spelled like a soft warning. The pair `$warn_if cond "msg"` /
   `$requires cond` is learnable, but "requires" with no message could be mistaken for a runtime check (`$assert`). The
   existing hard-contract spelling for parameters is a refinement, so a metatag adds a second way to state
   contracts, against the "use existing constructs first" rule.
2. A metatag is not part of the member's type. Passing `q.pop` as a value (`apply(q.pop)`), callable conversion
   and `&` composition of overloads would drop or must lift the precondition; LANGUAGE.md says callable conversion
   "requires compatible preconditions". A bracket in the signature (A) is part of the type; a tag has to be promoted into the type
   by special rule.
3. Repetition on groups (deque, four members). It is the longest candidate for repeated contracts, though each line is the
   most readable of all. A `$requires` on a record-level group would be new syntax.

### Candidate C (inferred)
1. It cannot state intent. Bank `close` (`balance =? 0`), determinant (`rows =? cols`), session `send`
   (`connected =? true`): the body never needs the condition, so there is no obligation. The author's rule is not enforced. Fatal for 4 of the 12
   cases.
2. API stability: editing a body changes callers' obligations (and `$runtime_checks`-free builds break far away). A library
   author who optimizes `mean` from `samples.sum / samples.length` to `samples.sum * inv` changes the public contract without
   any signature diff. Public contracts must be stated; inference is fine for private helpers only.
3. Inferred conditions leak private invariants (ring buffer `head <? items.length` instead of `count >? 0`), and they can be
   weaker or stronger than intended (`not=? 0` vs `>? 0`). Recursion and mutual members need a fixpoint.
   Good parts: zero typing, perfect for private members and for hover ("`q.pop()` needs `q.length >? 0`" is what every candidate should show).

### Candidate D (refined view)
1. Member lookup becomes narrowing-dependent: `q.pop` does not exist on a `PQueue`; the compiler must narrow
   on `if q.length >? 0`, re-narrow after each mutation, and print "no member pop" instead of "needs a condition". The error is
   less direct than A/B/C and docs split one type into two.
2. A type per condition: ring buffer needs `NotEmpty` and `NotFull`, member with two conditions needs a type per combination, and a
   member whose condition mentions a parameter and the receiver (case 12) needs both a view and a parameter bracket.
3. It does give one real benefit: a name for the state (`Square<T>`, `Ready<T>`) clients can use in their own signatures.
   That already works for free-function parameters (`m:Matrix<T rows =? cols>`), so most of this value is available without D.

### Cross-cutting
- Public contract should be stated, not inferred (A or B); C may still power hover and private members ("contract of a
  private member is inferred" is an acceptable refinement of A/B: stated for public, inferred for non-exported).
- All candidates need mutating members to project facts (`push` leaves `length >? 0`); that is orthogonal and already described
  for `@xs` results.
- A condition on a member with no receiver fields (static) is not meaningful; reject it.

## Recommendation

Adopt A: it is the only candidate that is part of the member's type (so callable conversion and overloads work), it reuses the
rule that type arguments and conditions share one bracket, and it was concise and complete on all 12 programs; keep inference (C's
error text) for hover only. Settle the grammar point that a bracket with no type parameter begins with a condition (`<length >? 0>()`).

No candidate D is recommended; it is documented above only because it uses existing constructs.

---------------------------------------------------------------------------------------------

# Round 2

Variants: E = condition after the parameter list, before `:>`. F = A restricted to members, condition first.
Same 12 programs; only the member lines change (clients and error texts are identical to round 1).

## E on the 12 programs

```dewy
# 1 PQueue          peek = ()<length >? 0>:>T => items[0]       pop = ()<length >? 0>:>T => items.pop()
# 2 RingBuffer      take = ()<count >? 0>:>T => {...}           put = (x:T)<count <? items.length>:>void => {...}
# 3 Stack           top  = ()<items.length >? 0>:>T => items[items.length - 1]
# 4 Deque           front/back/pop_front/pop_back = ()<items.length >? 0>:>T => ...
# 5 Cursor          peek = ()<pos <? text.length>:>char => text[pos]
#                   advance = ()<pos <? text.length>:>char => {...}
#                   at_end_after = (n:int64)<pos + n <=? text.length>:>bool => ...   # mentions a parameter
# 6 Account         close = ()<balance =? 0>:>void => open = false
# 7 Matrix          determinant = ()<rows =? cols>:>T => ...
# 8 Window          mean = ()<samples.length >? 0>:>float64 => samples.sum / samples.length
# 9 Graph           start_node = ()<nodes.length >? 0>:>Node => nodes[0]
# 10 generic        map_first = <U>(f:(T):>U)<items.length >? 0>:>U => f(items[0])
# 11 two conditions send = (m:Msg)<connected =? true and queue.length <? capacity>:>void => queue.push(m)
# 12 Inbox          nth_or_peek = (i:int64)<items.length >? 0 and 0 <=? i <? items.length>:>T => items[i]
```
Gains over A: (1) the type-parameter list stays `<U>` alone, so the "bracket with no type parameter" grammar
problem of A disappears; (2) the condition is after the parameters, so it can mention them (cases 5 and 12: receiver and
parameter conditions in one bracket, one `and`), which A cannot do because parameters are not yet in scope in a leading bracket;
(3) the precondition `)<…>:>` and the postcondition `:><…>` mirror each other, so `)<0 <=? i>:><a <=? b>` is a complete contract
in one line; (4) it matches "a condition follows what it constrains" (`int64<…>`, `array<T length >? 0>`).

Costs: (a) collision with function types. `<int64>:>int64` is a function type whose parameter list is `<…>`, and
`<length >? 0>:>T` standing alone has the same shape, so `()<length >? 0>:>T` visually contains a function type
(`<length >? 0>:>T`) after `()`. The parser can disambiguate by position (a `<` directly after a parameter list's `)` is a
condition), but a human skimming sees two readings; (b) `0>:>T` and `:><a <=? b>` produce dense `>:>`, `:><` runs
when both brackets are present; (c) a second place for parameter conditions (`i:int64<0 <=? i <? n>` stays valid); the style rule is "a condition about one
parameter goes on the parameter, about receiver or several parameters goes after the list"; (d) lambdas `(x:int64)<x >? 0> => ...`
now have a condition slot too (consistent, rarely used).

## Grades (averages over 12)

| | obvious | discoverable | concise | safe | complete |
|---|---|---|---|---|---|
| A | 3.5 | 3.1 | 4.8 | 5.0 | 5.0 |
| E | 3.9 | 3.9 | 4.8 | 5.0 | 5.0 |
| F | 3.4 | 3.0 | 4.7 | 5.0 | 4.0 |

E per program (obvious/discoverable): programs 1-4, 6-9: 4/4; program 5: 4/4 (param mention reads naturally);
program 10: 4/4 (`<U>(…)<…>` keeps generics and conditions apart); 11: 3/3 (long, but same bracket); 12: 4/4.
F is A with an arbitrary restriction (members only, leading slot): same reading problem as A, the restriction
makes free functions inconsistent (they use `@q:PQueue<T q.length >? 0>`), and it loses parameter mentions.
F is dominated by A and E; not graded further.

## Cold-reading check (one fresh paragraph, no other context)

A single simulated reader; the three-reader cold test is in coldread-r62.md.

> Paragraph shown: "Two ways to declare a member that takes no arguments and returns `T`:
> (1) `pop = ()<length >? 0>:>T => items.pop()`  (2) `pop = <length >? 0>():>T => items.pop()`.
> What does each mean?"

- (1) E: A TypeScript, Rust or Swift reader sees `()` as the parameter list and `:>T` as the return, with a bracket between
  that looks like a constraint on the call, closest to Rust/Swift `where length > 0` placed after the parameters (Swift: `func pop() -> T where …`).
  Likely guess: "pop with no arguments, only valid when length is greater than 0, returns T." Confidence moderate to high; the
  `>?` is read as an odd comparison. Risk: reads `()<length >? 0>` as a generic instantiation in TypeScript (`f<…>()` puts the angle
  brackets before the call parens, never after).
- (2) A: The leading `<…>` is, in all three languages, a generics list. Likely guess: "pop is generic over something called
  `length`, with a bound `>? 0`", then confusion on `0`. Reader may work it out from `>?` but the first reading is wrong
  (generic parameters), and the reading "constraint on the call" only comes after puzzling out the member name `length`.
So E is more likely to be read right on first sight; A's first reading is the wrong one.

## Recommendation (round 2)

Choose E: it is the only spelling that reads as a constraint on the call to someone from TypeScript, Rust or Swift,
and it uniquely lets the condition name parameters; adopt it with the function-type rule that a `<…>` directly after a
parameter list is always a condition, and run the real three-reader cold test before it goes to open_decisions.
