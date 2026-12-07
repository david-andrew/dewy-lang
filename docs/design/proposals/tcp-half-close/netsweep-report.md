# Netsweep Report: Network Programs Written the Obvious Way

10 self-checking, loopback-only (`127.0.0.1`, ephemeral port `0`, no sleeps as synchronization, no `$runtime_checks`) network programs were written using only `docs/LANGUAGE.md` and run in default and release modes on `redfox` (x86-64) and 10× each (200 runs total) on `pi4` (aarch64).

All 10 programs live in `../programs/` with matching `.out` files:

| # | Program | What it tests | Peak `FACT_CAP` (`proj` / `ids`) | `redfox` (default + release) | `pi4` (10× default + 10× release) |
|---|---|---|---|---|---|
| 01 | `01_tcp_echo.dewy` | Concurrent TCP echo server + 4 clients | 1 / 6 | PASS (0 warnings) | 20/20 PASS |
| 02 | `02_kv_line_server.dewy` | Line-protocol KV server (`SET`/`GET`/`DEL`/`QUIT`, `Mutex<dict>`) | 22 / 47 | PASS (0 warnings) | 20/20 PASS |
| 03 | `03_http_client.dewy` | HTTP/1.1 client (`GET`/`POST`/`404`, headers, `Content-Length`) | 2 / 23 | PASS (0 warnings) | 20/20 PASS |
| 04 | `04_http_json_server.dewy` | HTTP JSON API server (`from_json<T>`, `to_json`, routing) | 22 / 58 | PASS (0 warnings) | 20/20 PASS |
| 05 | `05_port_scanner.dewy` | Concurrent localhost port scanner with `within(300ms ...)` | 3 / 14 | PASS (0 warnings) | 20/20 PASS |
| 06 | `06_chat_broadcast.dewy` | Hub + per-client reader/writer tasks over channels | 1 / 9 | PASS (4 deadlock warnings; see #3) | 20/20 PASS |
| 07 | `07_rate_limiter.dewy` | Token-bucket HTTP/TCP rate limiter (`200 OK` vs `429 LIMIT`) | 22 / 58 | PASS (0 warnings) | 20/20 PASS |
| 08 | `08_connection_pool.dewy` | Bounded reusable `TcpStream` pool over `Channel<net.TcpStream>` | 12 / 28 | PASS (0 warnings) | 20/20 PASS |
| 09 | `09_graceful_shutdown.dewy` | `cancel(g)` waking `tcp_accept` + in-flight `tcp_receive` + `defer` | 0 / 0 | PASS (0 warnings) | 20/20 PASS |
| 10 | `10_retry_backoff.dewy` | Flaky-peer retry client with exponential `Duration` backoff | 22 / 58 | PASS (0 warnings) | 20/20 PASS |

Additionally, edge probes verified 256 KB streaming transfer (`alloc_count` leak = `0`), IPv6 loopback (`::1`), `localhost`, `tcp_send` to closed peer returning `NetError` without `SIGPIPE`, invalid port/address errors, and `within(50ms ...)` canceling blocked `tcp_receive`.

---

## Fixed on `wt/netsweep`

1. **`lib/net.dewy` plain-parameter `.ptr` warning on every `net.tcp_send`** (`Avoid plain-parameter .ptr warning in net.tcp_send`):
   Every program calling `net.tcp_send` emitted `lib/net.dewy:106:39: warning: data.ptr of plain parameter 'data' may be written through or escape`. Binding `let buf = data` (O(1) COW share) before `buf.ptr` eliminates the warning cleanly; also fixed the non-compiling doc comment on `lib/net.dewy:9`. Cases: `tests/cases/netsweep_tcp_send_clean/` + `tests/test_netsweep_warnings.py`.
2. **Pure UTF-8 decode (`bytes as string | none` / `?? ""`) and pure JSON codecs (`to_json`, `parse_json`) clobbering `@buf` facts** (`Classify UTF-8 decode and pure JSON codecs to preserve @-param facts`):
   Repros: `repros/u_byte_find.dewy`, `repros/z_binary_frame.dewy`, `repros/x_at_buf_calls.dewy`. In any streaming parser taking `@buf:array<uint8>`, decoding a slice (`buf[..nl) as string ?? ""`) or calling `to_json`/`parse_json` wiped out all proven length bounds on `@buf`, breaking `buf = buf[nl + 1..]` and `buf = buf[4 + n..]` on the very next line. Classified `/std/graphemes.jo::__dewy_decode_utf8` as `EffectClass.allocates` and `/std/json.jo::{parse_json, to_json}` (with `effect_value` check) as `EffectClass.allocates_panics`. Case: `tests/cases/netsweep_codec_preserves_facts/`.
3. **`find`/`rfind` slice bounds not proven for ASCII Control/CR-leading literals (`"\r\n\r\n"`, `"\r\n"`, `"\t"`)** (`Prove find/rfind slice bounds for ASCII Control/CR-leading literals`):
   Repros: `repros/b_find_crlfcrlf.dewy`, `repros/k_find_multichar.dewy`. Even though UAX #29 GB5 guarantees a grapheme break before any non-LF ASCII Control/CR byte, `let idx = text.find("\r\n\r\n"); text[idx + 2..]` (and `let sep = "\r\n\r\n"; text[idx + sep.length..]`) failed to prove `text.length >=? idx + 2`. Added `fact_search_needle_breaks` + origin literal lookup in `compiler/facts_text.dewy`. Cases: `tests/cases/netsweep_crlf_find/`.

---

## Remaining Issues (Ranked)

### 1. [HIGH — silent data corruption / for David, see D67 Q1 & Q2] Grapheme-indexed `find` vs CRLF (`\r\n`) protocols
- **Repros:** `repros/p_grapheme_find.dewy`, `repros/w_crlf_slice.dewy`, `repros/o_find_param.dewy`, `repros/03_initial_int_and_crlf.dewy`
- **What happens:**
  1. In Dewy, `"\r\n"` is 1 grapheme cluster, so `"\r\n\r\n".length` is **2**, not 4. Every Go/Python programmer writes `text[idx + 4..]` after `text.find("\r\n\r\n")`, which **silently strips the first 2 characters of the HTTP body** (`"hello from dewy"` -> `"llo from dewy"`).
  2. Under current byte-substring `find` semantics, `"a\r\n".find("\n")` returns **`2 == "a\r\n".length`** (and `"GET foo\r\nGET bar\r\n".find("\n")` returns `8`, pointing at `'G'` of the *next* line!). A standard line-buffered reader doing `buf = buf[nl + 1..]` **silently drops the first character of every line after a `\r\n`** (`"GET bar\r\n"` -> `"ET bar\r\n"`).
  3. Similarly, `line.find(":")` / `line.find(": ")` cannot prove `line[idx + 1..]` / `line[idx + 2..]` today because `"\u{0600}:".find(":") == 1 == length` (UAX #29 GB9b Prepend).
- **For David (supports D67 Q1 & Q2):**
  - Strongly reinforces **D67 Q1** (`s.split_once(sep)` -> avoids off-by-grapheme-length bugs like `+ 4` vs `+ 2` completely! `let [head body] = text.split_once("\r\n\r\n") ?? ...` works regardless of how many graphemes `"\r\n\r\n"` has) and **D67 Q2** (`find` matching only at grapheme boundaries, so `line[c + 1..]` proves and `"a\r\n".find("\n")` cannot split inside `\r\n`).
  - Also consider a byte-level `bytes.find(sub:array<uint8>)` or `split_once` on `array<uint8>` for binary-safe TCP framing (see #7 below).

### 2. [HIGH — ergonomics / for David] Missing TCP ergonomics vs Go/Python: `tcp_shutdown`, per-op `timeout=`, `select` integration, and `tcp_receive` boilerplate
- **Where Go/Python are noticeably shorter:**
  1. **No `tcp_shutdown` (half-close `SHUT_WR`)**: In `01_tcp_echo.dewy`, the client had to count exact expected bytes (`loop buf.length <? need`) instead of sending, half-closing write, and reading until EOF (`none`).
  2. **No `timeout=` on `tcp_accept` / `tcp_connect` / `tcp_receive` / `tcp_send`**: Unlike `Channel.receive(timeout=50ms)` (which takes `timeout=` directly and returns `T | Closed | Canceled | Timeout`), sockets require wrapping every timed call in `within(300ms () => net.tcp_connect(...))`, which spawns a task and forces callers to handle **`OutOfMemory`** as well (repro: `repros/05_initial_within_oom.dewy`).
  3. **No `@peer.receive` / `@listener.accept` in `select(...)`**: A server cannot `select` between a socket read and a shutdown/broadcast channel without spawning two tasks per connection (as in `06_chat_broadcast.dewy`).
  4. **3-line `tcp_receive` boilerplate**: Because `tcp_receive` returns `array<uint8> | none | NetError | Canceled` and `or_throw` also throws `none`, every loop writes either 3 lines (`let got = ...; if got is? none break; let data = got or_throw`) or the verbose `net.tcp_receive(peer) or_throw<net.NetError | Canceled>`. (Also reinforced by **D44 Q1**: inferring `Canceled` would cut `| Canceled` from every network function signature.)
- **Recommendation (for David):** Add `tcp_shutdown(stream mode='write'|'read'|'both')` and optional `timeout=` on `tcp_accept`/`tcp_connect`/`tcp_receive`/`tcp_send` matching `Channel.receive(timeout=...)`. Reversible; new library surface.

### 3. [MEDIUM — noisy warnings / partly compiler bug, partly for David] Deadlock checker emits false warnings on `try_send` + `receive` and bleeds across unrelated channel types
- **Repros:** `repros/06_initial_deadlock_warn.dewy`, `repros/v_deadlock_cross_type.dewy`
- **What happens:**
  1. **Compiler bug (cross-type bleed):** `dc_unknown_attempt` in `compiler/deadlock.jo:222` is a single program-wide `bool`. Calling `ch.try_send("hi")` on a `Channel<string>` stored in `dict<int64 Channel<string>>` triggers `warning: queue wait on 'nums' after non-waiting attempts` on every `send`/`receive` of a completely unrelated `Channel<int64>`! (Not fixed here only to avoid churning `tests/test_selfhost_deadlock_channel_graph.py`'s inline double + frozen oracle fixture; cheap to fix by keying `dc_unknown_attempt` by channel type.)
  2. **For David (warning policy):** Even for a single channel (`events` in `06_chat_broadcast.dewy`), using `events.try_send(Leave[id])` in a `defer` or `ch.try_send(msg)` in a non-blocking broadcast hub warns on every blocking `receive`/`send` in default mode (outside `$no_deadlocks`). Recommend reserving "undecided occupancy after `try_send`" warnings for `$no_deadlocks` / `$bulletproof` (or only when no peer can close/drain the channel).

### 4. [MEDIUM — "cannot prove" / for David, see D52 Q1] `Duration // Duration` keeps `OutOfRange` even when guarded `period >? 0s`, and returns `int`
- **Repros:** `repros/07_initial_dur_div.dewy`, `repros/d_dur_div.dewy`
- **What happens:** Writing `if refill_period >? 0s and elapsed >=? refill_period { let added = elapsed // refill_period; let next = s.tokens + added }` fails with `operator + is not defined for int64 and int | OutOfRange`.
- **For David:** Already tracked as **D52 Q1** (refinements on times so proven-nonzero `Duration` division drops `OutOfRange`).

### 5. [MEDIUM — compiler gap] `from_json<T>` still clobbers `@buf` facts
- **Repro:** `repros/x_at_buf_calls.dewy` (`test_from_json`)
- **What happens:** Unlike `to_json` and `parse_json` (fixed in Commit 2), `from_json<T>` calls `__default_init(x)` (`lib/std/text.jo:37`), which can execute arbitrary user field default expressions, so it cannot be blindly classified read-only for all `T`.
- **Recommendation (compiler-internal, no syntax):** Classify `from_json<T>` as `EffectClass.allocates_panics` only when `T` is a plain value type whose struct fields have constant/default-free initializers (no user expressions in field defaults).

### 6. [LOW-MEDIUM — docs & papercuts] `docs/LANGUAGE.md` inaccuracies and minor ergonomic traps hit during the sweep
- **`.lower()` documented vs compiler warning:** `docs/LANGUAGE.md:6123` explicitly says ``(also `text.upper()` and `text.lower()`)``, yet calling `.lower()` emits `warning: drop the '()': '.lower' gives a value`.
- **`MonoPoint` and `ClockReading` undocumented:** `docs/LANGUAGE.md:1969,1984` documents `now` and `monotonic`, but never mentions their types (`ClockReading` and `MonoPoint`). Storing `monotonic` in a struct field (`repros/e_monotonic_field.dewy`) required triggering a deliberate type-mismatch error to discover the name `MonoPoint`.
- **`within` returning `OutOfMemory` undocumented at `within`:** `docs/LANGUAGE.md:4213` says `within` returns `Timeout` / `Canceled`, omitting `OutOfMemory`, so an exhaustive `match` (`repros/05_initial_within_oom.dewy`) unexpectedly errors on missing `OutOfMemory`.
- **`int(text)` vs `int64(text)` mismatch with stdlib APIs:** Most `docs/LANGUAGE.md` examples parse with `int(text)` (arbitrary-precision `int`), while `TcpListener.port`, `Channel<int64>`, `array.length`, and typical HTTP status/content-length fields use `int64`, triggering `cannot prove status fits in int64` (`repros/03_initial_int_and_crlf.dewy`) until the user discovers `int64(text)`.
- **Local `s` shadows unit `s` (`0s`, `10s`):** Naming a local `let s = @(state.lock())` in `07_rate_limiter.dewy` broke `0s` on line 9. The compiler diagnostic is very clear (`'s' here is the local variable... which hides any unit named 's'`), but `s` (socket/state/string) and `m` (map/mutex/message) are among the most common short names in Go/Python network code.
- **No byte-subsequence search on `array<uint8>` (for David):** `array<uint8>` has `index_of(uint8(10))` for a single byte, but no `find(sub:array<uint8>)` for multi-byte delimiters like `bytes("\r\n\r\n")`, forcing binary-safe HTTP servers to either scan manually or decode chunks to `string` prematurely (which breaks if a multi-byte UTF-8 character splits across two TCP packets).
- **Linux `lib/net.dewy` minor notes:** `TcpStream.handle` / `TcpListener.handle` are public `int64` fields (no opaque handle yet); on macOS (`lib/net.dewy:341`), sockets aren't set `O_NONBLOCK`, so `tcp_connect` blocks without cancellation responsiveness if SYNs are blackholed.

---

## `FACT_CAP` Exhaustion Note (Measured, Not Fixed)

- **Cap:** `FACT_CAP = 256` in `compiler/facts.jo:317` bounds `s.projections.length` (and gates `s.ids.length` in several paths).
- **Sweep programs:** **None of the 10 network sweep programs ever hit `FACT_CAP`.** Peak usage across all 10 programs was **22 projections / 58 IDs** (< 9% of `FACT_CAP`) in `02_kv_line_server`, `04_http_json_server`, `07_rate_limiter`, and `10_retry_backoff`; typical network handlers used **1–12 projections**.
- **Where realistic functions DO hit `FACT_CAP = 256`:** Functions with multiple nested array/N-D literals exhaust `FACT_CAP` immediately. In `repros/fact_cap_3d.dewy`, **just 4 identical 3-D stacked literals** (`let m1..m4:array<int64 length=[2 2 2]> = [[1 2; 3 4]; [5 6; 7 8]]`) in one function hit `FACT_CAP = 256` on `m4` and fail with a baffling `cannot prove every stacked array has the same shape`.
- **Why:** Each 3-D stacked literal consumes ~**60–65 projections** (4 inner row literals × 3 projections + 2 outer 2-D matrices × ~14 projections + outer stack array + `__array_stack` shape/data/rank/dim projections), and projections for dead intermediate sub-literal temporaries (`[1 2]`, `[3 4]`, `[1 2; 3 4]`) are never reclaimed after the enclosing literal's shape is materialized. A realistic function initializing 8–12 small 3-D tensors or lookup tables needs ~**500–800 projections** unless dead temporary projections are pruned/not persisted once materialized.
