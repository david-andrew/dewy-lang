# Concurrency library gaps, round 1

Three questions from writing ten real concurrent applications (the concurrency sweep): read-mostly shared state (`RwLock<T>`), phase and permit coordination (`Barrier` and `Semaphore`), and spurious `Busy` from `try_send`/`try_receive`.

**Status:** Dogfooded in 12 concurrent programs ([dogfood.md](dogfood.md), 300/300 after iteration; 3 existing-construct programs compiled and ran with 0 warnings on `redfox`). Candidate names are collected shuffled in [coldread-r60.md](coldread-r60.md) for a cold-read pass before anything enters `open_decisions.md`.

---

## Q1. Read-mostly shared state: add `RwLock<T>`

```dewy
let routes = rw_lock(dict<string Route>())

# Many readers run concurrently through read-only places (`const @T`):
resolve = (routes:RwLock<dict<string Route>> path:string):>Route | Missing => {
    const tbl = @(routes.read)
    tbl.get(path) ?? Missing
}

# Writers mutate in place through an exclusive place (`@T`):
set_route = (routes:RwLock<dict<string Route>> path:string r:Route):>void => {
    let tbl = @(routes.write)
    tbl[path] = r
}

# Multi-lock acquires any mix of RwLock reads/writes and Mutexes in canonical order:
let [tbl stats] = @(lock_all(@routes.read @metrics.lock)) or_throw
```

Turn this on, and shared read-mostly state gets a library lock `RwLock<T>` (`rw_lock(value)`). `@(rw.read)` lends a shared **read-only place** (`const @T`, bound with `const`, matching `const view = @route`); any write through it is a compile error. `@(rw.write)` lends an exclusive mutable place (`@T`, bound with `let`), and `@(rw.try_read)` / `@(rw.try_write)` return `Busy` without waiting. `lock_all` extends to `@rw.read`, `@rw.write`, and `@m.lock` alongside plain `m`. Every `RwLock` joins the compiler's existing zero-annotation lock-order checker and `$no_deadlocks` certificates in the same graph as `Mutex`: re-acquiring the same `RwLock` in any mode (including `read` inside `read`) or inverting two locks' order (including `rw1.read → rw2.read` vs `rw2.read → rw1.read`) is a compile error, preventing writer-preference deadlocks at compile time.

Should Dewy add `RwLock<T>` with `rw_lock`, `@(rw.read)` / `@(rw.write)` / `@(rw.try_read)` / `@(rw.try_write)`, and mixed `lock_all`?

- **Rec:** yes. Existing constructs cannot replace it without severe performance or ergonomic cliffs (measurements below). Use a fair/writer-preferring, reader-striped internal representation so short reads scale across cores and writers never starve. Candidate spellings (`RwLock`/`rw_lock`/`rwlock`/`SharedLock`/`ReadWriteLock`, `read`/`write` vs `read_lock`/`write_lock`) are queued in [coldread-r60.md](coldread-r60.md) for a cold read.
- **Reversible:** before release (adding a prelude type is additive; names are freely reversible before release; internal striping is a representation choice).
- **Unblocks:** read-heavy caches, routing/config tables, pub/sub subscriber registries, and in-memory indices with incremental updates under `$no_deadlocks`.

### Why existing constructs fall short (measured on `redfox`, 8-core desktop, release builds)

