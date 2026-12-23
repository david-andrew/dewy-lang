# Try the compact Dewy core

This guide covers the current compiler. Build it from
the repository root with Python, a C compiler and `make` on Linux x86-64:

```sh
python3 -m tools.compiler.build --bootstrap --output /tmp/dewy-core
/tmp/dewy-core/bin/dewy-core examples/tour.dewy
```

The build directory must be new. The toolchain is standalone and does not replace
an installed Dewy compiler. A clean bootstrap currently takes about 18 seconds
on the development machine.

The [executable tour](../examples/tour.dewy) prints:

```text
Independent array: 42
Spread last: 44
Record fields: 42
Record override: 42
Dependent default: 42
Specialized callback: 42
Filtered comprehension: 44
Graphemes: 4 1
Optional match: 4
```

For day-to-day work in the checkout, `python3 -m tools.core test` builds or reuses
an up-to-date compiler and runs the focused gate. `python3 -m tools.core run
examples/tour.dewy` runs the tour with the same cached toolchain.
The explicit `/tmp/dewy-core/bin/dewy-core` commands below also work with a
standalone build.

With no file, `dewy` starts the interactive prompt (below) when standard input is a
terminal. When it is piped or redirected, `dewy` reads the whole program from it and
runs it as `<stdin>.dewy` in the current directory: `echo 'printl"hi"' | dewy`,
`dewy --release < prog.dewy`. The program has then used up its standard input.

## Coming from Python

| Python | Dewy |
| --- | --- |
| `a != b` | `a not=? b` |
| `a == b` | `a =? b` |
| `s += "x"` | `s = "{s}x"`. Collect many pieces in an array and join them, as in `[s "x"].join("")`. |
| `def f(x: int) -> int:` | `f = (x:int):>int => x + 1`. Put @ before a parameter the function changes, as in `bump = (@n:int):>void => { n += 1 }`. Put it before the argument too, as in `bump(@x)`. |
| Names such as `end`, `new` and `from_` | **end**, **new** and **from** are reserved. Choose another name, as in `let finish = 0`. |
| `None` | `let value:int? = none` gives an optional integer no value. |
| `str.find` gives −1 when absent | `let found = "abc".find("z")` gives the Missing error value. Test it with `if found is? Missing { printl"not found" }`. |
| `{}` for an empty dictionary | `let counts:dict<string int> = []` |
| Wrap a list across lines inside brackets | A line break starts a row. For one flat array, write `let xs = [1 2 \` and continue with `3 4]` on the next line. |
| `sys.argv[1]` | `main = (argv:array<string>) => printl(argv.get(1) ?? "")` reads the first user argument if present. |

`capitalize` upper-cases the first character and keeps the rest of the word: `"hELLO".capitalize` gives `"HELLO"`, where Python gives `"Hello"`.

## Coming from Go

| Go | Dewy |
| --- | --- |
| `byte(r)` keeps the low bits | `uint8(r)` must fit. To keep the low bits, write `uint8<overflow='wrap'>(r)`. |
| A `cmp` function for sorting | Pass `less` instead: `cmp(a, b) < 0` becomes `a <? b`, as in `xs.sort_with((a:int b:int) => a <? b)`. A function that gives the sign is `if a <? b -1 else if b <? a 1 else 0`. |
| `fallthrough` in a `switch` | A `match` arm never falls through. Give arms that share a body one or-pattern, as in `0x20 \| 0x09 => "space"`. |

## Coming from Rust

| Rust | Dewy |
| --- | --- |
| `usize` for an index | `addr`, the nonnegative index type, as in `at:addr<(<? xs.length)>`. |
| `a.saturating_sub(b)` | `max(a - b 0)` |
| A struct's SAFETY invariants on its fields (`head < cap`, `len <= cap`) | Field contracts that name a sibling, as in `buf:array<T? length >? 0>`, `head:addr<(<? buf.length)>` and `len:addr<(<=? buf.length)>`: every store is checked and every read knows them, so the methods need no checks. |

## Test a project

A test is an ordinary function marked `$test` on the line before it. `$expect
condition` (or `$expect condition, "message"`) states what it checks:

```dewy
add = (a:int b:int) => a+b

$test
adds_numbers = () => $expect add(20 22) =? 42

$test(cases=(1 2 -3))
adds_zero = (x:int) => $expect add(x 0) =? x, "{x} changed"

$test(cases=[[a=1 b=2] [a=(-3) b=4]])
commutes = (a:int b:int) => $expect add(a b) =? add(b a)
```

```sh
./tools/dewy test examples/paddle_tests.dewy
./tools/dewy test --release examples/paddle_tests.dewy bounce
./tools/dewy test --watch examples/paddle_tests.dewy bounce
./tools/dewy test --json examples/paddle_tests.dewy
```

A failed expectation is reported on stderr (`expectation failed`, the source line
with the condition underlined, the message, and the value of each compared
operand that is not a literal, evaluated again) and returns from the function it is in; the code after an expectation
may assume it, so `$expect value is? int64` narrows `value`. Expectations belong
in functions that give no value: the test itself, or a helper it calls. A
helper's failure returns from the helper, the test goes on, and the test fails.
`$fail "message"` always fails. An expectation the compiler refutes is a warning;
the test fails when it runs.

`cases=` runs the test once per case, named `name[index]`: each value of a tuple
or array literal is the one argument, an object literal's fields are passed by
name, and a module constant array is looped over. A test with parameters needs
cases; one without parameters cannot have them.

`test` builds the selected file with a generated entry that calls each test (per
case) in declaration order; `main` and game callbacks do not run, and windows stay
closed. Each test prints `.` when it passes and `F` when it fails. What a test prints is
collected and shown only when it fails, under `--- FAIL name[case]`, then the
counts (`1 failed, 10 passed`). The exit status is the number of failed tests (at
most 100), 101 when a test aborted (a panic, a failed `$runtime_assert` or an
`exit`), and 102 when the file does not build. `--json` prints one JSON object
per test (`test`, `status`, and for a failure its `output` and `stdout`) and a
summary. Optional words after the filename select test names containing any of
them; no tests, or no matching names, is an error. Only tests declared in the
selected file run; imported files supply code, not additional tests. Given a
directory instead, `test` runs each `.dewy` file under it with a line starting
`$test` (skipping hidden directories and `__dewycache__`), one line of marks per
file, and adds up the results. With no path, `test` tests the current directory.

The VS Code extension also provides **Dewy: Test Current File**, a release variant,
and **Run test** code lenses above each `$test`. These save open files and show
results in a task terminal; the editor's task commands can stop or rerun them.

`test --watch` reruns the selected tests when the source, an imported module or
an embedded asset changes. It waits for another edit after failed tests or a
compile error. Each run starts from fresh program state and uses the ordinary
test build, including `--release` when requested. Enter `r` to rerun manually or
`q` to quit. **Dewy: Watch Tests in Current File** starts this workflow in
a VS Code task; save edits to trigger a rerun and terminate the task to stop it.

On native hosts, each test runs in a separate child process, so a test that aborts
does not stop the others, and changes to globals stay local to that test. Linux
and macOS fork after top-level initialization. Windows starts the executable
again for each test, so top-level initialization repeats in each child (and a
test's stderr is not collected there). Filesystem and other external effects
remain shared.

Test functions are checked and compiled like any other function, and an ordinary
run or build keeps the module's own `main`. `check` checks the selected file's
tests as well as its program. The compiler repository's Python validation gate
remains `python3 -m tools.core test`.

## Run, check and build

```sh
/tmp/dewy-core/bin/dewy-core new /tmp/hello-dewy program
/tmp/dewy-core/bin/dewy-core watch /tmp/hello-dewy/main.dewy
/tmp/dewy-core/bin/dewy-core check /tmp/hello-dewy/main.dewy
/tmp/dewy-core/bin/dewy-core build /tmp/hello-dewy/main.dewy --release -o /tmp/hello
/tmp/hello
```

`watch` reruns a terminal program after edits and retries failed builds when a
missing imported file or embedded asset appears. `check` reports errors without
emitting an executable. `check`, `build`, `run` and `test` report the first error in each
function, up to five functions with type errors plus every other function's first
unproven obligation, in source order. A function that calls one with a type error has
its obligations left unreported, as they may fail only because of that error.
`build --time` reports compiler phase timings.
Development builds are the default. Ordinary builds expand tiny functions that
call no other functions, then apply one local optimization pass per function.
Read-only walks through recursive records avoid per-node copies in development
builds as well as release builds.
`watch` and the interactive prompt retain calls so definitions can be replaced.
A built program keeps the folder its source was built in as the start of its
relative paths (see "Files, paths and processes").
`--release` adds broader inlining and further loop optimization. A program may
choose its build mode and target in its main file (`$build.mode = 'release'`,
`$target = 'wasm32'`; see "Modules and games"); `--release`, `--debug` and `--target`
override the file.
Use `-g` without `--release` for native variable debugging; it preserves local
variable locations instead of running the default local optimization pass.
Types carry their Dewy spellings, and `lib/debug/dewy_gdb.py` (gdb `source`) or
`dewy_lldb.py` (lldb `command script import`) show values as `"{[value]}"`
prints them: `int` as its number, strings quoted, arrays, records, optionals,
unions and dictionaries as their literals.

`dewy-core new coin-race online` creates a playable two-player game in
`coin-race/coin-race.dewy`, with practice mode, rollback networking and invite
screens. The online template derives a safe source filename from the directory
name; keep it the same for native and web builds because it names saved data and
rooms. The arcade and story templates also derive their filenames this way for saved data;
the other templates use `main.dewy`. Run `dewy-core watch coin-race/coin-race.dewy`
to start editing. Its generated README explains web links and the optional
matchmaking service; no public server is configured by default.

`dewy-core new gold-rush arcade` creates `gold-rush/gold-rush.dewy`, a complete
collect-and-dodge game with title, pause and game-over menus, particles, sound,
increasing difficulty and a saved high score. Arrows/WASD or a gamepad move;
Escape/Start or leaving the window pauses. Its `Game` includes an explicit random
generator, allowing saved states to replay deterministically. Two included
project tests cover replay and saved-value behavior.

`dewy-core new hillside platformer` creates a complete single-file platformer:
text-defined terrain, slopes, one-way platforms, coins, camera follow and generated
art/sound. Use arrows or A/D to move, Space/W/up to jump, and down to drop through
a platform; gamepads also work. The `tick` function takes player/input values,
so movement can be checked without live input. Run `dewy-core test
hillside/main.dewy` for its two starter tests. Edit `LEVEL` to change the terrain
and `RUN`, `JUMP` or `GRAVITY` to tune its feel.

`dewy-core new orb-yard 3d` creates a first-person game with a character controller,
movable crates, ray-cast shots, glowing targets, shadows and fog. Click to capture
the mouse, use WASD/Space to walk/jump, and click to shoot; Escape releases the
mouse. It also supports gamepad sticks, A and RB/right trigger. Its included test
checks shot selection. The yard, meshes and sounds are generated in the source.

`dewy-core new bell-tower story` creates `bell-tower/bell-tower.dewy`, a visual
novel with dialogue, branching choices, typewriter text and a saved reading place.
Space/Enter/click reveals a line, then advances; choices accept clicks or number
keys. A bookmark includes the background and characters and replays the displayed
step when reopened. Edit the embedded `SCRIPT` or use an embedded text asset.
The included tests cover choices and restoring a conversation.

Native game reload keeps unrelated live state. Changed assets refresh globals
initialized from them, including through direct helper calls across modules.
Closures keep their captured state when assets used by their bodies change.
Dependency discovery cannot follow arbitrary calls through function values yet.

The [VS Code extension](../editors/vscode/README.md) supports unsaved diagnostics,
completions, hover, navigation, rename, signature help, semantic highlighting, inlay hints,
quick fixes and Format Document. It uses a bundled or installed compiler, or the one
`dewy.core.path` names: a standalone compiler executable, or the checkout's absolute
`tools/dewy` path.
With the development launcher, restarting the language server picks up compiler
source changes without changing the editor setting.
For a rejected update to an ordinary loop binding, the editor can insert `@`
at that binding's declaration when it is a supported stored-array loop with a
block body. It follows resolved bindings through nested scopes and avoids
suggesting mutable iteration over constants, temporary results or slices.
Fixed arrays display as `array<Element length=N>`; constants are marked readonly.

`python3 -m tools.core fmt file.dewy` formats declarations and indentation in
place. Add `--check` to report needed changes without writing, or pass a directory
to format its source files. `fmt -` reads Dewy from stdin and writes to stdout.
Formatting uses four spaces per nesting level and preserves line breaks, comments,
string contents and meaningful spacing such as `2x`, `f(x)` and `[1 -2 3]`.
It writes `name = (x:int64):>int64 => body`: spaces around `=`, `=>` and `+=`,
none around `:` or `:>`; an `=` that names an argument, default or field inside
parentheses or brackets (`f(scale=3)`, `[x=1]`) stays as written.
Ordinary arithmetic spacing stays as written; invalid literals and unbalanced
delimiters leave the file unchanged with an error.

### Interactive prompt

Run `tools/dewy` or `dewy-core` with no file, at a terminal, to try Dewy without
creating a source file:

```text
>>> let score = 20
>>> twice = (x) => 2x
>>> twice(score)+2
42
>>> score = 21
>>> twice(score)
42
>>> :type score
int
```

Variables, functions, types and imports persist for the session. Braces, brackets,
and quoted text may span input lines; the final expression's value is displayed.
`:type expression` checks its type without running it. `:help` lists commands,
`:quit` or Ctrl-D exits, and Ctrl-C cancels an input or interrupts running code.
Tab completes names (at the start of a line it indents).

At a terminal the whole input is editable: the arrow keys move across all its
lines, Enter runs it when it is complete and the cursor is on its last line, and
otherwise starts a new line. Alt-Enter (or Esc then Enter) always starts a new
line, as do Ctrl-Enter and Shift-Enter in terminals that tell them from Enter
(those with the kitty keyboard protocol or xterm's modifyOtherKeys), and a line
ending in `\`, which continues the line as it does in a file. Up on the first line
and Down on the last recall earlier inputs whole. Pasted text goes in as it is and
runs at Enter. The input is highlighted unless `NO_COLOR` is set.

Assignment updates an existing binding. An explicit `let` redeclaration creates
a new binding; functions already defined retain the bindings they captured.
Compile errors, panics and interrupted inputs restore both session values and
new declarations. External effects such as printed output and file writes
remain. Imported modules initialize once, in dependency order.

A decimal binding declared and written a float in the same input is a `float64`
(`let acc = 0.0; acc += dt`). One declared in an earlier input already ran as an
exact fraction, so writing it a float later is a type error; annotate it instead.

`dewy -i file.dewy` runs the file as the prompt's first input (its declarations,
top-level statements, then its `main` when it has one) and opens the prompt with
the file's declarations in scope, like `python -i`. A compile error or panic in the
file is reported and the prompt still opens; the file's own `use` and `from`
imports resolve from its directory, later inputs from the current one. The prompt
also opens when standard input is a pipe.

Terminal history lives in `~/.dewy_history`. `DEWY_REPL_HISTORY` selects another
file; an empty value disables history persistence. The prompt is currently
validated on the Linux compiler host.

## Functions and values

Arguments and array elements are separated by whitespace. Calls use adjacent
parentheses. A single delimited argument may also follow a function directly:
`total[1 2 3]` passes the array `[1 2 3]`, and `printl"hi"` and `printl'hi'`
pass the string. A function's final expression is its result; `return` exits early.
A line break between items of an array literal starts a new row. To wrap a
flat list across source lines, end each continued line with a backslash:

```dewy
let primes = [2 3 5 \
              7 11]
```

A line holding only a comment between continued lines keeps the row going.

A function declared `:>never` never returns: every path ends in `exit(...)`, a
panic or an endless loop, and a call to it ends its branch like `exit` does.
How deep calls can nest depends on the target. On native targets the main thread and each task have
an 8 MB stack (the main thread's is the system's on Linux, usually 8 MB) and each
`parallel` worker 7 MB, and the same function takes more of it on arm64 than on x86-64, so
a recursion that fits on one target can overflow on another. WebAssembly reserves
its largest frame plus 1 MiB for nested frames in linear memory. The JavaScript
engine also limits the depth of the call stack. An overflow ends the
program with `panic: stack overflow` and exit code 101 on every target.

```dewy
twice = (x) => x+x
add = (a:int b:int=2):>int => a+b
combine = (a b=a) => a+b
main = () => printl(add(twice(20)))  # 42
```

A block expresses each non-`void` value its expressions give, in order, through
nested `if`/`match` arms and loops. A collector takes them all: `[{1 2} 3]` is
`[1 2 3]`, `[if c 1]` is `[1]` or `[]`, and loop capture collects every value of
every iteration. A `Canceled` contribution leaves the enclosing function, as
`or_throw` would; it is never collected. A place for one value (an operand, an index, a condition, a
result written `:>T`) takes a block's last expression, and an earlier value
there is an error. A function without a written result may express several
values: `pair = () => { 1 2 }` or `pair = () => (1 2)` makes `[pair()]` `[1 2]`.
`:>(int64 int64)` writes such a result: parentheses group the values, and the
body must express exactly that many, in its own block. `@pair` keeps it, with the
count, in its type, `(():>(int64 int64))`, so a call through it gives that many
values too (`f = @pair; add(f)` fills both parameters). A fixed number of values
is returned in place, with no array. Several values also return as they bind:
`return (grid size)` and `return grid, size` (`,` is the parenthesized group) give
both, of any types, as `p = (grid size)` holds them, and the caller takes them apart
with `(g n) = f()`; a written result may mix types, `:>(array<int> int)`, given last
or by `return`.

`{ ... }` is a scoped block and `( ... )` an unscoped one; either may stand wherever an
expression block may. Names declared inside braces stay inside; names declared inside
parentheses are visible after them, as if declared in the enclosing block, which also drops
their owners at its end:

```dewy
(
    let width:int = 3
    let height:int = 4
)
printl(width * height)           # 12
let total = (let base:int = 10
    base + width)                # base is visible here too
```

A parenthesized group of values without declarations, `(a b)`, stays several values. A
call may be written with braces, `add{1 2}` for `add(1 2)`; that is unidiomatic.
An argument list can declare names between its values: `add(let width = 3; width 4)`
passes `3` and `4`, and `width` remains visible after the call. Declarations and
arguments run in their written order. `add{let width = 3; width 4}` keeps `width`
inside the call instead.

Declarations in unscoped `if` branches or `match` arms are also visible after the
construct. A read requires compatible types and a value on every continuing path;
a path that returns does not reach that read. For example, `if c (let q = 3) else
(let q = 4)` makes `q` available afterward. If a path supplies no value, the error
names it and suggests a scoped `{ ... }` body or declaring the binding before the
construct and assigning it on each path. Loop-body bindings keep their loop scope
when the loop may execute zero times. In an unscoped `loop true` body, a binding
can be used afterward when the existing definite-assignment analysis proves
that every exit initializes it, for example `loop true (let q = 3; break)`.

Several values work wherever the same values written out would (substitution
invariance). `(1 2)` is two values, not a container; `[1 2]` is an array, one
value. A binding holds several values (`p = (1 2)` has type `(int int)`, which
may be written, `let p:(int64 int64) = …`; `p = pair()` and `p = { 1 2 }` hold
both), a call takes them as that many positional arguments
(`add(p)`, `add(pair())` and `add(pair)`, where the bare name calls, are all
`add(1 2)`), a collector takes them all (`[p]` is `[1 2]`), and a pattern takes
them apart (`(a b) = p`). A place for one value given several is an error naming
the count, never the last value: `p + 1` and `p[0]` (write `[p][0]`) are errors.
`xs...` spreads a container into a call's positional parameters,
`add([20 22]...)`: a fixed array's length is known, and an array's must be
exactly what the parameters left take, proven or checked like an index, unless
a rest parameter takes it whole. A call
takes several values only when its function's count is static, written or
inferred from a body that expresses each value once in its own block (a call
through a function value has its type's count); overloads
see the expanded arguments. A multi-valued argument followed by more positional
arguments warns, and the editor names the parameters it fills.
Module code drops what it expresses. A body written `:>void` expresses nothing:
a value there (`xs.pop()` as a statement) is an error, so attach `;` to discard
it, `xs.pop();`, or change the result type. A result that is `void | E` expresses
`E` when it fails: as the last statement of a `:>void | E` body it is the result.
Elsewhere, unless it is propagated (`or_throw`), handled (`??`, `match`) or
discarded (`_ = f()`, `f();`), the failure is dropped with a warning naming its kinds.
A debug build also reports each failure it drops so on stderr, where it happens
(`warning: main.dewy:12: dropped Oops`), and goes on; a release build drops it silently,
and an explicit discard is silent in both. Under `$no_implicitly_ignored_errors` (part of
`$bulletproof`) such a statement is an error instead; `or_throw`, handling the failure and
`f();` stay allowed. See the [design](design/multi_expressions.md).

One parameter may omit the parentheses, bare or typed and optionally with a
result type: `x => x+1`, `line:string => line.length`,
`line:string :> int64 => line.length`, as in `apply(x => x*2 21)`, where the
lambda ends at the next argument. The name is always the parameter, even when a
type has that spelling; multiple parameters, defaults, patterns, and `@` place
parameters use the parenthesized form, `(x:int64 y:int64):>int64 => x+y`.

Unannotated string bindings retain the finite domain of all their literal
writes, including later writes, loop iterations and shared closure writes.
A conditional of literals (`if loud "loud" else "quiet"`) writes each of them.
A loop over an array literal of literals, or over a constant one
(`loop s in ['none' 'solar']`), binds each element with the domain of those literals.
A loop over a string literal or a constant holding one binds each character
with the domain of its extended grapheme clusters.
A match without `else` must cover that entire domain, even when it precedes
some writes. Shadowed bindings and private closure writes have separate domains.
A nonliteral write or writable escape conservatively widens the domain to
`string`. An annotation fixes the type: `let mode:string = "fast"` stays general.
After `if op in? ["+" "-"]`, a match inside that branch can cover the
tested string with just those two arms. Replacing `op` requires fresh evidence.
String operations and character iteration work normally. A conversion to a
literal union (including a dictionary key) rejects a known domain containing
values outside that union, and needs no check for one inside it. `members(mode)`
returns an `array<string>` containing the distinct values in an inferred finite
domain, in text order like `members(U)`;
later writes participate. Type-based `members(U)` retains its compile-time
specialization. Value domains settle after checking, so `members(mode)` cannot
supply compile-time record field names while the enclosing code is checked.

Integers follow the same rule as ranges: an unannotated `int` binding's type
covers every value written to it, so `let n = 1` then `n = 2` holds `1..2`
(the same as `1|2`). Literal writes, conditionals of literals, shared closure
writes and a `+=`/`-=` of a literal that runs at most once (in the declaring
function, outside any loop the declaration is not in) each widen the set; a
match without `else` must cover it, and a conversion to a literal union such as
`1|2|3` is proven when the set fits. Any other write (`count += 1` in a loop,
`n = m`, passing `@n`) leaves the set unbounded, which is plain `int`. Storage
stays mathematical `int` either way: `let count = 0; count += 1` and
`let value = 5; value = 300` keep ordinary integer behavior.

Inclusive integer ranges `lo..hi` with integer literal bounds (`lo <= hi`) are
also writable in type position (provisional): `let x:0..4 = 2`,
`xs:array<0..4> = [0 1 2 3 4]`, `zeros<0..4>(5)`, and `members(0..4)`. `0..4`
is the same type as `0|1|2|3|4` (an integer refined to `lo` through `hi`) and
may be combined in unions (`0..4 | 6`). Only the plain `lo..hi` form is
accepted in type position, not bracketed half-open ranges.

Types can be inferred, including generic functions. `:>` writes a result type;
use `:>void` for a function with no result. Named arguments such as `add(b=2 a=40)`
are supported. Explicit arguments evaluate in written order, then omitted
defaults in parameter order. An earlier parameter used in a default refers to
its captured value, so `combine(next())` calls `next()` once.

`...` after a parameter ends the positional run: in
`offset = (value:int ... amount:int) => value+amount`, `amount` must be named,
`offset(40 amount=2)`; a leading bare `...`, as in `(... width:int64)`, makes
every parameter keyword-only. A parameter wrapped in `<>` is position-only: it keeps its
local name, but `increment = (<value:int>) => value+1` rejects `increment(value=41)`.
These kinds apply to direct calls of declared functions.

A parameter `xs:iterable<T>` borrows a source whose `loop x in xs` yields values
of type `T`. Arrays, sets, ranges, strings (characters), dictionaries (keys),
generators, receive handles and user-defined iterators all follow their usual
loop rules. A generator keeps its cursor. You can loop over `xs` or forward it
to another iterable parameter. To index, store, capture or return its values,
collect them with `[loop x in xs x]`.

An attached `...rest:C` takes the positional arguments left by the preceding
parameters. Its type `C` can be `array<T>`, `set<T>` or `iterable<T>`.
With `...xs:iterable<T>`, a loop visits the arguments in order, including repeats.
Parameters after the rest are keyword-only. A function has at most one, with no
default; with no arguments left it is empty. The type names the container, not the
element: `...xs:int` is an error that asks for `...xs:array<int>`.

```dewy
total = (...xs:array<int>):>int => {
    let t:int = 0
    loop x in xs { t += x }
    t
}
label = (name:string ...parts:array<string> sep:string=", ") => "{name}: {parts.join(sep)}"
first = <T>(...xs:array<T>):>T => xs[0]   # proven: each call writes its arguments
distinct = (...xs:set<int>):>int => xs.length
main = () => {
    let ys = [4 5]
    printl(total(1 2 3))                # 6
    printl(total(1 ys... 3))            # 13: a spread array joins them
    printl(label("x" "a" "b" sep="-"))  # x: a-b
    printl(first(9 8))                  # 9
    printl(distinct(1 2 2 ys... 5))     # 4: as `set[1 2 2 ys... 5]`
}
```

Written arguments give an array rest parameter a fixed array of that length,
`array<T length=n>`, so indexing within it is proven, and the arguments are
passed in place, with no allocation. A spread of an array whose length is not
known (`total(ys...)`) gives an `array<T>`, which an index must prove as usual.
A rest parameter is not named in a call (`total(xs=[1])` is an error; spread the
array instead). Its arguments share one type, as an array literal's elements do: a
generic `T` given `1` and `"a"` is an error. When an overload written for the
count also fits, it is chosen over one with a rest parameter. A lambda takes no rest
parameter of its own, but one given a rest function type gathers through it:
`let count:(...xs:array<int>:>int) = (xs) => xs.length`.

A rest function's handle gathers too: `let t = @total` then `t(1 2 3)` and
`t(1 ys... 3)`, as a callback inferred from an untyped parameter does. Its function
type writes the rest parameter as a definition does, `(...xs:array<int>:>int)` or
unlabeled `(...array<int>:>int)`, and a call through it gathers the same way. A
function with a rest parameter of that container fits it; a function of a fixed list of parameters,
`(a:int b:int)`, does not. The same handle still fits the array form,
`(xs:array<int>:>int)`, which takes the array whole.

Named arguments also work through function values, returned callbacks, record
fields and array elements. An inferred function value retains its declared
parameter names. A function-type annotation supplies the names at that boundary:
`let f:(amount:int:>int) = (x) => x*2` can be called as `f(amount=21)`.
These names do not change the runtime calling convention. The callee evaluates
first, then explicit arguments in written order. Parameters named `_` accept
positional arguments only. A handle keeps its function's defaults: after
`f = (a:int b:int=2) => a+b` and `g = @f`, `g(1)` is `f(1)`, with the default
evaluated at each call. A function-type annotation states only the contract, so
a value stored under one, or chosen between two such functions, takes every
argument.

A bare function name calls the function: `seven` is `seven()` when every
parameter of `seven` has a default, and a name whose function needs arguments
is an error. `@name` is the function itself, a value that can be passed,
stored and called later. This holds for named functions, function-valued
locals and parameters, and function-valued record fields (`w.on_event` calls
it; `@w.on_event` selects it). A member applies to the result:
`names.join(", ")` joins what `names` gives, and `(@f).copy()` copies the
function itself:

```dewy
double = (x:int):>int => x*2
apply = (f:(x:int:>int) x:int):>int => f(x)
main = () => {
    let f = @double     # the function, not a call
    let g = @f          # copy a function value with `@` too
    printl(apply(@double 20)+g(1))   # 42
}
```

A function value or lambda whose parameter accepts the expected argument by an
implicit conversion stands in for it, converting on entry: `xs.sort(key=(r:int) => -r)`
sorts an `array<int64>`. A `@` parameter's type must match exactly.

`@f(args)` partially evaluates `f`: the arguments are evaluated now, and the
result is a function of the remaining parameters. Every argument group in an
ungrouped `@` chain partially evaluates (`@sum(1)(2)`); parentheses end the
chain, after which an argument group calls (`(@sum(1))(2)`). An elementwise group
is one too: `@load.(sources)` is an array of partials, one per element, with scalar
arguments repeated (`@fetch.(urls 3)`), and nothing is called; `race(@load.(sources)...)`
spreads it. A partial is a value like any other, so a comprehension collects partials too:
`[loop s in sources @load(s)]`. A parameter left to
its default must have a literal default for now. An overloaded or generic
function partially evaluates too: the arguments choose the version, as in a
call, and an annotation such as `let f:(b:int64:>int64) = @max(x)` chooses
among versions leaving different parameters open (without one, the version
leaving the fewest wins) and settles type parameters the arguments leave open.
`@text.split(" ")` saves the receiver with the arguments; built-in container
methods and methods that change their receiver are not supported yet. Inside a
generic function, a binding whose type is a type parameter stays a value even
when an instance makes it a function.

Parameters can unpack a single argument with the same patterns as `let` and
`loop`: arrays and tuple results use positions, records use field names, and
nested patterns can combine them. `((a b)) =>` is one patterned parameter, the
same as `([a b]) =>`; `(a b) =>` is two parameters.

```dewy
pair_sum = ([left right]:array<int length=2>) => left+right
score = ([damage armor]:[damage:int armor:int]) => damage-armor
make_adder = (bias:int) => (([a b]:array<int length=2>) => a+b+bias)

main = () => printl(pair_sum([20 22]))  # 42
```

The whole parameter can have a type or default, such as `([a b]=[20 22])`.
Untyped patterns infer the argument type, including when used as callbacks.
The argument evaluates once; extracted values remain independent of the
caller. The pattern's length is an obligation on entry, like an index: a
`array<int64 length=2>` parameter proves it; an `array<int64>` one needs a
proof or an explicit `$runtime_checks` opt-in. `_` discards array or tuple elements;
for records, leave unwanted fields out. Pattern bindings belong to the body,
so defaults on later parameters cannot refer to them. Pass the whole argument
positionally; other named parameters still work. Pattern names must be distinct
across the signature. Individual names can have types, such as
`([x:int64 y:float64])`; these check the extracted values inside the function,
while a type on the whole parameter guides call arguments and overloads.
Mutable `@` patterns are not supported; use a named parameter for those cases.

Module-level overload groups join function literals with `&`:

```dewy
measure = ((value:int):>int => value)
    & ((text:string):>int => text.length)
main = () => printl(measure(40)+measure("ab"))  # 42
```

Groups can be nested, and members may have different arities, defaults or generic
type parameters. They expand into ordinary function declarations, sharing the
same overload selection as repeated declarations of a function name. Selected
imports retain the whole group. When passing an overloaded function as a value,
its expected callable type selects a member. Grouping existing function values
or local closures is not yet supported; group members must be function literals
at module level. `main` must have one entry-point definition.

`$shadowable const` at module top level declares a const that inner scopes and
importing modules may shadow: there a plain `name = ...` declares a new binding
instead of being an error. The prelude is declared this way. Shadowing replaces
the whole overload family: with `max = (a:int64 b:int64 c:int64):>int64 => ...`
in a module, a bare `max(1 2)` there is an error, since none of the prelude's
`max` overloads join the module's. Members are found through their value, so
`(2.5).max(1.0)` and `xs.hash()` still reach the prelude's. To extend an
operation for your own type, use its protocol (`hash`, `length`, `__add__`, …) or a
method; a function selected by `from m import f` can be shadowed only if `m`
declared it `$shadowable`, otherwise import it under another name.

A name that starts with `__` and is declared by the library, such as `__array2` or
`__str_slice`, is the library's own: a program can neither use nor declare one, and
the error names the public spelling where there is one (`reshape(data dims...)` for
`__array2`). A protocol's name, `__add__`, is not one of these, and a `__` name the
library does not declare is the program's like any other.

```dewy
$shadowable const limit = 10
main = () => {
    limit = 3     # a new binding in this scope
    printl(limit) # 3
}
```

Use `let` to declare a local or deliberately shadow a name. Assignment updates a
visible variable; otherwise it can introduce a new variable. Assigning to a
visible const or module function that is not `$shadowable` is an error that
suggests `let`.

A typed assignment follows the same rule: `counts: dict<int int> = []` declares
`counts` when no variable of that name is visible, as `let counts: dict<int int> = []`
would, and otherwise assigns it. On an existing variable the annotation must be the
type it was declared with (a different one is an error suggesting `let`), and the
value must fit it as in any assignment.

`let x:T` without a value declares a local that has none yet: every path must
assign it before it is read, so `let x:int64` then `if c { x = 1 } else { x = 2 }` is
fine, while reading it after only one arm, after a loop that might not run, or
from a closure made before the assignment is an error. There is no zero value to
read: write `let xs:array<int64> = []` or `let n:int64 = 0`. Paths that return,
break or continue do not count. At module level, `let config:Config` without a
value must be given one by the top-level statements or by `main` before any
read, including reads in the functions `main` calls (or takes a handle to)
before the assignment; a function `main` calls may make the assignment.

`const` initializes a binding once each time its declaration runs. Its initializer
may call ordinary runtime code. Reading it again retains that value, including
independent array/record snapshots; an unused initializer still runs. You cannot
reassign the binding, change its fields or elements, or pass it as an `@` argument.
An unconditional top-level `$runtime_assert` can establish a bound on a
`const` for functions reached after that assertion. For example, after
`$runtime_assert items.length >? 0`, such a function may use a constant
array's `items.length` as a divisor. A function that initialization can call
before the assertion must prove the bound at that earlier point as well.

Make a mutable copy with `let` when needed:

```dewy
let values = [20 22]
const saved = values
values[0] = 99
let editable = saved
editable[0] = 0
printl(saved) # [20 22]
```

`const view = @route` (`@xs`, `@boxes[0]`, `@r.a`) is a read-only view of the
stored value: writing the route's variable while the view is still to be used
(later in the function, or again around a loop begun after the view) is an
error at the write. Write after the view's last use, or use `.copy`.

Constant expressions can also supply fixed-array lengths and `$assert`
conditions. In these contexts ordinary checked functions execute at compile
time, including recursion, local mutation, loops, records, arrays, strings,
and error values. A demanded module constant is materialized as a value:
its table-generation code does not run again at startup. A `const` initializer
otherwise retains its ordinary runtime behavior. Explicit `let` shadowing
remains available.

Parameters have
value semantics. Release builds can avoid a redundant entry copy when a
parameter is only read; this needs no annotation and preserves independent
values. Use `@` in both a parameter and its call to change the caller:

```dewy
bump = (@value:int64):>void => { value += 1 }
main = () => { let value:int64 = 41 bump(@value) printl(value) }
```

References can name a field or array element: `bump(@point.x)`,
`bump(@values[i])` or `bump(@points[i].x)`. An index expression evaluates once;
other copies of the record or array retain their independent values. `@value`
for a parameter without `@` is an error (`@f` of a function is its handle).

Closures capture snapshots of enclosing locals; later changes to the enclosing
locals do not change those snapshots. A closure that changes a local must
capture it explicitly: `$capture name` makes it the closure's own private state,
kept between calls, and `$capture @name` shares the enclosing binding. Changing
an implicitly captured local is an error naming both fixes. Copying a closure
copies its current private state:

```dewy
make_counter = () => {
    let count = 0
    return ($capture count) => { count += 1; count }
}
main = () => {
    let a = make_counter()
    let b = @a
    printl(a()) # 1
    printl(b()) # 1
    printl(a()) # 2
}
```

A lambda bound directly to a local name can call itself, including when it
declares type parameters. Write a result type for a recursive lambda that returns a value.
For a non-generic lambda, a function type on its binding can supply that result.

Use `$capture @name` in the parameter list to share an enclosing local binding:

```dewy
main = () => {
    let count = 0
    let next = ($capture @count) => { count += 1; count }
    let other = @next
    printl(next()) # 1
    printl(other()) # 2
    printl(count) # 2
}
```

Captures can appear anywhere among ordinary parameters. `$capture` applies to
the following binding: `$capture name` takes a private snapshot and
`$capture @name` shares the enclosing binding. Both are bound when the closure
is created, so neither takes an argument when called:

```dewy
main = () => {
    let count = 0
    let update = (step:int64 $capture @count extra:int64) => {
        count += step + extra
    }
    update(2 3) # changes the enclosing count by 5
}
```

Each explicit capture names an enclosing local; capture and parameter names
must be distinct. Other referenced locals become private, read-only snapshots.
Shared locals remain alive after the enclosing
call returns, and copies retain that deliberate sharing. A mutable parameter
or loop element place cannot escape through a shared capture; copy its value
into a local first. A shared local may hold functions, but storing a closure
that shares it (directly, inside another value or closure, or through a
function that could do so) back into it is rejected: the two would never be
freed. Module globals retain their module-wide identity.

Inside a method, a closure reads the object's members as a snapshot and
changes one only through an explicit capture of that member:
`let hit = ($capture @hits) => { hits += 1 }` changes the object's `hits`,
while writing a member it did not capture is an error naming the fix. Such a
closure holds the caller's object, so it stays in the method: it is bound with
`let` and called there (`@hit` and returning it are errors).

Ordinary callback parameters receive independent values. To advance a caller's
counter, accept `@counter` and pass `@counter`, just as for other mutable values.
Records and collections containing closures also preserve independent copies.
Value-returning getters, including dictionary lookups, return independent
closures too. Calling `counters[key]()` advances that returned copy. To advance
the stored value, pass `@counters[key]` to a function with an `@` callback
parameter. Explicit shared captures retain their sharing through either path.
Calling a callable saved under `const` uses a temporary copy of its private
state; explicit shared captures still refer to their shared bindings. Captured
`const` locals remain read-only inside the closure.

A closure captures its environment by value: it holds a copy, made when the
closure is, and never sees a later change to what it copied. An interpreter
written in Dewy meets the same rule in its own data: an environment record that
holds its parent environment holds a copy of it, so a function value built over
it never sees a `define` made afterwards, including the function's own (its
recursion). Keep the environments as frames in one array and refer to a frame,
and to its parent, by index (`Frame:type = [vars:dict<string Value> parent:int64]`);
a lookup walks the parent indices through that array.

A binary operator with its right operand can be used as a function:
`(* 2)` doubles its input, `(<? limit)` compares it, and `(.x)` reads a field.
Normal precedence applies: `(* 2 + 2)` means `x => x * 2 + 2`.
These functions use ordinary private captures and evaluate their bodies when
called.

Function types are grouped with parentheses: `f:(int:>int)`,
`report:(array<int> :>void)`. One parameter takes no parentheses of its own,
labeled or not: `(int:>int)`, `(x:int:>int)`, `(@x:int:>void)`. No parameters or
several do: `(():>int)`, `((int string):>int)`, `((x:int y:string):>int)`, since
`(int string)` alone is several values. A label lets a call name the argument. An
attached `...xs:C` is a rest parameter, as in a definition: `(...xs:array<int>:>int)`,
`((sep:string ...parts:array<string>):>string)`; a function type has at most one.

Inside the parentheses `:>` binds loosest, then `:`, then `|` and `&`, so
`(x:A|B:>C|D)` takes one `A|B` named `x` and gives `C|D`. Anything else takes its
own group: an optional or a union of function types, `(int:>int)?`,
`(int:>int)|string`, and a function type that is a parameter or a result,
`((int:>int):>int)`, `(int:>(int:>int))`. `:>` does not chain, and an annotation
needs the group: `f:int:>int` is an error. A group works wherever a type does,
including a record field (`[run:(int:>int)]`), a type argument
(`dict<string (int:>int)>`) and an alias (`Unary:type = (int:>int)`,
`Endo:type = <T>(T:>T)`).

`<>` is `()` with the inside constrained to be types, so `<int:>int>` and
`(x:int:>int)` are the same function types as their parenthesized spellings.
`int<(>=? 0)>` is something else: a refinement, a condition in a type's arguments.

A function's handle also fits
a function type whose parameters it accepts and whose result accepts its result:
`@f` with `f = (x:int64|string):>uint64?` fits `(x:int64:>uint64?|E)` (through a
wrapper; refined and `@` parameters still need an exact match). A function value
held in a variable adapts the same way (`apply(@h)`, `let g:(x:int64:>int64) = @wide`). An inferred `@fn` handle
names the visible family, so a module's own function shadows the prelude's;
multiple concrete overloads still require a callable type. Pass them to a typed callback
parameter or give a local a function type,
for example `let twice:(value:int:>int) = (* 2)`. A module declaration such
as `twice = (* 2)` can infer its parameter type at calls, like other functions.
Operators with prefix meanings keep those meanings: `(-1)` is a negative value.

Pipes call a callable expression: `x |> @f` is `f(x)` and chains left to right
(`3 |> @square |> @inc`), while `@f <| x` chains right to left
(`@inc <| @square <| 3`). The callable side is an ordinary expression, so a named
function is written `@name`, and a function literal or a function-valued binding
pipes as written. Pipes bind more loosely than `=>` and arithmetic.

A parenthesized group of two or more values, or one that names an argument, is
the call's arguments: `(a b c) |> f` is `f(a b c)`, and
`(x base=8) |> as_digits` is `as_digits(x base=8)`, as is
`as_digits <| (x base=8)`. The group may spread (`(xs... 9) |> f`) and name
arguments in any order. One value in parentheses stays one value (`(x) |> f` is
`f(x)`), and a list or array is a single argument (`[1 2 3] |> f`). A group that
names arguments must be the pipe's whole operand: in `w => (w base=8) |> f` the
pipe takes the function, so write `w => ((w base=8) |> f)`. Function literals
take their parameter types from the group's items as from a direct call:
`(4 2) |> ((a b) => a * 10 + b)`.

Function signatures can bound direct place effects with `reads<place>`,
`mutates<place>`, and `no_effects`:

```dewy
read = (@x:int64):>int64 & reads<x> => x
write = (@x:int64 value:int64):>void & mutates<x> => { x = value }
quiet = (x:int32):>int64 & no_effects => x*2     # an `int` result could allocate


```

A positive row is a closed upper bound, and it is the contract callers see: a
caller is checked against what the callee declares, not the narrower row its body
would infer, so a `reads<y>` or `no mutates<Filesystem>` caller of a function
declared `mutates<...>` on that place is rejected even if the body only reads.
Negative-only rows bound nothing from above; their callers see the inferred row.
Field permissions such as
`mutates<pair.left>` cover that field and its descendants, not a sibling or
replacement of the parent. Calls translate permissions by argument position and
actual place, including through recursive helpers. Private scalar locals and
value parameters do not export place effects. Existing disjointness rules for
mutable arguments still apply. Omitted rows are inferred when a checked contract
needs them; an unannotated or external function is never assumed pure.

Callable types retain rows through variables, containers, results and checked
conversions. Parameters are contravariant and results covariant. Omitted callback
rows are inferred on demand; reassignment joins every possible source, including
later assignments. Losing provenance or exceeding the bounded analysis keeps
behavior unknown. Recovering a forgotten guarantee requires another checked conversion; an
unconstrained callback parameter alone cannot establish one.

Row parameters have kind `Effect`, separate from value types. Aliases can mix
type and row binders and preserve them across imports:

```dewy
Action:type = <E:Effect>(x:int64:>int64 & E)
apply = <E:Effect>(f:Action<E> x:int64):>int64 & E => f(x)
```

`E` carries only the nonlocal remainder. Callback-place permissions remain
explicit: `mutates<x>` on a callback can become `mutates<y>` when invoked with
`@y`, but cannot be inferred into `E`. Negative-only rows such as
`no mutates<Filesystem>` remain open while excluding the named nominal resource.
`allocates` is bare; `allocates<Resource>` is invalid. `blocks` is inferred and
only ever excluded: `& no blocks` rejects I/O and any operation the inventory
cannot classify (waits, sleeps, foreign calls). In a row `no` reaches to the next
`&`, so `& no allocates & no blocks` excludes both.

`panics` is inferred the same way: a function may panic when its body keeps a
runtime check (an unproven obligation in a `$runtime_checks` or `$prototype`
scope), panics explicitly (`panic`, `$runtime_assert`), or calls or
takes a handle to a function that may panic. A scope without runtime checks
(the default, also `$runtime_checks = false` and `$no_hidden_costs`) cannot call such code: the
error names the chain to the panic and offers both repairs, proving what the
callee checks first or opting in with `$runtime_checks`. Within one module,
explicit handling is local as described below; callers in other modules must
prove the obligation or opt in.
After an array access completes its runtime bounds check, later accesses to
those same captured values can use the successful check's bounds. This also
holds inside a later `$runtime_checks=false` block. The first check remains a
possible panic; replacing or resizing the array, or changing the index, does
not transfer its bounds to the new values. A check on only one branch or in a
possibly empty loop supplies no fact after the join.

A filter that emits its iteration variable unchanged, such as
`[loop id in ids if id not=? removed id]`, keeps the input element's refinement.

Nested comprehensions that append one equal-length row per input row retain
that positional length relationship, including through cell writes. So does a
table of rows over one range, Python's `[[0]*(m+1) for _ in range(n+1)]`:
`[loop i in [0..a.length] [loop j in [0..b.length] 0]]` has rows of
`b.length + 1` entries. Changing
a row's length invalidates it. Small constructor helpers retain array-field
lengths proved across their returns, including lengths derived from arguments;
these facts can satisfy checked length contracts at a caller. An unconstrained
record parameter still needs its own guard or contract.

Index proofs retain nested array lengths through element writes in branches
and loops. A scan starting at zero and advancing by one while below an
unchanged array length retains its inclusive upper bound after the loop,
including when the array parameter is first read by the condition. This
permits insertion at the resulting position; an element read still requires
a strict upper bound. A checked helper that preserves or grows an array's length can
preserve a caller's guarded index; an append helper's returned index can be
proven below the array's post-call length. Every return must establish the
relation. If a local holds a single function, as in `let h=@read`, a call through
`h` also retains the function’s proven result bounds and its relation to an
argument it returns unchanged. Replacing or shrinking the array, an unknown callback, and pending
return cleanup still invalidate facts they could falsify. A call that runs a
callback written in the call or named with `@f` (`map`, `filter`, `sorted(key=...)`,
or a program's own function taking one) changes only what the callee and that
callback write, so facts about other `@` places survive a write-free callback.
A callback that only reads values it captures by copy (`key=(i) => rank[i]`)
writes nothing; one that changes a capture does not count as write-free.
Module `const` values,
including their lengths and guarded elements, retain facts across calls.
A scalar search result can also retain its strict upper bound against a
module array's exit length when every return proves it; later replacement or
shrinking and pending cleanup do not inherit that relation. Reviewed library
operations such as `int(text)` that write no caller storage preserve a mutable
cursor's bounds across the call.
For a dictionary with non-optional values and builtin keys, a successful
`d.get(k)` supplies membership in that evaluated dictionary, and a successful
`xs.get(i)` supplies `0 <=? i <? xs.length`. Success is a test against `none`
or equality with a value: `if d.get(k) =? "x" {d[k]}`. A later change
to the dictionary or key does not inherit that evidence. Common fields of an
immutable tagged value retain key identity through a compound dictionary update.
An inline `sorted(key=...)` callback over a dictionary's keys retains membership
in a captured, read-only snapshot of that same dictionary. A different or
changed dictionary, an added nonkey, and mutable captures supply no such fact.
Immutable literal tables supply key membership and element-field bounds;
`text.lines` is nonempty when `text` is nonempty. Read-only array-loop elements
keep guarded field facts across unrelated calls. A successful integer narrowing
preserves the converted value, including a helper's count-to-result-length
relation; its original narrowing check can still make the helper panic.
A saved conjunction can retain its captured guard's bounds, and symbolic
`max(lo min(hi value))` retains both bounds when `lo <=? hi` is known.
Integer-to-float conversions use the integer bounds known at that conversion,
and a float-to-integer conversion keeps the range the float's guards establish
(after `if 0.0 <=? x <=? 9.0`, `int(x)` indexes ten elements). An early exit
on a conjunction leaves its refutation: after `if n <? 0 and q =? 0 return`, a
later `q =? 0` gives `n >=? 0`, and `q ^ n` on a rational needs exactly this.
A wide integer result guarded between a fixed-width type's `.min` and `.max`
can be stored in that type. Halving an exact sum or difference of `int64`
values retains its finite bounds through a local variable, including endpoint
values and negative floor rounding.
A sorted copy has its input value's length and retains bounds shared by all
known input elements, including record fields, or by every element (a
comprehension's, `[loop i in [0..n) i].sorted(key=f)` holds numbers in `0..n-1`'s
interval, each below `n`). An element callback written in the call
(`map`, `filter`, `sorted`, `sort`, `min_by`, `max_by`, `group_by`) is given only
the receiver's elements, so `[loop i in [0..n) i].sorted(key=(i) => -rank[i])` needs no guard
when `rank.length` is `n`; the element `min_by` or `max_by` returns is one of the
receiver's, so what holds of every element holds of it. Sorting or reversing in place
retains those bounds for builtin values, and the array's length, an `@` parameter's
too when the `key=` or comparison function writes nothing. Finite element inventories also retain
scalar relations established for every entry, such as an index being below
another array's length. A write to a known position in a short `fill` retains
facts about its untouched entries. Element writes, unknown mutations and copy
hooks discard evidence they can change. `xs.push(xs.pop())`,
`xs.push(xs.pop(i))` with a literal or named index, and `xs.insert(xs.pop() i)`
keep `xs.length`, in loops too. A loop that resizes an array keeps each bound its
length had on entry that the body respects: after `if xs.is_empty return`,
`loop xs.length >? 1 { xs.pop(); }` leaves `xs[0]`, and a loop that only pushes,
however often (`if keep(v) xs.push(v)`), keeps a nonempty array nonempty. Rows pushed in a loop into an array that was
empty before it and is only pushed there all have one length when every push has it
(`if cells.length not=? header.length continue` then `rows.push(cells)`), a length
the loop does not change. `text.chars` has `text.length`
elements. Iterating over the text directly gives the same count, including
when the text or the resulting array is a constant. A comprehension collecting the same number of values for every element,
`[loop x in xs {1.0 x x^2}]`, has that many times `xs.length`. A method called
on a dictionary entry (`accounts[name].withdraw(n) or_throw`) changes that entry
only: the dictionary keeps its guarded keys. Search bounds survive a fallback when both cases establish them:
`xs.index_of(x) ?? -1` is below `xs.length`, so a nonnegative guard makes it
an index. For ASCII text without carriage returns, a successful text search is at
most `text.length - part.length`, so a nonempty part proves a valid index. This
also holds in constant text whose Unicode scalars each form a separate
grapheme, or when the literal bytes of the text and part rule out a match starting
past the last allowed grapheme boundary. Other searches retain the inclusive
bound `text.length`.
An explicit `panic`, a `$runtime_assert`, or a check opted into with
`$runtime_checks` or `$prototype` is its module's own handling: it makes its
function (and the module's functions that call it) panic only for callers in
other modules. The module's own callers need no additional opt-in; the check
still runs. This includes calls to panicking dependencies inside the opted-in
scope: the dependency itself keeps its effect, a direct call without opt-in
still fails, and callers from other modules still see `panics`. A caller in another
module needs no opt-in when its facts at the call give every check the function
makes on its arguments: with `head = (p:array<int64>):>int64 => p[0]` under
`$runtime_checks`, `if xs.length >? 0 {head(xs)}` cannot panic. A check under a
branch counts as needed on every call, and a function that may also panic another
way (an explicit `panic`, or a call that may) still needs the opt-in.
`$assume_local_asserts=false` in a module, function or block
makes its checks and explicit panics panic for every caller.
`& no panics` forbids it outright, whatever the scope, local asserts included. When the
program uses a function that may panic as a value, a function value of that kind that such a
function runs needs `& no panics` in its own type (`g:(():>void & no panics)`). A library function's
precondition is the caller's obligation where the library states it: `xs.first`
and `xs.last`, along with `xs.min_by(key)` and `xs.max_by(key)`, take an array
with `length >? 0`, as do `min(xs)`, `max(xs)` and `mean(xs)` of an array (of an N-D array `m`,
`size(m) >? 0`), a set's `s.pop`
and a heap's `h.pop`, `h.peek` and `h.peek_priority`. The key functions retain their own effects.
`sum(xs)` of an integer array, of any width, is an exact `int`, so it never overflows and
has nothing to prove (`[9223372036854775807 1]` sums to 9223372036854775808, and
`uint8` bytes count past 255). Storing it in a fixed-width integer needs the usual proof:
the elements' bounds times the length's (a literal's elements one by one, a
comprehension's values, a fill) bound the sum, so `let total:int64 = sum(bytes)` of an
`array<uint8>` proves, while the sum of an unbounded `array<int64>` parameter does not fit
an `int64` without a guard or `$runtime_checks`.
Records with an `__add__` add with it from the first element on, and no elements give the
record's zero value; when a field's contract leaves the record none, `sum(xs)` needs
`length >? 0` as `min(xs)` does.
`product(xs)` multiplies the elements of any number array (`product([2 3 4])` is 24, and an
empty array gives 1). An integer array's product, of any width, is an exact `int`, so it
never overflows and has nothing to prove.
A rational `a.divmod(b)` needs `b not=? 0`, as `a // b` does. `xs.swap(i j)` and
`xs.insert(value i)` need their positions in bounds, and `text.find(part start)`
needs `0 <=? start <=? text.length`, so a guarded call cannot panic. `d[k]`, `d[k] += 1` and `d.pop(k)` need the key present, proven by a
guard (`if k in? d`) or an earlier store into `d[k]` with no other change of
`d` between (changing entries in place, `d[j] += 1` or `d[j].push(x)`, keeps the
keys, in loops too); a nested dictionary's key is proven the same way through its
entry (`if m not in? d[p] d[p][m] = 0` before `d[p][m] += 1`), while neither `d`
nor that entry changes otherwise. A guard on a computed key such as
`keys[i % keys.length] in? d` covers a repeated read of that key while its inputs
are unchanged, even when a later loop updates `i`. These rules also apply to a dictionary lent by
`@(m.lock())` and to a helper taking it by `@`, while the guard is held; `d.get(k)` and `d.pop(k default=v)` take a missing key as a value.
Keys with builtin equality and hashing selected or iterated from `d.keys.values`
or `d.keys.sorted` remain members of that dictionary snapshot, and of `d` while
only its entries change (`loop k in d.keys.values d[k] += 1`). Copying, slicing, sorting or reversing
the key array preserves this fact; replacing its elements or otherwise changing the
dictionary can require a new membership guard. A dictionary built by a comprehension
that makes one entry keyed by the loop's element on every iteration, `[loop p in people p -> 0]`,
has every element of that `people` value as a key (with no filter, `break` or `continue`),
including each name of a `const` table it walks. If those keys cover the finite key
type, any member of that type can index the dictionary, including a key narrowed
by `is?`. The dictionary keeps its keys while later stores or
`insert_if_absent` only add keys, also after loops that only change entries. Keyed by one
field of the element instead, `[loop p in people p.name -> 0]`, it has that field of each
element of `people` as a key, so `loop p in people` can index `d[p.name]`. The entries of
a dictionary whose value type
is refined (`dict<string Slot>`) keep that contract when read, as array elements do.
So does a loop over an array that ends each iteration with its element a key and
removes none (no `break`), `loop name in [white black] { if name not in? d d[name] = 0 }`
(Python's `setdefault` over a few names): after it, `d[white]` needs no guard.
`pool[h]`, `pool[h] = x` and `pool[h].field += x` need `pool.has(h)`, proven by
`h = pool.add(x)` or a guard (`if pool.has(h)`, or `if h in? pool`) with nothing since that may have
removed `h`: stores, updates and loops that do not remove keep it, and so does
`pool.remove(g)` when `g` and `h` both came from `add` on this pool, one while the
other was in; `pool.get(h)` takes a missing handle as a value.
Any container states handle validity the same way: `h in? c` means `c`'s
`contains(c h)` (a pure function of the two values), and a membership
refinement carries it. `b:Body<(in? w)>` on a parameter requires it of the caller
and gives the callee `contains`'s body as facts; `:>Body<(in? w)>` on a result
establishes it after the call (for a `@w`, in `w`'s final value), and the callee's
return is proven by that body too (`Key[0]` is in `b` once `b.xs.length >? 0`). On an
optional or union arm, `:>Key<(in? b)> | none`, it holds once a test (`k isnt? none`)
picks the arm; a parameter's arm, `a:Body<(in? w)> | Ground`, is required of a call's
argument for that arm and holds in the callee once `a is? Body` (or `isnt? Body`) picks
it. A union argument holding either arm, `previous:physics.Anchor` (`Body | Ground`),
needs it of its payload only where its tag is `Body`. A helper with no result contract that returns such a call's result, `let b =
scene.world.add_box(...)`, then only calls that keep the world's bodies, gives its
caller the membership too. A generic `contains` serves every instance a contract names. On a record
field, `Level:type = [world:World player:Body<(in? world)>]`, it is a promise kept after
every change of `world`: the constructor checks it, a read of `level.player` gives it, and
a call changing `@level.world` alone must leave it holding, so one that may remove the
player is an error at that call. A call keeps the
caller's memberships when its callee, read from its body, cannot remove them (it
only adds, changes items, writes other fields, or passes a callback that writes
nothing, `w.events.retain((c) => c.a.h not=? b.h)`); a removal keeps every member
provably different from the removed one (each `add` result is fresh, also through a
helper that returns one, and a handle tested to differ, `if e not=? level.player`), and
anything else forgets. A container of the program's own gets the same from its functions'
bodies: an `add` that writes the slot table `contains` reads keeps every member when it
reuses a slot only after testing it free (`not g.slots[slot].live`) and writes it in that
branch, and gives a fresh member; a `drop(n)` keeps every member in another slot. A write
in the program's own code to a field `contains` reads (`g.slots[n.slot].live = false`)
forgets the container's memberships. A library function taking only
plain values (`polygon(points color)`, `w.bodies_at(p)`, `printl`) cannot reach the
program's places, so it keeps memberships on a global world, and so does a function of the
program's given only values whose body writes none of the program's places
(`nearest_rock(g.field at)`). A loop keeps a
membership held on entry, of a handle carried from one pass to the next (`previous =
plank`, also into a union first holding the other arm, `let previous:physics.Anchor =
physics.ground`, or an optional first none, `let best:Entity | none = none`) or of one a
removal of another handle leaves, when every pass of its body
keeps it. Where paths join, a handle that is a member on each path stays one (`if d <? best_d
{ best = r }`, `current = fs.rotate(r current)` on one path), and `?? return` leaves the
payload with its membership. A `contains` may read its handle's slot in records
(`g.slots[n.slot].gen =? n.gen and g.slots[n.slot].live`). A `contains` whose body is one membership of its fields,
`contains = (w:World b:Body):>bool => b.h in? w.bodies`, is that membership. An
unproven one is an error naming the handle and the container; under `$runtime_checks`
it is checked when it runs by calling `contains`, and a refuted one (`` `b` is no
longer in `w` ``) stays an error.
A stepped range's nonzero step is the caller's obligation too, as a divisor is,
in a slice (`xs[a,b..]`, `m[a,b..c ..]`) and an open counter (`[a,b..]`) as in a loop.
A literal can rule a failure out: a power with a literal exponent `>=? 0` and a
rational with a literal nonzero denominator cannot panic. Running out of memory or GPU capacity
(buffer room, texture slots, or driver allocation), a GPU lacking an operation a
compute function uses, and a system that gives no random bytes are environmental failures:
each reports the failure and exits with status 1, and none is a `panics` effect. The editor's hover
shows `& panics` on a function that may panic, and `dewy check --obligations`
lists each library call that may panic where runtime checks are allowed.

The implementation-cost inventory supports fixed-width scalar work
(including shifts), inline scalar records and unions of them (`:>(int64 | Oops) &
no_effects`; the parentheses are required), bare handles, capture-free lambdas,
read-only array parameter borrowing, length/capacity inspection and scalar array
iteration, fixed arrays of such values (literals built in place, literal constant
tables), counted loops over word ranges, and element reads and stores whose index
is proven in bounds (a constant into a fixed array, or the function's own facts:
`loop i in [0..16)`, a guard on `xs.length`). An unproven index is a possible
failure. Reading a mutable parameter's elements reads that formal. Text and
`int` values are immutable shares: reading, binding, passing and returning them
(alone, in arrays, or in records and unions of them) costs nothing. Text length,
comparisons and prefix tests read; interpolation, `trim`, `split`, `join`,
`replace`, case changes, `find` and `+ - *` on an `int` allocate. String indexing
and slicing, narrowing an `int` to a fixed width, converting a float to an
integer, shifting an `int` by a signed count and a stepped range, may fail unless the
function's facts prove them; `fmt` with a pattern known only when running may
fail with a `ParseError`. Library bodies receive the same analysis as user functions. Intrinsic
costs use resolved compiler identities. Dynamic growth, formatting, managed
copies, closure construction and recursive boxes retain allocation costs;
unknown storage conditions remain conservative. Defaults, defers and known drop
hooks contribute effects even on early exits. Allocation diagnostics preserve
the transitive allocating operation as a witness.

An allocation permission alone does not certify absence of failure or other
unproved costs. Declarations and inferred callback conversions are verified after
helper discovery, including unreachable checked declarations. Lowering checks
introduced intrinsic costs against demanded summaries. Broader storage proofs,
unsupported lifecycle facilities and the public strict profile remain
unimplemented.

`int` is the mathematical integer type, distinct from `int64` in signatures,
containers and generic arguments. Unannotated integer literals default to `int`.
Arithmetic is arbitrary precision: results grow as needed. `int` has no `.min`
or `.max` members.

Explicit `int8` through `int64` and `uint8` through `uint64` have exact
arithmetic; their widths describe storage. Plain `int64` arithmetic yields `int`,
including negation, `abs`, floor division, remainder, powers and shifts.
An unannotated arithmetic local therefore stays `int`: `let total = a+b` does
not require the sum to fit `int64`, even when both operands are `int64`.
Narrower arithmetic binds the same way: `let r = u * 2` with `u:uint8` is an
`int` in 0..510, stored in a machine word.
Only narrowing into a fixed-width binding, field, element, parameter or return
requires a fit proof. Constant expressions can supply that proof even when an
intermediate exceeds the destination, such as
`let x:int64 = 4611686018427387904 * 2 - 1`. A proven fit costs nothing;
otherwise a runtime check requires an opt-in. `$runtime_checks=false` and
`$no_hidden_costs` reject an
unproven narrowing and offer three fixes: widen the destination to `int`, state
the domain as a refinement (or prove it with a guard), or choose
`overflow='wrap'|'saturate'`. `$runtime_checks` permits the check except under
`$no_hidden_costs`.

When their bounds are proven, nonescaping `int` locals can stay in machine
registers. Fixed-width expressions consumed
immediately by another operation or narrowing can use statically sized multiword
intermediates without allocating a big integer. A result that needs arbitrary
precision uses `int`'s bigint path; `$no_hidden_costs` reports that possible
allocation rather than introducing a fit obligation at the arithmetic.

An exact `int` counter initialized to zero can be stored in `int64` when it
counts at most once per element of a text, array or dictionary. A run counter
may reset to zero or one. A larger bounded step also fits when its maximum
times the collection's maximum length fits in `int64`. A total of nonnegative
steps can also fit when each update checks the proposed sum against an
`int64` limit and resets the total on overflow. A decoder that removes a nonempty
prefix on each update can bound its total by the number of bytes consumed.
After a two-dimensional allocation succeeds, the product of its evaluated
nonnegative dimensions fits in `int64`, including the last value of
`[1..n*n]` after `fill(0 n n)`.

By default, the counter-progress axiom assumes additive updates of 64-bit
counters and accumulators by a bounded machine-word amount cannot overflow.
An unsigned one counting down, `n -= 1`, still needs proof that it stays at or above 0.
A guard keeps its comparison across a lossless integer conversion. For example,
with `r:uint64` and `b:uint8`, `if b <=? r { r -= b as uint64 }` proves the subtraction fits.
The two-argument integer `min` is at most either argument, so `r -= min(r 9)`
also fits. The corresponding `max` is at least either argument.
A bounded mathematical increment, such as `value and 65535`, `i%7+1` or `xs.length-1` (also through immutable locals), also qualifies.
An entry read back from its own key counts too: `counts[w] = (counts.get(w) ?? 0) + 1`, when the
default and the increment are both bounded (another key, another dictionary or an unbounded
increment still needs proof).
`Atomic<int64>.add` also uses this axiom for literal or bounded increments and
immutable scalar parameters. Loading the counter as its own increment still
needs proof; `$no_assumed_bounds` keeps the atomic overflow obligation.
A drop hook, which must not fail, can count this way: `let drops = atomic(0)` and
`drops.add(1);` in the hook.
It does not cover 32-bit or narrower storage, multiplication, or a wider exact
increment. `$no_assumed_bounds` disables this axiom and the array-length bound
(at most the target's `addr` range: 2^48 native, 2^32 WebAssembly) in its scope, requiring ordinary proofs or explicitly
allowed runtime checks.

For fixed-width arithmetic that does not yield `int`, an expression whose
required width cannot be bounded by facts is a compile error. For a left shift
or power, guard the count/exponent, compute in explicit `int`, or choose an
overflow policy type. Plain `int64` shifts and powers can use arbitrary precision
when their count or exponent is not statically bounded. A bounded expression uses
statically sized words even when its intermediate exceeds the eventual store. Floating types are `float32` and `float64`; text is `string`. Byte literals spell a single `uint8` (`b'a'`) or an `array<uint8>` (`b"..."`), and `bytes as string ?? ""` decodes UTF-8 with a fallback (see **Loops, text and optional values** below). The
implementation's short names (`i64`, `u8`, `f64`, `str`, `byte`) are rejected. Literals in an explicit
numeric context must fit that type exactly. A call parameter supplies that context
to `if` and `match` branch values, just as a binding annotation does. In `=?`
and `not=?`, array, record and dictionary literals take their element or field
types from the typed operand on either side. Mixed `int`/fixed-width arithmetic
uses `int`; a literal beside a fixed-width operand can take that operand's type,
without making an `int64` arithmetic result narrow.
Fixed-width arithmetic is exact when observed: `uint64(2) - uint64(34)` prints
`-32`, `int8(127) + 100` prints `227`, and a later fixed-width store checks
whether the value fits. Comparisons are exact across signs too: `u <? s` with
`u:uint64` and `s:int64` is false for a negative `s`, and needs no proof.
Implicit conversions involving `int` preserve the value; narrowing an `int` to a
fixed width is the same proven conversion as a narrowing between fixed widths
(below), an `int` index's being its bounds check (a known constant failure is a
compile error). `as` and type calls use those same checks. Float-to-integer conversions (`int(f)`, `int64(f)`, `f as uint8`)
truncate toward zero and keep the value: NaN, an infinity or a value outside the
target's range fails and never saturates, so the value lying in range (finite, for `int`) is
an obligation like a narrowing's, proven by comparisons that hold only for numbers
(`if 0.0 <=? x and x <? 256.0`, on a local or a local's field, `mouse.x`, and through arithmetic on it; `$finite_floats` makes every float finite), an error
where unproven (a constant one always is), or a check (`the float is above the int64 range`) where the scope allows one;
exact decimal and fraction conversions to integers also truncate toward zero,
without rounding through a float. `int`-to-float retains the usual rounding. Conversions keep the value:
a narrowing between fixed widths or from `int`, explicit (`uint64(x)`, `x as uint8`) or implicit
(`let n:uint64 = xs.length`, `let b:int8 = w` after `if -128 <=? w <=? 127`, a
`uint64` index or slice bound, an argument or result), is a proven conversion: the facts that
prove a refinement prove it, an unproven one is a compile error by default and is checked
when it runs under `$runtime_checks` (`value does not fit int8`),
and a refuted one is a compile error (`w does not fit uint64`). Bounds propagate through
products of bounded integers, signed right shifts, and floor remainder (including
negative divisors). For a nonnegative `r`, the bounds of `r >> 1` are the same
as those of `r // 2`. Loop assignments using a constant remainder or mask retain
that range together with the loop's entry value; other writes still participate.
Literal-initialized script integers that are never written also supply bounds
inside helpers. A fixed-width value widened to `int` retains its bounds;
guards at both inclusive `int64` endpoints also prove a conversion back to `int64`.
Elements selected or iterated from a known literal array retain those finite endpoints
when every element fits `int64`; a larger or unconstrained element prevents that proof.
An `int` that only ever holds fixed-width values or literals (a branch, a function's
returns, a loop's running `max`) stays within `int64`. A counter that a loop changes
at most once per iteration by a small fixed step (`n += 1`, `t += b` for a byte `b`)
stays within its entry value plus that many steps per element or range position.
A 64-bit table grows so too: a local array made from small values (a `fill(0 n)`, not a
`fill(int64.max n)`), whose cells are only ever set to small values, to other cells or to a cell
plus a step of at most 65536 either way (`dp[i][j] = dp[i-1][j-1] + 1`,
`best[c] = max(best[c] best[c-w] + v)` for a `v` of an `array<0..1000>`). The step is bounded by its
type, a literal, or a guard where it is stored. An `int64` that may be any, as in prefix sums of
an `array<int64>`, needs a guard, a narrower type or `int` cells.
A narrower counter a loop changes only under a guard against a constant
(`if near <? 10 { near += 1 }`) stays within that constant.
A bounded stepped loop can use its unchanged index as that increment when
its index bounds and trip limit prove the accumulator stays in range.
Array and range loops settle what they carry the way condition loops do (a running
`max` over `loop x in xs` stays within `int64`), and an integer array built by a
loop that only pushes onto it (a comprehension, filtered or not) keeps the range of
what it pushed. A position the body moves (`if k + 1 <? t.length { k += 1 }`) stays an
index where each iteration leaves it one. A counter stepped down while the condition keeps it above a bound
the loop leaves alone (`loop stop >? start ... stop -= 1`) stays at least that bound
afterwards, and one stepped down on some paths only (`if a[i-1] >=? b[j-1] i -= 1 else j -= 1`)
stays at most the value it started with. A dictionary's or set's `length` is a length like an array's, and its
keys, values or members collected into an array (`[d.keys...]`, `d.values`,
`[s...]`) have that length. Spreading after a known number of elements
(`[x ys...]`, or `extend` on an array of known length) adds that many to the
source's length.
Keeping the bits has its own
spelling: `uint8<overflow='wrap'>(x)` is the integer modulo 2^8 (two's complement for a signed target, and
the low bits of an `int`), so `uint64<overflow='wrap'>(int64(-1))` is `18446744073709551615`.
`uint8<overflow='saturate'>(x)` clamps an integer to 0 through 255 instead.
The policies are part of the type and work through type aliases. A wrapping or
saturating operand decides the arithmetic on either side: with a plain integer of
its width or narrower, `a + b` and `b + a` both follow the policy, while an `int`
operand keeps the result exact and two different policies do not mix. A policy converts results,
never a written operand: beside a saturating `uint8`, `a + 300` and `a + -1` are exact `int`s, and
`a =? -1` is false whatever the policy. Policy conversions
accept integer inputs, including arbitrary-precision `int` values. The former
builtin `wrap<T>(x)` has been removed; user-defined functions named `wrap` remain ordinary functions.
`x transmute float64` reads the bits of an integer or float as another type of the same width. Among overloads, a narrowing is
the last resort. A comparison between two widths (`i:uint64 <? s.length`) compares in the left
operand's width, the right operand taking the same proven conversion. Mutable arguments and
containers require matching element types: an `int` local is not an `@int64` place. Two mutable arguments in one call
must be disjoint: the same binding, a parent and its field/element, or possibly
equal indices of one array are rejected. Distinct fields and distinct constant
indices are accepted. An `@` parameter may borrow a global or a captured
variable. Passing both is allowed when their storage types prove they are
disjoint. For example, `array<int32>` and `array<int64>` are disjoint, but an
`array<int64>` may be a row of an `array<array<int64>>`. A global or a variable
is never part of a borrow, so only the borrow's type is looked for inside it,
and pointers and function values hold no places. Distinct `@` parameters
of one function are disjoint, and writing one keeps what is known of the others.

Floats are strict IEEE 754 binary32 and binary64. NaN, the infinities, signed
zero and subnormals are ordinary values, not traps: for `float64` operands `1.0/0.0` is
`inf`, `0.0/0.0` is NaN, `-0.0 =? 0.0` is true while `1.0/-0.0` is `-inf`, and NaN is
unequal to everything, itself included (written as bare literals these are exact decimals,
where dividing by zero is an error). Results round to nearest, ties to even, and
arithmetic is never reassociated or contracted into fused multiply-adds, so a
float expression gives the same result on every CPU target and optimization
level (only the sign and payload of a NaN may differ). A NaN that arithmetic makes,
as `0.0/0.0` does, is negative on x86-64 and positive on arm64, so sorting puts it
first on one and last on the other; `float64.nan` is the same NaN on every target.
Reductions run in a fixed order: `sum` of a float array adds pairwise halves,
`loop` accumulations add left to right, matrix products add each element's
products in order, and parallel work never reassociates (see "Parallel CPU
work"). Sorting floats (`sort`, `sorted`, float `key=`, tuple keys with
float parts, `min_by`/`max_by` keys) uses IEEE totalOrder: −NaN, −∞, the
negative numbers, −0.0, 0.0, the positive numbers, ∞, NaN. `min` and `max` of
floats are IEEE 754-2019 minimum and maximum in either argument order: a NaN
gives NaN, and −0.0 is below 0.0; an array's `min` and `max` give NaN when any
element is NaN. `floor`, `ceil`, `trunc` and `round` keep the sign of a zero result
(`ceil(-0.5)` is `-0.0`), and `sign` returns a zero or NaN unchanged.

`float64` and `float32` name their limits: `.max` and `.min` (the most negative
finite value, as `int64.min` is), `.min_positive` (the smallest normal),
`.min_subnormal`, `.epsilon` (the gap from 1.0 to the next value), `.max_exact_int`
(every integer up to it is exact, as a float), `.inf` and `.nan`.

Four settings (see "Directives") change the float policy of a scope.
`$fast_math` permits reassociation and contraction (the backends do neither
yet, so it currently changes no result). `$no_nan` makes every float operation
in its scope that could produce a NaN (`∞-∞`, `0*∞`, `0/0`, `∞/∞`, `sqrt` or
`log` of a negative number, `sin` of an infinity, `pow`) an obligation, and
`$no_inf` does the same for infinities (an overflowing `+`, `-`, `*` or `/`, a
possibly zero divisor, `log(0)`, `exp`, `pow`, a `float32` narrowing, a large
`int` converted). `$finite_floats` (lib/directives.dewy) is both. Values
entering a `$no_nan` or `$no_inf` scope are not assumed to obey it. A parameter
of a function whose body is in the scope is proven by each caller: a float
argument the caller cannot prove (one parsed from text, `float64(s) ?? 0.0`,
may be NaN or infinite) is an obligation there, under the caller's own settings
(a compile error by default, a runtime check under `$runtime_checks`). A field,
element, global, loop variable, the result of a call from outside the scope,
or a parameter of a lambda or of a function used as a value, may be NaN or
infinite: using it (in arithmetic, a
math function, a `return`, a reassignment, a dictionary key or set element) is
an obligation, which a suitable comparison that holds proves (`let v = r.value`
then `if v =? v` for NaN, or a finite range guard for infinities), as do the
library's tests (`if is_finite(v)` for both, `if not is_nan(v)` for NaN).
Guards on locals and constant operands prove most obligations:

```dewy
$finite_floats

ratio = (a:float64 b:float64):>float64 => {
    if 1.0 <=? b and float64.min <=? a <=? float64.max return a/b   # proven: no check
    return 0.0
}
average = (total:float64 n:float64):>float64 => total/n   # unproven
```

An unproven one follows the obligation settings like any other: a compile
error by default, a runtime check of the result (“produced an infinity under
`$no_inf`”, exit 101) under `$runtime_checks`.

`let cursor = @xs[i]` declares a local place: reads and writes of `cursor` read
and write `xs[i]`, with `i` evaluated once at the declaration. A local place can
name a whole variable (`let p = @xs`: `p.push(4)` changes `xs`), or an element,
a dictionary entry (`@table[k]`) or a field (`@r.a`) of a local variable; each
access carries the same static index or key obligation as `xs[i]` or `table[k]`
(and checks it at run time under `$runtime_checks`). Deeper routes
go to an `@` parameter instead. A written type must be the place's own (`let cursor:int64 = @xs[i]`);
another type is an error, not a copy. A place is declared in a function or block: a
top-level `let p = @xs[0]` would make `p` a global, which is an error for now. `@` of a function value is still its handle.
A function gives back a value: `return @a` is an error.

Inside `@(...)` the expression is ordinary: a zero-argument method is called.
A method can lend a place inside its object. One whose body gives `@member` (its
last statement, `return @balance` or just `@balance`) returns that place; the
result can also be written, `lock = () :> @int64 => …`. The caller takes it with
`let a = @(acct.lock)`, or `let a = @(acct.lock())`, and
`a` is a local place like `let a = @acct.balance`. The method's own locals (a
guard with a `$__drop__` hook, say) are kept until the place's last use and
dropped right after the statement holding it, or with the block on an earlier
exit:

```dewy
let held = false
Held = type of [id:int64
    $__drop__ = ():>void => { held = false }
]
Busy:type = type of error
Account:type = [
    balance:int64
    lock = () :> @int64 => {
        held = true
        let guard = Held[1]     # kept until the place's last use
        return @balance
    }
    try_lock = () :> @int64 | Busy => {
        if held return Busy
        held = true
        let guard = Held[2]
        return @balance
    }
]
main = () => {
    let acct = Account[10]
    let a = @(acct.lock())
    a += 10                     # the last use: the guard is dropped here
    match @(acct.try_lock()) {
        <Busy> => printl"busy"
        b:int64 => { b += 1 }   # the arm typed with the place takes it
    }
    printl"{acct.balance}"      # 21
}
```

A method that may give another value first (`Busy`) is taken with `match`; its
other returns come before the locals it holds. Checks are static: the place
cannot be placed again (`let b = @a`, `saved = @a`), captured by a function or
returned, though a call can take it (`f(@a)`). Until its last use the object
cannot be replaced, passed whole as a place, or lend another place by `let`.
The object is a local variable or parameter, or a field or element of one (a
global is an error for now). For now a method lends one field route (`@balance`,
`@vault.balance`), as its last statement; calling it without `@(...)` is an
error. The library's lock, `Mutex<T>`, is one such type (see Parallel CPU work).

Lengths retain their current `int64` type. An `int` index uses the ordinary bounds
checks. A type reads text by being called with it. `int(text)` returns
`int | NotAnInteger | TooManyDigits`, parsing integers of arbitrary size: an
optional sign, then decimal digits (spaces, `_` and `0x` give `NotAnInteger`).
More digits than `max_digits=` allows (a million unless given; zero: no limit)
give `TooManyDigits`, since converting them takes time that grows faster than
their length (CVE-2020-10735). `int(text base=16)` reads digits of a base from
2 to 36, letters in either case, with the same sign and no prefix or `_`; a
constant base outside 2 to 36 is a compile error, and one known only at run
time gives a `ValidationError`. `NotAnInteger` and `TooManyDigits` are kinds of
`ValidationError`, whose `message` names the text (`'2x' is not a whole number`)
and whose `input` is the text; `int(text) ?? 0` falls back on either, and
`int(text) ??<TooManyDigits> 0` on one. Decimal text converts both ways by
divide and conquer, in about the time of a few multiplications of that size.
`int64(text)`, `uint8(text)` and the other fixed widths read the same way, take
the same `base=` and `max_digits=`, and give `T | ValidationError`, a number
outside the type's range included (`'300' is not from 0 to 255`).
`float64(text)` (and `float32(text)`) reads a decimal number, with an optional
exponent (`-1e3`), or `inf` or `nan`, with nothing around it; any other text
gives a `ValidationError` (`'abc' is not a number`), so `float64(text) ?? 0.0`
falls back. `bool(text)` reads `true` or `false`.
`from_text<int>` and integer fields in parsed records and containers preserve
the same arbitrary precision. Printing, interpolation and
`string(value)` format `int` as decimal. Mathematical integers are not yet
supported in shaders; shader integer values need explicit fixed-width types.

Scalar integer annotations can carry checked refinements:

```dewy
positive = int64<(>? 0)>
quotient = (n:int64 d:positive):>int64 => n//d
identity = (n:int64):>int64<(=? n)> => n
```

Where the refinement is a single comparison or test of the value, write the
partial operator (`int64<(>? 0)>`, `int64<(>=? a)>`); keep a lambda
(`int64<i => i >=? 0 and i <=? 4>`) for several conditions. A lambda binder is
local to its predicate. A parameter may use its own name
(`d:int64<d >? 0>`); conjunctions,
one-direction comparison chains, scalar exclusion (`int64 & ~0`), and membership in literal ranges are also
supported. Bounds may use integer literals, module consts (`const N = NAMES.length`), constant
expressions of these (`1 << 50`, `2^20 - 1`, `N * 2`, checked to fit `int64`), fixed-width `.min`/`.max`, other
scalar value parameters of the same representation, an array or string
parameter's length (`i:uint64<(<? b.length)>`, `n:uint64<(<=? text.length)>`), or
stable bindings: locals and value parameters the function never changes (a
later change of one is an error), and on a signed integer each may add or subtract a
constant (`at:int64<0 <=? at and at+4 <=? b.length>`). A string is refined by its length in graphemes
(`nonempty = string<length >? 0>`); an ASCII literal's length is known when compiling.
A flag is refined by what it must be, `bool<(=? true)>` or `bool<(=? false)>`: `if flag`,
`if not flag` and comparisons with `true` or `false` prove it.
`string<length=1>` fixes the length as `length=` fixes an array's (the same type as
`string<length=?1>`), and the prelude names it `char`. A string's characters are `char`s:
`loop c in line` binds one, `line[i]` is one, and `line.chars`, `line as array<char>` and
`[loop c in line c]` are an `array<char>`.
Predicates cannot contain calls or other arithmetic.
An exact `rational` takes refinements that compare it with integer, decimal or fraction
literals, exactly (`rational<(>? 0)>`, `rational<0 <=? q <? 1/2>`, `rational<(not=? 0.25)>`);
guards, literals and other contracts prove them as they do an integer's, and a refined
rational passes where a plain one is expected:

```dewy
per = (total:rational d:rational<(>? 0)>):>rational => total / d
half = (q:rational<(>? 1/2)>):>rational => q
f = (x:rational):>rational => if x >? 2/3 { half(x) + per(1 x) } else { 0 }
```

An integer literal in a type position is its singleton type, and a union of
integer singletons is an `int64` whose value set is its invariant: `s:-1|1`,
`:>-1|0|1`, `Sign:type = <-1|1>`, `answer:42`. Storing into one is the same
obligation as any refinement. On an integer, `s is? 1` is the comparison
`s =? 1`, `s is? -1|1` tests each member, and `n is? int64<(<? 100)>` tests the
refinement. Its members may lie far apart, `0x85 | 0xA0`, with at most 28 gaps
between them.

A string literal in a type position is likewise its singleton, and a union of
them is an enumeration: `BasePrefix:type = '0b' | '0t' | '0x'`. Its value is one
word at run time, so `p =? '0x'`, `p is? '0x'` and `match` compare words, and
its text appears only where it meets a string (printing, interpolation, a
`string` parameter, string methods such as `p.upper`). The members are
unordered, as text is: a value keeps its member in any union that contains it
(`'b'|'c'` passed where `'a'|'b'|'c'` is expected, compared, matched or used as a
key). Ordering them is an error: `<?`, `>?`, `min`, `max` and sorting need an order
the program chooses, such as a key (`xs.sorted(key=(p:BasePrefix) => RANK[p])` with
`RANK` a `totaldict<BasePrefix int64>`) or the text (`"{p}" <? "{q}"`). `int(p)` is
an error too. A member
literal stores as it is, another literal is a compile error, and any other string
must be proven to be a member. Assigning, passing, returning and `s as BasePrefix`
all carry this obligation; narrow with `if s is? BasePrefix` first.
`BasePrefix(s)` reads text and gives `BasePrefix | ValidationError`, with no panic.
Its error has `message` describing the expected literals and `input` holding the text.
(Provisional.) A tuple type reads an array the same way: `[string string](parts)` gives the
two parts as a tuple, or a `ValidationError` naming how many there were, so
`let [key value] = [string string](line.split'=') or_throw` reports a line without exactly
two parts. On a string, `head is? BasePrefix` compares it with each
member. Literal unions mix with each other and with other types
(`<1 | 2 | "fast" | "slow">`, `'auto' | int64`): `m is? 1` and `m is? "fast"`
test the member and its value. A literal-typed parameter specializes an overload: `((n:int64 d:0):>DivZero => ...)
& ((n:int64 d:int64 & ~0):>int64 => n // d)` sends a literal argument to the method
whose values hold it, ahead of a plain integer method, and the call has that
method's result type; `(mode:'loud' ...)` and `(mode:'quiet' ...)` do the same for
strings. A literal alone can be the one parameter: `0 => 0` is `(_:0) => 0`, so
`fib = (0 => 0) & (1 => 1) & ((n:int):>int => fib(n - 1) + fib(n - 2))` (dictionary
pairs use `->`). A literal argument goes to the narrowest member that takes it.
**Provisional:** an argument known only at run time picks its member by its value, the
literal member that takes it or else the wide one, so `fib(n - 1)` reaches `0 => 0` and
`let c:int = 200` then `reason(c)` gives what `reason(200)` gives; a value known while
compiling chooses statically. `loop m in members(U)` unrolls over a literal
union's members in one order whatever the spelling (the integers rising, then the
strings in text order), each typed as its own singleton, so `if text =? m return m` returns a `U`. As a value, `members(U)` is
the array of those members in the same order, an `array<U>` unless its context gives the
array a type (`let all = members(U)`, `f(members(U))`). Literal unions are
ordinary type arguments: `Box<'tokens'|'ast'>`, `array<'a'|'b'>`.

`members` of a union of types yields its alternative types (decisions.md, batch 7): in
`loop t in members(Png | Jpeg)` each `t` is a type, so `x is? t` and `let y:t = ...` work.
`T.name` is a type's short name, a compile-time `string`: a declared record's or generic
record's name (`Closed<Job>.name` is `Closed`; the module is not part of it), a type
parameter's argument's, a builtin's spelling (`string`), and an alias's own name when its
right side has none (`Img:type = Png | Jpeg` gives `Img`; `AlsoQuit:type = Quit` stays
`Quit`). An anonymous record or union has none, which is an error. A member the type
itself names `name` wins over this.

```dewy
Png:type = [w:int64]
Jpeg:type = [q:int64]
Img:type = Png | Jpeg
kind = (x:Img):>string => {
    loop t in members(Img) { if x is? t return t.name }
    "none"
}
describe = <T>(_x:T):>string => T.name
main = () => printl"{kind(Jpeg[2])} {describe(Png[1])} {describe("text")}"   # Jpeg Png string
```

A record field whose value is a type is an ordinary member (decisions.md, batch 7):
`img = [Png = Png Jpeg = Jpeg]` makes `img.Png` that type wherever a type goes, in
annotations, patterns (`<img.Png>`, `p:img.Png`), `is?`, unions and type arguments, and
`[img... Gif = Gif]` spreads it. A type member exists only at compile time: it has no
storage, and using it as a run-time value is an error. `&` of types is what is both: of
unions, the alternatives they share (`All & (Png | Gif)`), binding tighter than `|`; with
nothing in common it is an error. `types = Png | Jpeg` in a record holds the union.

`$named[Png Jpeg]` is the record `[Png = Png Jpeg = Jpeg]`, one member per type named by
its `T.name`; spread it with `...`. A type with no name, or a name listed twice, is an
error (`field Png is listed twice`). It calls the prelude's ordinary function
`named = <Each>(types:array<Each>) => [loop t in types $field(t.name) = t]`, which a
program may call too: a call given a literal array of types is specialized on those types.
A record loop over a literal array of types binds each as a type.
`$named[Draw Erase each=@handle]` makes each member the callback specialized for its type,
`(p:Draw) => handle(p)`, so `handle` may be generic; the members keep their own types. A lambda
is a record field's value like any other, `[$field("inc") = (p:int64) => p + 1]`. *Not yet
built:* spreading a record whose members are functions (`[$named[... each=@h]...]`).

A wait handle has its outcomes as type members: `heart.types` is everything the handle's
wait gives (a channel's `T | Closed<T> | Canceled`, a ticker's `Tick | Canceled`), and an
outcome whose short name only one alternative has is a member (`lines.string`,
`lines.Closed`, `heart.Tick`) unless the handle's type has a member of that name: then that
member wins for reads, with a warning, and `heart.<Tick>` names the outcome; a pattern
`<heart.Tick>` that would mean both is an error offering `heart.<Tick>`. An outcome whose short
name two alternatives share gets no shorthand either, and asking for it says which
`heart.<T>` to write. As a type
`heart.Tick` is `Tick` and `heart.types & (Tick | Closed)` is `Tick | Closed`; as a pattern in a
match on the wait itself it also names the source (see `select`).

```dewy
Png:type = [w:int64]
Jpeg:type = [q:int64]
img = [$named[Png Jpeg]... count = 2]
size = (x:img.Png | img.Jpeg):>int64 => {
    match x {
        <img.Png> => 1
        j:img.Jpeg => j.q
    }
}
main = () => printl"{size(Jpeg[9])} {img.count}"   # 9 2
```

In a union with text, as `'auto' | string<length >? 0>`, a literal the set lists
is that member and any other text goes to the text member, so `'x'` is accepted.
Without a text member, a literal the set does not list is an error.

When a type test narrows a private local union, assigning another member whole
makes that member known for subsequent reads in the same scope. A later write
that may change the member ends the narrowing.

A refuted obligation is a compile error. An unproven obligation is a compile
error by default and a runtime check that panics on failure under
`$runtime_checks` (see "Directives"); a proven obligation emits no check. Annotated local initialization and replacement, arguments, and results
use these checks. Arguments are captured in evaluation order and checked before
invocation. An optional integer parameter such as `x:int<(<=? n)> | none`
accepts `none` or a payload at most as large as the argument passed for `n`.
Inside the function, that bound applies whenever the original payload is present.
A result's references to value parameters describe their entry
values, even when the function changes its private parameter copies. Generic
instances retain contracts. Callable conversion requires compatible
preconditions and guarantees; it cannot silently strengthen a result promise.
Exact fixed-width arithmetic meets the refinement before the final storage narrowing.

Refinements also apply to record fields, array elements and dictionary values.
Constructors, defaults, structural record conversions and stores check the declared contracts.
A field may depend on a sibling, as in `[low:int64 high:int64<(>=? low)>]`;
a field's (or a `let`'s) own name in its refinement is its value, `high:int64<high >=? low>`;
a dependent write checks a private candidate before replacing the record.
A contract may name a private local after its earlier writes finish. The binding
must stay stable from then on, including across deferred code and loop iterations.
Missing initialization must satisfy the contract too. Fixed-width increments
whose fit is not proven by facts or the enabled 64-bit counter-progress
assumption are unproven like any other obligation. `xs.swap(i j)` keeps an
element refinement without a proof per element.

An array whose elements carry a tighter refinement is accepted where looser ones
are expected, by value (provisional): an `array<int64<(<? 10)> length=3>` is an
`array<int64<(<? 20)> length=3>` argument, `let` value, result, record field or
`as` conversion when every value its element type admits, the wanted element type
admits too (constant bounds, decided from the two types; arrays nested inside
follow the same rule, and the length must match). The value is an immutable share,
so no write through the looser type reaches the tighter array. An `@` parameter or
place stays invariant: the callee could store an element its type allows and the
array's does not, so take the parameter by value, or pass a copy made with the
looser type. Elements that may hold values the wanted ones do not admit are an
error naming those values.

A dictionary can likewise be read or copied as `dict<K int64>` from
`dict<K int64<(>=? 0)>>`. The key type and value layout must match, and every
stored value must fit the destination type. Writes to a copy belong to that
copy. An `@` parameter still requires the dictionary's original type.

An array can require that its elements are valid indexes of itself, by naming its
own length in its direct element's refinement:

```dewy
let parent:array<int64<(<? parent.length)>> = [0]
parent.push(parent.length)         # checked against the length after the push
parent[1] = parent[0]              # checked against the current length
let root = parent[parent[1]]       # no bounds check: every element indexes parent
```

The array can be a `let`, `const`, named record's field or function's parameter, and its elements are
`int64` or `addr`. The contract also means `>=? 0` unless it states its own lower
bound, so `int64<v => -1 <=? v and v <? next.length>` admits `-1` as a list's end;
such an element needs a guard before it indexes. `<=?` and a constant offset work
too; a bound that growth could break is a declaration error.

Every store is checked. A literal is checked element by element, `xs[i] = v` against
the length after the right side runs, and `push` and `insert` against the length they
leave. A selector in such a store can't contain a call. Growing, `clear`,
`swap`, `reverse` and the `sort` family keep the contract with no proof per element,
and work in place, as `push` does. A key callback's parameter is an element, so after
`words.length =? order.length`, `order.sort(key=(i) => words[i])` checks no bounds. A shrink (`pop`, `truncate`) can leave an element
past the new end, so it is a compile error unless it ends at length 0 or
the element values are bounded. Under `$runtime_checks` it checks every element before
changing the array. `resize` is an error, as for any refined element.

Another array with the same contract can be assigned or passed to `@` directly.
Reading such an array into a plain binding (`let c = p`) or through a generic forgets
the contract and can't change `p`. Making a value with the contract again needs a proof:
a slice or a call's result is unproven. A function result has no name to write in the
contract, so return a record with such a field or fill an `@` parameter.
An element contract may also name another local array's length as an upper bound,
`let active:array<addr<(<? nodes.length)>> = []` (`<=?` too). `nodes.push` and `nodes.extend`
only grow `nodes.length`, so they stay allowed; any other change of `nodes` (`pop`, `truncate`,
`clear`, `insert`, an assignment or an element write) is an error, as for any binding a contract
names.
A record field's elements can be valid indexes of a sibling array in the same way,
`next:array<int64<(<? nodes.length)>>`; see the record fields below.

`array<int64 length <? 10>` is a dynamic array with a checked length contract;
`array<int64 length=10>` remains a fixed-size array. `=?` between arrays of different
lengths is `false`, whichever of them are fixed. `push`, `pop`, `extend`, `clear`
and `truncate` on such a contract check the length they leave before changing the
array, and work in place: `xs.push(v)` under `length <=? 10` needs `xs.length <=? 9`.
`swap` keeps the length. Other length-changing operations check a private
candidate before publishing it. `addr` is a nonnegative index
below `2^48` on native targets and `2^32` on WebAssembly. Arithmetic does not
automatically preserve this range. A returned refinement may
project a mutable parameter's final length, for example
`append = (@xs:array<int64> x:int64):>addr<(<? xs.length)> => { ... }`.
References to by-value parameters still describe their captured entry values.
A by-value parameter may name what a mutable one projects:
`set = (@xs:array<int64> i:int64<0 <=? i <? xs.length> v:int64):>void => { xs[i] = v }`.
The caller proves it, and it holds at entry; a write that changes the length ends it.

A program's own generic record takes a condition the same way, after its type arguments
in the same brackets: `q:PQueue<T q.length >? 0>`, or `PQueue<T length >? 0>`, where a bare
`length` is the parameter's own. A record with no type arguments takes the condition as
its argument, `s:Stack<s.length >? 0>`. A record's condition compares its fields
(`q.items.length`, `r.count`) or its members that give one (`length = () => items.length`;
a member that calls, computes or prints is an error), and a caller's own check,
`if q.length >? 0`, proves it. A contract on a `@` record parameter is checked at entry,
as a shape is: `take = <T>(@q:PQueue<T q.length >? 0>):>T` needs `q.length >? 0` when the
call starts, the body assumes it, and the body's writes may end it. The caller knows the
condition after the call only where the callee proves it at every exit (`grow` that
pushes, not `take`). A length condition on a `@` array parameter is checked the same way:
`heappop = <T>(@heap:array<T length >? 0>):>T` needs `heap.length >? 0` when the call starts,
and the body may pop the heap to empty. An element contract, `@xs:array<addr<(<? n)>>`, stays
a storage contract. A scalar `@p:int64<R>` is a different rule: the callee keeps `R`
through every write, so `R` holds of the place after the call. A function with a `@`
record or array contract can't be a function value: a call through a handle proves nothing.
A lambda with one follows the same rules when it is only ever called through the local
bound to it (`let take = (@heap:array<int64 length >? 0>):>int64 => heap.pop()`, then
`take(@xs)`); passing it on, copying it or capturing it in another lambda is an error.
A type's own method states its condition on its object in its parameter list,
`pop = (length >? 0):>T => items.pop()`, and the same rules apply to it, with the object as the
`@` parameter (see [Records and collections](#records-and-collections)).

```dewy
PQueue:type = <T>[items:array<T> = []
    length = ():>int64 => items.length
]
take = <T>(@q:PQueue<T q.length >? 0>):>T => q.items.pop()

main = () => {
    let q = PQueue<int64>[[4 5]]
    loop q.length >? 0 { printl(take(@q)) }
}
```

Mutable `@` access requires an equivalent storage contract, with two exceptions. An array
declared with a length contract, `let xs:array<int64 length <? 4> = []`, may be passed with `@`
for a plain `@p:array<int64>` or one with a length condition; the call may leave `xs` outside
its contract, and the caller proves it again after the call, from what the call left (a callee
that only writes elements keeps the length) or where the callee keeps that same condition on
every return. And a plain
number, flag or float place (a local, or a field of one) may be passed with `@` for a parameter
`@p:T<R>`. The place must satisfy `R` when the call starts, which is an obligation like any
refinement's (`pos >=? 0` for `@pos:int64<(>=? 0)>`; the help names the check, or the
declaration that makes it hold everywhere), and the callee keeps `R` on every write, so `R`
holds of the place after the call, until its next write. A field that another field's
contract names (`xs` in `[n:int64 xs:array<int64 length =? n>]`) is changed in place only
through the whole record, passed with `@`; otherwise change a copy and assign it back
(`r.xs = changed`), which checks the contract.
Raw mutable access cannot expose refined storage; changing a container's element
contract through an alias is rejected. An element contract naming a constant
(`const n = names.length`, then `let stack:array<addr<(<? n)>> = []`) is checked
on every store and holds on every read: `stack.pop()`, a sorted or reversed copy,
`d.pop(k)`, `d.get(k)` and `d.get(k) ?? 0` of a dictionary's values, and each element
of a `generator<addr<(<? n)>>`, whose yields are checked. **Provisional:** as for
self-length arrays, an upper bound on a signed value by a constant's length,
`int64<(<? names.length)>` after `const names = ...`, also means `>=? 0` unless the
contract states its own lower bound (`int64<v => -1 <=? v and v <? names.length>`), and
so does a generator result's element contract naming a by-value parameter's length,
`:>generator<int64<(<? names.length)>>` (also provisional); a scalar parameter's contract,
`i:int64<(<? xs.length)>`, does not. The library's own sorts
and dictionary operations prove their moves of such values. A closure or lazy body
keeps what its creator knew of a value it captures as a snapshot and never changes
(`if step <=? 0 return` before `(i) => i // step`); a `$capture` that changes, or a
shared `$capture @x`, keeps nothing. Captured lexical dependencies remain
unsupported. A generator result's element contract may name by-value parameters,
`positions = (names:array<string>):>generator<addr<(<? names.length)>> => lazy ...`:
each yield is checked against the arguments the call captured (a parameter the function
assigns cannot be named), and a loop over the call's generator knows each element is below
`names.length` of the argument while the caller's place still holds it. An array result's
membership contract may too, `bodies = (w:World):>array<Body<(in? w)>> => [loop h in hs if h in? w.bodies
Body[h]]`: the comprehension proves each element (a plain array cannot be converted), and
each element the caller reads from the call's array holds it of the arguments as the call
took them, so a body is in the world's value at the call while calls keep it (a loop over
them that changes the world only on its way out, `w.drag(b at)` then `break`, keeps them,
and so does one whose every pass keeps the world's members, `w.set_tag(b 1)`). A pass
that removes one of them leaves the others unproven: the array could hold a handle twice,
so the rest are tested with `in?`.
Other parameter-dependent contracts nested inside element types, and
projected mutable postconditions with deferred cleanup, are conservatively
rejected. There is no public strict-lane spelling.

Oversized integer literals retain their known sign even when their magnitude
is outside the fixed-width fact domain; this does not prove that they fit a
machine integer. A text fallback `value ?? "?"` retains a minimum length known
on both arms, including a length refinement on the optional payload.

Static evidence can follow transitive integer comparisons, constant-offset
addition, subtraction and literal scaling when their intermediates fit, and facts supported by
both sides of a branch. Range loops use their captured endpoints. While-loop
invariants are validated across entry, condition effects, continues and exits;
bounded widening and narrowing fall back to unknown when analysis exhausts its
budget. Assertions never supply assumed loop invariants. Calls preserve facts
only when a settled effect summary rules out interference. Small tuple-returning
functions can supply integer bounds and array lengths for each demanded
component, provided every return establishes them.

A call also carries what its callee establishes on every return. The length of an
array, string, dictionary or set result, or a signed integer result's range, holds
of the call's value, and so does that of the one such member of a union or optional
result (including through `or_throw` and `??`):
```dewy
get_counts = ():>dict<int int> | Short => {
    let counts: dict<int int> = []
    ...
    $runtime_assert counts.length >=? 3, "need three values"
    return counts
}
counts = get_counts() or_throw
best = counts.keys.sorted(key=k=>counts[k] reverse=true)[..3)   # proven
```
A guard function that asserts or panics (directly or through a helper guard)
establishes its facts for its arguments too: after `check_length(counts)`, whose
body is `$runtime_assert counts.length >=? 3`, the caller's `counts` has at least
three entries. A by-value argument keeps the facts of the value passed; an `@`
argument carries those of its value when the call returns, so a later write (or
`defer` or aliased write) in the callee ends them, just as a later write in the
caller does. Only facts that hold at every return count: an assertion on only some
paths, a recursive call whose return is unconstrained, or an error return that does
not assert supplies nothing; returning an error member adds nothing to the value
member of a union result.

`$proof` marks an erased procedure. Its fact-only result is checked at every
normal exit, including bare returns:

```dewy
$proof
ordered = (a:int64 b:int64<(>=? a)> c:int64<(>=? b)>):><a <=? c> => {
    $assert a <=? b
    $assert b <=? c
}
```

Proofs may contain static assertions, branches, bare returns and direct calls
to other proofs; dependencies must be acyclic. Only direct statement calls are
allowed, including imported and generic proofs. Arguments and conditions must
be pure fact terms. Runtime calls, globals, loops, defaults, place parameters
and unsafe assumptions are rejected. Preconditions and exit propositions must
be statically proven; there is no runtime fallback. Definitions and calls erase
after checking, while callers retain facts about the evaluated arguments.

Result arms can attach facts to value parameters, for example
`positive = (a:int64):>true & <a >? 0> | false & <a <=? 0> => a >? 0`.
Nominal union arms and optional arms support the same `T & <facts>` spelling;
`void & <facts>` publishes an unconditional postcondition. Each normal exit
must establish its arm's propositions. This initial subset requires static
exit evidence and rejects place parameters and deferred cleanup. Facts become
available when the caller tests the result's arm. Reassigning the result or a
dependent argument cannot transfer old facts to the replacement. Joining paths
retains only common evidence. `$prototype` remains unsupported.

Fixed-width integer types expose typed `.min` and `.max` constants, including
the full `uint64` range; these also work through type aliases and generic type
parameters. For example, `uint8.max` is 255 and `int64.min` is −9223372036854775808.
`value transmute Type` reinterprets bits between equal-width machine integers
and floats; for example, `float64(1.0) transmute uint64` is `4607182418800017408`.
It evaluates the source once, preserving signed zero and NaN payloads. The
source has its own type: to reinterpret 32 bits, write a `uint32` or `float32`
source explicitly. The destination does not change the width of a literal.
`transmute` also converts between a bit-packed array `array<T packed=W ...>` and
its backing word array `array<W>` (moving the buffer without copying when the
source is unique, or copying otherwise; a shaped target `length=[h w]` checks
the word count against row-aligned storage). Other booleans, collections, records
and optional/union types cannot be reinterpreted this way.

`string(value)` formats a value as text. Integer `//` is floor
division and `%` gives a remainder with the divisor’s sign (or zero).
For a known positive modulus `m`, the checker keeps `0 <=? x % m <? m`
across loop updates. Once initialized, a named `const` modulus gives the same
bound, including when its value comes from a constant array’s known length.
These operators support `int`, signed `int64` and unsigned `uint64`, preserving the full
unsigned range; narrower operands retain the existing integer widening rules.
Integer `/` produces an exact fraction; `/` with a floating operand uses floating math.
`//` and `%` reject floating operands; `(a / b).floor` floors a float quotient.
`mod(a b kind='trunc')` gives the remainder with the dividend's sign (C's `%`)
and `kind='euclid'` a remainder that is never negative; `kind='floor'`, the
default, is `%`. It takes `int` and `int64` operands, and a divisor proven
nonzero, as `%` does; `mod(x y)` of floats is floored.
`int64.min // (-1)` is the exact `int` value 9223372036854775808; its remainder
is zero. Shifts of mathematical `int` operands reject negative counts. A right
shift beyond the value's significant bits returns the sign continuation (zero
or −1); a left shift produces the exact value, using a bigint when necessary.

For fixed-width integers, shift counts are unsigned: a negative literal count
is an error, and a negative runtime count acts as a huge one. A right shift by
at least the width gives `0` for unsigned `>>` and the sign (`0` or `-1`) for
signed `>>`: `int64(-2) >> 64` is `-1`. Plain `int64` shifts return `int`, so
`int64(1) << 64` is 18446744073709551616. Other plain fixed-width shifts remain
exact intermediates that must fit when stored (`uint64(1) << 64` cannot be stored
in `uint64` without an overflow policy); a wrapping type keeps the low
bits, so `uint64<overflow='wrap'>(1) << 64` is `0`.

Comparisons use `=?`, `<?`, `>?`, `<=?` and `>=?`. Comparisons chain in one
direction: `0 <? x <? 10` is `0 <? x and x <? 10`, each operand evaluated once
and later ones only while the chain holds. A chain rises (`<?`, `<=?`) or falls
(`>?`, `>=?`), and `=?` fits either; mixing directions, or chaining `not =?`,
`is?` or `in?`, is an error. A parenthesized comparison is a bool:
`(a =? b) =? c` compares it with `c`. Boolean expressions use `and`,
`or` and `not`; `a nand b` is `not (a and b)`, and `nor` and `xnor` negate `or`
and `xor` the same way, at their precedence.

Juxtaposition multiplies only in a few forms, written without whitespace: a
numeric literal before a name, a member or a parenthesized group (`2x`,
`2sin(x)`, `3(a+b)`, `2^3x`); a named number or field before a group (`a(x)`,
`material.k(T)`, `n(n+1)/2`); and a parenthesized number before a group, a
name or a number (`(a+1)(a-1)`, `(5)x`, `(x)2`). At `head(...)` the head
decides, once, before anything is called: a function is called, and a number or quantity multiplies, with exactly
one value in the parentheses (for a number `a`, `a(x y)` is an error: write
`a * (x * y)`). A failed call never becomes a product, and a head that may be a
function or a number (a union of both) must be narrowed first. A number or array
named like a function (`let sin=0.5`, then `sin(x)^2`) warns that it hides the
function. A call result,
an indexed element or an array is never a coefficient: write `f(x) * g(x)`,
`xs[i] * j`, `A*x` (or `A[x]` to index). `@a(x)` needs a function. An empty
`()` after any expression calls it, and a delimited argument after a function or
a parenthesized function calls it: `f[1 2]`, `printl"hi"`, `printl'hi'`,
`(f)(x)`, `(f)[1 2]`, `(p)r"..."`. Whitespace always separates expressions:
`a b` is two values, never a product.

A juxtaposed product binds below `^` and above `*`, `/`, `//` and `%`, left to
right, and unary minus applies to all of it: `2sin(x)^2` is `2*(sin(x)^2)`, for
a number `a`, `a(x)^2` is `a*(x^2)` and `a(x)(y)^2` is `a*x*y^2`, `-a(x)^2` is
`-(a*x^2)`, `2^3x` is `(2^3)*x`, and `1/2m` is `1/(2m)`. For a number `a`, a
member or index right after the product's parentheses (`a(x).abs()`, `a(x)[i]`)
is rejected: write `abs(a(x))`, or parenthesize the product. For a function `a`
these are ordinary call chains.

A semicolon evaluates the expression before it and discards what it expresses,
independent of spacing: `f();` and `f() ;` mean the same thing. Directly inside
an array literal it separates dimensions instead: `[1 2; 3 4]` is a 2×2 grid.
To discard inside an array, use a group, `[(f();) 7]`, which runs `f` and keeps
only `7`. Record and dictionary literals use the ordinary discard rule: a
field or entry followed by `;` is evaluated but omitted.

A `\` at the end of a line cancels that line break, everywhere: in code
(`total = 1 + \` then `2` on the next line), in array literals (`[2 3 5 \` then
`7 11]` is one row) and in strings, where it removes the newline.

A line that starts with `.name` continues the expression before it, so a method
chain may put each call on its own line and reads exactly as on one line:

```dewy
lines = p"input".read_text
    .split'\n' or_throw
```

`^` raises a value to a power and associates right: `2^3^2` is `2^(3^2)`.
It binds above multiplication, literal coefficients and unary minus, so `2x^2`
is `2*(x^2)` and `-2^2` is `-(2^2)`. Use `xor` for bitwise exclusive-or.
Integer powers use a nonnegative integer exponent. `int` powers remain exact,
including when the exponent is `int64`; fixed-width powers also compute exactly and require a bounded intermediate width. A negative constant
exponent gives a `rational`, `2^(-2)` is `1/4`; a runtime exponent that may be negative
is an obligation (a compile error by default, a panic under `$runtime_checks`)
with guidance to use an explicit rational or floating base. Float powers use the inherited

floating math library. `bigint` powers remain exact for nonnegative exponents;
`rational` supports signed exponents. All these types define zero to the zero
power as one.

Operators bind from tightest to loosest:

| Operators | Grouping |
|---|---|
| `@` (it covers the whole place: `@items[i].x`) | prefix |
| member `.`, call `f(x)`, index `xs[i]`, `f"..."`, `f<T>`, spread `xs...` | left |
| `~`, effect `no` | prefix |
| `?` (optional type) | postfix |
| `^` | right |
| juxtaposition (`2x`, `a(x)`) | left |
| `*` `/` `//` `%` | left |
| `+` `-` | prefix |
| `+` `-` | left |
| `<<` `>>` | left |
| `,` | flat |
| `..` | range |
| iterator `in` | |
| `type of` | prefix |
| `&` | left |
| `\|` | left |
| `??` | right |
| `=?` `not =?` `<?` `<=?` `>?` `>=?` `is?` `isnt?` `in?` | chain |
| `not` | prefix |
| `and` `nand` | left |
| `xor` `xnor` | left |
| `or` `nor` | left |
| `as` `transmute` | left |
| `or_throw` | postfix |
| `:` | |
| `:>` | left |
| `=>` | right |
| `\|>` | left |
| `<\|` | right |
| `->` | |
| `=` and compound assignment | |
| `;` (discard outside array element lists) | postfix |

Broadcast operators (`.+`, `.*`, `.<?`, ...) bind like their scalar forms. So
`~x^2` is `(~x)^2`, `-x^2` is `-(x^2)`, `not x =? y` is `not (x =? y)`,
`x as int64 + 1` is `x as (int64 + 1)` (write `(x as int64) + 1`) and
`f(x) * 2 or_throw` is `(f(x) * 2) or_throw`.

Compound updates `//=`, `%=`, `/=` and `^=` use the same operations as their
ordinary forms. The destination keeps its type; fixed-width integer results
undergo the same proven or checked narrowing as assignment. `let x = 7; x //= 2` stores `3`, while `let x = 7/1; x /= 2` stores
`7/2`. Integer `/=` cannot store a fraction in an integer variable: use `//=`
or start with a fractional value. Arrays, record fields, dictionary entries and
custom indexed values support these updates; indices evaluate once, before the
old value and right operand. Existing copies retain their independent values.

## Physical quantities

A quantity's dimension is part of its type and is erased at runtime. Time
units `s`, `ms`, `us`, `ns`, their written names, `minute`, and `hour` are in
the prelude. Import other units from `units`. A unit is written against its
number, `20m`, `9.81m/s^2`: `9.81 m` is two expressions, and a unit written
apart from the number before it is an error. Units are ordinary names, so a
local `m` hides the metre. After `0`, a unit is a unit (`0g`, `0s`, `0deg`):
only `0x` and `0z` always begin a base prefix, and `0b`, `0t`, `0q`, `0s`, `0o`,
`0d`, `0u` and `0g` do before a digit, `_` or quote (`0b101`, `0g"zz"`).

```dewy
from units import m, km, kg, deg, turn
Speed:type = float64 * Length / Time
Duration:type = <T>(T * Time)
travel = (speed:Speed elapsed:Duration<float64>):>(float64 * Length) => speed*elapsed
let distance = travel(20m/s 300ms)
printl"{distance/m}"  # 6.0
```

The base dimensions are `Time`, `Length`, `Mass`, `Current`, `Temperature`,
`Amount`, `Luminosity`, and `Angle`. Values use canonical seconds, metres,
kilograms, amperes, kelvins, moles, candelas, and whole turns. Unit scales are
exact: `3km =? 3000m`, `300ms =? 3s/10`, and `90deg =? turn/4`; `°` also
spells degrees. Fractions use `rational`, and quantities also support machine
integers, checked `int` (`bigint`), `float32`, and `float64`. A floating annotation rounds an
exact scale to that representation. A whole number with a unit holds whole numbers,
and a decimal point makes it hold fractions, as for a plain number: `let t = 0.0m`,
then `t = t + 1.5m`. Written a float quantity, such a binding is one from its declaration on, as a plain
decimal is (`let total = 0.0kWh`, then `total += power*dt`, with a `float64` power).
`L` and `mL` are volume units (`1L =? m^3/1000`, `1000mL =? 1L`).

Addition, subtraction, and comparisons require identical dimensions.
A quantity can compare for equality with an optional or union holding its type.
For example, `distance =? 2m` is false on the error arm of `rational * Length | BadUnit`.
The whole metres promote exactly to the rational length.
Multiplication/division combine dimensions; powers require a constant integer
exponent, and `sqrt` halves powers. Powers may be fractions: `sqrt(Hz)` has
`Time^(1/2)`, so a noise density is `V/sqrt(Hz)`, and types can say
`Time^(1/2)`. Divide by a unit to get a dimensionless count in that unit.
Annotations, generic functions, overloads, arrays, records, and conversions
preserve dimensions. Ordinary conversions cannot add or remove a dimension;
`transmute` can explicitly change it while preserving the numeric representation.

A quantity prints with a unit chosen from its dimension and magnitude:

```dewy
from units import m, kg, J
printl"{1500m} {3000m} {300ms} {4500J} {20m/s} {2kg*m/s}"  # 1500m 3km 300ms 4500J 20m/s 2N*s
let d:float64 * Length = 1500m
printl"{d} {d/1000}"  # 1.5km 1.5m
```

Each kind has a list of candidate units (every printed unit is one you can write):
time `ns us ms s minute hour`, length `mm m km`, volume `mL L m^3`, mass `mg g kg`, energy `J kJ`,
power `W kW`, and `A mol Hz N Pa V`; temperatures print in `K`, angles in `°`
and luminosity in `cd`. A float prints in the largest candidate
not above its magnitude. An exact value prints in the largest such candidate
that keeps a whole count (`2.5m` is `2500mm`, `0.75L` is `750mL`), and otherwise in the candidate
with the simplest fraction (`m/3` is `1/3m`), following the rational printing rule
for decimals and fractions (`1.0inch as mm` is `25.4mm`, `1m/3 + 0.5m` is `5/6m`). Zero prints in the kind's own
unit (`0s`). The unit attaches to the number, as it is written; a unit with
nothing above the line puts the number there (`1/s^2`, not `1 1/s^2`). Other dimensions print in canonical units, using one named unit
where that needs fewer factors (`m/s^2`, `N*s`, `kg/m^3`, `V/Hz^(1/2)`,
`°/s`). Text from `string(x)` is the same. `fmt` formats plain numbers: divide by a unit to format a
quantity's number in it, `fmt'.1f'(1500m/1km)` being `1.5`.

`x as unit` converts a quantity to a constant unit of the same dimension:
`30cm as inches` prints `1500/127inches` and `25m/s as km/hour` prints
`90km/hour`. It changes only how the value prints: comparisons and counts are
unaffected. The unit stays through scaling and sums (`(l as mm)*2`), but not
through products of quantities.

Temperatures in `°C` and `°F` (from `units`, beside `K`) count from an offset
zero:

```dewy
$runtime_checks              # dividing by a unit is checked

from units import K, °C, °F
let start = 20*°C            # a number times the unit: a point
let later = start+15°C       # 35°C: a literal added to a point is a difference
let rise = later-start       # 15°C: point - point is a difference
printl"{rise as °F} {later as °F} {mean[start later]} {start/°F}"  # 27°F 95°F 55/2°C 68
```

Whether a temperature is a point or a difference is part of its type.
Computed and input values are points (a reading, a parsed or loaded value,
`c*°C`, a sum with a point); subtracting two points gives a difference
(`let step = 25°C - 5°C`), and plain kelvin stands for one (`20K`). A named
difference has no dedicated spelling. A literal written as an operand next to a
point is a difference: `start + 20°C`, `t += 5°C`, and `start - 5°C` is `15°C`.
A binding that holds only temperature literals in one unit (`let rise = 20°C`)
takes its kind from all of its uses, once for the binding. If some use needs a
difference (`t + rise`, `t -= rise`, plain scalar scaling `rise*2` or `rise/2`, `-rise`, a comparison with a
difference) and none needs a point (`rise <? t`, `rise - t`), it is a
difference, so `rise as °F` is `36°F`. Uses either kind allows (`t - rise`,
printing, `as`) do not decide it, and a binding no use decides is a point; a
compound product or quotient (`area * indoor / 20R`, `indoor * 2m`, `1 / indoor`)
does not guess and is an error naming both readings.
When `t - rise` is the only use relevant to its kind, the compiler warns that
the result could be a point or a difference. Write `rise` in kelvin or as a
subtraction of two points (`25°C - 5°C`) to settle it.
When its uses disagree the compiler warns, naming both: the binding stays a
point, as a temperature written in a unit is, and each difference use reads
it as a difference, as it would the literal. A point moves by a
difference, and differences add, subtract and scale. Adding two points
(`t1 + t2`), comparing a point with a difference (`rise >? 5°C`; write
`5K`) and scaling a point (`start*2`, `-start`) are errors with fix-its; for
an average write `mean[t1 t2]`, which is a point (`mean` takes quantities too,
exactly for exact ones, and `mean[a b]` calls it with the array, as a string
literal after a function does). A number
times the unit is a point (`c*°C`), and in a compound unit the unit counts one
degree (`4J/(g*°C)`). Dividing by a temperature unit gives the reading in that
unit (`t/°C`, `t/K`). `as` converts each as what it is: `(20°C as °F)` is
`68°F` and `((25°C-5°C) as °F)` is `36°F`. A difference prints in the first point's
unit. Plain kelvins (`300K`) have no offset and can stand for either; a plain
`float64 * Temperature` annotation holds kelvins and drops the offset scale.

Thermal insulation uses `R` (US, `ft^2*°F*hour/BTU`) and `RSI` (`m^2*K/W`), with
`RValue` as the dimension for annotations. `ft`, `yd`, `mile`, `BTU` (International
Table), `kJ`, `kW` and `kWh` are in `units` too:

```dewy
from units import inch, ft, m, K, W, BTU, °F, R, RSI, RValue
let layers:array<float64*RValue> = [0.68R 5.5inch*4.2R/inch 0.17R]   # R per inch times thickness
let wall = layers.sum                                 # R values in series add
printl"{fmt'.2f'(wall/1R)} {fmt'.3f'(wall/1RSI)}"     # 23.95 4.218
let u = 1/wall                                        # U-factor
printl"{fmt'.3f'(u/(1W/(m^2*K)))}"                   # 0.237
let rise = 70°F - 30°F                                # a difference, so it can scale
printl"{fmt'.1f'((100ft^2)*rise/wall/(1BTU/hour))}"  # 167.0
```

`1RSI` is exactly `52752792631/9290304000*R`, from the unit definitions. A reading in
place of the difference (`area*70°F/wall`) is a compile error that names the fix.
A parameter with no annotation keeps that check; a `float64*Temperature` parameter holds
kelvins, so a reading passed to one counts from absolute zero.
`sleep` takes a time, `sleep(300ms)`, and waits whole nanoseconds, counting time the machine is
suspended; a plain number is rejected, and `sleep(1day)` points to `sleep(24hour)`, since a day is a
calendar period (see [Time and dates](#time-and-dates)). `sin`, `cos` and `tan` take an angle, `cos(45°)`, reduced
exactly in whole turns. A float angle gives a `float64`; an exact one gives a
`float64` rounded to fixed's 32 fraction bits until `fixed` exists. A plain
number is rejected too, and so is `@sin` as a function of one: radians are
`x*rad` (`rad`, `radian` or `radians` from `units`, 1/2π turn as a fraction
within 1e-31 of it, so a float angle rounds once). `asin`, `acos`, `atan` and
`atan2` return a `float64 * Angle`, so `sin(atan2(y x))` composes directly;
`atan2` and `hypot` also accept two quantities of the same dimension
(`atan2(dy dx)` gives an `Angle`, `hypot(a b)` keeps that dimension). Conversions involving `rad`
display as decimals, while retaining the exact fraction internally. In shader code a quantity is
its plain canonical number (an angle counts turns), and `sin` is the GPU's.

## Time and dates

Time needs no import. `now` returns a `ClockReading` holding two clock samples: subtracting readings measures
elapsed time on a monotonic clock that a wall-clock step cannot move, and adding a
time gives a deadline on that clock. `.nominal` is the wall clock, an `Instant`:
keep that one, since a reading has no meaning in another run.

```dewy
let start = now
work
printl"took {now - start}"              # took 125ms
let dt = (now - start) / 1s as float64  # float seconds, explicitly
let deadline = now + 5s
loop now <? deadline { poll }
let stamp = now.nominal                 # 2026-10-24T12:00:00.25Z
```

`monotonic` is the monotonic sample alone, a `MonoPoint`. After `import time`,
`time.elapsed(@work)` calls a zero-argument procedure once and returns the
`Duration` between the monotonic samples taken before and after the call.
`sleep`, `within` and deadlines count
actual time, including time the machine is suspended.
Provider checks run at entry only when the program reaches a clock operation:
`now` checks both providers; `monotonic`, `sleep`, `within`, `select`, ticker
and timed channel waits check the suspend-inclusive monotonic provider; and
`today` checks only the wall provider.
A lost wall synchronization appears in a reading's status;
printing it adds `? (unsynchronized)` to the nominal label. An unknown accuracy adds `?`.
If a later wall read fails, it retains the last sample and prints `? (stale)`.

`Instant` counts nanoseconds on one continuous axis in 128 bits, so it reaches any
date anyone needs, and `Duration` is the difference of two. `+` and `-` take durations
and time quantities: `t + 90minute`, `d <? 5s`. Comparing a duration with an exact
time quantity never rounds or narrows that quantity: `d <? 1ns/3` with `d:Duration = 0s`
and comparisons beyond the stored 128-bit range remain exact. A constant time is a `Duration` where one is wanted, so `let total:Duration = 0s`, `totals[k] = 0s` and
`f(90s)` work, and `totals.get(k) ?? 0s`; one known only at run time goes through `convert<Duration>`. `d/1s` is an exact `rational`, `d/3`
an exact quantity, `d//7` a `Duration`; a divisor known only at run time may be zero, so
that result also has `OutOfRange`, and a constant zero is a compile error. In `*` and `/` with a physical quantity, a `Duration` acts as its exact `Time` quantity (`rate * elapsed`, `power * elapsed`, `distance / elapsed`). A constant
quantity off the nanosecond grid (`t + 1ns/3`) is a compile error; at run time such a sum
is `Instant | OffGrid`.

A stored time can name its own positive, exact tick. For example,
`Instant<tick=1ns/3>` counts thirds of a nanosecond from the same epoch as
`Instant`. `Duration<tick=1ns/3>` stores differences on that grid. Equivalent
ticks name the same type. Both use 128 bits by default, and adding `width=64`
selects an eight-byte count. Comparisons across grids are exact, including at
the limits of either width. Such an instant prints exactly: a decimal tick extends RFC 3339's
digits (`2026-10-24T12:00:00.00000000025Z`), and any other tick prints the whole nanoseconds and the
exact rest (`2026-10-24T12:00:00Z + 1/3ns`), as does a label before 1972, when UTC ran at another rate.

```dewy
const t = instant"2026-10-24T12:00:00Z"
let start = t as Instant<tick=1ns/3>
let finish = start + 1ns/3
printl(finish - start)                  # 1/3ns
printl(convert<Instant>(finish) is? OffGrid)  # true
```

Use `as` when the value or the source type proves the conversion fits.
`convert<T>` checks the destination tick and width at run time and returns
`OffGrid` for a fractional count or `OutOfRange` for a count beyond that width.
Rounding a finer stored time to whole nanoseconds returns the signed loss as
an exact time quantity.

`quantize` puts a time on a grid, naming the rounding (`'nearest_even'`, `'nearest_away'`,
`'floor'`, `'ceil'` or `'toward_zero'`), and gives back what was lost, signed so that the
original is the value plus the loss. The tick is `1ns` unless given:
`let [d lost] = quantize(1ns/3 rounding='nearest_even')` gives `0s` and `1/3ns`, and
`quantize(t rounding='floor' tick=1s)` takes an `Instant` or `Duration` to a whole second. An `Instant`'s
tick above a second counts on the UTC clock, so `tick=1minute` lands on `:00` (a leap second counts as
the start of the next minute), and before 1972, when UTC's offset was not a whole number of seconds, it
counts from the axis's origin. A
float time is `quantize`d to enter, with `OutOfRange` for NaN and the infinities. `convert<Duration>(q)`
takes an integer or rational time that is exactly on the grid, giving
`Duration | OffGrid | OutOfRange` instead of rounding. A floating time cannot use
`convert<Duration>`, even when it lands exactly on a nanosecond: use `quantize`
with an explicit rounding mode and take the reported loss. `t.ticks(1s)` counts down to a grid: `[count remainder]`, with the remainder at
least zero and below the tick, so `-0.25s` is `-1` and `750ms`.
Arithmetic that leaves the 128-bit range (±5.39×10²¹ years) ends the program with a report.

```dewy
let t = instant"2026-10-24T12:00:00Z"   # checked while compiling, then a plain value
printl"{t + 90minute}"                  # 2026-10-24T13:30:00Z
let d = date"2027-01-31"
printl"{d + 1day} {d.year} {d.weekday_name}"  # 2027-02-01 2027 Sunday
printl"{d.add(1month overflow='clamp')}"      # 2027-02-28
printl"{(date"2026-12-25" - date"2026-10-24") / 1day}"  # 62
printl(age(date"2000-02-29" on=date"2027-02-28"))       # 26

const meet = zoned"2026-10-26T09:00[America/New_York]"
printl"{meet + 1week}"    # 2026-11-02T09:00:00-05:00[America/New_York]: the same local time
printl"{meet + 168hour}"  # 2026-11-02T08:00:00-05:00[America/New_York]: exactly 168 hours
printl"{(meet + 1week).nominal - meet.nominal}"  # 169hour
```

`Instant<width=64>` and `Duration<width=64>` hold a word each, for huge columns; they cover
September 1684 to April 2269. `convert<Instant<width=64>>(t)` narrows, giving `OutOfRange` when
it does not fit and, for a constant, a compile error; `packed as Instant` widens. Their
arithmetic, with each other or with quantities like `1ns`, gives the value or `OutOfRange`, since that range is reachable. A compact result
is checked after the arithmetic, so a large elapsed time that moves an instant
back into range succeeds. An on-grid result outside 64 bits gives `OutOfRange`
even when the elapsed time exceeds 128 bits.

An interval is a range: `[a..b)`, `[a..b]`, `(a..b]`, `(a..b)`. A range over anything ordered
that is not an integer (an `Instant`, a `Date`, a time, a fraction, text) is a `Range<T>` holding
its two ends as written, with `.first`, `.last`, `.includes_first`, `.includes_last` and
`.is_empty`; `x in? [a..b)` tests it, and it prints as written. It is not a list of its points:
**Provisional:** a Date range loops by calendar days, as an integer range loops by integers:
`loop d in [date"2024-02-28"..date"2024-03-02")` visits February 28, February 29 and March 1.
Stored Date ranges loop too. Other ordered ranges cannot be walked, and a written step
is only for integer ranges so far.
`ranges.intersection(a b)` returns the common range or `none`, respecting both endpoint
flags. For `Range<Instant>`, `intervals.measure(r)` gives a `Duration` between its bounds;
`intervals.same_set(a b)` compares the nanosecond points included, so `[a..b]` and
`[a..b+1ns)` can have the same set while remaining different written ranges. Import
`@lib/ranges.dewy` and `@lib/time/intervals.dewy` under those names to use these functions.
`intervals.union(a b)` and `intervals.difference(a b)` return arrays of ranges; union merges
only when no nanosecond point is missing between them.
The measure of a reversed, empty range is `0s`.

`instant"..."`, `utc"..."`, `date"..."`, `zone"..."` and `zoned"..."` with constant text are
checked while compiling: a date that does not exist, a leap second that never happened, a
local time in a daylight-saving gap or repeated hour are compile errors that say what to
write. Passing, they are plain values. The same calls on runtime text return the failure as
a value (`Instant | ParseError | InvalidFields | OffGrid | OutsideCoverage`). As RFC 3339 allows,
a space may stand for the `T` before a time (`2026-10-24 12:00:00Z`). A zone in brackets, as
`zoned` writes it, reads with `zoned(text)`; `instant(text)` says so rather than link the zone rules. `utc"..."` keeps a
`:60` label, and `.nominal` gives its instant. A UTC label before 1961 is outside coverage, and
such an `Instant` prints as a TT label.

`1day`, `1week`, `1month` and `1year` are calendar periods, not lengths of time: they need a
date or a zoned time. `date + 1day` is the next calendar day; `date + 1month` is `Date |
InvalidDate`, since not every month has a 31st, and `.add(1month overflow='clamp')` or `'next'`
says what to do. `date(year month day)` builds a date at run time, `Date | InvalidDate`, since not every month
has a 29th. `date - date` is a `Period` that knows its dates. Its `.total_days` is an exact `int`, so `a + (b - a) =? b`
holds even for the earliest and latest representable dates. It also gives `.years`,
`.months` and `.days` by completed anniversaries and months. `age(born on=date)` counts completed
anniversaries, to today when `on` is left out; a 29 February birthday counts on 1 March in a common year (or pass
`leap_day='february_28'`).

Adding or subtracting an exact elapsed time from a zoned value keeps its zone.
For example, adding 100ms to 01:59:59.900 just before a spring clock change
can give 03:00:00. A runtime fraction of a nanosecond gives `OffGrid`.

Mixed periods compose in order: `1month + 2day` and `2day + 1month` are different recipes.
Adding either to a `Date` or `ZonedDateTime` applies each step in sequence; a month that lacks
the requested day still gives `InvalidDate`.
`LocalDateTime` follows the same calendar steps and keeps its time of day; its
`.add(1month overflow='clamp'|'next')` resolves a missing date explicitly.
An elapsed time moves a `LocalDateTime` with no zone to meet: `local"2026-10-26T23:00" + 90minute`
is `2026-10-27T00:30:00`, whole days carrying into the date.
Subtracting two `LocalDateTime` values gives their wall-clock difference as a `Duration`, so
`a + (b - a) =? b`, but for elapsed time across a zone transition subtract zoned values.
A `TimeOfDay` takes none, since a sum past midnight would have to guess its day.
For a zoned month add, `.add(1month overflow='clamp')` takes the last day of the month and
`overflow='next'` takes the first of the following month, keeping the local time.

A zoned add that lands in a gap or repeated hour gives `ZonedDateTime | Gap | Ambiguous`, and
naming the policies makes it a plain `ZonedDateTime`: `fold='earlier'` or `'later'`, and
`gap='preserve_displacement'` (02:30 in a one-hour gap becomes 03:30) or `'next'` (03:00). They
can be arguments (`zoned(text zone=z fold='later')`), or settings for a scope: `$time.fold =
'earlier'`, `$time.gap = 'next'`. A constant zoned time or `const` operand is proved while
compiling, so it needs neither.

For every reading of a repeated local time, pass `fold='all'`: `zoned(text zone=z fold='all')`
and `local.in_zone(z fold='all')` return the candidates in instant order, including a
one-element array for a unique time. `gap='skip'` returns `none` for a missing local time;
otherwise it returns the resolved value or an unresolved fold. The same policies work with `zoned.add(1day ...)`.
When both are passed, the result is an array or `none`. These explicit policies do not
alter the ordinary single-result call's type.

`$time.zone = 'America/New_York'` at the top of the entry file supplies the default
zone. At the top inside a function or block, it sets the zone for that scope's
calls and tasks and restores the caller's policy on return. A literal outside such a
scope cannot know which caller's policies it runs under, so it reads none: one that
names its zone and a local time that happens once compiles anywhere. A non-entry file's
header applies only when that file runs as the entry; its functions can still
set their own policies. `'system'` reads the
name of the machine's zone when the program runs, and `'build'` pins the zone of the machine building it.
`today` is the date there, and `zoned(s)` reads text that names no zone there; with no zone set each warns, naming what it assumes. `strict_today` is the careful `today`: `Date | AmbiguousToday | UnknownToday`, where `.dates` holds the dates the clock's error bound spans near midnight, and `.message` says why there is no date (a clock reading before 2017; a system that gives no error bound, which for now is any but Linux). A machine with no zone to read reads as UTC, and the program says so once on standard error. A literal cannot assume a zone. Zone rules are not the machine's: each
Dewy version ships its own (IANA data in `lib/time/rules`), so a program means the same thing
anywhere, and a program links them only if it reaches a zone operation. For an urgent law change
or test data, `$time.rules = 'urgent.bin'` in the entry configuration names a pack beside that file,
made with `tools/time/gen_rules.py`. A literal pack setting at the top of a function
embeds that pack and installs it for the function's calls and tasks; `main` can
choose between such profiles at run time. A `Zone` retains the pinned pack in
which its name was resolved, even after that scope returns or another pack is
active. A new name resolution uses the active pack. Existing zones never
silently resolve their names again. A scoped zone source is likewise retained
by zones resolved inside it; existing zone values keep their source. Paths selected from arbitrary runtime
strings are not yet supported. Zone literals under scoped packs or sources are also
explicitly deferred; use the ordinary fallible `zone(text)` or `zoned(text)`
form in those profiles. `$time.zone_source = 'host'` there follows the machine's own
zone files when the program runs instead (under `TZDIR`, else `/usr/share/zoneinfo`), so a
`zoned` literal is a compile error; a machine without a zone's file keeps Dewy's rules and says so once.

`d.format("EEEE d MMMM y")` writes a value by a pattern of Unicode's date letters, in English: `y`
year; `M` month, `MM` with a zero, `MMM` and `MMMM` by name, `MMMMM` its initial; `d` day; `D` day
of the year; `E` to `EEE` weekday (`Tue`), `EEEE` (`Tuesday`), `EEEEE` (`T`), `EEEEEE` (`Tu`); `L`
and `c` the same as `M` and `E`; `H` hour; `h` and `a` a twelve-hour hour and AM or PM; `k` hour 1
to 24, `K` 0 to 11; `m`, `s`; `S` fraction digits; on a zoned time the offset and `VV` zone name.
A one-letter name (`MMMMM`, `EEEEE`) writes but does not read. The offset takes TR35's forms: `X` `-05` or `+0530`, `XX` `-0500`,
`XXX` `-05:00`, `XXXX` and `XXXXX` the same with seconds when the offset has them, each `Z` at zero;
`x` to `xxxxx` the same with `+00` for zero; `Z` to `ZZZ` `-0500`, `ZZZZ` `GMT-05:00` and `ZZZZZ`
as `XXXXX`; `O` `GMT-5` and `OOOO` `GMT-05:00`. Other letters go in quotes (`'T'`). A letter the value has no field
for is an error, while compiling for a constant pattern. An `Instant` writes in UTC. `date(text
"d/M/y")`, `time_of_day(text "h:mm a")` and `local(text pattern)` read by the same letters, all of
the text, with no guess: `yy` is not a form, so a two-digit year does not read; a date reads only
with its year, month and day (or its year and `D`), `h` and `K` only beside `a`, and a weekday or day
of the year the date does not fall on is an error. `instant(text "dd/MMM/y:HH:mm:ss xx")` reads text that gives its offset, and
`zoned(text "y-MM-dd HH:mm" zone=z)` reads in `z` (or the zone the text names by `VV`, or the
scope's), checking any offset against the zone, under the same `fold=` and `gap=` as `zoned(text)`.
Historical offsets with seconds print those seconds in `XXXXX`, for example `-00:43:08`.

A zoned time reads as `.date`, `.time_of_day`, `.local`, `.year`, `.month`, `.day`, `.hour`, `.minute`,
`.second`, `.nanosecond` and `.weekday` (0 is Monday).
Its `.offset` is an `Offset`, a four-byte fixed UTC offset to the second; a zoned value is 32 bytes.
**Provisional:** civil field types carry their ranges: month 1–12, day 1–31, weekday 0–6,
hour 0–23, minute and second 0–59, and nanosecond 0–999999999. A `UtcLabel` permits second 60.
These refinements can prove indexing and parameter bounds without caller runtime checks. `t.in_zone(z)` shows an `Instant` in a zone.
**Provisional:** it returns a plain `ZonedDateTime`, using the TZif footer rule beyond the last
transition and the zone's first (local mean time) offset before its first. Before UTC's 1961
coverage, it projects the instant's TT civil label; it does not make ancient `Z` input valid.
The coverage-checked projection remains private pending its public name.
`time_of_day"09:30"` is a `TimeOfDay`, and `local"2026-11-01T01:30"` or `d.at(t)` a `LocalDateTime`,
with no zone and so no moment yet: `l.in_zone(z fold='later')` gives the moment, under the same
policies as `zoned`.

## Exact large integers

```dewy
main = ():>void => {
    let value:bigint = 123456789012345678901234567890
    printl"{value*value}"
    printl"{bigint(2)^256}"
    let parts = (-value).divmod(7)
    printl"{parts.quotient} {parts.remainder}"
    printl"{int("-00042") ?? 0} {int("12x") ?? 0}"  # -42 0
}
```

`bigint` is built in: it names `int`'s arbitrary-precision form and is the same
type, so nothing is imported, any integer converts to it (`bigint(word)`), and
an oversized literal fits it. Decimal and all supported based literals work,
including digit separators; their digits are converted at compilation.

`int(text)` and `bigint(text)` read decimal text and return `bigint | NotAnInteger |
TooManyDigits`: an optional leading `+`/`-` and ASCII decimal digits, leading
zeros accepted, no whitespace or separators. Invalid text gives `NotAnInteger`,
more digits than `max_digits=` allows `TooManyDigits`; both are kinds of
`ValidationError`. `base=` reads another base from 2 to 36 (`int("ff" base=16)`).

`+`, `-`, `*`, unary `-`, comparisons, `//` and `%` mix with signed and
unsigned machine words in either order. Division rounds down and the remainder
has the divisor's sign; the divisor must be proven nonzero.
`.divmod(other)` gives both as `[quotient remainder]`. Parenthesize a negative
numerator as `(-value)//other`: Dewy's unary minus binds below multiplication
and division.

`and`, `or`, `xor` and `not` operate on bits with infinite two's-complement sign
extension, including mixed signed/unsigned machine words. Thus `not bigint(0)`
is `-1`. Prefix `~` is `not` binding as tightly as unary minus: `~flags & 3`
is `(not flags) & 3`. `<<` and `>>` take a nonnegative `int64` count; right shift rounds down
for negative values, so `bigint(-3) >> 1` is `-2`. Shifting beyond all magnitude
bits yields `0` for nonnegative values or `-1` for negative ones. Negative shift
counts are errors: a constant one at compilation; a signed count is proven
`>=? 0` by facts (`if n >=? 0`), an error where unproven, or a check where the scope allows one. Shift compound assignments (`<<=`, `>>=`) work too, as do
`&=`, `|=`, `and=`, `or=` and `xor=` (on integers, booleans and sets).
`a and= f()` means `a = a and f()`, so on booleans `and=`/`or=` short-circuit:
`f()` runs only when it can change `a`.

`^` (also `.pow(nonnegative_exponent)`), `.abs` and `.gcd(other)` operate exactly;
`gcd(0 0)` is zero and `0.pow(0)` is one. `.to_int64` and `.to_uint64`
return an optional word, never silently truncate. `.to_float32` and
`.to_float64` round to the nearest floating value, with ties to even; overflow
produces signed infinity. Interpolation formats decimal text. Values are
independent copies and can be dictionary keys.

Fixed-width intermediates widen without allocating a big integer. Convert a word
with `int(word)` when the calculation needs an unbounded intermediate width.
The inherited `big` module is a separate approximate-number library for idle games.
[The exact-integer example](../examples/exact_integers.dewy) computes
100!, a binomial coefficient and signed long division.

## Exact fractions

```dewy
kelvin = (celsius:rational):>rational => celsius+273.15
main = ():>void => {
    $runtime_checks
    let half = 1/2

    printl"{half+1/3}"  # 5/6
    printl"{(2/3)^(-3)}"  # 27/8
    printl"{kelvin(20)}"  # 293.15
    printl"{0.1/3} {1/3+0.5}"  # 0.0(3) 5/6
    printl"{(rational("-7/3") ?? 0).floor}"  # -3
}
```

A rational is kept in lowest terms with a positive denominator, which `=?`,
hashing and printing rely on (`round` uses it without a runtime assertion). A
program reads `q.numerator` and `q.denominator` but cannot write them: it builds
a new value instead (`q = 2/2`, `q = rational(n d)`). The same holds for the
fields of `UtcLabel`, `ZonedDateTime`, `ClockReading` and `Path`, and for any
library type's own `_` fields.

`rational` is the exact fraction type, built in like `int`. Dividing two
integers with `/` gives a `rational`, including mixed
signed/unsigned words, and the full-width values are preserved. `4/2` is still
a fraction value, formatted as `2`. Use `//` for a whole-number quotient.
Floating operands retain floating division. Decimal literals are exact
fractions unless their context is floating: `0.1 + 0.2 =? 0.3` is true, `1.0/2`
equals `1/2`, and `1.25e2` is `125`. A float annotation, a floating operand beside the
literal, a `float64` parameter or field, or a later float written to the
unannotated binding the literal initializes makes it a `float64` when compiling:
`let acc = 0.0` followed by `acc += dt` with `dt:float64` declares a `float64`,
inside a lambda too. A read-only binding of a constant decimal (`let drag = 0.98`,
module-level constants, and unannotated record-field defaults) adapts at each use
just as the literal itself does: a `float64` constant in floating arithmetic, and
exact in `=?`, with integers, or when printed. An exact comparison (`=?`, `not=?`)
that reads a binding made `float64` by a later write warns, since the change can
flip its result: idiomatic code states the representation (`let acc:float64 = 0.0`),
which the editor's fix-it inserts.
Among overloads, a decimal literal takes an exact parameter before a float one.
An integer promotes to `rational` wherever one is
expected: arguments, results, record fields and container elements.
Constant fractions and decimal literals are reduced at compilation; a constant
zero divisor of `/` is a compile error.

`rational(numerator denominator)` takes integers; the denominator defaults to
one. A nonzero denominator is the caller's obligation, as a divisor's: a
literal, a guard (`if d =? 0 return ...`) or a power of a positive base
(`rational(digits 10^k)`) proves it. From text, `rational(text)` reads an integer or `numerator/denominator`
and `rational(numerator denominator)` two decimal integers; both return
`rational|none`, `none` for invalid text, including a zero denominator.
Decimal points and base-ten exponents are accepted exactly: `rational("19.99")` is `1999/100`, and `rational("2.5E-2")` is `1/40`; written as decimals, they print as decimals (`19.99`, `0.025`), as decimal literals do. Whitespace inside the text is not accepted.

Values keep a positive denominator and coprime `int` parts. Zero is `0/1`.
A part is a machine word while it fits and grows into a big integer beyond, so
arithmetic never overflows. Division and the constructor normalize signs and
common factors. Read `.numerator` and `.denominator` without assigning
noncanonical parts directly.

Values print the way they were written. A whole number prints as an integer. A
value made from decimal literals (and integers) prints as a decimal: `0.1+0.2`
is `0.3`, `kelvin(20)` above `293.15`. When its digits never end, the repeating
block goes in parentheses: `0.1/3` is `0.0(3)`, `2.5/7` is `0.3(571428)`; a block
longer than 64 digits prints as a fraction instead (`0.1/97` is `1/970`). A
value made from written fractions (`1/3`, `rational(1 4)`) prints as
`numerator/denominator`. Where both take part, it prints as a decimal when the
digits end, otherwise as a fraction: `19.99*(8/100)` is `1.5992`, `1/3+0.5` is
`5/6`. How a value prints never changes the value: `0.5 =? 1/2`, and both are
the same dictionary key. `rational<int64>` prints the same way. Under `fmt`, a width alone adds
no digits, `fmt'>7'(rational(120))` being `    120`. A fixed-point pattern (`f`, `%`) rounds
it exactly, half away from zero, to the decimals it shows, so `fmt'.2f'(rational("0.075"))` is
`0.08`; `e` and `g` format the `float64` it converts to.

A `rational` binding without an annotation that a loop carries through `*`, `/`
or `^` gets a warning: its parts can grow every iteration (`balance *= 1.05`,
Newton's `x = (x+2/x)/2`, `step /= 2`), so a long loop slows down and prints a huge
number. The value stays exact; annotate `float64` (or another explicit
representation) where it is declared if an approximate result is fine (the
editor offers the fix). Sums (`total += 0.1`), whole-number factors (`n*3`),
lone reciprocals (`1/x`) and annotated bindings (`let q:rational = ...`) do not
warn.

Arithmetic `+`, `-`, `*`, `/`, comparisons, and unary minus work with fractions
and integers in either order. `//` returns an `int` floor quotient;
`%` returns a `rational` remainder with the divisor's sign. `.divmod(other)`
returns both. `.floor`, `.ceil` and `.round` return `int`, as `floor(q)`,
`ceil(q)`, `trunc(q)` and `round(q)` do, and `int(q)` truncates toward zero. All four give an
integer back unchanged, however large. Exact numbers round as people do, a half away from zero:
`round(5/2)` and `round(2.5)` are 3, `round(-2.5)` is −3. Floats follow IEEE
754 instead, a half to the even neighbour: `round(f)` is `2.0` for
`f:float64 = 2.5`. Both take `rounding=` to choose the rule: `'nearest_away'`,
`'nearest_even'`, `'nearest_toward_zero'`, `'nearest_up'`, `'nearest_down'`,
`'floor'`, `'ceil'`, `'toward_zero'` or `'away_from_zero'`, as in
`round(f rounding='nearest_away')`. The five nearest modes choose where a
half goes; the other four direct every non-integral value. Time's `round`
and `quantize` use the same nine modes. `.abs`, `.reciprocal` and `.pow(signed_exponent)` return
fractions. `abs`, `min` and `max` of fractions (an integer beside one included) are
exact fractions, and `sign(q)` is an `int`; beside a float they give a float. A nonzero divisor of `/`, `//` and `%` is an obligation, as an
integer division's, when the divisor is an integer or a constant (`x/n` after
`n not=? 0`, `x/0.5`, `1/r` after `r >? 0` or `r <? 0`, and `a/b` after `b not=? 0kg` for an exact quantity). A unit (`d/cm`,
`t/°C`), a quantity constant (`let e = 3s` then `d/e`) and `rational(a b)` with `a` known
nonzero are nonzero divisors. Any other rational divisor computed at run time, a zero
denominator and negative powers of zero fail: they are compile errors by
default, and panic under `$runtime_checks`; a base tested nonzero (`if q =? 0
return ...`) takes any whole exponent. Zero to the zeroth power is one. Copies are independent, and
normalized values can be dictionary keys.

`.to_float32` and `.to_float64` round the exact ratio once, to nearest with
ties to even. They handle very large parts without first rounding the numerator
and denominator separately. Overflow produces signed infinity; underflow can
produce signed zero. A float annotation, parameter, or operand supplies a
floating context. An explicit conversion also works, for example when passing
an exact time step to a vector or rendering API:

```dewy
let step = (1/60).to_float32
let movement = vec2(step 2.0*step)
```

`rational(x)` of a `float32` or `float64` is the float's exact binary value
(`rational(f)` with `f:float64 = 0.1` is `3602879701896397/36028797018963968`);
NaN and infinity fail (a compile error by default, a panic under
`$runtime_checks`). Floats never become fractions implicitly. Inferred


decimal bindings hold fractions unless a float is written to them later, which
makes them `float64` from the start; annotate `float32` explicitly.

`rational<int64>` is the explicit fixed-width form: normalized `int64` parts.
Its `+`, `-`, `*`, `/`, `^` and negation return `rational<int64> | Overflow`,
`Overflow` when the exact result does not fit the parts; handle it with `is?`
or `match`. Comparisons and printing work as for `rational`. A word integer or a
constant fraction initializes it (`let third:rational<int64> = 1/3`), and it
widens to `rational` or a float wherever one is expected. A runtime `rational`
narrows explicitly: `rational<int64>(q)`, or `rational<int64>(numerator
denominator)` like `rational(...)`, returns `rational<int64> | Overflow`.
The two-part constructor requires a proven nonzero denominator; `Overflow`
reports parts that do not fit, not division by zero.

```dewy
main = ():>void => {
    let total:rational<int64> = 0
    loop i in [0..30) {
        let next = total+1/3
        if next is? Overflow exit(1)
        total = next
    }
    exit((if total =? 10 42 else 2))
}
```

[The exact-fraction example](../examples/exact_rationals.dewy) computes
harmonic sums, dice probabilities and exact time steps.

## Records and collections

A scalar nominal record can declare a compiler-only `$__drop__` hook, a
function assigned to the tag, like a Python dunder method, with no parameters
and a `void` result:

```dewy
let released:int64 = 0
Ticket = type of [id:int64
    $__drop__ = ():>void => { released += id }
]
```

Without a copy hook, such a record is move-only. Fresh construction creates an owner; a whole local
can transfer at a proven last use, including into a direct function parameter
or return value. A later read, an alias or a loop backedge can prevent that
proof. `.copy()` cannot duplicate a drop-only owner. Every initialized owner
runs its hook once at lifetime end, including replacement, return, loop exits,
compiler-controlled panic and process termination through `exit`. A construction
that fails before completion does not run the incomplete value's hook.

Inline records may contain other owning records. Cleanup runs the outer hook
first, then fields in reverse order. During construction, only completed fields
are cleaned up on failure; the incomplete outer hook does not run. Structural
copyability includes every field; synthesized moves recursively transfer fields.
An unboxed field of a structural owner can transfer at its own proven last use.
Sibling fields remain usable and are cleaned up on the path that retains them,
including panic and early exits. A later read of the moved field or the whole
record prevents a move-only transfer. Fields beneath an outer lifecycle hook
cannot transfer independently, because the hook may read them.

An owning record can also hold growable arrays, strings and records holding
them. These fields are shared handles: a move transfers them, and the buffer is
released when its last holder is dropped, after the hook runs. This is how a
move-only record shares storage with another, as an `spsc` queue's two ends share
their ring. Arbitrary-precision `int` fields use the same retain/release
cleanup, including inside records, growable arrays and nested arrays. The last
array holder releases managed elements, including `int` and `rational` payloads.
Elements with lifecycle hooks in resource arrays must still be inline.

A `[T U]` tuple holding owners is an owner the same way a record without hooks
of its own is: it can be returned, and `let [a b] = pair()` unpacks it into
separately owned bindings, each dropped once by its own binding (a `_` position
is dropped at once).

Optional owner fields use their presence tag: `none` drops nothing, and a
present value transfers or copies through its payload's lifecycle. Recursive
records use owning boxes with exactly-once cleanup. Copyable recursive records
copy their boxes eagerly; completed children remain protected if a later box
allocation fails. Move-only payloads make their recursive container move-only.

Fixed arrays of owners copy eagerly through element hooks and transfer elements
through move hooks. Cleanup runs in reverse element order, including only the
completed prefix when construction fails. Stable readonly iteration borrows the
elements in both default and release builds. A move-only element makes its array
move-only; nonempty owner arrays require explicit element construction.

Growable arrays and dictionaries can also own inline resource elements. They
copy live elements eagerly; copied dictionary keys are hashed and inserted again.
Move-only elements make their container move-only. Growing a buffer and compacting dictionary entries relocate storage without
calling copy or move hooks. `pop` transfers its result; replacement, removal and
`clear` drop removed values exactly once. Vacant dictionary slots are not live
values, even if their bytes are zero. Array cleanup visits live elements in
reverse order. Stable readonly iteration borrows elements without copying.
Resource arrays must construct new elements with `push` or `insert`, rather
than expose uninitialized elements with `resize`.

The current implementation requires inline record/scalar/fixed-array resource
elements and a proven no-failure drop summary. Scalar mutation and literal-string logging are supported; unknown calls
and potentially failing formatting are rejected. Hooks cannot be called or
referenced directly. `$__copy__` and `$__move__` hooks are assigned the same way;
they take no parameters and return the record's own type
(`$__copy__ = ():>Ticket => Ticket[id]`). An explicit `.copy()` runs its
hook even on a fresh temporary, which is then cleaned up separately.
Copy borrows a readonly receiver;
move consumes the source and skips its outer drop. Both currently require a
proven no-failure summary. Hooks may change the abstract value: the compiler does
not assume their results equal their inputs. Inherited roles run once on the
parent portion, composing the child's added fields; a declared child
role overrides that role. Generic records instantiate their declared hooks for
each concrete type; structural generic records compose their fields' hooks.
Generic functions cannot implicitly duplicate a move-only type argument.
A method marked with the compiler-only `$__consume__` takes its receiver: the
call moves the owner in (at its proven last use, like any owning argument), and
the method owns and drops it. It may write the fields of that object, its own, and its
drop hook sees what it wrote; that changes no caller's place, so the call also works on a
temporary or on a value a `spawn` captured. Other methods borrow their receiver.
A union with an owning alternative (`Permit | Stop`, `Reserved<T> | Closed<Reserved<T>>`)
is an owner: dropping it drops its active alternative, a widening or a return moves
it, and copying it copies the active alternative (a move-only alternative makes the
union move-only). A `match` binding, a name narrowed by `match` or `is?`, or the value
`or_throw` gives takes the owner out at the union's proven last use; on every other path the union keeps it, and
each owner drops once whichever path ran. A later use of the union, or of the narrowed
name, prevents the transfer.
Global owners and foreign entry points with owners remain unsupported.
Ordinary records and collections keep their existing value and copy-on-write behavior.

A snapshot closure capture copies its value or transfers it at a proven last
use. A move-only capture makes the closure move-only, including when stored in
a record or array or passed through a generic function. Copying a copyable
closure runs its captures' copy hooks; cleanup drops owned captures once, in
reverse order. Callable conversions cannot erase these ownership restrictions.
A `spawn` body is the exception: it runs once, and its task owns what it captures,
so a move-only value captured there is moved into the task and dropped once, when
the task finishes, before its group joins. The body can pass a captured owner on
to a function that takes ownership, at its proven last use; a later read, loop
backedge or defer prevents it, and a closure that can run repeatedly cannot.
An explicit `$capture @owner` borrows the owner's place without taking ownership.
Borrowed owner captures currently require a local closure used only by direct
calls; copying or escaping such a closure is conservatively rejected. Generic
closure literals with owner captures and partial application of owners remain
unsupported; ordinary generic functions and nongeneric closure literals work.

```dewy
Point:type = [x:int64 y:int64=22]
main = () => {
    let point:Point = [x=20]
    let original = [values=[20 22]]
    let copy = original
    copy.values[0] = 99
    let [y x] = point
    printl(x+y)  # 42
}
```

`Point[20 22]` explicitly constructs a named record. `[x=20]` uses the expected
record type and its defaults, and so does a positional `[20]`, which gives the
fields in order, as `Point(20)` would: in an annotation, an element of
`array<Point>`, a dictionary value or an argument. A field without a default must
be given, except an optional one (`next:Node?`), which defaults to `none`; leaving
out a required field is an error naming the field. When every field has a default, the type's
bare name where a value goes constructs it, as `Origin()` would: `let p = Origin`.
The name stays the type in `Origin[...]`, `Origin.member` and `is? Origin`.
Without an expected type, named fields infer an anonymous record. A field takes its value's
declared type, refinement included: with `c:Count`, `[cells = c]` is `[cells:Count]`, as a
parameter's, annotated binding's, field's or declared result's contract gives it (an `if` or
`??` whose arms one contract admits keeps it). A literal, arithmetic or a guarded value gives the
plain type, as does a contract naming another binding, and `c as int64` keeps a field plain.
Anonymous record types agree by field names and types, even
when written in a different order, so one prints with its fields in name order wherever
it was written: `printl([y=2 x=1])` prints `[x=1 y=2]` (its JSON keeps a literal's written
order where the writer sees the literal; see `to_json`). So a positional
literal cannot fill one of two or more fields, whose written order its type does not keep:
`let e:[symbol:uint8 depth:int64] = [a b]` is an error asking for `[symbol=a depth=b]`. One converts to a shape whose integer fields
differ only in width (`[x:int]` where `[x:int64]` is wanted), each such field the
proven narrowing a scalar `int` gets, or are floats (`[x:float64]`), each converted
as a scalar integer is. Their shape can also be written directly in
an annotation:

```dewy
sum = (point:[x:int y:int]):>int => point.x+point.y
main = () => {
    let point = [y=22 x=20]
    printl(sum(point))  # 42
}
```

Inline shapes work in parameters, returns, nested fields, collections, optional
values and function types. They share type identity with inferred anonymous
records. Named records remain distinct types; use a named declaration when fields
need defaults. A default may use earlier fields, as in
`Span:type = [start:int64 stop:int64=start]`: given values are evaluated first,
in written order, then the defaults in field order. Inline fields may also refer to a generic function's type parameters.

Records can contain optional values of their own type, including through other
records and unions. Lists and trees keep ordinary value semantics:

```dewy
Node:type = [value:int next:Node?=none]
sum = (node:Node?):>int => {

    let cur = node let total = 0
    loop cur is? Node { total += cur.value cur = cur.next }
    return total
}
main = () => {
    let original = Node[20 Node[22]]
    let copy = original
    if copy.next is? Node { copy.next.value = 100 }
    printl(sum(original))  # 42
    printl(sum(copy))      # 120
}
```

Copies remain independent when nested values change. The compiler manages
recursive storage automatically; no pointer syntax or manual allocation is
needed. A recursive type must admit a finite value: `next:Node?` can end with
`none`, whereas `next:Node` alone cannot. A union alias may name itself the same
way: `Packet:type = int | array<Packet>` holds an `int` or an array of packets,
built from literals (`let p:Packet = [1 [2 3]]`), taken apart with `is?` and
`match`, and ended by its `int` (or an empty array). A union alias with type
parameters cannot name itself, and neither can a type with nothing else to
hold (`A:type = array<A>`, `B:type = B | int`). Recursive values also support equality,
dictionary keys, formatting and JSON conversion. Private callback captures keep
their copy semantics inside these values; `$capture @name` still opts into sharing.
Recursive managed layouts cannot cross the C ABI; use an explicit C pointer
representation at that boundary.

Declare type parameters before a function's parameters or a record's fields:

```dewy
first = <T>(items:array<T>):>T|none => if items.length >? 0 items[0] else none
Box:type = <T>[value:T]
Values:type = <T>(array<T>)
main = () => {
    let words:Values<string> = ["hello" "world"]
    let box = Box<string>["Dewy"]
    printl(first(words))
    printl(box.value)
}
```

Calls normally infer the type arguments; `first<string>(words)` supplies them
explicitly. A call used as an argument, directly or as an element of an array
literal argument (`column<Choice>([text("y")])`), takes the receiving parameter's
type when all candidates agree on that type. This also applies to methods, qualified calls
and named arguments; disagreeing overloads supply no such context. Type applications nest, as in `Pool<Box<int64>>`, and work on imported
names such as `models.Box<string>`. Generic type aliases wrap their definition in
parentheses. Each concrete function/type is specialized by the compact compiler;
this adds no universal boxed-value representation. Defaults can use the bound
type parameters, and generic functions can return closures or structural records.
A bare literal takes what the expected result gives its parameter:
`let x:Box<Choice> = box('resume')` makes a `Box<Choice>`.
Generic constructors infer collection and record literals too: `Box([20 22])`
holds an integer array, and `Box([x=20 y=22])` holds an anonymous record. Other
fields can supply context for an empty collection or a callback's parameters.
Within a function, later writes can settle an initially empty container's element
type: `let box = Box([]); box.value.push(42)`. An empty container with no evidence
for its element type still needs an annotation, such as `Box<array<int64>>[[]]`.
A binding that starts as `none` takes the type of its writes, and a use that
meets another value before any write settles it the same way: after
`best = none`, the test `best is? none or x >? best` makes `best` an `int?`
when `x` is an `int`. An empty `d = []` that the same block later indexes
with a key that is not an integer (`d[w] = 0` with a string `w`) is a
dictionary from that key's type to its values'; an integer key leaves it an
array.
Aliases also work as type values: a record alias can construct `Alias[42]`,
an alias of a number, bool or text type converts as the type does (`Ratio(2)` for
`Ratio:type = float64`), and an integer alias exposes `.min` and `.max`. The editor completes these
bounds and shows their integer type on hover; `end` inside brackets hovers as
`int64`.

A type argument can also be an integer, a value carried in the type. Inside the
body its parameter reads as that compile-time constant, and the value is part of
the type: `Ring<string 4>` and `Ring<string 64>` are different types.

```dewy
Ring:type = <T N>[
    first:T
    capacity = ():>int64 => N
]
let r = Ring<string 64>["a"]
printl(r.capacity)   # 64
```

Integer literals and compile-time integer constants can be such arguments:
`const CAP=64`, then `Ring<string CAP>`. A constant computed by ordinary pure
code works too, as does an imported constant such as `sizes.CAP`. Equal integer
values select the same specialization, regardless of the constant's integer
storage type. Integer arguments currently fit `int64`; a larger constant is an
error, and a run-time binding cannot be a type argument.

Integer parameters also work inside array lengths and shape contracts:

```dewy
Buffer:type = <T N>[values:array<T length=N>]
first = <N>(values:array<int64 length=N>):>int64 => values[0]
let buffer = Buffer<int64 3>[[4 5 6]]
printl(first<3>(buffer.values))
```

A record's fields, aliases, function parameters and results can use the bound
integer. Lengths and bounds are checked after specialization, so a mismatched
array is a compile error without runtime checks. An integer parameter also
works in a scalar refinement, such as `int64<(<? N)>`, and in shaped lengths
`length=[R C]`. A constant offset (`length=N + 1`) is supported. Fixed lengths
keep their ordinary positive-size limits. Their arithmetic stays exact through
intermediates outside `int64`; a noninteger length is an error. Supply the
integer argument explicitly when only a length or refinement mentions it; a
record argument such as
`Buffer<int64 3>` can supply it through ordinary type inference.

A type parameter can name a default for a use that leaves it out: with
`Box:type = <T=int64>[v:T]`, a bare `Box` is `Box<int64>`. A library type can offer a choice by
name: `Instant<width=64>` is the type its module declares as `Instant_width_64`, so
`Name<option=N>` always names `Name_option_N`.

A function's omitted default argument takes part in inference: with
`smallest = <T K>(a:array<T> key:((T):>K) = (x:T) => x):>T?`, the call `smallest([3 1 2])`
infers `K = T` from the default `key`.

Generic functions can also be specialized as values: `let convert = @identity<int64>`
stores a callable, including functions imported from Dewy or core modules.
Passing `@identity<int64>` directly as a callback works too. If several overloads
remain after specialization, give the value a callable type to select one.
Without explicit type arguments, an expected callable type can infer them.

Local closures use the same generic syntax and inference:

```dewy
main = () => {
    let count = 0
    let next = <T>(value:T $capture count) => { count += 1; [value=value count=count] }
    let other = @next
    $runtime_assert(next(20).count =? 1)
    $runtime_assert(next("hello").count =? 2)
    $runtime_assert(other(false).count =? 1)
}
```

All specializations of one closure use its private captured state. Copying the
closure copies that state independently; `$capture @name` in its parameter list
keeps sharing explicit. A generic closure can be returned, stored in records or
collections, and forwarded through another generic function. Its concrete calls
use specialized code and the existing closure environment, without a runtime
type dictionary. `next<int64>` selects an ordinary callable value; assigning that
value follows the same independent-copy rules as other closures. An expected
callable type can select the specialization too. Defaults run against the
closure's captured state after explicitly supplied arguments, in parameter order.

A module's handle to its own generic function stays generic the same way:
`bisect = @bisect_right` makes `bisect` another name for `bisect_right`, so
`bisect([1 2 4] 3)` and `bisect(["a" "c"] "b")` both call it.

`<T of Number>` takes only subtypes of `Number` for `T` (a literal argument takes the
first member it fits). The generic block also declares values: `<n:int>`,
`<side:PositiveInt>` or `<side:int<(>=? 1)>>` names an integer that a shape or the call gives.
An argument's shape gives it at entry, `<n:int>(row:array<int length=[n]>)`, whatever
an outer `n` holds; a value only the result names is given by each successful return,
`<side:PositiveInt>():>array<0|1 length=[side side]> | error`, which owes the square
and `side >=? 1` there, and the caller knows both. A value no shape gives is the
call's: `find_marker = <W:int<(>=? 1)>>(chars:array<char>)` is called
`find_marker<4>(chars)`, `W` is that number while compiling, the call owes `W >=? 1`,
and leaving it out is an error that asks for it.
An explicit value for one an argument gives checks that argument, `first<3>(row)`;
one only the result names is the body's choice, so `get_grid<5>()` is an error that
suggests annotating the receiving binding, `let g:array<0|1 length=[5 5]> = get_grid() or_throw`.

A program function named as a library method, with the same kind of first argument,
takes over `x.name` on such values throughout its module, and warns, naming both.

Record types and record literals can declare methods: `name = (params) => body`
rows among the fields. Inside a method, a bare field or method name is that
member of the object the method was called on; there is no `self`. A parameter
or local of the same name hides the member.

```dewy
Span:type = [
    start:int
    stop:int
    width = () => stop-start
    grow = (by:int) => { stop += by }
]
counter = (start=0) => [
    value=start
    increment = () => (value += 1)
]
main = () => {
    let s = Span(3 7)
    s.grow(2)                       # s is 3..9
    let c = counter(40)
    c.increment()                   # a zero-argument method called for its effect keeps its ()
    printl"{s.width} {c.value}"     # 6 41
}
```

A method that assigns or grows a member, places one with `@`, or calls a method
that does, changes its object, so it is called on a variable, field or element:
calling it on a const or a temporary value is an error. Other methods work on
any value. A type's method that reaches no member, nor calls one that does, is
static: it is also called on the type, as `Span.unit` for a row
`unit = ():>Span => Span(0 1)`. Copies of an object carry its methods and stay
independent. Printing an object shows its fields, not its methods. A type's
methods are not stored in its values and are not constructor fields; methods of
a generic type use its type parameters, and imported types bring their methods.
A literal's methods keep what they capture from the enclosing function, as
closures do. A function written inside a method may read members but cannot
change them yet. Methods are not values yet (`@c.increment` is an error), and
types with methods are declared at module level. Minted types such as `type of
error & [...]` take methods too, which also reach the members the type inherits,
from a parent in any module;
a method of a type with minted children cannot change its object yet.

A type's method may state a condition on its object, last in its parameter list:
`pop = (length >? 0):>T => items.pop()`. The object's fields and members are in scope,
and the caller proves the condition, as for an array's `xs.pop()`: `if q.length >? 0`
or `loop q.length >? 0` before `q.pop()`, and a write to `q` in between ends what the
check proved. `<…>` around a condition reads as parentheses would, `pop = (<length >? 0>):>T`.
A condition always contains an operator: a single name is a parameter, `(open)`, or a
position-only one, `(<open>)`, so a flag's condition is written out,
`close = (open =? true)`; `if d.open`, `if not d.open`, `and` and `or` of flags, and
comparisons with `true` or `false` prove one. A condition may relate parameters,
`swap = (i:int64 j:int64 i not=? j)`; one about a single parameter goes on its type,
`i:int64<0 <=? i>`. A method that changes its object needs the condition at entry; the
caller still knows it afterwards only where the method proves it at every exit: `push`
keeps `length >? 0`, but one check proves one `pop`. Hover and errors show the condition
as written. Only a type's declared methods take one; a function,
or a record literal's method, puts it on a parameter's type.

```dewy
PQueue:type = <T>[
    items:array<T> = []
    length = ():>int64 => items.length
    push = (x:T):>void => items.push(x)
    pop = (length >? 0):>T => items.pop()
]
main = () => {
    let q = PQueue<int64>[[4 5]]
    loop q.length >? 0 { printl(q.pop()) }   # 5, then 4
}
```

Custom records can define arithmetic and indexing with ordinary functions:

```dewy
$runtime_checks   # store[i] checks its index, as an array's

Point:type = [x:int y:int]
__add__ = (a:Point b:Point):>Point => Point[a.x+b.x a.y+b.y]

Store:type = <T>[values:array<T>]
__index__ = <T>(store:Store<T> index:int64):>T => store.values[index]

__setindex__ = <T>(@store:Store<T> index:int64 value:T):>void => {
    store.values[index] = value
}
```

`a+b` uses `__add__`; `store[i]` uses `__index__`; indexed assignment uses
`__setindex__`. The setter is the compact core's mutation counterpart to the
index getter. These are normal generic functions, and explicit calls still work.
Operators find declarations in either operand's defining module, so importing a
record type is sufficient. Built-in scalar operations keep their built-in behavior.

| Operation | Record protocol |
| --- | --- |
| `+`, binary `-`, `*`, `/` | `__add__`, `__sub__`, `__mul__`, `__truediv__` |
| `//`, `%` | `__floordiv__`, `__mod__` |
| `^` | `__pow__` |
| unary `-` | `__unary_sub__` |
| `=?`, `not=?` | `__eq__`, `__ne__` |
| `<?`, `<=?`, `>?`, `>=?` | `__lt__`, `__le__`, `__gt__`, `__ge__` |
| `<<`, `>>`, `xor` | `__lshift__`, `__rshift__`, `__xor__` |
| `and`, `or`, `not` | `__and__`, `__or__`, `__not__` |

Comparisons must return `bool`. When absent, `not=?` derives from `__eq__`,
and `<=?`, `>?`, `>=?` derive from `__lt__`. Derived comparisons preserve written
operand evaluation order. Arithmetic compound assignments reuse the corresponding
operator. Floor protocols receive the written divisor, including literal powers
of two; the built-in shift/mask optimizations do not change custom operands.
Record `and`/`or` operators are ordinary eager calls: both operands evaluate once
in written order. Built-in boolean `and`/`or` retain short-circuit evaluation;
machine integers use bit operations. Power uses `__pow__` and keeps bitwise
`xor`/`__xor__` separate.

Dictionary and set keys can define `hash` alongside their record type:

```dewy
Key:type = [id:uint64 label:string]
__eq__ = (a:Key b:Key):>bool => a.id =? b.id
hash = (key:Key):>uint64 => key.id.hash

```

Equal keys must return the same hash; here both operations use `id` and ignore
`label`. Importing the type is enough for collection operations to find its hash
function, including generic keys. A type's `__eq__`, `__ne__`, `hash` and
`__as__` belong in the module that declares it: one written in another module,
taking only types from elsewhere, is a compile error naming the module to move
it to, since containers and other modules would not use it. Ordinary keys without a custom hash use the
library's default hashing. A union or optional value's `.hash()` is its
member's. `hash` gives the same value in every run, but a
dictionary places its keys by a hash keyed with a secret drawn from the operating
system once per process (a custom hash's result is mixed under it), so keys
crafted to collide cannot slow it down; iteration follows insertion order
regardless.

Equality and hashing defined in a named record's own module also apply when the
record is nested inside an array, another record, an optional or a union. Thus
`[Key[7 "first"]]=?[Key[7 "other"]]` is true with the definitions above, and the
two arrays hash alike. An outer record's own protocol takes precedence over
comparing or hashing its fields. Without a custom operation, that operation
continues to use the fields. A callback can change global state; the value being
compared or hashed stays independent throughout the operation.
Only the operation being used is instantiated: a generic record can be compared
even when its hash function does not support that particular payload type.

[The bounded history example](../examples/history.dewy) uses a
[generic ring buffer written entirely in Dewy](../examples/ring.dewy),
including operator discovery through an imported type, nested edits and independent
rewind snapshots. A full ring replaces its oldest entry without shifting elements.

The bundled `Pool<T>` and `Heap<T>` are now available with ordinary Dewy type
annotations. A pool stores values under stable `Handle`s; removing an entry
invalidates its handle even when a later entry reuses the slot. A heap pops the
value with the lowest numeric priority. Both retain independent copies, like
arrays and dictionaries. [The entity-event example](../examples/entities.dewy)
uses them together:

```sh
python3 -m tools.core run examples/entities.dewy
```

Use `pool.has(handle)` or `pool.get(handle)` when an entity may have been removed.
`pool[handle].health -= damage` and `pool[handle].inventory[i].amount += 1`
update fields and nested collections. Custom indexed assignments read the selected
value, edit it, then write it back through the container’s setter. This also
composes through nested pools. Receiver indices and the custom key are evaluated
once and retained for writeback, even if the right side changes an index variable.
A selected import of a container type makes its indexing operators available.

Custom read/edit/writeback retains value semantics and can copy a managed
collection. The bundled `Pool` has a faster path for scalar field/element writes
whose indices and right side are ordinary reads or scalar arithmetic/boolean
expressions, such as `pool[handle].inventory[slot+1] += damage*multiplier`.
It updates the stored item directly,
validating the handle and retaining array bounds and copy-on-write checks.
Snapshots remain independent. Calls, overloaded operators and custom indexers
keep read/edit/writeback; for a function result, calculating `let damage = ...`
before the assignment makes the simple update available. For bulk iteration,
use `pool.items` when stable
handle lookup is unnecessary.

Arrays and records retain independent values when copied, including nested
managed fields. Arrays support indexing, `.length`, and methods such as
`.push(value)`, `.pop()`, `.pop(i)` (removes and returns the element at `i`),
`.insert(value i)` (inserts before `i`), `.clear()` and `.truncate(count)` (a
negative count panics). Inserting an element proves a following `.pop()` has
an element; `.truncate(count)` keeps the smaller of the old length and count.
Length-refined arrays support `.insert`, `.sort` and `.reverse`, checking the
result against the storage contract, as `.push` and `.pop` do. `fill(value count)` makes an array of `count` copies of
`value`: `fill(false n)`, `fill(uint8(0) 512)`, and with an annotation choosing
the element type, `let row:array<int64> = fill(0 n)`. `xs[1..3)` is an
exclusive-end slice; `xs[1..2]` includes index 2. A slice's bounds are proven
like an index (or checked under `$runtime_checks`). `xs[$clamp a..b)` instead
truncates them to the receiver, as Python's slices do: each bound is clamped
to `0..xs.length` and the end to at least the start, so `xs[$clamp 1..10)` of
three elements is `xs[1..3)` and `xs[$clamp 5..9)` is empty.

A member call that needs no other arguments may omit its parentheses: `xs.pop`,
`xs.sort`, `text.trim` and `shape.area` (for `area = (s:Shape) => ...`) call the
function, exactly as `xs.pop()` does. A record field of the same name wins and
is read, not called; a function with required arguments still needs them.

Style: a zero-argument call that gives a value drops its parentheses (`now`,
`xs.length`, `text.trim`), and one that returns `void` and is called for its side
effect keeps them (`numbers.close()`, `c.increment()`), so a side effect is easy
to see. The compiler warns where a call is written the other way: "write `f()`:
it is called for its side effect" and "drop the `()`". It stays quiet where the
parentheses are needed: calling a function value (`counter()`), a call whose
result is a function, a statement that discards a value (`xs.pop()`), and a name
inside an argument list, index or range, where a bare function name is the
function itself, not a call.

Low-level code can obtain an owned growable array's element pointer with
`.data()`. This first detaches shared storage, including containing arrays along
a field/index path, so existing value copies remain independent:

```dewy
Buffer:type = [values:array<int64>]
let original = Buffer[[20 22]]
let copy = original
let p = copy.values.data()
$unsafe p[0] = 42
# original.values is [20 22]; copy.values is [42 22]
```

An ordinary parameter's array (including a field or element of it) may supply
this pointer only when its uses are proved read-only. Writing through it, passing
it to a possible writer or letting it escape is an error: take `@xs` and pass
`@xs` to fill the caller's array, or first bind a local copy to work privately.
An explicitly `$unsafe` pointer extraction permits these uses with a warning
that the caller cannot see the writes. Taking the pointer itself needs no unsafe
boundary; dereferencing it still does. The compiler follows local pointer aliases,
offsets, pointer casts and direct read-only helpers. Opaque calls are possible
writers; the buffer of Linux `write`/`pwrite64` and `mem_copy`'s source are read-only.

The receiver's indices run once. A private closure capture keeps its independent
state when accessed this way; `$capture @name` still shares the binding explicitly.
The pointer is a low-level view: keep its owner alive and do not resize or replace
the array while using it. An ordinary iteration binding holds its own copy of the
element; use `loop @item` to edit storage.

Use `array<T length=N>` for a known, positive compile-time length:

```dewy
const WIDTH:int64 = 2
Pair:type = <T>(array<T length=WIDTH>)
let position:Pair<float64> = [10 20]
let copy = position
copy[0] = 30
let [x y] = position
```

These arrays store their elements inline, including inside records and dictionary
values. Copies are independent; nested strings and growable arrays retain their
copy-on-write behavior. Indexing, `.length`, loops, equality and positional
unpacking work as usual. Fixed arrays cannot grow or shrink. The length can use
integer constants and constant arithmetic; zero-length inline arrays are not
currently supported.
In a fixed-array context, `[]` initializes every element to its zero value;
otherwise a literal must supply exactly the declared number of elements.

An `array` of any element type with exactly two values (`bool`, `0|1`, `'#'|'.'`,
two-value integer unions, or two-variant simple enums) stays one byte per element
by default and accepts storage options `packed=false|uint8|uint16|uint32|uint64`
and `bit_order='lsb_first'|'msb_first'` (which requires `packed=W` and defaults
to `'lsb_first'`). Packed N-D arrays (`length=[h w]`) start each row on a whole
word `W` with zero padding. On `array<T packed=W>`, `.ptr` has type `ptr<W>`,
whole-array `count`, `any`, `all`, `index_of`, `=?`, `not` and unstepped range
fills operate word-wide, and `transmute` converts to and from `array<W>`.
Assigning between different storages of the same element type repacks (visible
to `$explicit_copies`); unannotated array parameters specialize per storage
without copying, while `@` parameters that name `packed=` require an exact match.

`[]` is underspecified, as `1` is: it takes its type from context. A `dict<K V>`
parameter, variable, field or result gets an empty dictionary, a set an empty set,
a record with defaults its defaults, and an array an empty array. Between
overloads it is an array, its default. With nothing to say which, it is a compile
error asking for the type where it is made.

`[int64 string]` is a fixed-length array with a type per position, Dewy's form
of a tuple: `let entry:[int64 string] = [7 "seven"]`. A constant index reads that
position with its own type (`entry[0]` is an `int64`, `entry[1]` a `string`);
any other index gives the union of the element types (`int64|string`) and is
proven in bounds like an array index. A write through such an index (`t[i] += 1`)
is made at the position the index holds, so it must be valid at every position
the index can reach, and for each member of a union position: `t[i] += 1` works on
a `[int64 int64|float64]`, and on a `[int64 int64|string]` is an error naming
position 1. A dominating `i =? 0` holds it to position 0, so `if i =? 0 {t[i] = 42}` works on a
`[int64 string]`. `.length` is the number of positions,
and `let [n name] = entry` unpacks it. It prints as an array, `[7 "seven"]`, and
is how implementation-language tuples such as `(str, u8[])` appear in Dewy. A
callback's literal result of values of different kinds, where the callee's type
parameter takes it, is such a tuple without an annotation: `rows.sorted(key=(r) =>
[-r.total r.name])` sorts by a `[rational string]` key. So is any literal of
values of different kinds that nothing gives a type: `[d int(n)]`, with `d` a
`string`, is a `[string int]`, which unpacks, indexes by position, prints and
passes to a `[string int]` parameter. Values one array type can hold stay an
array (`[1 2.5]` is an `array<float64>`). Such a tuple is fixed: `p[0] = "b"`
writes a position, but `p.push(2)` is an error whose help gives the type that
grows, `p:array<string|int> = ["a" 1]`.

A literal of sibling records (types minted in one family) keeps their
positions: with `Circle` and `Square` minted from `Shape`,
`let shapes = [Circle[r=1] Square[s=2]]` is a `[Circle Square]`, so `shapes[0].r`
reads a `Circle`, and it is accepted where an `array<Shape>` is expected. When
the rest of its block writes the binding (a push, an element store, `@shapes`,
any method call on it), its type is instead the union of its elements,
`array<Circle|Square>`. Straight-line code still knows its contents: after
`shapes.push(Circle[r=3])` in the same block, `shapes[2]` is a `Circle`. That
knowledge ends at any other write, inside loops and closures, after a push in a
branch, and past eight positions.

A single binding given sibling literals, `let s = Circle[r=1]` and later in its
block `s = Square[s=2]`, holds their union, `Circle|Square`, with a warning
suggesting an annotation (the union, or one of them if the other write is a
mistake). Which one it holds is followed from each write: `s.r` reads a `Circle`
until the write and `s.s` a `Square` after it. After a branch that may write it,
or in a loop that writes it, it is the union again (`match` or `is?` tells).
A binding annotated with a union of sibling records is followed the same way.

An ordinary `array<T>` remains growable. Assigning or passing one to a fixed-array
value checks its exact length at runtime and copies the elements. An empty
growable array therefore fails that check. Converting back creates a growable array.
Both conversions require the same element type and also support `as` casts.
Mutable arguments require the exact array type, so conversion cannot silently
redirect a mutation into a temporary copy.

Inline arrays also support read slices (`pair[..]`, `pair[1..]`), stepped
selections, index lists, masks and stored ranges. Their results are growable
arrays with independent values. Selection reads the inline storage directly
without first converting the entire source to a growable array. Bounds evaluate
after capturing the source value, so changing the source in a bound expression
does not change the value being selected.

Index lists and boolean masks can themselves be growable or inline arrays;
selection reads either directly. A bare `values[[]]` selects no elements.

The same selections support updates: `pair[..] = 0`, `pair[0..1] = [20 22]`,
`values[0, 2..] = 42`, `values[indexes] = replacements` and `values[mask] = 0`.
A scalar fills the selected elements; an array supplies exactly one replacement
per selected element. Boolean-mask reads, assignments and dotted updates also
work on N-D arrays of matching shape, selecting elements in row-major order as
a flat 1-D array and accepting a scalar or a 1-D replacement array. Updates
preserve the fixed length and independent copies, including nested managed
values and overlapping source/destination selections. They also work inside
record fields, dictionaries and custom containers such as `Pool`. As with
ordinary arrays, compound assignment to a selection needs an explicit loop.
Spreading inline arrays into ordinary arrays works. Converting a growable array
or spread literal to a fixed array requires its length to match:
`let pair:Pair<int64> = [xs...]`. A known length or a guard such as
`xs.length =? 2` proves a pair conversion. A decoded byte literal or the byte
view of a text literal has a known byte length, including non-ASCII bytes;
this does not equate byte length with character length. Otherwise, use
`$runtime_assert` before it or opt into the length check with `$runtime_checks`; a proven
conversion has no length check and can satisfy `& no panics`.

Array literals can spread arrays and sets: `[head... item tail...]`. Operands run
once, from left to right, and each spread appends its current elements before
the next operand runs. The result has independent value semantics, including
nested arrays and record fields. Expected array types flow into the literal,
so `let values:array<uint16> = [[]... set[]... 42]` works. Sets contribute their
members in insertion order, skipping removed members. Arrays also accept sets
in `.extend(values)`. A spread call argument fills positional parameters
(`add([20 22]...)`, "Functions and values"); spreading a record into named
arguments is not supported yet.

`+` never joins arrays: `[xs... ys...]` combines them, `xs.extend(ys)` appends
in place and `xs.push(y)` adds one element. On arrays `+` is reserved for
elementwise math; the dotted `.+` adds element by element today.

`out.extend(source[lo..hi))` appends a contiguous slice directly from the
captured source, avoiding a temporary slice allocation when the source and
destination have different roots. Bounds are checked before evaluating the
destination; both arrays retain independent value semantics. Self-appends keep
the slice-copy path so appending a small selection does not force a copy of the
entire source. Matrix slice reads use the same bulk append path for each row.

`xs.is_empty` tests for no elements, `xs.count(value)` counts the elements equal
to a value and `xs.count(f)` those a predicate accepts; `xs.any(f)` and
`xs.all(f)` test a predicate. `xs.map(f)` is a new array of `f`'s results and
`xs.filter(f)` one of the elements `f` accepts (a comprehension says either,
`[loop x in xs if f(x) x]`); `xs.reversed` is a new array in reverse order,
while `xs.reverse()` reverses `xs` itself. `xs.get(i)` gives the element, or
`none` when `i` is out of bounds (negative included). Any `int` index works, with nothing to prove: one beyond the `int64` range is out of bounds too. Without a predicate, `any` and `all` apply only to
an array of bools (`all(flags)`; the idiom for numbers is a comparison per
element, `all(xs .>? 0)`, part of the planned elementwise operators). There is no
`zip` or `enumerate`: a compound loop walks several sources in step,
`loop x in xs and y in ys {...}`, and `loop i in 0.. and x in xs {...}` counts
alongside (`[loop x in xs and y in ys [x y]]` collects pairs). A range counts in
its element type, as it does alone: `i` in `loop i in [0..xs.length) and x in xs`
is an `int64`.

Records compose similarly: `let tuned:Settings = [defaults... speed=12]`.
Later fields or record spreads replace earlier fields with the same name.
Every operand still runs once in source order, including overwritten values;
changes made by a later operand do not change an earlier captured record.
`[left... right...]` can combine records without any individually written fields.
The literal can infer an anonymous record shape, or take a named record type
from an annotation, function parameter, or return type, as other record literals do;
the type's constructor names it directly, `Settings[defaults... speed=12]`.

Inside an index or slice, `end` is the receiver's last index: `xs[end]`,
`xs[end-2..end]` and `xs[end,end-2..0]`. Nested brackets use their own receiver.
The receiver and its last index are evaluated once before the index expression;
strings count grapheme clusters, and a custom container's `end` is its `length` minus one.
`xs[end]` compiles exactly as `xs[xs.length - 1]`, so whatever proves one proves
the other. These forms also support array and custom
container updates. Ordinary array updates capture indices before the right-hand
side, then locate the destination again if that side resizes the array.

`new` inside brackets inserts an axis of length one, as NumPy's `newaxis` does,
on arrays, nested arrays and strings: `xs[new]` (or `xs[new ..]`) is `[xs]`,
and `xs[.. new]` wraps each element, `[[x0] [x1] ...]`. With more axes, spell
a whole axis `[..]` and place `new` where the axis goes: for `m = [[1 2] [3 4]]`,
`m[.. new]` is `[[[1 2]] [[3 4]]]` and `m[[..] [..] new]` is
`[[[1] [2]] [[3] [4]]]`. Indices and slices can sit beside it, `m[end new]` is
`[[3 4]]` and `m[[..] 0 new]` is `[[1] [3]]`, each `end` counting its own
axis. Axes after the last entry are kept whole. The result is a new nested
array; `new` on an NDArray is not supported yet, and the selection cannot be
assigned to.

`end`, `new`, `none` and `void` are reserved: none of them can name a
variable, function, parameter, field, method, loop or pattern binding, or import
alias. (`extern` and `intrinsic` are ordinary names; the forms are the `$extern`
and `$intrinsic` metatags, under "Foreign functions".)

Array literals take their element type from a function parameter, including
nested arrays and optional array parameters. For example,
`sum_words = (xs:array<uint64 length=2>):>int => xs[0]+xs[1]` accepts `sum_words([20 22])` without
element casts. Overloads compare element conversions and prefer the usual
integer or floating literal type when it fits. A literal outside a parameter's
element range is rejected. An already constructed array keeps its element type;
passing an `array<int64>` variable does not convert it to `array<uint64>`.

Generic integer-array inference takes precedence over converting integer
elements to float: `sum([20 22])` returns an integer, just as summing a named
integer array does. This also applies when literals mix with integer variables
or function results, in either order. Adding more elements does not by itself
make an array-specific overload lose to a generic catch-all. Typed elements
supply context for earlier literals too,
including range checks. Concrete narrow overloads still accept
fitting literals, and floating arrays still select floating overloads. An
unconstrained array made solely of machine-integer literals infers `uint64` if
any literal exceeds `int64.max`; the remaining literals must fit that type.

A mutable binding initialized with integer literals can take its array element
type from a later assignment or a typed use. For example, assigning an
`array<array<int64>>` to `let frontier = [[0 0]]` also makes the initial
coordinates `int64`. If two uses require different element types, annotate
the binding and use that type for the arrays assigned to it.

Equality and inequality also give an array literal the element type of the
value being compared, on either side. For example, `let words:array<uint8> = [0 42]`
can be followed by `words =? [0 42]` or `[0 42] =? words`. This includes nested
arrays, optional arrays, exact integers and record elements. Out-of-range
literals still fail, and separately constructed arrays keep their own types.
Integer and boolean array equality recognizes shared storage immediately and
compares narrow elements a machine word at a time. Floating-point arrays retain
element comparisons (`NaN` is unequal to itself and signed zeros compare equal),
and record arrays still call their value protocols even when storage is shared.
Binary operands evaluate left to right; changing a value while evaluating
the right operand does not change the left value already read.

`let [a b] = xs` unpacks arrays or tuple results by position, and `(a b) = ...`
is the same pattern; both also take several values (`let (a b) = pair()`). The
length must fit: several values, fixed arrays and `[T U]` are checked while
compiling, and an array's length is an obligation (exactly the names, or at
least them with a rest), proven from facts like an index's bounds (a length guard,
`if xs.length =? 2`, or a fixed length), or checked at run time under `$runtime_checks`.
An unpacking binding can take the result of a `match` or `if` expression.
Each arm that produces a tuple supplies the same number of positions. Their
types join position by position. An arm that returns, propagates an error,
breaks or continues supplies no values on that path.
`_` discards an element. `...rest` takes what the other names leave, anywhere in
the pattern and once per level, `[first ...mid last]`; a bare `...` drops it,
`[head ...] = xs`. For records, targets select fields by name, in any order;
`as` renames one, with any type on the field's name,
`[x as px  y:int64 as py] = point`, and takes a field apart,
`[banana as [carrot durian]] = box`. `=` in a pattern is reserved for defaults.
`[a b] = [b a]` swaps existing variables. When all the targets are local
`int` variables, a matching array literal gets `int` as its element type.
For example, in `[a b] = [i total]` an `int64` index `i` leaves `total`
free to exceed a machine word. Nested patterns work in declarations
and assignments:

```dewy
let [[left top] [right bottom]] = [[10 20] [90 80]]
[[left] [right]] = [[right] [left]]
let [[x] [y]] = [[x=20 y=1] [x=2 y=22]]
let [[team score] [_ other]] = ["red"->20 "blue"->22]
```

Each level follows its source type: arrays and tuples use positions, dictionaries
yield key/value pairs in insertion order, and records use field names. Dictionary
unpacking skips removed entries and requires exactly as many live entries as
targets (at least as many with a bare `...`; a dictionary's `...rest` is not
supported yet), an obligation like an array's; a dictionary literal that cannot fit,
`let [k v] = ["a" -> 1]`, is a compile error (`let [[k v]] = ...` takes its one entry apart). `_` can discard an entry or either member of a pair. The source evaluates

once, nested lengths are checked before destinations are written, and extracted
values keep ordinary value semantics.
A one-element loop pattern still unpacks: `loop [x] in [[20] [22]]` visits
20 and 22, while `loop x in [[20] [22]]` visits the two arrays. Every bracket
level is significant: `loop [[x y]] in [[[20 22]]]` unpacks a nested array.
The outer loop pattern may also use parentheses or braces. For example,
`loop {k v} in counts` unpacks the same pair as `loop (k v) in counts`
or `loop [k v] in counts`. These forms also work in comprehensions and
combined loop headers.

A declaration can annotate the whole source value, including nested and fixed
arrays, records and dictionaries. The annotation supplies context for literals:

```dewy
let [red green blue]:array<uint8> = [255 128 0]
const [[left] [right]]:array<array<int64>> = [[20] [22]]
```

`const` patterns evaluate their source once and make every extracted binding
read-only, at local or module scope. Copies made with `let` remain mutable.
Individual names can also have types in declarations, parameter patterns and
loop patterns:

```dewy
let [x:int64 y:float64] = [20 22]
loop [key:string score:float64] in ["red"->20 "blue"->22] { printl"{key}: {score}" }
```

Each annotation uses ordinary assignment conversions on the extracted value;
it does not change the source container's element type. For example, an `int64`
element can widen to `float64`, and `let [a:uint8 b:uint8] = xs` narrows elements known to
fit, while one that may not fit is an error. Types on discarded
`_` elements are checked too. Annotated patterns declare new bindings; use
unannotated patterns to assign existing variables. A nested bracket group
itself cannot have a type; annotate its names or the whole source instead.

```dewy
let values = [loop i in [0..10) i*i]
let selected = [loop value in values if value >? 20 value]
let lengths = [loop word in ["café" "🙂"] word->word.length]
```

A direct call can borrow an exclusive-end mutable slice, such as
`swap(@values[..mid) @values[mid..])`. Its callee must only inspect lengths and
read or write scalar elements, including through other checked direct calls;
it cannot resize, copy or retain the borrowed array. Bounds are checked, and
multiple mutable arguments from one array must have provably disjoint ranges.
Stable matching endpoints and ordered constant endpoints establish that proof.
Ordinary slice reads still produce values.

A scoped binary `parallel_range(2 ...)` can pass such disjoint slices to its
two branches. Each branch must be a single direct call selected by the index
being zero, followed by `return 0`. Mutable array captures stay borrowed until
both branches finish; they cannot escape into a stored or returned closure.
Read-only array inputs may be shared between branches without copying. The
checked callee must not mutate, copy or retain those inputs, and their ranges
must not overlap a writable range. Unknown footprints and overlapping writable
ranges are rejected.

Arrays can select elements with a stored `IntRange` or a stepped slice:

```dewy
$runtime_checks                  # each selected index is checked

let values = [10 20 30 40 50 60]
let evens = values[0, 2..]       # [10 30 50]
let backwards = values[5, 3..0] # [60 40 20]
let positions = [1, 3..5]
values[positions] = 42        # fill selected elements
values[0, 2..] = [1 2 3]       # one replacement per selected element
```

A missing endpoint extends to the array's end in the step's direction. `]`
includes a written endpoint and `)` excludes it. Empty selections return empty
arrays; every selected index must be in bounds, and replacement arrays must have
exactly the selected length. A scalar replacement fills each selected element.
These operations preserve independent copies, including overlapping assignments
such as `values[5, 4..0] = values`. They allocate no intermediate array of indices;
materializing a slice allocates the selected result. Read-only loops over a
contiguous array slice can iterate the selected range without that allocation.
Bounds still evaluate once, from left to right, and are checked before the body.
When the body can modify the source, iteration keeps the ordinary slice copy.
Contiguous slices accept the same assignments:
`values[1..3] = [10 20 30]`, `values[1..3) = [10 20]`, or `values[..] = 42`.
These assignments retain the array's length. Dotted updates such as
`values[1..3) .+= 10` also work on slices, stepped ranges, index lists and masks.
Known range endpoints and short index lists prove selected bounds and result
lengths. Boolean masks also work on N-D arrays: `let mask = img .>=? 3.0; img[mask]`
collects the selected elements in row-major order into a flat 1-D array, and
`img[mask] = 0.0`, `img[mask] = replacements` and `img[mask] .*= 2.0` update
them in place. Boolean masks require the source length or N-D shape; a known
mask also proves its selected count for result indexing and array replacements.
Mutating a selector or destination requires checking its current values again.
Stepped string slicing is not implemented.

Comprehensions are eager. Nested loops and block bodies work; every value a body
expresses is collected (`[loop i in xs {i i*10}]` collects two per element),
while `break`, `continue`, assignments and `void` calls do not emit a value. `key -> value` creates dictionary entries; duplicate keys take the last
value. A dictionary can also be written directly as `["a"->20 "b"->22]`.
A float key is never NaN, which equals nothing, so its entry could never be
found again: each float key given to a dictionary (stored, looked up, removed or
written in a literal) is an obligation. The same holds for set elements (pushed,
looked up, removed, written in a set literal or given to `set(values)`), and for
keys and elements that are records or tuples with float fields, unless the record
defines its own `__eq__`. Literals, converted integers, records built from them
and keys computed or tested under `$no_nan` are proven; any other follows the
obligation settings.

Straight-line `[loop i in [0..n) expression]` comprehensions over an `int64`
bound and `[loop x in values expression]` over ordinary or fixed arrays reserve
their output once. Combined index/value loops and simple local declarations in
the body work too. Array loops use the input snapshot's length, including when
callbacks replace the source. Plain values with an unchanged control index are
written directly by index; managed values retain incremental initialization and
cleanup. General loop bodies, filters and early exits keep the ordinary
collection path. This needs no annotation or explicit allocation code in the
program.

`values.insert_if_absent(key value)` adds an entry only when the key is missing
and returns whether it was added. An existing value and its iteration position
stay unchanged. Either way the key is then in the dictionary, as after a store, so
`d.insert_if_absent(k 0);` followed by `d[k] += 1` needs no other guard. This combines the lookup and insertion, useful for graph visits,
deduplication and registering entities:

```dewy
let visited:dict<int64 int64> = []
let queue:array<int64> = []
if visited.insert_if_absent(7 1) { queue.push(7) }
```

Both arguments evaluate once, in order, even if the key already exists; the value
argument is not lazy. Copies of the dictionary and inserted values remain
independent. `values.reserve(count)` reserves capacity for a known entry count
without adding entries or changing their order; arrays have `reserve` too.

An in-place update such as `values[key] += 1`, `values[key].x = 5` or
`values[key].push(v)` changes an existing entry; a missing key fails as
`values[key]` does, and nothing is inserted. Each key and index of the target
is evaluated once, from left to right: `d[next()]["x"] += 1` calls `next` once. Count with
`counts[key] = (counts.get(key) ?? 0) + 1` or
`if key in? counts counts[key] += 1 else counts[key] = 1`; the counter-progress axiom
proves either for 64-bit counts.
If the right-hand side changes the dictionary, the store finds the captured key
in the current dictionary again; if that key is gone, the update fails.
Compound updates keep the old entry value read before the right-hand side:
`d[k] += replace()` stores that old value plus the result into the current `d`.
The bare-call spelling `d[k] += replace` follows the same order.

`values.pop(key)` removes an entry and returns its value; a missing key fails
as `values[key]` does. `values.pop(key default=none)` returns the default for a
missing key instead. `values.remove(key)` returns whether it removed an entry.

`totaldict<K V>` is a dictionary with an entry for every value of a finite key
type. A boolean table covers `false` and `true`, and the empty dictionary covers
`never`. Literal unions and bounded integer ranges are finite as well. Integer key intervals may span at most 4096 steps
(4097 values) each; wider intervals are rejected. A literal lists every key, and the error names any
missing ones. A comprehension can supply the same coverage with
`[loop k in members(K) k -> value]` or by walking a `const` array known to
include every member. The same coverage proves direct reads from a plain
`dict<K V>` literal while every key is known to remain present. Repeating a key
is allowed. A `totaldict` has no `remove`, `pop`, or
`clear`. You can update an entry, pass it by place (`@table[key]`), or
replace the table with another complete value. A mutable parameter for the
whole table must preserve its total contract (`@table:totaldict<K V>`).
A plain `dict<K V>` parameter can take a copy by value.
A by-value `totaldict` parameter also accepts a plain dictionary while its
coverage is proven. Merging dictionaries of the same key type with `|` keeps
that coverage when either operand has every key.

```dewy
BasePrefix:type = '0b' | '0o' | '0x'
const RADIX:totaldict<BasePrefix int64> = ['0b' -> 2 '0o' -> 8 '0x' -> 16]
radix_of = (base:BasePrefix):>int64 => RADIX[base]
```

When `values.get(key)` is immediately tested against `none`, the compiler uses
a presence lookup without constructing the optional value. `is?`, `isnt?`,
`=?` and `not=?` keep their usual meaning, argument order and custom key callbacks.
Calls that use the returned value or supply a default still retrieve it.

For a dictionary whose values are optional, `get` adds an outer optional: a
missing key returns outer `none`, while a present key can hold inner `none`.
After checking the lookup result, bind its payload to check the stored value:

```dewy
let settings:dict<string int64?> = ["limit"->none]
let found = settings.get("limit")
if found isnt? none {
    let limit = found
    if limit is? none printl("limit is present but unset")
}
```

This also works for generic functions returning `T?` when `T` is optional.
A bare `none` means the outer optional is absent; wrapping an already-typed
optional value preserves it as a present payload.

`values.keys` returns the keys as a set and `values.values` the values as an
array, both in insertion order, skipping removed entries. A set has no positions:
`[values.keys...]` collects the keys into an array to index or sort, and
`loop key in values.keys` visits them without making the set. Both results are
independent values: editing one does not change the dictionary, and later
dictionary edits do not change an earlier result.

Dictionary loops and unpacking retain an insertion-ordered snapshot of the live
keys and values. Changing the source dictionary while iterating does not change
that input. With no removed entries, the snapshot shares the existing arrays;
after removals it collects only live keys and values, without copying or rebuilding
the dictionary's hash table. Combined and counted loops use the same ordering.

Dictionaries compare by their key/value associations, ignoring insertion order,
capacity and removed entries. This also holds when they are nested inside other
values. Their hashes follow the same rule, so dictionaries can be set members
or dictionary keys; changing a copy leaves an already-inserted key independent.

Sets retain distinct members in insertion order:

```dewy
$runtime_checks                  # the unpack checks the set has two elements

let tags = set["visible" "moving" "visible"]
tags.push("selected")
if "moving" in? tags { printl"moving entity" }
let active = tags & set["visible" "selected"]
let names = [loop tag in active tag]
let [first second] = active
let visited:set<int64> = set[]
if 7 not in? visited { visited.push(7) printl"first visit" }
```

`set<T>` supplies the element type for an empty literal or narrower numeric
members, and builds the set from an array literal or comprehension written for
it: `let seen:set<string> = [name]` is `set[name]`. Function parameters,
results and fields provide the same context. `set[loop ...]` and
`set[values...]` also work, with arrays or sets as spread operands. For example,
`set[existing... "new"]` preserves the first occurrence of each member,
`set(values)` makes the set of an array's elements, `set"0123"` the set of a
string's graphemes, and
`[existing...]` collects a set's members into an array. `push` adds a member.
Adding an existing member leaves its position unchanged. `remove(value)`
returns whether it removed a member, while `clear()` and `reserve(count)` work
like their dictionary counterparts. `.length`, `has`, `contains` and `is_empty`
inspect the set.

`a | b`, `a & b`, `a-b` and `a xor b` compute union, intersection, difference and
symmetric difference. Results keep surviving members from the left in order,
then any new members from the right. `s.values` is a fresh array of the members,
and `s.sorted` (with `reverse=` and `key=` as for arrays) an array of them in order.
For dictionaries, `d1 | d2` (or `d1 or d2`) keeps every entry of `d1` and adds
`d2`'s new keys; a shared key keeps its position and takes `d2`'s value. Equality and hashing ignore insertion
order, so sets can themselves be dictionary keys or set members. Copies remain
independent, including managed members and iteration snapshots. Counted/zipped
loops, comprehensions and unpacking use the same members and skip removed ones.

`pop(value)` removes and returns that member; `pop()` removes and returns a
member from a nonempty set. A missing member or empty set causes a checked
runtime failure. Use `pop(value default=none)` or `pop(default=none)` to receive
an optional value instead.

Repeated `pop()` calls use a retained tail cursor instead of collecting the set's
members each time. Arbitrary removals and internal compaction keep the cursor
valid, and copied sets retain independent cursor and member values.

`values.sorted` returns an independent sorted array; `values.sort()` updates
the receiver. `reverse = true` sorts largest first, and `key=` sorts by a key
function, such as a function handle, a closure or a partial operator:

```dewy
Player:type = [name:string score:int64]
by_score = (p:Player) => p.score
let players = [Player["Ada" 20] Player["Bea" 42] Player["Cal" 42]]
let leaderboard = players.sorted(key=@by_score reverse=true)
players.sort(key=(p:Player) => p.name.length)
```

Both orders are stable: equal keys retain their original order, so Bea stays
ahead of Cal. The key is computed once per element when
sorting is needed, then cached while integer positions are sorted. Records and
their managed fields keep ordinary independent-value behavior; modifying a
record in `leaderboard` leaves `players` unchanged.

Arrays order as text and Python lists do: element by element, the first that
differs deciding, and a prefix before what extends it. `[1 2] <? [1 3]`,
`[1 2] <? [1 2 0]`, and `[3 4] >? [1 9]` are true, so `pairs.sorted` sorts
`[lo hi]` pairs by `lo`, then `hi`, and `min`, `max`, `sort` and `sorted` work on
arrays of arrays. A tuple compares position by position the same way. The
elements need an order of their own (numbers, text, records with `__lt__`,
arrays and tuples of them); for any other order, sort by a `key=`. Comparing
element by element is the dot form: `[1 2 3] .<? [1 5 0]` is `[false true false]`.

`values.sorted_with(less)` returns a stable sorted copy and leaves the original array unchanged.
`values.sort_with(less)` takes a comparison function with two arguments for
orderings that depend on both values. It is stable too: values for which neither
argument compares less than the other retain their order. A comparator should
define a consistent ordering; use `key=` when a cached key expresses it.

`values.min_by(key)` and `values.max_by(key)` select one value without sorting.
They evaluate the key once per element and choose the first of equal keys.
The scan does not allocate a copy of the array tail, and the returned value
remains independent of the source. An empty input raises an error.

### Flattening nested arrays

For a growable array of arrays, `xs.flatten` collects the elements of the inner
arrays in order. Rows may have different lengths, and empty rows add no
elements. It removes one level of nesting, so an array of arrays of arrays
becomes an array of arrays.

```dewy
xs:array<array<int64>> = [[1 2] [] [3]]
printl(xs.flatten)                     # [1 2 3]
printl([loop r in xs loop x in r x])    # [1 2 3]
```

A comprehension collects one value per iteration. Use the nested loop form
when each outer iteration computes a sequence to collect from, with that
sequence as the inner iterable.

### Splitting a program into files

Put a record and the methods that maintain it in one file, then import its
type where you use it. For example, `calendar.dewy` can keep its own queue and
return `none` when the queue runs out.

```dewy
Calendar:type = [pending:array<int>
    next = ():>int? => {
        if pending.is_empty return none
        return pending.pop(0)
    }
]
```

The entry file can use the same type and methods after the move.

```dewy
from p"calendar.dewy" import Calendar

main = () => {
    let calendar = Calendar[[7 15]]
    loop true {
        let event = calendar.next ?? break
        printl(event)
    }
}
```

The guard and array read are checked together in `next`. A caller can use a
function's result contract and the facts the compiler derives about its
arguments and effects. A caller's own check helps a callee when it proves the
callee's requirement, such as a refinement on a parameter.

A `$runtime_assert` inside `next` can justify a bounds proof at that line and
still panic at run time. By default its module treats the assertion as local
handling. A caller in another module sees the possible panic and needs to prove
the requirement or opt in with `$runtime_checks`. When the condition is about
the calendar's internal queue, handle it in `calendar.dewy` with a guard that
returns `none` or an error, as `next` does above.

Generic code is checked where it is used: the body of `first = <T>(items:array<T>) => ...`
is checked for each type a call gives it, so a library's generics are checked
only when something instantiates them. Give a library file a `$test` that uses
each generic function and each member of a generic type with a concrete type,
so checking the library file checks them too:

```dewy
Box:type = <T>[value:T
    get = ():>T => value
]
first = <T>(items:array<T>):>T|none => if items.length >? 0 items[0] else none

$test
test_box = () => {
    $expect Box<int>[3].get =? 3
    $expect first([4 5]) =? 4
}
```

`dewy check box.dewy` warns once per file, naming the generic functions and
members that nothing in the check instantiates, and suggests such a test.

## Numeric arrays and matrices

Matrix slices carry their selected shape into subsequent indexing and dotted
operations. This includes exact stepped ranges and short index arrays whose
elements are each proven in bounds; stepped bounds use the visited positions,
not an unvisited written endpoint. Scalar and array assignments check each selected axis;
array replacements also need the selected element count. Stored selectors keep
their captured endpoints, including when an update's right-hand side changes
the destination. A changed selector needs its bounds established again.
Checked script-global shape facts survive builtin scalar/text printing;
formatters, argument evaluation and other calls still apply their write effects.

Dotted N-D operations prove trailing-axis compatibility from known shapes:
corresponding extents must match or one must be `1`. Each operand also needs
storage whose length matches its nonnegative shape. Shape annotations,
constructors and unchanged broadcast results carry these facts; incompatible
or changed storage is diagnosed at the operation. `a + b` and `a - b` of float or integer
N-D arrays need one shape, proven the same way: equal ranks and extents, or a
guard `if a.length =? b.length`.

The bundled numeric library uses ordinary value semantics. Make a matrix with
`zeros(rows cols)`, `ones(rows cols)`, `eye(n)` or `reshape(values rows cols)`.
`zeros`, `ones`, `rand`, `randn`, `fill` and `reshape` take one argument per
dimension, at any rank (`zeros(2 3 4 5 6)`); spread a shape to copy it,
`zeros(img.length...)`, `fill(0 img.length...)` or `reshape(values m.length...)`,
or to pass one made at run time whose type says each dimension is `>=? 0`
(`zeros(dims...)` with `dims:array<int64<(>=? 0)>>`). A shape passed whole,
`zeros([2 3])`, is an error that shows the call with its dimensions written out.
(Provisional.) An integer spreads as one argument, so `zeros(n...)` is `zeros(n)` and
`zeros(a.length...)` copies the length of a flat `a` as it copies the shape of an N-D one;
`ndim` of a flat array is 1.
An expected numeric element type sets the type of the zeros or ones. For example,
`let mask:array<0|1 length=[h w]> = ones(h w)` fills the matrix with integer ones.
Without an element type, both constructors use `float64`. An integer type
argument gives way to an annotated integer element type:
`let grid:array<0|1 length=[h w]> = zeros<int64>(h w)` makes `0|1` cells, as
`zeros(h w)` does.
`zeros<T>(n)` of another type fills every field with its default, or else its zero value;
a `T` that has none (a function, a field of type `int64<(>=? 1)>` without a default) is an error.

With two or more dimensions, `fill(value h w)` makes a shaped array.
For example, `fill(false 2 3)` makes two rows of three booleans. A type
annotation can choose the element type, as in
`let grid:array<0|1 length=[h w]> = fill(0 h w)`.

A two-dimensional shape annotation can collect a comprehension of rows.
For example, `let grid:array<0|1 length=[h w]> = [loop _ in [0..h) fill(0 w)]`
builds a grid with `h` rows and `w` columns. An inner comprehension such as
`[loop _ in [0..w) 0]` works as a row as well. A guard can establish a row
width that the checker cannot infer, or `$runtime_checks` checks it when
the grid is built. For a numeric grid, `grid[r][c]` reads or writes the
same cell as `grid[r c]`. A literal of rows collects the same way:
`let g:array<int length=[2 2]> = [[0 1] [1 0]]`. A shaped parameter, record
field or argument type collects written rows too: with
`take = (g:array<0|1 length=[2 3]>) => ...`, the call
`take([loop _ in [0..2) fill(0 3)])` passes a 2×3 grid, and `Grid[g=[[0 1] [1 0]]]`
fills a shaped field. Where the shape names its extents with words, the rows
give them, and their lengths must be known equal, as for `[xs ; ys]`.

A binding or function result that gives every extent supplies the width even
when its collection of rows is empty. For example, empty `rows` in
`let grid:array<int length=[rows.length 4]> = rows` makes a grid whose
`.length` is `[0 4]`. A full shape can also give `stack(frames)` its inner
dimensions when there are no frames. Arrays with no cells print as `[]`,
and `.length` gives each of their extents.

`[]` assigned where a matrix is held is the matrix with no rows and no columns,
of shape `[0 0]`, and prints as `[]`. Where its type gives the other dimensions and
leaves the first open, `array<int length=[_ 3]>`, it takes them: `[0 3]`. An
optional or a union keeps the shape its type states: in
`array<int length=[2 3]>?`, the matrix is a 2 by 3 one wherever it is present.
An empty literal takes the matrix's shape when the union has a single member
the literal can build, as in `let m:array<int length=[_ 3]>|string = []`.

An exact allocation count such as `size*size` in `fill(0 size*size)` may
exceed a machine word. If it exceeds `int64.max`, the constructor reports
out of memory. A successful allocation carries the length fact into
`reshape`, including when the dimensions appear in the opposite order.

Decimal literals are exact fractions unless their context is floating, so
`solve`, `inverse` and `det` (which take `float64` matrices) need float data:
annotate it (`array<float64>`), as below.
Each dimension of `zeros`, `ones`, `rand`, `randn` and `eye` carries the
obligation `>=? 0`, proven where the arguments show it (`zeros(2 3)`), and a
shape with more elements than an `int64` counts runs out of memory:

```dewy
main = () => {
    $runtime_checks
    let values:array<float64> = [3.0 1.0 1.0 2.0]
    let matrix = reshape(values 2 2)
    let saved = matrix
    matrix[0 1] = 4.0
    $runtime_assert(saved[0 1] =? 1.0)
    let solution = solve(saved [9.0 8.0]) or_throw  # approximately [2.0 3.0]
    let product = saved*eye(2)
    $runtime_assert(flatten(product) =? flatten(saved))
}
```

`or_throw` returns a failure from its enclosing function, so this example uses
`main` to report a failed solve and exit with its error code.

Array dimensions come from the gaps between elements. A space is level 0; one
line break or `;` is level 1; a blank line or `;;` is level 2. A gap takes the
highest of its line-break and semicolon counts. The lowest level present is
dimension 0, and each higher level adds a dimension. Thus `[1 2; 3 4]` is 2×2,
`[1; 2; 3]` and a one-per-line list are 1-D, and
`[1 2; 3 4;; 5 6; 7 8]` is 2×2×2. Levels cannot be skipped: `[1 2;; 3 4]`
is an error. Each row and block must have the same size; shape order is
outermost first.

The breaks after `[` and before `]` do not count. Comment-only lines are
ignored, as are breaks inside a comment, nested brackets or an expression
continued by a binary operator. Use `\` at each line end to wrap a 1-D list
with several elements per line. The formatter preserves blank lines in arrays.
A trailing `;` has no following element and makes no gap, so `[1 2 3;]`
and `[1; 2; 3;]` both stay 1-D.

A group or block that discards all its values contributes no element:
`[1 (2;) 3 4]` is `[1 3 4]`, and `[1 2 (f();) ; 3 4]` calls `f` and makes a
2×2 grid. Empty groups merge their neighboring gaps by the higher level.
Discarded record and dictionary entries still evaluate their field values, keys
and values in source order. Their operands are evaluated before constructing
the retained record or dictionary. Retained values keep the receiving field or
element type, including context-typed function parameters and floating literals.
Nesting and comprehension dimensions are still being designed; the existing
explicit `[xs ; ys]` row stack and comprehension behavior remain available.
A row stack's rows must have one length: `[xs ; ys]` checks without an opt-in
where that is known, as after `if xs.length =? ys.length` or with `ys` a
comprehension over `xs`; otherwise it needs `$runtime_checks`, which checks the
lengths when the grid is built.

`printl` shows an array of two or more axes as NumPy does, in the literal's own
layout: a row per line with its columns lined up, and a blank line more between
the blocks of each higher axis. `printl([1 2; 3 4;; 5 6; 7 80])` prints

```
[1   2
 3   4

 5   6
 7  80]
```

An array of more than 1000 elements shows the first and last 3 entries of each
axis longer than 6, with `...` between. Inside a list, a record or `to_text`, an
array prints exactly, on one line: `[1 2; 3 4;; 5 6; 7 80]`.

The shape belongs in the type: `array<float64 length=[m n]>` is a 2-D array,
`array<float64 length=[n]>` a 1-D one. In a parameter, a dimension named by a
word not yet bound binds it, and later mentions check it; an annotated `let`
checks its value's shape. The name is the extent itself, an `int64` that every
part of the function can use: the body (`p = (grid:array<0|1 length=[size size]>) => printl(size)`),
another parameter's shape or refinement, before or after it
(`at = (g:array<int64 length=[h w]> r:int64<(>=? 0) (<? h)>) => g[r 0]`), the
result type (`diag = (g:array<int length=[n n]>):>array<int length=[n]> => ...`,
`side = (g:array<int length=[n n]>):>int64<(=? n)> => n`), and an element's shape
inside a nested array (`rows:array<array<int length=[w]>>` beside `g:array<int length=[h w]>`).
For a multidimensional `fill` of an integer literal, a local used only for
cell access and then returned can take its cell type from the written result.
The compiler checks each cell write and the shape at the return as usual.
A nested element's shape names a dimension bound elsewhere; it does not bind one,
since an empty outer array has no element to take it from.
A word naming a constant (`const N = 8`), an unchanged module binding
(`size = lines.length`), or an unchanged captured local in a lambda is checked
against its value. A shaped parameter is a refinement: the caller must
prove the rank and stated extents, including dimensions shared with earlier
parameters. A known mismatch is a compile-time error; an unknown relation
needs `$runtime_checks` at the call. The function receives those shape facts,
and a shaped result gives its checked shape facts back to the caller. When a
helper returns a shaped array and omits its result annotation, the caller can
use the rank and extents shared by its successful returns, the least extent every
successful return proves (a helper that returns an error for empty input gives a
grid of at least one row), and that its axes are equal when each return is square,
even of different sizes.
For example, returning a grid built with `length=[size size]` lets the caller
read `grid.length[0]` and use that extent for both axes. Every N-D value's
elements match its dimensions (`size(grid) =? product(grid.length)`), whatever its
type says: a program cannot write an array's storage, so the only place it is
checked is where a program builds an array from its parts, `NDArray<int64>[data dims]`;
`reshape(data dims...)` checks the same at run time. A tuple element's written shape,
`[array<0|1 length=[n n]> int64]`, holds its rank and its equal axes the same way. A shaped
`@` parameter constrains its entry value; subsequent writes invalidate facts
about the value they replace. Taking a handle to a function with a shaped `@`
parameter still needs `$runtime_checks`; direct calls can prove its entry shape.
A record field's shape names sibling fields or constants, as
`Grid:type = [rows:int64 cols:int64 cells:array<float64 length=[rows cols]>]`: every
stored value is checked, every read knows it, and writing elements keeps it.
A one-dimensional field's length contract names a sibling's length the same way:
`Index:type = [keys:array<int64> values:array<string length =? keys.length>]`, or
`children:array<int64 length =? keys.length + 1>`. Such fields change together, in
consecutive statements: each pushes, inserts, pops, truncates, extends or clears one
of them on the same record, works in place, and the record is checked once, after
the last. The later statements' operands may not read the record or call a function.
A lone change, or a run that leaves the lengths unequal, is an error naming the paired
operation. Construction and replacing a whole field check the contract, and every
read knows it, so `loop i in [0..ix.keys.length) printl(ix.values[i])` checks no bounds.
A field's elements can be indexes of a sibling array, as
`Graph:type = [nodes:array<string> next:array<int64<(<? nodes.length)>>]`. As for a
self-length array, the elements are `int64` or `addr`, the bound is an upper one (`<?` or
`<=?`, with an optional constant offset) and also means `>=? 0` unless the refinement states
its own lower bound. Construction and replacing either field check every element; storing,
pushing or inserting into `next` checks the value against `nodes.length`, and `next.extend(xs)`
checks every element of `xs` once; and every read knows
the bound, so `g.nodes[g.next[i]]` and `loop e in g.next printl(g.nodes[e])` check no bounds.
Such a field can also carry a length contract, as an edge list's
`tail:array<int64<(<? names.length)> length =? head.length>`: it changes with `head` in runs,
each pushed or inserted value checked against `names.length` as the run goes.
The bound can also be on the elements of a field's lists, as an adjacency list's
`Graph:type = [names:array<string> edges:array<array<int64<(<? names.length)>>>]`:
construction and replacing a field check every element of every list; `g.edges[i].push(j)`,
`g.edges[i].insert(j at)` and `g.edges[i][k] = j` check `j` against `names.length`;
`g.edges[i] = row`, `g.edges.push(row)` and `g.edges[i].extend(row)` check every element of
`row` once; and every read knows the bound, so `g.names[g.edges[i][k]]`,
`loop e in g.edges[i] printl(g.names[e])` and `loop row in g.edges loop e in row ...` check no
bounds. A list's selector is a name, literal or arithmetic, as for any checked store. Deeper
nesting is a declaration error. A key callback reading the record
(`t.order.sort(key=(i) => t.words[i])`) knows its parameter is below the sibling's length.
Growing `nodes` (an element read before or after a call that rewrote `next` stays a valid index; `nodes`
may be self-length itself, its pushed values checked against its own length), permuting either field (`swap`, `reverse`, the `sort` family) and shrinking
or clearing `next`, or `edges` or one of its lists, keep the bound and work in place. Making
`nodes` shorter (`pop`, `truncate`, `remove`, `clear`, a shorter replacement, also through an
alias) is a compile error unless the elements are known to fit, as after clearing or emptying
`next` first; under `$runtime_checks` it checks every element of `next` (of every list of
`edges`), O(n), before changing the record. A dictionary field's values can have the same bound,
`Trie:type = [terminal:array<bool> edges:dict<string int64<(<? terminal.length)>>]`: a literal's
values are checked when the record is built, a store or `insert_if_absent` checks the value
against `terminal.length`, and `t.edges[k]` and the value of `t.edges.get(k)` are known to be
valid indexes of `terminal`, as are the values of `pop(k)`, and of `pop(k default=d)` and `get(k d)`
when `d` is one too. `remove`, `pop`, `clear` and growing `terminal` keep the bound in place.
An in-place change of a value (`t.edges[k] += 1`) is a compile error: store the new value whole.
Making `terminal` shorter is a compile error unless the values are known to fit, as after
`t.edges.clear()` or `t.edges = []`; under
`$runtime_checks` it checks every value, O(n).


```dewy
product = (a:array<float64 length=[m n]> b:array<float64 length=[n p]>) => a*b
width = (rows:array<int64 length=[r 2]>):>int64 => r   # r is rows' first dimension
```

An n-dimensional array's `.length` is its shape, `[2 3]` for a matrix; there
is no `.shape` member in Dewy code. Internally it is an `NDArray<T>` holding a
flat, row-major `data` array and a `shape` array. Use
`matrix[i j]` for a two-dimensional element; three- and four-dimensional
indexing work too. Scalar indexing requires the rank to equal the number of
indices and `0 <=? index <? matrix.length[axis]` on every axis. Constructors,
literals, `reshape` and shaped parameters supply these facts; loops over the
extents and guards on `.length` prove the bounds without a runtime-check opt-in.
A function that directly returns its by-value array parameter preserves the
argument's shape and data length at the call site.
A shaped array replaced in a loop, a counted one included, keeps its shape when
every replacement has it (`plate = step(plate)` with a shaped result,
`loop _ in [0..k) result = result * p`).
Element writes keep the shape, including across direct helpers whose analyzed
returns preserve both the shape and data length. Read-only shape helpers keep
the caller's evidence too. Replacing an array invalidates old extent facts.

```dewy
let grid=zeros<int64>(2 3)
loop row in [0..grid.length[0]) loop col in [0..grid.length[1]) grid[row col]=1
```

`zeros<int64>(rows cols)` chooses integer elements instead of
the default `float64`. Dimensions must be nonnegative and their product must
fit the supported array size. A zero dimension produces an empty array.

`reshape` takes its dimensions, one argument each (`reshape(values 4)` is 1-D),
or another array's shape spread (`reshape(values m.length...)`), and checks the
number of elements;
`flatten`, `row` and `col` return independent array values; `row(m i)` and
`col(m j)` need a rank-two `m` whose storage matches its shape and the index within
that axis (`0 <=? i <? m.length[0]`), proven as an index is. `transpose`
reverses the axes and retains known extents, storage length and storage
validity in its independent result. `size(matrix)` counts all elements; `rows` and `cols`
inspect a two-dimensional shape.
`linspace(start stop count)` is a 1-D `array<float64>` of `count` evenly
spaced values from `start` to `stop`, both included: `linspace(0 1 5)` is
`[0.0 0.25 0.5 0.75 1.0]`; a count of 1 gives `[start]` and 0 an empty array.

For matrices, `a*b` is the matrix product; `a*values` multiplies a matrix by a
column vector. `a+b` and `a-b` require matching shapes. With ordinary integer
elements, `a+b`, `a-b` and multiplication by an integer scalar produce
exact `int` elements. A fixed-width destination checks each store. Dividing
an integer matrix by an integer scalar produces exact rationals, as `./` does.
`sum`, `mean`, `min` and `max` reduce the elements, or those along an axis: `sum(m 0)`
adds each column. Integer totals are exact `int` values, as for `sum(xs)`. `solve(matrix values)`, `inverse(matrix)` and
`det(matrix)` provide linear algebra on square `float64` matrices; a singular
matrix gives `Singular` as an error value from `solve` and `inverse`; use
`or_throw`, `??`, or `match` to handle it. Their checked contracts require
rank two, equal row and column counts, and storage matching the shape; `solve`
also requires one right-hand-side value per row. These relations can be proven
from constructors or shaped parameters. A successful `solve` retains the
right-hand side's length, and a successful `inverse` retains the square shape.
Later changes to an input do not alter the returned value's facts.
Matrix products on `float32`, `float64`, `int` and `rational` require rank-two operands, matching
storage and equal inner dimensions; a matrix-vector product instead requires
its vector length to equal the matrix's column count. Their results retain the
outer dimensions, including zero extents. Fixed-width integer and custom element products
retain their arithmetic or operator obligations; for `int64`, bounded elements (from literals,
`fill`, `zeros`, `ones`, or refined element types) and a bounded inner dimension whose products
and sum fit in `int64` prove statically.

`dot(a b)` computes a dot product of two `float64` arrays of equal length
(`a.length =? b.length`, the caller's obligation). `norm(values)` computes the Euclidean length
of a `float64` array; `hypot(x y)` computes the length of two coordinates.
They rescale extreme values so that squaring a large or tiny coordinate does
not unnecessarily overflow or underflow: both `norm([3e200 4e200])` and
`hypot(3e200 4e200)` give approximately `5e200`, and the same works at `1e-200`
scale. An empty or all-zero array has positive zero length. `norm` propagates
any NaN; `hypot` returns infinity if either coordinate is infinite, even when
the other is NaN. Floating `abs(-0.0)` returns positive zero.

A `vec2`, `vec3` or `vec4` has its magnitude as the method `v.norm`;
`v.norm(p=1)` is the p-norm (`p` at least 1; shaders have only the default
`p = 2`). `.length` always means element count, so a vector has none.
`v[i]` is the component at position `i`, and `m[i]` a `mat4`'s column; the position is
proven in bounds as an array's is, `0 <=? i <? 3` for a `vec3` and `0 <=? i <? 4` for a `mat4`.

A math function of `float32` values returns a `float32` and computes in `float32`, as
`float32` arithmetic does (`sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`, `hypot`,
`sqrt`, `exp`, `log`, `log2`, `log10`, `pow`, `tanh`, `floor`, `ceil`, `round`, `trunc`,
`fract`, `sign`); of integers, rationals or `float64` values it returns a `float64`. On the
CPU each is the `float64` result rounded once to `float32` (`exp`'s is within an ulp of it).
On the GPU they use the driver's `float32` functions, which are not correctly rounded:
Vulkan bounds `sin` and `cos` by an absolute error of 2^-11 on [-π, π], `exp` by
3 + 2·|x| ulps and `log` by 3 ulps outside [0.5, 2] (an absolute 2^-21 inside), and leaves
`asin`, `acos` and `atan` at up to 4096 ulps (lavapipe measured 2000 ulps; the GTX 1070,
3). `hypot` is a scaled `float32` implementation, and subnormal handling depends on the
driver.

Dotted operators apply scalar arithmetic to each element. Adjacent dotted
operations and calls fuse into one traversal without intermediate result arrays:

```dewy
$runtime_checks                  # shapes are checked

let xs = [1.0 4.0 9.0]
let shifted = sqrt.(xs) .* 2.0 .+ 1.0       # [3.0 5.0 7.0]
let mask = shifted .>=? 5.0                # [false true true]
let grid = reshape([10 20] 2 1) .+ [1 2 3] # shape [2 3]
```

`.+`, `.-`, `.*`, `./`, `.//`, `.%`, `.^` and dotted numeric comparisons use
the corresponding scalar operation. In particular, integer `./` produces exact
rationals, `.//` rounds down, and integer `.%` has the divisor's sign. Floating
`//` and `%` have the same current limitations as their scalar forms.
`f.(values other)` applies a function elementwise; scalar arguments are repeated.
Array operands are evaluated once, left to right. CPU callbacks run in row-major
order and may return managed values such as strings and arrays. With one array
operand, the result has the same number of elements, which the checker can use
to prove a following `reshape`.

Shapes align at the last dimension. Equal dimensions match; a dimension of one
stretches to the other operand's size, and missing leading dimensions behave as
one. A one-dimensional array therefore acts as a row when combined with a
matrix; `xs[new ..]` makes it an explicit `[1 n]` row and `xs[.. new]` an
`[n 1]` column, and `m[new ..]` inserts a leading axis into a matrix. Nested
rows of numbers, such as `[[1 2] [3 4]]`, combine as a 2-D operand. In an
elementwise product a `bool` counts as 1 or 0, so `xs .* (xs .>? 0.0)` keeps
the positive elements. For floating-point elements a masked negative gives
`-0.0`, which prints as `-0.0` and compares equal to `0.0`. Empty dimensions produce empty results when the other dimension is
zero or one; incompatible shapes raise an error. Fixed-size array operands are
accepted and produce ordinary dynamic arrays. Results are independent values.
`xs .+= amount` is the update form of `xs = xs .+ amount`; `.-=`, `.*=`, `./=`,
`.//=`, `.%=` and `.^=` work the same way. Indexed destinations are evaluated
once, before the right side, and saved copies keep their previous values:

```dewy
let positions = [1.0 2.0 3.0]
let saved = positions
positions .+= [0.5 1.0 1.5] .* 0.25
$runtime_assert(saved =? [1.0 2.0 3.0])
```

Updates retain the destination's type; their result must fit it. Broadcasting
may change a dynamic matrix's shape, while fixed-size arrays check the resulting
length. Ordinary and fixed arrays also support dotted selection updates:

```dewy
$runtime_checks                  # the range is checked

positions[1..end] .+= 0.5
positions[[true false true]] .*= 2.0
```

Receiver indices and selectors evaluate once before the right side. Selected
values come from the original array; writeback reacquires the destination if the
right side resizes it. Open range endpoints are fixed before that right side
runs, and the result must have exactly the selected length. Repeated indices
read the same original value and write in selection order, with the last write
winning. Saved copies remain independent. The checker retains the destination
length across repeated selection stores in loops; replacing or resizing that
array still invalidates its old bounds. These operations allocate the selected
values and result; an otherwise unique destination does not need a full-array
copy merely to keep the temporary input snapshot alive.

`.-values` negates each element; `.+values` applies unary plus. These forms
accept ordinary arrays, fixed arrays, matrices and GPU arrays, and fuse with
surrounding dotted expressions and calls: `.-(positions .+ offset) .* scale`.
They use the scalar operators' precedence and behavior, including custom
negation and floating-point signed zero. Results are independent values;
fixed arrays produce dynamic arrays. Other dotted prefix operators remain
unsupported.

Put a range in its own brackets when selecting axes:

```dewy
$runtime_checks                  # selections and exact element updates are checked

let matrix = reshape([1 2 3 4 5 6] 2 3)
let column = matrix[[..] 1]           # shape [2], values [2 5]
let row = matrix[1 [..]]              # shape [3], values [4 5 6]
let block = matrix[[0..2) [1..3)]     # shape [2 2], values [2 3 5 6]
matrix[[..] 1] = [20 50]
matrix[0 [1..3)] = 99                # fill each selected element
matrix[[..] 1] .*= 2                 # update a column elementwise
$runtime_assert(flatten(column) =? [2 5])
```

A scalar index removes that axis; a range keeps it, and omitted trailing axes
are selected in full. A selection is an independent `NDArray` value. Assign a
scalar to fill it, or an array/matrix with the same number of elements to replace
it in row-major order. Bounds and replacement lengths are checked. The explicit
inner brackets matter: `matrix[.. 1]` is one range ending at 1, while
`matrix[[..] 1]` selects column 1. Each axis accepts contiguous or stepped
ranges, forward or backward, inclusive or exclusive endpoints, and stored
`IntRange` values:

```dewy
let selected_rows = [0, 2..rows(matrix))
let sample = matrix[selected_rows [..]]
let flipped = matrix[[..] [end, end-1..]]
matrix[selected_rows [0, 2..end]] .+= 10
```

An array of indexes selects those positions of an axis, in order:
`matrix[[2 0] [..]]` takes rows 2 and 0, and assigning to it writes them.
Both `array<int>` and `array<int64>` indexes are accepted. Semantic integers
must fit signed index coordinates before conversion, then satisfy the axis
bounds; oversized integers never wrap into valid positions. Index arrays also
work without a range axis: `matrix[row_indexes column_indexes]` or
`matrix[row_indexes]`, which keeps the remaining axes whole.
The first two values define a step, as they do in ordinary array ranges. A
range keeps its axis even when it selects zero or one element. Bounds proofs
cover full-width constant strides and symbolic steps whose direction and
endpoint bounds are known. A symbolic step does not establish an exact selected
element count. An empty range
selects no cells; a nonempty range must select only in-bounds coordinates.
Stored ranges remain small values; selecting a matrix materializes the selected
data. Scalar, array and matrix replacements work with stepped and stored
selectors too.

Dotted updates work on matrix slices too, using the selected shape for
broadcasting. Axis indices and bounds evaluate once. Open endpoints and omitted
trailing axes are fixed from the original shape before evaluating the right
side; if that side reshapes the destination, writeback uses those same
coordinates with the new shape's strides. The destination must still contain
those coordinates, and the result must have exactly the selected element count.
Saved matrices remain independent, including when selected elements are managed
values such as strings.

`end` refers to the last index of its own axis: `matrix[end end]` selects the
bottom-right element, and `matrix[[..] end]` selects the last column, including
on non-square matrices. The receiver is evaluated once. In a zero-length axis,
`end` is -1; an element read fails its bounds check, while `[0..end+1)` selects
the empty axis.

[`trajectory_fit.dewy`](../examples/trajectory_fit.dewy) fits a
quadratic to sampled heights, predicts another height, and includes native test
blocks. Its normal-equation example uses small, well-scaled times; it is not a
general numerical fitting package.

[`reaction_field.dewy`](../examples/reaction_field.dewy) combines
matrix slices, fused dotted arithmetic and slice updates in a paintable
reaction/diffusion simulation. Its separate
[model](../examples/reaction_model.dewy) keeps the previous field
values while computing both updates, preserves a fixed outer boundary, and
includes tests that run without opening a window.

Matrix multiplication uses contiguous rows and shares large products among the
native worker pool. Native x86-64 default builds vectorize short float kernels,
including array comprehensions and fused dotted expressions; release builds
apply broader optimization. Bounds and overlap guards select a scalar fallback
when a whole loop cannot safely use SIMD; tail elements also use scalar code.
Web builds use the same scalar
operations. `$program.max_cores = 1` in the entry file restricts native
execution to the calling thread.

`value.to(device)` places a value's arrays on a device, and computation
follows the data. This build has one device: `'cpu'`, which `'best'` chooses,
so placement currently returns the value unchanged.

## GPU arrays

`gpu(values)` uploads a numeric array or `NDArray`; `cpu(value)` downloads an
independent `NDArray` with the same shape. Like `NDArray`, `g.length` is the
array's shape (`array<int64>`). Floating inputs become `float32`,
integer inputs become `int32<overflow='wrap'>` (the GPU's modular word format):
elements of a wider integer type (`int`, `int64`, `uint32`, `uint64`) must be proven
to fit an `int32`, from their known values or a refined element type, or the upload is
a compile error (under `$runtime_checks`, a check), while a wrapping element type
(`array<int64<overflow='wrap'>>`) keeps each element's low 32 bits on purpose. Arrays may have up to four dimensions: an `NDArray`'s upload needs
`m.length.length <=? 4` and storage matching its shape, proven from its constructor or a shaped parameter as
other array contracts are. A download has storage matching its shape, and an
uploaded `NDArray` or a GPU expression over known shapes keeps its broadcast
shape, so `cpu(gpu(m))[i j]`, `min(gpu(xs) .* 2.0)`, and chained masked GPU
expressions prove statically as CPU arrays do. A GPU expression over a
runtime-shaped operand still has a shape known only when it runs, which a guard
or a check states: `if d.length =? [2 3]` gives its rank and extents. A
broadcast of uploads of known shapes is proven as a CPU array's is.

```dewy
$runtime_checks                  # shapes are checked

let xs = gpu([1.0 2.0 3.0])
let shifted = xs .* 2.0 .+ 1.0
$runtime_assert(flatten(cpu(shifted)) =? [3.0 5.0 7.0])
$runtime_assert(flatten(cpu(xs)) =? [1.0 2.0 3.0])
```

Adjacent dotted operations fuse into one GPU program, including calls to named
functions written in Dewy. Shapes broadcast as on the CPU. `ga * gb` on 2-D GPU
arrays is matrix multiplication, matching `NDArray` `*`. `sum`, `min`, `max`
and `mean` also accept GPU arrays (both full-array and along an `axis`, matching
`NDArray`). Comparisons produce `GpuArray<bool>` masks matching CPU array masks, so inline and bound masks have the same `bool` element type and support `any`, `all`, `sum`, arithmetic (`m .* g`), and boolean mask indexing (`g[m]`, `g[m] = v`). The uploaded value and saved copies remain unchanged when another
binding receives the next result. Upload reusable inputs once and download at
the point where CPU code needs the result.

Native Linux programs try Vulkan, then offscreen GLES; browser builds use
WebGL 2 where available. `gpu_available` reports whether the driver path is
active. Otherwise—including Node and `DEWY_SOFTWARE = 1`—the same expression runs
on the CPU. GPU functions must use shader-compatible numeric values and cannot
capture closures or allocate managed collections. Shaders hold 32-bit words: a
64-bit integer in GPU memory (a GPU function's parameters or a buffer's elements)
is an error, so declare it `int32` or `uint32`, and an exact `int` there must be
proven to fit in an `int32`, as a counting loop over literals is or a guard bounds it. A shader
holds a 64-bit local in a 32-bit word too, so a value stored in one or computed from them
must be proven to fit that word (`let big:int64 = id*1000` needs `id` bounded enough). A
GPU buffer holds at most `int32.max` elements (more is a GPU capacity failure), so an index
below its length fits a word. A shader cannot run a check, so
every obligation in a GPU function (`x+1` into an `int32`, a divisor, a conversion, a
buffer index: `if id <? u.dst.length`) must be proven, even under `$runtime_checks`; wrapping types need no overflow proof. These restrictions are checked
at compilation even if execution will use the CPU fallback. Exact rational
integer division is therefore a CPU-array operation; use floating GPU inputs
for `./`. Single-precision GPU math can differ slightly from CPU results.

A compute function (`compute(@k)`) computes `float64` in `float64`: a
`GpuBuffer<float64>` or a `float64` parameter field holds the whole value, and
`+`, `-`, `*`, `/`, comparisons, `sqrt`, `abs`, `floor`, `ceil`, `fract`, `min`,
`max`, `clamp` and `sign` give the CPU's answers to the bit. A device without
`float64` (or one that flushes subnormal numbers to 0, as lavapipe does) runs that
compute function on the CPU instead, with its buffers brought to CPU memory for
the run, and so does Metal, which has no `float64`. GPUs have no `float64` `sin`,
`exp`, `pow` and the like that match the CPU, so those are a compile error in a
compute function: convert first (`exp(float32(x))`), or compute them on the CPU.
A function over GPU arrays (`f.(g)`) computes `float64` in `float64` the same way,
and a `float64` number in a GPU array expression is passed whole; the result is
rounded to the array's `float32`, as on the CPU. Where the GPU cannot compute it
as the CPU does (no `float64` on the device, OpenGL, WebGL, Metal, or a `float64`
`exp` or `sin`), that expression runs on the CPU. Graphics shaders compute in
`float32`: a `float64` they declare (a local's, parameter's or result's type, a
field of what the vertex function passes on) or keep in their memory is an error.

[`terrain_array.dewy`](../examples/terrain_array.dewy) broadcasts two
axes into a height field using a Dewy function, then compares the downloaded
field with its CPU reference. Regression checks exercise native/web CPU fallback
and offscreen Mesa GLES/Vulkan execution. Those software-driver checks validate
the generated programs; they are not hardware GPU performance measurements.

## Parallel CPU work

`parallel` visits an array or bounded integer range, and `[parallel ...]`
collects its results in input order:

```dewy
$runtime_checks                  # saved[0] is checked

let squares = [parallel i in [0..1000) i*i]
let shifted = [parallel x in squares x+1]
let saved = shifted
parallel @x in shifted { x *= 2 }
parallel x in shifted { $runtime_assert(x >=? 2) }
$runtime_assert(saved[0] =? 1 and shifted[0] =? 2)
```

A collection has one result per element or position, as a `loop` comprehension does, so
`[parallel i in [0..n) f(i)]` has length `n` for a nonnegative `n`. A range's ends are
`int64`s: an `int` end must be proven to fit, as any narrowing is, and the source's
other obligations (an index, a divisor) are checked as anywhere else.

An ordinary binding is read-only. A mutable `@x` binding owns one
array element for the body, including its managed fields. Saved copies keep their original values. Other captured variables and
globals may be read but cannot be changed, including through called functions.
A closure made while the body runs belongs to that run, so it may change its own captures.
Indexed writes to a captured array are currently rejected; use the mutable
element binding. The first implementation accepts one named binding over an
array or bounded range; combined headers, destructuring and filtered parallel
collectors are not yet supported. A range of 2^63 or more values runs as 2^63 - 1
of them; under `$no_assumed_bounds` it is a compile error unless its size is
proven smaller (`if lo <? 0 return` for `[lo..hi)` of `int64`s). `return`, `break` and `continue` cannot leave
a parallel body.

The existing `parallel_map`, `parallel_range` and `parallel_update` functions
remain available. Callbacks must be named functions or function literals so the
compiler can check their writes. Arrays, strings and records retain ordinary
independent value semantics. Collection preserves source order, so a subsequent
`sum` uses the same reduction order as the sequential collection. Scheduling
does not reassociate reductions.

A function may run its own callback parameter in parallel code. Nothing is
written: its signature records that the argument must be parallel-safe, and each
call checks the function it is given as the parallel body itself would be
checked (no shared writes, `Send`/`Sync`, nonblocking). A wrapper that passes
its callback parameter on inherits the requirement. An unsafe argument is
reported where it goes wrong, with notes naming the call, any wrappers and the
parallel use. Such a function is called directly, not used as a value.

```dewy
apply = (f:(x:int:>int) xs:array<int>):>array<int> => [parallel x in xs f(x)]
square = (x:int):>int => x*x
printl(apply(@square [1 2 3]))   # [1 4 9]; a callback changing a global is an error here
```

Code a `parallel` body or a task runs may call a function with a callback,
`row.sorted(key=(x) => -x)` or `apply(@inc x)`, the library's or the program's: the
function given is checked as that code itself. A function value it cannot see at the
call, from a record field, a table or a local copy, is an error. In a task the
callback may wait; a function's callback parameter a task calls is checked at each
call of that function.

Native programs use a persistent worker pool. `$program.max_cores = 2` at the
top of the entry file supplies a default allowance of two cores, including the
caller. A function cap replaces the entry-file default, then takes the minimum with any active ancestor cap. A setting at the top of a function or block caps its dynamic extent. Nested work and waiting-lane tasks share permits from every ancestor cap; blocked waits release their permits and reacquire them before continuing. `$program.max_cores = 1` runs work on the caller. Nested operations share the same pool, and a caller waiting at a join helps run ready
work. Forks stay local until a heartbeat exposes work to another worker; small
scoped joins use direct calls on the sequential path. Web builds run serially with
the same result order and copy semantics. Parallel work may always execute
sequentially. Its body must be proven nonblocking: sleeps, blocking I/O,
waiting joins, and unclassified foreign calls are rejected, including through
called functions. Use the waiting lane for these operations. This conservative
rule prevents waiting for a sibling that the scheduler may run inline.

`blocks` is inferred; a function can exclude it with `:>T & no blocks`.
`Send` and `Sync` are structural compiler facts. Scalars, arrays, records and
unions compose automatically; raw-storage handles and escaping places do not.
A proven disjoint scoped partition is checked separately. Atomic handles have
shared identity and can cross tasks.

A type opts out with a row: `Counter:type = [n:int64 $send = false]` cannot be
moved into a task (captured, bound or returned), and `$sync = false` keeps it out
of storage that tasks share, such as a module-level binding a `parallel` body
reads. A bare `$send` or `$sync` row claims the property. A claim the structure
already gives needs nothing; one the compiler cannot verify (a raw `ptr<T>`
field, say) needs the unsafe boundary: `$unsafe` before the type's declaration, or as
another of its rows.

`atomic(0)` makes an `Atomic<int64>` shared counter. Payloads are fixed-width
integers; `atomic<T>(value)` selects another width. `load`, `store`, `add`,
`compare_swap`, and the existing `get`, `set`, and `set_max` operations accept an
optional compile-time `MemoryOrder` literal: `'relaxed'`, `'acquire'`,
`'release'`, `'acq_rel'`, or `'seq_cst'` (the default). Loads reject release
orders; stores reject acquire orders. `add` returns the new value (discard it
with `;` as a statement, `hits.add(1);`). The counter-progress axiom covers
`Atomic<int64>.add` with literal or bounded increments and immutable scalar
parameters. Other increments need a proof that the exact result fits, or
`$runtime_checks` to allow an overflow check; `$no_assumed_bounds` requires
that proof or check even for these counter updates. A wrapping payload
(`atomic<int64<overflow='wrap'>>(0)`) makes `add` never fail. The current
native backend implements every order with sequentially consistent instructions,
which is stronger than requested. For example:

```dewy
let hits = atomic(0)
parallel i in [0..1000) { hits.add(1 'relaxed') }
$runtime_assert(hits.load'acquire' =? 1000)
```

Private synchronized handles need explicit factory values: `atomic(...)`,
`concurrent`, or `spawn`. Zero-filled fixed arrays, omitted fields, and array
growth cannot manufacture these handles; empty containers remain valid.

`CachePadded<T>` has a `value:T` payload and a padded representation: its stride
includes a spare cache line and rounds to 128 bytes. The payload keeps its
natural alignment. Padding a handle pads the handle, not its separate allocation.

A `Mutex<T>` guards a value that tasks share. `mutex(value)` makes one (provisional
spelling); copies of the handle share the lock, so tasks and `parallel` iterations
capture it like an atomic handle. `@(m.lock())` waits for the lock and lends the
value as a place, held until the place's last use (or an earlier exit);
`@(m.try_lock())` gives `Busy` instead of waiting. Several locks are taken together,
in one canonical order whatever order they are written in, with `lock_all`:

```dewy
transfer = (src:Mutex<int64> dst:Mutex<int64> amount:int64):>void | DuplicateLock | Canceled => {
    let [a b] = @(lock_all(src dst)) or_throw   # DuplicateLock when src is dst
    a -= amount
    b += amount                                 # each lock released after its last use
}
```

`lock_all` gives `DuplicateLock` for a lock written twice (never two places into
one value) and `Canceled` when its task is canceled while it waits, holding nothing
either way. `lock` itself is not a cancellation point.

The compiler checks the order locks are taken in across the whole program, with no
annotations. It rejects what it can show waits forever: two paths taking the same
locks in opposite orders (in a program with tasks or `parallel` work), waiting for
a lock the task already holds (directly, through a call, a callback it passes or
is given, or a copied handle), holding a lock while joining tasks or a `parallel`
loop whose work takes it, and a `parallel` iteration polling an atomic that only a
sibling iteration sets. It warns where it cannot decide: two elements of one array
taken one inside the other, a function value called while a lock is held, or a
parallel iteration polling an atomic set elsewhere.

A `parallel` block runs its statements beside each other and waits for them all at its end.
`parallel ( ... )` keeps what its statements declare for after the block, and
`parallel { ... }` keeps those names inside it:

```dewy
parallel (
    let config = load_config(path) or_throw
    let sounds = load_sounds(dir) or_throw
)
start(config sounds)
parallel {
    work()
    loop _ in signals.ctrl_c { printl"stopping" }
}
```

An owner bound in `parallel ( ... )` belongs to the enclosing block. Each statement is an item.
A `let` item whose value calls something, without a written type, runs as a task; an item
reading its binding starts once the value is made, so dependent items follow their inputs and
the rest run beside them. A value keeps its failures (`let maybe = load(path)`); an item ending
in `or_throw` leaves the function with its failure after the block's tasks are joined, the
group canceling its siblings first. *Provisional:* a statement that declares nothing, writes no
variable from outside it, and has no `or_throw`, `return`, `break` or `continue` leaving it
runs as a task too (with a task's transfer checks); the other items run in source order on the
block's own task. A task item that would change what the block's own code holds is an error
naming the item and the variable. The web target runs every item in order. A name from
`parallel { ... }` used after it is an error that suggests `parallel ( ... )`.

Waiting work uses a structured task group, each task on a thread of its own (Linux, macOS
and Windows; the web target has no tasks):

```dewy
work = (n:int) => n*2
concurrent {
    let a = spawn work(21)
    let b = spawn work(20)
}
# a and b are available here: their results, or Canceled / OutOfMemory.
```

The closing brace joins every child. A task's result is kept only by
`let name = spawn ...` written directly in the block; a spawn elsewhere is a
statement (`loop x in xs { spawn work(x out) }`), so tasks in a loop send their
results over a channel or store them under a `Mutex`. A helper whose final
statement is `spawn(g) work()` returns `void`, without exposing a task handle.
*Provisional:* a `spawn { ... }` body infers its result as a function without a
declared one does, so `or_throw` in it fails the group.
As an expression, `concurrent { ... }`
returns `true` on success or the first exception returned by a child: its type is
`bool | Canceled | OutOfMemory` with the exceptions its tasks can return (`none` only
when a task can give `none`), so `group or_throw` passes on just those. A task can
return `error"message"` or add fields to an error. The joined failure keeps its
concrete kind and fields. A named group passed directly to a helper includes
failures from the helper's spawns. If a callback takes the group and its writer
cannot be resolved, the result includes the whole exception family and the
contextual error shapes known at the join. A joining function can declare a
shape in its result so later callbacks can report it too. A function body
`f = ():>T => concurrent { ... }` whose declared result is not void is that expression;
with a void or undeclared result, the body is the statement. The first
failure cancels its siblings; joining still waits for their cleanup. Returning
early from the body cancels and joins its children. `concurrent g { ... }` names
a `TaskGroup`; pass it explicitly to helpers that use `spawn(g) expression`.
`cancel(g)` cancels that group and its descendants. Captures and results must
satisfy inferred transfer properties. *Provisional:* a body holds its own copy of
what it captures, so `$capture @x` of an outer `x` inside a task or `parallel` body
is a compile error. A task cannot read an unsynchronized
mutable global while its parent runs; capture a value or use an atomic handle.
A module binding that nothing writes after its declaration (`LOG = """..."""`)
reads like a `const`.

`Canceled` is an exception value, with US spelling (`Cancelled` produces a
fix-it diagnostic). Cancellation is level-triggered: every later blocking
operation in that scope returns `Canceled`. `sleep`, file and stdin operations,
and process waits include it in their result type; console output (`print`,
`printl`, `console.*`) is not a cancellation point. Use `or_throw` to
propagate it, or handle it explicitly. For optional streaming results, check
`none` (EOF) before checking `Canceled`. Owned process helpers cancel and reap
their child; cancellation of `child.wait` leaves that child owned by its caller.

`within(2s @get(url))` establishes a deadline scope and returns `Timeout` when
its own deadline expires, `Canceled` on parent cancellation, or `OutOfMemory` if
its task cannot be admitted.
`race(@first_lookup(key) @second_lookup(key))` returns the first completed result
and cancels and joins the other task. Two to four calls may give different types;
any number of calls giving one type, written or spread (`race(lookups...)`), take
its rest form, and so does `first_ok`. `first_ok(@load(a)
@load(b))` (decisions.md, batch 7) returns the first result that is not an exception (a
`Canceled` a call returns is a failure too) and cancels and joins the rest; when every call
fails, it returns the failure that came first. A tie has no promised order. Both need a
call to run, as `select` needs a wait: `race()` is an error, and when every argument is a
spread, the arrays must be proven not all empty (an error otherwise, a runtime check under
`$runtime_checks`), as by `if lookups.length >? 0` or a fixed array. None of these
helpers leaves a task detached.
Backend state, cancellation, and deadlines travel implicitly through calls.
CPU work cooperates with cancellation by checking a blocking operation such as
`sleep(0ns)`; an arbitrary computation is not forcibly terminated. Cleanup
(`defer` and drop hooks) is shielded, with a 100 ms grace deadline.

Thread/slot admission failure returns `OutOfMemory`. Ordinary heap allocation
retains the language's environmental resource-failure policy. Other targets
currently diagnose waiting-lane tasks; portable `parallel` remains available.
`Canceled` reaching `main` is an error like any other: it is reported and exits
with its kind's code.

`??`, `?? void` and `?? return/break/continue` handle `Canceled` like any other
failure. `$explicit_cancellation`, included in `$bulletproof`, requires you to
say how a coalescing expression handles cancellation. Write
`outcome(k) or_throw<Canceled> ?? 0` to forward it, or name it with the other
failures you want to default, as in `??<Canceled | Missing> 0`.
`$explicit_cancellation = false` opts a scope out. A collector still forwards
`Canceled` and the setting requires spelling that out. A spread's
array forwards per element (`[loop v in xs v or_throw<Canceled>]...`); a
`parallel` loop's body cannot write `or_throw` yet, so under the tag such a loop
whose elements may be `Canceled` is an error.

`main = (app:BackgroundTasks) => ...` gives `main` the program's task group, whose
tasks live as long as the program: past `main`, into `update` and `draw`. When the
program ends (after `main`, after the last frame, or at `exit`) the runtime stops
the group's tasks and joins them. `main` takes either this group or its
command-line arguments (`main = (argv) => ...`), not yet both: how the two combine
is still being designed. *Provisional:* the group's own operations (spawning a
`Task` into it, and what a failed task there does) wait for the task API's design.

Use parallel work for substantial independent calculations; scheduling and atomic
reference counts can cost more than a small callback saves. Keep drawing and
window/input operations on the main thread. The
[particle example](../examples/parallel_particles.dewy) computes each
particle's forces from a shared previous-frame snapshot and checks the result
against the serial calculation. Its `main` sets `$program.max_cores = 2`, so it runs on
two threads:

```sh
./tools/dewy --release examples/parallel_particles.dewy
```

## Channels

A `Channel<T>` carries values between tasks, in the order they were sent.
`channel<T>(capacity)` makes one that holds at most `capacity` values (an obligation,
`capacity >? 0`; there is no unbounded channel). Tasks share it by copying the
handle, like a `Mutex`, and its payload must be `Send`:

```dewy
produce = (out:Channel<int64> n:int64):>void | Unsent<int64> => {
    loop i in [0..n) { out.send(i) or_throw }   # waits while out is full
    out.close()
}
main = () => {
    let numbers = channel<int64>(16)
    let total:int64 = 0
    concurrent {
        spawn produce(numbers 1000)
        loop true {
            let n = numbers.receive   # waits while numbers is empty
            if n is? Closed break
            total += n or_throw
        }
    }
    printl"{total}"
}
```

`c.send(value)` waits while the channel is full; `c.receive` gives `T | Closed<T> |
Canceled` and waits while it is empty. So that these outcomes are never mistaken for a
value, a payload that is or may be `Closed`, `Canceled` or any exception is an error;
carry such a value in a record (decisions.md, batch 7). Both are blocking operations (`blocks`, so a
`parallel` body cannot use them) and cancellation points: canceled while waiting, or
in a canceled scope, a receive gives `Canceled` and an ordinary send gives
`Unsent<T>` with reason `Canceled`. `c.close()` closes the channel; closing again does
nothing. After a close, a send gives `Unsent<T>` with reason `Closed` (never a trap),
and a receive takes what is still buffered, then gives `Closed`; tasks waiting on
the channel wake.

`Closed<T>` is generic (decisions.md, batch 7): a `Channel<Job>`'s close is `Closed<Job>`,
so two channels' closes are different types. A bare generic name where a value is tested
means every instance: `<Closed>` and `c:Closed` as patterns, `is? Closed` and
`or_throw<Closed>` take any `Closed<T>` the value may hold (`is? Unsent` any `Unsent<T>`),
while `<Closed<Job>>` takes that one. Elsewhere, as in an annotation, write the argument:
`:>int64 | Closed<int64> | Canceled`. A task that fails with a `Closed<T>` fails its group
with `Closed`, which an `exception` holds for every instance.

A send that fails gives its value back: it returns `void | Unsent<T>`, where `.value`
is the exact payload offered and `.reason` is `Full`, `Closed`, `Busy` or `Canceled`.
`or_throw` forwards an `Unsent` like any exception; a task that fails with one fails
its group with the reason (`Closed`, say), and keeps the `Unsent` as its own result.

```dewy
Message:type = [id:int64 body:string]
save = (m:Message) => printl"unsent: {m.id}"
main = () => {
    let outbox = channel<Message>(16)
    match outbox.try_send(Message[1 "hello"]) {
        failed:Unsent<Message> => save(failed.value)   # nothing is lost
        _ => {}
    }
}
```

A wait can be given a deadline (decisions.md, batch 7). `c.receive(timeout=50ms)` gives
`T | Closed<T> | Canceled | Timeout`: `Timeout` when nothing arrived in time. `c.send(job
timeout=50ms)` gives `void | Unsent<T> | Canceled`: the job comes back as the `Unsent`'s
`.value`, with the reason `Timeout` or `Closed`, and `Canceled` is the call's own result.
A relative timeout starts when the call does, and `timeout=0s` is a poll: a buffered value,
or room, wins it. A wait with a timeout always ends, so the deadlock checks count it as a
non-waiting attempt. `mpmc` queues and `spsc` ends take `send(value timeout=)` and
`receive(timeout=)` the same way.

`ticker(period)` makes a `Ticker` that ticks every period from when it is made.
`tick.next` waits for the next tick and gives `Tick | Canceled`; `tick.next(timeout=d)`
adds `Timeout`. A tick that came while nothing waited is dropped, not queued, so a slow
loop sees one tick, not a backlog.

```dewy
main = () => {
    let heart = ticker(1s)
    let jobs = channel<string>(8)
    jobs.send("resize") or_throw
    jobs.close()
    loop true {
        match jobs.receive(timeout=250ms) {
            <Timeout> => if heart.next(timeout=0s) is? Tick printl"still alive"
            <Closed> => break
            <Canceled> => break
            job:string => printl"job {job}"
        }
    }
}
```

`@lib/std/signals.dewy` provides library event sources for OS signals:

```dewy
import p"@lib/std/signals.dewy" as signals
main = () => {
    concurrent {
        spawn {
            loop _ in signals.ctrl_c { printl"Ctrl-C received" }
            printl"listener closed"
        }
        sleep(2s) or_throw
        printl"work complete"
    }
}
```

`ctrl_c` gives `CtrlC`. `sigterm`, `sighup`, `sigwinch`, `sigusr1`, `sigusr2`,
`ctrl_break` and `console_close` give `signals.Signal` with the corresponding
`.name`, typed as `'sigterm'|'sighup'|'sigwinch'|'sigusr1'|'sigusr2'|'ctrl_break'|'console_close'`. The POSIX sources receive their native signals; Windows provides Ctrl-C,
Ctrl-Break and console close. A source unavailable on a platform never fires:
there is no `SignalUnavailable` and iteration needs no `or_throw`. A timed wait
on such a source gives `Timeout`; normal group closure can still close it.

Descriptors, copies and `source.observe` are inert. The first executed wait
attaches a subscription to the nearest running `concurrent` group, including
waits inside ordinary helpers. OS handlers are installed then and restored at
owner exit, after the group's tasks and cleanup. Startup-sensitive code can
first execute `source.next(timeout=0s)` in that owner. Owned `race` and `within`
helpers inherit its signal owner; a nested explicit group has its own owner.
Outside a group, the entry task's root subscription lasts until program exit
and does not close merely because it is waiting only for signals.

A direct source intercepts its signal's default action until owner exit,
including between waits and while handling an event. `source.observe` receives
notifications without suppressing the default: for example, observing SIGTERM
still allows SIGTERM to terminate the process. Different owners receive
independently. Within one owner, copies of the same source and mode share a
mailbox and receivers compete; observing and intercepting have separate
mailboxes. Each view retains at most one pending notification while its handler
is busy; further arrivals coalesce. An attached Ctrl-C observer without an
interceptor requests root cancellation and exits 130 if unhandled; a further
press during that shutdown, or three observed presses within one second, forces
exit. Before any Ctrl-C wait attaches and after the last owner exits, its native
OS default is unchanged. Windows console close
offers bounded best-effort cleanup and cannot veto the OS closing the process.

A group's signal sources close together once all its unfinished activity is
signal-only waits, including owned joins whose complete live frontier is such
waits. The group body participates too. Compute, runnable code, active handler
bodies, timers, channels, I/O and independently owned task waits keep it alive.
An all-signal `select` qualifies; a timeout does not. A `merged` inbox can become
signal-only when its ordinary sources retire. A nested group's views belong to
that group, so an outer join does not close them.

Closure preserves one already pending notification per view, then gives
`Closed<E>`. Iteration drains it and ends visibly; code after the loop and
cleanup run normally. New waits in that owner start closed and install nothing;
continuations never reopen it. Manual `source.next` gives `E | Closed<E> | Canceled`,
with `Timeout` added by `timeout=`. Cancellation has priority and leaves source
iteration as it leaves a wait. Prepared `@source.next` operations work with
`select`, `race` and `merged`.

This rule does not promise eventual shutdown while other ordinary activity
continues: a timer loop or overlapping busy handlers can keep a group alive.
Use an explicit done channel or a race when shutdown needs a written cutoff.
See [the signal example](../examples/signals.dewy). A native `parallel` block uses the same
runtime ownership and closing rule: its listener items end once only listeners remain.
On the web, `parallel` runs its items in order without creating a task group.
OS signals never arrive there, so an untimed signal listener in the block waits
indefinitely. Use a finite timeout or guard the listener with `$target not=? 'wasm32'`.

`select(...)` waits for the first of several waits (decisions.md, batch 7). Each argument
is a wait written in the call, on a local or a field chain: a channel's or `mpmc` queue's
`@lines.receive`, a TCP stream's `@conn.tcp_receive`, or a ticker's `@heart.next`
(`@x.method` is the method itself, with `x` evaluated now). It gives the
union of their outcomes plus `Canceled`, so arms match by type: two `string` channels are
one `string` arm, and every close is one `<Closed>` arm. `timeout=` adds `Timeout`; a ready
wait wins a deadline already past, and `timeout=0s` is a poll. A wait that loses takes
nothing. `priority='fair'` is the default: starting points rotate, so no wait is
always tried first; nothing is remembered across calls. `priority='index'` tries
the written waits in argument order, with the deadline last. Sends are not waits;
select `@out.reserve`, then send through the winning permit.

```dewy
main = () => {
    let lines = channel<string>(4)
    let numbers = channel<int64>(4)
    numbers.send(7) or_throw
    match select(@lines.receive @numbers.receive timeout=1s) {
        line:string => printl"line {line}"
        n:int64 => printl"number {n}"            # number 7
        <Closed> => printl"a channel closed"
        <Timeout> => printl"nothing in time"
        <Canceled> => printl"canceled"
    }
}
```

An arm can name the wait that gave its value (decisions.md, batch 7): `line:a.string` takes
only `a`'s strings, `<b.Closed>` only `b`'s close, `<heart.Tick>` the ticker's tick, and
`x:a.types & string` the strings `a` gives. `a.<string>` selects the type itself, without a
member: the escape when a member of that name means something else. Arms that name no wait
match by type as before. Such an arm is allowed only on a match written on the call that
prepared the waits, `match select(...)` with its waits written in it, or on a direct
`a.receive` or `heart.next` (where it must name that wait); on a stored result, a helper's
result or any other value it is an error, and the plain type (`<Closed>`) is what to write.
`or_throw<...>` around the call preserves its source; forwarding a failure does not turn a
stored result into a source. A select records which wait it took, so this costs one comparison
per match. `race(...)` and
`first_ok(...)` record the call they took the same way, so a match written on them can name a
wait among their arguments (`s:a.string` in `match race(@a.receive @b.receive)`). A match on
`inbox.next`, for an `inbox = merged(@a.receive @b.receive)` declared in the same function,
names the merged waits: `v:a.int64` takes only a's values. Assigning the inbox another value
anywhere after its declaration is then an error, since the new one has other waits.
The waits must be written in the call: with an array spread into it, match the plain type.

```dewy
main = () => {
    let a = channel<string>(4)
    let b = channel<string>(4)
    b.send("one") or_throw
    match select(@a.receive @b.receive timeout=0s) {
        line:a.string => printl"a {line}"
        line:b.string => printl"b {line}"      # b one
        <a.Closed> => printl"a closed"
        <b.Closed> => printl"b closed"
        _ => printl"nothing ready"
    }
}
```

A wait written twice (`select(@jobs.receive @jobs.receive)`) is an error, and so is a wait
the call cannot see: a stored handle, a helper's result or an indexed element (bind
`let ch = channels[i]`, then write `@ch.receive`).

A wait can be prepared first and named: `let w = @lines.receive` in this function, then
`select(@w ...)`. Its arms name it `s:(@w).string`, `<(@w).Closed>` or `(@w).<string>`, or by its
receiver as before (`<lines.Closed>`). From the `let` through the match, and around a loop back to
it when the `let` is outside the loop, neither `w` nor the place it was prepared on may change:
an assignment there, or a closure that captures it with `$capture @`, is an error (bind a fresh
local instead). A `let` inside the loop prepares a fresh wait each turn, so the loop's tail may
replace the channel. A parameter, a stored result or a helper's wait is not a named wait.

`if cond @a.receive else none` turns a wait off: while `cond` is false select skips it. When
every wait of a select can be off, one must be proven on, the obligation "select needs a wait":
an error unless the facts prove one of the conditions (a runtime check under
`$runtime_checks`).

```dewy
main = () => {
    let a = channel<string>(4)
    let stop = channel<string>(1)
    a.send("one") or_throw
    a.close()
    let a_open = true
    loop a_open {
        match select(if a_open @a.receive else none  @stop.receive) {
            s:a.string => printl"a {s}"            # a one
            <a.Closed> => {a_open = false}         # turns a's wait off
            _ => break
        }
    }
}
```

In a loop, every arm that can take a close must advance that wait: leave with
`break`, `return` or `or_throw`, turn its conditional wait off, replace its receiver,
change what an enclosing loop tests, or call something besides printing. A wildcard
arm counts too if it can take a close. Printing, changing an unrelated flag, or
assigning the value that keeps the wait enabled does not prevent a spin: the closed
channel stays ready. `merged` retires each channel as it closes. Under a `timeout=0s`
poll, an arm that can take the poll's `Timeout` needs the same progress; a received
`Timeout` payload is data and consumes a message.

To send inside `select`, prepare `@c.reserve` and send through the winning permit.
`select` accepts any number of waits (written directly, including mixed types, or spread
as `select(waits...)`), including `spsc` `@rx.receive` and `@tx.reserve` waits.

`merged(@a.receive @b.receive)` drains any number of receives of one payload type as one
inbox (decisions.md, batch 7); `merged(waits...)` spreads an array of them. `loop item in inbox` takes each value as it comes (an item is
the payload or `Canceled`; a canceled task gets one `Canceled`, then the loop ends) and ends
when every source has closed; a close is not an item, it retires its source. Afterwards
`inbox.open` is false. `merged(... stop_when_idle=30s)` also ends the loop after 30 s with
nothing new, restarted by each value; `inbox.open` is then still true and the channels stay
open. An open but empty channel is idle; `stop_when_idle=0s` drains values already ready and
then stops without waiting. `loop item in inbox or_throw { … }` leaves the function with the
`Canceled` and gives the loop the payload alone (`or_throw<Canceled>` names it); after an
ordinary iterable, `or_throw` forwards that value's own failure before the loop starts.
A `Channel`, `Mpmc` or `SpscReceiver` iterates the same way (`loop item in ch or_throw { … }` or
`loop item in ch { … }`), stopping on `Closed` and passing `Canceled` through `or_throw` (or
yielding one `Canceled` before stopping).
Inside `select`, `@inbox.next` is one wait, which gives `none` once the inbox has finished.
A merged inbox can itself be a source, as in `merged(@inner.next @other.receive)`:
it stays one source until it finishes; an inner channel closing does not retire it
while inner payloads remain.

A source with a nullable payload is rejected: `none` marks the end of the inbox.
Wrap an optional value in a record to drain it, for example `[value:int?]`.

```dewy
main = () => {
    let a = channel<int64>(4)
    let b = channel<int64>(4)
    concurrent {
        spawn { loop i in [0..3) { a.send(i) or_throw }  a.close() }
        spawn { b.send(10) or_throw  b.close() }
        let total = 0
        loop item in merged(@a.receive @b.receive) or_throw { total += item }
        printl"total {total}"                       # total 13
    }
}
```

`c.try_send(value)` and `c.try_receive` never wait and are cancellation points.
`try_send` fails with `Full` when there is no room; `try_receive` gives `T | Empty |
Closed<T> | Busy | Canceled`. Both give `Busy` when another task is mid-operation on
the channel, rather than a misleading `Full` or `Empty`. `Unsent`, `Full`, `Empty`
and `Closed` are `exception`s, like `Canceled`; `Busy` is an `error`.

A `match` pattern such as `e:exception` covers the `Unsent<T>` alternatives of
its matched value, including a value already narrowed to one `Unsent<T>`. The
binding keeps those concrete types and their payloads; ordinary success values
still need their own arm. Name `Unsent<T>` explicitly in stored results and
function signatures: matching a family does not erase its generic payload type
into the fixed `exception` storage type.

`mpmc<T>(capacity)` makes an `Mpmc<T>`, a bounded queue for many senders and
receivers with the same verbs and outcomes. It is lock-free: a send or receive
claims a slot and fills or empties it, and a non-waiting attempt that finds another
task claiming or filling the slot it wants gives `Busy`. Its handle is shared by
copying, like a channel's, and its waits are checked like a channel's.

`q.reserve` waits for room and takes a slot before the value exists, on a channel, an
mpmc queue or an spsc sender alike: it gives
`Reserved<T> | Closed<Reserved<T>> | Canceled`, and `reserve(timeout=)` adds `Timeout`.
`permit.send(value)` is `void`: it cannot wait or fail, even after a close, and it
consumes the permit, so a permit sends once; it may be sent from another task. Dropping
a permit unsent gives its slot up. In an mpmc queue the slot is a position: receives pass
over it, and it is room again once the values ahead of it are received. In a channel or an
spsc queue it is room: the value queues behind those sent before the permit's `send`, a
dropped permit's room is free at once, and a receive on a closed queue waits for held
permits before it gives `Closed<T>` (`try_receive` gives `Busy` meanwhile).
`Closed<Reserved<T>>` is the queue closing to reservations, distinct from a
receive's `Closed<T>`. In `select`, `@out.reserve` is "send or stop": a reserve that
loses claims nothing, and the value stays with the caller until the permit's arm; channels,
mpmc queues and spsc ends all work in `select`.
`$no_deadlocks` rejects `reserve`, called or prepared as a wait: a permit may be
dropped unsent, so no certificate counts it as a send.

```dewy
match select(@out.reserve @stop.receive) {
    permit:Reserved<Job> => permit.send(job)
    _:bool => return
    <Closed<Reserved<Job>>> => save(job)
    _ => return
}
```

```dewy
fill = (jobs:Mpmc<int64> n:int64):>void | Unsent<int64> => {
    loop i in [0..n) { jobs.send(i) or_throw }
}
main = () => {
    let jobs = mpmc<int64>(64)
    concurrent {
        spawn {
            concurrent {
                spawn fill(jobs 100)
                spawn fill(jobs 100)
            }
            jobs.close()
        }
        loop true {
            let job = jobs.receive
            if job is? Closed break
            printl"{job or_throw}"
        }
    }
}
```

`spsc<T N>` makes a queue for exactly one sender and one receiver, its capacity
`N` a positive integer in the type. `.split` consumes the queue and gives the two
ends, an `SpscSender<T>` and an `SpscReceiver<T>`, with the same verbs and
outcomes (`try_receive` never gives `Busy`: nothing else can be mid-operation).
Each end has exactly one owner: it moves rather than copies, so two tasks can never
hold the same end, and using the queue after `.split` or an end after moving it is a
compile error. The ring is lock-free and released when both ends are gone. A spawn
body runs once and can pass a captured end to a function that takes ownership,
at its proven last use. A later read, a loop backedge or a defer that still needs
that end prevents the move. A closure that can run repeatedly cannot move its
owned captures out this way.
Dropping an end closes the queue. A spawned task releases its captures when it
finishes, before the group joins; a producer can simply return and its receiver
will drain the remaining values, then see `Closed`. Captures moved onward are
dropped by their new owner. Task cleanup runs shielded from cancellation,
including when cancellation skips the task body. Local defers and local owners
still clean up before the captures, which drop in reverse capture order.

```dewy
main = () => {
    let [tx rx] = spsc<int64 64>.split
    concurrent {
        spawn {
            loop i in [0..100) { if tx.send(i) is? Unsent<int64> break }
            # Returning drops tx and closes the queue.
        }
        loop true {
            let n = rx.receive
            if n is? Closed break
            printl"{n or_throw}"
        }
    }
}
```

The compiler reads every task's channel, `mpmc` and `spsc` waits, in order, with the loops around them
(their counts when literal, or a name or parameter given a literal) and the locks it holds, and
rejects waits it can show never end: tasks that each send more values than a channel holds before receiving
from the channel the other fills, a lock held across a channel wait that the other
side takes the lock to reach, a task's sends filling a channel that is drained only
after the task is joined, one task filling a channel past its capacity before
draining it itself, a wait that only a task started after it could end, and a receive
from a channel nothing sends into or closes. Where the counts or capacities are not known, or a group's failure may cancel the wait,
it warns instead. The two ends of an `spsc` name the same queue, including when
passed through calls or captured by tasks. Non-waiting attempts affect the
occupancy used to check later waits; they never count as waits themselves. An
attempt that may fail is not evidence that another task can proceed. Where its
outcome prevents a proof, the compiler reports the queue wait as unresolved.
A `select` in a loop, and the sources of a `merged` inbox, count as receivers of each channel
they list, so a producer feeding such a loop is not warned about, and a channel no receive,
`select` or `merged` names still is. A `select` that runs once may take one value, so a wait on a
channel it lists is only ever warned about; a loop that stops taking early, leaving a sender waiting, is not found (a plain
`receive` loop has the same gap).

### Deadlock certificates

`$no_deadlocks` (a setting, for a module, a function or a block) asks for more than
the checks above: every wait in its scope needs a certificate, or it is an error
naming the wait and what is missing. Its code cannot reach a state where some of
its tasks wait on one another forever, given a fair scheduler, local computation
that ends, and outside parties (a server, a file, a C library) that answer. A
certificate is one of:

- the checked lock order, for `lock` and `lock_all`. Locks nested one inside
  another must be named by a local or a parameter holding a handle `mutex(...)`
  made. Take other handles together with `lock_all`. It acquires locks in
  increasing address order regardless of their argument order. A nested wait
  must be safe for every possible address order. A handle that may alias another
  lock can prevent that proof. If the orders can conflict, use `lock_all` on
  all those paths or nest the locks in one consistent order throughout. What
  the checks above only warn about is an error here, and so is a lock-order
  cycle in a program without tasks.
- a structured join: the end of `concurrent`, whose tasks' waits are certified, with
  no lock held across it.
- a channel, `mpmc`, `spsc`, `select`, or `merged` wait that the deadlock analysis
  decides is safe (for example, a send within literal capacity or to a peer that
  unconditionally drains or closes the channel, a receive or `merged` whose sources
  are closed or filled unconditionally, or a `select` with a decided-safe wait or
  ticker), with no lock held across it.
- an audited adapter, for a foreign function that may block: a function whose
  declaration is prefixed by `$audited_wait` (provisional spelling), where a person has checked
  that the call waits only on the outside world. A foreign function declared with
  a row excluding `blocks` (`& no_effects`) is trusted not to wait.

Undecided channel, `mpmc`, `spsc`, `select`, and `merged` waits (and `race`, `first_ok`,
`reserve`, polling, a call of a function value the
compiler cannot follow, and a wait in a lifecycle hook or a generator's body) have no certificate and stay
errors under `$no_deadlocks` (and `$bulletproof`). Polling is a loop or a recursion that
goes on until another task changes an atomic or what a mutex holds, or until a `try_send`,
`try_receive` or timed wait succeeds; a loop that also ends by itself is not. A wait for a
task that polls first, or for a lock held elsewhere while polling, has no certificate either,
wherever that code is. A timeout (`within` or `select`'s
`timeout=`) is recovery, not a certificate: `within` passes when the work inside it is
otherwise certified, and rejects unproven waits. A structured join is certified only
when every child wait is certified. A lock is held only across other locks: holding one
across a join, channel wait, `select`, `merged`, `within`, or call that waits is an
error. A call into code outside the scope needs that code's waits certified too.

The library's protocols (provisional spellings) are request/reply and a pipeline
with feedback. They have no proof yet, so `$no_deadlocks` rejects them until a
library check proves them: write them in a scope without it, or one that says
`$no_deadlocks = false`. Spawning and joining a protocol does not certify its raw waits.

```dewy
square = (n:int):>int => n * n
main = ():>void | Closed<int> | Canceled => {
    let total = serve(@square (s:Service<int int>):>int | Closed<int> | Canceled => {
        (s.request(3) or_throw) + (s.request(4) or_throw)     # 25
    }) or_throw
    let seeds:array<int> = [6]
    let path = pipeline(2 seeds (n:int):>int => n + 1  (r:int):>array<int> => if r <? 9 [r] else []) or_throw
    printl"{total} {path}"                                  # 25 [7 8 9]
}
```

`serve(handler body)` runs `handler` on a server task and `body` here with a
`Service<Q R>`; `s.request(q)` gives the handler's reply, `Closed` once the server
has stopped (when `body` returns), or `Canceled`. Requests from several tasks get
their own replies.
`pipeline(window seeds work feedback)` runs `work` on a stage task over the seeds
and every item fed back, and `feedback` here on each result, giving the items to
feed back; it gives every result in order, or `Canceled`. At most `window` items
are in flight, so neither side ever waits to send.

## Settings and JSON

`to_json(value)` writes a typed value directly to JSON. `from_json<T>(text)`
reads it into a type and returns either that value or a `TextError` with a message,
line and column. Record fields may arrive in any order; missing fields keep their
declared defaults (`none` for an optional field) and unknown fields are skipped.
A field named twice in one object, a missing, leading or trailing comma, and a `\u`
escape with fewer than four hex digits or an unpaired surrogate are errors here
and in `parse_json`. So are a number JSON doesn't write (`+5`, `007`, `1.`, `0x1F`), a
name without quotes, a `[]` where the type is a record, a string where it is a number
or `bool`, malformed text in a skipped field, and lists and objects nested more than 500
deep. Both readers decode `\b` and `\f` as backspace and form feed.
Inside a quoted string or key, both readers reject unknown escapes such as
`\q` and `\0` and raw control characters U+0000 through U+001F. Write a tab
as `\t` and a null character as `\u0000`. The error names the escape or control
character and gives the line and column of the backslash or raw character.
A missing field without a default is a `TextError` naming it:

```dewy
Settings:type = [player:uint64 volume:float64=0.5 fullscreen:bool=false]
main = ():>void => {
    let loaded = from_json<Settings>(r'{"player":18446744073709551615}')
    if loaded is? TextError { printl(loaded.message) return }
    let updated:Settings = [loaded... fullscreen=true]
    printl(to_json(updated 2))
}
```

The optional second argument indents by that many spaces. Records become JSON
objects, arrays and tuples become arrays, dictionaries become objects with string
keys, and `none` becomes `null`. Record fields are written in declaration order.
For an anonymous record literal, or a binding initialized with one, this is the
order of the fields in the literal. Where the writer has only the anonymous
record's type, such as for a function parameter, it uses name order.
Typed writing preserves all signed and unsigned
integer values through 64 bits, plus round-tripping finite float representations
including negative zero. Readers in other languages must also support the number
range if they need to preserve large IDs exactly. A `rational` is written as an exact
number when its decimal ends (`0.75`, `5`) and otherwise as the string `"n/d"`
(`"1/3"`), never as its parts; `from_json` reads either form back, as well as any
JSON number, into a `rational`. A refined integer (a field `qty:Qty`, an element of
`array<Qty>`, or a whole `Qty`) is read as its integer and then checked: a value outside
the contract is a `TextError` naming where it is, as in
`items[0].qty: must be from 1 to 1000, found 0`.

`parse_json(text)` and `json_value(value)` instead produce the dynamic `Json`
tree, whose numbers are `float64`; conversion to that tree can round large integers.
If parsing fails, `parse_json` returns a `JsonError` with a message, line and column.
Use `from_json<T>` directly for typed settings or save data. Embedded `Json` values
write their JSON contents. The inherited non-finite float spellings (`NaN` and
`Infinity`) are also supported, though they are outside standard JSON.

See [the settings example](../examples/settings.dewy) for defaults,
record updates and an exact large-ID round trip.

`csv_rows(text)` reads CSV text, as spreadsheets save it, into an
`array<array<string>>`: the fields of each row, a header being the first row like the
others. Fields are separated by commas, or by the byte given second
(`csv_rows(text uint8(59))` for `;`). A field in double quotes may hold the separator,
line breaks and `""` for a quote. A blank line gives no row, a separator ending a line
gives an empty last field, and a byte order mark at the start is skipped. Every field
stays a string: `csv_rows("name,qty\n\"Smith, J\",3")` is
`[["name" "qty"] ["Smith, J" "3"]]`.

## Errors as values

Dewy borrows the word *exception* for exceptional values, not for a control-flow
mechanism: nothing is raised or caught. `exception` is the parent type of
results that aren't the ordinary answer: `error` (failures such as `FileError`,
`ValidationError` and your own kinds), `none` (absence), and outcomes that are
neither, such as `Canceled`, `Closed`, `Full` and `Empty`. They travel as ordinary
union alternatives: `or_throw` forwards any exception to the caller, `??`
replaces one with a default, and `is? exception` or `is? error` tests the family.

Make a one-off error where the failure occurs. `error"packet truncated"`,
`error(text)`, and `error & [message=text]` each carry a string message.
Values built like types use the same `&` spelling to attach fields. The literal binds first in
`error"packet truncated" & [bit=r.pos]`. The field names and types determine
the error's shape, regardless of field order or where it was constructed.
A result can name that shape or accept the whole family with `:>int64 | error`.
A local annotation accepts the same family. In `let r:int64 | error = value`,
the initializer can produce a one-off error directly or through an `if` or
`match` arm. Its fields stay available on the matching alternative.

```dewy
take = (pos:int64 n:int64):>int64 | error & [message:string bit:int64] => {
    if pos >=? n return error"packet truncated" & [bit=pos]
    return pos
}
```

Use `is? error` to select any error. A field selector such as
`e:error & [bit:int64] => …` in a `match` selects errors carrying that field
at that type, including named errors. An impossible selector is a compile error.
At `main` the example prints `error: packet truncated (bit=7)` for position 7
and exits 1. Numbered errors skip 1 when a one-off can reach `main`.
An explicit `& [exit_code=17]` sets the status. Context on a named
error, such as `NotEnough["few"] & [found=n]`, preserves its kind and code.

`type of error` mints a distinct nominal error type. A unit error is written
with its name; add `& [fields...]` for a payload, constructed like a record.
`type of exception` and children of minted exception types are also supported,
including inherited fields. `type of any` (alone, or `& [fields...]`) mints the
root of a family of its own, which is not an error: `Token:type=type of any &
[line:int64]`, then `Name:type=type of Token & [text:string]`. A `Name` satisfies
a `Token` parameter and keeps its identity there, for `is?` and `match`; a
same-shaped type minted separately is a different type. These declarations are
currently module-level and nongeneric; other nominal parents (`type of int64`)
are not yet supported.

`Name:type = A & B` intersects record types without minting: `Name` has the
fields of both (and of any `& [fields...]`), a field on both sides takes the
intersection of its types (`int64 | bool` and `bool` give `bool`; `string` and
`int64` make the declaration an error), and a later default replaces an earlier
one. A `Name` value passes where an `A` or a `B` is wanted, as those fields.
Intersections are module-level declarations of plain (not minted) records.

```dewy
Empty:type = type of error
ParseError:type = type of error & [message:string]
parse = (text:string):>int|ParseError => {
    let n = int(text)
    if n is? error return ParseError["invalid integer"]
    return n
}
twice = (text:string):>int|ParseError => {

    let n = parse(text) or_throw
    return n*2
}
```

Errors are direct union alternatives. Postfix `or_throw` evaluates its operand
once, returns an encountered exception, or yields its success value. It binds
just below `as`. The enclosing function's declared or inferred result must
accept every propagated alternative. `x or_throw<E>` forwards only failures matched
by `E`, leaving all others in the value. Like `x ??<E> fallback`, the angle
brackets select failures; they do not construct an `E`. `or_throw<error>`
forwards errors while keeping `none`, and `or_throw<Canceled>` forwards
cancellation while leaving ordinary errors to be handled here. `E` may be a
union or an exception family. The operand is evaluated once in both forms.
Early returns clean up pending expressions and
enclosing scopes. `none` also belongs to `exception`, alongside `error` and
user-defined descendants. `is? error`, `is? exception`, and tests of individual
types select family members; parent-typed storage preserves the child's identity
and payload. Errors use the ordinary named-record formatting.
A family test on an optional union does not yet narrow an optional exception
subset in its true branch; handle `none` separately before narrowing that subset.

In a loop, `?? continue` skips an item that fails and `?? break` stops at the first
one; in a function, `?? return x` gives back `x` instead. A block does more before it
leaves, `?? { skipped.push(line); continue }`. A failure is not a value for `??` to give,
so failing with one is `?? return E[...]`:

```dewy
loop line in lines {
    let n = int(line) ?? { skipped.push(line); continue }   # a line that is not a number is skipped and kept
    total += n
}
```

A call that may fail, written as a bare statement (`check(rows)`), drops its failure with a
warning, and a debug build reports the failure on stderr when it happens. Write
`check(rows) or_throw` to pass it on, handle it, or discard it on purpose with `check(rows);`.
`$no_implicitly_ignored_errors`, in a scope or at the top of a module, makes the bare
statement an error; `$bulletproof` includes it.

Member reads on unions forward exception alternatives unchanged, including
`none`: `person.address.city` has the successful field types plus the encountered
exceptions. Every ordinary alternative must provide the requested member. A
narrowed concrete error exposes its payload normally. Arguments do not forward
implicitly, and assignments through union routes require narrowing first.
Method calls forward the same way: `lookup(id).scaled(2)` evaluates the receiver
and then the arguments once, and gives the exception (or `none`) unchanged, or
the call's result.

`TextError` and `JsonError` belong to `error`, as do the file errors and
`SpawnError` below.

A function without a declared result type infers the kinds it throws: each
`return` of an error and each `or_throw` adds its kinds to the result, so
`parse = (text:string) => { ... return ParseError[...] ... return n }` gives
`int64 | ParseError`. A declared result fixes the set instead.

`main` is optional: without it a file runs top to bottom as a script. With it,
the top-level statements run first and then `main` runs by itself, exactly once;
calling `main()` at the top level is an error (recursion inside `main` is fine).
Only the `main` declared in the file given to `dewy` runs; an imported file's
`main` never runs automatically. Each file owns its `main`: a splat import
does not bring it in, so a library can carry a local test `main` without
colliding with the program's. An explicitly imported `main` is an ordinary
callable function.

The entry file’s top-level code can use `or_throw`. For example,
`text = p"input".read_text or_throw` binds the text on success. On failure the
script runs its pending cleanup, then reports the error and exits just as if
`main` had returned it. A following `main` runs only on success. Both share
the exit-code table described below. Importing a file with a top-level
`or_throw` is a compile error. Move the fallible code into a function so the
importer can decide how to handle its result.

Settings go at the top of a file or inside the top of a function or block;
blank lines do not change their meaning. Time policy frames (`$time.zone`, `$time.gap` and `$time.fold`) govern calls and tasks and
restore the caller's policy on return. Scoped core limits share permits with
ancestor caps. Literal rule-pack settings embed their packs; choose between
functions with different packs to select one at run time. Unbounded rule-pack
paths still give a "not yet supported" error.

`main` returns `void` or the errors that reach it, an ordinary `void | E` type,
declared or inferred. It gives no exit code: success exits 0, and a script that
needs a particular code calls `exit(n)`. `n` is a `uint8` (provisional), the range that
means the same everywhere: Linux and macOS keep only the low 8 bits (`exit(256)` would
report success there), while Windows keeps 32. A constant outside 0–255 is a compile
error, a computed code is an obligation like any other (`exit(n & 255)` or
`exit(min(failures.length 255))` proves it, `$runtime_checks` checks it), and an
in-range constant proves for free. An error reaching `main` is printed on
standard error as its kind and its `message` text field, if it has one, else its `path`
(`error: ParseError: ...`, `error: FileNotFound: data.txt`; the rest of a payload may
hold secrets, so only a build with `dewy build -g` prints it whole:
`error: ParseError[message="..."]`). A failed file operation adds a line saying
what it was doing and the full path it tried:

```
error: FileNotFound: input
    reading file /home/me/aoc/input
```

The report ends the program with
its kind's exit code: 1, 2, 3, … in the order the kinds are declared, or as a
declared result lists them, up to 100 (101 is a failed runtime check). An error type with an `exit_code` field
pins its own code (its default, 1 to 100). The field is an integer refined to
1–100, so a value written to it, as in `Offline[exit_code=code]`, is an
obligation like any other: proven, checked at run time under `$runtime_checks`,
or an error. An error can never report success. `dewy build --exit-codes file.dewy`
prints the table without building.

```dewy
UsageError:type = type of error & [message:string]
Offline:type = type of error & [exit_code:int64=69]
connect = (host:string):>void|Offline => {
    if host =? "nowhere" return Offline[]
    printl"connected to {host}"
}
main = ():>void|UsageError|Offline => {
    let argv = args
    if argv.length <? 2 return UsageError["usage: fetch HOST"]
    connect(argv[1]) or_throw
}
```

Without arguments this prints `error: UsageError: usage: fetch HOST` (a build with
`dewy build -g` prints `error: UsageError[message="usage: fetch HOST"]`)
and exits 1; `fetch nowhere` exits 69.

## Secrets

A `secret<T>` holds a `T` that no output shows. `secret(x)` makes one, and so
does `x as secret<T>`. A `T` also goes by itself wherever a `secret<T>` is
declared: a `let`, a field, a parameter or a result. `s.reveal` gives the value
back. It is the only way out, and it is visible in the code.

```dewy
Login:type = [user:string pass:secret<string>]
check = (pw:secret<string> attempt:string):>bool => pw =? attempt
let login = Login["ann" readl ?? ""]
printl(login)                          # [user="ann" pass=<redacted>]
send_password(login.pass.reveal)
```

Wherever its value would become text, a secret is written `<redacted>`. That
covers `printl`, interpolation, `string(s)`, records, arrays, dictionaries and
errors holding one, and the error report from `main`, even a debug build's full
payload. The editor's hover, `gdb`, `lldb` and Visual Studio show `<redacted>`
too. A failing runtime check on a value on its way into a secret leaves its value
out of the report. JSON has no writer for a secret, so writing one is a compile
error. `from_json` reads one: a `secret<T>` field is read as a `T`, and a mistake
in it is reported without the text found there. (Provisional.)

`write_text` and `write_bytes` take a secret too, of a `string` or an
`array<uint8>`, and write its value to a file only its owner can read: a new file is
created `0o600`, not narrowed after it is made, and a file a secret replaces keeps
only its owner's permissions. On Windows the file gets a
protected access list giving only its owner, SYSTEM and Administrators access.
(Provisional.)

Anything else that would use a secret as its `T` is a compile error that names
`.reveal`:

- a `secret<T>` where a `T` is wanted (a binding, an argument, a result, a
  condition);
- `s as T`;
- members and methods other than `reveal` and `hash` (`s.length`);
- indexing and iteration.

Operators work on the values. Equality (`=?`, `not=?`) gives a plain `bool`,
deliberately revealing one bit. Ordering (`<?`, `<=?`, `>?`, `>=?`) gives
`secret<bool>`; use `.reveal` to branch on it.
Arithmetic, the other binary operators and unary `-` give a secret of the
result, as `k + 1` or `k += 1` does. `s.hash` is a secret too; the `hash` of a
container holding secrets is not available yet. Secrets can be dictionary keys
and set members, and they work in generic code.

A secret costs nothing. It is stored and passed exactly as its `T`, and a program
built with secrets compiles to the same machine code as the one without them,
except comparisons. `=?` and `not=?` with a secret operand, against another secret
or a plain value, compare strings and arrays of integers in constant time: every
byte is read, so the time depends only on the lengths, never on where the values
differ. Record equality compares secret fields this way too, and array membership
does so for each secret element it visits. Ordering on secret strings and integers
also reads every byte or limb. Lengths stay public, as in Python's
`hmac.compare_digest`. A dictionary with secret keys compares them the same way.
(Provisional.)

## Files, paths and processes

`p"dir/file.txt"` is a path literal and `p(text)` builds a path at run time.
Both make a `Path`, which holds its text in `.path`. A relative path starts at
the folder of the file it is written in, whatever folder the program runs in;
that includes interpolated run-time text (`p"inputs/{day}.txt"`) and `p(text)`.
`cwd` is the working directory, so `p"{cwd}/out.csv"` starts there. Paths are
joined by interpolation, `p"{root}/{name}.csv"`: a path in `p"…"` joins as the
path itself. There is no `join` method.

A path holds the system's bytes for a name, UTF-8 or not, so `cwd`, `walk` and
`glob` give paths that open, rename and delete any file, whatever its name, and
give them in the order of those bytes, as `ls` sorts them. A byte that is not
part of UTF-8 text is held in `.path` (and in `name`, `stem`, `suffix` and
`parts`) as one of the characters U+10FF80–U+10FFFF, which stand for the bytes
0x80–0xFF; a name's own character in that range is held byte by byte the same
way. That text joins back to exactly the same name, and reaches the system as
those bytes only where a file operation uses the path. Text from anywhere else
(typed in, read from JSON) that holds one of those characters names the byte
it stands for once it is in a path: `p"{typed}"` with U+10FF80 in it is the
byte 0x80. Turning a path into text is checked: `path as string | InvalidUtf8`
gives the name's own text, or `InvalidUtf8` when its bytes are not UTF-8.
Shown, `"{path}"` and `path as string`, a byte that is not UTF-8 is written
`\xFF`.

```dewy
main = ():>void => {
    let source = p"project/src/main.dewy"   # beside this file
    match source.read_text {
        text:string => printl(text)
        <FileNotFound> => printl"no such file: {source}"
        _ => printl"cannot read {source}"
    }
    printl(source.with_suffix(".udewy").name)   # main.udewy
    printl(source.parent.name)                  # src
}
```

A path is absolute once made: `p"input"` in `~/aoc/day3/main.dewy` is
`~/aoc/day3/input` (written out in full), whether the program is run as
`dewy day3/main.dewy` from `~/aoc` or from anywhere else. An absolute literal
(`p"/etc/hosts"`, `p"C:/data"`) and run-time text that turns out to be absolute
are kept as written. Leading `..` parts fold into the folder, as `cd ..` does
(`p"../shared/x"`), and inner ones stay as written. Text joined to `cwd` that is
itself absolute stays as it is, as the system reads it from the working
directory, so `p"{cwd}/{argv[1]}"` is right for a path the user types, relative
or absolute. `cwd` is read each time it is used; on the web it is `/`. A program
read from standard input, and the interactive prompt, have no file: their paths
start in the working directory. A built program keeps the folder it was built
in, so moving the executable doesn't change which files it names; to ship data
with it, embed it (`$include_bytes`, `embed_dir`) or take its path from the user.
On Windows the folder is written with `/`, `p"\\x"` (a root without a drive)
takes the folder's drive, and `p"C:x"` (a drive without a root) is an error: it
names the current folder on drive C, which no file has a part in. In a web build
the page's root stands in for the folder.

A path built from the command line with no reference point (`p(argv[1])`,
`p"{name}"` where `name` came from `argv`) is a warning: `p` starts at the
file's folder, not where the program was run. The fix, which the editor
applies, is `p"{cwd}/{argv[1]}"`. `p"{text}"` is the preferred spelling of
`p(text)`. `$no_file_relative_argv_paths` (provisional spelling, part of `$bulletproof`)
in a module, function or block makes it an error there; `=false` opts a nested
scope out.

The methods follow Python's `pathlib`. The lexical ones read only the text:
`name`, `stem`, `suffix` (with its dot; `.bashrc` has none), `parent`, `parts` (a
leading `/` is the root part), `is_absolute`, `with_name(name)`,
`with_stem(stem)` and `with_suffix(suffix)`. `relative_to(base)` returns the
lexical `Path` under `base` (`"."` when equal), or `PathEscape` when the path is
not under `base`. On Windows `\` separates parts too, and
a drive's root (`C:\`) or a share's (`\\server\share\`) is the root part; the
methods write the paths they make with `/`. The file-system ones give every
outcome as a value:

- `exists`, `is_file` and `is_dir` give a `bool`;
- `read_text` gives a `string`, `read_bytes` an `array<uint8>`, and `list` the
  directory's entry names;
- `write_text(text)` and `write_bytes(bytes)` replace the file and give the byte
  count. The new contents go to a file beside it, reach the disk, and are renamed
  over it, so a reader or a crash sees the old file or the new one, and its
  permissions are kept. A symbolic link there is refused (`FileError`), not
  followed;
- `mkdir`, `rmdir` and `unlink` give `true`;
- `copy_to(target)` copies the file's bytes and gives the byte count (a file
  already at `target` is replaced), `rename(target)` moves a file or directory
  in one step (a file already at `target` is replaced), `make_dirs` makes the
  directory and any missing ones above it, and `chmod(0o644)` sets permission
  bits, the last three giving `true`;
- `size` gives the file's byte count (a named pipe gives `FileError`), `modified` the `Instant` it last changed (provisional: open decision D10),
  `walk` every file under a directory (sorted paths, links to directories not
  followed), and `glob"*.dewy"` the sorted paths under it matching a pattern
  (`*` any part of a name, `?` one character, `**` any number of directories).

A failure is `FileNotFound`, `FileAccessDenied`, `IsDirectory`, `FileExists` or
`FileError` (any other failure); `read_text` and `read_bytes` give no `FileExists`, since
a read finds nothing in its way, and `read_text` adds `InvalidUtf8`. A `FileNotFound`
holds the `path` it was about, which an error reaching `main` prints, with
the operation and the full path it tried: `error: FileNotFound: data.txt`, then
`reading file /home/me/data.txt`. `FileError` is
their sibling, not their parent: `or_throw` in a function declared
`:>T | FileError` cannot pass a `FileNotFound` on, so list the kinds or leave the
result type to be inferred. All are
`error`s, so `is? error`, `or_throw` and `match` handle them. The file-system
operations are also cancellation points (see "Parallel CPU work"), so their
results include `Canceled`, an `exception` but not an `error`: after
`if text is? error continue`, `text` is still a `string | Canceled`, while
`if text is? exception continue` leaves the `string`.

Use `or_throw<Canceled>` and a `:>void | Canceled` result to forward
cancellation while handling file errors locally. Here a file error returns
without printing.

```dewy
main = ():>void | Canceled => {
    let text = p"data.txt".read_text or_throw<Canceled> ?? return
    printl(text.length)
}
```

Provisional path methods for durable stores (spellings unsettled): `sync`, `replace(target)` (atomic rename), `append_bytes(bytes)` and `read_at(offset count)`.

`append_file(path text)` adds to the end of a file, making it if
it is not there, and gives the byte count or a file error, as `p.write_text` does. The
implementation language's spellings (`read_file`, `write_file`, `mkdir`,
`delete_file`, `list_dir`, `file_name`, `join_path`, `run_program` and the like)
are not Dewy names.

`run(program args)` runs a child process and gives its status: the exit code, or
`128 + n` when signal `n` ended it. `SpawnError` means no child could be started.
`program` is a path: there is no `PATH` search (`run("/usr/bin/env" ["python3"
"tool.py"])` does one), and a program that cannot be run ends with `127`, as in a
shell. The child shares the standard streams. `run_silent` sends its stdout and
stderr to `/dev/null`. `spawn(program args)` gives a `Child` whose `wait` gives
the status. `capture(program args)` waits and gives an `Output`: `status`,
`stdout` and `stderr` bytes (both drained as they fill, at most 64 MiB each), and
`stdout_text` and `stderr_text` (`string | none`). A child that writes more, or a
pipe that cannot be read, ends the child and gives a `FileError`.

In a web build, files live in the page's memory, and directories exist as the
paths of its files and those made with `mkdir`. Processes are `SpawnError` there.
On Windows, `run` works and `run_silent`, `spawn` and `capture` are not available
yet (`SpawnError`). A `.bat` or `.cmd` program is refused with `SpawnError` and a
message: cmd.exe would read its arguments again as commands, so run
`cmd.exe` with `/c` explicitly, quoting the arguments for it.

### Command-line arguments

When `main` takes `argv:array<string>`, entry 0 is the program name and
entry 1 is the first argument the user supplied. Use `argv.get(1)` if that
argument may be missing.

`import argparse` reads `main`'s `argv` into a typed record. The spec is a record of
descriptors, each holding an argument's type, default, short and help in one place:

```dewy
import argparse

Args:type = [
    path = argparse.Positional<Path>(help="the file to tokenize")
    verbose = argparse.Flag(help="print each token")                   # --verbose, -v
    tabsize = argparse.Named<int64<n => 0 <? n and n <=? 16>>(default=4 short='t' help="spaces per tab")
    mode = argparse.Named<'tokens'|'ast'>(default='tokens' help="what to print")
    include = argparse.Named<array<Path>>(help="extra files, repeatable")
]

main = (argv:array<string>) => {
    let args = argparse.parse(Args argv about="tokenize a dewy file")
    if args.verbose printl"tokenizing {args.path}"   # args.path:Path, args.mode:'tokens'|'ast'
}
```

The command line fills the spec as a constructor call fills a record: bare words fill
the `Positional` fields in field order, `name=value` fills any field by name (positionals
included), and defaults fill the rest. A flag is `--verbose`, `-v` or `verbose=true|false`
(`--ignore-case` names `ignore_case`); a short on a valued argument is written `-t=2`, never
`-t 2`, and `--tabsize 2` is an error that says to write `tabsize=2`. A flag's short is its
first letter when no other flag without a `short=` of its own starts with it, `short='x'`
chooses one and `short=none` has none; flag shorts combine (`-in` is `-i -n`).
`argparse.Flag(default=true)` is on unless `--no-color` (or `color=false`, or its `short=`)
turns it off. `--` ends the options. A misspelled name is answered with the nearest one
(`unknown flag --ignore-cse (did you mean --ignore-case?)`). `array<T>` repeats
(`include=a include=b`; a positional array takes the remaining words) and defaults to empty;
`T?` defaults to `none`; any other argument without a default is required. Each value is
read by its type's text reader, `T(text)`, so a literal union accepts its members and a
refined integer its range ("level: '10' is not from 1 to 9"). A `Path` argument keeps the text as
typed, so a relative one starts in the working directory, where the user is. Declare the spec as a type to keep
its written order: an anonymous record's fields are in name order, so an anonymous spec with two
or more positionals is a compile error.

`argparse.parse` prints a usage error and the usage on standard error and exits with code 2;
`--help` (`-h`) prints the usage and exits with 0, as `--version` prints the program's name and
`version=` (`argparse.parse(Args argv version="1.4.0")`). `argparse.try` gives the record or an
`argparse.UsageError` (`message`, and the rendered `help`) instead; for `--help` and
`--version` its message is empty. The usage has a line per field: how it is written, its type
spelled in Dewy (a refined integer as its base and range, `int64, 1 to 16`), its help and its
default.

The library is ordinary Dewy over `fields(S)`, `$field`, overloads on the descriptor types and
`T(text)`. A type's text reader is `T(text)` for a number (`int64("42")`, `uint8`, `int`,
`float64`), a truth value (`bool("true")`), a refined integer (`Level("7")`, read and then
tested), a literal union (`Mode("ast")`) or a `Duration` (`Duration("90s")`: one number and
one unit, as a duration prints or a time literal is written, `90min`, `1.5hour`, `250ms`; a
day is a calendar period and is refused), also when `T` is a type parameter: each gives
`T | ValidationError` (`int(text)`: its kinds `NotAnInteger` and `TooManyDigits`), whose
`message` names the text and says what was expected (`'10' is not from 1 to 9`) and whose
`input` is the text. A usage error quotes it: `error: level: '10' is not from 1 to 9`.
Inside a generic function `T(x)` constructs a record type parameter as its name would.
`T.spelling` is a type as Dewy writes it, a compile-time string
(`int64<value => 0 <? value and value <=? 16>`, `'tokens' | 'ast'`, `array<Path>`).

### Contained paths

A `SafePath` is a `Path` proven not to escape its base. It is a `Path` in every
other way, so every method works on it and it passes wherever a `Path` is wanted.
A path is a `SafePath` when it is built from any mix of:

- hardcoded text;
- other `SafePath`s;
- components proven safe: one component with no `/`, not `.` or `..`, and not
  empty. These include integers, floats, booleans, text literals of that shape,
  and literal unions whose members all have it.

A component must follow a `/`. `p"{root}{n}"` could name a sibling of `root`, so
it is not a `SafePath`.

A path that joins unproven text to a base (`p"{root}/{name}"` with `name`
read at run time, `"{dir}/{name}"` made a path with `p(...)`) is a plain `Path`.
`root.confine(p)` gives `p` as a `SafePath`, or `PathEscape` (an
`error`) when `p` leaves `root`. `root.contains(p)` is the same test as a `bool`.
In the true branch of `if root.contains(p) {...}`, `p` is a `SafePath`, and it
stays one for the rest of the block after `if not root.contains(p) return ...`.

```dewy
let root = p"/srv/site/static"
serve_file = (f:SafePath):>Response | FileError => { ... }
handle = (req:Request):>void | PathEscape | FileError => {
    let f = p"{root}/{req.name}"
    serve_file(root.confine(f) or_throw) or_throw;
    if root.contains(f) { serve_file(f) or_throw; }
    let n = f.read_text   # warning: f may escape its base
}
```

Read-only record snapshots retain the proofs of the path values used to build
their fields: `let config=[file=p"/srv/cache/report"]` lets `config.file` pass
where `SafePath` is wanted. This also follows plain record copies and nested
fields. Writes, exposed storage, captured records and opaque copy/move hooks
require validation again when the field is just `Path`.

A record field or collection element declared `SafePath` has a checked contract:
construction, replacement, insertion and extension take only proven paths.
Reads retain the brand through aliases, generic records, copies, optionals and
collection iteration. For example:

```dewy
Config:type = [file:SafePath]
let config = Config[p"/srv/cache/report"]
let files:array<SafePath> = [config.file]
files.push(p"/srv/cache/next")
```

`SafePath` keeps `Path`'s runtime layout and passes where a `Path` is wanted.
An inferred copy keeps the brand; use a `Path` annotation on a copy that must
later hold ordinary paths.
Collection element contracts remain part of their types: a mutable parameter
requiring `array<Path>` cannot receive an `array<SafePath>`, since it could
write an unproven path. Assign a new proven path to a whole `SafePath` slot to
change it; writes or mutable aliases into its `.path` representation are
rejected. Function-value conversions cannot add a SafePath result promise or
remove a SafePath input requirement.
Text/JSON decoding and unchecked collection growth cannot manufacture the brand.
Decode external paths as `Path`, then validate them before placing them in
checked storage. JSON writing uses the same representation as `Path`.

A parameter, `let` or result declared `SafePath` takes only such a path. Passing
another is a compile error that names the fixes: `root.confine(f) or_throw` (the
editor applies it) or the `contains` guard. A path that joins unproven text to a
base and reaches a file operation without either gets a warning with the same
fixes: the file operations carry the soft precondition
`$warn_if path isnt? SafePath "may escape its base"`. They are reading, writing,
listing, `exists`, `size`, and the others above. A hardcoded path never warns,
and neither does a path taken whole (`p"{cwd}/{argv[1]}"`, `p(env("HOME") ?? "/")`):
it has no base to escape. A helper that joins its own parameter to a base warns
only where a call gives it unproven text. `$confine_external_paths` (provisional
spelling) in a module, function or block makes every path a file operation gets
there require a `SafePath` proof, the whole ones included, as a compile error
with the same fixes; `$confine_external_paths=false` opts a nested scope out.

The test reads the text alone. Both paths are split into parts, `p` must start
with `root`'s parts, and no part after them may be `..` or a root, even
`root/a/../b`, since a link at `a` could lead elsewhere. A link inside `root`
that points outside is not detected yet. Design:
[docs/design/contained_paths.md](design/contained_paths.md).

## Networking

`import net` gives blocking TCP sockets. Each call waits for its result and
gives a `NetError` (an `error` with a `message`) when the system refuses, or
`Canceled` when its task is canceled: a task waiting in `tcp_accept`,
`tcp_connect`, `tcp_receive` or `tcp_send` wakes up when its group is canceled
or its `within` deadline passes.

```dewy
import net
main = ():>void | net.NetError | Canceled => {
    let server = net.tcp_listen(0) or_throw           # 0: a free port, on loopback
    let client = net.tcp_connect("127.0.0.1" server.port) or_throw
    let peer = net.tcp_accept(server) or_throw
    net.tcp_send(client "hello") or_throw
    let got = net.tcp_receive(peer)
    if got is? none return                           # the client closed
    printl((got or_throw) as string | none)
    loop stream in [client peer] net.tcp_close(stream)
    net.tcp_close(server)
}
```

- `tcp_listen(port host="127.0.0.1" backlog=128)` gives a `TcpListener`, whose
  `port` is the one bound (the system's choice for port 0). `host` is a numeric
  IPv4 or IPv6 address; the default admits only this machine.
- `tcp_accept(listener)` waits for the next connection, a `TcpStream`.
- `tcp_connect(host port)` connects to a numeric address or `localhost`.
- `tcp_send(stream data)` sends all of a string or `array<uint8>`, waiting while
  the other side is slow to take it.
- `tcp_receive(stream largest=65536)` waits for some bytes and gives what has
  arrived, at most `largest`; `none` once the other side has closed and
  everything it sent has been read. Check `none` before handling the errors, as
  for other streaming reads.
- `tcp_close` closes a stream or a listener.

`tcp_connect`, `tcp_accept`, `tcp_receive`, and `tcp_send` also take a keyword
`timeout=` duration (`net.tcp_receive(peer timeout=50ms)`), adding `Timeout` to
the result when the deadline passes before the call completes. As on channels,
`timeout=0s` is a poll: a ready connection, buffered bytes, or room to write
wins it. A stream's `@conn.tcp_receive` can also be waited on in `select(...)`
alongside channels and tickers.

Cancellation reaches the group's own thread as well: a server can accept on the
thread that opened the group while a spawned client cancels the group when it
is done. Native
targets use the system's C library (Winsock on Windows). On the web, opening,
accepting, sending, or receiving on a TCP socket gives a `NetError`. Closing a
TCP handle there does nothing. The game library's WebSocket messages (`net.listen`, `net.connect`,
`net.receive`, `net.send`, below) come with the same import.

## Foreign functions

A function prefixed with `$extern` is a C function; its declaration has no body or `=>`. Its signature is
the C one: fixed-width numbers, `bool`, raw pointers `ptr<T>`, C structs (records
with C's layout, below), and as
parameters also strings (passed as a zero-terminated `char *`) and function types
(C function pointers). `int` is rejected, since its size is not fixed. Optional
keyword arguments give the C name and the library:

```dewy
$extern
strlen = (s:ptr<uint8>):>uint64
$extern
getenv = (name:string):>ptr<uint8>?
$extern(name='Sleep' lib='kernel32')
sleep_ms = (ms:uint32):>void
```

Without `lib=`, or with `lib='c'`, the function is in the C library
(`libc.so.6`, `libSystem` or `msvcrt.dll`); `lib='m'` is the math library.
Windows' `msvcrt.dll` predates C99: it has no `fma`, and its `strtod` reads no
hexadecimal floats, so name `lib='ucrtbase'` for those. Another
bare name is the system's usual file for it (`kernel32.dll`, `libz.so`,
`libz.dylib`), and a name with a dot or a slash is used as written
(`lib='libsqlite3.so.0'`). The library is loaded when the function is first
called. A web build imports it from the page under its Dewy name; Dewy has no
spelling yet for the JavaScript that supplies it.

A growable array with a refined length still supports `.ptr`: writing its
elements cannot change its length. Raw access to refined elements remains
rejected, because it could violate their storage contract.

`ptr<T>` is a raw pointer, never null; `ptr<T>?` may be null, which is `none` on
the Dewy side. `p[i]` reads and writes the `i`th `T` from `p`, `p + n` is `n`
elements on, and `p as ptr<U>` reinterprets it. A C function's result is the
claim of its declaration: one declared `ptr<T>` must not return null, and a
refined result (`$extern` before `toupper = (c:int32):>int32<b => b >=? 0 and b <=? 255>`)
is trusted to satisfy its refinement, so `uint8($unsafe toupper(c))` needs no
check. A parameter cannot state a refinement: check the value in Dewy first.
`xs.ptr` (provisional spelling) is the pointer to an array's elements, for C to
read or fill; it is valid until the array next changes length or is replaced.
An empty array's is not null either, though there is nothing to reach through it.

A pointer at the C boundary points to data with C's layout: fixed-width
numbers, bools, pointers, and records of them. Such a record is a C struct: its
fields in order, each at its natural alignment, so C fills one in place:

```dewy
TimeVal:type = [seconds:int64 microseconds:int64]
$extern
gettimeofday = (now:ptr<TimeVal> zone:ptr<uint8>?):>int32
main = ():>void => $unsafe {
    let now:array<TimeVal> = [TimeVal[0 0]]
    gettimeofday(now.ptr none);
    if now.length >? 0 { printl(now[0].seconds) }
}
```

Such a record also crosses by value, as C's struct: an `$extern` parameter or
result of type `Vec2:type = [x:float64 y:float64]` is C's `Vec2` argument or
result, passed in registers or memory as the C compiler would (System V on
x86-64 Linux, AAPCS64 on arm64), whatever its size:

```dewy
DivT:type = [quot:int32 rem:int32]
$extern
div = (numerator:int32 denominator:int32):>DivT
main = ():>void => $unsafe {
    let d = div(47 5)
    printl(d.quot d.rem)   # 9 2
}
```

Not yet on Windows, in a web build, as an argument to a variadic C function,
in a C function type or in an `$export` function: pass a `ptr<T>` there. On
macOS a struct must still fit in the argument registers.

`size_of<T>` and `align_of<T>` give a type's size and alignment in bytes, read
like an integer literal fixed at compile time. For a record with C's layout they
are C's `sizeof` and `alignof`, padding included, so a C call needs no
hand-counted size: `qsort(items.ptr uint64(items.length) size_of<Item> @by_sku)`.
Other types report Dewy's own representation for the target (a `string` field
is one pointer word).

A record holding a string, an array or another managed value has no C layout,
and a pointer to one is rejected in an `$extern` signature. `ptr<T>?` is C's
nullable pointer, one word wherever it sits (zero is `none`), so C fills a
`T **` out-parameter, an array of them or a record's field in place:

```dewy
$extern
strtol = (s:ptr<uint8> stop_at:ptr<ptr<uint8>?> base:int32):>int64
main = ():>void => $unsafe {
    let text:array<uint8> = "12ab" as array<uint8>
    text.push(0)
    let stop:array<ptr<uint8>?> = [none]
    printl(strtol(text.ptr stop.ptr 10))   # 12
    let rest = stop[0]
    if rest isnt? none { printl(rest[0]) }   # 97
}
```

Calling a `$extern` function, or naming it as a value, and reading or writing
through a `ptr<T>` need an unsafe boundary: `$unsafe` before the expression,
on its line or the line above (`$unsafe strlen(msg.ptr)`); `$unsafe { ... }`
covers several, and `$unsafe` before a declaration covers that declaration. The
compiler cannot check what foreign code does, so the boundary marks where a
person must. No bundle may hold `$unsafe`. A safe wrapper confines it:

```dewy
$extern
getpid = ():>int32
pid = ():>int32 => $unsafe getpid()
```

A foreign call is opaque to effect rows: a function declared `& no_effects`, or
any closed row, cannot call one. It may block, so a `parallel` body cannot call
one either; tasks can. On Linux, a program with tasks or `parallel` work that calls C loads C's
library on its main thread before its first task. A row written on the `$extern` declaration
itself (`$extern` before `labs = (x:int64):>int64 & no_effects`) is trusted instead, as
part of the unsafe claim: a `parallel` body may call a C function whose row excludes
`blocks` (`& no_effects`, `& no blocks`).

`$export` before a module function, on its line or the line above, gives it the
C calling convention, so C can call it through a function pointer; `$export(name='sym')`
names its symbol where the target exports one (WebAssembly builds export it to
the page). `@f` passes it where a C function type is expected:

```dewy
$extern
qsort = (base:ptr<int32> count:uint64 size:uint64 compare:((a:ptr<int32> b:ptr<int32>):>int32)):>void

$export
ascending = (a:ptr<int32> b:ptr<int32>):>int32 => $unsafe {
    if a[0] <? b[0] -1 else if a[0] >? b[0] 1 else 0
}
```

An exported function takes and returns the same kinds of values, `ptr<T>?`
included. A string parameter is C's `char *`, its bytes up to the zero copied into
a string as the function is called (a call from Dewy passes one the same way). Those
bytes must be UTF-8: other bytes stop the program, in every build, with a message
naming the function; a parameter that takes bytes is `ptr<uint8>`. A
refined result crosses as its base type, which the body proves, so `@f` fits a C
function type with the plain result. Native executables do not export symbols yet, so C reaches an
exported function only through a pointer that Dewy gives it.

A function prefixed with `$intrinsic` declares one the compiler provides
(`$intrinsic` before `sqrt = (x:float64):>float64`); any other name is an error.

## Loops, text and optional values

`printl(x)` writes a value and a line break; `print(x)` writes it without one.
`readl` is the input counterpart of `printl`: it reads one line of standard
input without its line break and gives `string | InputFailure`, where
`InputFailure` is the alias for `EndOfInput | FileError | Canceled | InvalidUtf8`
(`InvalidUtf8` for a line that is not UTF-8 text, which is consumed). It can be
written bare (`name = readl or_throw`), with parentheses (`readl()`), or with a
prompt printed first (`readl("name? ")`, or provisionally `readl"name? "`). When
standard input is a terminal, `readl` provides an interactive line editor
(cursor movement by UTF-8 grapheme cluster, Home/End and Ctrl+A/E,
Backspace/Delete, Ctrl+W/U/K, word moves, in-process history with Up/Down,
Ctrl+R reverse search, wide characters, and terminal restoration on exit,
Ctrl+C as `Canceled`, and Ctrl+D on an empty line as `EndOfInput`); when
standard input is piped or redirected, it reads plainly with no escape codes.
An unhandled `EndOfInput` reaching `main` is reported as `error: EndOfInput`,
exit 1 (its own `exit_code`, unless the program's errors pin that code).

The rest of console input lives on `console`, leaving `input` free as a local
name. `console.input(prompt)` shows the prompt and reads a line (`string |
InputFailure`); `console.input_int(prompt)` and `console.input_float(prompt)`
ask again until a number comes (`int64 | InputFailure` and `float64 |
InputFailure`), with `console.input_int` explaining a bad line as
`'<text>' is not a whole number: try again`; `console.input_int("n? ") ?? 0`
gives 0 for every input failure, `Canceled` included.
`console.read_line` reads the next line of standard input without its
line break and gives `string | Canceled | FileError | InvalidUtf8 | none` (`none`
at the end of the input, so a loop stops on any non-string with `if line is?
exception break`). `console.read_stdin` reads all of standard input and gives
`string | FileError | Canceled | InvalidUtf8`. Standard input that is not UTF-8
is never a `string`: every reader reports it as `InvalidUtf8`, as `read_text`
does for a file.
On a terminal, `print` and `printl` show at once, a `print` without a line break
too (a prompt, a `\r` progress line). Output to a file or a pipe is collected and
written in large pieces, and written out whenever the program waits or stops: before
it reads standard input, starts or waits for a child process, waits on the network
or sleeps, before anything goes to standard error or a `$breakpoint` prompt, and when
it ends, by a panic, Ctrl-C or SIGTERM too (it still ends by that signal). A server's
`printl("listening on {port}")` reaches a parent reading the pipe while it waits.
A failed write to standard output does not stop `printl`, which stays `void`: the
program ends with `error: could not write standard output` and exit 1. Output to a
closed pipe (`| head`) ends the program quietly.
They are the prelude's shadowable names for `console.printl` and `console.print`.
`print(x file=stderr)` (and `printl`) writes to another stream: `stdout` and
`stderr` are in the prelude. The prelude `console` also has `info` (as
`printl`), `warn` and `error` (standard error, yellow and red on a terminal) and
`debug` (standard error; left out of release builds, its arguments unevaluated):

```dewy
console.info("loaded {1 + 2} files")
console.warn("cache is stale")
printl("plain text on standard error" file=stderr)
console.debug("only in debug builds")
```

Colour is used only when the stream is a terminal. `NO_COLOR` (set and nonempty)
turns it off; otherwise `FORCE_COLOR` or `CLICOLOR_FORCE` (nonempty, not `0`)
turns it on. A program overrides both with `console.color='always'`, `'never'`
or `'auto'` (the default).

Optional types use `T?`, including generic types such as `array<uint16>?`
and nested `array<array<uint16>?>?`. `none` represents an absent value.

Use `value ?? fallback` to unwrap an optional or provide a default. The left side
runs once; the fallback runs only when it is `none` or an exception value (an
error such as `int(text)`'s `NotAnInteger`, or a search's `Missing`), and the editor
shows which failures a `??` covers. `Canceled` is an exception and also takes the
fallback.
`value ??<Missing | ParseError> fallback`
covers only the kinds listed (and `none` only when it is listed); any other
failure passes on as the result, for `or_throw` or a `match`. Listing a kind the
value never holds is an error. A leading `~` reverses the selection.
`value ??<~Canceled> fallback` defaults every other failure (including `none`)
and keeps `Canceled` in the result. A redundant exclusion warns. With
`or_throw<~Canceled>`, every other failure leaves the function and `Canceled`
stays in the value. In a loop, `(jobs.receive ??<~Canceled> continue) or_throw<Canceled>`
lets cancellation leave the function before the wait is retried.
Under `$explicit_cancellation`, name or exclude `Canceled` (see "Parallel CPU work").
The fallback may also be `return x`, `break` or
`continue`, on `??` and `??<...>` alike: `let n = int(text) ?? return 0`,
`let v = int(line) ?? continue`. Zero, `false` and empty
collections are present values. Chains associate right, so
`first ?? second ?? default` picks the first present value. A final optional
fallback keeps the result optional. With an expected union type that admits both sides, `??` returns that union; without an expected type, it uses the existing fallback inference. Arithmetic binds more tightly than `??`,
while comparisons and boolean operators bind less tightly:
`int(text) ?? 0 >? 10` compares the selected number with 10. Since
`count ?? 0 + 1` is `count ?? (0 + 1)`, a literal fallback followed by
arithmetic draws a warning; parenthesize either way to say which is meant.

```dewy
let address = env("JOIN") ?? "localhost"
let port = int(env("PORT") ?? "47200") ?? 47200
```

The left operand must be optional or fallible. Use `mapping.get(key) ?? fallback` for an
optional dictionary lookup. Direct indexing returns the stored element itself.
The present arm keeps its payload's numeric refinements: if dictionary values
are `int<(>=? 0)>`, `mapping.get(key) ?? 0` is proven nonnegative too.

Loop bindings can unpack structured values, including nested groups:

```dewy
let scores:dict<string array<int length=2>> = ["red"->[20 22] "blue"->[4 8]]
loop [team [home away]] in scores { printl"{team}: {home+away}" }
let rows:array<array<int length=3>> = [[1 2 3] [4 5 6]]
loop [x y z] in rows { printl(x+y+z) }
```

With two bindings, dictionaries yield the key first and the value second.
For example, `loop {team score} in scores` binds `team` to each key and
`score` to its value. Several bindings over an array unpack
each element by position for arrays/tuples or by field name for records. Nested
values follow the same declaration rules and keep independent value semantics;
the fixed lengths above prove each unpack, where a plain `array<int>` element's
length would be an obligation.

A dictionary binder may be followed by `and` conditions, and `else` runs if its
body never enters. Nested groups also work in indexed-sequence `and` headers;
`or` headers yield optional values and do not support unpacking groups.

Dictionaries also work in counted and zipped headers:

```dewy
loop i in 0.. and team in scores { printl"{i}: {team}" }
loop [team [home away]] in scores and factor in [2 3] {
    printl"{team}: {(home+away)*factor}"
}
```

The counter is a position starting at zero, independent of dictionary keys.
Dictionary iteration follows insertion order, skips removed entries and retains
a snapshot of its input. Combined sources evaluate once in source order. An
`and` header stops at the shortest input; an `or` header keeps going until all
inputs finish, yielding `none` for exhausted inputs.

Records with a `length` function (`container.length`) and `__index__(container index)`
work as finite indexed sequences in loops and comprehensions. Length describes
integer positions from zero through `container.length-1`. For example:

```dewy
Series:type = [first:int count:int]
length = (s:Series) => s.count
__index__ = (s:Series index:int) => s.first+index

let values = [loop value in Series[40 3] value] # [40 41 42]
```

The source expression evaluates once and iteration retains its value; modifying
the original container leaves that input intact. Ordinary loops, counters,
combined `and`/`or` headers, destructuring, labels and fallback arms work with
these sequences. To edit the original container, use its indexed assignments.
The [Ring example](../examples/ring.dewy) and
[history program](../examples/history.dewy) use this interface across
module imports without a separate iterator allocation.

*Provisional:* a value whose type has a `next` method, giving the next element
or `none`, is an iterator; a loop calls `next` until it gives `none`.
`loop x in it` steps a copy of the iterator. To steer the traversal, bind the
iterator and loop over its place: `loop x in @it` steps the bound iterator
itself, so the body can call its other methods (`it.seek(i)`, say). The bundled
`tree` module's walk visits a tree depth first, each node before its children,
and its `skip_children` leaves out the children of the node it gave last:

```dewy
from tree import Tree
let files:Tree<string> = []
let home = files.add("home")
files.add("old.txt" files.add("drafts" home))
let w = files.walk
loop name in @w {
    if name =? "drafts" { w.skip_children() }
    printl(name)   # home, drafts
}
```

An iterator loop binds one value (unpack it in the body) and is not part of a
combined header yet.

`loop x in xs` iterates the value `xs` has at loop entry. The body may change
`xs`; the iteration does not see it, and no copy is made unless the body writes
`xs`. `loop x in @xs` iterates the place live instead: each step reads the
current length and element, so pushes and edits made by the body are seen. This
is the worklist idiom:

```dewy
let order:array<int64> = [start]
loop node in @order {
    loop next in edges[node] {
        if not seen[next] { seen[next] = true order.push(next) }
    }
}
```

An index read back from a local integer array is in bounds where every one put there was:
if `order` starts with indices of `edges` and the loop only pushes indices of `edges`,
`edges[node]` needs no check. An empty worklist can take its first index under a
guard, as in `if edges.length >? 0 { order.push(0) }`. The same holds of a stack
emptied with `pop`, and of the parts
of pairs or records: with a queue of `[r c]`, each pushed where `grid[r][c]` is in bounds,
`grid[r][c]` needs no check when `let [r c] = queue.pop()` reads one back. A filtered comprehension can
supply those coordinates to `extend`, or provide candidates to pick by index.
On a rectangular grid, averaging two in-bounds coordinates with `(a+b)//2`
keeps the result within the same axis.

A queue can also carry dictionary membership. If its seed and every value
pushed are keys of a local dictionary that retains its keys, a queue element
can index that dictionary directly. In a predecessor table whose stored values
are also keys, following the predecessor preserves membership at each step.

For a neighborhood average, the offset ranges `[-1..1]` both visit zero.
When the center pixel is in bounds and its branch increments the local pixel
count, that count is positive after the loops and can divide the sum.

A stack can also be lent to mutually recursive functions. When every returning
path preserves its entry length, a caller can push, lend the stack, and pop
again. The same rule applies to an array field of a lent record.

Changing the length of an array that a loop iterates by value is a compile error
if the loop can repeat after the change. This applies to a binding or field path
in a single or combined header. Use `loop x in @xs` for a live loop with one
binding, or bind a snapshot first (`let snapshot = xs`) and write `x in snapshot`
in the header. Combined headers use the snapshot form.

The body may change the length once on a path that leaves every active by-value
loop over that array with `break`, `return` or an `or_throw` that returns an error.
For example, `loop i in 0.. and x in xs { if x =? wanted { xs.pop(i); break } }`
removes the first match. The loop index is in bounds while `xs` retains its
length. If an earlier operation could have shortened `xs`, prove the index is
in bounds at `pop(i)`. A `defer` that changes the length inside the loop is an
error.

The name in `loop x in xs` holds the step's own copy of the element, so it can be
changed like any local (`loop x in xs { x += 1; total += x }`); the array stays as
it was. A write that nothing reads afterwards is a warning naming `loop @x in xs`,
since it was probably meant for the element.

Use an explicit place binding to update stored array elements:

```dewy
let values = [20 21]
let saved = values
loop @value in values { value += 1 }
# values is [21 22]; saved is still [20 21]

loop @rock in game.rocks {
    rock.pos += rock.vel*dt
    rock.angle += rock.spin*dt
}
```

`@item` names the current element. Assigning it, changing its fields, calling a
mutating method, or passing `@item` to a function updates the array. Copies of
the array or element remain independent, including copies made inside the loop.
Ordinary function parameters still hold independent values: a mutable loop over
a value parameter changes that function's copy; an `@` parameter reaches the caller.

This form accepts dynamic or fixed arrays named by a binding or field path
(`items`, `game.rocks`). In a combined header it joins counters from 0 and
conditions over that one array: `loop i in 0.. and @job in jobs { job.id = i }`.
Indexed sources, slices, temporary expressions, custom sequences, mutable
destructuring and other combined headers are not supported yet.
Nested mutable loops work, as do comprehensions, labels, early exits and fallback
arms. A fallback runs only when the body never ran, as for ordinary loops.
Keep the source array's length and storage intact during iteration: collect
removals/additions separately and apply them afterwards. The compiler rejects
visible resizing or replacement; indirect changes through callbacks still have
runtime bounds checks. An escaping callback captures an independent snapshot
of the element. The mutable place itself cannot be kept through an explicit
shared capture for later changes.

Read-only helpers may inspect the source during a mutable loop, including through
method syntax such as `values.first`. The resolved parameter types determine
whether a call can mutate its arguments. Calls that can resize the source through
an `@` parameter or a global still cannot run inside that loop. A generator cannot
yield inside a mutable loop over a global that some function can resize: whoever
pulls from it runs at the yield.

`loop condition { ... }` repeats while the condition holds. Ranges such as
`[0..10)` exclude the upper bound. Give the first two values for a stepped range:

```dewy
loop x in [0, 16..width) { printl(x) }
loop y in [10, 8..0] { printl(y) }
let odd_squares = [loop i in [1, 3..10] i*i]
```

The step is the second value minus the first; it can ascend or descend but must
be nonzero: distinct literals or facts that order the two values (`if step >? 0`, `if step not=? 0`)
prove it, and an unproven one is an error, or a check where the scope allows one. `]` includes the endpoint and `)` excludes it. Starting values and
the endpoint evaluate once in source order. Iteration uses counters without
building an intermediate array. A written `int` bound makes an integer range
yield `int` values, in either endpoint order. For example, `[items.length..n)`
works for an `n:int` outside `int64`, including when the range is empty.
An integer literal takes the type it ordinarily takes from the other values.
An inferred array of counter values can take its `int64` element type from a
later consumer when the bounds are proven to fit.
Comprehensions and membership use the same exact integers. Slices still require
proof that their selected positions are within the sequence's bounds.

Bounded integer loops terminate safely at the integer type's limits, including
an inclusive maximum endpoint. Open-ended ranges such as `[0..]` or `[1,3..]` panic if they exhaust their fixed-width
integer type; `break` and `continue` work normally. Exhaustion is an obligation: prove that
the loop stops first, or allow a runtime check and its `panics` effect. Narrow counters
never use the 64-bit progress assumption; `$no_assumed_bounds` disables that assumption
for 64-bit counters too.
Signed-word stepped ranges, including open-ended counters, also work in combined
headers: `loop i in [0,2..] and item in items { ... }` (the finite partner does not
yet prove the counter's exhaustion obligation, so this needs `$runtime_checks`). A condition can bound the

counter, and comprehensions use the same forms. `or` headers expose optional
values as usual; the open counter continues after a finite partner ends, until
the body exits or another requested counter value would overflow. Bounded
combined counters use a stored range's element type. Open stepped counters in
combined headers use `int64`. Arrays support stepped slicing as described above;
strings support contiguous grapheme slices.

Store a bounded range to reuse it, pass it to functions or return it:

```dewy
evens = [0, 2..100)
sum = (r:IntRange):>int64 => {
    let total:int64 = 0
    loop value in r { total += value }
    return total
}
printl(sum(evens))
printl(42 in? evens)
```

A range is the sequence of integers it produces. Spread, `[r...]`, `set[r...]` and
`add([3..4]...)` take those; `xs.extend([0..n))` appends them. A range written where an
array is expected builds it, its elements proven to fit as usual: `let xs:array<int64> = [0..n)`,
`total([1..10])` for a parameter `xs:array<int>`. A stored range does not convert by itself:
write `[r...]`.

`IntRange` is a small lazy value with signed `int64` endpoints. It captures its
bounds once, retains no array, and each loop gets an independent cursor. Copies,
arrays, record fields, `and`/`or` loops and membership work normally. Ordinary
loops keep their counters in scalar locals. A default-initialized `IntRange` is
empty. Even an interval covering the full signed-word domain takes constant
storage; use `break` to consume a prefix. Use a comprehension to materialize an
array when needed. Stored ranges currently require both endpoints; open ranges
remain available directly in loops and unit-range membership.

A stored range with an `int` bound captures its bounds as exact integers and
yields `int` values. A destination of type `IntRange` requires the captured
bounds to fit in `int64`. Parallel ranges also require that proof.

For bounded integer ranges, `(` excludes the first specified value:
`(0..3]` yields `1, 2, 3`, `(0..3)` yields `1, 2`, and `(0,3..10]` yields
`3, 6, 9`. This works in ordinary/combined loops, stored values and membership.
Excluding a single-element interval makes it empty, even at an integer limit.
An exclusive-first range also selects array elements: `values[(0..3]]` selects
indices 1, 2 and 3. Open-ended left-exclusive ranges are not implemented.

Combined headers walk supported iterables together:

```dewy
loop i in 0.. and character in "café 🙂" {
    printl"{i}: {character}"
}
```

`and` stops when an input ends or a condition fails. `or` keeps going until
all its inputs end; each exhausted input supplies `none`:

```dewy
loop left in [10 20] or right in [1 2 3] {
    if left isnt? none { printl(left) }
    if right isnt? none { printl(right) }
}
```

Inputs and range bounds are evaluated once, in source order. Conditions run
from left to right and can refer to earlier bindings. An `or` group accepts
iterator bindings; ordinary boolean `or` still works in a condition.

`as` binds more loosely than `in`, so a converted source is parenthesized:
`loop byte in (text as array<uint8>) { ... }`; without the parentheses the
conversion would take the whole header, which is an error.

A loop has one form, `loop condition body`, wherever its line breaks fall. A
loop that runs until `break` or `return` leaves it is `loop true { ... }`. A
block may be the condition, evaluated before each pass:
`loop { calls += 1; calls <? 4 } { total += 1 }`; `loop { ... }` alone has no body.
A block condition whose body starts on the next line is an error, since it
usually means `loop true { ... }`; start the body on the condition's line.

An `else` after a loop runs only if its body never enters:

```dewy
head_or = <T>(values:array<T> fallback:T):>T => {
    loop value in values { return value }
    else { return fallback }
}
```

After any body iteration, including one that ends with `break` or `continue`,
the fallback is skipped. Conditions and iterator exhaustion both determine
whether the body enters. Chains can mix `if`, `loop`, `else if`, and `else loop`.
Each loop's bindings and label belong to that arm; they are unavailable in its
fallback. A comprehension can collect fallback elements for an empty loop.
A loop expresses its body's values: a collector takes them, and a function
without a written result that ends in one gives them, as in
`squares = (n:int) => { loop i in 0..n i^2 }` and `[squares(3)]`.

Place `$name` before a loop to target it from nested loops:

```dewy
$rows
loop row in [0..height) {
    loop column in [0..width) {
        if skip_row(row) { continue $rows }
        if finished(row column) { break $rows }
    }
}
```

`continue $rows` advances that loop; `break $rows` exits it. Both release values
from the scopes they leave. Labels work with ordinary and combined headers,
stored ranges and strings. Active labels must be unique within a function;
a label can be reused after its loop ends. A closure cannot exit its caller's
loop. Unlabeled exits still target the nearest loop.

### Generators

`lazy` turns a group, block, or loop into a `generator<T>`. Nothing inside the
`lazy` body runs until values are pulled from it; ordinary function calls stay
eager, and functions return generators like any other value.

```dewy
squares = ():>generator<int> => lazy loop i in 0.. { i * i }

primes = ():>generator<int> => $outer lazy loop n in 2.. {
    loop d in 2..n {
        if d * d >? n { break }
        if n % d =? 0 { continue $outer }
    }
    n
}

fib = ():>generator<(int int)> => lazy {
    let a = 0
    let b = 1
    loop i in 0.. {
        (i a)
        let next = a + b
        a = b
        b = next
    }
}
```

A generator yields one value per advance: `lazy (1 (2 3) 4)` yields four values
just like `[1 (2 3) 4]`. When a multivalue element type is declared (such as
`generator<(int int)>`), each multivalue is yielded as one step. Inside a `lazy`
body, `child()...` delegates to another generator and `xs...` spreads a
sequence; a label prefixing a `lazy` body (`$done lazy { ... break $done }`)
ends it early, and on a single top-level loop (`$outer lazy loop ...`) also
targets `continue $outer`.

Pull values with `loop x in g`, limit infinite generators with combined headers
(`loop _ in [0..10) and p in primes() { ... }`), or collect them with `[g...]`.
A loop borrows a named generator without ending it (`loop x in g { break }; [g...]`),
while a temporary in the loop header (`loop x in make_gen() { break }`) is owned
by the loop and cleaned up immediately on exit. Generators are move-only and
move at their last use. Spreading a generator into fixed parameters works only
when it is visibly fresh with a fixed item count (`add(lazy (20 22)...)`).

Failures travel as values (`generator<int64 | ReadFailed>`). Inside a `lazy`
body, `or_throw` (or `or_throw<E>`) yields the matched failure as the
generator's last value and ends it; callers can inspect items directly or unwrap
them with `loop x in g or_throw { ... }`. `defer` inside a `lazy` body registers
non-failing cleanup that runs in reverse order on normal finish, early stop,
failure, or drop of a suspended generator (and never runs if the generator was
never started). Local non-escaping generator pipelines consumed by one loop fuse
into that loop without heap allocation.

`$breakpoint` is a statement that prints `── breakpoint at file.dewy:LINE ──` and
the function's live bindings (`name = value`, strings quoted; functions, types,
ranges and hidden bindings are left out) to standard error, then opens a prompt.
Run with `dewy file.dewy` (Linux, a debug build), the prompt is the prompt of
`dewy` (see "Interactive prompt"): the paused function's parameters and locals,
what a closure's code captures, the fields of a method's receiver, and the names
of the file it is in are in scope, any input the prompt takes evaluates the same
way, and assigning to a binding changes it in the program. It can be in any file
of the program, and in any function: a method, a closure, a generic function, a
task, the body of a `parallel`. Declarations an input makes stay for later
breakpoints in the same file. `\c` (or an empty line, or the end of input)
continues, `\q` quits with status 130, `\h` lists the commands; a panic or error
in an input leaves the program as it was before that input. A `$breakpoint` an
input reaches does not stop again. The program keeps its output and its exit
status.

While the prompt is open, the program's other threads (its tasks, a `parallel`
loop's other steps) wait, and go on when it continues; breakpoints that several
reach open one after another. An input that waits for one of them, as for a
channel it would send on, waits for ever: Ctrl-C stops the input.

A program that was built (`dewy build`, `--release`, other targets) has no
compiler beside it: it prints the bindings and reads `\c`, `\q` and `\h` from
standard input, refusing anything else. Under the VS Code debugger (F5) it stops
in the editor instead. At the top level `$breakpoint` shows only local bindings.

Assertions are directives with their own argument grammar:
`$runtime_assert condition` or `$runtime_assert condition, "message"` checks
the condition when the program runs; a failure reports the condition (or the
message, which may interpolate values) and exits with status 101. Its type
tests narrow for the rest of the block, as after `if not condition return`:
after `$runtime_assert r isnt? Oops`, `r` is its other members.
`$assert condition [, "message"]` must be proven while compiling. The compiler
uses constant facts and settled type tests, then executes ordinary checked code
for closed compile-time requests. For runtime scalar values, it also uses
builtin comparison guards, interval/nonzero facts, assignments, snapshots and
successful `$runtime_assert` conditions. Early returns remove unreachable
paths; joins retain only evidence shared by every incoming path. Calls forget
facts about mutable or exposed storage, and loops forget changing values.
Symbolic operands may use pure scalar terms, record fields, array lengths, and
array elements whose indices are proven in bounds. Copies retain captured value
facts; parent replacement and possibly overlapping element stores invalidate the
corresponding current projections. Reserve and element replacement preserve the
containing length. Calls and nonlinear inference remain unsupported in erased
symbolic operands. An erased assertion cannot introduce
a new implicit closure capture; existing runtime captures remain usable.
An unknown assertion reports `cannot prove assertion` with its reason
(a missing bound, an invalidating call, assignment, resize or loop, a path
lacking evidence, an unsupported operation or an exhausted
budget). Notes point at the invalidating event and at the earlier guard whose
fact described the replaced value, and may show a *possible* witness: values
consistent with the known bounds, never a claim about a real execution. A false
condition reports `assertion refuted`; failed closed evaluation reports the source operation and
compile-time call chain. Division and bounds checks use the same fact prover
(proven ones emit no runtime check, and unproven ones are compile errors by
default unless `$runtime_checks` or `$prototype` is active).
An `$assert` never becomes a runtime check. The directive owns the comma
after its condition, and `$assert(condition, "message")` is the same form.

`$warn_if condition "message"`, on the line before a function declaration, is a
soft precondition: a call from the program's own code gets a warning with the
message (an editor squiggle too) unless the compiler proves the condition false
there. It never stops a build and adds no code. The condition is a type test of
a parameter (`x isnt? Small`, decided from the argument's checked and narrowed
type), integer comparisons of parameters, their `.length` and constants whose
negation is a conjunction (`i <? 0 or i >=? xs.length`, decided from the facts
at the call, as a refined parameter is), or `p isnt? SafePath` (see "Contained paths").
Any of these may be joined by `and` to calls of a predicate on parameters,
`f(x)` or `not f(x)`: where every argument is a constant, the predicate runs while
compiling, and a false conjunct proves the condition false (`zoned(text pattern)`
warns of no zone only when the pattern does not read one with `VV`).
General compile-time execution has no mandatory step limit or termination proof.
It cannot read runtime locals or mutable globals, mutate global state, perform
I/O, call external functions, or access host memory. Bounded read-only views of
evaluator-owned integer buffers support ordinary library scanners, including
Unicode string length. The library's text operations (`split`, `find`, `replace`,
`join`, `upper`, `int(text)`, …) run there too, so a validator can use them. Existing `$include_bytes` inputs retain their tracked
file dependencies. Indirect/capturing calls, raw writes, generated declarations
and general artifact/host APIs are not yet supported; unsupported operations
are diagnosed, never silently deferred to runtime.
`fields(T)` is a compile-time sequence of a record type's field descriptors.
Each descriptor has `.name` (a constant string) and `.type`. A loop over
`fields(T)` specializes its body for each field when the enclosing function is
instantiated. `value.$field(name)` reads or writes the ordinary field selected
by a compile-time string; runtime names require a dictionary. For example:

```dewy
copy_fields = <T>(value:T) =>
    [loop f in fields(T) $field(f.name) = value.$field(f.name)]
```

A loop in a record literal expands into ordinary named fields, whose types are
inferred independently. Constant arrays can also supply these iterations:
`[loop name in ["x" "y"] $field(name) = 0]`. Nested record loops are supported;
conditional record shapes and general generated declarations are not. Field
descriptors themselves cannot escape into runtime storage. Compile-time string
operations include interpolation of text, machine integers and booleans
(`$field("{row}{col}")`), slicing and ordinary checked string-library calls;
indirect/capturing calls remain unsupported.

`$lend(bytes) expression` lends a named `array<uint8>` read-only;
`$lend(@bytes reserve=n) expression` lends it writable and reserves **n additional
bytes**. Reservation is evaluated once, checked for negative values and length
overflow, and writable storage detaches from COW snapshots before access.
Inside the expression, `__load_i64__(bytes)` gives the unpinned storage address,
`__load_u8__(address)` reads a byte, and `__store_u8__(value address)` writes one.
`bytes.set_length(n)` requires a writable loan and checks `0 <= n <= entry_length
+ reservation`, regardless of spare geometric capacity. Known violations are
rejected; otherwise the bound is checked at runtime, including release builds.
Raw byte initialization and address bounds remain the caller's responsibility.

Loan addresses and derived integers cannot escape through results, returns,
stores, captures, aggregates or unreviewed calls. The owner cannot be copied,
aliased, replaced or resized during the loan, except by `set_length`. Nested
loans on different owners work; conflicting loans and exposed/shared owner
views and mutable parameter owners are rejected. Address-controlled branches and closure construction inside
loans currently reject conservatively. Raw writes require a writable address origin. Ordinary scalar results and early exits are supported; after
the expression the owner is an ordinary value and is freed normally.

`$allocator(@scratch) expression` makes an `Arena` the context allocator for
the whole next expression (braces group statements): everything the expression
allocates, in it and in the functions it calls, bumps the arena's cursor.
`scratch.reset()` gives all of it back at once:

```dewy
let scratch = Arena[]
loop request in requests {
    let summary = $allocator(@scratch) build_summary(request)
    send(summary)
    scratch.reset()
}
```

The expression's value leaves with independent storage of the enclosing
allocator (the heap, or the arena of an enclosing `$allocator`): it is copied
out, so a reset never invalidates it. Static data such as string literals is
not copied. Separate arenas nest; the inner value is copied into the outer
arena. Everything else the expression allocates must die inside it, which the
compiler proves rather than checks at run time. Inside the expression:

- a variable declared outside it may only be given plain data (numbers, flags,
  records of them), and not through an array or string, whether written directly
  or by a call through an `@` argument; a function it calls may not change a
  global that holds managed values or a shared capture;
- `return`, and `break`/`continue` to a loop outside it, are errors;
- the lent arena cannot be used, reset or lent again;
- closures made in it capture snapshots only, and function values made
  outside it cannot be called from it;
- its value cannot hold closures, resource owners or raw pointers.

Under `$explicit_copies` the copy out is a costly copy like any other, strings
included: end the expression with `.copy()` to ask for it
(`$allocator(@scratch) build_summary(request).copy()`).

The bundled library's raw-memory code (output, the allocator, system calls) is
trusted not to keep what it is given; starting threads or tasks is not. An `Arena` is a value: a copy is another
arena, and dropping one gives its memory back. A build with `-g` fills reset
storage with `0xdb`.

`arena(bytes)` makes an arena with its whole capacity acquired at once; it
gives `Arena | OutOfMemory`, the latter when the system refuses the memory. It
never takes more: an allocation past its capacity is refused. A fixed arena
starts every `$allocator` expression empty. Under `$no_hidden_costs` this is
how allocation is made explicit: inside `$allocator(@a) expression`, where `a`
is a local made by `arena(n)` with a constant `n`, allocation is allowed when
the compiler proves it fits `n` bytes (array literals of known length, in loops
over constant ranges); anything else is reported with the reason.

```dewy
$no_hidden_costs

count = ():>int64 | OutOfMemory => {
    let a = arena(4096) or_throw
    let n = $allocator(@a) {
        let xs:array<int64> = [1 2 3]
        xs.length
    }
    n
}
```

Ordinary allocation is infallible: when the system refuses memory the program
ends with a report. `$explicit_allocation_failure`, written alone at the top of
a module, makes each of its functions that may allocate return
`T | OutOfMemory` (functions over fixed-width numbers only, and functions whose
effect row excludes allocation, keep their result).
A refusal while such a function runs, from the system or from a fixed arena,
drops the resource owners made since it began and makes it return
`OutOfMemory`; memory the interrupted work held is not freed. An `OutOfMemory`
reaching `main` prints `error: OutOfMemory`. WebAssembly cannot return to the
function, so a refusal there still ends the program.
In such a module a value that may be `OutOfMemory` is handled before it is used:
reading a member through it, calling a method on it or showing it (`printl`, an
interpolation) is an error, so a refusal cannot pass unseen. Pass it on with
`or_throw`, test it (`if r is? OutOfMemory`, `match`) or fall back with `??`.

Other directives of the design (`$no_prelude`,
`$unsafe_assume`, …) are reported as not implemented yet where they
appear.

`value.copy` requests an independent value. It evaluates the receiver once
and supports arrays, records, dictionaries, sets, strings, closures and
optional/union values. Parentheses are also accepted (`value.copy()`).
Declared `copy` members take precedence. The operation preserves ordinary
value semantics, including private closure state, and may share COW storage
until a write or transfer a fresh result instead of duplicating it.

`$explicit_copies` rejects unproven implicit costly copies in the module,
function or block it is written in (see "Directives"), including unused checked
function bodies; `$explicit_copies = false` keeps the ordinary COW policy.
Costly values include dynamic arrays, records/containers with mutable heap
payloads, and closure environments. Scalars, fixed inline storage and shared
immutable strings are exempt. Stable read-only record snapshots can share
their payloads. A slice or repeated heap-bearing element also has a copy
obligation.

Write `.copy` for an independent snapshot, borrow a stable value for reading,
or arrange a last-use transfer. The compiler transfers dead local values and
unboxed record fields, distinguishes conditional return paths, borrows
read-only arguments and iteration sources (including a method's own field when
the call can change only other fields), reads `extend` and spread sources
without copying them, and infers owning parameters for closed direct calls. Moves clear their old storage before cleanup. Loops,
captured or exposed owners, live readers, and indirect calls retain conservative
checks when these proofs do not apply. This directive does not forbid fresh
allocation or panics, and is not a separate no-detach guarantee.

String length, indexing, slicing and iteration use extended grapheme clusters.
`"é🙂".length` is 2. **CR LF (`"\r\n"`) is one grapheme cluster, so `"\r\n".length` is 1 and iterating a string yields `"\r\n"` as a single character. Use `text.lines` to split lines safely instead of matching `"\n"` one character at a time.** A text literal can supply enough grapheme length
information to prove its index and slice bounds. String loops stream from an
independent input snapshot;
changing the source variable does not change the remaining input. They create
one independent string per visited grapheme, so `break` and `return` avoid
collecting or scanning the remaining text. `graphemes(text)` (and `text.graphemes`) explicitly collects
all graphemes into an `array<char>`. Foreign malformed UTF-8 panics when examined,
including the lookahead needed to find a boundary; an unvisited tail is not
validated. Indexing scans from the beginning; use string iteration to visit
every grapheme in one pass.
In `loop i in 0.. and c in line`, `i` is the grapheme index of `c`. The compiler
can prove `line[i]` and `line[i..]` are in bounds while `line` holds the loop's
input snapshot.

`text.upper` and `text.lower`
return independent strings using Unicode's default full case mapping (as
Python's `str.upper` and `str.lower`, locale-free), so a result may be longer or
shorter than the text: `"café".upper` is `"CAFÉ"`, `"straße".upper` is
`"STRASSE"`, `"İ".lower` is `"i̇"` and `"ǅ".upper` is `"Ǆ"`. A capital sigma that
ends a word lowers to `ς`. Unmapped characters and malformed UTF-8 bytes are
preserved; these byte-oriented transformations do not perform grapheme validation.
`text.startswith(prefix)` and `text.endswith(suffix)` test the ends of a string.
Success with a known nonempty pattern proves the text is nonempty, so
`if not text.startswith("=") return ...` permits `text[1..]` afterward;
`text.remove_prefix(prefix)` and `text.remove_suffix(suffix)` give the text without
that end when it has it (once), and the text unchanged otherwise.
`text.trim_start` and `text.trim_end` drop whitespace from one end (`trim` both;
`text.trim(chars)` drops any of the graphemes in `chars` from both ends instead,
whole graphemes as indexing counts them, so `"x\u0301".trim("x")` keeps its accented `x`,
and `text.trim_start(chars)` and `text.trim_end(chars)` from one end),
`text.split(sep)` gives the pieces between separators (`"a,,b".split(",")` is
`["a" "" "b"]`, and `""` splits into extended grapheme clusters) and `text.split` the words between runs of whitespace (none for
blank text). Whitespace for `trim`, `trim_start`, `trim_end` and `split` is what
`is_space` counts, a grapheme at a time: Unicode's spaces such as U+00A0 and
U+3000 as well as ASCII's, a space with combining marks over it included;
`text.lines` gives the lines without their `\n` or `\r\n` breaks (a lone `\r` stays in
the text; a final break adds no empty line), `text.chars` and `text.graphemes` its graphemes as `array<char>` (as `graphemes(text)`), `text.count(part)` the
nonoverlapping occurrences and `text.is_empty` whether it has none (when it is
false, `text.length` is positive).
`text.is_alpha`, `.is_digit`, `.is_space` and `.is_alnum` are true when the text is nonempty and every Unicode grapheme belongs to that class; combining marks follow their leading character.
`text.get(i)` gives grapheme `i`, as `text[i]` counts it, or `none` past either
end (negative included), as `xs.get(i)` does for an array.
`chr(c)` is the character with code point `c` as text, one to four UTF-8 bytes
(`chr(233)` is `"é"`, `chr(0x1F600)` is `"😀"`); a number that is no character (negative,
a surrogate from `0xD800` to `0xDFFF`, or past `0x10FFFF`) gives U+FFFD, `"\u{FFFD}"`.
`text.byte_slice(start stop)` gives the bytes `[start..stop)` as a string without
reading graphemes (`text.byte_slice(start)` runs to the end of the byte data); the offsets are UTF-8 byte offsets, as `text as array<uint8>`
indexes them. Both ends are an obligation: `0 <=? start <=? stop <=?` the byte
length, and each a char boundary (0, the byte length, or a byte that starts a
UTF-8 sequence). Guards on the byte view prove it
(`let b=text as array<uint8>; if i <? b.length and b[i] <? 0x80 {text.byte_slice(0 i)}`);
otherwise it is checked at run time under `$runtime_checks`.
`text.find(part)` and `text.rfind(part)` give the grapheme position of the first or
last occurrence, as indexing counts, or `Missing`; `text.find(part start)` searches from
grapheme `start`. A found text position is at most `text.length`, so after a found
`close`, `text[..close)` and `close + 1` need no check. It is not necessarily an
index for all text, even for a nonempty part: a match inside the last character counts that
character (`"e\u{301}".find("\u{301}")` is 1, the length), so `text[close + 1..]`
needs `close <? text.length` first. `bytes.find(sub)` on `array<uint8>` gives the first
index of the subsequence `sub`, or `Missing`, like `text.find(part)`. `xs.index_of(x)` gives the first position of `x` in an array, or
`Missing`. `Missing` is the prelude's exception for a search that found nothing:
it is neither `none` nor -1. Default it with `??` (`text.find("=") ?? -1`), test
it with `is? Missing`, forward it with `or_throw`, or `match` it.

```dewy
let at = "key=value".find("=")
if at isnt? Missing { printl(at) }       # 3
printl([3 1 4].index_of(9))            # Missing
```

`text.replace(part replacement)` substitutes every nonoverlapping occurrence of
a literal string. For example, `"one one".replace("one" "two")` gives `"two two"`.
An empty `part` leaves the text unchanged.

`regex(pattern)` prepares a reusable regular expression, or gives `RegexError`
(an error with a `message`) for a pattern it cannot read: it returns `Regex | RegexError`. A literal
pattern (or a constant holding one) is checked while compiling, so
`regex(r"\d+")` is simply a `Regex`, and a literal it cannot read is a compile
error saying what is wrong. `text.find(pattern)`
returns `Match|Missing`; `find_all` returns nonoverlapping matches, `contains` tests
for any match, and `matches` requires the whole string to match. A `Match` has
`text`, `groups`, `start` and `end`. **Match offsets and the optional `find`
starting offset are UTF-8 byte offsets**, while regex atoms consume code points.
They are not Dewy's ordinary grapheme indices; use the returned `text` directly.

```dewy
let date = regex(r"(\d{4})-(\d\d)-(\d\d)")
let found = "due 2026-10-19!".find(date)
if found isnt? Missing and found.groups.length >? 0 { printl(found.groups[0]) }  # 2026
let rewritten = "due 2026-10-19!".replace(date "$3/$2/$1")
let fields = "a, b;c".split(regex(r"[,;]\s*"))
```

Patterns support character classes, alternatives, captured, named `(?<name>...)`
and `(?:...)` uncaptured groups, greedy/lazy repetitions, line anchors `^`/`$`,
text anchors `\A`/`\z`, and word boundaries. A named group is captured and numbered
like any other; its name only labels it. The escapes are `\d \w \s` (and `\D \W \S`),
`\b \B \A \z`, `\n \t \r \0`, `\xNN` (two hexadecimal digits), and `\` before any
of `.[]{}()*+?^$|\` for that character; `\` before any other letter (`\u00e9`,
`\p{L}`, `\Z`, other engines' escapes) is an error, never the letter itself, and so
are `\b` and `\A` inside `[ ]`, lookahead, lookbehind and atomic groups. `(?i)` at
the start folds ASCII case, and `(?s)` lets `.` match a line break (`(?is)` gives
both). A pattern known only at run
time is handled like any fallible value. `regex_error(pattern)` independently says what is
wrong with one (or gives `none`):

```dewy
match regex(user_pattern) {
    r:Regex => printl(text.matches(r))
    e:RegexError => printl"bad pattern: {e.message}"
}
```

A pattern whose repeats
written out exceed 50,000 instructions (`(a{1000}){1000}`), or that nests groups
or repeats over 200 deep, is refused like one that cannot be read. An empty match advances
one code point before the next search; unmatched capture groups contain `""`. A successful
regex search retains its pattern's capture count, so a literal pattern's group
indices can be proven in bounds. A dynamic `Regex` needs a guard on its
`groups` count or on the returned match's `groups.length`. The evidence belongs
to the returned match; changing its group array invalidates the old length.
`replace` accepts `$0` for the match, `$1` onward for captures, `$$` for a dollar,
or a `(Match):>string` callback. `split` returns the text between matches.

Matching uses compact tables and skips impossible starting positions. Long
inputs can use bounded lazy DFAs, with the Pike VM retained for anchors, captures
and fallback. Prepare a pattern once when matching many strings. This bounds
the matching strategy without exponential backtracking; the precise performance
depends on the pattern, input and whether preparation is included.

Interpolation uses `{expression}` inside a string.
Single or double quotes support escapes and interpolation.
`+` never joins text: two strings combine by interpolation, `"{left}{right}"`,
and many pieces collect in an array and join with `pieces.join` or
`pieces.join(", ")`. The elements can be strings or members of a literal text
union such as `'.' | '#'`. `s = "{s}more"` on a local string appends in place, so
building text in a loop stays linear; `s += x` is an error. `text * n` (or
`n * text`) repeats it: `"-" * 20` is a rule of twenty dashes, and a count of
zero or less gives `""`. Any `int` count works, with nothing to prove (`"#" * (n * 30 // most)`). Unicode escapes use
four hexadecimal digits (`"\u00E9"`) or one to six inside braces
(`"\u{1F642}"`); both name Unicode scalar values. Surrogates and values above
`10FFFF` are errors. Braced escapes currently accept hex literals, not expressions.
The letter escapes are `\n`, `\r`, `\t`, `\a`, `\b`, `\v` and `\f`, plus `\0`;
any ASCII punctuation escapes to itself (`\{`, `\}`, `\'`, `\"`, `\\`, `\%`), and
an unknown escape of a letter or digit (`\N`) is an error.

Prefix a string with `r` to keep backslashes and braces literally. Three matching
quotes allow embedded single quotes and multiline text; whitespace is preserved,
including leading/trailing newlines. Raw triple-quoted strings combine both:

```dewy
let path = r"assets\textures\{name}.png"
let caption = """He said "go".
Next frame: {20 + 22}"""
let pattern = r'''\w+\{item\}'''
printl(caption)
```

Standard escapes include `\n`, `\r`, `\t`, `\0`, `\a`, `\b`, `\v`, `\f`,
backslash, quotes and braces. A backslash immediately followed by a newline
continues the string without that newline. Interpolations can contain nested
strings, blocks and comments. For raw byte literals (`b'a'` as `uint8`, `b"..."`
as `array<uint8>`) and UTF-8 decoding (`bytes as string | none`,
`bytes as string ?? ""`), see the byte literals and conversions section below.

`#` begins a line comment; `#{` and `}#` delimit a block comment, which nests and
may span lines. Comment markers inside strings are string contents. A
documentation string is an ordinary call of the prelude's `doc` with a string,
usually a `"""` block at the top of a module or a function body:
`doc"""Tokenizer framework."""`. Nothing is kept from it yet, so the call does
nothing.

A name has one spelling however it is written: subscript digits are `_` and the
digits (`x₁₂`, `x₁_2` and `x_12` are one name), superscript digits are `‾` and the
digits (`x¹²` is `x‾12`), and the micro sign `µ` is Greek `μ`. Letter
decorations (`xᵢ`) stay distinct from `x_i`.

Past ASCII, a name holds only these characters: Greek letters (with `ϵ`),
`ℂℕℤℚℝℙℍ𝔼𝕊𝕋𝔽𝔾ℵℒ`, `‾`, `°` and `µ` start or continue it; subscripts,
superscripts, `℠™©®` and the primes `′″‴⁗` decorate it, before or after its
letters (`x²`, `Δt₀′`), though a name needs at least one letter. Any other
character past ASCII outside a string or comment, such as `≤`, `×` or `é`, is an
error that says it is not a name character.

ASCII `!` decorates a name too, as a prime does: `n!`, `x!` and `!done` are names, and
`!` alone is none, so `! x` and `a != b` stay errors that point to `not x` and
`a not=? b`. `x!=y` written without spaces gives a new name `x!`; when `x` is bound and
`x!` is not, a warning suggests `x not=? y` to compare, or `x! = y` to keep the
assignment. An unknown `!done` says `not done` negates.

```dewy
#{ outer
   #{ nested }#
}#
let total = 1 #{ inline }# + 2
```

Printing, interpolation, `string(value)` and `value as string` show a value as
its literal syntax: `[1 2 3]`, `set["a" "b"]`, `["a" -> 1]`, a range as `[0..2]`
or `[1,3..9]`, and an object field by field, `[x=1 name="q"]`. A minted type
adds its name, `Fault[code=7]`, or is just `Unit` without fields. A type that
declares `__as__ = ():>string` shows that text instead (a minted child without
its own uses its nearest ancestor's, as `as string` does), and function fields are
left out. A string prints bare on its own and quoted, with its escapes, inside a
structure (`["a\tb"]`). A present optional or a union shows its member; an
absent optional prints `none`. A function handle shows its type's spelling,
`"{@f}"` as `(x:int64:>int64)`, and so does a type: `printl(Point)`,
`"{int64}"` and `int64 as string`.

`fmt` is the formatter: `fmt'.2f'` is a function that writes a number with two
decimals. Call it in an interpolation, or make it once and use it often:

```dewy
let x = 3.14159
printl'result is {fmt'.2f'(x)}'     # result is 3.14
let f2 = fmt'.2f'
printl(f2(x))                       # 3.14
printl(fmt'#06x'(255))              # 0x00ff
printl(fmt','(1234567))             # 1,234,567
printl(fmt'^5'("θ"))                # two spaces on each side
```

A pattern is `[[fill]align][+][#][0][width][,|_][.precision][type]`, as Python's
format specs. Alignment is `<`, `>` or `^`, with an optional ASCII fill character.
Floating types are `f`, `e`/`E`, `g`/`G` and `%`; integer bases are `d`, `x`/`X`, `b`
and `o`; `s` is text. `#` adds a radix prefix; grouping applies to decimal formats.
What a pattern says decides what its function takes: an integer base takes
integers; a floating type, a precision, a sign, zeros or grouping take numbers
(integers convert to `float64` for a floating type, and a `rational` does too);
`s` takes text; fill, alignment and width alone take numbers or text. A literal
pattern is checked while compiling: one that does not read, or a value it does
not take (`fmt'x'(1.5)`, `fmt'.2f'("hi")`), is a compile error. A pattern known
only when running, `fmt(p)`, gives a function whose result can fail: a pattern
that does not read or does not apply to the value is a `ParseError`.
Decimal/radix integer formats retain every bit. Fixed decimal rounding uses ties
to even. Text widths count grapheme clusters; text is never truncated (slice it
to truncate). Format other values with `string(value)` first.
`s.pad_start(n)`, `s.pad_end(n)` and `s.pad_center(n)` pad text with a computed
width, around it for `pad_center` (any odd space after: `"hi".pad_center(5)` is
` hi  `), each with an optional fill: `"hi".pad_center(6 "*")`. Padding widths
and fill cycles count grapheme clusters.

`bytes.read<uint64>(i)` loads the eight bytes at offset `i` of an `array<uint8>` as one
little-endian `uint64`, at any alignment and without `$unsafe`; `read<uint32>` and
`read<uint16>` load four and two. The offset is an obligation, `0 <=? i` and
`i + 8 <=? bytes.length` (4, 2): proven (`loop i + 8 <=? b.length {... b.read<uint64>(i) ...}`)
or checked at run time under `$runtime_checks`.

`b.get_le(at size)` and `b.get_be(at size)` read a whole number of `size` bytes (a literal 1,
2, 4 or 8) at offset `at` as a `uint64`, least or most significant byte first;
`get_le_signed` and `get_be_signed` give an `int64` with its sign. The offset is an
obligation like `read`'s: `0 <=? at` and `at + size <=? b.length`, proven or a compile error.
`b.put_le(at size v)` and `b.put_be(at size v)` write the low `size` bytes of `v` at `at`
(`0 <=? at <=? b.length`), growing `b` to hold them, and `b.append_le(v size)` and
`b.append_be(v size)` write them at the end.

Use `text as array<uint8>` for explicit UTF-8 bytes; binary literals such as `0x"ff00"`
also produce bytes. Byte literals spell them directly: `b'a'` is the `uint8` 97
(one byte, escapes allowed: `b'\n'`; a brace is plain, `b'{'`, and `b'\{'` also works) and works as a constant and a
`match` arm, and `b"abc"` is an `array<uint8>` of the text's UTF-8 bytes,
without interpolation (bytes are not text, so `b"{1}"` is the three bytes `{1}`). `bytes as string | none` decodes UTF-8, giving `none` for
invalid input; plain `bytes as string` is an error, since nothing proves the
bytes valid. `bytes as string ?? ""` decodes or falls back: no type has a
fallback, so a conversion to `T ?? fallback` is `(bytes as T?) ?? fallback`.
When grouping the conversion yourself, write the optional explicitly.
`(bytes as string)` alone asks for a proven conversion before the fallback.

```dewy
let input = b"café"
let direct = input as string ?? "invalid UTF-8"
let grouped = (input as string | none) ?? "invalid UTF-8"
printl(direct)
printl(grouped)
```

`$include_bytes(p"asset.png") as image` embeds an asset at compile time,
including for web builds.

`Type?` holds a value or `none`. `is?` narrows optional and union values:

```dewy
let lengths = ["café"->4]
let found = lengths.get("café")
let size = match found { n:int => n <none> => 0 }
printl"Length: {size}"
```

Assigning another type invalidates a narrowed local, and so does lending it with `@` to
a parameter of the type it was declared with. After
`if v is? none { v = value }` (or `v =? none`), v holds a value: the branch
fills it at its top level with a value that is not optional and keeps it filled,
and any `else` keeps the value v was tested to hold. A fill under a condition or
in a loop, an optional value, or `none` on the way leaves v optional. This holds
for a variable, a global or a field path. Sibling `if` and `match`
arms are checked independently: an assignment in one arm does not change the
type assumptions used to check another arm. A guard carries forward only
refinements still valid on its continuing path. Replacing a parent value
invalidates refinements of its fields, including across block boundaries.
An arm that returns does not invalidate refinements on paths that continue;
writes on `break` and `continue` paths remain in effect at their destinations.
A type found by a test lasts until something may change it, named or not: a call
that writes the global, or that a closure sharing the variable may be reached
from, a write through another name of the same place, a generator reading on, or
a `defer` body, which runs later. After that, the name has its declared type
again, and is tested again or read from a copy (`let found = best`). A loop that
starts with a type found and may leave another for its next pass tests it inside.
Assigning a known member to an optional or union field establishes that member's
type for subsequent accesses. A literal builds the one union member it fits: a
record literal the record whose fields it names (`return [name="ada"]` for
`Customer|NotFound`), a dictionary literal the dictionary, an array literal the
array. In `if flag xs else []`, a container literal in the `else` branch takes
the type of the first branch; in `if flag [42] else xs`, a then-branch literal made
of literals takes the `else` branch's. An array literal whose values the other
branch's union elements hold is an array of that union: with `a:int|array<int|string>`,
`if a is? int [a] else a` is an `array<int|string>`. `??` also works after an optional has been narrowed
to its value, and its fallback remains lazy.

`match` supports typed bindings, literals and `_` as a fallback. A literal (a string,
an integer, a byte `b'x'`, `true`, `false` or `none`), or literals joined with `|`
(`b' ' | b'\t' => ...` matches either byte), may stand bare on the
left of an arm, inside sequence patterns too: `"quit" => ...`, `0 => ...`,
`"+" | "-" => ...` and `("users" id) => ...` are `<"quit">`, `<0>`, `<'+'|'-'>` and
`(<"users"> id)`. Bracketed patterns join the same way, with each other or with bare literals: `<1> | <2>` and `<1> | 2` are `<1|2>`. Literals of different kinds may join too: `true | false`, `<true|false>` and `"a" | 7` (on a `string|int`) match any of their values. A type in brackets joins literals as well: `<string> | <7>` and `<string | 7>` match any string and the int 7, and an arm for the other ints may follow; bare, `string | 7` is an error, since `string` there would be a name. Any other bare name arm matches every value and binds it, with a
warning; one that hides a value in scope is an error, since beside literal arms
`limit => ...` reads as comparing with `limit`, which it does not. An optional
payload arm such as `n:int64` also narrows the original variable or field to
`int64` inside that arm; the binding `n` is an independent value. A union is
written `int64|string`; union matches must cover its members or have a fallback.
An arm after a catch-all, or one whose member earlier arms already cover, is
unreachable and an error. An `if`/`else if` chain of `is?` tests that names every
member is a value without a final `else`:
`if v is? int64 "int" else if v is? string "str"` for `v:int64|string`.
An arm or a test may name `none` with some of the members: `<int64|none>` and
`v is? int64 | none`, for `v:int64|string|none`, hold for an int64 and for `none`,
and leave `v` an `int64|none`; elsewhere it is a `string`.
A union compares with one of its members directly: `v =? 3` is true only when
`v` holds that `int64` and it equals 3, and false while it holds a `string`.
Literal arms also work directly on unions:

```dewy
classify = (value:int64|string):>string => match value {
    0 => "zero"
    "quit" => "exit"
    n:int64 => "number {n}"
    text:string => text
}
```

An arm such as `text:"quit" => text` binds the matched member's value; the original
variable or field is also narrowed inside that arm. Literals use the same member
type selection as assignment: with `int64|uint8`, `<42>` selects `int64`, while a
`uint8` value needs a `uint8` arm. A literal covers only its value, so other values
of that type still need an arm. `<true>` and `<false>` together cover `bool`.

On an integer, a refined type arm is a guard: `small:int64<small <? 100>`
binds `small` when the refinement holds, and `<-1|1>` matches either value.
Coverage is computed on value sets, so `a:int64<a <? 0>` and `b:int64<b >=? 0>`
cover `int64`, while over `-1|0|1` the same guards with `>? 0` report
`this match has no arm for 0`; an arm whose values earlier arms already match is
unreachable. A guard also works on a union's integer member: over
`bool|int64|string`, `small:int64<small <? 100>` matches an `int64` below 100,
and guards cover the member once their values do; an optional's member works the
same, over `int64?` or `(int64|string)?`. String literal arms work the same way: over `'n' | 's' | 'e'`,
`<'n'>` and `other:'s'|'e'` cover it, and over a mixed literal union the arms
cover a literal member once each of its values has an arm.

An object pattern matches the record (or the union or optional member) with the fields it
names and binds them: `[sign:1 limbs] => limbs.length` and
`[sign:-1 limbs] => -limbs.length` together cover `[sign:-1|1 limbs:array<int64>]`.
A sequence scrutinee is read once per value, `match (x y) (a:int64 <string>) => a`,
and a sequence pattern on an array tests its length and each element:
`(a <7> c) => ...`; on a tuple it takes each position with its own type, so
`(q r) => ...` and `<none> => ...` cover a `[Poly Poly] | none`. Object and
sequence patterns nest inside it. Over a sequence
scrutinee, arms that cover each member of one value while matching the others
whole cover the match. An object or sequence arm whose member or field values
earlier arms already match is unreachable. On an `int` (a variable or any
expression), a guard arm such as `small:int<small <? 100>` compares the value
itself. A guard arm's bounds are facts in its body.

A type arm can group a subset of the union's members. For a value of type
`int64|string|bool`, `part:int64|string => ...` binds an independent `int64|string`
value and narrows the original variable or field to the same subset. The remaining
`_` arm knows the value is `bool`. `<int64|string> => ...` performs the same test
without introducing a binding. Subset aliases and generic type parameters work
too. Arms run in source order, including when their subsets overlap.

Membership uses `in?`; negate it with `not in?`:

```dewy
let names = ["apple" "pear"]
let counts = ["apple"->3 "pear"->5]
printl("pear" in? names)
printl("apple" in? counts)
printl("fé" in? "café")
printl(42 in? [0..100))
```

Arrays compare elements, dictionaries check keys, and strings check substrings.
Integer range literals use bound comparisons without building an array; `[a..b]`
includes the end, `[a..b)` excludes it, and either endpoint can be omitted. The
needle and then the container evaluate once in source order. For a range, both
specified endpoints evaluate once after the needle, even if the lower-bound
comparison is false. Bounded signed-word stepped literals and stored `IntRange`
values check the stride as well as the bounds, without constructing an array.
Custom containers can provide a `contains(container needle):>bool` overload;
a callable field named `contains` is not used by membership.

Random numbers: `random` gives a float in `[0, 1)`, `random_int(lo hi)` a
whole number in `[lo..hi)`, `random_bytes(n)` an `array<uint8>` from the same
generator (it never fails), and `rng(seed)` a generator of its own whose
`next_int(lo hi)`, `next_float` and friends repeat for the same seed. Both
integer forms give a result in `[lo..hi)`, so `xs[random_int(0 xs.length)]`
needs no guard. The
shared generator is seeded once per process from the operating system's random
source; `seed_random(n)` (or an `Rng`) makes a run repeatable. An empty range has
no number to give, so `hi >? lo` is an obligation of `random_int` and
`next_int`: a refuted one (`random_int(10 3)`) is a compile error, and an
unproven one follows the obligation settings. These generators are predictable
from their state and are not for secrets: keys, tokens and nonces come from
`secure_random_bytes(n)`, which reads the operating system's secure random
source (getrandom, getentropy, RtlGenRandom, or `crypto.getRandomValues` on the
web); it gives `array<uint8> | NoEntropy`, the latter from a system that gives
none. (Both spellings are provisional.)

## Directives

A setting is a metatag on a line of its own: `$name` or `$name = true` turns it
on and `$name = false` turns it off. Put a function's settings at the top of
its body. A setting at the top of a file, before declarations (and optionally
after the initial imports), applies to the whole file. A block's settings go
inside it, before its statements. Blank lines do not change a setting's scope.
A scope sets each setting at most once.

Tags that mark one construct still go immediately before it: `$extern` and
`$intrinsic` prefix their declaration, `$test` prefixes its function, and a
loop label prefixes its loop. `$unsafe expression` remains an explicit unsafe
boundary. These construct tags are distinct from scope-wide settings.

```dewy
$runtime_checks
half = (x:float64):>float64 => {
    $no_nan
    x*0.5
}
main = () => {
    $runtime_checks = false
    printl(half(2.0))
}
```

Runtime settings govern the scope's calls, everything those calls reach, and
the tasks they start. Leaving the scope restores the caller's settings; a task
keeps the settings it inherited even if its parent scope has returned. This
allows `main` to choose an environment at run time:

```dewy
local = ():>void => {
    $time.zone = 'America/New_York'
    run()
}
universal = ():>void => {
    $time.zone = 'UTC'
    run()
}
main = (argv:array<string>):>void => {
    if (argv.get(1) ?? 'local') =? 'utc' {universal()} else {local()}
}
```

Policy settings use the innermost value. An entry-file function can replace
its file's default core cap; library functions and nested caps only tighten
the limit already in force. Direct calls inherit code settings unless the
callee sets its own. Concrete functions in another module keep their numerics,
with a warning when the caller requests different ones. Imported generics
inherit the caller's code vector, with one IEEE warning per function; a setting
such as `$fast_math = false` in the generic's body pins its own choice.
Function parameters retain their declared code policy and warn when a numeric
setting cannot apply to them.

A function value captures its zone, gap, fold, rule pack and zone source where
its `@` or lambda is created, including an absence of those settings. Calling
it from another policy scope preserves that captured context. Core caps follow
the caller instead. C ABI function pointers use their executing thread's active
policy. Named function handles with runtime policies currently support simple
literal defaults. Computed defaults on function values, including calls through helpers, give an
explicit unsupported error. Use a parameterless lambda such as `()=>today` to
evaluate those defaults inside the captured scope. Tasks retain their inherited frames after the launching
scope returns; zone operations use thread-local caches. `$runtime_checks`
takes a literal Boolean, never a runtime flag. `$fast_math = flag` permits runtime selection; identical bodies
are merged. `$memory_left` is reserved for the bytes still allocatable under
the tightest active memory cap; it currently reports an explicit unsupported
error while reserved-block accounting is implemented. The command line sets only the build mode and target (under
"Modules and games").

An obligation is a fact an operation needs: an index or slice in bounds (a
string's counted in graphemes, as `text.length` counts), a nonzero divisor, a value that fits a narrower integer, an argument meeting a refined
parameter. A proven obligation has no runtime check. These settings decide what
an unproven one does:

- By default, and under `$runtime_checks = false`: it is a compile error with the
  reason and a fix (no hidden traps). Handle the case as a value
  (`xs.get(i)` gives `T | none`), add a guard, or check it explicitly with
  `$runtime_assert`.
- `$runtime_checks`: it compiles to a runtime check, with no warning. A failing
  check names the requirement and the values it saw, as
  ``refinement failed: `d not=? 0` (observed: d was 0)`` or
  `index 5 out of bounds (length 3)`, and exits with status 101. Proven checks
  still vanish.
- `$prototype`: as `$runtime_checks`, with a `prototype: …` warning at each
  site while compiling, for development. `$prototype_warnings = false` silences
  the warnings. Obligations of `$proof` functions and `$assert` are never
  deferred.

By default the compiler also warns on valid Dewy syntax that commonly reflects a
habit from another language with a different meaning here (such as leading-zero
decimal literals like `0755`, bitwise XOR habits with `^`/`^=`, `--x`/`++x`,
`-x % n`, `[v; n]`, bare `"a" .. "b"`, unparenthesized `&`/`|` inside a
comparison chain, misleading indentation or dangling `else`, `return` followed
by an indented expression on the next line, unread mutation of a by-value
container parameter, unparenthesized `a + b as T` / `1 << n + 1` / `x ?? b + 1`,
unspaced `x!=y` assigning `x!`, or a pure final `expr;` discarded in an
unannotated function). Every warning offers both a likely intended fix and an
explicit rewrite that keeps the current meaning, and stays a warning even under
`$bulletproof`. `$no_habit_warnings` silences these warnings for a file,
function or block (`$no_habit_warnings = false` re-enables them inside a nested
scope).

### The version a module means

`$dewy.version = '0.1.0'`, at the top level of a module, says which Dewy its bare
names mean. It is three numbers in quotes, it is per module, and importers and
imports do not inherit it. A later Dewy that changes a default warns first and
changes it only for modules that declare the new version, and every later Dewy
compiles every earlier version. Reading `$dewy.version` gives the name. The promise
starts with the first tagged release: from then on a module with no declaration
warns with the line to add, and a version newer than the toolchain is an error. A
development toolchain does neither.

A metatag read in a parameter's default is read where the function is called, so
a library can take the caller's setting: `f = (zone:string|none=$time.zone) => ...`
gives the program's zone, or `none`. Valued settings hold a name in quotes.
A scope setting, such as `$time.gap` or `$time.fold`, is written inside that scope and is inherited by its calls.

### Making code prove

An unproven obligation's error names the missing relation (`i <? xs.length`,
`start <=? i`) and shows the bounds it knows. These forms state the facts:

- Loop over the values (`loop x in xs`, `loop i in 0.. and x in xs`) or over the
  positions the array has (`loop i in [0..xs.length)`, `loop i in [1..xs.length-1)` for
  neighbours `i-1` and `i+1`). A cursor loop keeps its bound in the condition
  (`loop i <? xs.length and xs[i] =? " " { i += 1 }`), and a loop that moves an index
  elsewhere (a heap's parent or child) carries `i <? xs.length` in its condition too.
  A loop over two arrays at once, `loop i <? a.length or j <? b.length`, proves `a[i]`
  under a guard refuting the other side, `if j >=? b.length`.
- Guard the whole relation, lower bound included: `if 0 <=? i <? xs.length`. A
  value of unknown sign, such as a search result after `?? 0`, needs both ends; a
  position that cannot be negative can say so in its type
  (`pos:int64<(>=? 0)> = 0` in a record, `i:int64<0 <=? i and i <? xs.length>` as a parameter,
  which moves the proof to each caller).
- A loop that only adds to an array (`push`, `extend`) keeps a position below its length, at every
  head and after it: `if i <? xs.length` before `loop ... xs.push(x)` still proves `xs[i]`, also for an
  `@` parameter or a field path. Any other change in the loop, or a call that may write it, needs a new guard.
- Equal lengths share subsequent bounds: after `a.length =? b.length`, a
  nonempty guard on `a` also proves `b[0]`. The same applies to parameters
  sharing a shape binder (`a:array<int length=[n]> b:array<int length=[n]>`)
  after `n >? 0`. Replacing or resizing an array needs a fresh relation.
- A share of a length is a position in it: after a nonempty guard, `xs[xs.length*3 // 4]` and, for
  `0 <=? p <? 100`, `xs[xs.length*p // 100]`. With `p <=? 100`, `(xs.length-1)*p // 100` is one too.
- A guard that decides a remainder moves its dividend to the next multiple: after
  `if xs.length =? 0 return none` and `if xs.length % 2 =? 1 return ...`, the length is
  at least 2, so `mid = xs.length // 2` proves `xs[mid - 1]`, whichever came first.
- For bounded exact integer arithmetic, a sum retains its order relative to
  either captured operand: after
  `stop = start + width`, a nonnegative `width` proves `start <=? stop`,
  and a positive one proves `start <? stop`.
  The slice still needs `0 <=? start` and `stop <=? xs.length`.
- A small Boolean helper can carry the same guard back to its caller:
  `valid = (i:int xs:array<int>):>bool => 0 <=? i <? xs.length`, then
  `if valid(i xs) xs[i] else 0`. This also works when its result is saved and
  tested later. The compiler summarizes simple parameter comparisons, array
  lengths, scalar array reads, and `and`/`or`/`not`. For example, a helper
  testing `b.length >=? 3 and b[2] =? b':'` establishes the length when true.
  Calls, writes, captures, and explicit narrowing conversions
  inside the helper are not summarized. Facts describe the arguments as
  evaluated, so changing an index or replacing an array still needs a new guard.
- Take the missing case as a value: `xs.get(i) ?? fallback`, `d.get(k) ?? fallback`,
  `text.get(i) ?? ""`, and a function that cannot give a result returns an optional
  (`if xs.length =? 0 return none` before `xs[0]` and `xs.pop()`). A helper giving
  an optional position (`:>int?`) carries its bounds to the present arm: after
  `if c isnt? none` or in a typed `match` arm, `xs[c]` needs no guard when
  every value it returns lies below the length of its argument `xs`.
- Slice the way Python does with `xs[$clamp a..b)`: `rows[$clamp 1..]` skips a header
  line and `ranked[$clamp 0..5)` takes at most five.
- Key a table by a literal union with a `totaldict<K V>` (`const RANK:totaldict<Severity int>
  = [...]` listing every member): its reads need no guard. Turn text into a member
  by comparing it with each, in a function that returns an optional
  (`loop d in members(Direction) { if word =? d return d }`, then `none`), or with a
  `match`; `word as Direction` of text whose values are not known is a check.
- Count into a dictionary with `if k not in? d d[k] = 0` followed by
  `d[k] += 1`, and group with `if k not in? d d[k] = []` followed by
  `d[k].push(x)`; nest the same steps for a dictionary of dictionaries
  (`if m not in? d[p] d[p][m] = 0` then `d[p][m] += 1`). Both branches establish that the key is present. The key is a
  local, a literal or a field of an unchanged binding (`d[sale.region]`); bind
  other expressions first (`let k = name(sale)`). To rank a
  dictionary, collect its entries (`[loop [k v] in d [key=k total=v]]`) and sort
  those; an array of `d.keys` does not carry their membership.
- Guard a pool handle (`if not pool.has(h) return`) or take the entry as a value
  (`pool.get(h)`). A pool's entry is a value: to call a changing method on part of
  it, copy it out, change the copy and store it back (`let e = pool[h]`,
  `e.items.push(x)`, `pool[h] = e`).
- Unpacking needs the length: give pairs a tuple type
  (`let moves:array<[int64 int64]> = [[1 0] [0 1]]`) rather than arrays of
  arrays. Build a grid with a comprehension
  (`[loop y in [0..h) [loop x in [0..w) f(x y)]]`) instead of storing into a
  filled one, and read a ragged row with `row.get(x) ?? fallback`.
- A counter a condition loop returns as `int64` is declared `int64`
  (`let n:int64 = 0`): the counter-progress assumption covers 64-bit counters, not
  an `int` counter converted at the end.
- Arithmetic that may exceed a fixed width either computes in `int`
  (`:>int => a - b`), masks to the width (`(crc << 1) and 0xFF`), or says it wraps
  (`let h:uint32<overflow='wrap'> = 2166136261`, as a hash does).

Script bindings keep facts across loops and calls when no function can reach their
storage. A binding referenced by a function, passed by mutable place, or exposed
through a raw address still needs its facts re-established after a possible change.
An `@` parameter's facts survive a call that cannot write it: printing, `int(text)`, a
helper with a dictionary of its own. One that writes a global or calls a function value
may change it, and the error names that call. A helper that only writes elements of an
`@` record's array field keeps that field's length.

`dewy check --obligations file.dewy` lists every unproven obligation that
compiles to a runtime check, one per line, with the setting responsible
(`$runtime_checks` or `$prototype`; outside them none compiles to a check), and each library call that may
panic (``may panic: indexing with `[]` ``). Without runtime checks, calling code
that may panic is an error too (the `panics` effect, "Functions and values"). The editor shows sites in
`$runtime_checks` scopes as information hints.

`$explicit_copies` (described with `.copy` above) is a setting like these, for
a module, a function or a block. So are the float settings `$fast_math`,
`$no_nan` and `$no_inf`, and the library bundle `$finite_floats` (both of the
latter), described with the numeric types, `$no_deadlocks`, described with
channels, and `$explicit_cancellation`, described with waiting tasks. `$unsafe`, the unsafe boundary, is
different: it covers only the next expression or declaration (see "Foreign
functions"), and no bundle may hold it.

A bundle is one metatag for several settings, defined at module level:

```dewy
$careful = {
    $explicit_copies
    $runtime_checks = false
}
```

Writing `$careful` at the top of a scope holds every setting in the bundle throughout that scope.
Inside it, a setting that contradicts the bundle is an error; `$careful = false`
opts a nested scope out of the whole bundle first. `$default_row = <effect row>`
in a bundle gives each function declared in its scope without an effect row
of its own that row (see "Functions and values"). A bundle may include other
bundles, defined before or after it, by naming them (`$finite_floats`); their
settings join its own. Members that disagree on a setting, two default rows, a
bundle that includes itself (directly or through others) and an unknown member
are errors. A bundle may also hold `$explicit_allocation_failure`; it is a module
policy, so such a bundle goes at the top of a module, and opting a nested scope
out leaves the policy in place.

The library defines `$no_hidden_costs`, the strict lane (lib/directives.dewy):
`$explicit_copies`, `$runtime_checks = false`, `$prototype = false` and
`$default_row = no allocates & no panics`. Code in it has no hidden allocation
(a detach allocates), no implicit costly copy, no runtime check and no call of
code that may panic (the `panics` effect, "Functions and values"), and it
cannot use `$runtime_checks` or `$prototype`. A function that needs more opts out with
`$no_hidden_costs = false` at the top of its body, or declares a row of its own. The effect
inventory is still partial (see "Functions and values"): an operation it does
not classify is rejected there. `$realtime` is reserved for a stronger future bundle.

`$bulletproof`, at the top of a module, is the strictest of everything:
`$no_hidden_costs`, `$explicit_allocation_failure`, `$explicit_cancellation`
(described with waiting tasks), `$finite_floats`,
`$no_deadlocks`, and each assumption the compiler can be told not to make
(`$no_assumed_bounds`, `$assume_local_asserts = false`, `$confine_external_paths`; the list is
docs/design/assumptions.md), `$no_implicitly_ignored_errors`, which makes a bare call that
may fail an error instead of a warning, and `$no_file_relative_argv_paths`, which does the same
for a path built from the command line with no reference point.

## Modules and games

```dewy
import physics
import p"model.dewy" as model
import p"shapes.dewy"
from p"helpers.dewy" import advance, fresh
```

`import p"shapes.dewy"` with no selection and no name binds each of the module's
top-level declarations here, as if every one were selected (names starting with
`_` stay in it, and its own imports are not passed on). `as model` keeps a module
behind a namespace instead (`model.step()`), and a bare library name such as
`physics` is its namespace. Two imports binding different declarations under one
name are an error naming both modules; import one under a name or select what you
need. A module's own declaration may shadow an imported `$shadowable` one, an
import may shadow the prelude's, and a non-`$shadowable` import outranks a
`$shadowable` one. A splat import that shadows a prelude name warns, naming both: it
replaces the prelude's whole family, for every type. Selecting the name or importing the
module `as` a name is quiet. A type's members come with the type rather than as bare names
(`m.get(k)` finds them), so a library that declares `get` inside its type shadows nothing.

A selection lists names with commas or in parentheses, each optionally renamed
(`import (advance fresh as new)`, `import advance as step, fresh` after `from
p"helpers.dewy"`). The other order works too: `import (advance fresh) from
p"helpers.dewy"`.

Bare names search beside the importing file, then the bundled library folders;
a path literal `p"..."` names a file explicitly. Within each folder, a Dewy importer prefers
`.dewy` and falls back to `.jo`; a Sloppy importer prefers `.jo`. The importing file
itself is skipped, so `physics.dewy` can import the bundled `physics` library.
Watch mode notices creation/removal of a preferred local module and reloads it.
Use `import p"@lib/physics.dewy" as physics` to select a bundled library explicitly,
even when a neighboring file has the same name. `@lib/` resolves inside the
active toolchain's library directory and also works with selected imports.

Modules may import each other in cycles, Dewy and Sloppy (`.jo`) modules alike:
a program runs as if its modules were one file. Each module sees the others'
functions, types and values whichever imports first. Each module's top-level code
runs in its own order; within a cycle, a line that reads or writes another
module's value (directly, or through a function it calls) runs after that value
is initialized, so its initializer cannot overwrite the write, and
otherwise imported modules go first, each running as far as it can.
The only errors are the ones one file would have: values that need each other's
first values, or a module's own order putting a line before a value it needs.
Both name the chain of values and lines. A top-level call must also wait until
values read or written by its functions have been initialized, including through
recursive call chains. In one file, calling such a function before the value's declaration
is an error naming the statement, functions, value and declaration; statements
are never reordered to make the call work. Defining a function, or passing and
storing it for a later call, does not read the values in its body. A top-level line that
calls through a function value (`h.run()`, `xs.sorted(key=@f)`) may run any function value
made by then that takes and gives the same types, so it too waits for what those read.

This check follows statically known calls. Reads and writes on all branches of
a called function count, even if the branch will not run; move the call after the value's
declaration in that case. Calls through opaque function values (for example,
callbacks returned by another function or read from mutable storage) are not
assigned guessed targets, so their indirect accesses are not checked here.

`--target` and `$target` use the design's target names. A name has only the
fields it needs: the processor, then the system.

| Names | Target |
|---|---|
| `x86_64`, `aarch64`, `riscv64`, `c` | this machine's system on that processor |
| `x86_64-linux`, `aarch64-linux`, `riscv64-linux`, `c-linux` | Linux |
| `x86_64-mac`, `aarch64-mac` | macOS |
| `x86_64-windows`, `aarch64-windows`, `riscv64-windows`, `c-windows` | Windows |
| `x86_64-freestanding`, `aarch64-freestanding`, `riscv64-freestanding`, `c-freestanding` | bare metal |
| `c-posix`, `c89`, `wasm32` | portable C, and WebAssembly in the browser |

This compiler builds `x86_64-linux`, `aarch64-linux`, `aarch64-mac`,
`x86_64-windows` and `wasm32`; the default is this machine. `--target` with
another of the names is an error saying it is not supported yet.

`$target` is the full name of the target being compiled for (`x86_64-linux`,
`wasm32`, …), never a processor alone. `$target.arch` is its processor (`x86_64`,
`aarch64`, `riscv64`, `c` or `wasm32`) and `$target.os` its system (`linux`,
`mac`, `windows`, `freestanding`, `posix`, or `none` for `wasm32` and `c89`). A
condition made only of these compared with string literals (`=?`, `not =?`,
`in?` and `not in?` a literal list, joined by `not`, `and` and `or`) is decided
while compiling. Its `if` compiles only the live arm and splices that arm's body
into the enclosing scope, so imports and declarations there bind as if written
outside. The other arms are never checked, so they may name modules or functions
that exist only for another target. A misspelled name is an error. Elsewhere
these are ordinary strings.

```dewy
$supported_targets = ["x86_64-linux" "aarch64-mac" "wasm32"]
if $target =? "wasm32" {
    import p"web_audio.dewy" as audio
} else if $target.os =? "mac" {
    import p"mac_audio.dewy" as audio
} else {
    import p"native_audio.dewy" as audio
}
```

`$supported_targets` lists the full target names a module accepts, once at file
scope; compiling it for any other target is an error.

`$build` is the compile-time record of how the program is built. Its member
`$build.mode` is `'debug'` (the default: what `dewy file.dewy` builds) or
`'release'`. Conditions on it fold like `$target` tests (`if $build.mode =?
'debug' {...}` compiles only the live arm).

The program's main file sets the target and build mode, each at the top level on
a line of its own. As with every metatag, a statement sets the value and an
expression reads it:

```dewy
$target = 'aarch64-linux'
$build.mode = 'release'

main = () => {
    if $target.os =? 'linux' and $build.mode =? 'release' { printl('fast') }
}
```

The value is a name in quotes. Each is set at most once, and only by the main
file: a module states the targets it accepts with `$supported_targets`. Without
a setting, the program is built in debug mode for this machine. `$target.arch` and
`$target.os` are read from the target and are not set on their own. A boolean
member of `$build` would be set by its bare name and turned off with `= false`.

The command line overrides the file: `--release` or `--debug` sets the mode and
`--target` the target. When the override differs from the value the file sets,
the build goes ahead with the command line's value and a warning naming both
(`--debug overrides $build.mode = 'release'`). An output name ending in `.html`,
`.zip` or `.exe` picks the target only when neither sets one. Only the mode and
the target come from the command line. Every other setting (`$runtime_checks`,
`$no_hidden_costs`, …) is written in the source; given on the command line, it
is an error. Project flags are ordinary constants in a build module the
entry module overrides; there are no command-line `-D` flags.

Start a game with the built-in template, then edit it while it runs:

```sh
/tmp/dewy-core/bin/dewy-core new /tmp/my-dewy-game
/tmp/dewy-core/bin/dewy-core watch /tmp/my-dewy-game/main.dewy
/tmp/dewy-core/bin/dewy-core build /tmp/my-dewy-game/main.dewy --target wasm32 -o /tmp/game
```

The web build produces `/tmp/game.html`. Games use `main()` for setup,
`update(dt:float64)` each frame, and `draw()` for rendering.
`window(title width height)` opens the window, giving `Window | WindowError`:
the `Window` handle, or, with no display or driver to open one on, a
`WindowError` whose `.message` says which, so `main` writes
`window("Pong" 1280 720) or_throw;`. A game that opens none has one opened for
it before the first frame, and if that fails the program reports it and ends
with exit 1. A drawing call
must run inside `draw` or a helper reached only from `draw`; an unproven
drawing context needs `$runtime_checks`. Drawing in that context needs no
opt-in for GPU capacity: exhaustion reports and exits as an environmental
failure. Other obligations, such as indexes and handle validity, still need
proof or their own opt-in. The
[paddle game, physics playground, forest and Dunes](../examples/README.md) show
input, 2D/3D drawing, simulation, module boundaries and live reload. Graphics, fonts,
audio, physics and other platform libraries come with the toolchain.

Landscape games show a turn-sideways hint on portrait browser displays whose
primary pointer is touch. The game continues underneath; rotating to landscape
removes the hint. Call `sideways_hint(false)` for a layout that supports either
orientation, using `visible_rect` to position content in the available space.
Native windows and browser displays with a fine primary pointer show no hint.

`camera3d(position target up=direction)` rolls a 3D camera by changing its up
vector. Rendering, `world_to_screen`, `screen_ray`, particles and positional audio
use that orientation together; omitting `up` restores the usual world-up view.
The up vector should be nonzero and not parallel to the viewing direction.
The [camera-roll example](../examples/camera_roll.dewy) combines this
with cursor picking and a settings menu. Menu rows expand for long labels and
choice values, sharing the widest row's width on the next frame.

`ui_slider(label value step=0.1 low=0.0 high=1.0)` supports ranges, keyboard
steps, and mouse/touch dragging. Once pressed, a slider keeps its drag until
release even outside its bounds; crossing another control does not transfer it.
`hud_slider(rect value low high step=0.0 label="")` places the same kind of
control directly in a HUD. A zero step gives continuous dragging, and descending
ranges work too. `ui_style = ui_light_style` supplies a light-background theme.
The [pendulum example](../examples/controls.dewy) combines these
controls with Greek letters, superscripts and mathematical symbols from the
bundled font, including `θ`, `π`, `√`, `≈`, `≤`, `∞`, `x₀` and `m/s²`.

`Chart` holds line, scatter, bar and histogram series. `draw_chart(chart rect)`
draws a live panel; `chart_image(chart width height)` makes an image without a
window, ready for `save_png(image path)`. Lines, points and bars accept arrays of
`int64`, `float32` or `float64`; both coordinate arrays use the same numeric type.
A line can omit its x array to use sample indices. For example:

```dewy
$runtime_checks          # chart_image panics if the renderer fails

let chart = Chart[title="Measurements" equal_axes=true

    legend_at=LegendAt.bottom_left]
chart.line([0 1 2] [0 2 0] "trial" dash=6.0)
chart.annotate(1.0 2.0 "peak")
let picture = chart_image(chart 800 500)
save_png(picture "measurements.png")
```

`dash` measures pixels per dash and gap; zero draws a solid line, and positive
values below one use one pixel. The pattern continues through segment boundaries.
Annotations do not affect automatic bounds or appear in the legend. Series with
explicit colors and annotations leave the automatic color palette unchanged.
`LegendAt` selects any of the four plot corners. `equal_axes` expands automatic
upper bounds to give x and y units the same screen length; explicit upper bounds
can prevent that adjustment, and categorical bar charts ignore it. See the
[charts example](../examples/charts.dewy).

`polyline(points thickness color closed=true)` joins the segments into one band,
including the closing edge. Consecutive repeated points are ignored and sharp
joins are capped to prevent long spikes. Open paths leave their ends flat.
`rect_rounded_outline` uses the same joins. See the
[outlines example](../examples/outlines.dewy) for these shapes and a
dense plot that spans several drawing batches.

Dunes also defines vertex and fragment shaders as ordinary Dewy functions, with
typed input/output records and texture uniforms. The compiler generates GPU
shader code and the software renderer can execute the same shader functions.
The CPU fallback uses a smaller shadow map and four samples for built-in 3D
lighting; GPU lighting keeps nine samples. Custom shadow shaders should derive
texel spacing from the actual shadow texture size rather than a fixed resolution.
See [its model module](../examples/dunes_model.dewy) for terrain,
animated meshes and custom sand/shadow and beacon shaders.
Native `watch` refreshes shaders after edits, including imported shader functions,
while preserving unrelated game state.

[`netpong.dewy`](../examples/netpong.dewy) adds native/browser
multiplayer using `import net`. `net.listen(port)` hosts natively,
`net.connect(address port)` joins, `net.receive()` supplies joined/message/left
events, and `net.send(peer value)` sends strings or byte arrays. Browser builds
can connect to a native host or use direct invite codes through `import invite`.
See the [multiplayer run instructions](../examples/README.md#multiplayer).
For short room codes and links, configure `invite.server(url)` and run the
bundled rendezvous server. The same invite screens exchange offers automatically;
`invite.arrivals()` supports additional lobby members. See
[short-code rooms](../examples/README.md#short-code-rooms) for setup
and native/browser endpoint details. `net.listen(port largest=4096)` can bound
incoming message size for a small signaling service; ordinary games retain the
16 MiB default. Fragmented WebSocket messages retain their bytes across polls.
A message event's `text` is always UTF-8: a text message that is not ends the
connection (close code 1007, a `left` event whose `net.why(peer)` says so), and a
binary message whose bytes are not UTF-8 has `""` for `text` (its bytes in `data`).

For TCP streams of your own protocol, see [Networking](#networking).

`import netplay` adds rollback sessions: each peer runs the game from ordinary
value snapshots, predicts remote input, then rewinds and replays when late input
differs. The tick callback must be deterministic for its state and inputs; keep
random seeds in the state and leave clocks and rendering outside that callback.
The compiler warns about known clock, unseeded random and live-input calls,
and writes to globals, in a directly supplied named or inline tick callback
and the user functions it calls. These warnings appear during `check` and native
or web builds. An `Rng` carried in the game state supplies reproducible random
numbers; a date or instant literal is a plain value and does not trigger the clock
warning. This is an advisory scan, not a determinism guarantee: indirect function
values, external calls and captured state can still need care.

The [rollback lab](../examples/rollback_lab.dewy) runs two peers on a
simulated link with adjustable latency, jitter and loss. Its
[model](../examples/rollback_model.dewy) shows session construction,
`play`, outgoing packets and delivery using Dewy records and COW arrays.

This remains a developing subset of Dewy; general structural conversions have
not been recreated yet.

An executable’s `main` returns `void` or the errors that reach it (see
[Errors as values](#errors-as-values)); other result types are diagnosed.
