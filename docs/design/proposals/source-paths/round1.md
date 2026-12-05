# Where a relative path starts, and literal parameters: round 1

## Summary

**Q1. Recommendation: a relative path starts where its text was written.** A path written in
a source file starts beside that file. A path read from text at run time starts where the user
is. Your 2026 rule ("definitely `__file__`") then covers every path a program writes, and text
the user types was never written in a file, so it has no file to start from.

```dewy
let lines = p"input".read_text or_throw        # beside this file, whatever folder you run it from
let data  = Path(argv[1]).read_text or_throw   # the user's path, from the folder they ran it in
p"{cwd}/report.html".write_text(page) or_throw;   # the working directory, said explicitly
```

- `p"…"` becomes a path literal: the compiler makes it, knowing which file it's in, the way
  `b"…"` and `r"…"` are literals. It matches `import p"…"` and `$include_bytes(p"…")`, which
  already resolve beside the file. The compiler folds it to absolute text, so it means the same
  file wherever it's passed, printed or opened. A literal that begins with a path piece
  (`p"{dir}/x"`) continues from that path.
- `Path(text)` reads a path from run-time text as the operating system reads it, which is what
  `p(text)` does today. argparse and JSON already read paths this way. `p(text)` goes away.
- A built program keeps the folder it was built from. On the web the page's root stands in for
  both folders.

**Q2. Recommendation: allow literal parameters, and make a family choose its member by value at
run time.** `(".") => 0` means `(_:".") => 0`, the same shorthand as the decided arm `"." => 0`.
The dispatch half is what makes it safe. Today a family with a literal member gives silently
wrong answers for run-time values (verified):

```dewy
reason = ((_:200) => "OK") & ((code:int) => "Status {code}")
let c:int = 200
printl(reason(c))      # today: "Status 200". Proposed: "OK", as reason(200) gives
```

That breaks the decided substitution-invariance rule. Choosing the member by value fixes it
whether or not the shorthand is taken. It extends what a union argument already does
(`int64 | string` picks its member per value).

**New spellings:**
- `cwd`: the working directory, as a path. It's your own spelling; cold read 3/3.
- `p"…"` changes meaning (it becomes a source-relative literal), and `Path(text)` replaces
  `p(text)`.
- A literal in a parameter list: `(".") =>`, `((0) => 0) & ((n:int) => …)`.

**Strongest counterarguments:**
- Q1: `p"input"` and `Path("input")` hold the same text but name different files, and `p`
  stops being an ordinary function, so `p"x"` is no longer a call. The alternative keeps `p` a
  function that starts at the caller's file for all text. Cold readers applied it correctly but
  called `p(argv[1])` resolving beside the source "very surprising". About 25 call sites in the repo use
  `p(argv[…])` and would silently read or write in the source folder.
- Q2: it gives two ways to dispatch on values, and they order their cases differently: a
  `match` takes the first arm that fits, a family the most specific member.

---

## Q1. Relative paths: the source file or the running process

### What exists

- `discussion_points.md`, "Relative Path default starting location: cwd vs **file**
  [definitely __file__. require user to specify CWD/ if they want it]", with
  `p'{cwd}/some_text_file.txt'.write_text('hello world')`. Also `here = __file__.parent // __file__
  would be a path object by default`.
- LANGUAGE.md already treats the two forms as different things: "`p"dir/file.txt"` is a path
  literal and `p(text)` builds a path at run time."
