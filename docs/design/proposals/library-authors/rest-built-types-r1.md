# Rest containers that are user types: candidate A (rest field) vs B (single-field record)

Paper dogfood only; no repo edits. Syntax follows docs/LANGUAGE.md (rest params ~440-480, records ~2630-2700).
Assumptions: refinements `array<T length >? 0>` are legal in field types; a rest call writing n arguments
gives the container `length=n` where it can be proven (as for array rest params today).

## Programs (each: A, then B)

### 1. Multiset / bag of ints
```dewy
# A
Bag:type = <T>[...items:array<T>]
count = <T>(x:T ...xs:Bag<T>):>int => { let n = 0  loop i in xs.items { if i == x { n += 1 } }  n }
count(2 1 2 3 2)               # x=2, xs = Bag[1 2 3 2]... (first arg is x) -> 2
Bag[1 2 2 3]                   # direct construction, same spelling as the call
# B
Bag:type = <T>[items:array<T>]
count = <T>(x:T ...xs:Bag<T>):>int => { ...same body... }
count(2 1 2 3 2)               # xs = Bag[[1 2 3 2]]
Bag[[1 2 2 3]]                 # direct construction needs the extra brackets
```
Both only store an array. A true multiset (`dict<T int>` counts) is NOT reachable in either: the arguments arrive as
an array and nothing converts them (problem P1 below). Grade for the real goal: both incomplete.

### 2. Polynomial from coefficients (highest degree first)
```dewy
# A
Poly:type = [...coeffs:array<float64>]
eval = (p:Poly x:float64):>float64 => { let acc = 0.0  loop c in p.coeffs { acc = acc*x + c }  acc }
let p = Poly[1.0 0.0 -2.0]                # x^2 - 2
fit = (...p:Poly):>float64 => eval(p 3.0) # fit(1.0 0.0 -2.0) == 7.0
# B
Poly:type = [coeffs:array<float64>]
let p = Poly[[1.0 0.0 -2.0]]
fit = (...p:Poly):>float64 => eval(p 3.0)  # identical call; only the direct literal differs
```
Neither can normalise (strip leading zeros). Equal on the call path; A nicer on construction.

### 3. Path from segments
```dewy
# A
Path:type = [root:string ...parts:array<string>]
join = (p:Path):>string => "{p.root}{p.parts.join("/")}"
let p = Path["/" "usr" "lib"]
open = (...p:Path) => ...        # open("/" "usr" "lib")
# B  (two fields without defaults: NOT qualifying)
Path:type = [root:string parts:array<string>]
open = (...p:Path) => ...        # error: Path has 2 fields without defaults
# workaround: split the type
Parts:type = [items:array<string>]
open = (root:string ...parts:Parts) => ...   # root is a plain parameter
Path[root=r parts=["usr" "lib"]]  # direct literal keeps arrays
```
A models it in one declaration. B forces the leading values out of the type.

### 4. Vector with a norm
```dewy
# A
Vec:type = [...v:array<float64>]
norm = (v:Vec):>float64 => sqrt(v.v.map((c) => c*c).sum)    # v.v is clumsy; name the field `c`
len = (...v:Vec):>float64 => norm(v)       # len(3.0 4.0) == 5.0
Vec3:type = [...c:array<float64 length=3>]
cross = (a:Vec3 b:Vec3):>Vec3 => ...
Vec3[1.0 2.0 3.0]                          # Vec3[1.0 2.0] is a compile error (length proven)
# B
Vec3:type = [c:array<float64 length=3>]
cross = (a:Vec3 b:Vec3):>Vec3 => ...
cross(...) takes Vec3 values; a call f(...v:Vec3) f(1.0 2.0 3.0) works and f(1.0 2.0) is an error
Vec3[[1.0 2.0 3.0]]
```
Both give the fixed-arity proof for free; in both a rest container with `length=3` is a neat "variadic with fixed count".

### 5. Non-empty list
```dewy
# A
NonEmpty:type = <T>[...items:array<T length >? 0>]
head = <T>(...xs:NonEmpty<T>):>T => xs.items[0]    # index is proven
head(7 8 9)                                         # ok
head()                                              # compile error: needs length > 0
NonEmpty<int>[]                                     # compile error
# B
NonEmpty:type = <T>[items:array<T length >? 0>]
head = <T>(...xs:NonEmpty<T>):>T => xs.items[0]
head(7 8 9)  ;  head()  # same errors
NonEmpty<int>[[]]       # error
NonEmpty[[7 8]]         # ok, but see A's `Bag[[...]]` trap reversed: here the double bracket is the only legal spelling
```
Same power. Beats Python (needs runtime check in `__init__`), Rust (needs a `NonEmpty::new(first, rest)` shape), TS
(tuple `[T, ...T[]]` is the closest, and works).

