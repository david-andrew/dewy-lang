# Decisions waiting on David

- **Only open items.** Once you answer one, it moves to [decisions.md](decisions.md), with what was considered and why, and is removed from here.
- **What gets asked:** a semantic question only appears here if it fails one of two tests:
  1. Is the common (80%) path easy, ergonomic and fast?
  2. If the common path doesn't fit, is it straightforward to adjust?

  If both pass, the semantics are taken, and only the syntax is here for you to review.
- **Answering:** reply per item, e.g. "D4 yes, D15a a". Anything you skip stays pending.
- **Example conventions:**
  - Arguments are space-separated, `=?` is equality, value-returning zero-argument calls drop their parentheses, and void calls keep `()`.
  - `or_throw` forwards an error to the caller, `??` substitutes a default for any error or `none`, and `??<E>` does so only for error type `E`.
  - `@f` is a handle to function `f`, and `$name` is a metatag prefixing what it attaches to. Imports of files name their `.dewy` extension; formatting uses `fmt`.
  - Small examples are excerpts. Whole programs follow the questions in each section.
- **Earlier answers and revisions:** see [decisions.md](decisions.md) and the git log.
- **Question kinds:** (a) changes something you decided; (b) new syntax or surface; (c) names only. Question numbers are kept as first asked, so answered ones leave gaps.

**Questions at a glance**
- **(a) Changes something you decided:**
  - D85 Q3: a regex group that took no part is `none`, and only groups that can miss are `string?` (today every group is `string`, `""` when unmatched);
  - D80 Q1–Q3: arguments, environment values and directory names that aren't valid text;
  - D78 Q1: a zero-argument call that changes what it's called on keeps `()`, as a void call does;
  - D77 Q1: adding unknown 64-bit values in a loop: assume it can't overflow (today, wraps silently), or prove it;
  - D44 Q1, Q2, Q5, Q6, Q8, Q9: `Canceled` inferred, never written; confined to its own work; loops end at cancellation; `race`/`first_ok` discard losers except a failed undo; the documented-behaviour changes (Ctrl-C keeps the OS default); a lazy body passes a cancellation on;
  - D42 Q3: one leaf per operation, families never returned bare; `FileError` becomes the file failures' parent;
  - D40 Q1, Q2, Q5, Q6: who handles a failed cleanup (reopened), cleanup timing, `defer`, and visible cleanup exits;
  - D38 Q1: snake_case naming style;
  - D46 Q1: `host` and `host_tuned` replace a bare processor name (`x86_64` alone becomes an error);
  - D31 Q1: default gap and fold policies;
  - D31 Q2: `$program.time_zone*` settings under your entry-point rule;
  - D31 Q6: the prefix (`strict_`, `try_`, or per function);
  - D49 Q1, Q2, Q4: `end` and `new` as field names; a `=>` body that is one assignment; `from` as an ordinary name.
  - D71 Q2: `buf.read_le<T>(i)` and `buf.read_be<T>(i)` replace `buf.read<T>(i)`, with `write_le`/`write_be`/`push_le`/`push_be`;
  - D67 Q2: `text.find(part)` matches only at grapheme boundaries, so `line[eq + 1..]` after a find proves;
  - D68 Q2: plain `and`/`or`/`xor`/`not` on same-shape bool arrays work element by element (today only `not m` does);
- **(b) New syntax or surface:**
  - D81 Q2: bounds on floats and quantities (`float64<(>=? 0.0)>`), NaN failing every bound;
  - D79 Q1: `rename` and `copy_to` refuse to replace an existing target unless given `overwrite=true`;
  - D44 Q3: `$until_others_finish` for work that shouldn't keep its group alive;
  - D41 Q1–Q3: `check_cancel()`, `protect_from_cancel(limit @work)`, `task.tasks(@body)` as ordinary calls;
  - D42 Q1, Q2, Q6, Q7: no part lost silently (narrow or held); facets and `as`; a stack stays its own type; exit code of a combination;
  - D43 Q1, Q2: native database v1 and a database-filter inspection pilot;
  - D11 Q2: `check=` or `valid_if=`;
  - D11 Q3: `__read__` or `$reader`;
  - D11 Q4: the checked constructor `Roll(count=…)`;
  - D31 Q5: `Instant<width=64>`;
  - D33 Q1: a self-naming alias;
  - D37 Q1: `iso_basic` and `""`;
  - D39 Q1: brackets nest, separators make dimensions (n-D from a nest by shaped type or `stack`);
  - D46 Q2–Q6: CPU level or core in the processor field; version floors glued on (`mac14`); `$supported_targets` patterns; chips as libraries; C output chosen by a `.c` output name.
  - D47 Q1–Q3: `$time.monotonic = 'awake'`; readings that know their clock (`r.elapsed`, deadlines as timeouts); test clocks (`$time.clock = time.test_clock()`) that jump when everything waits.
  - D48 Q2–Q6: argparse subcommands, `env=` fallbacks, a `check=` rule across arguments, `Parsed<Spec>`, `separator=` for lists.
  - D50 Q1: `max(xs default=d)`, `min(xs default=d)` and `default=` on `min_by`/`max_by`.
  - D51 Q1: `...args` ends a variadic C function's parameters (`printf = (format:string ...args):>int32`).
  - D52 Q1: refinements on times (`Duration<(>? 0s)>`), so division by a proven nonzero time has no `OutOfRange`.
  - D53 Q2, Q3: `interval[...]`/`interval(...)` for intervals with integer ends; `.length` and `.reversed` on ranges.
  - D58 Q1, Q2: `union_of(order)` makes a type from a known value; `string<chars=T>` types text by its characters.
  - D61 Q1: `array<T length=[...dims]>` for an array of any rank (`[...]` when nothing is named, `[...batch m n]` for leading axes).
  - D64 TG1–TG3: a loop written as an argument streams (`all(loop …)`); a string is its characters in a dotted operator (`"#..#" .=? "#"`); a handler on `stack`/`reshape` returns the shape failure (`stack(rows) or_throw`).
  - D67 Q1: `s.split_once(sep)` gives the text before and after the first `sep`, or `Missing`: `(key value) = line.split_once"=" or_throw`.
  - D68 Q1, Q3: dotted logic operators (`m1 .and m2`, `.or`, `.xor`, `.not m`, `.&`, `.|`, `.~`, and their `=` forms); `mask.true_indices` for the positions of the trues.
  - D69 Q1, Q2: a `csv` module: `csv.read<Sale>(p)`, `csv.dicts`, `csv.rows`, streaming twins, `csv.to_text`, `csv.write`.
  - D71 Q3, Q4: mixing `|` with word `xor` unparenthesized is an error (xor keeps its precedence); `\xHH` in byte literals `b"…"`.
- **(c) Names only:**
  - D88 Q1: `text.is_upper` and `text.is_lower`, case tests beside `is_alpha`;
  - D87 Q1: `xs.last_index_of(x)`, the last position of a value, beside `index_of`;
  - D86 Q1: `div(a b kind='trunc')`, the quotient beside `mod(a b kind='trunc')`, and the same `kind=` on `a.divmod(b)`;
  - D84 Q1–Q3: `text.is_ascii`, `x.bit_length`, `x.quoted`;
  - D85 Q1, Q2: `m.group("name")` for a named group; `s.match_at(re pos)` for a match that starts at `pos`;
  - D81 Q1: `Ordered`, for `<K of Ordered>`;
  - D71 Q1: bit methods `x.popcount`, `x.leading_zeros`, `x.trailing_zeros`, `x.rotate_left(n)`, `x.rotate_right(n)`, `x.byte_swap`;
  - D69 Q3: `import csv`, `csv.CsvError`, `delimiter=` (or `separator=`, as D48), `header=`, `columns=`;
  - D70 Q1: `tcp_close_send(conn)` ends this side's sending (half-close) and keeps receiving;
  - D44 Q4, Q7: `task.cancel_request` / `task.CancelRequest`; `$no_discarded_failures`;
  - D42 Q4, Q5: `ErrorStack` or `ErrorList`; `$origin`, `$trace`, `$parts`, `$origin_at_caller`;
  - D38 Q2: prefer familiar words;
  - D43 Q3: core database names, with `related` being renamed;
  - D10 Q4–Q8;
  - D11 Q5, Q6;
  - D28 Q1–Q4;
  - D29 Q1;
  - D31 Q4, Q7;
  - D34 Q1;
  - D35 Q1;
  - D36 Q1;
  - D37 Q2;
  - D46 Q7: target words (`host_tuned`, `web`, `wasi`, `sim`, core names) and `$target` members.
  - D47 Q4: test clock names (`advance`, `simulate_suspend`, `simulate_wall_step`, `simulate_monotonic_reset`, `wake_order=`).
  - D48 Q7: `T.type_text` and the argparse names (`dispatch`, `Subcommand`, `env=`, `check=`, `Parsed`, `separator=`).
  - D54 Q1: `h in? c` for handle membership; `pool.has` goes.
  - D55 Q1: POSIX names (`time.from_posix`, `unit=`, `nanos=`, `t.posix`, `t.posix_count`, `t.strict_posix`, `InLeapSecond`).
  - D53 Q4: `Range` (was `IntRange`), `Interval<T>` (was `Range<T>`), `i.measure`, one `intervals` module.
  - D56 Q1: `intervals.relation`, Allen's 13 words, `EmptyOperand`, `ranges.intersects`, `covers`, `touches`, `hull`.
  - D65 Q1: `$no_file_relative_argv_paths` makes a base-less `argv` path an error (in `$bulletproof`).
- **Unchanged:** D30 (function types without parentheses), D32 (time zone data license) and D21 (packages).

---

## P1: blocking current work

In the order to answer.

### D44. Cancellation: `Canceled` only where something can cancel

A wait returns `Canceled` only where something can cancel the work: inside `race`, `first_ok`, `within`, `protect_from_cancel`, `parallel`, `task.tasks` and spawned tasks, and everything they call. Elsewhere, including `main`'s own waits, it never does, and Ctrl-C keeps its OS default unless a `signals.ctrl_c` item handles it. The group that cancels work consumes the `Canceled` it caused; these questions settle how that looks in source.

#### Q1 (a). Cancellation is inferred, never written in a result type

```dewy
fetch_text = (url:string):>string | HttpError => http.get_text(url)
main = () => {
    let home = fetch_text("https://example.org")            # string | HttpError
    parallel { printl(fetch_text("https://example.org/news") ?? "no news")   # inside: string | HttpError | Canceled
    printl(home ?? "offline") }
}
```

Should `Canceled` appear in a result only at call sites that something can cancel, added by the compiler, like the inferred `blocks` effect, and never written in a result type?

- **Rec:** yes. A written type then stays the same however a function is called, and hover shows the added `| Canceled`. **Reversible** before release.
- **You give up:** writing `| Canceled` in a result type, which becomes an error with a fix-it.

#### Q2 (a). `Canceled` stays inside the work it belongs to

```dewy
probe = (host:string failures:Mutex<array<exception>>) => {
    let r = net.ping(host)                      # Duration | NetError | Canceled, as a parallel item
    printl"{host}: {r}"                         # fine: logging, locals, helpers, catch-alls
    @(failures.lock).push(r)                    # error: failures outlives this item; handle Canceled first
    protect_from_cancel(1s () => save(r));      # error: carries it into fresh work; pass `r is? Canceled`
    if r is? Canceled return Failed and [cause=r]   # error: write `r and Failed`, keeping it a facet
    if r is? Canceled return Canceled           # error: only the runtime makes one; `return r`
    r
}
```

Should a value that may hold `Canceled` work like any failure inside its own work, while these four are errors?

- making a `Canceled`;
- storing one where it outlives the work (an outer variable from a `parallel` item, a mutex, an atomic, a channel, a global);
- putting one inside another failure's fields;
- carrying one into protected, cleanup or background code.


- **Rec:** yes. It is the smallest rule that keeps `Canceled` only where something can cancel: every `Canceled` stays with the work that was canceled, and that work's group consumes it. `??` and `or_throw` treat it like any failure. **Reversible** before release.
- **You give up:** creating a `Canceled` yourself, and keeping one past the work that was canceled.

#### Q3 (b). `$until_others_finish` marks work that shouldn't keep its group alive

```dewy
count_with_spinner = (path:Path) => {
    parallel (
        $until_others_finish spin("counting")      # canceled once count_lines is done
        let n = count_lines(path)
    )
    n
}
```

Should a `parallel` item, or a `group.spawn(…)` statement in `task.tasks`, prefixed with `$until_others_finish` be canceled once nothing but such work and signal waits remains? That is the trigger that already closes signal listeners.

- **Rec:** yes. Readers got the name right cold. **Reversible:** the spelling, freely; the rule, before release.
- **You give up:** in a marked item, binding names used outside it, and holding a lock across a wait. Its tail runs canceled, so a marked signal listener may lose a pending notification.

#### Q4 (c). Handing your cancellation to another task

```dewy
thumbnail = (jobs:Channel<Job> path:Path) => {
    let reply = channel<Reply>(1)
    jobs.send(Job[path reply task.cancel_request]) or_throw
    (reply.receive or_throw).result
}
serve_jobs = (codec:Codec jobs:Channel<Job>) => loop job in jobs or_throw {
    let done = codec.start(job.path)
    match select(@done.receive @job.cancel.receive) {
        reply:Reply => job.reply.send(reply) ?? void
        <Closed<task.CancelRequest>> => codec.abort()   # the caller was canceled, or has ended
        <Canceled> => return                            # this worker's own group stopped it
    }
}
```

Should a task pass its cancellation on as `task.cancel_request`, a `task.CancelRequest` whose `receive` gives `Closed<task.CancelRequest>` once the task is canceled or ends?

- **Rec:** yes. Both names read correctly cold. **Reversible.**
- **You give up:** nothing checks that a caller passes it, and a worker can't tell "gave up" from "finished".

#### Q5 (a). A loop over a source ends when its task is canceled

```dewy
total_of = (numbers:Channel<int>) => {
    let total = 0
    loop n in numbers { total += n }       # canceled: the loop ends here, quietly
    printl"total {total}"                  # still runs, in the canceled task
    total
}
total_or_stop = (numbers:Channel<int>) => {
    let total = 0
    loop n in numbers or_throw { total += n }   # canceled: leaves total_or_stop with Canceled
    total
}
```

Should a loop over any source (a channel, a `merged` inbox or a signal) end when its task is canceled, as signal loops already do, with `or_throw` after the source to leave the function instead?

- **Rec:** yes. It replaces `merged`'s "one `Canceled` item, then end" rule with the signal rule. **Reversible** before release.
- **You give up:** a loop ended by cancellation looks like one that ran out of input, and the code after it runs. Write `or_throw` where that code publishes a result.

#### Q6 (a). `race` and `first_ok` discard their losers, but never a failed undo

```dewy
backup_to = (dir:Path data:array<uint8>) => p"{dir}/backup.bin".write_bytes(data)
save_once = (data:array<uint8>) => first_ok(@backup_to(p"/mnt/a" data) @backup_to(p"/mnt/b" data))
# a loser's failed close or stray temporary file goes with its result
fastest = (args:array<string>) => race(@run_tool("rg" args) @run_tool("grep" args))
# error: a loser's ProcessStopFailed (an UndoFailed) can't be discarded; handle it in run_tool
```

Should `race` and `first_ok` discard their losers' whole results, cleanup failures included, with one exception? The exception is a failed undo whose effects persist: an `UndoFailed`, such as `RollbackFailed` or `ProcessStopFailed` (`RollbackFailed:type = type of DbError & UndoFailed`; `ProcessStopFailed` likewise under `ProcessError`). The work must handle that itself.

- **Rec:** yes. `UndoFailed` is a new error family, cold-read. It is a family: a failure type joins it by being declared `type of … & UndoFailed`, beside its own parent. Hover on the call lists what is discarded. **Reversible** before release.
- **You give up:** a report, at run time, of a loser's failed close or stray temporary file. Hover shows it, and Q7's tag forbids it.

#### Q7 (c). A strict tag against discarding losers' cleanup failures

```dewy
main = () => {
    $no_discarded_failures
    let data = p"state.bin".read_bytes or_throw
    first_ok(@backup_to(p"/mnt/a" data) @backup_to(p"/mnt/b" data)) or_throw;
}   # error: a loser's cleanup failure would be discarded; handle it inside backup_to
```

Should `$no_discarded_failures`, in `$bulletproof`, make it an error for `race` or `first_ok` to discard a loser's cleanup failure? A loser's main result stays discardable.

- **Rec:** yes. Readers got the name right cold. **Reversible.**
- **You give up:** nothing by default. Under the tag, each raced piece of work handles its own cleanup failures.

#### Q8 (a). What changes in documented behaviour

```dewy
main = () => {
    let quote = within(2s @fetch_quote("ACME"))    # rational | HttpError | Timeout: no Canceled in main
    sleep(1s)                                      # void: nothing here can cancel
}
```

Should these changes be accepted together?

| Change | Example | Against |
|---|---|---|
| `select` gives `Canceled` only where something can cancel | `select(@a.receive)` in `main`: `int \| Closed<int>` | batch 7 |
| A canceled send gives `Canceled`, dropping its payload; `reserve` keeps it | a canceled `out.send(conn)` closes `conn` | Channels |
| `try_send` and `try_receive` aren't cancellation points | `q.try_receive` gives `Empty`, never `Canceled` | Channels |
| `Task.wait()` is an ordinary wait that never reports the task's own `Canceled` | `within(2s @indexer.wait)` leaves the indexer running | task API |
| `protect_from_cancel`'s limit starts at cancellation | `protect_from_cancel(30s @run_job(f))`: no limit until a stop | D41 Q2 |
| After its deadline, `within` (and protection) gives `Timeout`, unless the child's value came from a branch that names `Canceled` | `<Canceled> => return best` keeps `best`; `?? none` gives `Timeout` | `within`; batch 10's uniform `??`: a plain `??` still consumes `Canceled` in the child, but `within` then gives `Timeout` |
| Cleanup's grace starts at cancellation; its expiry gives the work's `Canceled` | a slow final flush in `main` completes | cleanup |
| A sibling canceled by an early exit keeps what it forwarded, and its cleanup failures, beside the exit | a job cut off after SIGTERM becomes `main`'s result | C3, D40 Q1 |
| The error stack may hold any exception except `Canceled` | `ErrorStack[Stopped[1] Stopped[2]]` | batch 10 (the stack was an error); D42 Q6 |
| A marked item's `or_throw` of its block's `Canceled` ends only that item | `$until_others_finish { sleep(1s) or_throw }` | C3 |
| `select`'s progress rule also covers a `??` fallback on a wait in a loop: an error where the wait is visible | `jobs.receive ?? continue` | LANGUAGE.md's `select` progress rule; replaces the open D42 Q2 |
| The three-press forced exit goes | the REPL survives repeated Ctrl-C | signals |
| Unhandled Ctrl-C keeps the OS default; `.observe` never cancels | Ctrl-C ends a program with no handler | signals |

- **Rec:** accept all. Each is **reversible** before release.
- **You give up:** what the "Against" column names: in each, a documented rule changes to the one in the row.
- **Evidence (2026-12-11):** a concurrency review found that a receive loop in a canceled task can spin forever, taking `Canceled` again on every pass. The `jobs.receive ?? continue` row, and Q5, would each close part of it.

#### Q9 (a). A lazy body must pass on a cancellation (from the generators design)

```dewy
doubled = (source) => lazy loop x in source x * 2
save_all = (source file) => {
    loop x in doubled(source) file.write(x) or_throw
    file.commit() or_throw
}
main = () => {
    let file = open("copy.bin" write=true) or_throw
    race(@save_all(download(url) file) @give_up_after(10s))   # the timer wins halfway through
}
```

When the timer wins, `race` cancels the task running `save_all` while `download` is mid-stream. Under Q5, a loop over a source ends quietly at cancellation. It does not hand over `Canceled` as a value, so `x * 2` compiles. `doubled` then ends as if the download had finished, and `save_all` commits half the data as if it were complete.

Should a lazy body be required to pass a cancellation on, by writing `lazy loop x in source or_throw x * 2`?

**Rec:** yes. The suffix is needed only on sources that can actually be cancelled; ranges and arrays need none. A consumer that wants the partial result, such as a progress display, uses a plain loop and then `check_cancel()` (D41). **Reversible:** accepting more cases later is additive.

Dogfooded in 26 programs, with independent reviews and soundness checks; the names in Q3, Q4, Q6 and Q7 were read correctly cold: [proposal](proposals/cancellation/).

### D41. Cancellation helpers as ordinary calls: `check_cancel`, `protect_from_cancel`, `task.tasks`

A group cancels its unfinished work when it ends early: `race` or `first_ok` has its answer, a `parallel` item leaves the function, a deadline passes, or only `$until_others_finish` work is left. Ctrl-C cancels only through a `signals.ctrl_c` item; with none, it ends the process (D44). Waits (channels, `sleep`, signals) notice cancellation on their own. These three library calls cover the rest, with no new syntax.

#### Q1 (b). A cancellation checkpoint in long computations

```dewy
count_primes = (n:int):>int => {
    let found = 0
    loop i in [2..n) {
        check_cancel() or_throw          # stops here once its group cancels it
        if is_prime(i) found += 1
    }
    found
}
main = () => printl(within(3s @count_primes(10_000_000)) ?? "took too long")
```

A loop that never waits doesn't notice cancellation until it reaches a checkpoint. Use `check_cancel()` for that? Where nothing can cancel the loop, `check_cancel()` warns.

**Rec:** yes; reversible.

#### Q2 (b). Finishing a save after cancellation

```dewy
match protect_from_cancel(5s @save(best)) {
    saved:Path => printl"saved to {saved}"
    <Timeout> => printl("save didn't finish within 5 s" file=stderr)
    problem:error => printl("save failed: {problem}" file=stderr)
}
```

`protect_from_cancel(limit @work)` runs `work` on a fresh request: when the caller is canceled, `save` still runs for up to 5 s. The limit starts when the caller is canceled, or at entry if it already was; a deadline from entry is `within`. Nothing that may hold `Canceled` can be carried into `work`. Use it? A save stuck inside a C call can't be interrupted, only waited for.

**Rec:** yes; reversible.

#### Q3 (b). A group of tasks started one by one

```dewy
import p"@lib/std/tasks.dewy" as task

accept_all = (port:int group:Tasks) => loop true {
    let conn = accept(port) or_throw
    group.spawn(@handle(conn))           # one task per connection
}
serve = (port:int) => task.tasks(@accept_all(port))   # returns once every task has finished
```

`parallel` covers a known set of items; a server starts a task per connection. `task.tasks(@body)` runs `body` with a fresh group and returns after all of its tasks finish. The body and every spawned task are cancellable. A child failure, or the body failing, cancels the rest, keeping their forwarded and cleanup failures; a normal return joins them, then cancels `$until_others_finish` tasks. Use `task.tasks` from `@lib/std/tasks.dewy` for this?

**Rec:** yes; reversible.

Dogfooded in the concurrency and signals rounds; names read cold. Full rules: `proposals/concurrency/unified/proposal-v5.md`, `proposals/signals/summary.md`.

### D42. Combining failures and seeing where each came from

Your design (batch 10): failure values combine with `and`, their type is `E1 & E2`, `as` takes a part out, and two failures of one type need the error stack. These questions settle the rest; the type laws, the compiler's checks and cleanup storage are contracts in the [proposal](proposals/errors/combined/).

The questions about cancellation are in D44.

#### Q1 (b). A failure part disappears only through an action that names it

`is?`, `match` arms and `or_throw<E>` select a failure that has an `E` part. `??<E>` consumes a failure only when every part of it is needed to make an `E`: `??<E1 | E2>` consumes `E1 & E2`, and `??<E1>` passes it on whole. Beyond that the duty is narrow. A `match` arm that takes more than its type names must forward, handle or drop with `;` the rest, and converting a call's result may not drop a failure part. Otherwise a combination kept in a variable is like a single failure kept in a variable.

```dewy
careless = ():>void => {
    match total_bytes {                       # int | QuotaExceeded | Offline | QuotaExceeded & Offline
        quota:QuotaExceeded => printl"quota: {quota.message}"    # error: the pair reaches this arm,
        offline:Offline => printl"network: {offline.message}"    # and its Offline is dropped unnamed
        n:int => printl"{n} bytes"
    }
}   # fix: an arm `both:QuotaExceeded & Offline => …` first, or end the arm with `quota or_throw`
lost_in_call = ():>void => {
    log_quota(check_quota)                    # QuotaExceeded | QuotaExceeded & Offline. Error: Offline
}                                             # would die with the result; bind it first, or handle it
sketch = ():>void => {
    let result = total_bytes
    if result is? QuotaExceeded log_quota(result)     # the shape of your batch 10 sketch
    if result is? QuotaExceeded & Offline printl"{result as QuotaExceeded}, then {result as Offline}"
}
```

The alternative, held, makes a combination owe until something names each part, wherever it is kept:

| Case | Narrow | Held |
|---|---|---|
| `sketch` | compiles | error at its end: `result`'s parts were only read; add `result;` |
| `careless` written as `if r is? QuotaExceeded … else if r is? Offline …` | compiles, and the pair's Offline goes unnamed | error |
| An arm that leaves through another failure: `quota:QuotaExceeded => { send_alert(quota) or_throw; quota or_throw }`, when the alert fails | compiles, and the pair's Offline leaves with the alert's failure | error |
| A failed cleanup replaces a result that holds combinations | compiles; the result is dropped, as any result is | error; close the owner first with `out.close() or_throw` |
| What the compiler checks | each arm that owes, and each conversion of a call's result: local and linear | every place a combination flows, across calls and containers, with conservative errors where it can't prove a case |

The losers of `race` and `first_ok` are consumed whole, as D44 says.

Take this rule with the narrow duty, so that a combination in a variable behaves like a single failure in a variable?

- **Rec:** narrow. Your sketch compiles, a combination is held to the same standard as a single failure, and the check is local and linear. **Reversible** before release: narrow can become held only by rejecting programs that compiled, while held can become narrow without breaking any.
- **You give up:** a combination kept in a variable, or dropped by an arm that leaves through another failure, can be lost unseen, as a single failure can today; and an `if … is?` chain doesn't get the check a `match` arm gets.