- Imports are resolved beside the importing file ("Bare names search beside the importing file …
  a path literal `p"..."` names a file explicitly"). `$include_bytes`/`embed` resolve beside the
  file too (`ir_embed` uses `files[pos_file(pos)].dir`). Only run-time file operations use the
  working directory. Today a program's own paths mean two different things.
- contained_paths.md (decided): "a path taken whole (`p(args()[1])`, `p(env("HOME") ?? "/")`)
  never warns: it has no base to escape". That already treats user text as whole and
  as-typed.
- multi_expressions.md (decided): "If a literal works somewhere, anything producing the same values
  works there unchanged." So the rule can't depend on whether `p`'s argument is a literal.
  It has to be a literal form of its own.
- The repo idiom for user paths is `p(argv[1])` / `p(args.get(1) ?? "inputs/p01.txt")`, in about 25
  ladder and dogfood programs.
- `lib/std/save.jo` puts save data in a per-user data folder, so games don't save beside the
  program.

### The rule

1. **`p"…"` is a path literal** (also `p'…'`). If its text is relative, it starts at the folder of
   the file it's written in. The compiler folds the folder in, so the value holds absolute text.
2. **Interpolation.** A literal that begins with a `Path` piece continues from that path
   (`p"{config.parent}/{entry}"`, `p"{cwd}/out.csv"`), and no folder is added. A literal that
   begins with written text or a string piece is the file's. If a leading string turns out to be
   absolute at run time, it stays absolute.
3. **`Path(text)`** reads a path from run-time text and keeps it as typed. The operating system
   reads it from the working directory, as today. argparse (`Positional<Path>`) and `from_json`
   already use it.
4. **`cwd`** is the working directory as a `Path`, absolute, read each time it's used. If the
   system can't say, it's `"."`, which the system reads the same way. On the web it's `/`.
5. **Imports and `$include_bytes`** don't change. They are path literals, so they follow rule 1.

```dewy
# 2026/03/solution.dewy, run as `dewy 2026/03/solution.dewy` from ~/dev/aoc
lines = p'input'.read_text.trim.split or_throw       # ~/dev/aoc/2026/03/input
```

### The hard cases

| Case | Answer |
|---|---|
| `dewy file.dewy`, `test`, `watch` | the source file's folder |
| `dewy build`, then run on this machine from anywhere, or the executable moved | the folder **as it was when built** (absolute, folded in). Building doesn't change what the program does. |
| Built program run on another machine, or the source moved | `FileNotFound: /home/david/dev/aoc/2026/03/input`. The message names the folder, so the cause is visible. To ship data, embed it (`$include_bytes`, `embed_dir`) or take the path from the user. |
| Cross-target build | same as above: the build machine's folder |
| Web | no source folder and no working directory: both are the page's root, so `p"scores.txt"` is `/scores.txt` in the page's memory (a write then a read works, as today) |
| Command-line arguments, config values, stdin, a typed path | `Path(text)`: from the working directory |
| `p"{name}.txt"` with run-time `name:string` | a path literal: the file's folder (a leading string isn't a path) |
| `p"{Path(argv[1])}/x"`, `p"{dir}/x"` | continues from that path |
| A library module reading its own data | `p"words.txt"` in `lib/wordlist.dewy` is beside `wordlist.dewy`, whoever imports it |
| A path passed to another module | resolved where it's written: the value is absolute text |
| `..` | `p"../data/x"` is the parent of the file's folder. Leading `..` parts fold into the folder, as `cd ..` does. Inner ones stay as written. |
| Absolute | `p"/etc/hosts"`, `p"C:/x"` unchanged |
| Windows | the folder is written with `/`, as the path methods already write paths. `p"\\x"` (a root without a drive) starts at the folder's drive. `p"C:x"` (a drive without a root) is a compile error: it means "the current folder on drive C", which has no file meaning. |
| REPL, a program given on stdin | there is no file, so the folder is the working directory |
| Printing | a literal prints its absolute text, `Path(text)` prints as typed. `"{path}"` is text the operating system reads correctly, so it's safe to hand to a child process. |
| Errors | `error: FileNotFound: /home/david/dev/aoc/2026/03/input` (the full path, which answers "where did it look"). Naming the line the failure came from is D42's `$origin`, outside this round. |

Precedent: Python's `Path(__file__).parent / "x"`, Node's `__dirname` and Deno's
`new URL("./x", import.meta.url)` all build absolute paths beside the file, from the file's place
at run time. Go has no source-relative run-time path, only `//go:embed`. Rust's `include_str!`
and Zig's `@embedFile` resolve beside the file at compile time. `env!("CARGO_MANIFEST_DIR")` and
Julia's `@__DIR__` fold the build-time absolute folder in, like this design, and both break when
shipped: Julia added RelocatableFolders.jl for that, and its answer is embedding. In shells
`$(dirname "$0")` is the most common boilerplate there is, because scripts want their own folder.
.NET content files sit beside the executable.

### Alternatives considered

- **`p` captures its caller's file for all text, and `Path(text)` reads user text** (your
  earlier wording taken literally). It keeps `p` a function, and substitution holds. But
  `p(argv[1])`, today's idiom, would silently read beside the source, and
  `p(argv[2]).write_text(…)` would write there. All three cold readers applied the rule
  correctly, and two called line 1 "very surprising".