### 6. Command-line builder
```dewy
# A
Cmd:type = [program:string ...args:array<string> cwd:string="."]
run = (c:Cmd):>int => ...
run(Cmd["git" "log" "-1" cwd="/repo"])      # fields after the rest field are keyword-only
cmd = (...c:Cmd) => ...                      # cmd("git" "log")  -> cwd defaults to "."
# B  (program and args both lack defaults)
Cmd:type = [program:string args:array<string> cwd:string="."]
cmd = (...c:Cmd)    # error: two fields without defaults
Args:type = [items:array<string>]
cmd = (program:string ...args:Args cwd:string=".") => ...   # works, but Args is a throwaway wrapper
```
Under B, adding `cwd` with a default is fine only if you do not want to *set* it through the call. Here the plain
function with its own keyword-only `cwd` does the job, so the user type buys nothing.

### 7. Matrix row
```dewy
# A
Row:type = [...cells:array<float64>]
Matrix:type = [...rows:array<Row>]
det2 = (...m:Matrix) => ...                  # det2(Row[1.0 2.0] Row[3.0 4.0])
# B
Row:type = [cells:array<float64>]
Matrix:type = [rows:array<Row>]
det2 = (...m:Matrix) => ...                  # det2(Row[[1.0 2.0]] Row[[3.0 4.0]])
```
Call sites show the bracket cost of B: every row repeats `[[ ]]`. Neither can state "all rows the same width" without
a cross-field proof (A: field after rest cannot refer to the rest length; B: single field only).

### 8. Sorted list (sorts on construction)
```dewy
# A
Sorted:type = [...items:array<int>]          # nothing sorts here
let s = Sorted[3 1 2]                         # items = [3 1 2]: invariant NOT kept
sorted_list = (...xs:array<int>):>Sorted => Sorted[xs.sorted...]   # workaround: a function; Sorted[[...]] still open
# B
Sorted:type = [items:array<int>]
let s = Sorted[[3 1 2]]                       # same hole
```
Neither works. The only honest forms: (a) a refinement the prover checks, `array<int ascending>`-style, so
`...xs:Sorted` is accepted only for provably ascending literals (useless for the user who wants sorting), or
(b) a construction hook: the checked constructor of D11 Q4 (`Sorted(...)`) combined with a rest param, or an `__init__`-like
`$build` that receives the rest array. This is the biggest gap shared by both; see P1.

### 9. Record with extra fields with defaults
```dewy
# A
Tags:type = [...items:array<string> sep:string=", " limit:int=10]
fmt = (...t:Tags):>string => t.items.join(t.sep)
fmt("a" "b")                   # sep, limit default
fmt("a" "b" sep="/")           # named fields after the rest field, same as rest params
# B
Tags:type = [items:array<string> sep:string=", " limit:int=10]   # qualifies: exactly one field without default
fmt = (...t:Tags):>string => t.items.join(t.sep)
fmt("a" "b")                   # ok
fmt("a" "b" sep="/")           # ??? sep= is a named argument to fmt, not to Tags
```
In B the defaults are reachable only via the record literal `Tags[items=["a"] sep="/"]`, not via the rest call; `sep=` in
the call collides with the function's own named args. Also changes meaning if someone later gives `items` a default (`= []`):
it stops qualifying silently (declaration error at the rest param, far from the edit).

### 10. Generic type
```dewy
# A
Stack:type = <T>[...items:array<T>]
let s = Stack[4 5]                            # Stack<int>
Stack<int>[[4 5]]                              # error: element is array<int>, expected int  (the old spelling now fails)
Stack[[4 5]]                                   # infers Stack<array<int>> with ONE element -- silent surprise
Stack[xs...]                                    # spread, as in calls
sum = <T>(...s:Stack<T>):>int => ...           # inferred from arguments
# B
Stack:type = <T>[items:array<T>]
Stack<int>[[4 5]]                              # unchanged spelling
sum = <T>(...s:Stack<T>):>int => ...           # sum(4 5)
```
This is A's sharpest problem: `Stack<int>[[4 5]]` is already idiomatic in docs and in muscle memory; A would turn it into
an error and `Stack[[4 5]]` into a one-element stack of arrays.

