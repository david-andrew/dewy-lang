# Module Boundaries: Re-exports, `_` Privacy, and Project-Flag Overrides (round 1)

Design round following the 5-app multi-file sweep (`appsweep`), checking established rules in `docs/LANGUAGE.md`, `docs/design/decisions.md`, `docs/design/modules.md`, `docs/design/self_hosting.md`, `docs/design/proposals/packages/synthesis.md`, `docs/design/proposals/runtime-settings/summary.md`, `archive/master-pre-restart:site/reference/src/modules-and-imports.md`, and `resources/discussion_points.md`.

Dogfooded across 12 multi-file programs in [programs/](programs/) ([dogfood.md](dogfood.md), 60/60 grades at 5). Candidate spellings are shuffled in [coldread-r59.md](coldread-r59.md) for a cold read.

---

## Q1 (b). Private imports with explicit `$reexport`

### Minimal example

```dewy
# Facade module (lib/net.dewy-style):
$reexport import p"net.jo"                  # forwards net.jo's public API (types, generics, overloads)
from p"@lib/core/os.jo" import (time_ns)    # private to net.dewy: callers cannot reach net.time_ns

tcp_connect = (host:string port:int64):>TcpStream | NetError => ...
```

```dewy
# Package index file (libs/shapes/lib.dewy):
$dewy.version = '0.1.0'
$lib.name = 'shapes'
$lib.version = '1.2.0'
$lib.license = 'MIT'

$reexport from p"point.dewy" import (Point Vec2 distance)
$reexport from p"circle.dewy" import (Circle area)
$reexport from p"clip.dewy" import (Rect clip_polygon as clip)   # renamed re-export
$reexport import p"svg/render.dewy" as svg                       # submodule namespace: shapes.svg.to_svg
from p"point.dewy" import (approx_eq)                            # private helper: never leaks as shapes.approx_eq

const ORIGIN:Point = Point[0.0 0.0]                              # local code uses re-exported Point directly
```

### Question

Turn this on, and ordinary `import` / `from … import` / `import … as` statements become strictly module-local: a module's own imports no longer leak through `b.X` (closing the `lib/net.dewy` / `net.time_ns` leak). Prefixing any existing import form with `$reexport` (on the same line or the line above, matching Dewy's metatag-prefix rule) both binds the names locally and adds them to the module's public interface—forwarding values, constants, functions, generic functions, full overload sets, nominal types (preserving identity), generic types, error types, units, `$program const` flags, and `as` submodule namespaces uniformly across `b.X`, `from p"b.dewy" import X`, splat `import p"b.dewy"`, and transitive re-exports.

Should imports be private to the importer by default, with `$reexport` prefixing any import form to re-export it?

- **Rec:** yes, with `$reexport` (pending cold read against `export from/import`, `$public`, `reexport`, `pub`, `from … export`, `$expose`, `$forward` in [coldread-r59.md](coldread-r59.md)).
  - *Why not `export` (or `export <things>` from `discussion_points.md`)?* First, `$export` is already Dewy's C-ABI FFI metatag; introducing bare `export` for Dewy modules creates a `$`-vs-no-`$` split on the same word for two unrelated features. Second, `export` is a common function/variable name (`export(samples)`). Third, a standalone `export (X Y)` list forces repeating every symbol name and makes readers wonder whether unlisted own declarations are still public. Prefixing the existing `import` / `from … import` statement with `$reexport` avoids any clash with `$export`, reserves zero keywords, keeps `export` free as an identifier, makes clear that the statement still imports locally (unlike TypeScript's `export … from`, which forces a duplicate `import` when the index uses the symbol), and cannot mislead newcomers into thinking ordinary declarations need a tag.
  - *Runner-up:* `$public` avoids the word `export` entirely and pairs cleanly with Q2's `$internal`, though it couples Q1's naming to Q2 and risks suggesting ordinary declarations need `$public`. Cold reading will test `$reexport`, `$public`, and contextual `export` head-to-head.
- **Reversible:** yes before release (the spelling is a single prefix token; `lib/net.dewy:13` updates from `import p"net.jo"` to `$reexport import p"net.jo"`).
- **Unblocks:** facade modules without transitive import leaks (`lib/net.dewy`), clean package index files (`libs/<pkg>/lib.dewy`), and re-exporting generic types, generic functions, and overload sets.