- **Keep `p(text)` for run-time text (the working directory) next to the literal.** It's the
  smallest change, but all three cold readers flagged `p("settings.toml")` versus
  `p"settings.toml"` as an easy mistake, and `let s = "x"; p(s)` silently changes folders. With
  `Path(text)` as the only run-time form, there is no look-alike pair.
- **For a built program, the executable's folder.** It works for shipping a folder with the
  executable, but `-o build/app` or `~/bin/tool` would look in the wrong place, and modules from
  other folders have no answer. Taken instead: the build-time folder, with embedding for
  shipping.
- **Embed the files that literals read, automatically at build time.** That silently changes
  what the program does (writes, files that change, large inputs). Not proposed.
- **Fall back to the executable's folder when the build folder is missing.** That reads a
  different file without saying so. Not proposed.

### Cold read (names tested)

Kit: `coldread/`. Round 1 gave no rule and asked which file each line names. Rounds 2–4 stated
one candidate rule each. Every round used three fresh readers. Answers are in `guesses*.md`.

| Snippet / rule | Readers | Result |
|---|---|---|
| `p"{cwd}/summary.txt"` | 3 | the working directory, confidence 4, 4, 4: **pass** |
| `p"{working_dir}/summary.txt"` | 3 | right, 4, 4, 4: pass |
| `p"{current_dir}/summary.txt"` | 3 | right, 4, 3, 3; two flagged "could be the script's folder": **dropped** |
| `p"input.txt"`, no rule given | 3 | all read the working directory (3–5). Expected: the rule has to be learned once. One reader said `p"../templates/…"` "strongly suggests" the file's folder. |
| Recommended rule (literal, `Path(text)`, leading path continues) | 3 | **30/30 right**, confidence 4–5. Residual: `p"."` meaning the file's folder surprised 3/3, and a leading string versus a leading `Path` changes the start. |
| Literal plus `p(text)` for run-time text | 3 | applied right; 3/3 flagged `p("x")` versus `p"x"` and `let s = …; p(s)` as traps |
| `p` captures the file for all text, `Path(text)` for users | 3 | applied right; 2/3 flagged `p(argv[1])` resolving beside the source as "very surprising" |

`cwd` also matches `start_process(cwd=)` in D10 Q7. If both are taken, D10's `set_current_dir`
would read better as `set_cwd` (an interaction to note, not decided here).

### Dogfood (dogfooded)

Thirteen programs in `dogfood/q1/`, in the proposed form. Each header says what differs today.
Ten ran today, from their own folder, with the today-form where the proposal adds a name
(`today_03`, `today_08`). 01 run from the parent folder fails today: `FileNotFound: input`. 05
fails today **even from the main file's folder**, because the library's `words.txt` isn't in the
working directory. I graded them 1–5 on obvious, discoverable, concise, safe by default and
complete, against Python, Go, Rust, TypeScript and Swift. The lowest criterion sets the grade.

| Program | Exercises | Today | Proposed | What decides it |
|---|---|---|---|---|
| 01 AoC day | `p"input"` from any folder | 2 | 5 | Python needs `Path(__file__).parent` |
| 02 wc | user files, `Path(name)` | 5 | 5 | unchanged meaning |
| 03 report | template beside the script, output in `cwd` | 3 | 5 | `p"{cwd}/report.html"` says where |
| 04 argparse | default beside the tool, user path from cwd | 3 | 5 | both right with no code; Python's default is cwd-relative |
| 05 library data | `p"words.txt"` in an imported module | 1 | 5 | Python needs `importlib.resources`, Go `embed`, Rust `include_str!` |
| 06 path passing | a Path made here, opened in another module | 3 | 5 | resolved where written |
| 07 test fixtures | `p"fixtures/…"` in a `$test` | 3 | 5 | Rust needs `CARGO_MANIFEST_DIR`, pytest `__file__` |
| 08 backup | works on the user's folder | 5 | 5 | `cwd.glob"*.txt"` |
| 09 config-relative | `p"{config.parent}/{entry}"` | 5 | 5 | leading path continues |
| 10 dated input | `p"inputs/{day}.txt"` with `day` from argv | 3 | 5 | beside the runner |
| 11 game mods | `$include_bytes` and `p"mods"` | 3 | 4 | a shipped build can't name its own folder (see below) |
| 12 save scores | `p"scores.txt"`, native and web | 4 | 5 | page root on the web |
| 13 user or default | `if … Path(argv[1]) else p"data/sample.csv"` | 3 | 5 | each half starts where its text came from |