Benchmarks live in `bench/b1..b6` (`bench/run_bench.py`), comparing four existing-construct designs against two `RwLock` prototypes (single-word and 8-stripe cache-line-padded) and a spin-only `Mutex` control (isolating genuine read-parallelism from stdlib `Mutex`'s current 1 ms `__task_pause` backoff):

- **`1t_short`**: single-threaded, 200k × 1 dict lookup + 20 refreshes (64 keys), exact user-space instructions (`count-instructions`, non-multiplexed).
- **`1t_med`**: single-threaded, 20k × 32 dict lookups + 20 refreshes (64 keys), exact user-space instructions.
- **`4c_short`**: 4 readers × 100k × 1 lookup + 5 ms refresher, median wall time of 5 runs after 1 warmup (`redfox`).
- **`4c_med`**: 4 readers × 10k × 32 lookups + 5 ms refresher, median wall time of 5 runs (`redfox`).
- **`4c_inc`**: 2048-key cache, 4 readers × 10k × 16 lookups + 200 single-key updates, median wall time of 5 runs (`redfox`).

| Approach (host: `redfox`) | `1t_short` (insns) | `1t_med` (insns) | `4c_short` (ms) | `4c_med` (ms) | `4c_inc` (2048 keys, ms) |
|---|---:|---:|---:|---:|---:|
| `Mutex<CacheState>` (stdlib) | 112.5M (1.00×) | 99.2M (1.00×) | 884.0 ms (1.00×) | 187.4 ms (1.00×) | 173.1 ms (1.00×) |
| `Mutex` + COW snapshot copy | 135.1M (1.20×) | 96.7M (0.97×) | 933.7 ms (0.95×) | 140.8 ms (1.33×) | 129.2 ms (1.34×) |
| Spin-Mutex control (no 1 ms pause) | 43.2M (0.38×) | 89.7M (0.90×) | 83.0 ms (10.7×) | 46.2 ms (4.06×) | 26.4 ms (6.55×) |
| Channel-fed owner task | 1,628M (14.47×) | 320.5M (3.23×) | 613.9 ms (1.44×) | 105.5 ms (1.78×) | — |
| Atomic ver + per-reader local snapshot | 28.3M (0.25×) | 71.4M (0.72×) | 12.6 ms (70.0×) | 12.7 ms (14.8×) | 18.1 ms (9.57×) |
| Single-word `RwLock` (proto) | 49.9M (0.44×) | 90.2M (0.91×) | 86.0 ms (10.3×; 0.97× spin) | 12.9 ms (14.5×; 3.57× spin) | 8.9 ms (19.5×; 2.97× spin) |
| Reader-striped `RwLock` (proto) | 54.9M (0.49×) | 91.2M (0.92×) | 14.9 ms (59.2×; 5.56× spin) | 13.1 ms (14.3×; 3.52× spin) | 7.9 ms (22.0×; 3.36× spin) |

What the data shows:
1. **Channel-fed owner task:** 14.5× instructions on short reads, serializes all readers through one thread, and triggers 3 false channel-wait warnings on reply channels inside messages.
2. **COW snapshot out of `Mutex`:** 0.95×–1.34× of `Mutex` (worse on short reads due to mutex contention plus per-read dict refcount bouncing, and triggers full COW dict clones on incremental updates).
3. **Atomic version + per-reader local snapshot:** fast for whole-snapshot swaps in long-lived stateful reader tasks (`12.6 ms`), but cannot be used by stateless request handlers or helper functions, requires reader boilerplate, and is **2.3× slower** than reader-striped `RwLock` on incremental single-key updates (`18.1 ms` vs `7.9 ms` at 2048 keys, growing O(N) with table size because readers pin old COW snapshots).
4. **Reader-striped `RwLock`:** beats even an optimal spin-only mutex by **3.4×–5.6×** across all three 4-core regimes (14.3×–59.2× over stdlib `Mutex`), works for stateless callers, does O(1) in-place writes, and certifies under `$no_deadlocks`. *(Side discovery outside this scope: stdlib `Mutex`'s 1 ms `__task_pause` backoff and drop-shield overhead explain the 10× gap between stdlib `Mutex` and the spin-mutex control.)*

---

## Q2. `Barrier` and `Semaphore`: omit `Barrier`, add `Semaphore`

```dewy
# Semaphore: RAII Permit caps concurrent work across endpoints, pools, or weighted budgets.
let pool_slots = semaphore(8)
let budget = semaphore(64)       # 64 KB in-flight memory budget

fetch = (url:string limit:Semaphore):>Response | HttpError | Canceled => {
    let permit = limit.acquire or_throw     # auto-releases at block end on return, or_throw, or Canceled
    http.get(url)
}

# Load shedding (non-blocking), weighted acquire (never hangs on n > capacity), and task transfer:
let fast = gate.try_acquire ??<Busy> return Response[503 "overloaded"]
let mem  = budget.acquire(chunk.length timeout=200ms) or_throw   # ExceedsCapacity if chunk > 64 KB
spawn(g) run_job(job (limit.acquire or_throw))                   # Permit moves into task, drops on exit
```

Turn this on, and Dewy adds **`Semaphore`** (`semaphore(permits)` with `permits >? 0`) returning a move-only RAII **`Permit`** (auto-released by `$__drop__` on every exit, or early via consuming `permit.release()`), with `acquire` (`Permit | Canceled`, optional `timeout=`), weighted `acquire(n)` (`Permit | ExceedsCapacity | Canceled`), non-blocking `try_acquire` (`Permit | Busy`), `available`, `capacity`, and `@sem.acquire` in `select`. Dewy does **not** add `Barrier`: bulk-synchronous compute phases already use `parallel` loops, one-shot start gates use two channels (`ready` + `start.close()`), and rare cyclic waiting-lane phases use a 3-channel double-turnstile (`go_even`, `go_odd`, `arrived`).

Should Dewy add `Semaphore` (with RAII `Permit`) and omit `Barrier`?

- **Rec:** yes — add `Semaphore`, omit `Barrier`. Candidate names (`Semaphore`/`semaphore` vs `Limiter`/`CapacityLimiter`/`PermitPool`, `Permit` vs `Lease`, `ExceedsCapacity` vs `OverCapacity`) are in [coldread-r60.md](coldread-r60.md) for a cold read. Note that `Limiter` is ambiguous with a rate limiter (Go's `rate.Limiter`), whereas `Semaphore` is universal across Rust, Python, Java, Go (`x/sync`), and C++.
- **Reversible:** before release (`Barrier` stays additive if real code ever demands it; `Semaphore` names are freely reversible before release).
- **Unblocks:** lazy connection pools, per-host crawler concurrency caps, shared downstream API limits across endpoints, non-blocking load shedding, backpressure-before-spawn, and deadlock-free weighted memory budgets.

### Side-by-side: idiomatic channel/`parallel` vs proposed types

#### (a) Why `Barrier` is NOT needed

| Pattern | Idiomatic `parallel` / channels (runs today, 0 warnings) | Proposed `Barrier` |
|---|---|---|
| Bulk-synchronous stencil (`programs/02_stencil_phases.dewy`) | `loop _ in [0..steps) { let parts = [parallel t in [0..tiles) step_tile(cur lo hi)]; ... }` — **3 lines**, zero locks, work-stealing across any core count, `$no_deadlocks` certified. | Still needs 2 shared state `Mutex`es, fixed worker count, leader election, and **two** `b.wait` calls per step (one after compute, one after swap); uncertifiable under `$no_deadlocks`. |
| One-shot start gate (`programs/10_start_gate_benchmark.dewy`) | `ready = channel<bool>(n)`, `start = channel<bool>(1)`: coordinator receives `n` from `ready`, calls `start.close()` (broadcasts to all N waiters at once). **4 lines**, cancellable, 0 warnings. | Same length, but hangs forever if 1 of N tasks returns early without calling `b.wait`. |
| Reusable cyclic waiting-lane actors (`programs/11_lockstep_protocol_sim.dewy`) | 3-channel double-turnstile (`go_even`, `go_odd`, `arrived`): works for any N workers, coordinator owns phase aggregation with **0 locks**, **1 wait/phase**, **0 warnings**. | Needs `Barrier` + shared `Mutex` + leader branch + 2 waits/phase + broken-barrier error state if any peer exits early. |

#### (b) Why `Semaphore` IS needed (and where channels stay better)

| Pattern | Idiomatic channel version | Proposed `Semaphore` |
|---|---|---|
| Token-bucket rate limiter (`programs/03_rate_crawler.dewy`) | `tokens = channel<bool>(burst)`, ticker does `tokens.try_send(true);`, worker does `tokens.receive ??<Closed> break or_throw;`. **Channel wins** (natural producer-consumer queue; clean once Q3 removes `Busy`). | Awkward (would require leaking permits via `forget()` and manual capped refill). Keep channels for rate limiting! |
| Single-loop bounded worker pool | `$parallel.max_concurrent = 8` on `parallel job in jobs { ... }` (already accepted). **No semaphore needed.** | Not needed for a single loop. |
| Shared concurrency cap / connection pool / backpressure-before-spawn (`programs/04`, `06`, `08`) | `sem.send(true) or_throw; defer { sem.try_receive; }`: (1) inverted `send`/`receive` with dummy `bool`; (2) leaks `Unsent<bool>` into every caller's return type; (3) triggers false deadlock warning today (`bench/q2_chan_sem_probe.dewy`: `queue wait on 'sem' after non-waiting attempts`); (4) cannot transfer permit into a spawned task; (5) no leak or double-release protection; (6) uncertifiable under `$no_deadlocks`. | `let permit = sem.acquire or_throw`: clean `Permit \| Canceled`, 0 warnings, move-only RAII prevents leaks/double-releases, moves cleanly into spawned tasks, certifiable under `$no_deadlocks` for scoped permits. |
| Weighted budget (`programs/09_memory_budget_uploader.dewy`) | **Deadlocks** (looping `ch.send(true)` `n` times deadlocks when partial claims sum to `cap`). | `budget.acquire(chunk.length)`: atomic FIFO allocation; returns `ExceedsCapacity` immediately if `n > capacity`. |

---

## Q3. Remove spurious `Busy` from `try_send` and `try_receive` *(changes D3c)*

```dewy
# Drop-policy pub/sub and batch drain on Channel, Mpmc, or Spsc — one uniform contract:
match slow.try_send(ev) {
    failed:Unsent<Event> => if failed.reason is? Full { dropped.add(1); }   # never spurious Busy!
    _ => {}
}
loop batch.length <? 64 {
    match ring.try_receive {
        m:Metric => batch.push(m)
        <Empty> | <Closed> => break   # stops only when truly empty or closed
    }
}
```

Turn this on, and `try_send` and `try_receive` on `Channel<T>`, `Mpmc<T>`, and `Spsc` never fail spuriously when the operation could have succeeded: `Busy` is removed from `Unsent<T>.reason` (`Full | Closed<T> | Canceled | Timeout`) and from `try_receive` (`T | Empty | Closed<T> | Canceled`, or `T | Empty | Closed<T>` once D44 Q8 lands). `Busy` remains strictly for lock and semaphore try-acquires (`Mutex.try_lock`, `RwLock.try_read`/`try_write`, `Semaphore.try_acquire`), where another user task genuinely holds the resource.

Should `try_send` and `try_receive` on `Channel` and `Mpmc` complete transient internal contention instead of returning `Busy`, amending D3c (2026-11-01)?

- **Rec:** yes. It passes both halves of the two-question test decisively:
  1. **Common 80% path:** drop-policy publishers, token buckets, non-blocking batch drains, and polling loops never spuriously drop messages or abort drains early on a non-full/non-empty queue, and callers never write `Busy` retry loops. `Channel`, `Mpmc`, and `Spsc` become 100% orthogonal.
  2. **When it doesn't fit (hard real-time / audio / HFT requiring strictly wait-free O(1) attempts):** Dewy already provides `Spsc<T N>`, which is wait-free with no spin and no CAS loop.
- **Reversible:** before release (removing a failure variant shrinks unions; adding `Busy` back later would break callers).
- **Unblocks:** trustworthy drop-policy pub/sub (`05_pubsub_slow`), reliable token buckets (`03_rate_crawler`), clean batch drains (`12_mpmc_telemetry_drain`), and uniform `Channel`/`Mpmc`/`Spsc` signatures.

### Runtime inspection & measured cost (host: `redfox`)

1. **What causes `Busy` today:**
   - `Channel.try_send` (`lib/std/thread.jo:557`): the **only** cause is a single non-retrying `__q_cas(&p.lock, 0, 1) != 0` on the channel's internal ~15 ns ring spinlock, instead of `__chan_lock(&p.lock)` (which `__chan_close`, `__chan_drain_wait`, and `send(timeout=0s)` already use, and which `compiler/concurrency_waits.dewy:213` already classifies as nonblocking).
   - `Channel.try_receive` (`lib/std/thread.jo:570,576`): the same single CAS on `p.lock`, plus `closed != 0 and held != 0` (closed with an outstanding `reserve` permit), where `lib/prelude/spsc.jo:113` already returns `Empty`.
   - `Mpmc.try_send` / `try_receive` (`lib/prelude/mpmc.jo:88-142`): (a) CAS contention on `enq`/`deq` (where standard Vyukov/Crossbeam loops lock-free), (b) the ~5 ns window while a task writes/clears `p.slots[i]`, and (c) user-held `reserve` permits currently claiming a FIFO ring position (`mpmc.jo:200`) rather than a room credit.
   - `Spsc`: already never returns `Busy` (`__spsc_try_send` already takes `__chan_lock(&p.wlock)` when `reserved != 0`).
2. **Measured impact today (`bench/q3_busy_probe.dewy`, `redfox`):**
   - Contended `Channel<int64>(64)`, 200k `try_send`: `sent=90626 full=71190 busy=38184` (**19.1% spurious `Busy`**).
   - Never-full `Channel<int64>(65536)`, 50k `try_send`: `sent=41840 full=0 busy=8160` (**16.3% of messages dropped with `Busy` on a channel that was never full!**).
3. **Cost of avoiding `Busy`:**
   - **Uncontended fast path:** **0 extra instructions** (`__chan_lock` executes the exact same single CAS on `p.lock` when uncontended; `Mpmc` executes the exact same CAS on `enq`/`deq`).
   - **Contended path:** spins ~10–20 ns internally instead of constructing `Unsent<T>` with `Busy` and forcing user code to write a retry loop (faster when callers retry; truthful when callers drop on `Full`).
   - **`Mpmc.reserve` fix:** switching `Mpmc.reserve` from position-based to room-based (an atomic available-room credit, matching `Channel` and `Spsc`) removes user-held head-of-line stalls AND makes dropped `Mpmc` permits immediately free their room without tombstones.

---

## Semantics that follow directly (no separate decision needed)

These follow directly from Dewy's existing rules (`decisions.md`, `safety_and_concurrency.md`, `no_traps.md`) and pass the two-question test:

1. **`RwLock<T>` transfer properties:** `RwLock<T>` is `Send` and `Sync` iff `T` is both `Send` and `Sync` (stricter than `Mutex<T>`, which needs only `T: Send`, because multiple readers simultaneously access `T` via read-only places). Zero-initialization cannot fabricate an `RwLock<T>` or `Semaphore`.
2. **No poisoning, non-canceling `read`/`write`:** `RwLock.read` and `RwLock.write` follow `Mutex.lock` — no poisoning (trap-free) and not cancellation points; `lock_all` remains a cancellation point that releases everything it acquired on `Canceled`.
3. **Unified lock-order checking & `$no_deadlocks` for `RwLock<T>`:**
   - Every `RwLock<T>` has one lock identity (its shared allocation's address), joining the exact same partial-order graph as `Mutex<T>`.
   - All four re-acquisitions on the same `RwLock` (`read→read`, `read→write`, `write→read`, `write→write`) are compile errors, preventing writer-preference deadlocks and lock-upgrade deadlocks.
   - Inverted orders between two locks are compile errors regardless of read/write mode (`rw1.read → rw2.read` vs `rw2.read → rw1.read` can 4-way deadlock in the presence of writers).
   - Holding an `RwLock` read or write place across a join or non-lock wait is an error, identical to `Mutex`.
   - `lock_all` sorts all `Mutex` and `RwLock` identities by address, rejects any duplicate lock (even `@rw.read @rw.read` or `@rw.read @rw.write`) with `DuplicateLock`, and binds `@rw.read` slots as read-only places.
   - Under `$no_deadlocks`, `rw.read`, `rw.write`, and mixed `lock_all` are fully certified by the checked lock order (given the writer-preferring/fair runtime).
4. **Read-only place binding (`const @T`):** a single read place binds with `const s = @(rw.read)` (mirroring `const view = @route`); `let s = @(rw.read)` errors with a one-click fix-it to `const`. `match @(rw.try_read)` arms and `@rw.read` positions of mixed `lock_all` bind as read-only automatically.
5. **`Semaphore` safety, fairness, and lock-order participation:**
   - `semaphore(permits)` requires `permits:int64<(>? 0)>` (proven positive).
   - `Permit` is move-only (`$__drop__` releases its exact acquired count; consuming `permit.release()` releases early without double-release). Dropping a `Permit` runs shielded, never blocks, and never fails.
   - A local or parameter of a `$__drop__` owner type (such as `Permit`) is used by its drop hook and emits no unused-variable warning; immediately discarding a `Permit` with `;` warns.
   - Weighted `acquire(n)` uses FIFO waiter ordering (preventing starvation of large requests by small ones) and returns `ExceedsCapacity` when `n > capacity` instead of hanging forever.
   - `Semaphore` has no `.close()` (keeping the 80% path `Permit | Canceled`, never `Closed<Permit>`); explicit cross-group shutdown composes via `select(@sem.acquire @stop.receive)`.
   - `Semaphore` joins the lock-order checker (catching `sem → sem` self-reacquisition, `Mutex`/`RwLock`↔`Semaphore` cycles, and holding a `Permit` across a join whose tasks acquire `sem`); scoped `Permit`s acquired in checked order (including across audited external I/O waits, unlike `Mutex`) are certifiable under `$no_deadlocks`.
6. **Closed channel with held `reserve` permit:** `Channel.try_receive` and `Mpmc.try_receive` return `Empty` (not `Closed` and not `Busy`) while `closed != 0` and an unfulfilled `reserve` permit is still outstanding, matching `SpscReceiver.try_receive` (`lib/prelude/spsc.jo:113`).
7. **Zero-argument call style:** `@(rw.read)`, `@(rw.write)`, `@(rw.try_read)`, `@(rw.try_write)`, `sem.acquire`, `sem.try_acquire`, `sem.available`, `sem.capacity` drop `()` (value/place-returning); `permit.release()` keeps `()` (void side effect), matching Batch 4 and Batch 5.