---

## Q2 (a/b). Enforced file-private `_name` with `$internal` for library/folder sharing

### Minimal example

```dewy
# Single-folder app (account.dewy): 80% path needs zero tags
Account:type = [owner:string _balance_cents:int64 = 0]   # _balance_cents is file-private
_validate_amount = (cents:int64):>void | AccountError => ...

open_account = (owner:string initial:int64 = 0):>Account | AccountError => Account[owner initial]
balance_cents = (a:Account):>int64 => a._balance_cents

# In main.dewy (same folder):
# a._balance_cents            -> compile error: field '_balance_cents' is private to account.dewy
# Account["Eve" 999]          -> compile error: cannot construct 'Account' outside account.dewy
# account._validate_amount(5) -> compile error: '_validate_amount' is private to account.dewy
```

```dewy
# Multi-file library (cal/core.dewy, under cal/lib.dewy with $lib.name = 'cal'):
Stamp:type = [$internal days:int]          # readable & constructible inside cal/, opaque outside
$internal Cursor:type = [text:string at:int64 = 0]
$internal parse_digits = (@c:Cursor count:int64<(>=? 1)>):>int | CalError => ...
_is_leap_raw = (y:int):>bool => ...        # still strictly private to cal/core.dewy

# Whole internal submodule (libs/shapes/clip.dewy):
$internal                                  # every non-_ declaration in this file is internal to libs/shapes/
clip_polygon = (pts:array<Point> box:Rect):>array<Point> => ...
# libs/shapes/lib.dewy may deliberately expose it: $reexport from p"clip.dewy" import (clip_polygon as clip)
```

### Question

Turn this on, and a leading `_` becomes enforced **file-private** (module-private): accessing `a._secret`, writing `from p"a.dewy" import _secret`, reading/writing `x._field`, or constructing a record with a `_` field outside its declaring file is a compile error—even from a sibling file in the same folder. When files inside a multi-file library or subsystem need to share helpers, types, or record fields without exposing them to external callers (`lib/time/*.dewy`, `lib/bigint.dewy` + `lib/rational.dewy`, `libs/shapes/`), mark those declarations, fields, or the top of an internal submodule with `$internal`: any file inside the same boundary may use them, and any file outside gets a compile error.