The one 4 is inherent to the build-time folder: a shipped game that reads user mods beside its
executable needs to name the executable's folder (Rust's `current_exe`, Go's `os.Executable`).
That is a separate, small library value. It isn't proposed here because it adds a name outside
this brief, so it's listed below.

### Implementation plan (one round)

1. **Reader:** `p` directly followed by a quoted string becomes a path-literal node. The reader
   already special-cases `p` + quoted for imports (`dewy_reader.dewy`, near line 8209).
2. **Checker/lowering:** a pure-text relative literal folds to `"{file dir}/{text}"`, normalized
   (leading `..` folded, `.` parts dropped) at compile time, using the folder `ir_embed` uses.
   For an interpolated literal: a leading `Path` piece adds nothing, and a leading string piece
   lowers to a run-time "absolute? else prefix" helper. A web target uses `/`. Windows rules as
   in the table.
3. **Library:** remove `p = (path) -> Path` from `lib/std/files.jo`. `Path(text)` is the struct's
   constructor and already does the right thing. Add `cwd` (getcwd, `"."` if it fails, `/` on
   the web).
4. **Diagnostics:** `p(x)` gets an error with a fix-it: `Path(x)`, or `p"…"` when `x` is a
   literal. Optional and last: a warning when a literal begins with text from outside the
   program (argv, env, stdin, file reads), reusing contained_paths' facts (demand-driven,
   indexed, no new walk).
5. **Migration:** the ~25 `p(argv…)`/`p(name)` sites become `Path(…)`. Tests that print relative
   literals switch to `Path("a/b")`, because a literal's absolute text is machine-specific and
   can't go in golden output.
6. **Cost:** none at run time for plain literals (a constant). It's one string test per
   interpolated literal with a leading string.
7. **LANGUAGE.md:** "Files, paths and processes" (first paragraph and example), "Contained paths"
   (`p(args()[1])` → `Path(args()[1])`), "Command-line arguments" (one line), "Modules and games"
   (path literals follow the import rule), "Run, check and build" (a built program keeps its
   build-time folder).

### Not proposed

- A value for the executable's folder (for shipped programs with files beside them).
- Naming the failing line in `FileNotFound` (D42 `$origin`).
- `p"."` stays legal and means the file's folder. Docs should not use it to mean "here".

---

## Q2. Literal parameters in function declarations

### What exists

- match.md: "An arm is a function-literal-shaped expression `<signature> => <body>`: the left of
  `=>` is a parameter signature". The decided bare literal arm (`"." => 0`, shorthand for `<".">`)
  is already a literal in signature position.
- LANGUAGE.md: "A literal-typed parameter specializes an overload: `((n:int64 d:0):>DivZero =>
  ...) & ((n:int64 d:int64 & ~0):>int64 => n // d)` sends a literal argument to the method whose
  values hold it … `(mode:'loud' ...)` and `(mode:'quiet' ...)` do the same for strings." So
  literal-typed parameters exist. Only the unnamed spelling is new.
- The friction proposal noted that `"room" => 1` "isn't a valid lambda (a parameter list can't be
  a literal)". decisions.md (2026-12-05): "Whether a function parameter may also be a bare
  literal is a later round." This is that round.

What happens today (`today/t*.dewy`, verified):

| Call | Today |
|---|---|
| `f(".")` on `((_:".") => 0) & ((_:"#") => 1)` | 0: chosen at compile time |
| `f(c)`, `c:"."\|"#"` | error: "ambiguous call" |
| `reason(c)`, `c:int` = 200, on `((_:200) => "OK") & ((code:int) => …)` | **"Status 200": silently the general member** |
| `step(s e)` with run-time state and event (dogfood 05) | **always the general member: the machine never moves** |
| `greet(n)`, `n = ""` from an array (dogfood 10) | **"hello, " instead of "hello, stranger"** |
| `f(v)`, `v:int64\|string` on `((x:int64) => …) & ((x:string) => …)` | right member per value at run time |
| `fib` by clauses | error (ambiguous; result type not inferred across members) |
| `(_:true) =>` | doesn't parse |

### The proposal