### 11. Should be rejected
```dewy
Point:type = [x:int y:int]
f = (...p:Point) => ...        # B: error (two fields, none a container). A: error (no rest field)
# A, extra rejections
R:type = [...a:array<int> ...b:array<int>]    # one rest field only
R:type = [...a:array<int> = []]               # a rest field has no default
R:type = [...a:array<int> b:int]              # b must be keyword-only-with-default or named: b needs a default or it is required by name
R:type = [...n:int]                            # rest field must name a container
# B, extra rejections / traps
W:type = [a:array<int> b:array<int>]          # no unique field: error at (...w:W), not at the declaration
W:type = [a:array<int> n:int=0]               # qualifies, but n unreachable (see 9)
```
Reject these because positional arguments to a function already express `f(x y)`; a rest container is only meant to
collect an open-ended run.

## Grades (1-5; 5 = nothing to wish for)

| | A: rest field | B: single-field record |
|---|---|---|
| obvious | 4: mirrors `...xs:array<T>`; `Bag[1 2 3]` and `count(1 2 3)` agree | 2: why does a plain wrapper act as a rest container? hidden rule |
| discoverable | 4: `...` in the field list is greppable, hover can show it | 2: invisible; qualification is a property computed from field shape |
| concise | 5: `Bag[1 2 3]` | 3: no new form, but `Bag[[1 2 3]]` noise at every direct construction |
| safe by default | 3: `Bag[[1 2 3]]` / `Stack<int>[[4 5]]` change meaning (P2) | 3: action at distance: adding a field or default silently disqualifies (P5) |
| complete | 4: Path, Cmd, defaults, keyword fields; still no construction hook | 2: no extra settable fields, no mixed leading+rest, same hook gap |
| total | 20 | 12 |

Comparison. Python: `*args` is always a tuple; `class Bag: __init__(self,*items)` constructs by direct call but a
function cannot ask for a `Bag`, so you write `def f(*xs): b = Bag(*xs)` (A and B both beat it; Python wins only on arbitrary
conversion code in `__init__`). Swift: `T...` gives Array; a custom type uses `init(_ items: T...)` or ExpressibleByArrayLiteral, which
is the closest to A (literal-driven construction) but needs an init body, which is the missing hook. Rust: no variadics;
`vec!`-like macros or `From<[T;N]>`; Dewy is already nicer. TypeScript: `...xs: number[]` or `constructor(...items)`; non-empty via
`[T, ...T[]]`, similar to A's `NonEmpty`. Go: `...int` is a slice only; user types need an explicit wrapper call. A is at or above all five on
call-site concision; none matches Swift/Python on running code at construction.

## Problems

### A
- P1: no construction hook. Sorted list, true multiset (`dict<T int>`), polynomial normalisation, `Row` of equal width: the
  field is exactly the argument container. Needs a checked-constructor/`$build`-style hook (D11 Q4) composed with the rest field.
- P2: `Bag[[1 2 3]]` (and `Stack<int>[[4 5]]`, the documented style) changes meaning: with `Stack<int>` it errors, without it infers a
  one-element `Stack<array<int>>`. Mitigate: a diagnostic when the sole argument is an array whose element type fits the container ("did you
  mean `Stack[xs...]`?") and a rule that an unannotated rest-field literal given a single array of the rest type is an error.
- P3: positional record literal with an expected type (`let p:Path = ["/" "usr"]`) now has a variable-length form; the rule "positional literal cannot fill one of two or more fields" for anonymous records needs a statement for rest fields (named records only).
- P4: field order and `...` restrictions mirror rest params, so a field after the rest field is keyword-only: `Path["/" "usr" sep="/"]`. Destructuring `let [root parts] = p` and printing need rules (rest field prints as an array).
- P5: generic inference with an empty rest (`Bag[]` needs `Bag<int>[]`); a rest container cannot carry a default.
- New surface: new spelling in record declarations, so it needs the designer's approval.

### B
- P1 (shared): no construction hook.
- P2: exactly-one-non-default rule is implicit and fragile: adding a second required field or giving the sole field a default
  silently disqualifies the type; the error appears at every `...x:T` use, not at the edit.
- P3: extra defaulted fields cannot be set through the call, and `sep=` in the call collides with the function's own named arguments.
- P4: no mixed shape (`Path`, `Cmd`); the user splits the type or falls back to a plain parameter + wrapper.
- P5: two spellings for the same thing that disagree: `count(1 2 3)` vs `Bag[[1 2 3]]`; surprising to readers and to diagnostics; and "qualifying container" must be defined (array, set, refined array; dict?).
- Advantage: nothing new to approve.

## Pick
A: it gives one spelling for call and literal, covers Path/Cmd/defaults, and avoids hidden qualification rules; its only real cost is the `Bag[[…]]` change (P2), which a targeted diagnostic handles, and it needs David's approval as new surface.