#### Q2 (b). Combined values: facets, merged plain records, and `as`

```dewy
User:type = type of any & [id:int name:string]
Settings:type = type of any & [id:int theme:'light' | 'dark']
both_ids = (profile:User & Settings):>string => {
    return "{(profile as User).id}/{(profile as Settings).id}"   # each minted type keeps its own id
}
Size:type = [width:int height:int]
Place:type = [x:int y:int]
area = (box:Size & Place):>int => box.width * box.height      # plain records merge, as today
wrap = (job:int result:Closed<Job> & FileCloseFailed & SocketCloseFailed) => {
    return (result as Closed<Job>) and UploadFailed[job "upload failed" (result as error)]
}   # `as error` takes every error part: FileCloseFailed & SocketCloseFailed
```

Each minted operand of `&` is its own facet with its own fields, and plain records merge into one record, as they do today. A field that several facets declare is reached with `as`. `v as T` keeps every facet that is a `T`, and is an error when those can't form one `T` (two file failures, whose shared `path` would be ambiguous). A later plain-record default still wins.

Take this one rule for every `&`?

- **Rec:** yes; plain-record intersections behave as LANGUAGE.md says. **Reversible** before release.
- **You give up:** reading directly a field that two minted parts both declare; you write `(v as User).id`.

#### Q3 (a). Library failures: one leaf per operation, and a family is never returned bare

```dewy
import p"@lib/std/files.dewy" as files
save = (path:Path rows:array<Row>) => {
    let out = files.open(path 'w') or_throw
    loop row in rows out.write_text("{row}\n") or_throw;
}   # a write fails, then the close fails: FileWriteFailed & FileCloseFailed
count_lines = (path:Path) => {
    let text = path.read_text or_throw   # includes FileReadFailed & FileCloseFailed: reads report closes too
    return text.split("\n").length
}
publish = (path:Path text:string) => {
    path.write_text(text) ??<FileSyncFailed> 0 or_throw;   # the new text is in place; only the
}                                                         # disk's confirmation failed
copy_into = (source:Path target:Path) => {
    let out = files.open(target 'w') or_throw
    let input = files.open(source 'r') or_throw   # an open failure with no specific leaf: FileOpenFailed
    out.write_text(input.read_text or_throw) or_throw;
}   # if out's close fails too: FileOpenFailed & FileCloseFailed
```

Each failure the library returns is a leaf, so cleanup never puts a family beside one of its own members:

- **Files**, under `FileError`, which becomes their parent (today it is a sibling), so `:>T | FileError` accepts every file failure. Opening fails with `FileNotFound`, `FileAccessDenied`, `IsDirectory`, `FileExists` or `FileOpenFailed`. Then there is one leaf per operation: `FileReadFailed`, `FileWriteFailed`, `FileSyncFailed`, `FileCloseFailed` and `FileRemoveFailed`. Listing a directory reads; making a directory or renaming writes; removing a directory removes.
- **Atomic writes:** `FileWriteFailed` means the new contents aren't installed (a failed close of the temporary file included), `FileSyncFailed` means installed but not confirmed on disk, and `FileCloseFailed` on the directory's path means installed and confirmed.
- **Sockets**, under `NetError`: `SocketConnectFailed`, `SocketListenFailed`, `SocketAcceptFailed`, `SocketSendFailed`, `SocketReceiveFailed` and `SocketCloseFailed`.
- **Processes**, under `ProcessError`: `SpawnError`, `ProcessWaitFailed` and `ProcessStopFailed`.
- **Databases**, under `DbError`: `QueryFailed`, `CommitFailed` and `RollbackFailed`; D43 names the leaves for opening and beginning.
- A failure can belong to more than one family through `&`: `RollbackFailed:type = type of DbError & UndoFailed` is both a `DbError` and an `UndoFailed`, D44's family for undos whose effects persist. `ProcessStopFailed` is likewise a `ProcessError & UndoFailed`.

Each failure keeps the native reason in its message.

Take this vocabulary, with `FileError` becoming the parent of the file failures?

- **Rec:** yes. **Reversible** before release.
- **You give up:** returning `FileError` as a catch-all from library code, and short results: a function lists each kind it can give, such as `FileWriteFailed & FileCloseFailed`, though `:>T | FileError` still accepts them all.

#### Q4 (c). The error stack's name

```dewy
check_rows = (rows:array<string>) => {
    let problems:array<RowError> = []
    loop i in [0..rows.length) {
        if to_int(rows[i]) is? error problems.push(RowError[i+1 "not a whole number"])
    }
    if problems.length >? 0 return ErrorStack[problems...]
    return rows.length
}
```

The stack is never empty, keeps the order its failures were added in, and may hold any exception except `Canceled` (D44). It is an `error` when all of its elements are.

Name it `ErrorStack` or `ErrorList`?

- **Rec:** `ErrorStack`, your word; `ErrorList` if you'd rather the name say the order. Holding non-error exceptions such as `Stopped` doesn't change this, since both names say "Error" equally. **Reversible** before release.
- **You give up:** with `ErrorStack`, a name that says which end comes first: cold readers weren't sure where its top is.

#### Q5 (c). Metatag names

```dewy
show = (failure:exception):>void => {
    loop part in failure.$parts printl("{part.$origin}: {part}" file=stderr)
}
```

`$origin` is where a failure was made, `$trace` the calls active then, `$parts` the failures inside a combination or stack, and a function tagged `$origin_at_caller` gives its failures its caller's line. They cost nothing unless read. A `$trace` read adds about 264 bytes to each failure of the types it can see, plus a stack walk where those failures are made, and the compiler warns when that lands in a loop. On WebAssembly a trace stops at the origin. D44 gives `Canceled`'s origin.

Take `$origin`, `$trace`, `$parts` and `$origin_at_caller`?

- **Rec:** yes. **Reversible** before release.
- **You give up:** `$location` and `$backtrace`, which read about as well.

#### Q6 (b). Two cleanup failures of one kind

> **Affected by reopened D40 Q1:** under design (g), cleanup failures join only where a `defer … or_throw` is written, and several from one exit come back as one ordered list. See D40 Q1.

```dewy
import p"@lib/std/files.dewy" as files
save_two = (left:Path right:Path text:string) => {
    let a = files.open(left 'w') or_throw
    let b = files.open(right 'w') or_throw
    a.write_text(text) or_throw;
    b.write_text(text) or_throw;
}
main = () => {
    save_two(p"a.txt" p"b.txt" "hello") ??<FileCloseFailed> void or_throw
}
```

One failed close comes back bare and two come back as a stack, whichever way D40 Q2 decides when cleanup runs:

| Closes that fail | Block end: b, then a, close at `}` | Last use: a closes after line 5, b after line 6 |
|---|---|---|
| one | `FileCloseFailed` | `FileCloseFailed` |
| both | `ErrorStack<FileCloseFailed>`, b's first | `ErrorStack<FileCloseFailed>`, a's first: a's failed close ends `save_two` at line 5, and b closes on the way out |

A body failure of another kind stays beside either shape (`FileWriteFailed & ErrorStack<FileCloseFailed>`). With a stack as a value of its own type, `main`'s handler takes the bare failure and forwards the stack, and an arm `c:FileCloseFailed` always gets one failure, so `c.path` works. `loop part in result.$parts` sees a bare failure and a stack's entries alike. The alternative is for handlers to look inside a stack: `??<FileCloseFailed>` would then take both shapes, but an arm `c:FileCloseFailed` could receive a stack, so `c.path` would need a test first.

Keep a stack a value of its own type, so `??<FileCloseFailed>` takes one failed close and forwards two?

- **Rec:** yes: no exception for one library type, arms keep their type, and the double failure is forwarded, never swallowed. **Reversible** before release.
- **You give up:** one handler for both shapes: to take both you write `??<FileCloseFailed | ErrorStack<FileCloseFailed>>`, or loop over `$parts`.

#### Q7 (b). The exit code of a combined failure

```dewy
main = () => {
    save(p"scores.csv" [Row["ana" 91]]) or_throw   # the write fails, then the close fails:
}   # FileWriteFailed & FileCloseFailed; with table codes FileWriteFailed 3, FileCloseFailed 4, it exits 4
```

A failure reaching the end of `main` is reported part by part, as today. A single kind exits with its code from the table (1, 2, 3, … in declaration order, or its pinned `exit_code`). A combination has no order, so its code must come from a rule that needs none:

- **Highest code among its parts** (a stack: among its elements). Pinned codes, such as `Offline`'s 69, usually sit above the automatic 1, 2, 3, …, so a code someone chose on purpose usually wins over a numbered one.
- **Lowest code.** The first-numbered kind wins, so an automatic 1 beats a pinned 69.
- **One fixed code for every combination.** A script learns only that several things failed, not which.
- **A code of its own for each combination.** The codes run out: a function holding a few resources has over a hundred combinations, past the limit of 100.

Exit with the highest code among the parts?

- **Rec:** yes. **Reversible** before release.
- **You give up:** the code names one part only. A script can't tell from the code that the close also failed; the printed report lists every part.

Dogfooded in 15 programs; every new name was read correctly cold.

**Taken, as direct extensions of your design:**
- `??<E>` consumes when every part belongs to some smallest set of parts that makes an `E`.
- `is?` is true when some part matches; `as T` and `as T?` need a unique part, and naming the leaf fixes an ambiguity.
- An argument or a declared `let` projects from a variable; a declared result, a field or an element holds the whole value.
- Where the compiler can't prove a case, it stops with a fix, and the verdict is the same on every host.
- A one-shot `read_text` closes before it decodes.
- An allocation refusal returns `OutOfMemory` together with every cleanup failure.
- A stack may nest.
- Cleanup puts a parent and its own child (a hand-made `FileError` and a `FileCloseFailed`) in a stack; `and` rejects them.
- A structural selector matches when one part has all of its fields.
- A later default that doesn't fit the merged field type is an error.

For D43: commit consumes its transaction on every outcome, rolling back on failure (`CommitFailed & RollbackFailed` if both fail).

### D40. Cleanup: timing, visible exits and whether `defer` stays

Resources clean themselves up: files flush and close, sockets close, locks unlock, and uncommitted transactions roll back. You reopened who handles a cleanup failure (Q1), and decided that `$__abandon__` discards unpublished work (Q4). `defer` is kept provisionally (Q5). Shared `channel` and `mpmc` keep explicit `close()` (agreed). Combining failures moves from the old Q3 to D42.

#### Q1 (a). Who handles a failed cleanup? (reopened; now design (g), with D42 Q6)