**Part a (syntax).** A literal (string, integer, `true`, `false`, `none`) or a `|` of literals
where a parameter goes is an unnamed parameter of that literal type, as in an arm:

```dewy
cell  = ((".") => 0) & (("#") => 1)                          # (_:".") and (_:"#")
fib   = ((0) => 0) & ((1) => 1) & ((n:int) => fib(n - 1) + fib(n - 2))
gcd   = ((a:int 0) => a) & ((a:int b:int) => gcd(b a % b))
step  = (('idle' "coin") => 'paid') & (('paid' "push") => 'vending') & ((s:State _e:string) => s)
```

- Outside a `match`, the literal keeps its parentheses. A bare `"a" => 1` in an expression is an
  error that names both readings: `"a" -> 1` for a pair, `("a") => 1` for a function. Without
  that rule, `["a" => 1 "b" => 2]` would silently be an array of functions instead of a
  dictionary.
- In a family that has a literal member, a bare parameter name that hides a value in scope is an
  error, as in arms (D49 Q3): `((ROOM) => …)` would read as a comparison.

**Part b (dispatch, a natural extension).** When an argument's value isn't known while compiling
and several members could take it, the call picks the member at run time. Literal members are
tested first, then narrower refinements, then the general member, as a union argument already
picks by its member. The call's type is the union of the members' results, which also fixes the
recursive inference (`fib`). A member reached only after literal members gets their complement as
a fact, as an arm after `0 =>` does: `b not=? 0` in `gcd`'s second member, so `a % b` needs no
proof. A value that no member takes is a compile error naming it, like
match totality: "`cell` takes '.' or '#'; `c` may be another string: narrow it, or add a
`(c:string)` member". Two members that both take some value, with neither narrower, stay an
error, as today.

Nothing that compiles today changes meaning, except the silent wrong answers above, which become
right. Calls with a literal argument still resolve at compile time.

### Costs

- **Two ways to dispatch on values.** `match` takes the first arm that fits and is local. A
  family takes the most specific member and is named and reusable. `((n:int) => "any") & ((0) =>
  "zero")` gives "zero" for 0; the same arms in a match are an unreachable-arm error. Both are
  diagnosed, so neither is silent.
- **`(0) =>` reading as a default.** No cold reader read it that way. All three read
  `describe = (0) => "zero"` as "only accepts 0", confidence 3–5.
- **Hidden branches at calls.** A compare chain, the same as the `match` it replaces. It's
  demand-driven: only calls whose argument overlaps literal members get one.