The `$internal` boundary requires zero extra config files:
- Inside `@lib/` (the standard library): the whole `@lib/` tree.
- Inside a library folder containing a file with `$lib.name` (D21): that library's folder and all its subfolders (including `tests/` inside the library).
- Otherwise (an app's own folders): the declaring file's folder and its subdirectories (so `app/billing/invoice.dewy` shares with `app/billing/tax.dewy`, while `app/main.dewy` outside `app/billing/` cannot).

Should `_name` be enforced file-private (declarations and record fields), with `$internal` (per-declaration, per-field, or file-top) for library/folder-internal sharing?

- **Two-question test:**
  1. *Common 80% path:* Public by default (no `pub` noise on every item), `_name` for private helpers and record fields (zero tags, enforced even inside single-folder apps, testable via in-file `$test`). Easy, ergonomic, and fast (demand-driven boundary check only when an `$internal` symbol is accessed cross-file).
  2. *When it doesn't fit:* Multi-file libraries and subsystems add `$internal` on shared helpers/fields or once at the top of an internal submodule—cleanly separating file-local helpers (`_is_leap_raw`) from cross-file internal contracts (`Cursor`, `Stamp.days`), and avoiding Go's directory-name magic or uglifying 20 shared names with `_`.
- **Rec:** yes, enforced file-private `_` + `$internal` (pending cold read of `$internal`, `$package`, `$package_only`, `$lib_only`, `$library_only`, `$folder_only`, `$shared` in [coldread-r59.md](coldread-r59.md)).
  - *Why not Python-style convention?* Fails "safe by default": external callers can silently depend on `_helper` or mutate `BigInt._limbs` and bypass type invariants, turning internal refactors into breaking changes.
  - *Why not folder-private `_` alone (no `$internal`)?* Because Dewy's module unit is the file, not the folder. Most small-to-medium Dewy apps keep `main.dewy`, `model.dewy`, and `storage.dewy` in one directory—under folder-private `_`, `main.dewy` could freely call `model._normalize_title` and mutate `acc._balance_cents` with no error. It also forces libraries like `lib/time/core.dewy` to prefix 20 cross-file contracts with `_`, blurring truly local helpers with library-internal APIs.
- **Reversible:** tightening `_` later is a breaking change for any caller using `a._foo` or `from … import _foo`, so deciding now is much cheaper; the `$internal` spelling itself is easily changed before release.
- **Unblocks:** enforceable invariants on types with private fields (`BigInt`, `Account`, `Stamp`), safe refactoring of `_` helpers in single-folder apps and libraries, and clean internal architecture for `lib/time/` and multi-file packages.

---

## Q3 (b). Program-wide compile-time flags via `$program const` and `$program` overrides

### Minimal example

```dewy
# 1. Build/project flags (config.dewy):
$program const BOOTSTRAP = false                                        # inferred bool
$program const TRACE_IR = $build.mode =? 'debug'                        # reacts to --release / --debug
$program const VERIFY_IR = not BOOTSTRAP                                # reacts to BOOTSTRAP override
$program const MAX_WORKERS:int64<(>=? 1)> = 4                           # refined type checked at override site
$program const DEPLOY_ENV:'dev' | 'staging' | 'prod'                    # required flag (no default)

# Compile-time conditional import in backend.dewy (dead arm skipped):
import p"config.dewy" as config
if config.BOOTSTRAP { $reexport import p"c_backend.dewy" } else { $reexport import p"x64_backend.dewy" }
```

```dewy
# 2. Library feature toggles (libs/http/lib.dewy and libs/db/lib.dewy — zero collision on `trace`):
# libs/http/lib.dewy:  $program const http2 = false;  $program const trace = false
# libs/db/lib.dewy:    $program const trace = false;  $program const pool_size:int64<(>=? 1)> = 4

# Entry file (main.dewy): overrides flags program-wide; libraries cannot override at file scope
import p"config.dewy" as config
import p"libs/http/lib.dewy" as http
import p"libs/db/lib.dewy" as db

$build.mode = 'release'
$program config.DEPLOY_ENV = 'prod'
$program config.BOOTSTRAP = true
$program http.http2 = true
$program http.trace = true      # affects libs/http AND every transitive library calling libs/http
$program db.trace = false       # distinct from http.trace
```

```dewy
# 3. Tests setting different flags in one file (rules_test.dewy):
import p"rules.dewy" as rules
import p"systems.dewy" as systems

$test
default_arena = () => $expect rules.HALF_ARENA =? 50.0

$test
compact_arena = () => {
    $program rules.ARENA_SIZE = 20.0        # rules, systems, and derived HALF_ARENA all see 20.0
    $expect rules.HALF_ARENA =? 10.0
}
```

### Question

Turn this on, and `$shadowable const` keeps its settled lexical behavior (shadowing `printl` affects only the shadowing module), while `$program const` declares a compile-time constant that the **entry point** can override **program-wide**. Overrides are written `$program mod.FLAG = value` (or `$program FLAG = value` when imported unqualified) in the exact places `$program.*` settings already belong:
1. the entry file's header (after its initial imports),
2. the top of `main` in any file (applied only when that file runs as the entry; conflicting values when one `main` calls another are a compile error, matching `decisions.md`),
3. the top of a `$test` function (applied to that test's isolated compilation/run; tests sharing a flag vector share one compilation).

Existing metatag bundles (`$prod_profile = { $build.mode = 'release'; $program env.DEPLOY_ENV = 'prod'; ... }`) can group `$program` overrides for multi-binary projects without letting libraries activate them on import.

Should project and library flags be declared with `$program const` and overridden program-wide by the entry point with `$program <flag> = <comptime_expr>`?

- **Existing pieces considered first:**
  - *`$program.*` (reused!):* Reusing `$program` avoids inventing a new metatag root and unifies built-in program settings (`$program.time_zone`, `$program.max_cores`) with user/library flags under one entry-point rule.
  - *Comptime `if` & refinements (reused!):* Because `$program const` resolves at compile time, `if config.BOOTSTRAP { ... }` folds dead arms (including top-level imports!) just like `$target` and `$build.mode`, and flags flow into derived `const`s, refinements (`ARENA_SIZE:float64<(>? 0.0)>`), and sized types (`array<Entity length<=? MAX_ENTITIES>`) with zero runtime cost.
  - *Metatag bundles (reused!):* Existing `$name = { ... }` bundles share flag profiles across multiple entry files (`server`, `worker`) while staying inert when imported by a library.
  - *Why not flat `$program.<name>` without module declarations?* Collides across libraries (`http.trace` vs `db.trace`), misses typos silently (`$program.BOOTSRAP`), and loses type/refinement checks and IDE hover/completion.
  - *Why not parameterized modules (`import p"rules.dewy"(ARENA_SIZE=80.0)`)?* Forces every intermediate module (`systems.dewy`, `libs/api/`) to thread every transitive flag or split nominal type identities across module instances.
- **Rec:** yes, `$program const` + `$program <flag> = <value>` (pending cold read of `$program`, `$flag`, `$setting`, `$overridable`/`$override`, `$config`, `$option`, `$build_flag`, `$set` in [coldread-r59.md](coldread-r59.md)).
- **Reversible:** yes before release (purely additive; fixes the contradiction between `docs/LANGUAGE.md:6908` and `$shadowable`'s lexical semantics).
- **Unblocks:** source-driven build flags (`BOOTSTRAP`, `TRACE_IR`) without CLI `-D` flags, collision-free library feature toggles, refined/sized program constants (`app5_sim`'s `ARENA_SIZE`), and testing multiple flag configurations in one `$test` file.

---

## Semantics that follow directly (no question needed)

These follow directly from Q1–Q3 and existing Dewy rules:

1. **One uniform public interface per module:**
   - A module's public interface is `(its own public declarations) ∪ (its explicit $reexports)`.
   - `m.X`, `from p"m.dewy" import X`, splat `import p"m.dewy"`, and transitive `$reexport` all query this same table.
   - Splat imports and splat `$reexport` always skip `_`, `__`, `$internal`, `main`, and the target's private imports.
   - Re-exports preserve exact underlying identity: diamond re-exports of the same declaration never collide; cyclic re-exports with no declaring origin are compile errors; re-exporting a `$shadowable` or `$program const` preserves its kind.
   - Selective `$reexport` inside a library/folder may promote an `$internal` symbol from a sibling submodule into the facade's public API (while the submodule itself stays unimportable from outside); splat `$reexport` never promotes `$internal`.
2. **Record field privacy rules:**
   - Reading, writing, or pattern-destructuring a `_` field outside its declaring file (or an `$internal` field outside its boundary) is a compile error; destructuring only public fields (`let [owner] = alice`) stays allowed.
   - Constructing a record via literal syntax (`Account[...]`, `Stamp[...]`) or record spread (`Account[a... ...]`) outside the visibility boundary of any of its fields is a compile error, even if the hidden field has a default—callers use the module's constructor functions.
   - Value copying and `=?` work normally on values with hidden fields.
3. **Interaction of `$program const` with `$shadowable`, re-exports, `$internal`, and diagnostics:**
   - Trying to shadow an imported `$program const` with plain `const X = ...` is a compile error pointing directly to `$program X = ...` (preventing silent local-only shadowing).
   - Setting a non-`$program` constant with `$program mod.X = ...` is a compile error explaining how to declare it `$program const`.
   - Overriding a `$program const` through a `$reexport` resolves to its declaring module; setting the same underlying flag twice (directly, via re-export, or via a bundle) to different values in one scope is a compile error naming both sites.
   - `$program` overrides are collected from the entry header before resolving top-level compile-time `if`s, so import order in the entry file never breaks conditional imports.
   - `$program alias.FLAG = value` counts as a use of `alias` (no spurious unused-import warning).
   - `$internal $program const` composes cleanly: a library's own tests inside its boundary can toggle zero-cost internal flags (such as crash/fault injection) that remain invisible and unsettable outside the library.
   - An entry file that imports code reading a required `$program const` (declared without `= default`) without setting it gets a compile error naming the flag and its declaring module.
   - A `$program` override in a library header or in an ordinary helper function (not entry header, `main`, or `$test`) is a compile error naming the allowed places.
   - Cyclic default expressions among `$program const`s are compile errors naming the cycle.
4. **Demand-driven compiler cost:**
   - Privacy boundary checks run only when a cross-file reference hits an `$internal` symbol and cache each directory's library root once (O(path depth) per unique directory).
   - Multi-configuration `$test` compilation groups tests by distinct `$program` flag vectors: test files with no per-test overrides compile once (zero added cost).