Turn this on, and closing a reader, aborting a connection or unlocking never fails and never appears anywhere. Anything whose cleanup can fail (a writer's flush, a transaction, a running child process, a temporary file) must be handled on every exit, or the program doesn't compile. The usual way is one `defer` under the value. Finishing the value, or handing it to another owner, turns that `defer` off on that path.

```dewy
save = (path:Path data:array<uint8>) => {
    let out = files.open(path 'w') or_throw
    defer out.close() or_throw     # runs after the result is computed; a failed close replaces it
    out.write_bytes(data) or_throw;
}
first_row = (rows) => {
    loop row in rows { return row }   # rows only reads: its close can't fail, so nothing is written
    none
}
```

This follows your direction from 11-26 ([your notes](proposals/cleanup/answers-r8.md)):
- types that require handling, checked at compile time;
- plain code in the ordinary control flow;
- the strict metatag on top;
- anything that can't fail never appears.

**The rules:**
- **The type says what a value owes.** A file opened `'r'` owes nothing; one opened `'w'` owes its flush (`FileReader`, `FileWriter`). A connection owes finishing what it sent, and `finish_sending()` turns it into a reader.
- **When `defer` runs:** your timing. Defers run after the exit's value is computed, before leaving, in reverse order, and all of them run. A failing defer replaces a success value or joins a failure that is already leaving. It can never produce a different success value, or remove a failure.
- **One `defer` per value**, not one `defer` building the stack. If `r2` fails to open, a single `defer` written after it never covers `r1`.
- **One failure comes back bare; several from one exit come back as one ordered list.**
- **Cleanup hooks (`$__drop__`, `$__abandon__`) may only end the value's own fields.** Publishing work, like an archive's footer, goes in a consuming method such as `finish`.
- **A failed removal of a temporary file is an undo failure** (`TempRemoveFailed`), so `first_ok` can't discard it.
- **Raced work:** a function run under `race` or `first_ok` can't own a value that still owes a flush (such as a `FileWriter`) across a point where it can be cancelled, so a loser's final flush is never silently discarded.
- **An exit that carries an owing value out**, such as `return writer`, can't also have a failing `defer` still live: finish the other value first.
- **The warning-only tier for leftovers is given up:** no standard type needs it, and both names tested for it failed their cold read. Your warning idea stays available if a real case turns up.

**Know before deciding:** two things are still not visible in the text alone.
- A `return` line doesn't show that a close may replace its value.
- The same `defer` line covers every exit, or only failure exits, depending on a later `commit`, `finish` or `return`. `errdefer` (Zig's keyword, a `defer` that runs only on failure) would make the second visible, at the cost of a keyword.

Without editor hints, 50 of 65 grades are 5, and 11 of the fifteen 4s come from these two points.

**D42 Q6 changes with it:** a cleanup failure joins another failure only where a written `defer … or_throw` says so, with no automatic joining. Several failures from one exit come back as one ordered list. `is?` and `or_throw<E>` look inside the list; `??<E>` doesn't, so a handler written for one failure never swallows a second:

```dewy
let r = transfer(db req from to 500)      # low balance, then the rollback fails too
if r is? Declined printl"declined"        # true
r ??<Declined> 0                          # not consumed: the failed rollback is forwarded with it
```

The list's name is D42 Q4: round 10 recommends `ErrorList`. In a cold read all three readers read `ErrorList` correctly, and none read `ErrorStack` correctly (they took it for a call stack or a chain of causes). `TempRemoveFailed` and `finish` also read correctly 3 of 3 ([cold read](proposals/cleanup/cold-read-round10.md)).

**Rec:** yes to (g), with explicit joining and without `errdefer`. **Reversible** before release: an error can become a warning later without breaking anything, but making a release fallible later breaks callers. **You give up:**
- failures from releases, entirely;
- one line per writer;
- repeating an abandon at an early success exit;
- returning an owner while another value's close is still pending;
- automatic joining, which cost 12 lines across 13 programs.

**Reviewed:** an independent review of rounds 9 and 10 found the earlier blockers fixed and the design ready to bring to you ([review](proposals/cleanup/review-round10.md)). **Not done yet:** a cost check on the flagship panel, which needs an implementation.

[Round 10](proposals/cleanup/round10.md) · [round 9](proposals/cleanup/round9.md) · [round 9 review](proposals/cleanup/review-round9.md) · [cold read](proposals/cleanup/cold-read-round9.md) · [round 8 study](proposals/cleanup/round8.md)

#### Q2 (a). Clean up at block end or after last use?

A session must stay open while a separate service applies an update. `Batch` owns a large buffer that its cleanup hook audits; `decode` returns a small summary without borrowing that buffer.

| Last use can close too early | Block end can retain too long |
|---|---|
| `update = () => {`<br>`    let session = service.connect or_throw`<br>`    session.send("begin") or_throw`<br>`    service.apply_side_channel_update() or_throw`<br>`} # Last use closes before the update.` | `summarize = (path:Path) => {`<br>`    let batch = Batch[path.read_bytes or_throw]`<br>`    let summary = decode(@batch.bytes) or_throw`<br>`    long_tail(summary) or_throw`<br>`    return summary`<br>`} # Block end retains the buffer through long_tail.` |

A shorter scoped block repairs the second case:

```dewy
summarize = (path:Path) => {
    let summary = {
        let batch = Batch[path.read_bytes or_throw]
        decode(@batch.bytes) or_throw
    }
    long_tail(summary) or_throw
    return summary
}
```

Run observable cleanup at the owning block's end, or after the owner's last use? Moves transfer the duty and consuming operations can finish it earlier under either rule.

**Rec:** block end, with braces to shorten the lifetime. Its visible boundary stays stable when a later use is added, a generic function gets a different type, or a record gains a fallible field. The adversarial surprise panel slightly favors last use: raw counts **6/7/7**, severity **15/15/17**, for last-use/mixed/block-end; those judgments do not establish real-world frequencies. The recommendation rests on stability under edits and generic code. Plain storage may still be reclaimed early when unobservable. **Reversible:** before implementation; changing observable timing after release can break programs.

#### Q6 (a, new). Show a possible function exit at local cleanup boundaries

```dewy
write_all = (names:array<string>) => {
    loop name in names {
        let out = open(p"{name}.txt" 'w') or_throw
        out.write_text(name) or_throw;
        if name =? "last" break   # Failed close would leave write_all here.
    }
    printl("all written")        # Then this is skipped, without a visible exit above.
}
```

| A. Explicit consuming close | B. Mark an inner block | C. Group the loop body |
|---|---|---|
| `write_all = (names:array<string>) => {`<br>`    loop name in names {`<br>`        let out = open(p"{name}.txt" 'w') or_throw`<br>`        out.write_text(name) or_throw;`<br>`        out.close() or_throw`<br>`        if name =? "last" break`<br>`    }`<br>`    printl("all written")`<br>`}` | `write_all = (names:array<string>) => {`<br>`    loop name in names {`<br>`        {`<br>`            let out = open(p"{name}.txt" 'w') or_throw`<br>`            out.write_text(name) or_throw;`<br>`            if name =? "last" break`<br>`        } or_throw`<br>`    }`<br>`    printl("all written")`<br>`}` | `write_all = (names:array<string>) => {`<br>`    loop name in names ({`<br>`        let out = open(p"{name}.txt" 'w') or_throw`<br>`        out.write_text(name) or_throw;`<br>`        if name =? "last" break`<br>`    } or_throw)`<br>`    printl("all written")`<br>`}` |

Reject a locally continuing exit (`break`, `continue`, or an inner block's end) while fallible cleanup remains unmarked, with a fix-it offering A or B? In B and C the block's `or_throw` acknowledges cleanup on every exit, including jumps that skip its textual end.

**Rec:** A for simple loops, B for complex bodies; this is also the independent review's preference. A places `or_throw` at the failing operation; successful or failed consuming close removes the duty, so cleanup never closes it twice. When conditions or work cannot move after close, B keeps one cleanup region across the existing jumps. C is coherent, but a reader must know that `loop … { … } or_throw` attaches to the whole loop and cannot mark its body. If a body failure and a cleanup failure both occur, both survive as `body & cleanup` (D42). **Reversible:** before release; the checked marker rule becomes a control-flow contract afterward.

#### Q5 (a). Does `defer` still earn its place?

These two cases get simpler without restoration. Timing here covers every ordinary result, including errors and cancellation; `serve` owns its internal cleanup.

| With `defer` | Functional rewrite |
|---|---|
| `render = (node:Tree @indent:int64) => {`<br>`    draw(node.label indent) or_throw`<br>`    indent += 1`<br>`    defer indent -= 1`<br>`    loop child in node.children { render(child @indent) or_throw }`<br>`}` | `render = (node:Tree depth:int64=0) => {`<br>`    draw(node.label depth) or_throw`<br>`    loop child in node.children { render(child depth+1) or_throw }`<br>`}` |
| `handle = (request:Request) => {`<br>`    let start = clock.now`<br>`    defer metrics.observe(clock.now-start)`<br>`    return serve(request) or_throw`<br>`}` | `handle = (request:Request) => {`<br>`    let start = clock.now`<br>`    let result = serve(request)`<br>`    metrics.observe(clock.now-start)`<br>`    return result`<br>`}` |

The remaining case restores a C library's global flag across all supported unwinding. Both versions require the same process-wide lock; getting and setting the flag cannot fail, allocate, block or panic.

| One-off `defer` | Small reusable owner |
|---|---|
| `render_quiet = (gate:Mutex<int> scene:Scene) => {`<br>`    let held = @(gate.lock)`<br>`    let prior = $unsafe legacy.get_diagnostics`<br>`    $unsafe legacy.set_diagnostics(false)`<br>`    defer $unsafe legacy.set_diagnostics(prior)`<br>`    return $unsafe legacy.render(scene) or_throw`<br>`}` | `SavedDiagnostics:type = type of [prior:bool`<br>`    $__drop__ = ():>void => { $unsafe legacy.set_diagnostics(prior) }`<br>`]`<br>`render_quiet = (gate:Mutex<int> scene:Scene) => {`<br>`    let held = @(gate.lock)`<br>`    let saved = SavedDiagnostics[$unsafe legacy.get_diagnostics]`<br>`    $unsafe legacy.set_diagnostics(false)`<br>`    return $unsafe legacy.render(scene) or_throw`<br>`}` |

Drop `defer`, using parameters, result capture and small owners instead, or keep its checked one-line form for one-off restoration? Result capture does not cover panic unwinding; the owner does, and it restores the flag before unlocking.

**Rec:** drop, unless you value the one-line form for one-off restorations. Round 7 recommends dropping it; the independent review would keep it provisionally because restoring one borrowed value is shorter with `defer` (the example below). If kept, it remains non-failing and cannot `return`, `break` or `or_throw`. Removal must wait for validation that a local callback owner preserves the caller's borrow and effects and cannot escape; copying the bool is not equivalent. **Reversible:** before release; deletion later breaks source.

#### One borrowed value, both ways

`paint` may fail. Both versions restore the caller's `busy` value on return and supported unwinding; the callback owner must stay local.

| One-off `defer` | Local callback owner |
|---|---|
| `refresh = (@busy:bool) => {`<br>`    let prior = busy`<br>`    busy = true`<br>`    defer busy = prior`<br>`    paint() or_throw`<br>`}` | `RestoreAction:type = type of [action:(():>void & no panics & no allocates & no blocks)`<br>`    $__drop__ = ():>void => action()`<br>`]`<br>`refresh = (@busy:bool) => {`<br>`    let prior = busy`<br>`    let restore = ($capture @busy):>void => { busy = prior }`<br>`    let saved = RestoreAction[@restore]`<br>`    busy = true`<br>`    paint() or_throw`<br>`}` |

Paper dogfood, surprise panel and independent review, with remaining implementation limits: [cleanup proposal](proposals/cleanup/) (round 7 and its review; not all-5).

### D38. Naming style: snake_case or Julia-style joined words

Moved up from P3: unlike the others it isn't blocking work, but its cost grows with every self-hosting round, since each one writes Dewy code a change of style would rename.


A consistent separator makes multi-word names predictable. A separate rule chooses familiar words for those names.

#### Q1 (a). snake_case or joined words

```dewy
"report.txt".starts_with("rep")   # snake_case
"report.txt".startswith("rep")    # joined words
d.nth_weekday_of_month(2 'tuesday')   # vs d.nthweekdayofmonth(2 'tuesday')
```

Use snake_case under the rule below, replacing your earlier `startswith` and `endswith` choice? This releases the renames waiting in D10; it takes about ten renames, while joined words take over 120 plus tags, keyword arguments and union members.

**Rec:** yes.

**Details:**

- Put `_` between English words. English single words stay joined: `weekday`, `uppercase`, `filename`.
- No abbreviations except the fixed list (`dir`, `len`, math names, `printl`). “Did you mean” ignores underscores and case, so `startswith` points to `starts_with`.

#### Q2 (c). Prefer familiar words

```dewy
text.capitalize
text.rfind("x")
text.lines
mapping.contains_key(key)
```

When choosing words, prefer the name programmers already know from Python, Rust, JavaScript or Go, unless it misleads in Dewy?

**Rec:** yes.

Names tested cold. Full study and tests: `proposals/naming-style/`.

### D43. A native database first version, and ordinary lambdas later

The native interface uses Dewy records, functions and methods. It may start on SQLite and later use a Dewy engine; SQL remains a separate first-class interface, as you decided. A selector is a typed value describing a record field; methods such as `lt` build a predicate the database can execute.

#### Q1 (b). Typed storage, indexed queries and explicit commit

```dewy
import p"@lib/std/database.dewy" as database
Account:type = [id:string balance:int]
const A = database.fields_of<Account>
const accounts = [accounts=database.collection<Account>(key=A.id
    indexes=[database.index(A.balance)])]
open_accounts = () => {
    return database.open(accounts p"accounts.db") or_throw
}
```

```dewy
overdrawn = <S>(store:S) => {
    return store.accounts.where(A.balance.lt(0))
        .page(size=20 max_scanned=1000) or_throw
}
```

```dewy
move_one = <S>(store:S) => {
    let tx = store.begin(timeout=2s) or_throw
    let a = tx.accounts.require("ada") or_throw
    let b = tx.accounts.require("bea") or_throw
    tx.accounts.replace([a... balance=a.balance-1]) or_throw
    tx.accounts.replace([b... balance=b.balance+1]) or_throw
    tx.commit() or_throw
}
```

Take this library-only v1 shape: typed collections and references, selectors for planned queries, and task-owned transactions with explicit `commit()`? Other exits abandon unpublished work; cleanup never commits.

**Rec:** yes. Adding an index must preserve values and order; unsupported exact operations use a warned exact local evaluator or fail explicitly. A page size bounds output, while `max_scanned` bounds logical visits; it does not bound bytes or all execution time. The full first release also includes related records, aggregates, structural migrations, backup/restore, search and the separate SQL adapter; those are separable library modules, not prerequisites for the first storage slice. **Reversible:** library surface can evolve before release; stored schema and reference identity need migration contracts afterward.

#### Q2 (b). Ship selectors, then pilot inspection for database filters?

Left and right are alternatives using the same schemas. `S` in the date-range example is the Sale field-selector record; `P.author` is a stored reference, and `A.email` selects its author's email.

| Query | Selectors in v1 | Ordinary lambdas with future inspection |
|---|---|---|
| Negative balances | `negative = <DB>(store:DB) => {`<br>`    return store.accounts.where(A.balance.lt(0)).all or_throw`<br>`}` | `negative = <DB>(store:DB) => {`<br>`    return store.accounts.where((a) => a.balance <? 0).all or_throw`<br>`}` |
| Date range and compound order | `by_day = <DB>(store:DB lo:int hi:int) => {`<br>`    return store.sales.where(database.all_of([S.day.ge(lo) S.day.lt(hi)]))`<br>`        .sorted(key=database.tuple(S.day S.id)).all or_throw`<br>`}` | `by_day = <DB>(store:DB lo:int hi:int) => {`<br>`    return store.sales.where((s) => lo <=? s.day and s.day <? hi)`<br>`        .sorted(key=(s):>[int string] => [s.day s.id]).all or_throw`<br>`}` |
| Posts with an author's email | `by_author = <DB>(store:DB email:string) => {`<br>`    return store.posts.where(database.related(P.author A.email).eq(email))`<br>`        .include([author=P.author tags=P.tags]).all or_throw`<br>`}` | `by_author = <DB>(store:DB email:string) => {`<br>`    return store.posts.include([author=P.author tags=P.tags])`<br>`        .where((row) => row.related.author.email =? email).all or_throw`<br>`}` |

Function inspection would let a `code.Function<F>` parameter receive the callable's resolved typed body and capture descriptions as read-only compile-time data, plus its original executable function at run time. Ordinary lambda type checking happens first, and capture values stay at run time under explicit access and privacy rules.

Ship only selectors first, or also pilot this general language feature for database filters? The lambda column shows the longer-term convenience; its tuple-key translation and included-row filter are beyond the initial one-comparison pilot.

**Rec:** ship v1 on selectors; pilot inspection for database filters only. It could later support test assertions showing a failing subexpression, automatic differentiation and GPU kernels, but needs substantial compiler work. Translation must never change values, errors, ordering or observable effects; unsupported translation or exhausted planning falls back to running the original checked pure, terminating lambda locally, with a warning. Effectful or unproved callbacks instead require an ordinary loop over materialized rows. The compiler cannot prove an arbitrary translator correct merely from its signature; primitive mappings and backend validation belong to the trusted implementation. Before the pilot, specify the typed planning/fallback interface and bound compiler work and retained/emitted size. Optional planning must not drain a budget needed by a future demanded transformation with no fallback, such as differentiation. Keep `$__collect__` and direct comprehension translation, assertions, differentiation and GPU execution out of this pilot. **Reversible:** the experiment can be dropped; a released inspection interface is a substantial language commitment.

#### Q3 (c). Core database names

```dewy
lookup = <S>(store:S id:string) => {
    let account = store.accounts.get(id) or_throw   # May be none.
    return account
}
reference = <S>(store:S id:string) => {
    return store.accounts.reference(id) or_throw   # Checks existence; may fail.
}
```

Use the core names below, while renaming the related-field selector currently spelled `database.related(P.author A.email)`? Round 4 offers no replacement candidate, so that spelling is being renamed rather than put forward as approved.

**Rec:** yes to the remaining core names, with the low-confidence `reference` and `present_only` contracts made explicit before release. `unique(A.email)` permits only one `none`; `unique(A.email present_only=true)` constrains present values only. **Reversible:** names are easy to change before release.

Core names: `fields_of`, `collection`, `Ref`, `open(create= read_only=)`, `memory`, `get`, `require`, `insert`, `reference`, `replace`, `put`, `begin(timeout=)`, `commit`, `rollback`, `snapshot`, `close`; `index`, `unique(present_only=)`, `tuple`, `eq`, `lt`, `ge`, `contains`, `all_of`, `where`, `sorted(key= reverse=)`, `all`, `count`, `page(size= after= max_scanned= max_bytes= timeout=)`, `explain`, `include`, `update`, `delete`; result `.items`, `.next`, `.record`, `.related`. Additional release-module names and error names are not covered by this core ballot.

Paper dogfood remains below all-5; the 45-line core cold read conveyed broad roles except `related` (two readers inferred a join), with low confidence for `present_only` and `reference`; inspection names have not been cold-read: [database proposal](proposals/database/), [function-inspection proposal](proposals/function-inspection/).

### D47. Clocks for a scope: awake time and test clocks

Two clock choices the time design promises but never spelled become settings, written and inherited exactly like `$time.zone`. `$time.monotonic = 'awake'` makes a function's waits, deadlines and elapsed times skip time the machine is asleep; the wall clock, `today` and `.nominal` don't change. `$time.clock = time.test_clock()` puts a function, its calls and its tasks on a virtual clock that jumps ahead whenever everything is waiting. Every clock call also takes the choice as an argument, as `today` takes the zone. They replace v5's `time.with_clocks(clocks.active @job)` and `time.with_context(test.context @job)`, which needed a named function per scope; cold readers took `clocks.active` to mean "the clocks currently in force".

#### Q1 (b). Awake-only time as a setting

```dewy
lock_when_idle = (session:Session) => {
    $time.monotonic = 'awake'              # a closed lid doesn't count toward the 5 minutes
    match session.input.receive(timeout=5minute) {
        <Timeout> => session.lock()
        key:Key => session.handle(key)
        <Closed> => {}
    }
}
```

Choose awake-only time with `$time.monotonic = 'awake'` at the top of a function or block, covering `sleep`, timeouts, tickers, deadlines and `now - start` there, in its calls and in its tasks? The default stays `'continuous'`: an hour asleep counts as an hour. One call can choose for itself: `sleep(1hour monotonic='awake')`.

- **Rec:** yes. It reaches helpers and tasks the author didn't write, and it settles the implementation round's question: the wall clock stays, since the setting picks only the monotonic clock. **Reversible:** yes.
- **Unblocks:** the awake clock (time.md's `clocks.active`).
- **You give up:** `clocks.active` as a value to pass around; the choice is a word.

#### Q2 (b). A reading knows its clock

```dewy
sent:array<ClockReading<monotonic='awake'>>          # written only where readings are stored
if sent[0].elapsed >? 1minute { sent.remove(0) }      # time since that reading, on its own clock
let paid_until = now + 2hour                          # a continuous deadline
let result = within(paid_until @idle_loop(input))     # a deadline goes wherever a timeout goes
```

Put the monotonic clock in a reading's type (inferred, written only in stored types), so subtracting or comparing an awake reading with a continuous one is a compile error; add `r.elapsed` and `d.remaining` (`0s` once passed), measured on the reading's or deadline's own clock; and accept a deadline wherever a timeout goes?

- **Rec:** yes. Without these, dogfooding found a shared rate limiter that mixed clocks and ended its task at run time, and a continuous deadline turned into an awake timeout that silently waited too long. With them, no mix is left to run time except one that travels through a channel or a stored structure (the existing clock-domain assumption). **Reversible:** yes.
- **Unblocks:** code that mixes the two clocks safely (a paid session with an idle timeout, a play-time counter that also reports time asleep).
- **You give up:** nothing; plain `ClockReading` still means the default clock.

#### Q3 (b). Test clocks that jump when everything waits

```dewy
$test
gives_up_after_three_tries = () => {
    $time.clock = time.test_clock()
    let start = now
    $expect fetch_with_retry("https://unreachable.test") is? GaveUp
    $expect start.elapsed =? 7s            # 1s + 2s + 4s of backoff, in no real time
}
```

Put a scope on a virtual clock with `$time.clock = time.test_clock()`? When every task under it is waiting on the clock or on each other, it jumps to the next deadline; a wait on the outside world holds it still. Tasks under it run one at a time in the order they started, so equal deadlines wake in a repeatable `wake_order` (`'oldest_first'` by default, `'newest_first'`, or `'shuffled'` with `seed=`). `time.advance(5s)` lets 5 s pass and returns once everything due by then has run, for checking a moment.

- **Rec:** yes. Jumping changes nothing a program can observe except speed, as in Go's `testing/synctest`, so tests of backoff and polling need no steps and the code under test needs no clock parameter. `advance` and the `simulate_` calls (Q4) default to the test clock in force, so without one they are compile errors and can never touch the real clock. **Reversible:** yes.
- **Unblocks:** deterministic tests of timeouts, retries, rate limits, TTLs and schedules; time.md's test clock.
- **You give up:** a clock that moves only when told (a test checks a moment with `advance` instead), and real parallelism among waiting tasks inside a test clock's scope.

#### Q4 (c). Test clock names

```dewy
$time.clock = time.test_clock(start=instant"2030-03-10T06:00:00Z" wake_order='shuffled' seed=7)
time.advance(5s)
time.simulate_suspend(1hour)           # wall and continuous time jump; awake time doesn't
time.simulate_wall_step(-1hour)        # an NTP correction: the wall clock moves, deadlines don't
time.simulate_monotonic_reset()        # monotonic time loses continuity, as after a snapshot restore
$time.clock = time.system_clock        # back to real time inside a test
```

Use `test_clock`, `TestClock`, `start=`, `wake_order=` with `'oldest_first'`, `'newest_first'` and `'shuffled'`, `seed=`, `advance`, `simulate_suspend`, `simulate_wall_step`, `simulate_monotonic_reset` and `system_clock`?

- **Rec:** yes; all read correctly cold. **Reversible:** yes.

#### Taken: fine ticks print exactly

```dewy
let quarter = instant"2026-10-24T12:00:00Z" as Instant<tick=1ns/4>
printl(quarter + 1ns/4)                # 2026-10-24T12:00:00.00000000025Z
let third = instant"2026-10-24T12:00:00Z" as Instant<tick=1ns/3>
printl(third + 1ns/3)                  # 2026-10-24T12:00:00Z + 1/3ns
to_json(third + 1ns/3)                 # compile error: JSON needs RFC 3339; fix-it `.round(1ns)`
```

An instant on a decimal tick prints exact RFC 3339 with more digits. One on a tick with no finite decimal prints the whole nanoseconds plus the exact remainder; a codec that promises RFC 3339 asks for `.round(1ns)` (D31 Q7). Taken under the two tests: nanosecond instants don't change and nothing is lost.

#### The whole design in programs

[d47-whole-design.md](proposals/time/d47-whole-design.md) (66 lines).

Dogfooded (34 programs, three revisions; grades now 4.94, 4.96 and 4.97, and what is left under 5 is inherent). Names tested cold (six rounds, three readers each). Full rules, what was considered and what was found outside this design (a wall-clock wait, a per-test time limit, codec rounding): [proposals/time/clocks-round1.md](proposals/time/clocks-round1.md).

More evidence for Q1 (2026-12-07): ten loopback network programs wrote `or_throw<net.NetError | Canceled>` on every `tcp_receive` where nothing could cancel. Report: [proposals/tcp-half-close/netsweep-report.md](proposals/tcp-half-close/netsweep-report.md).

---

## P2: unblocks common friction

### D10. Safety defaults and tag names (#108)

Safe defaults reject unproven hazards and unconfined paths; tags grant permissions or require stronger proofs. No tag changes a type except the already flagged `$explicit_allocation_failure`.

**Decided by you (2026-11-07):** `@(m.lock)` gives the locked place; `@(m.lock())` is legal, and `@m.lock` is the method handle.

**Decided by you (2026-11-07):** calls keep useful results; a statement ignoring one writes `;`, with no `$discardable_result`.

**Decided by you (2026-11-07):** renames such as `starts_with`, `set_permissions` and `int(text)` wait for the naming-style decision (D38).

#### Q4 (c). Safety tag names

```dewy
$prove_local_asserts
run()                       # prove local $runtime_assert conditions
$allow_unproven_narrowing
let byte = value as uint8   # permit a run-time narrowing check
$prove_no_counter_overflow
let count = count_rows      # require counter overflow proofs
```

Use `$prove_local_asserts`, `$allow_unproven_narrowing` and `$prove_no_counter_overflow`? The first replaces `$count_local_asserts_as_panics`, which was read poorly.

**Rec:** yes.

#### Q5 (c). Random and secure names

```dewy
let roll = random([1..6])                  # also floats, quantities, durations and dates
let bytes = fast_random_bytes(16)
let secret_bytes = secure_random_bytes(16) or_throw
let token = secure_token or_throw
let winner = secure_random([1..100]) or_throw   # plain, unpredictable value
let generator = rng
let seed = generator.seed
```

Use these names, with no bare `random_bytes`?

**Rec:** yes.

#### Q6 (c). Path names

```dewy
let name = FileName(text) or_throw
let file = base.confine(text) or_throw
let safe_name = sanitize_file_name(text)
let relative:SubPath = file.relative_to(base)
```

Use `FileName`, `base.confine(text)`, `sanitize_file_name` and `SubPath`? `RelativePath` failed to convey that the path cannot escape.

**Rec:** yes.

#### Q7 (c). File and process names

```dewy
let last = text.find_last("x")
let folder = config_dir("game") or_throw
folder.make_dir or_throw;
folder.remove_dir or_throw;
file.append_text("saved") or_throw;
loop line in stdin_lines printl(line)
loop line in file.follow_lines printl(line)
let process:Process = start_process("git" ["status"] stdout='pipe') or_throw
```

Use the library names and keywords below, with one name for each file operation's method and function forms? D38 may respell multi-word names.

**Rec:** yes.

**Details:**

- Folders: `config_dir(app)`, `data_dir`, `cache_dir`, `home_dir`, `temp_dir`.
- Keywords: `copy_to(… progress=)`, `write_bytes(… permissions=)`, `input(… hidden=)`, `to_json(… secrets='reveal')`.
- Processes: `start_process(… cwd= env= stdin= stdout= stderr= new_group=)`, `Process`, `.kill`, `ExitStatus` with `.success .code .signal`, and `set_current_dir`.

#### Q8 (c). Float extras

```dewy
let close = a.is_close(b rel=0.01 abs=0.0)
let x = to_float(text allow_nonfinite=true) ?? 0.0
let finite:Finite = value
let same_temperature = room.is_close(before abs=0.5K)
```

Use `is_close`, `allow_nonfinite=true` and `Finite`? `abs=` defaults to the operand type's zero; temperature readings require a `TemperatureDifference` for `abs=` and have no `rel=` (D34).

**Rec:** yes.

#### Other details

- `$bulletproof` compiles hello world. Counter proofs accept any proven-bounded step, including `Atomic.add`; printing scalars does not allocate.
- Float constants retain `x.is_finite` as the guard and a `float64.min` fix-it. A string builder, `which` and HTTP remain library work.

#### The whole design in one program

[d10-whole-design.md](proposals/bulletproof/d10-whole-design.md) (27 lines).

Dogfooded; names read cold. Full rules: `proposals/bulletproof/round3.md` and `proposals/integration/amendments.md`.

### D11. Compile-time shapes, action names, audio handles and removed physics bodies (#131–#133)

Shapes check literals while compiling and validate outside text through `T(text)`. A failed conversion, checked constructor or text reader returns `ValidationError`; shapes replace `$check_constant` and `$error_if`.

**Decided by you (2026-11-07):** `let a:Action = s` and `s as Action` require proof; narrowing never panics at run time, and `Action(s)` returns the failure as a value.

#### Q2 (b). Validation keyword

```dewy
Sku:type = string<check=@sku_problem>   # preserves a message
Sku:type = string<valid_if=@is_sku>      # alternative suggests a bool
```

Use `check=` for the validator? `valid_if=` read best but suggests a bool, which cannot explain the failure; `shape=` read poorly.

**Rec:** `check=`.

#### Q3 (b). How a type reads text

```dewy
__read__ = (text:string):>Roll | ValidationError => …
# or a tag on an ordinary function:
$reader
parse_roll = (text:string):>Roll | ValidationError => …
let dice = Roll(text) or_throw
```

Use a `__read__` protocol found by its result type, like `__as__` and `__add__`, or a `$reader` tag? `Roll(text)`, `input_field` and union readers use the chosen reader.

**Rec:** `__read__`: one mechanism with the library's protocols.

#### Q4 (b). Checked record constructor

```dewy
Roll:type = [count:int64<(1 <=? x <=? 100)> sides:int64<(2 <=? x <=? 1000)>]
let literal = Roll[3 6]                 # proven literal
let checked = Roll(count=n sides=6)     # Roll | ValidationError
```

Add `Roll(count=3 sides=6)` as a checked record constructor, while `Roll[…]` stays the proven literal?

**Rec:** yes.

#### Q5 (c). One validation error name

```dewy
let shaped = Sku(text)         # Sku | ValidationError
let checked = Roll(count=n sides=6)   # Roll | ValidationError
let parsed = Roll(text)        # Roll | ValidationError
```

Use `ValidationError` for “this is not a valid T” in every shape conversion, checked constructor and text reader? It replaces `ShapeError`, `ParseError` and `TextError`.

**Rec:** yes.

#### Q6 (c). Audio and controls names

```dewy
let tune:PlayingSound = play(melody("E4/2 E4*3"))
tune.pause(); tune.resume(); tune.stop()
let running = tune.running; let paused = tune.paused
let position = tune.position; let length = sound.length
let lost = input.rebind('jump' 0 Input.key(Key.w) conflict=policy)
controls_editor(@input)
let pressed = input.pressed_at('tap')
let at_press = sound.position_at(reading)
```

Use these audio and controls names, plus the companion names below? `pressed_at` and `position_at` read weakly, and the latter can sound like spatial placement; `CountHoleTemplate` and `CountedPattern` both failed, with the former kept as the better library-author name.

**Rec:** yes.

**Details:**

- Audio also has `.wait`; an unheld sound plays to its end, and `.running` stays true while paused.
- Controls: `reset`, `save`, `load`, `bindings`, `input_hint`, `listen_for_press` with `.next`.
- Validation: `forbid`, `load_sound`, `CountHoleTemplate` for checking computed pattern widths. `load_sound(path)` gives `Sound | ValidationError | FileNotFound`.

#### Other details

- Shapes work on any type, may read other parameters and may select shaped overloads; passing constant, effect-free calls fold. A failed constant never falls through to a plain `string` overload. Refinements read through their base reader and then their check.
- For removed physics bodies, `w.get(ball)` gives `BodyState | none`; `w.pos(ball)` is proven after `add` or within `if w.has(ball)`, or checked under `$allow_unproven`. After `w.remove(ball)`, `w.pos(ball)` is an error even under that tag. `w.has` replaces `alive` and `joint_alive`.
- `input.pressed_at` gives the event's `ClockReading | none`; `sound.position_at(reading)` gives the song position at that moment. `Controls<A>` and `Binding` replace `action` and `action_pressed`.

#### The whole design in programs

[d11-whole-design.md](proposals/ui/d11-whole-design.md) (48 lines).

Dogfooded; names read cold, with the weak names flagged above. Full rules: `proposals/ui/round2-with-string-shapes.md` and `proposals/integration/amendments.md`.

### D28. Clay-style UI

A frame's UI is a value tree. Widgets write into variables, picks use your union, and input fields read human text; no new syntax is needed.

#### Q1 (c). Core UI names

```dewy
let tree = column(gap=12 pad=24 width=420 [
    text("Paused" size=36)
    button('resume' "Resume" id='resume')
])
let picked = ui<Choice>(back='resume' align='center' tree)
```

Use `column row box grid scroll floating tooltip modal spacer text image button checkbox slider choice progress`, `ui`, `show`, `pick=`, `id=`, `pad`, the sizes, the nine-point `align`, and `back=`?

**Rec:** yes.

#### Q2 (c). Typed input names

```dewy
input_field("Port" @port hidden=false lines=1 read=@read_port error=problem)
let can_save = valid("Port")
let duration = Duration.parse_human("30 days") or_throw
```

Use `input_field`, `valid(id)`, `hidden=`, `lines=`, `read=`, `error=` and `T.parse_human(text)`? `from_label` was read as enum lookup.

**Rec:** yes.

#### Q3 (c). Other widget names

```dewy
if changed("Volume") update_volume()
if committed("Name") save_name()
choice("Mode" @mode style='tabs')
slider("Volume" @volume [0.0..1.0] step=0.05 value_text=fmt'.0%')
plot(values range=[0.0..1.0] style='bars')
```

Use these widget names and the companion names and keywords below?

**Rec:** yes.

**Details:**

- `label`; choice styles `'dropdown' 'segments' 'list' 'tabs'`; slider keywords `scale='log'`, `suffix=`, `descending=`.
- `table`, `heading`, `TableSort`, `divider`; `tip=`, `shortcut=`, `enabled=`, `selected=`, `animate=`.
- `panel`, `menu_bar`, `menu`, `context_menu`, `collapsible`, `layers`, `row(wrap=)`.
- `drag=`, `ui(drop=)`, `right_clicked`, `double_clicked`, `dragged`, `ui(focus= player=)`.

#### Q4 (c). Checkbox derived state

```dewy
checkbox("Ready" checked=downloads_done)   # displays derived state
checkbox("Full screen" @fullscreen)        # lets the checkbox change it
```

Use `checkbox(title checked=expr)` for derived state? Since it was mistaken for two-way binding, a plain variable there gets the hint “to let the checkbox change it, write `@x`”.

**Rec:** yes, with the hint.

#### Other details

- The tree uses the last frame's layout; stale state cannot crash. Ids in `valid`, `changed` and `committed` are checked against the same function's tree.
- Input widgets draw: they cannot be in a `const` tree; a tree retained across frames draws them disabled. Static subtrees may be `const`.
- Frame code may do file I/O, but cannot wait on channels, tasks or timers. A game's `update` takes `dt:Duration`.
- `label(none)` is `""`. `T.parse_human` accepts programmer text too; a duration accepts “30 days” as 720 hours and rejects “1 month”. A choice with no list uses union text order.
- `scroll`, `grid`, `floating`, wrapping, table column sizing and drag and drop are least proven; there is no `no allocates` builder yet.

#### The whole design in one program

[d28-whole-design.md](proposals/ui/d28-whole-design.md) (54 lines).

Dogfooded; names read cold. Full rules: `proposals/ui/round2-with-string-shapes.md` and `proposals/integration/amendments.md`.

### D46. Compilation target names

A target name is `processor[-system][-variant]`, with only the fields the others don't imply: `x86_64-linux`, `wasm32`, `cortex_m4f`, `aarch64-ios17-sim`. A name means the same thing on every machine. The compiler's current behaviour stays the default: `x86_64-linux` is a static executable with no C library linked in, and `wasm32` is the browser. These questions settle the surface; the semantics below them are taken.

#### Q1 (a). `host` and `host_tuned` replace a bare processor

```sh
dewy build game.dewy --target host         # this machine at a portable CPU level: x86_64-linux here
dewy build game.dewy --target host_tuned   # this machine and its exact CPU: znver4-linux here
dewy build game.dewy --target x86_64       # error: x86_64 names only a processor: write x86_64-linux, or host
```

Should a bare general-purpose processor (`x86_64`, `aarch64`, `riscv64`) be an error with a fix-it, with `host` and `host_tuned` naming this machine? Your target list had `x86_64` meaning "this machine's system on that processor".

- **Rec:** yes. The same `$target` line or script then builds the same thing on a Linux desktop and a Windows laptop, and `--target host` overrides a file's `$target = 'wasm32'` for a native dev loop. Processors that imply their system (`wasm32`, `cortex_m4f`) still stand alone. **Reversible:** a bare processor could later be allowed again as shorthand.
- **Unblocks:** `$supported_targets` patterns (Q4), which need host-independent names.
- **You give up:** `--target aarch64` as shorthand for `aarch64-linux` on a Linux machine.

#### Q2 (b). The CPU level or core goes in the processor field

```dewy
$target = 'x86_64_v3-linux'     # Linux on x86-64 with AVX2, FMA and BMI2
$target = 'cortex_a76-linux'    # Raspberry Pi 5
$target = 'cortex_m4f'          # Cortex-M4 with its FPU, bare metal (STM32F4, nRF52840)
```

Should the processor field take an ISA (`x86_64`), an ISA level (`x86_64_v3`) or a core (`cortex_a76`, `cortex_m4f`)? The alternatives are a suffix (`x86_64-linux@v3`) or a separate `$target.cpu = 'v3'` setting.

- **Rec:** the processor field. Only the target and the mode come from the command line, so a level outside the name could not vary per build (`--target x86_64_v3-windows` for a tuned download). It needs no new punctuation, and embedded users name cores. A level is a refinement: `x86_64_v3-linux` matches the pattern `x86_64-linux`. No `+feature` lists; a missing case gets a core name. **Reversible:** the spelling, before release.
- **Unblocks:** tuned builds from scripts, and every microcontroller target.
- **You give up:** a short way to add one feature (`+avx512f`) to a level.

#### Q3 (b). Version floors glued to the field they qualify

```dewy
$target = 'aarch64-mac14'            # macOS 14 or later
$target = 'aarch64-android33'        # Android API level 33 or later
$target = 'x86_64-linux-glibc2.28'   # a dynamic glibc executable for glibc 2.28 or later
```

Should a version be glued to its word, as in `c89`, rather than a separate field (`aarch64-mac-14`) or a dotted one (`aarch64-mac.14`)? Versions are floors: `$supported_targets = ['aarch64-mac13']` accepts a `mac14` build, and `.os_version` reads the floor.

- **Rec:** glued. It reads like "macOS 14". A written version pins the floor even when it equals today's default, since defaults rise between releases. **Reversible.**
- **Unblocks:** Apple and Android builds that use newer APIs, and old-glibc builds.
- **You give up:** `android33` means the API level (Android 13), as Android's own tools do, not "Android 33".

#### Q4 (b). `$supported_targets` entries are patterns

```dewy
$supported_targets = ['posix' 'windows']          # desktops, phones and BSDs; not web or bare metal
$supported_targets = ['linux' 'mac' 'web']        # any CPU level, OS floor or C library
$supported_targets = ['cortex_m4f' 'cortex_m33f'] # the cores this driver's FPU code assumes
```

Should an entry be any of a name's fields (an omitted field matches anything, a refinement matches its pattern), or a family word (`posix`, `apple`, `bsd`, `mobile`, `hosted`)? Full names still work.

- **Rec:** yes. The same set is the editor's target set: a facility typed `T | unsupported` shows plainly when every accepted target has it, and using one that some target lacks is a compile error naming that target. **Reversible.**
- **Unblocks:** libraries that don't list forty names, and `| unsupported` in the editor.
- **You give up:** nothing; exact names remain for a strict list.

#### Q5 (b). Chips and boards are libraries, not target names

```dewy
$target = 'cortex_m0p'                     # the RP2040's core
import p"@lib/boards/pico.dewy" as pico    # memory map, startup code, pins
```

Should the target be the core, with the chip or board in a library, rather than chip names as targets (`rp2040`, `esp32c3`)? `--target rp2040` is an error naming the core and the board library; a board library imported by a build for another core names the `$target` line to add.

- **Rec:** libraries. A chip is a memory map, pins and a flasher; one core serves hundreds of chips, and the compiler keeps no chip table (it looks up `@lib/boards/NAME.dewy` only on the error path). **Reversible:** chip names could be added later as targets.
- **Unblocks:** a board-library layout for embedded work.
- **You give up:** TinyGo's one-flag `-target=pico`; Dewy needs the import as well.

#### Q6 (b). C for a known target is chosen by the output name

```sh
dewy build lamp.dewy --target xtensa_lx7 -o lamp.c   # C for the ESP32-S3, every target fact decided
dewy build crc.dewy --target c-posix -o crc.c         # portable C: the C compiler picks the CPU
```

Should an output name ending in `.c` mean "emit C for this target", as `.html` already picks the web page? The alternative is a `$build.emit = 'c'` setting, which the command line could not set.

- **Rec:** the output name. A processor with no native backend yet (Xtensa) builds only as C, and its error gives this fix-it. `c`, `c89` and `c-posix` stay targets for C whose CPU is chosen later. **Reversible.**
- **Unblocks:** ESP32 and ESP32-S3, and console ports through their SDKs' C compilers.
- **You give up:** setting C output in the file itself.

#### Q7 (c). New target words and members

```dewy
$target = 'wasm32-wasi'                                   # a WASI command-line tool
$target = 'aarch64-ios17-sim'                             # the iOS Simulator, iOS 17 floor
if $target.posix and 'avx2' in? $target.features { ... }
if $target.os =? 'mac' and $target.os_version >=? 14 { ... }
```

Use these names?

- Whole names: `host`, `host_tuned`.
- Words in a name: `web`, `wasi`, `wasi2`, `uefi`, `ios`, `android`, `freebsd`, `openbsd`, `netbsd`, `musl`, `glibc`, `sim`; levels `x86_64_v2/v3/v4`; cores such as `cortex_a76`, `cortex_m0p`, `cortex_m4f`, `cortex_m7d`, `riscv32_imc`, `xtensa_lx7`; GPU `spirv`, `metal`, `ptx_sm80`, `amdgpu_gfx1100`, `wgsl`.
- Members: `$target.cpu`, `.features`, `.os_version`, `.libc`, `.simulator`, `.posix`, `.apple`, `.bsd`, `.mobile`, `.hosted`, `.pointer_bits`, `.endian`, `.gpu_apis`.

- **Rec:** yes. Kept from today: `aarch64` (`arm64` gets a fix-it), `mac` (`macos` gets one), `c-posix`, `c89`, `wasm32`. **Reversible:** names are easy to change before release.
- **Cold-read:** three fresh readers read every name correctly after two renames: `native` (read as "native code" or left unclear) became `host_tuned`, and `$target.gpu` (read as "is this a GPU build?") became `.gpu_apis`. Readers assumed `x86_64-linux` links glibc; it doesn't, and a static executable runs on every distribution.

#### Other details

- **Grammar.** `-` between fields, `_` inside one, a dot only inside a version. Fields go processor, system, variants; out of order is an error with the canonical spelling.
- **Omitted fields.** A system is omitted only when the processor implies it: `wasm32` → `web`, microcontroller cores → `freestanding`, GPU words → their API, `c` → standard C only. Writing an implied field (`wasm32-web`, `cortex_m4f-freestanding`) is an error with a fix-it.
- **Baselines.** `x86_64` is x86-64-v1, as today; vectorized loops already pick AVX2 at run time. `aarch64` is ARMv8.0; `aarch64-mac` implies `apple_m1`. Floors: macOS 11, iOS 15, Android API 24, Windows 10, glibc 2.28, Linux kernel 4.4.
- **Linux and C.** `x86_64-linux` is static, with no C library linked in; a `$extern` library loads at its first call through the system's glibc loader, as today. `-musl` links musl statically so static C archives can be linked; `-glibc` makes an ordinary dynamic glibc executable. A C library that fails to load names those two variants. Other systems' C libraries are their system API and are never named.
- **wasm.** `wasm32` is the browser, and its `.os` becomes `'web'` (it was `'none'`). `wasm32-wasi` is WASI preview 1, permanently; `wasm32-wasi2` is 0.2; `wasm32-freestanding` imports only the program's `$extern`s; `wasm64` is the browser with memory64.
- **`c`.** `c` is portable C11 with only the standard library (`.os` `'none'`); `c89`, `c99`, `c23` pick the dialect; `c-posix`, `c-linux`, `c-windows`, `c-freestanding` add a system. On these, `.pointer_bits` and `.endian` are `none`.
- **GPU.** GPU functions belong to the host program and use the APIs in `$target.gpu_apis`. Only a kernel-only build names a GPU target; `amdgpu` alone is an error, since each chip is its own ISA.
- **Members.** `.arch` is the ISA family (`'arm'` for `armv7` and the Cortex-M cores); `.cpu` is the processor word as resolved; `.libc` is `'none'`, `'glibc'`, `'musl'` or `'system'`; `.gpu_apis` is the system's GPU APIs. Conditions fold on bare boolean members, numeric comparisons with literals, `'x' in? $target.features`, and `=? none`.
- **Whole-name tests.** In a folded condition, `$target =? 'NAME'` is an error with a fix-it to the member test, since it would silently miss refinements (`x86_64_v3-linux` is not `=? 'x86_64-linux'`). `$target` as text is for messages.
- **`| unsupported`.** A platform facility is `T | unsupported` until the target is known. Using it on a target without it is a compile error naming the target and the deciding fact; using it is the requirement, so there is no `require`. The editor's set is the module's `$supported_targets`, else the main file's `$target`, else this machine. `dewy check` checks once per pattern.
- **Removed.** `riscv64-windows` (no such platform).

#### Catalog

| Name | What it is |
|---|---|
| `host`, `host_tuned` | this machine; with its exact CPU |
| `x86_64-linux` | Linux PC or server: static, kernel ABI, C loaded at run time |
| `x86_64_v3-linux` | the same with AVX2, FMA, BMI2 |
| `znver2-linux` | Steam Deck, tuned |
| `x86_64-linux-musl` | static with musl (Alpine, scratch images linking C archives) |
| `x86_64-linux-glibc`, `x86_64-linux-glibc2.17` | dynamic glibc executable; for older distros |
| `aarch64-linux` | 64-bit ARM Linux: Raspberry Pi 3/4/5 64-bit, Graviton, Ampere |
| `cortex_a53-linux`, `cortex_a72-linux`, `cortex_a76-linux` | Raspberry Pi 3, 4, 5, tuned |
| `neoverse_n1-linux` | Graviton 2, Ampere Altra |
| `aarch64-linux-musl` | Alpine on ARM |
| `armv7-linux`, `armv6-linux` | 32-bit Raspberry Pi OS (Pi 2/3/4; Zero and 1) |
| `riscv64-linux`, `riscv64_rva23-linux` | RISC-V boards; with vectors |
| `x86_64-windows`, `aarch64-windows`, `x86-windows` | Windows x64, on ARM, 32-bit |
| `aarch64-mac`, `aarch64-mac14`, `x86_64-mac` | Apple silicon Mac; macOS 14 floor; Intel Mac |
| `aarch64-ios`, `aarch64-ios17` | iPhone and iPad; iOS 17 floor |
| `aarch64-ios-sim`, `x86_64-ios-sim` | iOS Simulator on Apple silicon; on Intel |
| `aarch64-android`, `aarch64-android33`, `x86_64-android` | Android phone; API 33 floor; emulator and ChromeOS |
| `x86_64-freebsd`, `aarch64-freebsd`, `x86_64-openbsd`, `x86_64-netbsd` | the BSDs |
| `wasm32`, `wasm64` | browser; with memory64 |
| `wasm32-wasi`, `wasm32-wasi2`, `wasm32-freestanding` | WASI preview 1; WASI 0.2; bare module |
| `cortex_m0p` | RP2040, STM32G0 |
| `cortex_m3` | STM32F1 |
| `cortex_m4f` | STM32F4, nRF52840 |
| `cortex_m7d` | STM32H7, Teensy 4 |
| `cortex_m33f` | RP2350 (Arm cores), nRF5340 |
| `riscv32_imc`, `riscv32_imac` | ESP32-C3; ESP32-C6 and RP2350 (RISC-V cores) |
| `xtensa_lx6`, `xtensa_lx7` | ESP32; ESP32-S3 (C output) |
| `x86_64-freestanding`, `aarch64-freestanding`, `riscv64-freestanding` | kernels and bare metal |
| `x86_64-uefi`, `aarch64-uefi` | UEFI applications |
| `spirv`, `metal`, `ptx_sm80`, `amdgpu_gfx1100`, `wgsl` | kernel-only GPU builds |
| `c`, `c89`, `c-posix`, `c-linux`, `c-windows`, `c-freestanding` | C whose CPU a C compiler picks later |

#### The whole design in one program

[d46-whole-design.md](proposals/targets/d46-whole-design.md) (33 lines).

Dogfooded (13 programs; three criteria at 4, all run-time features next to naming: CPU dispatch, C loading on musl, OS availability). Names cold-read. Full rules: [proposals/targets/round1.md](proposals/targets/round1.md).

---

### D48. Command-line arguments: text readers, subcommands and cross-argument rules

`import argparse` reads `main`'s `argv` into a typed record (landed 2026-11-27, provisional where these questions say). Each value is read by its type's text reader `T(text)`, so `level=10` for an `int64<n => 1 <=? n and n <=? 9>` is a usage error and the field keeps its refinement. These questions settle the readers it rests on, and add what every comparable library has and Dewy's lacks: subcommands, environment fallbacks, rules across arguments and a name for the parsed record. The error name is D11 Q5's `ValidationError`, and a user type's reader is D11 Q3.

#### Q2 (b). Subcommands

```dewy
main = (argv:array<string>) => argparse.dispatch(argv about="a to-do list" [
    add = argparse.Subcommand(AddArgs @add help="add an item")
    list = argparse.Subcommand(ListArgs @list_items help="show the items")
])
# todo add "buy milk" priority=1      todo list --all      todo --help      todo add --help
```

Add subcommands as a record of `argparse.Subcommand(Spec @handler help=…)` run by `argparse.dispatch`? The first word picks the field by name, the rest is read with that spec and handed to the handler, and `dispatch` returns the handler's result. Shared options are a spec joined with `&` (`AddArgs:type = Common & [...]`). An option every command has may also come before the word, and a `Subcommand` given a table instead of a spec nests (`git remote add`).

- **Rec:** yes. Without it, tools with modes fake them with a `mode` positional and one spec that accepts every option in every mode: `backup list --dry-run` is silently ignored. **Reversible:** yes.
- **Unblocks:** tools with modes (backup, package managers, to-do lists, anything git-shaped).
- **Considered:** `argparse.parse(AddArgs | ListArgs argv)` matched by type, which needs the result to record its spec; the table reads like a spec.

#### Q3 (b). Environment fallbacks

```dewy
port = argparse.Named<Port>(default=8000 env="PORT" help="the port to listen on")
# port=9000 on the command line, else $PORT, else 8000; PORT=abc is "PORT=abc: must be a whole number"
```

Add `env="NAME"` to `Named` and `Positional`: the command line wins, then the variable, read and checked by the same reader, then the default; help shows "(default 8000, env PORT)"?

- **Rec:** yes; it is clap's `env` and click's `envvar`. By hand, `int64(env("PORT") ?? "") ?? 8000` ignores a bad value silently. **Reversible:** yes.

#### Q4 (b). One rule across arguments: `check=`

```dewy
conflicts = (a:argparse.Parsed<Args>):>string | none =>
    if a.in_place and a.out is? Path "out= and --in-place both say where to write; give one" else none
let args = argparse.parse(Args argv check=@conflicts)   # a message is a usage error: shown with the usage, exit 2
```

Add `check=` to `parse`, `try`, `dispatch` and `Subcommand`, called after every field is read? It has the same name and shape as D11 Q2's `check=`. It replaces declarative groups (mutually exclusive, requires, at least one of): the rule is ordinary code, and its message says what's wrong.

- **Rec:** yes. **Reversible:** yes.
- **You give up:** help listing the exclusions by itself.

#### Q5 (b). A name for the parsed record

```dewy
download = (url:string args:argparse.Parsed<Args>):>Path | HttpError => …   # args.jobs, args.out, …
```

Add `argparse.Parsed<Spec>`, the record type `parse` gives for a spec? Today it has no name, so a helper repeats every field's type or is generic, and `match argparse.try(…) { … args => … }` warns about the bare name.

- **Rec:** yes. The name was tested cold with Q7.
- **Evidence (2026-12-14):** a later sweep's todo program wrote a generic `parse_as = <S>(spec:S …)` helper and couldn't write its result type, because the parsed record isn't `S`; it dropped the annotation. It arrived at the same `argparse.Parsed<S>` independently.

#### Q6 (b). A list in one word, when its author allows it

```dewy
columns = argparse.Named<array<int64>>(separator="," help="the columns, from 1")
# csvcut data.csv columns=1,3        (columns=1 columns=3 still works)
```

Add `separator=","` to array fields, off by default because only the author knows its values can't contain the separator?

- **Rec:** yes; it is clap's `value_delimiter`. Bracketed Dewy lists (`only=[lex parse]`) don't work unquoted: the shell splits them, and zsh rejects the brackets. **Reversible:** yes.

#### Q7 (c). Names

```dewy
printl(Small.type_text)     # int64<value => 0 <? value and value <=? 16>   (Small.name is Small)
printl(Mode.type_text)      # 'tokens' | 'ast'
```

Use `T.type_text` (replacing the provisional `T.spelling`), `argparse.dispatch`, `argparse.Subcommand`, `env=`, `check=`, `argparse.Parsed` and `separator=`?

- **Rec:** yes; all read correctly cold. `spelling` failed: one reader took it as the alias name, and another hedged. `source_name`, `full_name` and `argparse.Result` (read as success-or-error) also failed. `run`/`Command`, `validate=`, `from_env=`, `Values` and `split=` passed as alternatives. **Reversible:** yes.

#### Taken

- An anonymous spec (`let spec = [source = … dest = …]`) with two or more positionals is a compile error. Its fields are in name order, so as landed `cp s d` read `dest=s source=d` without a word. The error says to declare it as a type.
- `--ignore-case` names `ignore_case`; `--name=value` is accepted beside `name=value`; a valued argument given twice is an error; `-h` is reserved; an array positional takes the words later positionals don't need (`cp SRC... DEST`).
- Flags combine (`-in`). `Flag(default=true)` is turned off by `--no-color`, which is what cold readers expected. `version=` adds `--version`.
- Fixes found by running the programs: a flag with its own short no longer blocks another's first letter (`-i` was missing beside `invert` with `short='v'`); `--max-count 1` says "max_count takes a value: max_count=1"; an unknown name suggests the nearest; a refined integer's message and help give its range in words ("1 to 16") instead of the type text.

#### The whole design in programs

[d48-whole-design.md](proposals/argparse/d48-whole-design.md) (39 lines).

Dogfooded (12 programs; 4.08 as landed, 4.98 with these answers; the one 4 left is inherent: a spec holds descriptors, so its parsed record needs the second name `Parsed<…>` that clap's and Swift's derived structs don't). Names tested cold (three rounds, three readers each). Full rules, what was found by running the library, and what isn't proposed (`--name value`, `-vvv`, Dewy literals as values, completions): [proposals/argparse/round1.md](proposals/argparse/round1.md).

### D49. Newcomer friction: `end` fields, one-assignment arms

Three first attempts that are compile errors today, each following from a decided rule or a keyword. Answering yes makes each one work as written; nothing that compiles today changes meaning.

#### Q1 (a). `end` and `new` as field names

```dewy
Event:type = [title:string start:int end:int]
let day = from_json<array<Event>>(export)          # {"title":"standup","start":540,"end":555}
printl(day[0].end - day[0].start)
Change:type = [key:string old:string? new:string?]
```

Let a data field be named `end` or `new`: `s.end`, `Event[start=1 end=2]`, `Event(end=2)`, `from_json` keys and `[end as stop] = s` all work. Both stay reserved everywhere else: variables, functions, parameters, methods, loop and pattern bindings, import aliases. Inside the type's own methods, a bare `end` outside brackets is the field (`width = () => end - start`), and inside brackets it is a compile error naming both meanings, with the fix `let stop = end`. This narrows the 2026-10-21 reservation, which LANGUAGE.md extends to fields.

- **Rec:** yes. Today a JSON object with an `"end"` key (calendar events, LSP ranges) can't be read into a typed record at all, and the library's regex `Match.end` is a field no user type can have. **Reversible:** yes.
- **You give up:** in such a type's methods, `xs[end]` needs `xs.length - 1` or a hoisted field.
- **Evidence (2026-12-08):** a text-processing program reached for `end` as a local name (a slice's end) and hit the reservation; Q1 keeps locals reserved, so it wrote `stop`.
- **Evidence (2026-12-10):** of 30 programs by a newcomer who had read only LANGUAGE.md, one first failed on a parameter named `end` and one on a local named `new`. Q1 wouldn't have helped either.

#### Q2 (a). A `=>` body that is one assignment

```dewy
match level { "INFO" => infos += 1  "WARN" => warns += 1  _ => skipped += 1 }
visit_all(cfg (s h $capture @targets) => targets += 1)
```

Read `p => t op= v` as `p => (t op= v)`? Assignment stays below `=>` in the table. The parser moves an assignment whose target is a function (never assignable) into that function's body. Two statements still take braces. Method rows already accept `grow = (by:int) => stop += by` today, while a match arm and a lambda don't.

- **Rec:** yes.
- **Evidence (2026-12-15):** a sweep of seven programs (847 lines) hit it three times (`'jmp' => pc = ins.arg`, `_ => n += 1`), its most repeated spelling error.

#### Q4 (a). `from` as an ordinary name

```dewy
transfer = (from:string to:string cents:int) => ...
Message:type = [from:string to:string body:string]
let inbox = from_json<array<Message>>(export)      # {"from":"ada","to":"bob","body":"hi"}
```

Let `from` name a variable, parameter or field, keeping its meaning only in an import (`from p"lib.dewy" import f`). Today it's a keyword everywhere, though `to` is free, so mail and transfers need another name, and JSON with a `"from"` key can't be read into a typed record.

- **Rec:** yes. Two of the same 30 newcomer programs failed on it first. **Reversible:** yes. **Not dogfooded** beyond that sweep.

#### Taken and not asked

- A callback accepts what a call accepts. `xs.sorted(key=(r:int) => -r)` on `array<int64>` is accepted and converted on entry, because LANGUAGE.md already makes parameters contravariant and a direct call already converts `int64` to `int`.
- `loop x in a ?? b` keeps its parentheses: your 2026-10-23 rule ("no local precedence exception" for `loop c in s as …`) covers it, and the diagnostic gives the fix.

#### The two together (with bare literal arms, decided)

```dewy
Token:type = [kind:string start:int end:int]           # Q1

tokenize = (src:string):>array<Token> | string => {
    let tokens:array<Token> = []
    let i = 0
    loop i <? src.length {
        let start = i
        let c = src[i]
        match c {
            " " => i += 1                                # Q2
            "+" | "-" | "*" | "/" => { tokens.push(Token["op" start i + 1]) i += 1 }
            "(" | ")" => { tokens.push(Token["paren" start i + 1]) i += 1 }
            _ => {
                if not ("0" <=? c <=? "9") return "unexpected '{c}' at column {start + 1}"
                loop i <? src.length and "0" <=? src[i] <=? "9" { i += 1 }
                tokens.push(Token["number" start i])
            }
        }
    }
    tokens
}
```

Dogfooded (13 programs; 3.38 today, 4.85 with these answers; the two 4s left are inherent: `end` in a method's brackets, and the decided loop parentheses). Names tested cold (one round, three readers). Rules, cold-read table and what was found outside this item: [proposals/friction/round1.md](proposals/friction/round1.md).

---

## P3: lower stakes

### D29. Dates: weekday names, dates from numbers, stepping (all reversible)

Weekdays have names, dates can be built from numbers, and discrete ranges step by days or another calendar unit.

#### Q1 (c). Date and stepping names

```dewy
let d = date(2026 11 10)
let weekday:Weekday = d.weekday
let t = time_of_day(9 30 second=0)
let friday = d.next('friday'); let zoned_friday = z.next('friday')
let second = d.nth_weekday_of_month(2 'tuesday')
let anniversary = born.next_anniversary(after=d)
let week = d.floor(1week); let first = days_of_week[0]
loop day in [d..d + 1month).step(1day) printl(day)
```

Use `Weekday` and its seven members, `iso_weekday`, `next`, `nth_weekday_of_month`, `next_anniversary(after=)`, `floor`, `step`, `days_of_week`, `date(year month day)` and `time_of_day(hour minute second=0)`? `weekdays` was read as Monday to Friday.

**Rec:** yes. **Reversible:** yes.

#### The whole design in one program

```dewy
$program.time_zone = 'Europe/London'

const long_day = fmt'weekday day month_name'
const short_day = fmt'weekday_short'
let d = date(2026 11 10)                               # constants are checked: date(2026 2 30) is a compile error
let born = date"2000-02-29"
printl(d.weekday =? 'tuesday')                         # true; `d.weekday =? 2` is a compile error
printl'{d.iso_weekday} {d.next('friday')} {d.nth_weekday_of_month(2 'tuesday')}'   # 2 2026-11-13 2026-11-10
printl(born.next_anniversary(after=d))                 # 2027-03-01, the same leap-day rule as `age`
printl'{d.add(1month overflow='next')} {age(born on=d leap_day='february_28')}'
printl'{d.floor(1month)} {long_day(d)} {days_of_week[0]}'   # 2026-11-01 Tuesday 10 November monday
let week = d.floor(1week)
loop day in [week..week + 1week) printl(short_day(day))     # Mon … Sun
loop first in [date"2026-01-01"..date"2027-01-01").step(1month) printl(first)   # the 1st of each month
loop n in [0..10).step(2) printl(n)                    # also integers: the same as [0,2..10)
let lesson = zoned"2026-09-08T09:00[America/New_York]"
printl(lesson.next('friday'))                          # 2026-09-11T09:00-04:00: the time and zone are kept
```

Dogfooded; names read cold. Full rules: `proposals/time/units-and-format-round1.md` and `proposals/integration/amendments.md`.

### D30. Function types without the outer parentheses

Bare function types shorten annotations, but make labeled parameters ambiguous between lambdas and types.

```dewy
apply = (f:int:>int x:int):>int => f(x)              # bare: parses and runs
g = (x:int64:>int64) => x(1)                         # a parameter x of type int64:>int64
let h:(x:int64:>int64) = (v:int64):>int64 => v+1     # a function type with labeled parameter x:int64
```

Allow function types without their outer parentheses? The bare form also fails in lambda results and after `is?`; `f:int:>int?` can only mean an optional result, while the built `f:(int:>int)` is unambiguous.

**Rec:** leave bare off. Today it gets the hint "a function type takes parentheses here". **Reversible:** yes.

### D31. Time spellings: zoned defaults, rounding, ranges, compact instants, one prefix (all reversible)

A clock change can skip a local time (a gap) or repeat one (a fold). Zoned arithmetic has default policies for both; ranges name their bounds, and strict calls return failures as values. Rounding keeps your per-type defaults.

**Decided by you (2026-11-07):** `rounding=` replaces `ties=` on numeric and time rounding, `quantize` and `fmt`; `select` uses `priority=` (batch 8).

#### Q1 (a). Default gap and fold policies

```dewy
let meet = zoned"2026-10-31T01:30[America/New_York]"
let next = meet + 1day                    # fold: take the earlier time
let strict = meet.add(1day gap='reject' fold='reject')   # failures as values
```

Use default policies that move gaps forward and choose the earlier time in a fold, replacing “never guesses”? A literal hitting either warns; explicit rejecting policies remain one argument away.

**Rec:** yes. **Reversible:** yes.

#### Q2 (a). Program time-zone settings

```dewy
$program.time_zone = 'America/New_York'
$program.time_zone_rules = 'urgent.bin'
# Alternative rules: $program.time_zone_source = 'host'

main = () => printl(today)   # header applies when this file is the entry
```

Replace `$time.zone`, `$time.rules` and `$time.zone_source` with these `$program.*` names under your entry-point rule? They belong in the entry header or inside a file's `main` that runs as entry; elsewhere they are compile errors naming both allowed places.

**Rec:** yes. **Reversible:** yes.

**Details:**

- This narrows D15a: a main file with no zone no longer leaves libraries and scopes free to choose the program's zone. A library may set its own test `main`'s zone, or pass `zone=` / call `t.in_zone(z)` for a particular zone.
- Your D4 Q7 answer (batch 9) lets any function set a zone at the top of its body, for its calls and tasks (a per-user zone, say). With it, the entry-only rule here applies only to the file header; a library's own header can't set the program's zone.

#### Q4 (c). Range bound names

```dewy
let r = [date"2026-01-01"..date"2026-02-01")
printl'{r.start} {r.end} {r.includes_start} {r.includes_end}'
# arrays keep .first / .last: actual members, rather than bounds
```

Replace `Range<T>`'s `.first`, `.last` and inclusion names with `.start`, `.end`, `.includes_start` and `.includes_end`? A half-open range's upper bound is not a member.

**Rec:** yes. **Reversible:** yes.

#### Q5 (b). Compact instants through a value parameter

```dewy
let t = instant"2026-01-01T00:00:00.5Z"
let compact = convert<Instant<width=64>>(t)   # Instant<width=64> | OutOfRange
```

Use `Instant<width=64>` as an ordinary value parameter whose alias body is computed while compiling? This general facility also serves `uint<bits>` families.

**Rec:** yes; the fallback is a separate type, `CompactInstant`. **Reversible:** yes.

#### Q6 (a). One prefix for failures as values

```dewy
let day = strict_today
let sum = t.strict_add(1day)
let zoned = t.strict_in_zone(zone"Asia/Tokyo")
# alternative shared prefix: try_today / try_add / try_in_zone
```

Keep `strict_` for the same call with its failures as values, switch to `try_`, or name each function separately? `strict_today` is your earlier choice; no prefix reads well on every function.

**Rec:** keep `strict_`, unless you prefer `try_`. **Reversible:** yes.

**Details:**

- The family is `strict_today`, `strict_add`, `strict_in_zone`, `strict_elapsed`, `strict_zone` and `$time.only_strict_today`; it pairs with `$time.strict`.
- `strict_add` was read as overflow checking; `strict_in_zone` as “strictly inside a zone”. `checked_add` read correctly, but `checked_today` sounded like “something was checked today”. `try_today` read no better; `try_` can suggest an optional or boolean result rather than a failure value.
- One prefix makes the careful twin discoverable. Hovers and fix-its state the strict call's result type.

#### Q7 (c). Time operation and policy names

```dewy
let bucket = t.floor(1minute); let ceiling = t.ceil(1minute)
let rounded = t.round(1s rounding='nearest_even')
let meeting = z.at(time_of_day"09:00")
let local_meeting = d.at(time_of_day"09:00")
let l = local"2026-11-01T01:30"
let later = l.in_zone(zone"America/New_York" fold='later')
```

Use `floor`, `ceil`, `round`, `at`, `time_of_day`, `local`, `fold='later'`, `$time.no_assumed_zone`, the `$time.no_assumed_*` family and `$time.no_dropped_zone`? `strict_elapsed` and `strict_zone` follow Q6.

**Rec:** yes. **Reversible:** yes.

#### Other details

- Rounding modes are `nearest_away`, `nearest_even`, `nearest_toward_zero`, `nearest_up`, `nearest_down`, `floor`, `ceil`, `toward_zero`, `away_from_zero`. Exact values round half away from zero; floats half to even.
- Range emptiness requires declared discreteness (`next_up`) or density (`$no_next_value`); otherwise `is_empty` is an error. `$no_next_value` and `$no_successor` both read weakly as permission to take an unproven next value; the former remains the library-author name.
- `in_zone` is total. Integer multiples of on-grid ticks stay on-grid, and proven-nonzero division gives plain values. Readers give `T | ValidationError`; strict tags name strict functions rather than change result types.

#### The whole design in programs

```dewy
$program.time_zone = 'America/New_York'                    # program settings: entry header, or inside entry main
$program.time_zone_rules = 'urgent.bin'                    # a rule pack beside the entry file

Box:type = <T=int64>[v:T]                                  # bare Box means Box<int64>
let b:Box = Box[1]
let meet = zoned"2026-10-31T09:00[America/New_York]"
printl(meet + 1day)                                        # a ZonedDateTime: a gap moves forward, a fold takes the earlier
printl(meet.add(1day gap='reject' fold='reject'))          # ZonedDateTime | Gap | Ambiguous, when you ask
printl(meet.at(time_of_day"09:00"))
let t = instant"2026-01-01T00:00:00.5Z"
printl'{t.floor(1s)} {t.round(1s)} {t.round(1s rounding='nearest_even')} {quantize(t rounding='floor' tick=1s)}'   # …:00Z …:01Z …:00Z
printl'{round(2.5)} {round(2.5 rounding='nearest_even')} {round(2.7 rounding='toward_zero')}'   # 3 2 2
printl(convert<Instant<width=64>>(t))                      # Instant<width=64> | OutOfRange; errors print the type as written
printl(t.strict_in_zone(zone"Asia/Tokyo"))                 # ZonedDateTime | OutsideCoverage
let r = [date"2026-01-01"..date"2026-02-01")
printl'{r.start} {r.end} {r.includes_start} {r.includes_end} {(date"2026-01-01"..date"2026-01-02").is_empty}'   # … true
let l = local"2026-11-01T01:30"
printl(l.in_zone(zone"America/New_York" fold='later'))
```

```dewy
# meetings.dewy: a library; `dewy meetings.dewy` runs this main, and importing the file never does
next_meeting = (after:Instant):>ZonedDateTime => (after.in_zone(zone"Asia/Tokyo") + 1day).at(time_of_day"09:00")
main = () => {
    $program.time_zone = 'Asia/Tokyo'      # applies only when this file is the entry
    printl(next_meeting(now.nominal))
}
```

Dogfooded; names read cold, with the prefix limits above. Full rules: `proposals/time/units-and-format-round1.md` and `proposals/integration/amendments.md`.

### D32. Unicode-licensed time zone data in the repository

The rule pack maps Windows zone names to IANA names using Unicode's CLDR table. Keeping it requires Unicode's copyright and permission notice alongside the data; the project currently uses Apache-2.0 WITH LLVM-exception with no NOTICE file.

```dewy
$program.time_zone = 'system'   # Windows: use the mapping, or warn and fall back to UTC

main = () => printl(today)
```

Keep the table and add Unicode's notice beside it (a), or drop the table (b)? Without it, Windows programs must explicitly choose an IANA zone through the program setting or `TZ` to avoid the UTC fallback.

**Rec:** (a). Windows machines report only their Windows name, so without the table every Windows program needs a setting. **Reversible:** yes.

### D33. A type alias that names itself in a self-length refinement

A self-length refinement constrains array elements using that array's length. Naming it with an alias lets functions return it directly.

#### Q1 (b). An alias that refers to its own length

```dewy
Parents:type = array<int64<(<? Parents.length)>>
make_parents = (n:int64<(>? 0)>):>Parents => {   # named result type
    let p:Parents = [0]
    loop p.length <? n { p.push(p.length) }
    p
}
```

Allow an alias to name itself in a self-length refinement? This is the first such self-reference; every other alias self-reference stays an error, and the existing workaround is an output parameter or a record field.

**Rec:** add it when returning these arrays matters. **Reversible:** yes.

Dogfooded. Full rules: `proposals/time/units-and-format-round1.md`.

### D34. A temperature difference type, and readings as numbers

A temperature reading and a temperature difference are distinct types. A reading exposes its number on a chosen scale; comparing readings requires a difference as the tolerance.

#### Q1 (c). Temperature and thermal resistance names

```dewy
let rise:TemperatureDifference = 70°F - 30°F
let wall:ThermalResistance = 25.0r_value_us
let metric = wall as r_value_si
let room:Temperature = 21.4°C
let bare = room.value_in(°C)   # 21.4, without the unit
```

Add `TemperatureDifference` and `q.value_in(unit)`, and replace `RValue`, `R`, `RSI` with `ThermalResistance`, `r_value_us`, `r_value_si`? The old names failed the cold read.

**Rec:** yes. **Reversible:** yes.

#### The whole design in one program

```dewy
from units import ft, °F, °C, K, BTU, r_value_us, Area, ThermalResistance, TemperatureDifference, Temperature
heat_loss = (area:Area rise:TemperatureDifference r:ThermalResistance) => area*rise/r
const wall = 25.0r_value_us
let rise = 70°F - 30°F                                      # a TemperatureDifference
printl'{fmt'.1f'(heat_loss(8ft*40ft rise wall) as BTU/hour)}'   # 512.0BTU/hour
printl(rise as °C)                                          # 22.(2)°C
let room:Temperature = 21.4°C
let before:Temperature = 21.1°C
printl'{fmt'.1f'(room.value_in(°C))} {fmt'.1f'(room.value_in(°F))}'   # 21.4 70.5: the bare reading on that scale
printl(room.is_close(before abs=0.5K))                      # true: a reading's tolerance is a difference
printl(heat_loss(8ft*40ft 70°F wall))                       # compile error: 70°F is a reading; a difference is `70°F - 30°F` or `20K`
printl(room / 1°C)                                          # compile error: dividing a reading scales it; for its number write room.value_in(°C)
```

Dogfooded; names read cold. Full rules: `proposals/time/units-and-format-round1.md` and `proposals/integration/amendments.md`.

**Evidence (2026-12-08):** a sweep of 10 engineering programs found today's inference of a temperature binding from its literal silently turning a reading into a difference inside compound products (`let indoor = 70.0°F` then `area * indoor / 20.0R`). As a stopgap the inference is being limited to plain scalar `*` and `/`, with an error where it would be ambiguous; the reading/difference split here removes the guess.


### D35. `in_zone` on a zoned time, and a total `in_zone`

`in_zone` shows the same moment in another zone and always returns a value. Its strict twin reports when the answer extends beyond the zone's recorded transitions.

#### Q1 (c). Zone conversion names

```dewy
let slot = zoned"2026-11-01T09:00[America/New_York]"
let berlin = slot.in_zone(zone"Europe/Berlin")          # ZonedDateTime
let checked = slot.nominal.strict_in_zone(zone"Asia/Tokyo")   # may be OutsideCoverage
```

Add `zoned_time.in_zone(zone)` and `strict_in_zone`, with the strict prefix following D31 Q6?

**Rec:** add both. **Reversible:** yes.

**Details:** `in_zone` uses the TZif footer rule forward and local mean time backward; `$time.no_assumed_extrapolation` requires the strict call.

#### The whole design in one program

```dewy
$program.time_zone = 'America/New_York'

const where = fmt'weekday_short hour:minute zone'
let slot = zoned("2026-11-01T09:00" zone=zone"America/New_York")   # constant text: folds to a value
let berlin = slot.in_zone(zone"Europe/Berlin")             # a ZonedDateTime
printl(where(berlin))                                      # Sun 15:00 Europe/Berlin
printl(slot.nominal.strict_in_zone(zone"Asia/Tokyo"))      # ZonedDateTime | OutsideCoverage, for the strict
```

Dogfooded; names read cold. Full rules: `proposals/time/units-and-format-round1.md`.

### D36. Unit dimensions and the missing common units

The units library names common dimensions and units. Quantities keep their written unit and read back from printed text; `Quantity` and `Unit` handle dimensions learned only at run time.

#### Q1 (c). Dimension, unit and run-time names

```dewy
let used:Energy = 1392kWh
let cap:DataSize = 512MiB
let q = Quantity("5.5lb") or_throw
let u = Unit("kg") or_throw
let converted = q.to(u)   # Quantity | DimensionMismatch
printl(q.dimension)
```

Use the dimension, unit and run-time names below? `DataSize` replaces `Information`, which sounded like a log message; `stick_butter_us` read weakly and has `butter_stick_us` as an alternative.

**Rec:** yes. **Reversible:** yes.

**Details:**

- Dimensions: `Area Volume Speed Acceleration Force Energy Power Pressure ThermalResistance DataSize Frequency Charge Voltage Resistance Density Torque`.
- Units: `lb oz stone short_ton long_ton tonne nmi acre hectare ha gallon_us gallon_uk quart_us pint_us pint_uk fl_oz_us cup_us tbsp_us tsp_us tbsp tsp stick_butter_us mph knot kPa MPa hPa bar mbar atm psi mmHg inHg Wh MWh GWh cal kcal eV therm hp lbf standard_gravity C Ah mAh rpm bit B byte kB MB GB TB KiB MiB GiB TiB kbit Mbit Gbit`.
- Run time: `Quantity(text)`, `Unit(text)`, `q.to(u)`, `.dimension`, `DimensionMismatch`.

#### Other details

- Bare dimensions default to `float64`; `Area<rational>` stays exact, and exact arguments round once into float parameters. `B = 8bit`, `MB` is 10⁶ bytes and `MiB` is 2²⁰ bytes.
- SI prefixes are generated for SI units. Nothing prints an unwritable unit: `10min` is an error pointing to `10minute`. Dimension readers accept text; JSON writes quantities as printed text. The run-time unit table links only when used.
- Money is outside this round: until user-declared base dimensions, it is exact `rational` and mixed currencies are not caught.

#### The whole design in one program

```dewy
from units import kW, kWh, kg, lb, psi, kPa, mph, km, MB, MiB, tbsp_us, mL, Power, Energy, Mass, DataSize
Appliance:type = [name:string power:Power]                   # float64 power, any unit of power
let kettle = Appliance["kettle" 2.2kW]
let used:Energy = 1392kWh
printl'{kettle.name} {used} {fmt'.1f'(150lb as kg)} {fmt'.0f'(32psi as kPa)} {fmt'.1f'(60mph as km/hour)}'   # kettle 1392kWh 68.0kg 221kPa 96.6km/hour
let cap:DataSize = 512MiB                                    # 2^20 bytes each; 512MB is 10^6 each
printl'{cap} {fmt'.0f'(3tbsp_us as mL)} {label(1.5tbsp_us)} {cap.value_in(MB)}'   # 512MiB 44mL 1 ½ tablespoons 536.870912
printl(Mass("250g") ?? 0kg)                                  # 250g: what prints reads back
main = () => {
    let q = Quantity(input("quantity? ") or_throw) or_throw  # any dimension: "5.5lb", "72°F", "1.5GiB"
    let u = Unit(input("to? ") or_throw) or_throw            # a unit by its written name
    printl(q.to(u) ?? "can't convert {q.dimension} to {u.dimension}")   # Quantity | DimensionMismatch
}
```

Dogfooded; names read cold. Full rules: `proposals/time/units-and-format-round1.md` and `proposals/integration/amendments.md`.

**Evidence (2026-12-08):** a sweep of 10 engineering programs reached for `Ω`/`ohm`, `kΩ`, `mA`, `kPa`, `psi`, `lb`, `oz`, `cup`, `tbsp`, `tsp`, `gal` and `AU`; most are in Q1's list, while `Ω`/`ohm`, `mA` and `AU` aren't. The printer also produced units that can't be written back (`Ω`, `kPa`, `mW`, `h`, `min`); that is being fixed to print only writable names, as the Details require.


### D37. `fmt` patterns for dates, times, durations and units

`fmt` checks word-based date and time patterns while compiling. Number patterns keep units, and readers accept the same patterns and the text they write.

#### Q1 (b). Compact pattern spellings

```dewy
let sent = instant"2026-11-08T02:05:00Z"
printl(fmt'iso_basic'(sent))                 # 20261108T020500Z
printl(fmt'year""month""day-hour""minute'(sent))   # "" joins fields with no separator
```

Use `iso_basic` for compact ISO output and `""` for joining fields in other compact stamps? These cover iCalendar, signatures and file names without member-by-member padding.

**Rec:** yes to both. **Reversible:** yes.

#### Q2 (c). Pattern fields and types

```dewy
const when:DateTimePattern = fmt'weekday day month_name, hour12:minute am_pm'
const number:NumberPattern = fmt'.2f'
const count:IntegerPattern = fmt',d'
const text:TextPattern = fmt'>12'
const time:TimePattern = fmt'hour:minute'
const day:DatePattern = fmt'year-month-day'
const zoned:ZonedPattern = fmt'year-month-day hour:minute offset'
```

Use these pattern type names and the field words below?

**Rec:** yes. **Reversible:** yes.

**Details:**

- Fields: `year month month_name month_short day weekday weekday_short hour hour12 am_pm minute second millisecond microsecond nanosecond offset zone zone_short`.

#### Other details

- Pattern kinds do not overlap: integer style selects an integer pattern, other number options a number pattern, fill/alignment/width alone a text pattern, and field words a date/time pattern. Number patterns use Python's mini-language.
- A single-field duration pattern prints the whole count in that unit, its unit written after it, so a column of durations shares one unit: `fmt'second'(9min)` is `540s` beside `fmt'second'(390s)`'s `390s`. (Recommended; ladder 150's schedule printed `390s` above `9min`.)
- Adjacent numeric fields joined by `- / . :` or `""` have two digits, except a duration's unpadded first field. `hour12` needs `am_pm`; `zone_short` writes but does not read; pattern holes must be counts.
- `iso_basic` writes an instant with `Z`, a zoned time with its offset, a local time without an offset, and a date alone; readers accept each. An `Instant` pattern uses `$program.time_zone`, while plain interpolation stays ISO UTC.
- Exact rounding stays half away from zero; float rounding stays half to even. `DatePattern(text)` and `NumberPattern(text)` support run-time patterns. TR35 letters, `x.format(…)` and `format(x spec)` are removed, following D19e.

#### The whole design in one program

```dewy
$program.time_zone = 'America/New_York'

const when = fmt'weekday day month_name, hour12:minute am_pm'     # dates with times
const money = fmt'>12,.2f'                                        # numbers
const lap = fmt'minute:second.millisecond'                        # durations
const stamp = fmt'iso_basic'                                      # 20261108T020500Z
const file_day = fmt'year""month""day-hour""minute'               # 20261107-2105: "" joins fields with nothing between
let meet = zoned"2026-11-07T21:05[America/New_York]"
let sent = instant"2026-11-08T02:05:00Z"
let names = ["North" "Île-de-France"]
let w = max(names[0].length names[1].length)
printl'{when(meet)}'                                              # Saturday 7 November, 9:05 PM
printl'{fmt'hour:minute'sent} {sent} {stamp(sent)} {file_day(meet)}'   # 21:05 2026-11-08T02:05:00Z 20261108T020500Z 20261107-2105
printl'{fmt'<{w}'(names[0])}|{money(1234.5)}|{money(0.125)}|{fmt',d'(1234)}'   # 0.125 prints 0.13: half away, as decided
printl'{fmt'.2f'(3.0303s)} {lap(91750ms)} {fmt'minute:second'(65s)}'   # 3.03s 1:31.750 1:05
printl(instant(stamp(sent)) ?? sent)                              # what iso_basic writes, instant(text) reads
let apache = instant("07/Nov/2026:05:15:31 -0500" 'day/month_short/year:hour:minute:second offset')
printl(apache)                                                    # 2026-11-07T10:15:31Z
printl(Duration("90minute") ?? 0s)
money("x")                                                        # compile error: fmt'>12,.2f' formats numbers; found string
fmt'HH:mm'                                                        # compile error: 'HH' is not a field. Did you mean fmt'hour:minute'?
```

Dogfooded; names read cold. Full rules: `proposals/time/units-and-format-round1.md` and `proposals/integration/amendments.md`.

### D39. Nested array literals: brackets nest, separators make dimensions

Separators build multidimensional arrays from scalars; brackets build arrays of arrays. A shaped type or `stack` (decided) turns nested arrays into a multidimensional array.

**Decided by you:** batch 6's separator rule stays, including `(f();)` when discarding inside an array.

#### Q1 (b). Brackets nest; separators make dimensions

```dewy
m = [1 2 ; 3 4]                              # 2×2
rows = [[1 2] [3 4]]                         # array of arrays
let t:array<int length=[2 2]> = [[1 2] [3 4]] # shaped type asks for 2×2
rows[1].push(5)                              # nested rows may differ in length
```

Keep brackets as nesting and separators as dimensions, with multidimensional conversion only through a shaped type or `stack`? Automatic collapse breaks row mutation and requires annotations when row lengths are known only at run time.

**Rec:** yes. **Reversible:** yes.

**Details:**

- `[xs ; ys]` becomes an array of arrays, like `[xs ys]`, rather than stacking rows. `[[1 2 3]]` holds one array, not a 1×3 array.
- `xs[new]` gives `length=[1 n]`; `[1 2 3 ;]` is also 1×3. `v[.. new]` is a column with `length=[n 1]`.
- Comprehensions contribute one flat run: spacing or separators inside their statement/block body never add dimensions. For a matrix, build nested rows, then use a shaped type or `stack`.

Dogfooded; names read cold. Full design, review and parser fixtures: `proposals/array-literals/round2.md`; the parser makes one forward scan per gap, skips comments and does not backtrack.

---

### D50. A default for `min`, `max`, `min_by` and `max_by` of an empty array

#### Q1 (b). `default=` on the four reductions

```dewy
let width = max([loop r in rows r.name.length] default=0)
let next_id = max([loop u in users u.id] default=0) + 1
let oldest = files.min_by((f) => f.modified default=none) ?? return
```

Give `min(xs)`, `max(xs)`, `xs.min_by(key)` and `xs.max_by(key)` a `default=` argument, the value an empty `xs` gives? The result joins the element type with the default's (`default=none` gives `T?`, as `pop(default=none)` does), and a call with a default has no `length >? 0` obligation. Without one, nothing changes.

- **Rec:** yes. Today an empty-safe maximum is `if xs.is_empty 0 else max(xs)`, which repeats the array, or `max([0 xs...])`, which is wrong for negative values. Python's `max(xs, default=0)` is the same word in the same place; `default` is already Dewy's name for this role (`d.pop(k default=v)`). **Reversible:** yes, an added parameter.
- **Unblocks:** empty-safe widths, ids and latest-of lookups without a branch or a proof (ladder 149, 150).

Dogfooded (10 programs, 49 of 50 marks at 5; the 4 is a key lambda and `default=` sharing one call). Programs and grades: [proposals/reductions/round1.md](proposals/reductions/round1.md).

**Evidence (2026-12-18):** a sweep porting 18 Python stdlib modules met `min(xs default='')` in textwrap and wrote a length test first; Q1 is the same spelling.

---

### D51. Variadic C functions

```dewy
$extern
printf = (format:string ...args):>int32
$extern
open = (path:string flags:int32 ...args):>int32
main = ():>void => $unsafe {
    printf("%d apples, %s\n" 3 "red");
    let fd = open("log.txt" 65 420)
}
```

#### Q1 (b). `...args` after a C function's fixed parameters

Let `...args` (no type) end an `$extern` declaration's parameters, as C's `...`? Each extra argument crosses as a fixed one would (numbers, `bool`, pointers, strings), with C's promotions (`float32` as `double`), and `int` or a record by value is an error. Today nothing declares one: `printf` declared with fixed parameters is undefined in C and breaks on Apple arm64, where variadic arguments go on the stack. The backends already pass them (the implementation language's `@variadic`).

- **Rec:** `...args`, as the direction for Dewy's own rest parameters. Rejected: `$extern(variadic=true)`, which leaves the extras out of the parameter list (a cold reader: "looks like a two-parameter function while the call has three"); a bare `...`, which already means "named parameters follow"; `...args:c_args`, which readers were unsure compiles. **Reversible:** yes.
- **Unblocks:** `printf`, `snprintf`, `open` with a mode, `ioctl`, `fcntl`, and C logging and formatting libraries.

Names tested cold (one round, three readers, all read every candidate correctly). Dogfooded (14 programs): the spelling is 5 on obvious everywhere, and with literals crossing as C's types (`3` as `int32`, `none` as null) and fix-it diagnostics it reaches 5 on discoverable, concise and complete except for general FFI gaps; safe stays 1-4 because formats, `execl`'s sentinel and `ioctl`'s argument are unchecked (format checking would need a new `$extern(format='printf')`). Candidates and the cold-read table: [proposals/ffi-variadic/round1.md](proposals/ffi-variadic/round1.md); dogfood: [proposals/ffi-variadic/round2.md](proposals/ffi-variadic/round2.md).

---

### D52. Refinements on times, and division by a proven nonzero time

```dewy
Policy:type = [count:int64<(>=? 1)> per:Duration<(>? 0s)> burst:int64<(>=? 1)>]
refill = (elapsed:Duration p:Policy):>rational => (elapsed / p.per) * p.count   # today: `?? 0`
```

#### Q1 (b). `Duration<(>? 0s)>`, and `/`, `//`, `%` by a time proven nonzero

Let `Duration` and `Instant` take the refinement spelling integers have, with time constants as bounds (`Duration<(>? 0s)>`, `Instant<(>=? launch)>`), and let a divisor proven nonzero (by its type, a constant, or a guard such as `if per <=? 0s return ...`) give `/`, `//` and `%` no `OutOfRange`? Today `elapsed / per` is `rational | OutOfRange` even after `per >? 0s`, because refinements are integer bounds only (`unsupported refinement term`) and a guard on a time proves nothing; ladder 154 writes `/ p.per ?? 0` over a period it already checked. Facts also carry through the exact arithmetic (`d / 1s` of a `d >? 0s` is `>? 0`, `t - c` keeps bounds). A divisor that is not proven keeps `OutOfRange`; this does not make that division an obligation (a user-typed period stays a value to handle, `?? 0` still works).

- **Rec:** yes. Peers trap or return `inf` at the division and none lets an earlier check remove it; here the check already written does. Rejected: making a run-time-divisor `/` a compile error unless proven (turns working `?? 0` code into errors, and the union already says it). Bounds are constants only; `rational` and `float64` refinements are a separate question. **Reversible:** yes, an extension of an existing spelling.
- **Unblocks:** ladder 154's `?? 0` and its comment; any rate, progress or schedule arithmetic over a checked period or timeout.

Dogfooded (13 programs, 65 of 65 marks at 5 after one change: the proof carries through `d / 1s`, found when a guard-only window-rate program scored 3 and 4). Programs and grades: [proposals/time/refinements-round1.md](proposals/time/refinements-round1.md).

More evidence for Q1 (2026-12-07): in a network sweep, `Duration // Duration` stayed `int | OutOfRange` even after `if period >? 0s`, and gave `int` rather than `int64`. Report: [proposals/tcp-half-close/netsweep-report.md](proposals/tcp-half-close/netsweep-report.md).

---

### D53. Ranges count integers; intervals measure

```dewy
loop p in [0..pieces.length).reversed { ... }     # today: [pieces.length - 1, pieces.length - 2..0]
let pages = [0, size..total).length               # 10 for size 10, total 95
[0..10].length                                    # 11; (0..10).length is 9 and prints [1..9]
if t in? interval[0..1) { ... }                   # t:float64; `t in? [0..1)` is a type error
minutes = (r:Interval<Instant>) => r.measure / 1minute
```

Your direction (2026-12-05), taken: a range with integer ends is the sequence of integers it
produces, so `3.14159 in? [0..10)` is a compile-time type error. Ends that are not integers (`[t0..t1)` of
times, `[0.0..1.0)`, text) make an interval, as written today, so D15d and the time code are
unchanged. `interval[...]` is needed only for an interval with integer ends. Dates stay walkable, as a
range of days. A compound form for each kind (`[1..5] | [8..12]`, `interval[9..12) | interval[13..17)`)
is left for a later round.

Q1 (round 1's members question) is replaced by Q2 and Q3.

#### Q2 (b). `interval` is a prefix glued to the range's own bracket

```dewy
interval[0..10)        # 0 <= x < 10
interval(0..10)        # 0 < x < 10; today this is a call with the closed 0..10
interval(0..1]
```

Make `interval` a literal prefix, as `p"..."` is, so the bracket after it is the range's first
bracket? A stored range cannot be converted instead: `(0..10)` is already `[1..9]`, so
`(0..10).interval` would give `[1, 9]`.

- **Rec:** yes. **Reversible:** yes.
- **You give up:** a function named `interval`; `interval [0..1)` with a space is an error with a fix-it.
- **Unblocks:** float tests against integer ends (`x in? interval[0..W)`), generic numeric code.

#### Q3 (b). `.length` and `.reversed` on ranges only

Give a range `r.length`, the number of values (an exact `int`, 0 when empty), and `r.reversed`,
the same values walked the other way as a lazy range with no storage? On an interval, `.length`,
`.reversed` and `loop` are compile errors whose help names `i.measure`.

- **Rec:** yes. **Reversible:** yes, additive.
- **Unblocks:** ladder 153's descending bounds; pages and frames without ceiling division; AoC
  span counts without `hi - lo + 1`.
- **Evidence (2026-12-09):** a sweep of 10 classic algorithms asked for `.reversed` on ranges.

#### Q4 (c). Names

Use `Range` for the integer sequence (today `IntRange`) and `Interval<T>` for the continuous set
(today `Range<T>`)? `i.measure` would become a member (today `intervals.measure(i)`, instants and
durations only), and one `intervals` module would hold D56's words, which also take integer ranges with
integer adjacency. D56 Q1's `ranges.*` names change with this.

- **Rec:** yes. **Reversible:** yes (renames).

Dogfooded: 14 programs, 67 of 70 marks at 5. The three 4s come from the type error: a float
tested against integer ends fails until rewritten, where Python accepts it. Names tested cold, in two
rounds of three readers:
- Once ranges are introduced as integer sequences, `[0..10].length`, `(0..10).length` and
  `[0..10).length` read as 11, 9 and 10 by all three.
- `interval(0..10)` reads as the open interval by all three.
- `interval[0..10].length` reads as 10 by two of three, so it does not compile.

Design, census, programs and grades: [proposals/ranges/members-round2.md](proposals/ranges/members-round2.md).

---

### D54. Handle membership is written `in?`: `pool.has(h)` goes

```dewy
let h = enemies.add(Enemy[pos])
enemies[h].hp -= 10                                              # proven: just added
if bullet.target in? enemies { aim = enemies[bullet.target].pos }   # today: enemies.has(bullet.target)
pos = (w:World b:Body<(in? w)>):>vec2 => w.bodies[b.h].pos       # a library requires a live handle
```

A library states when its handles are valid with the existing `in?` protocol (`contains`) and refinements that already parse:
- `b:Body<(in? w)>` requires it;
- `:>Body<(in? w)>` gives it;
- `:>array<Body<(in? w)>>` gives it to every element.

The compiler carries it across calls that can't remove the handle, derived from their bodies. The semantics pass both tests, so they are taken:
- After `add` or `in?`, callers write nothing.
- A stored handle takes one `in?` test or `w.get(h)`.

`Pool` stops being recognized by its file path, and both physics examples drop `$runtime_checks`. The refinement forms are the decided partial-operator spelling with a dependent operand, so only the spelling below is asked.

#### Q1 (c). `in?` for handles, everywhere

Make `h in? c` the one spelling of "this handle is still in its container", as it is for dictionary keys? `pool.has(h)` is then removed, and D11's proposed `w.has(ball)` becomes `ball in? w`. The refinement `<(in? w)>` needs the operator form, so keeping `has` would leave two spellings of one test.

- **Rec:** yes. **Reversible:** yes (a rename).
- **Unblocks:** removing `has` when Pool moves to the general mechanism. Nothing else waits on it: the implementation uses `in?` either way.

Dogfooded: 13 programs, 59 of 65 marks at 5. The six below 5 are explained: stored handles are tested on use, and cross-container invariants aren't facts. Names tested: three cold readers read every `in?` form correctly, and all three rated `pool.has` less clearly a proof than `in?`. Design, programs and grades: [proposals/handles/round1.md](proposals/handles/round1.md).

### D55. POSIX timestamps: `time.from_posix` and `t.posix`

```dewy
let t = time.from_posix(1700000000)                    # 2023-11-14T22:13:20Z, folded while compiling
let sent = time.from_posix(msg.ts unit=1ms)            # a JavaScript millisecond count
let [s n] = now.nominal.posix                          # whole POSIX seconds and the nanoseconds after
let ms = t.posix_count(1ms)
```

A POSIX count is a UTC label count (every day 86400 seconds), not elapsed time, so it converts through the UTC table and never mixes with `Duration`.
- `time.from_posix(count unit=1s nanos=0)`: `unit` is a constant whole number of nanoseconds; `nanos` (named only) is added on the axis. It fails only before 1961 (no UTC), so it gives a plain `Instant` when the count is proven at or above that (a constant, an unsigned field, a refinement or a guard), else `Instant | OutsideCoverage`.
- `t.posix` is total, `[seconds:int64 nanos]`: inside a leap second it repeats the previous second, as Linux does; before 1961 it counts the TT civil label, like `in_zone`. `t.posix_count(unit)` gives one floored integer.
- `t.strict_posix` gives `[seconds nanos] | InLeapSecond | OutsideCoverage | OutOfRange` (prefix per D31 Q6).

These are v5's POSIX codec with names, so only the names are asked.

#### Q1 (c). POSIX names

Use `time.from_posix`, `unit=`, `nanos=`, `t.posix`, `t.posix_count`, `t.strict_posix` and `InLeapSecond`?

- **Rec:** yes. **Reversible:** yes.
- **Unblocks:** epoch seconds from files, JWTs, databases and protocols, which today need label arithmetic by hand.
- **Rejected:** `from_unix`/`t.unix` (cold readers took them for unexplained aliases); a `Duration` since the epoch (`a.posix - b.posix` would look like elapsed time and silently differ from `a - b` across a leap second).

Dogfooded (13 programs; 10 at 5 on every axis, the rest inherent: POSIX cannot name a leap second, there is no UTC before 1961, untrusted input must be named). Names tested cold (two rounds, three readers each, every name read correctly). Design, programs and grades: [proposals/time/posix-round1.md](proposals/time/posix-round1.md).

### D56. Allen relations and collision tests on ranges

```dewy
match intervals.relation(talk slot) {
    'during' => fits(talk)
    'overlaps' => printl"{talk} runs into {slot}"
    r => printl(r)
}
if ranges.intersects(booking request) { refuse(request) }      # share a point; [a..b) and [b..c) do not
if ranges.covers(shift break) { ok(break) }
if ranges.touches(cur next) { cur = ranges.hull(cur next) }    # merge neighbours with no point missing
```

v5 §3's relations, by geometry: `intervals.relation(a b)` compares `first` and `last` only, so the inclusion flags never change the word and `[a..b)` meets `[b..c)`.
- It gives one of the 13 words: `'before' 'meets' 'overlaps' 'starts' 'during' 'finishes' 'equals' 'after' 'met_by' 'overlapped_by' 'started_by' 'contains' 'finished_by'`, as the literal union `intervals.Relation`.
- An empty operand gives `EmptyOperand`, a plain tag in the union (an `=?` test is just false), and a range proven non-empty drops it. A single point reuses the words: before, starts, during, finishes, after.
- Collision is not `'overlaps'` (all three cold readers flagged it): it is `ranges.intersects`, and the set questions respect the flags and accept empty ranges: `intersects`, `covers`, `touches` (the merge test) and `hull`.

#### Q1 (c). Relation and range-set names

Use `intervals.relation`, `intervals.Relation`, Allen's 13 words, `EmptyOperand`, `ranges.intersects`, `ranges.covers`, `ranges.touches` and `ranges.hull`?

- **Rec:** yes. **Reversible:** yes.
- **Unblocks:** booking conflicts, schedule checks and merging, which today build an intersection to answer yes or no.
- **Open detail:** `relation` works over any ordered type, so it could live in `ranges` rather than the instant-only `intervals`; the recommendation keeps `intervals.relation` as cold-tested.

Dogfooded (11 programs, 46 of 55 marks at 5; the rest inherent: 13 relations take 13 words, ranges have no total order, a degenerate result must be named, and two programs wait on `intervals.difference` over non-instants). Names tested cold (two rounds, three readers each; every word read correctly, `touches` at confidence 3). Design, programs and grades: [proposals/time/allen-round1.md](proposals/time/allen-round1.md).

---

### D58. Types from values, and text typed by its characters (Advent of Code day 2)

```dewy
order = 'roygbv'
Waypoint:type = union_of(order)                  # 'r'|'o'|'y'|'g'|'b'|'v'; order keeps the cycle
WaypointText:type = string<chars=Waypoint>
text = WaypointText(p"input".read_text.trim or_throw) or_throw   # same string, checked once
let counts:totaldict<Waypoint int> = [loop w in order w->0]
loop c in text counts[c] += 1                    # c:Waypoint, no copy, no guard
```

From your day 2 follow-up: one `'roygbv'` should give the type, and the input should be narrowed in place without a second array. Today the program spells the six colors three times and builds `program = [loop c in text Waypoint(c) or_throw]` only to get the types to line up.

These semantics pass both tests, so they are taken with the design and not asked:
- An exact constant dictionary is a `totaldict` when its keys are exactly the domain (`Nibble:type = union_of(hex.keys)`, then `hex` serves as `totaldict<Nibble int>`).
- Trims, grapheme slices and whitespace splits keep `chars=`. An explicit-separator split keeps it when the cuts provably fall on character boundaries (always, for an all-ASCII alphabet). Otherwise the pieces are plain `string`.
- `union_of('')` is `never`, and `string<chars=never>` holds only `''`.
- A failed read names the first bad character and its zero-based position (`'🙂' at position 1`).

Already decided and being built: a named `const` (`NUM_COLORS = order.length`) proves like its literal, a comprehension over every member is total, and top-level `or_throw`.

#### Q1 (b). `union_of(value)`: a type from a known value

Add `union_of`, an ordinary library function run at compile time that returns the literal-union type of a known collection's elements? A string gives its characters, an array its elements, and `d.keys` / `d.values` the keys or values. Its argument must be known while compiling. A value read at run time is an error that points at its initializer and suggests a `set`.

- **Rec:** yes. Types are already compile-time values (batch 7), so this is a library function, not syntax; Zig builds types the same way.
  - Rejected: your `set(order) as type`. It gives `as type` a new meaning for sets and invites `order.chars as type`, which reads as "the array's type".
  - Rejected: deriving the order from the type. `members(Waypoint)` runs in text order (`b g o r v y`), so the cycle would be lost.
- **Reversible:** yes, additive.
- **Unblocks:** one source of truth for small alphabets: directions `'UDLR'`, card ranks, hex digits, grid tiles.

#### Q2 (b). `string<chars=T>`: text whose every character is a `T`

Add a `chars=` option to `string<…>`, next to the existing `string<length >? 0>`? `T(text)` checks once and returns the same string or a `ValidationError`. `is?` narrows in place. `loop c in s` and `s[i]` give a `T`. Characters are graphemes, as in `.length` and iteration.

- **Rec:** `chars=`. Positional `string<Waypoint>` (matching `array<T>`) also read correctly in the cold read, but with lower confidence. In context it could read as a string of `Waypoint` records (`string<Tile>`), and `chars=` matches the `.chars` member.
- **Reversible:** yes (a spelling).
- **Unblocks:** validating input once with no copy; total-dictionary counting straight from text. D11's `check=` stays for whole-string rules (e.g. "starts and ends with the same color").

Dogfooded: 12 programs, 49 of 60 marks at 5 with `chars=`. The eleven 4s are addressed by the semantics above (constant-dict totality, split rules) plus guide examples and the runtime-value diagnostic. Names tested cold (three readers): `union_of` 3 of 3; `literal_union` failed (one reader took `literal_union(order)` as the single value `'roygbv'`); `set(order) as type` 3 of 3 at low confidence; all three string spellings 3 of 3, `chars=` most confident. Design, cold read, programs and grades: [proposals/advent-of-code/day02-round1.md](proposals/advent-of-code/day02-round1.md), [cold read](proposals/advent-of-code/day02-cold-read.md), [dogfood](proposals/advent-of-code/day02-dogfood.md).

### D61. Arrays of any rank: `array<T length=[...dims]>`

```dewy
like      = (a:array<float64 length=[...dims]>) => zeros(dims...)     # any rank, 1-D included
total     = (a:array<float64 length=[...]>):>float64 => sum(a)          # nothing to name
bmm       = (a:array<float64 length=[...batch m k]> b:array<float64 length=[...batch k n]>)
            :>array<float64 length=[...batch m n]> => ...               # leading axes, shapes checked
Param:type = [name:string values:array<float32 length=[...]>]          # a field of any rank
```

Code that works at any number of dimensions has no spelling today except the internal `NDArray<T>`. This also covers your D60 follow-up: `zeros(a.length...)` breaking when `a` is 1-D.

Taken without asking (semantics, reversible):
- `array<T>` stays 1-D, generic code included, so `xs.length` stays an int. Passing a 2-D array to it suggests `array<T length=[...]>`.
- `NDArray` becomes internal: writing it, as a type or to build one (`NDArray<T>[data dims]`), is an error naming the replacement; `reshape(data dims...)` builds a shaped array from flat data, checked. Until you answer, both build paths are checked at compile time.
- Under an any-rank type, `a.length` is the shape list at every rank (`[100]` at rank 1), since the rank isn't known statically. NumPy's `.shape` and Julia's `size` do the same.
- An integer spreads as one argument, so unannotated `like = (a) => zeros(a.length...)` on a 1-D array is `zeros(n)`. Julia's `zeros(3...)` works the same way.

#### Q1 (b). The rest pattern in a shape

Allow `...name` (or bare `...`) as one element of a `length=[ ]` shape, binding the extents it covers as a list?

- **Rec:** yes. It reuses the rest-parameter spelling inside the shape list `length=[r c]` already uses. A repeated `dims` across parameters requires equal shapes, and in a result it hands the caller the input's shape.
- **Reversible:** yes.
- **Unblocks:** any-rank parameters, fields and results (normalize, loss functions, checkpoints, printing), batched matrix code, and removing `NDArray` from user code.

Strongest counterargument: all three cold readers assumed a plain `array<float64>` parameter already accepts a 2-D image, as does your early note ("Array is non-specific in the number of dimensions it has"). Honoring that means `xs.length` can't be an int in any parameter, which breaks ordinary 1-D code; the fix-it covers the first encounter.

More evidence for that expectation (2026-12-06): in a sweep of 12 MATLAB-style numeric programs, `a:array<float64> = [1.0 2.0; 3.0 4.0]` was the first thing written and was rejected as rank 1. Under Q1 it is `a:array<float64 length=[...]>`, and the error points there.

Dogfooded: 12 programs, nine at all 5s. The 4 is `.length` being `[64]` for a rank-1 field (inherent, as in NumPy and Julia); a 3 and another 4 come from follow-ups outside this design (spread inside an index, a lambda inference bug). Tested cold (three readers): every `[...dims]` snippet read correctly, confidence 3–5. Rejected: `rank=n` (gives the rank but not the shape), `length=dims` (readers split between 1-D and the whole shape), `[..]` (read as a typo), a second member such as `.extents`, and a public `NDArray` or `tensor` type. Design and grades: [proposals/rank-generic/round1.md](proposals/rank-generic/round1.md).

---

### D64. Text grids: loops as arguments, strings in dotted operators, shape failures on request

From Advent of Code day 3. No new syntax: each form below is an error today and gains a meaning.

```dewy
$runtime_assert all(loop line in lines line.length =? size)   # TG1: no throwaway array
mask = stack(loop line in lines line .=? "#") or_throw        # TG2 + TG3
```

#### TG1 (b). A loop written as an argument runs as a stream

Turn this on, and `all(loop line in lines line.length =? size)` passes the loop to `all` as a generator: each step runs when `all` asks, and `all` stops at the first `false`, so later steps (and their effects) don't run. `[loop ...]` stays an array that runs every step. `(loop ...).all`, `sum(loop o in orders o.total)` and `(loop w in words w).join(" ")` work the same way; `all`, `any`, `sum`, `product`, `min`, `max`, `first`, `join`, `sorted`, `set` and `stack` take a stream. Once `all(loop x in xs P(x))` is known true (`$runtime_assert`, or an `if not … return`), the prover knows every element satisfies `P`.

- **Rec:** yes. Your first instinct, and your early note ("loops yielding values is a generator"); Python's and Julia's spelling; read as lazy and short-circuiting by all three cold readers. **Reversible:** yes.
- **Counterargument:** brackets decide which effects run: `all(loop s in xs check(s))` stops calling `check` at the first `false`, `all([loop s in xs check(s)])` calls it for every `s`. The compiler knows a body's effects and warns.

#### TG2 (b). A string is its characters in a dotted operator, unless an array decides

Turn this on, and `"#..#" .=? "#"` gives `[true false false true]`. With no array among the operands, a string works character by character (two strings need equal lengths, proven or checked like two arrays); a `char` stays one value. With an array among them, a string is one element: `names .=? "bob"` compares each name. The ambiguous corners (`row.chars .=? "#.#"`, `f.(s)` on text alone, `stack` of strings) are errors that name the fix.

- **Rec:** yes. Your expectation and your old `__vectorize__` sketch; all three cold readers, in two rounds. **Reversible:** only by breaking programs.
- **Alternative:** text is always one value, and a dotted operator on text alone is an error pointing at `s.chars .=? "#"` (Julia, MATLAB strings). It scored the same in the dogfood (56 vs 57 of 70), and going from it to the recommendation later breaks nothing, so it's the safer choice if you're unsure.

#### TG3 (b). A handler on the call returns the shape failure

```dewy
t = stack(rows) or_throw              # a ShapeMismatch when rows differ
t = stack(rows) ?? empty
g = flat.reshape(size size) or_throw
g = stack(rows)                       # no handler: must be proven, as today
```

Turn this on, and `or_throw`, `??`, `??<E>` or `?? return` written on a `stack` or `reshape` call picks the library's fallible overload, whether or not the prover could have proven the shape, so a type never depends on what the prover manages. This is your two-overload sketch, chosen by the handler you already write rather than by a parameter. Calling a shaped type, `array<char length=[n n]>(rows) or_throw`, is the checked conversion D11 already has.

- **Rec:** yes. Cold readers 3/3 (confidence 5, 5, 4); best in the dogfood. **Reversible:** yes.
- **Rejected:** a parameter (`on_mismatch='error'`: two of three readers took it to panic), twins (`strict_stack`, `try_stack`), a call-site metatag, an annotation admitting the failure, and "prove it if you can, else the result includes the failure" (a type that changes as the prover improves).
- **Your concern (2026-12-06), and it holds:** nothing in Dewy today is a compile error unless a handler is written; proven and fallible are separate spellings (`d[k]` and `d.get(k)`, `xs[i]` and `xs.get(i)`). The consistent alternative is a fallible twin of each (`stack`/`reshape` proven, a second name returning `ShapeMismatch`); its name would need a short cold read (`strict_stack` read as panicking; a `.get`-style name wasn't tried).
- **Same shape, from a game sweep (2026-12-07):** `int(floor(b.x))` on a `float64` field needs an `is_finite` guard first (it could be NaN or infinite), in 6 of 10 game programs. Whatever TG3 settles (a handler on the call, or a fallible twin) would apply here too: `int(floor(b.x)) or_throw`, or a second spelling that gives `NotFinite`. `$finite_floats` already makes it prove.
- **Counterargument:** `or_throw` today only forwards; here it also picks the overload, so `t = stack(rows); t or_throw` doesn't compile where `stack(rows) or_throw` does (the fix-it moves the handler). The same rule could later serve `max(xs) ?? 0` (D50) and D31 Q6's prefix question; not proposed here.

#### Taken and not asked

- `loop c in s` binds a `char`, `s[i]` is a `char`, and `s.chars` is `array<char>`; `s as array<char>` as in the old reference.
- `first(stream)` like `xs.first`; arrays fit `generator<T>`.

Dogfooded: 14, 15 and 13 programs (Q1 54/70 marks at 5, Q2 57/70, Q3 222/225 beside the type call; the remaining 4s are inherent or in the out-of-scope list). Tested cold (two rounds of three readers). Design, probes and what was found outside this item (no `count` of true values, no mask assignment `z[mask] = 1`, dotted `and`/`or` on masks): [proposals/text-grids/round1.md](proposals/text-grids/round1.md).

---

### D65. The metatag that makes a base-less `argv` path an error

`p"{argv[1]}"` (or `p(argv[1])`) warns that `p` starts at the file it's written in and suggests `p"{cwd}/{argv[1]}"`. On the way up to `$bulletproof`, a metatag turns that warning into an error.

#### Q1 (c). `$no_file_relative_argv_paths`

```dewy
$no_file_relative_argv_paths
data = p"{argv[1]}".read_text or_throw         # error: say the base, e.g. p"{cwd}/{argv[1]}"
```

- **Rec:** `$no_file_relative_argv_paths`, included in `$bulletproof`. **Reversible:** yes.
- **Tested cold** (three readers, two rounds): it, `$no_bare_argv_paths`, `$explicit_base_for_argv_paths` and `$argv_paths_need_base` all read correctly (confidence 3–4). Dropped: `$explicit_path_base`, `$no_implied_path_base` and `$anchored_paths`, which readers took to cover every path literal, and `$strict_paths` (vague).

---

### D67. Splitting text in two at the first separator

```dewy
(key value) = line.split_once"=" or_throw      # "name=Ada=x" gives "name" and "Ada=x"
(a b) = "no separator".split_once"=" or_throw  # Missing, passed on
```

#### Q1 (b). `s.split_once(sep)`

It gives a group of two texts, before and after the first `sep`, or `Missing` (the failure `find` and `index_of` already give). Today each program splits, then asserts there were two parts.

- **Rec:** yes. It came up in 3 of 12 programs in the proof-burden round and 4 of 15 in the latest AoC sweep. Rust has the same name and meaning. **Unblocks:** "this line has two parts" as one handled step. **Reversible:** yes, a library addition.
- **Tested cold** (three readers): `split_once` read correctly by all three, both for what it returns and for failing when the separator is missing (confidence 3–4); `split_at_first` also read correctly (3). Dropped: `partition` and `cut`, which readers took for Python's and Go's forms that never fail; `split_first`, `split_pair` and `split2` read less reliably.

#### Q2 (a). `find` matches only whole graphemes

```dewy
eq = line.find("=") or_throw
value = line[eq + 1..]        # proven: a match ends at or before the last grapheme
"\u0600=".find("=")           # Missing: "=" is inside the cluster "\u0600=" (today: 1, the length)
```

Today `find` can match inside a grapheme cluster, as LANGUAGE.md documents (`"e\u0301".find("\u0301")` is 1, the length). Then `line[eq + 1..]` can't be proven in bounds, so the common "find, then slice after it" needs a guard. Matching only where both ends of the match are grapheme boundaries makes it prove.

- **Rec:** yes. Swift does the same, and it matches how Dewy indexes text (by grapheme). `text.byte_slice` and `text as array<uint8>` still search bytes. **Unblocks:** `line[eq + 1..]` and `tmpl[open + 2..]` with no guard (an everyday-scripts sweep hit both). **Reversible:** yes.
- **Against:** a search for a combining mark alone (`"\u0301"`) no longer finds it inside `"e\u0301"`; that needs the bytes or the code points.

**Evidence from a network sweep (2026-12-07).** A CR LF pair is one grapheme, so `"\r\n\r\n".length` is 2. The Go and Python habit `text[idx + 4..]` after finding `"\r\n\r\n"` silently drops two characters of every HTTP body, and a line reader's `buf[nl + 1..]` after `find("\n")` in `"a\r\n"` (2, the length) drops the next character. `split_once` (Q1) and `lines` avoid both; a habit warning now catches `idx + 4` after such a find. **For Q2:** under boundary-only matching, `"a\r\n".find("\n")` is `Missing`, since the `\n` is inside the CR LF pair, as in Swift. A reader looking for `"\n"` in CRLF text then never finds it, and has to search for `"\r\n"`, use `lines`, or search the bytes.

**Evidence from a text sweep (2026-12-08)** (10 programs with accents, decomposed marks, CJK, emoji and CRLF). The same question reaches the prefix and suffix tests: `"e\u0301".startswith("e")` is true today and `remove_prefix("e")` leaves a lone combining mark; `"a\r\n".endswith("\n")` is true. Answering yes applies the boundary rule to `startswith`, `endswith`, `remove_prefix` and `remove_suffix` as well, so all of them agree with `find`. CR LF as one grapheme broke both the sweep's CSV reader and its expression parser.

**Evidence from a sweep of growing programs (2026-12-11):** a third program wrote its own split at the first separator.

**Evidence from a newcomer sweep (2026-12-10).** An INI parser sliced its value from `find("=") + 1` and was rejected, correctly: when the `=` joins the character before it (`"\u0600="`), that starts past the end. Q1 or Q2 would each let it compile.

Dogfooded in the proof-burden round (programs 06–08) and the third AoC sweep. Cold read and evidence: [proposals/split-once/round1.md](proposals/split-once/round1.md).

---

### D68. Logic on boolean arrays

```dewy
in_band = img .>=? lo .and img .<=? hi      # no parentheses: word logic binds below comparisons
born    = .not alive .and neighbours .=? 3  # Game of Life
img[.not in_band] = 0.0
hits    = in_band.count(true)               # unchanged: count already takes the value
spots   = in_band.true_indices              # [[r c] …], row-major
```

Your D59 answer left element-wise `and`/`or`/`xor` for a later round; this is it. Today `m1 .* m2` on bool arrays, `.and` and `.&` are all rejected, so programs write `(1 .* m1) .* m2` or helper functions. Counting stays `mask.count(true)`: readers took a bare `mask.count` for the length.

#### Q1 (b). Dotted logic operators

Every logic operator gets its dotted twin at its scalar precedence: `.and`, `.or`, `.xor`, `.nand`, `.nor`, `.xnor`, prefix `.not`, the symbol forms `.&`, `.|`, prefix `.~`, and `.and=`, `.or=`, `.xor=`, `.&=`, `.|=`. They broadcast against scalars and stretched axes like `.+`, work on `0|1` and integer arrays (bitwise, as the scalar forms are), and never short-circuit.

- **Rec:** yes. **Unblocks:** masks combined directly, ranges tested without parentheses (dotted comparisons don't chain). **Reversible:** yes.
- **Tested cold** (three readers): every dotted form read correctly (confidence 4–5); no reader took `.and` for a member, and all three caught the precedence trap in `img .>=? lo .& img .<=? hi`.

#### Q2 (a). Plain logic on same-shape arrays

`m1 and m2`, `m1 or m2`, `m1 xor m2` and `not m` work element by element when the shapes match; the dot is needed only to broadcast.

- **Rec:** yes. It is the rule tensors.md already states ("`a + b` on same-shape arrays is elementwise") and keeps today's `not m`, which already works on bool arrays. **Reversible:** yes.
- **Against (the round's recommendation):** dotted only, so plain `and`/`or` always mean the scalar, short-circuiting operators, and `not m` becomes an error pointing to `.not m`. All three cold readers expected plain `m1 and m2` to be an error. Dotted only can be relaxed later without breaking code; the reverse can't.

#### Q3 (b). `mask.true_indices`

The positions of the true elements: `array<int64>` for 1-D, `[r c]` pairs in row-major order for 2-D (any rank likewise), each proven in bounds. 7 of 13 dogfood programs needed it.

- **Rec:** yes. **Reversible:** yes, a library addition.
- **Tested cold** (three readers): `true_indices` read correctly at 1-D and 2-D (confidence 4–5). Dropped: `argwhere` (1-D read as `[[1] [3]]`), `nonzero` and `where` (2-D read as two parallel arrays), `indices` (read as `[0..n)`), `find_all` (low confidence; `find` gives elements).

Dogfooded: 13 programs (thresholding, Life, sieve, AoC grids, NaN cleaning, k-means, histograms, bit flags), 64 of 65 marks at 5 under Q1 dotted-only. Design, probes and cold reads: [proposals/mask-logic/round1.md](proposals/mask-logic/round1.md).

---

### D69. A `csv` module

```dewy
import csv
Sale:type = [region:string price:float64 units:int64 discount:float64?]
sales = csv.read<Sale>(p"sales.csv") or_throw        # records by header name, every cell checked
loop row in csv.stream<Sale>(p"huge.csv") { … }       # one row at a time
csv.write(p"report.csv" summary) or_throw             # header from the record's fields
```

An everyday-scripts sweep had to hand-write a 54-line RFC 4180 parser where Python uses `csv.DictReader` in three lines. The library's old CSV functions (`csv_rows`, `from_csv`, `to_csv`) predate Dewy and were never approved; they'd be removed with a hint pointing to `import csv`.

#### Q1 (b). Reading

`csv.read<T>(source)` gives records matched by header name, each cell converted as `T(text)` does (numbers, `bool`, dates, `T?` with `""` as `none`); `csv.dicts(source)` gives `dict<string string>` rows; `csv.rows(source)` the raw texts. Each takes a `Path` or text and gives an array or `CsvError` (line, column, column name). `csv.stream<T>`, `csv.stream_dicts` and `csv.stream_rows` read a row at a time; a bad row there is a `CsvError` the loop can skip or pass on. Strict RFC 4180: an unclosed quote or a ragged row is an error, not a silent merge, and a missing column names its near match (`'unit_price' (header has 'Unit Price')`).

- **Rec:** yes. **Reversible:** yes, a library module.
- **Against:** streaming by default (Python, Rust) avoids loading a whole file by accident; eager stays the default here because a stream of `Sale | CsvError` can't be collected into `array<Sale> | CsvError` with one `or_throw`.

#### Q2 (b). Writing

`csv.to_text(rows)` gives the text and `csv.write(path rows)` writes the file atomically, from records (header from the field names), dictionaries or raw rows, quoting only where needed. A `secret` field is a compile error, as in `to_json`.

- **Rec:** yes. **Reversible:** yes.

#### Q3 (c). Module and names

`import csv`, not the prelude; `csv.CsvError`; options `delimiter=`, `header=`, `columns=`.

- **Rec:** yes. **Tested cold** (three readers, three rounds): every name above read correctly (confidence 3–5). Dropped: a one-argument `csv.write(rows)`, `CsvError.field`, `headers=false`, and `names=`/`field_names=` for `columns=`.
- **Against:** JSON is in the prelude (`from_json<T>`, `to_json`), and `from_csv<Sale>` read well cold; but CSV needs eight functions and an error type, and Python, Go and Rust users reach for `import csv`. `delimiter=` is Python's and Rust's word and read best (4, 5, 5); `separator=` (D48's word for argparse lists) also read correctly (4, 4, 4), so it's a one-word swap if you'd rather the library use one word.

Dogfooded: 12 programs (CSV to JSON, column sums, filters, joins, TSV export, a streamed log, bad-row reports), all 5s, run against a working prototype. Design, prototype and cold reads: [proposals/csv/round1.md](proposals/csv/round1.md).

**Evidence (2026-12-08):** a text sweep's program hand-rolled CSV reading in about 55 lines (quoting, escaped quotes, CRLF), and CR LF being one grapheme broke it once.

**Evidence (2026-12-12):** in a sweep of 10 systems, networking and text programs, a CSV-to-JSON converter found today's `csv_rows` and `from_csv<T>` too permissive, so it wrote its own byte-level reader with line tracking for its errors (quoted fields, doubled quotes, records over several lines).

A second sweep of 10 programs (2026-12-12) ran into the same strictness gap.

---

### D70. Half-closing a TCP connection

```dewy
tcp_send(conn request) or_throw
tcp_close_send(conn) or_throw          # the peer sees end of input; we can still read
reply = tcp_receive(conn) or_throw
```

A client that sends a request and then reads until the server closes needs to tell the server it's done sending, without closing its own reading side (Go's `CloseWrite`, Python's `shutdown(SHUT_WR)`). Dewy's TCP library has no way to say that; a network sweep hit it.

#### Q1 (c). `tcp_close_send(conn)`

- **Rec:** `tcp_close_send`, matching `tcp_send` and `tcp_close`. **Reversible:** yes, a library addition.
- **Tested cold** (three readers): `tcp_close_send` and `tcp_close_write` read correctly by all three (confidence 4, 4, 4), as did `tcp_done_sending` (3–5) and `tcp_end_send` (3–4). Dropped: `tcp_shutdown`, the Unix word, which readers took as both directions or unclear (2, 2, 2), and `tcp_half_close` (didn't say which half).

Taken as natural extensions, no question: `timeout=` on `tcp_connect`, `tcp_accept`, `tcp_receive` and `tcp_send`, as channels have it, and a socket's receive as a wait in `select(...)`. Cold read and the sweep's report: [proposals/tcp-half-close/](proposals/tcp-half-close/).

---

### D71. Bits and bytes

```dewy
n    = flags.popcount                       # on uint8…uint64, int8…int64
slot = (hits.trailing_zeros) + base
v    = header.read_le<uint32>(4)            # proven in bounds
out.push_be(uint16(len))
if (a xor b) =? 0 { … }
magic = b"\x89PNG\r\n\x1a\n"
```

A sweep of 10 C/Rust/Zig-style programs hand-wrote popcount, count-trailing-zeros, byte swaps and endian readers. Most already exist in the library from the previous implementation, undocumented and never approved; this confirms or renames them.

#### Q1 (c). Bit methods

`x.popcount`, `x.leading_zeros`, `x.trailing_zeros`, `x.rotate_left(n)`, `x.rotate_right(n)` and `x.byte_swap`, as methods on fixed-width integers (counts are proven in `0..width`); on plain `int` they're an error, since its width isn't fixed.

- **Rec:** yes. **Tested cold** (three readers): all six read correctly (confidence 4–5). `count_ones` read as well as `popcount` (5, 5, 5) if you prefer plain English. **Reversible:** yes.

#### Q2 (a). Endian reads and writes on byte arrays

Your 2026-10-23 answer approved `b.read<uint64>(i)` (little-endian). Cold readers took the bare `read` as the machine's byte order, so the round recommends naming the order: `buf.read_le<T>(i)`, `buf.read_be<T>(i)`, `buf.write_le(i v)`, `buf.write_be(i v)`, `buf.push_le(v)`, `buf.push_be(v)`, for 8–64-bit integers and floats, offsets proven in bounds.

- **Rec:** yes, replacing `read<T>`. **Tested cold:** all six read correctly (4–5); `append_le`/`append_be` read as well as `push_le`/`push_be`. **Reversible:** yes.

#### Q3 (b). `xor` with `|`

`xor` keeps its word precedence, below comparisons, so `(a xor b) =? 0` needs its parentheses (moving `xor` above `=?` would silently change `a =? 0 xor b =? 0`). Mixing it unparenthesized with `|` (`a xor b | c`) becomes an error with a fix-it, since the reading differs from C's.

- **Rec:** yes. **Tested cold:** no symbol for xor read correctly (the best, `^^`, at 2, 2, 4; readers thought of tetration). **Reversible:** yes.

#### Q4 (b). `\xHH` in byte literals

`b"\x89PNG\r\n\x1a\n"`: exactly two hex digits, one byte, in `b"…"` and `b'…'` only. Text strings keep no `\x`, as your note in discussion_points.md says (a string is code points, not an encoding); there the error points to `\u{…}` or `b"…"`. `0x"ff00"` already spells all-hex bytes; this covers text and bytes mixed, as in file signatures and protocol headers.

- **Rec:** yes. **Reversible:** yes.

Dogfooded: 10 programs (base64, CRC32, a bytecode VM, a binary header parser, a bitboard, LEB128, hash mixing, a packet header, a tzcnt probe, an emulator's flags), 49 of 50 marks at 5, all running without `$runtime_checks`. Design, cold reads and probes: [proposals/bits/round1.md](proposals/bits/round1.md).

**Evidence (2026-12-08):** a text sweep's Huffman coder packed its bit codes as `"0"`/`"1"` strings, for lack of the bit and byte-push methods in Q1 and Q2.

**Evidence (2026-12-09):** a binary-formats sweep (CRC-32, base64, varint and header parsers) found that the library's only big-endian reads and byte-order writes panic, while `read<T>(i)` is little-endian only, so big-endian formats had to be decoded byte by byte. Q2 unblocks them.

**Evidence (2026-12-18):** a Python stdlib sweep's quopri port wrote its test data as `[b"café "... 0xff 0x00]` for want of Q4. Four more programs in [proposals/library-surface/domainsweep11-r1.md](proposals/library-surface/domainsweep11-r1.md) (PNG chunks, a DNS query, quoted-printable, MessagePack) found `0x"…"` enough for all-hex constants, and Q4 needed wherever text and bytes mix.


### D72. Few global functions: what leaves the prelude

```dewy
cells = grid.element_count                  # was size(grid): 12 for a 3×4 grid
dims  = grid.ndim                           # was ndim(grid): 2
small = linspace(0.0 1.0 6).reshape(2 3)    # was reshape(xs 2 3)
import linalg
x = linalg.solve(a b) or_throw              # was solve(a b)
size = 4                                    # a local named size no longer collides with anything
```

Your rule from discussion_points.md ("Only in very rare instances will there be globally available functions… Python's `len` absolutely would not qualify"), reaffirmed after day 4 when a loop variable `size` fell out of scope and the error came from the global `size(m)`. An audit found 410 functions visible in every program without an import. Most are leaks (library methods reachable as bare names, Win32 and GPU bindings, the game library in non-game programs); those are being hidden as a fix, since they were never documented as globals. What stays global: math and numeric reductions (`abs min max sin sqrt sum product mean any all dot`), constructors named after types (`zeros ones linspace int64(x)`), `print`/`printl`, structured concurrency (`channel mutex select within race first_ok`) and introspection. These questions cover globals the docs do name.

#### Q1. Element count and dimension count as array members

`m.element_count` replaces `size(m)` (the product of the shape; for 1-D, the same as `.length`); `m.ndim` replaces `ndim(m)`. `.length` stays the shape.

- **Rec:** yes. **Tested cold** (three readers, 3×4 example): `element_count`, `num_elements` and `flat_length` read correctly by all (`element_count` 5, 5, 5); `numel` read correctly at 4, 4, 4; `m.size` read correctly but at 3, 3, 3, with readers unsure between count, shape and bytes. `ndim` and `dim_count` 5, 5, 5; `rank` 4, 3, 3 (two readers flagged matrix rank); `dimensions` and `axes` failed (read as the shape or axis list). `m.count` is out: `xs.count(pred)` exists. **Reversible:** yes.

#### Q2. `reshape`, and the other single-array operations, as members

`xs.reshape(2 3)` (keeping D60's one argument per dimension) chains as `linspace(0.0 1.0 6).reshape(2 3).transpose`, like the existing `m.transpose`, `m.row(i)` and `m.col(j)`. The same applies to every single-value operation the guide documents as a bare call: `rows`, `cols`, `row(m i)`, `col(m j)`, `flatten`, `transpose`, `norm` of an array, `graphemes(text)`, `is_nan(v)`, `is_finite(v)`, `cancel(g)` and `quantize(t …)`, plus the undocumented `argmax`, `argmin`, `argsort`, `cumsum` and `diff`: `m.rows`, `text.graphemes`, `v.is_nan`, `g.cancel()`, `xs.cumsum`. (`upper`, `lower` and `hash` already have documented member forms, so their bare duplicates go as a fix.)

- **Rec:** yes. **Reversible:** yes.

#### Q3. Specialist math behind imports

```dewy
import linalg
import stats
inv    = linalg.inverse(a) or_throw          # also solve, det, trace, outer
spread = stats.std_dev(readings)              # also median, variance, quantile, percentile, covariance, correlation, histogram
```

`sum product min max mean any all dot` stay global. This frees `trace`, a common debugging name, and removes a clash between two `histogram` functions.

- **Rec:** yes, with `linalg` and `stats`. **Tested cold:** `linalg` and `linear_algebra` 5, 5, 5; `la` weak (3, 3, 2); `statistics` 5, 5, 5; `stats` correct at 3, 4, 4 (shorter, so recommended anyway); `stat` failed (read as file status). **Reversible:** yes.

#### Q4. JSON, random numbers and child processes behind imports

```dewy
import json
import random
import process
cfg  = json.read<Config>(raw) or_throw
roll = random.int(1 7)
out  = process.capture("/usr/bin/git" ["status"]) or_throw
```

Like `import csv` (D69). `rng(seed)` (taking an `int` since 12-06) becomes `random.rng(seed)`, and its methods (`r.next_float`) are unchanged. `parse_json(text)` and `json_value(v)` move into `json` too. This frees `run`, `spawn`, `capture` and `random` as names. Function names inside each module follow csv's pattern and come back with the implementation.

- **Rec:** yes. **Tested cold:** `json` and `random` 5, 5, 5; `process` 4, 4, 4. **Reversible:** yes. Lock-free queues and atomics (`mpmc`, `spsc`, `atomic`: `import sync`, 4, 4, 4) follow if you agree; `tasks` (4, 3, 4) for `ticker`, `serve` and `pipeline` is weaker and will get its own round.

#### Q6. `born.age` and `char(code)`

`date"2000-02-29".age(on=today)` becomes a `Date` member (freeing `age`), and `char(65)` replaces `chr(65)`, returning `char | OutOfRange` for a value that isn't a Unicode scalar.

- **Rec:** yes. **Reversible:** yes.

Dogfooded: 12 programs (regression, convolution, sensor statistics, a matrix chain, file tools, a config migrator, three AoC-style puzzles, an arcade loop, a worker pipeline), 60 of 60 marks at 5 after one iteration that added `m.is_empty` on N-D arrays (as on every other container). Rarer libraries (`story`, `base64`, `crypto`, save data, OS and memory helpers) are placed in a later round. Audit, cold read and programs: [proposals/prelude-globals/round1.md](proposals/prelude-globals/round1.md).


### D73. Text units: regex offsets, code points, terminal columns

```dewy
m = line.find(regex(r"\d+")) or_throw
before = line[..m.start)                  # m.start counts characters, like find and slicing
cps = "é".code_points               # [0x65 0x301]
"日本 é!".display_width                    # 7: each CJK character takes 2 columns
printl(name.pad_end(12 unit='columns'))   # aligns a table of names with CJK and emoji
```

A sweep of 10 text programs (accents, decomposed marks, CJK, emoji, CRLF) found Dewy measuring text in three units without saying so. Indexing, `.length` and `find` count characters (grapheme clusters), but regex match offsets count UTF-8 bytes (documented in LANGUAGE.md, never decided), so `s[m.start..]` is silently wrong on non-English text. Code points have no member, so programs hand-decode UTF-8. Padding counts characters, so tables with CJK or emoji misalign; one program needed 35 lines to measure terminal width. CRLF being one character goes with D67 Q2 (its evidence covers `split`, `startswith` and the rest).

#### Q1. Regex offsets count characters

`m.start`, `m.end` and the start argument of `s.find(re start)` count characters, like `s.find("x")` and slicing; `m.byte_start` and `m.byte_end` give the UTF-8 byte offsets for `s.byte_slice`. Matches begin and end on character boundaries, as D67 Q2 proposes for `find`: `.` matches a whole character (an emoji family is one), and `"a\r\nb".find(regex(r"\n"))` is `Missing` while `r"\r?\n"` finds the pair.

- **Rec:** yes. Every mainstream language counts regex offsets in the unit its strings slice by. The character offsets are computed only when read, in one pass for `find_all`; ASCII text pays nothing. **Tested cold:** `byte_start` and `start_byte` read correctly by all three (4, 5, 5), `utf8_start` and `byte_offset` also correct (3–5), `raw_start` weak (2, 3, 2). **Reversible:** yes.

#### Q2. `s.code_points`

An `array<uint32>` of the text's Unicode scalar values (`"日本".code_points` is `[0x65E5 0x672C]`); a loop over it streams without building the array. With D72 Q6, `char(cp)` turns one back into text, proven valid for elements of `code_points`.

- **Rec:** yes, `code_points`. **Tested cold:** all six candidates read correctly; `code_points` 4, 4, 5; `codepoints` 4, 4, 5; `unicode_scalars` 4, 5, 5; `scalars` 4, 4 and one reader warning it could read as numeric scalars (it also means a 0-D value in Dewy's arrays); `runes` (Go's) and `utf32` 3–4. **Reversible:** yes.

#### Q3. `s.display_width`

The number of terminal columns the text occupies: CJK and emoji 2, combining marks and controls 0, everything else 1 (Unicode width tables; no ANSI escape parsing). The line editor already computes this privately; it would share the table.

- **Rec:** yes, `display_width`. **Tested cold:** every candidate read correctly; `display_width` 4, 4, 5; `cell_width` 3, 4, 4; `terminal_width` and `console_width` 2–5, with one reader suspecting the terminal window's width. **Reversible:** yes.

#### Q4. `unit='columns'` on padding

`pad_start`, `pad_end` and `pad_center` keep counting characters by default (so a padded line's `.length` is what you asked for, which grid code relies on), and `unit='columns'` pads to terminal columns instead. `fmt` widths keep counting characters.

- **Rec:** yes, `unit='columns'` (the `unit=` keyword is D55's). **Tested cold:** `unit='columns'` 3, 4, 4; `by='columns'` 3, 4, 4; `columns=true` 3, 4, 3; `display=true` weakest (3, 4, 2; one reader thought it also printed). **Reversible:** yes. **Against:** columns as the default, which would break `s.pad_end(w).length` and tie all padding to terminal width tables.

Taken without asking: regex matches prove their offsets in bounds (both units, byte offsets on UTF-8 boundaries), `replace(re callback)` keeps a literal pattern's group count, `s.byte_slice(start)` with one argument runs to the end, `s.graphemes` returns `array<char>` like `s.chars`, `"a\rb\r".lines` no longer drops a lone `\r`, `s.split("")` splits into characters rather than code points, and LANGUAGE.md says prominently that CR LF is one character.

Dogfooded: 12 programs (a log parser, a CJK and emoji table, a tokenizer, a CRLF CSV reader, an editor buffer, a word counter, LSP column math, diacritic stripping, a diff viewer, caret diagnostics, …), 60 of 60 marks at 5 after one iteration (proving `char(cp)` on code points, one-argument `byte_slice`, trailing CRLF in caret lines). Design, cold read and programs: [proposals/text-units/round1.md](proposals/text-units/round1.md).

**Evidence (2026-12-18):** a sweep porting Go and Rust packages wanted a character's code point for character classes and digit parsing (Rust `char::to_digit`, Go `unicode`) and proposed `ord(c)`; Q2's `code_points`, which applies to a char too, with D72 Q6's `char(cp)` as its inverse, covers it without a new name.


### D74. Module boundaries: re-exports, `_` privacy, project flags

```dewy
# net.dewy, a facade
$reexport import p"net_core.dewy"            # importers of net.dewy see net_core's names
from p"os.dewy" import (time_ns)             # private to net.dewy: net.time_ns is an error

# account.dewy
Account:type = [owner:string _balance:int64]  # _balance is private to this file

# config.dewy
$overridable const TRACE = false
# main.dewy
$override config.TRACE = true                # every module reading config.TRACE sees true
```

A sweep of five multi-file apps found three gaps. Importing `X` into module `b` also publishes it as `b.X` (lib/net.dewy relies on this, and it's the only way to re-export a generic or an overload set). A leading `_` hides a name only from `import …` of a whole module; `a._secret()` works. And LANGUAGE.md says the entry module overrides a build module's project flags, but nothing does that: overriding a `$shadowable const` in main.dewy only shadows it there, which is the decided meaning (a module shadowing `printl` mustn't change it for others).

#### Q1. Imports private to the importer; `$reexport` publishes

An ordinary import binds names only in the importing file. Prefixing any import form with `$reexport` also publishes what it imports: `$reexport from p"a.dewy" import (X as Y)`, `$reexport import p"svg.dewy" as svg` (a namespace). Generics, overload sets and types keep their identity through a re-export.

- **Rec:** yes, `$reexport`. **Tested cold:** `$reexport` 4, 5, 5; bare `reexport` the same; `$public`, `$expose` and `pub` 4, 4, 4; `export … import` 3–5. Your `export <things>` (discussion_points.md) wasn't used because `$export` is already the C-interop tag. **Reversible:** yes.

#### Q2. `_name` is private to its file; a tag shares within a library

A leading `_` on a top-level name or a record field becomes enforced: using it, importing it, or building such a record with literal syntax outside its file is an error (callers use the module's constructor functions). Files of one library share through a tag on the declaration, the field or the top of a file; the boundary is the library's folder (the one with `$lib.name`), the whole standard library, or for an app the declaring file's folder and below.

- **Rec:** yes, spelled `$package_only`. **Tested cold:** `$package_only` 3, 5, 5 and `$library_only` 3, 5, 4 read correctly; the round's `$internal` failed (one reader took it as file-private); `$folder_only` correct but names the app case only; `$shared` failed (read as shared everywhere). **Reversible:** tightening `_` later breaks callers, so it is cheapest now; the tag's spelling is reversible. **Against:** Python's convention (cheaper, but `BigInt._limbs` invariants can be bypassed).
- **Evidence (2026-12-13):** a sweep of three reusable libraries found that a validated type (`AirTemp`) can be built with literal syntax from outside, so a client can make a value the library never checked, and that client errors named the library's internal fields. This question covers both.

#### Q3. Project flags the entry module overrides

`$overridable const FLAG = default` declares a compile-time constant; `$override mod.FLAG = value` sets it for the whole program, in the places program-wide settings already go: the entry file's header, the top of a `main`, or the top of a `$test` (that test compiles with it). Flags are per module (`http.trace` and `db.trace` are different), typed and refinement-checked at the override, and fold like `$build.mode`. Overriding anywhere else is an error naming the allowed places; a flag declared without a default must be set by the entry.

- **Rec:** yes, `$overridable const` and `$override`. **Tested cold:** `$overridable const` 4, 5, 4; `$override config.X =` 3, 5, 5. The round's `$program const` failed (one reader took it as visible only to the main program) and `$program config.X =` was weak (2, 3, 2); `$config`, `$setting` and `$flag` read at 2–4. **Reversible:** yes. `$shadowable` keeps its lexical meaning.

Taken without asking: a module's public names are its own non-`_` declarations plus its `$reexport`s, and `m.X`, `from m import X` and whole-module imports all read that one list; whole-module imports never bring `_`, `__`, library-private names or `main`; diamond re-exports of one declaration don't collide; values with hidden fields still copy and compare.

Dogfooded: 12 multi-file programs (61 files: a network facade, a package index, private invariants, a CLI with config flags, per-test flags, a library with internal helpers, …), 60 of 60 marks at 5. The round proposed `$internal` and `$program const`; the cold read moved both recommendations. Design, programs and cold read: [proposals/module-boundaries/round1.md](proposals/module-boundaries/round1.md).


### D75. Concurrency library: `RwLock`, `Semaphore`, and `Busy` on channels

```dewy
let routes = rw_lock(dict<string Route>())
const tbl = @(routes.read)              # many readers at once; writing through it is an error
let slots = semaphore(8)
let permit = slots.acquire or_throw     # released when it goes out of scope
let sent = ch.try_send(x)               # Sent, or Full: no longer a spurious Busy
```

A sweep of 10 concurrent apps (Go, tokio and trio style) hand-rolled three things. A read-heavy cache serialized its readers behind `Mutex`; a crawler and a connection pool hand-built permit counting from channels (which leaked values, drew false deadlock warnings and couldn't do weighted permits); and a drop-policy publisher had to handle `Busy` beside `Full` from `try_send`. Following your rule, the round tried existing constructs first. A `Barrier` isn't needed: `parallel` covers phased stencils, and two or three channels cover start gates and lockstep phases (programs in the proposal).

#### Q1. `RwLock<T>`

`rw_lock(value)`; `@(rw.read)` lends a read-only place to any number of readers, `@(rw.write)` an exclusive one, `try_read`/`try_write` give `Busy`, and `lock_all(@a.read @b.lock)` mixes it with `Mutex` in the same lock-order checking (and `$no_deadlocks` certificates).

- **Rec:** yes. Measured on redfox (4-core wall, read-heavy cache): a reader-striped prototype ran 14.9 ms against 884 ms for `Mutex`, and 3–5× faster than a spinning mutex; an immutable snapshot swapped by version number was as fast for reads but copies the whole table on each write. **Tested cold:** `rw_lock` 4, 5, 5 and `read_write_lock` 4, 5, 5; `read`/`write` 4, 4, 4 (one reader noted `write` could look like performing a write); `read_lock`/`write_lock` 3–4; `shared_lock` weak. **Reversible:** yes.

#### Q2. `Semaphore`, with permits released automatically

`semaphore(n)`; `s.acquire` gives a `Permit` (or `Canceled`; optional `timeout=`), released at the end of its scope or early with `permit.release()`, and it can move into a spawned task. `s.acquire(k)` takes several at once and gives `ExceedsCapacity` instead of hanging when `k` is more than the total. `s.try_acquire` gives `Busy`; `s.available` counts free permits.

- **Rec:** yes, and no `Barrier`. **Tested cold:** `semaphore` 4, 5, 5; `acquire`, `try_acquire`, `release` and `available` 4–5; `Permit` 3, 4, 4 (`Lease` weaker, read as expiring); `ExceedsCapacity` 4, 4, 4 (`OverCapacity` ambiguous); `capacity_limiter` and `permit_pool` also read correctly; `limiter` was read once as a rate limiter. **Reversible:** yes.

#### Q3. No spurious `Busy` from channels (amends D3c)

Your D3c: a non-waiting `mpmc` attempt that collides with another task returns `Busy` rather than a misleading `Empty`. The round measured the cost of that collision: `Busy` came back on 19% of `try_send` calls under contention, and on 16% of calls to a 65,536-slot channel that was never full, so drop-policy code dropped messages it had room for. Retrying the internal compare-and-swap instead costs no instructions when uncontended. With this, `try_send` gives `Sent`/`Full`/`Closed` and `try_receive` the value, `Empty` or `Closed`, and `Busy` stays only on locks and semaphores (`try_lock`, `try_read`, `try_write`, `try_acquire`).

- **Rec:** yes. Hard real-time code that can't afford a retry loop uses `spsc`, which is wait-free. **Reversible:** yes.

Also found: the library `Mutex` sleeps 1 ms when contended, which made it 10× slower than a spinning lock on the 4-core benchmark; that is being fixed as a performance bug. Dogfooded: 12 programs (a cache with background refresh, a phased stencil, a rate-limited crawler, a connection pool, pub/sub with slow consumers, a bounded worker pool, …), 60 of 60 marks at 5; the three written only with existing constructs compile and run today. Design, measurements and cold read: [proposals/concurrency-library/round1.md](proposals/concurrency-library/round1.md).

### D76. A type name in an object pattern: `EAdd[left right]`

```dewy
Expr:type = EAdd | EMul | ENeg            # EAdd and EMul both have [left:int right:int]

eval = (e:Expr):>int => match e {
    EAdd[left right] => left + right      # proposed: the type and its fields in one arm
    EMul[left right] => left * right
    [operand] => -operand                 # today: fields alone pick the member when they're unique
}
```

A match arm can already pick a union member by its fields alone, `[op:"+" left right] => …`, when only one member has those fields. When two members share their field names, as many syntax-tree and message types do, today's arm is `a:EAdd => a.left + a.right`, and the plain `[left right]` pattern gives "several members of EAdd | EMul have the fields this pattern names". This lets a type name come before an object pattern, mirroring how the value is built (`EAdd[left=1 right=2]`). Fields inside follow the existing pattern spelling (`op:"+"`, not `op="+"`), and nested patterns compose (`EAdd[left:EInt[value:0] right]`).

- **Rec:** yes. It came from a sweep of seven language tools written in Dewy (lexer, parser, interpreter, VM, formatter, type checker), where this was the one place Rust and OCaml read clearly shorter. **Reversible:** yes. **Not yet dogfooded or tested cold** beyond that sweep; it's a pattern form, not a new name.

### D77. Adding up unknown `int64` values in a loop

```dewy
total_of = (xs:array<int64>):>int64 => {
    let total:int64 = 0
    loop x in xs total += x         # compiles today; for [int64.max int64.max 5] it returns 3
    return total
}
```

#### Q1 (a). Does the counter assumption cover any `int64` step, or only a bounded one?

Your 2026-10-23 rule: a 64-bit counter or accumulator that "grows by a bounded amount per iteration" is assumed not to overflow. The compiler takes any `int64` step as bounded, so two large values from a file wrap around to a wrong total with no error or warning. `sum(xs)` into an `int64` is already a compile error for the same array.

With this, a step needs a real bound of at most 32 bits: a small constant, a narrower type (`array<int32>`), or a proven range. The same limit covers array cells (`d[i] += x`, `d[i] = d[i-1] + x`). `count += 1`, `total += xs.length` and `total += x` over `int32`s keep compiling with nothing to prove. An unknown `int64` step becomes a compile error, fixed by making the total an exact `int` (`let total = 0`, and the function's result too if it returns it), or by bounding the values where they're declared (`dx:int8`, `array<0..50>`).

- **Rec:** yes. It matches `sum`, and a silent wrong answer is worse than an error with a short fix. **You give up:** `let total:int64 = 0` followed by `total += x` over plain `int64`s compiling as is. **Reversible:** yes.
- **Why 32 bits:** overflowing takes at least two billion additions of the largest value, which real data won't reach but a loop written to do it can, in seconds. The stricter choice is 16 bits (over a day of nothing but adding), which would also reject `int32` totals.
- **Lengths count as bounded:** memory keeps an array's or string's length small, so `total += line.length` needs nothing. Without this, 6 more places break.
- **Measured** at 32 bits: 58 places stop compiling: 37 of 8,937 test cases, 10 of 190 ladder programs (11 places), 4 of 550 site examples, 1 in `examples/`, and 5 in about 920 AoC-style test programs. None of the benchmarks or AoC solutions break. At 16 bits it's 61. Of the 58, 11 add up real outside data, where the error is deserved; 39 are values that are small in practice but typed plain `int64`; and 8 are function results, some of which the compiler could work out itself with prover work.
- **Rejected:** adding a run-time overflow check to these steps. It breaks nothing, but it can stop a program by default, against your no-traps rule.

### D78. `()` on a zero-argument call that changes something

```dewy
let next = queue.pop()      # changes queue: keeps ()
let size = queue.length     # reads only: bare
c.advance()                 # a method that moves c on and returns its new position
```

#### Q1 (a). Should a zero-argument call that changes what it's called on keep `()`, even when it returns a value?

Your rule: a void zero-argument call keeps `()`, a value-returning one drops it, "because it should be clear that a side effect happens". A call that both changes something and returns a value falls between the two. Today a user's `c.advance()` is told "drop the `()`", while the library's `xs.pop()` isn't, and `xs.pop` without them is accepted too.

With this, a zero-argument call that changes its receiver (or a place passed with `@`) keeps `()`: `xs.pop()`, `s.pop()`, `it.next()`, `c.advance()`. Written bare, it warns "keep the `()`: it changes `xs`". Reading calls (`xs.length`, `now`, `m.transpose`) stay bare.

- **Rec:** yes. It is your rule's own reason applied to the calls in between. **Reversible:** yes, it's a warning. **You give up:** `xs.pop` and `s.pop` without parentheses, which LANGUAGE.md shows in places. **Meanwhile:** the "drop the `()`" warning no longer fires on such calls.

### D79. Renaming and copying onto an existing file

```dewy
p"draft.txt".rename(p"final.txt") or_throw                    # FileExists if final.txt is already there
p"draft.txt".rename(p"final.txt" overwrite=true) or_throw     # replaces it, in one step
```

#### Q1 (b). Should `rename` and `copy_to` refuse to replace an existing target unless told to?

Today both silently replace the target, as Python's `os.rename` and Go's do. A batch-rename program in a sweep of 10 programs had to check for the target first, which another program can race. With this, both give the existing `FileExists` failure when the target is there. The operating system enforces it in the same step (`renameat2` with `RENAME_NOREPLACE` on Linux, the non-replacing move on Windows), so there is no gap between the check and the move. `overwrite=true` keeps today's behaviour.

- **Rec:** yes. Replacing a file nobody meant to replace loses data, and your rule makes the unsafe choice the one you ask for. **Reversible:** yes. **You give up:** `p.rename(q)` onto an existing `q` needs `overwrite=true`. **Not tested cold or dogfooded**; .NET's `File.Move` and `File.Copy` take the same `overwrite` flag.

### D80. Command-line arguments and names that aren't valid text

```dewy
main = (argv:array<string>) => …       # an argument that isn't valid UTF-8: stops before main, naming it
main = (argv:array<Path>) => …         # file names arrive exactly as the OS gave them
home = env("HOME") ?? "/tmp"           # not valid UTF-8: InvalidUtf8, so ?? still applies
loop name in dir.list { … }            # each name a Path
```

Linux file names, arguments and environment values are bytes, and some aren't valid UTF-8. Today they arrive in a `string`, which round-trips but stops the program at its first text operation. A `Path` now keeps the OS's bytes (so `walk` and `glob` handle any file), and `string` stays valid UTF-8 always.

#### Q1 (a). `argv`

Should `main = (argv:array<string>)` stop before `main` with "argument 2 is not valid UTF-8", as Rust's `args()` does, while `main = (argv:array<Path>)`, and argparse fields typed `Path`, keep the bytes?

- **Rec:** yes. Text arguments stay plain strings; file arguments are the ones that can be bad, and they're declared as paths. **Reversible:** yes.

#### Q2 (a). `env`

Should `env("X")` give `InvalidUtf8` beside `none` when the value isn't text?

- **Rec:** yes. `env("X") ?? default` works unchanged. **Reversible:** yes.

#### Q3 (a). `list`

Should `dir.list` give each entry as a `Path` (documented today as names), so a badly named file can still be opened, renamed or deleted?

- **Rec:** yes. `"{name}"` shows it, with `\xFF` escapes for bad bytes. **Reversible:** yes.

Considered: replacing bad bytes with U+FFFD (the file can't be reopened, dangerous for delete and rename), and letting `string` hold bad bytes (every text operation would have to tolerate them). Neither tested cold nor dogfooded; no new names.

### D81. What a library can require: ordered keys and bounded floats

```dewy
SortedMap:type = <K of Ordered V>[ … ]       # SortedMap<Point int> with no order on Point: error at that line
celsius = (t:float64<(>=? -273.15)>) => …     # a float with a bound, as integers already take
dose = (q:(float64 * Mass)<(>? 0kg)>) => …    # and a quantity
```

A sweep that wrote three reusable libraries (collections, parser combinators, validated measurements with units), each with two clients, found two things a library can't say today. Library code averaged 3.6 errors per 100 lines, against about 1 for applications.

#### Q1 (c). `Ordered`

`<T of Number>` already constrains a type parameter. Should `Ordered` name the types with an order (numbers, text, records that define `__lt__`, and arrays and groups of them), so `<K of Ordered>` reports a key type with no order where the client names it, instead of deep inside the library?

- **Rec:** yes. **Tested cold** (three readers): `Ordered` read correctly by all three (confidence 3–4), `float64` included. Dropped: `TotallyOrdered` (all three expected it to exclude floats, though Dewy orders floats totally), `Comparable` (split between equality and ordering), `Sortable` and `Orderable` (vaguer). Cold read: [proposals/library-authors/coldread-r61.md](proposals/library-authors/coldread-r61.md). **Reversible:** yes.

#### Q2 (a). Bounds on floats and quantities

Should `float64` and `float32`, and quantities with units, take the refinement spelling integers have, with constants as bounds and NaN failing every bound? D52 left floats out on purpose: with this, `x:float64<(>=? 0.0)>` is proved from a guard such as `if x >=? 0.0`, and a computed value from its operands only where IEEE rounding can't break the bound.

- **Rec:** yes. A NaN never satisfies a bound, so a refined float is never NaN, which makes this stricter than `$no_nan` and local. **Reversible:** yes. **Not dogfooded** beyond the sweep.

### D84. `is_ascii`, `bit_length` and `quoted`

```dewy
if not url.is_ascii { return ValueError["non-ASCII URL {url.quoted}"] }   # non-ASCII URL "bü.de"
let width = (mask xor 0xffffffff).bit_length        # 37.bit_length is 6
printl"skipped {line.quoted}"                        # skipped "garbage\tline": the tab shows
```

A sweep that ported 18 pure-Python stdlib modules (urllib.parse, ipaddress, graphlib, json and others) wrote each of these by hand: a byte loop for `isascii`, a shift loop for `bit_length`, and quotes typed around `{name}` that hide tabs, quotes and trailing spaces in messages.

#### Q1 (c). `text.is_ascii`

True when every character is ASCII, and true for `""` (Python and Rust agree). Unlike `is_alpha` and its family, which are false for empty text; the guide notes the difference beside them.

- **Rec:** yes. **Tested cold** (three readers): `"naïve".is_ascii` false (5, 4, 5); all three expected `"".is_ascii` to be true (4, 4, 5).

#### Q2 (c). `x.bit_length`

The number of bits needed for the value without leading zeros: `37.bit_length` is 6, `0.bit_length` is 0, a negative counts its magnitude (Python's rule). On `int` and every fixed-width integer; on a fixed width it is proven in `0..width`, and for `x >=? 0` equals `width - x.leading_zeros` (D71 Q1).

- **Rec:** yes. **Tested cold** on an `int64` holding 37: `bit_length` read as 6 by all three (4, 3, 4); `bits_needed` (4, 2, 3) and `significant_bits` (2, 2, 3) also read correctly but less surely. Dropped: `bit_width`, which two readers took as the type's width, 64 (C++ uses it for the value's bit length).

#### Q3 (c). `x.quoted`

The text as Dewy writes it inside a structure: double quotes, with escapes (`"a\"b\tc"`). Every type has it, giving the form the value prints with inside an array, so generic code quotes text and prints a number as a number: graphlib's `f"node {node!r} was not added"` becomes `"node {node.quoted} was not added"` for any node type.

- **Rec:** `quoted`. **Tested cold:** `quoted` read as quoted with escapes by all three (3, 3, 3; one unsure whether it escapes, which is the documented behaviour); `repr` also correct (4, 2, 4; one reader expected Python's single quotes), kept as the alternative; `debug` correct (3, 3, 3). Dropped: `fmt'q'` (Go's `%q`; correct but at 2, 1, 2), `literal` (one reader took it as regex escaping) and `escaped` (all read it without the quotes).

Dogfooded with D85 (14 programs); design, cold read and programs: [proposals/library-surface/domainsweep11-r1.md](proposals/library-surface/domainsweep11-r1.md).

### D85. Regex: named groups, a match at a position, and groups that took no part

```dewy
const NUMBER = regex(r"(-?\d+)(\.\d+)?([eE][-+]?\d+)?")
let m = s.match_at(NUMBER idx) or_throw          # starts exactly at idx, or Missing
let [integer frac exp] = m.groups                 # integer:string; frac, exp:string?
if frac is? none and exp is? none { return int(integer) or_throw }

const LINE = regex(r"\[(?<section>[^\]]+)\]|(?<key>[^=]+)=(?<value>.*)")
let key = m.group("key")                          # string?: one branch of the alternation
```

The same sweep ported json's scanner, string.Template, urllib.parse and an INI-style reader. Today a group that takes no part reads as `""`, so string.Template can't tell its empty `invalid` group from no match, and urlsplit can't tell `http://h/?` (an empty query) from `http://h/` (none). An anchored scan had to `find` from the position and test `m.start =? idx`, which is quadratic, and a first draft of a tokenizer that left the test out silently skipped a bad character.

#### Q1 (c). `m.group("name")`

Reads a named group (`(?<name>…)`), typed as in Q3; named groups also count in `m.groups` by position. A literal pattern without that name is a compile error; a run-time pattern gives `Missing`.

- **Rec:** `m.group("name")`. **Tested cold:** `m.group("year")` read correctly by all three (4, 3, 5), `m.named["year"]` (3, 3, 5) and `m["year"]` (3, 3, 5) too. Against `m["year"]`: it invites `m[0]`, the whole match in Python but the first group in Dewy's `groups`. Dropped: `m.year` (clashes with `start`, `end`, `text`) and `m.groups["year"]` (two readers took `groups` as positional only).

#### Q2 (c). `s.match_at(re pos)`

A match that starts exactly at `pos` (default 0, so `s.match_at(re)` is Python's `re.match`), or `Missing`. `pos` counts as `find`'s start does (characters under D73 Q1).

- **Rec:** `match_at`. **Tested cold:** read as anchored by all three (3, 2, 4); `s.find(re pos anchored=true)` equally (3, 2, 4), the alternative. Dropped: `find_at` (all three read it as a search from `pos`) and `match(re pos)` (`match` is a keyword). Considered: `\G` in the pattern (PCRE, Java, .NET), which RE2-family engines lack and which stops a pattern being reused for search.

#### Q3 (a). A group that took no part is `none`, only where it can miss

For a literal pattern, `m.groups` is a tuple typed by the pattern: a group inside `?`, `*`, `{0,…}`, an optional group or one branch of an alternation is `string?`, none when it took no part; every other group is `string`, so the common path needs no handling. A run-time `Regex` gives `array<string?>`. Replaces today's `""` (documented in LANGUAGE.md); `replace(re "$2")` still substitutes `""`.

- **Rec:** yes. This is Swift's typed regex captures. The sweep proposed `string?` for every group, as Python, Rust and TypeScript type them; on the 14 programs that adds 12 `?? ""` lines for groups that can't miss.
- **Taken without asking:** the compiler narrows by participation: groups that always take part together narrow together (after `key isnt? none`, `value` is `string`), and when every branch of a non-optional alternation has a group, exactly one branch's groups take part. The typed tuple also carries the group count, which cost the sweep 8 errors when a `Match` passed through a helper or callback.

Dogfooded: 14 programs (a JSON number scanner, string.Template, a log scanner, urlsplit, semver, PNG chunks, a DNS query, quoted-printable, CIDR parsing, an INI reader, a tokenizer, a run-time grep, MessagePack, durations), 70 of 70 marks at 5 after one iteration that added the two narrowing facts (an INI value and a tokenizer's last branch needed `?? ""` before it). Every program's today form compiles and runs. Design, cold read and programs: [proposals/library-surface/domainsweep11-r1.md](proposals/library-surface/domainsweep11-r1.md).

### D86. A truncating integer quotient: `div(a b kind='trunc')`

```dewy
let tax  = div(cents * bps 10000 kind='trunc')        # C's `/`: a refund's tax cancels its sale's
let h    = div(minutes 60 kind='trunc')               # -330 minutes: -5 h …
let m    = mod(minutes 60 kind='trunc')               # … and -30 min (floored: -6 h and +30)
let q    = div(a b)                                    # kind='floor', the same as a // b
let both = a.divmod(b kind='euclid')                   # Rust's div_euclid and rem_euclid
```

A sweep porting Go and Rust programs needed C's, Go's and Rust's integer `/`, which rounds toward zero. Dewy has that remainder (`mod(a b kind='trunc')`) but no quotient; today it is `(a - mod(a b kind='trunc')) // b`, since `trunc(a / b)` goes through a float.

#### Q1 (c). `div` with `mod`'s kinds

`div(a b kind='floor'|'trunc'|'euclid')` gives the quotient that goes with `mod`'s remainder of the same kind, so `a =? b * div(a b kind=k) + mod(a b kind=k)`. `kind='floor'` is the default and equals `a // b`. It takes the same operands as `mod`, with a divisor proven nonzero, and stays a global beside `mod` under D72. `a.divmod(b)` takes the same `kind=` (floored by default, as today).

- **Rec:** yes. **Tested cold** (three readers, the value of `f(-7 2)`): `div(-7 2 kind='trunc')` read as -3 by all three (5, 4, 5), `(-7).divmod(2 kind='trunc')` as (-3, -1) (5, 3, 4), and the floor and euclid kinds correctly (2–5). `div_trunc` read as well (5, 3, 5) but would split the family between a keyword and a suffix; `trunc_div` was flagged as easy to confuse with `div_trunc`; `quot` was correct but weak (3, 3, 3; "doesn't state the rounding"). A bare `div(-7 2)` was read as -4, the proposed default, by all three, though without confidence.
- **Taken without asking:** `div` gets `//`'s bounds (`n // 100` of a value up to 999 indexes a 10-element array; every kind equals `//` for non-negative operands), and `mod`'s `trunc` and `euclid` remainders get theirs, which they lack today. Integer `/` stored in an integer gets a message naming `div(a b kind='trunc')` beside `//`.
- **Unblocks:** C, Go and Rust integer `/` in ports, exactly and with bounds the prover keeps.

Dogfooded: 5 programs (Go's `FormatInt`, a C fixed-point tax, Rust's division table, Go's `±HH:MM` offsets, C text centring), 24 of 25 marks at 5; the 4 is `divmod`'s existing record result (`[quotient as h remainder as m]`), outside this question. Cold read and programs: [proposals/library-surface/domainsweep12-r1.md](proposals/library-surface/domainsweep12-r1.md).

### D87. The last position of a value: `xs.last_index_of(x)`

```dewy
let slash = path.last_index_of(b'/') ?? -1          # Go's path.Split: everything turns on the last '/'
let nl = buffer.last_index_of(b'\n') ?? continue    # complete lines up to the last newline
let kept = [loop i in 0.. and s in xs if xs.last_index_of(s) =? i s]   # keep each value's last occurrence
```

A sweep porting Go and Rust programs needed the last position of a value in an array (Go's `LastIndexByte`, Rust's `rposition`) and wrote the same 8-line search from the end five times. `xs.index_of(x)` gives the first position.

#### Q1 (c). `last_index_of`

`xs.last_index_of(x)` gives the last position of `x`, or `Missing`, as `index_of` does. It follows D38: snake_case under Q1, and under Q2 the partner `index_of` has in JavaScript, Java, Kotlin, C# and Swift, whichever name D10 Q7 gives text's `rfind`.

- **Rec:** yes. **Tested cold** (three readers, `[5 3 5 9]` and 5): `last_index_of` read as 2 by all three (5, 4, 5); `index_of(x from_end=true)` (4, 4, 3) and `rindex_of` (4, 3, 3) also read correctly, though one reader wondered whether either counts from the end. Dropped: `find_last` (all three unsure between the index and the element; `find` on arrays already gives an element, so arrays shouldn't copy text's name), and `last_index` and `index_of_last` (read as the final index, 3).
- **Taken without asking:** the result is below `xs.length`, as `index_of`'s is, and when both searches of one array for one value succeed, `index_of <=? last_index_of`.
- **Unblocks:** path splitting, suffix scans and buffered line reading without a helper.

Dogfooded: 5 programs (Go's `path.Split`/`Base`/`Ext`, an undo log, keep-last deduplication, a sensor log, buffered lines), 25 of 25 marks at 5. Cold read and programs: [proposals/library-surface/domainsweep13-r1.md](proposals/library-surface/domainsweep13-r1.md).

### D88. Case tests on text: `is_upper` and `is_lower`

```dewy
if name.is_upper { kind = 'constant' }               # "MAX_SIZE" true, "A1" true, "123" false
let shouting = [loop w in words if w.is_upper w]
```

A sweep porting JavaScript and Swift libraries needed a case test. Dewy has `is_alpha`, `is_digit`, `is_space` and `is_alnum`; the port compared with `.lower` instead (`c =? c.lower`), which also passes digits and spaces.

#### Q1 (c). `is_upper` and `is_lower`

True when the text has at least one cased character and every cased character is upper (or lower) case, Python's `isupper` and `islower`: `"A1".is_upper` is true, `"123".is_upper` and `"".is_upper` false. Unicode's cased property, a grapheme at a time, as the family's classes are.

- **Rec:** `is_upper` and `is_lower`, with no `is_uppercase` alias. **Tested cold** (three readers): `is_upper` (3, 4, 4) and `is_lower` (3, 2, 4) read correctly by all three, as did `is_uppercase` and `is_lowercase` (3, 4, 4 each); the short forms match `is_alpha` and the existing `.upper`/`.lower`. Two readers said both spellings together would make them wonder whether they differ. Two of three expected `"123"` to be false, Python's rule.
- **Unblocks:** case tests in ports (Swift `isUppercase`, Python `isupper`, JavaScript `c === c.toUpperCase()`) without a `.lower` comparison.

Not dogfooded (two predicates in an existing family). Cold read: [proposals/library-surface/domainsweep14-r1.md](proposals/library-surface/domainsweep14-r1.md).

---

## P4: open-ended

### D21. Packages (#78)

Dependencies live in one flat `libs/` beside the program and use ordinary path imports. An optional `dewy add/update/audit` tool manages them; the compiler never fetches, and there is no lockfile, registry or solver.

#### D21a. A library's own dependency

```dewy
from p"@root/libs/geom/lib.dewy" import Point   # a: main file's folder
from p"@libs/geom/lib.dewy" import Point        # b: shorter
from p"../geom/lib.dewy" import Point           # c: relative sibling
```

How should a library name a dependency so the path works both in its own repository and under a program's `libs/`? (a) follows `@lib`; (b) is one letter from Dewy's own `@lib`; (c) needs flat libraries and puts the dependency outside the library's own repository.

**Rec:** (a).

#### D21b. Metatag names

```dewy
# libs/shapes/lib.dewy (author)
$dewy.version = '0.1.0'
$lib.name = 'shapes'
$lib.version = '1.2.0'
$lib.license = 'MIT'
$needs(name='geom' url='https://github.com/someone/geom' min='2.0.0')
# libs.dewy (tool)
$vendor(name='shapes' url='https://github.com/someone/shapes' commit='9f2c…' digest='sha256:…')
```

Use these metatag names for the library author's `lib.dewy` metadata and the tool-written `libs.dewy` pin (commit and digest)?

Full reasoning: `proposals/packages/synthesis.md`. Flat layout, author metadata and consumer pins are taken unless you object.