- **Local families** (a group inside a function) are still unsupported ("declare it at module
  level"). That's a separate gap.

### Cold read

Round 1 lines 1, 4, 6, 9 and 11 (three readers, no rule given):

| Snippet | Reads |
|---|---|
| `greet = (("") => "hello, stranger") & ((name:string) => …)` | right, 4, 4, 4 |
| `fib = ((0) => 0) & ((1) => 1) & ((n:int) => …)` | right, 5, 5, 5 (all note negative `n` recurses forever, as in any language) |
| `describe = (0) => "zero"` | "only accepts 0", 5, 4, 3; nobody read a default |
| `cell = ((".") => 0) & (("#") => 1)` | right, 5, 4, 4 |
| `gcd = ((a 0) => a) & ((a:int b:int) => …)` | right, 5, 4, 4 (one asks whether the untyped `a` accepts any type) |

Two readers asked whether an input that no member takes is rejected at compile time or panics.
Part b's totality error answers that.

### Dogfood (dogfooded)

Eleven graded programs in `dogfood/q2/` in the proposed form. `today/` holds the `(_:lit)` form,
and each one was run. Program 12 (a local family) is left out: local groups are unsupported, a
separate gap.

| Program | Exercises | Today | Proposed | What decides it |
|---|---|---|---|---|
| 01 grid cells | `cell(c)`, `c` narrowed to `"."\|"#"` | 2 (ambiguous) | 5 | dispatch by value |
| 02 fib | clauses with a general member | 1 | 5 | dispatch, inferred result |
| 03 gcd | literal on the second argument | 2 (refinement unprovable) | 5 | dispatch makes the base case a test |
| 04 HTTP reasons | literal codes plus fallback, run-time codes | 1 (silently wrong) | 5 | |
| 05 vending | two literal parameters per member | 1 (silently wrong) | 5 | Erlang-style clauses |
| 06 roman digits | one-letter table | 2 (ambiguous) | 4 | a dictionary is the better tool; inherent |
| 07 yes/no | `(true)`, `(false)` | 1 (doesn't parse) | 5 | |
| 08 shape area | kind word plus size | 4 (`_:` noise) | 5 | |
| 09 direction | delta per letter after `match` narrowing | 2 (ambiguous) | 5 | |
| 10 empty name | `("")` special case, run-time names | 1 (silently wrong) | 5 | |
| 11 render mode | literal option as the whole argument | 4 (`_:` noise) | 5 | |

The 4 is inherent: a fixed table is better as a dictionary, and the shorthand doesn't change
that.

### Implementation plan (one round)

1. **Reader:** a literal or a `|` of literals in a parameter list is an unnamed parameter of that
   literal type. Reuse the arm parser's literal patterns from D49 Q3. `true`, `false` and `none`
   are singleton types there too. A bare literal lambda outside a match is an error naming `->`
   and `(…) =>`.
2. **Overload selection:** where an argument's type overlaps several members only through
   literal or refinement members, emit the test chain in most-specific order, beside the existing
   union-argument dispatch. Totality reuses match.md's coverage on value sets. The result type is
   the union of the reachable members' results.
3. **Checks:** a bare name hiding a value in a family with a literal member is an error (the arm
   rule's message).
4. **Tests:** today's `t3`, `t8`–`t15` and dogfood 01–11 as cases (their own files).
5. **LANGUAGE.md:** "Functions and values" (one paragraph on literal parameters), and the
   literal-union paragraph ("A literal-typed parameter specializes an overload …": add "and a
   run-time value picks the member that holds it").

---

## Questions for David

**Q1a (a). Paths start where their text was written.** Turn this on, and `p"input"` (and every
path literal) starts beside the file it's written in, wherever the program runs. A built program
keeps the folder it was built in, and the web uses the page's root. Text read at run time goes
through `Path(text)` and starts where the user is. `p(text)` is removed, and the compiler's fix-it
writes `Path(text)`.
- **Rec:** yes.
- **Unblocks:** scripts and AoC solutions run from any folder; library data files; test
  fixtures; argparse defaults beside the tool.
- **Reversible:** yes. No users, and the literal is a compile-time fold.

**Q1b (c). `cwd`** names the working directory, as in `p"{cwd}/out.csv"` and `cwd.glob"*.txt"`.
- **Rec:** `cwd`, your own spelling. It was tested cold against `working_dir` and `current_dir`;
  `current_dir` was dropped because two of three readers took it for the script's folder.
- **Unblocks:** tools that work on the user's folder.
- **Reversible:** yes.

**Q2a (b). Literal parameters.** Turn this on, and `(".") => 0` works wherever a parameter list
does, meaning `(_:".") => 0`. Outside a `match` the parentheses are required.
- **Rec:** yes.
- **Unblocks:** definitions by cases (`fib`, `gcd`, state machines).
- **Reversible:** yes.

**Q2b (natural extension; implemented provisionally and flagged).** A family call whose argument
isn't known while compiling picks the member that holds its value, at run time. A value that no
member takes is a compile error.
- **Rec:** yes. It fixes today's silent wrong answers (`reason(c)` with `c` = 200 gives
  "Status 200") and follows from substitution invariance.
- **Reversible:** yes. Today these calls are wrong or don't compile.

## Discoveries outside the scope

- `argv[1..]` needs `argv.length >=? 1` proved (dogfood q1/02). An open-ended slice past the end
  could simply be empty.
- An int literal `200` against `((_:200) …) & ((code:int) …)` is "ambiguous" at compile time, but
  a run-time `int` silently takes the general member (`today/t15.dewy`).
- The recursive result type isn't inferred across family members (`today/t9`, dogfood q2/02).
- `p"inputs/{day}.txt"` and `p"{config.parent}/{entry}"` warn "may escape its base" for ordinary
  config and runner code (q1/09, q1/10). That's correct per contained paths, but noisy here.
- `eprintl` was the first guess for printing to stderr (it's `printl(… file=stderr)`), and a
  declared file-function result must list all seven failure kinds (`Canceled` included).
- `&=` for adding a member to a family appears in David's notes. It isn't in LANGUAGE.md, where
  repeated declarations or `&` groups do this.
