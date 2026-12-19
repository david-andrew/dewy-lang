# Developing the Dewy compiler

The compiler connects an in-process Dewy frontend to a compact checker, runtime,
native/web backends and libraries. It is an experimental subset of Dewy;
start with the [language guide and executable tour](LANGUAGE.md).

Projects mark test functions with `$test` (checked by `$expect`) and run them
with `./tools/dewy test file.dewy [name filters...]`; see the
[project testing guide](LANGUAGE.md#test-a-project). `./tools/dewy test --watch
file.dewy` reruns them after edits, including changes to imports and embedded
assets. The Python commands below validate the compiler itself.

## Work on this checkout

```sh
python3 -m tools.core test --quick               # edit-loop smoke suite
python3 -m tools.core test                       # full gate
python3 -m tools.core test -k record             # select relevant checks
python3 -m tools.core test -n 0                  # run the full gate serially
python3 -m tools.core test -n 2                  # choose the worker count
python3 -m tools.core test -k shader_driver      # compile/link shaders with GLES
python3 -m tools.core watch examples/paddle.dewy
tools/dewy                                       # interactive Dewy session (stdin a terminal)
python3 -m tools.core check examples/tour.dewy
python3 -m tools.core build examples/tour.dewy --release -o /tmp/tour
python3 -m tools.core path                       # immutable executable for scripts/benchmarks
python3 -m tools.core --bootstrap test           # build from the pinned G2 and verify convergence
```

The first command builds from C. Later commands reuse the compiler when its
sources, libraries and build inputs are unchanged, or rebuild with the previous
compiler. Failed builds stop the command and leave the previous toolchain
intact; tests never silently fall back to it. Concurrent invocations share a
build lock and use separate immutable snapshots. Unchanged launches compare file
metadata rather than hashing every source. `--bootstrap` forces a live rebuild
from the verified G2. Pass an empty directory to `--seed-cache` to rebuild G2 from C.
The cache and build logs live in `__dewycache__/compact-core/`; removing that
directory resets it.

`test` runs pytest with the first of the checkout's `.venv` Python, the main
checkout's (from a worktree) and the current Python that has pytest, and stops
before the cases with a one-line instruction when none does. Install pytest, pytest-xdist and Pillow there (`uv sync` installs
the dev group) and have Node available for the web checks. A full `test` uses up
to four workers when pytest-xdist is available, grouping compilation batches by
test function and build mode. Commands with extra pytest arguments stay serial
unless given `-n`. Tests stop at the first failure; `test --maxfail=0` collects
every failure.

`test --quick` selects language/value behavior, imports, diagnostics, a headless
game model and the development driver, on native/web and default/release builds.
The full gate adds the broader regression corpus, rendering, networking, watch
and editor coverage. Value checks share small compilation batches; a failing
batch is split to identify the responsible cases, and `-k <case-name>` gives a
single-case reproducer. Shader checks need EGL/GLES3 libraries and are skipped
locally when unavailable. The initial build needs Python, a C compiler and `make`.

For routine edits, start with a relevant `test -k ...` selection and use the
quick suite when a change crosses language/tooling boundaries. CI
(`.github/workflows/ci.yml`) bootstraps from C, runs the full gate on Linux
x86-64 and smoke checks on Windows x64, macOS ARM64 and Linux ARM64 using
cross-built compilers, then uploads `dewy-core-<host>-<commit>` toolchains.

## Golden cases and the acceptance ladder

```sh
python3 -m tools.core cases [-k WORDS] [--update]   # tests/cases golden files
python3 -m tools.core ladder [--update-ratchet]     # acceptance-ladder scoreboard
```

- Language behavior that only needs stdout, an exit code or a diagnostic is a
  golden case: `tests/cases/<area>/<name>.dewy` with `.out`/`.err` files and an
  optional header ([format](../tests/cases/README.md)). Pytest
  (`tests/test_core_*.py`, shared helpers in `tests/support.py`) is for
  multi-file programs, servers, timing, the editor and IR inspection.
- New tests are not quick by default. Add `# quick` or `core_quick` only for a
  representative, low-cost smoke check; leave exhaustive variants in the full gate.
- `test` runs the cases first (`--quick`: those marked `# quick`), then, for
  the full gate, the ladder's core versions and its ratchet, then pytest. `-k`
  and `-n` apply to all of them.
- Tests marked `nightly` (the release-mode run of each `test_selfhost_*` leaf
  differential test, added by `tests/conftest.py`) are skipped by `test` and
  CI; the scheduled `fuzz-nightly.yml` runs them (`pytest -m nightly`).
- The [ladder](../tests/ladder/README.md) builds each program's `design.dewy`
  and `core.dewy` natively in release mode and compares stdout with
  `expected.out` from independent Python oracles; programs that must be
  rejected instead need a matching semantic diagnostic, and `open` programs are
  listed but not counted. Every core version must pass; design programs listed
  in `ladder.json`'s `design_passing` must keep passing, and
  `--update-ratchet` adds newly passing ones.

### Leaf oracle

Leaf probes check their live results against `tests/fixtures/leaf_outputs/`.
To update selected expectations, run those tests with `--leaf-oracle=capture
--leaf-capture DIR` in a fresh directory, then run `python3 -m tests.leaf_oracle DIR`
and review the fixture diff. Recording drops unused shared values.

Records do not depend on diagnostic wording. Before recording and comparing,
the oracle reduces each compiler diagnostic to its place and severity
(`file:line:col: error`), keeps its source line and caret, and drops its
message, `note:` and `help:` lines; probe stubs' `error:N:message` lines keep
only their numbers. Exit status, counts, program output, IR dumps and every
other line stay as they were. Message wording is tested by the golden cases'
`.err` files (`tests/cases/`), so rewording a message changes no leaf record.
To convert records taken from a branch recorded before this, run
`python3 -m tests.leaf_oracle --normalize`. Editor sessions (JSON-RPC) are
recorded in full except their completion lists, which keep the program's own
names, the keywords and the names the session's source uses (`names` in the
record), and give the number of other names as a power-of-two bucket with
their kinds and fields, so adding a library name changes no session record
(`--normalize` leaves a session record without `names` as it is: re-capture it).

The oracle keys repeated values by a prefix of their canonical JSON's SHA-256.
A string in the run list references a whole run. Within a run, a field such as
`$stdout` references a shared value for `stdout`. Module files merge by test name.
Conflicting changes to the same test or different values for one shared key
require review.

`python3 -m tools.core test` configures the Git merge driver once per clone.
To enable it before the first test or landing rebase, run this in the clone:

```sh
git config --local merge.dewy-leaf.driver 'python3 -m tools.merge_leaf_fixtures %O %A %B %P'
```

## Fuzzing Dewy programs

```sh
python3 -m tools.core fuzz [--seed N] [--count N] [--minutes M]   # default: 50 seeds
python3 -m tools.core fuzz --seed 259 --print                      # one program and its oracle output
```

- `tools/compiler/dewy_fuzz_programs.py` generates typed, bounded programs in
  the documented surface: fixed-width and checked `int` arithmetic, floats,
  records, arrays, dicts and sets, snapshots, `@` places, closures, loops,
  ranges, comprehensions, `if`/`match`, optionals and unions, errors with
  `or_throw`, interpolation, recursion and `$runtime_assert`. A Python
  interpreter of the same tree is the oracle; it copies values eagerly and
  shares nothing with the compiler.
- Each seed also yields metamorphic variants that must print the same output:
  an identity copy, reordered independent statements, an outlined helper and a
  loop rewritten as a comprehension.
- `tools/compiler/dewy_fuzz.py` compiles a batch of programs as modules of one
  program in each mode (native and web, default and release), runs it once and
  compares each program's output with the oracle. A failure is confirmed alone,
  shrunk, and written to `build/dewy-fuzz-failures/<kind>-seed<N>/`
  (`--failures DIR` elsewhere) with the program, expected and actual output.
- To add a feature: a node with `render` and `eval`, a `Generator.block_<feature>`
  listed in `FEATURES`; variants and shrinking need nothing more. Programs the
  oracle cannot judge (an out-of-range index, too much work) are discarded and
  regenerated.
- The full gate runs a three-seed smoke check; `.github/workflows/fuzz-nightly.yml`
  fuzzes a fresh seed range for 25 minutes each night and uploads failures.
- `python3 -m tools.compiler.fuzz` is the older differential check of generated
  implementation-language (Sloppy) programs across build modes.

## Use the current compiler from another project

`tools/dewy` is an executable launcher with the same arguments as the compiler:

```sh
/path/to/dewy-lang/tools/dewy main.dewy
/path/to/dewy-lang/tools/dewy build main.dewy --release -o game
/path/to/dewy-lang/tools/dewy --version
```

It keeps the caller's working directory and replaces itself with the current
compiler, rebuilding it only when its inputs changed. `dewy-core --print-lib`
reports the active library directory, including `DEWY_CORE_LIB` overrides.

## Editor

The [VS Code extension](../editors/vscode/README.md) runs `dewy-core lsp` (`compiler/lsp.jo`,
`compiler/ide.jo`) for diagnostics, completion, hover, navigation, rename, signature help,
semantic tokens, inlay hints, quick fixes, code lenses and formatting on unsaved text, and debugs
with CodeLLDB. It uses `dewy.core.path`, else a bundled toolchain, else `~/.dewy/bin/dewy-core`,
else `dewy-core` on the PATH. For checkout development set `dewy.core.path` to the absolute
path of `tools/dewy`; **Dewy: Restart Language Server** picks up compiler edits.
`dewy-core lsp --dump file.dewy` prints what one check reports to the server.

## Build a standalone toolchain

```sh
python3 -m tools.compiler.build --bootstrap --output /tmp/dewy-core
/tmp/dewy-core/bin/dewy-core --version
/tmp/dewy-core/bin/dewy-core new /tmp/my-dewy-game
/tmp/dewy-core/bin/dewy-core watch /tmp/my-dewy-game/main.dewy
/tmp/dewy-core/bin/dewy-core build examples/paddle.dewy --target wasm32 -o /tmp/paddle
```

Use a new output directory or replace a previous builder output. It contains a standalone `bin/` and `lib/`,
source snapshots, build logs and a hash manifest (`build.json`). The independent
bootstrap requires Linux x86-64. Rebuild from an existing compiler without C:

```sh
python3 -m tools.compiler.build --seed /tmp/dewy-core/bin/dewy-core --output /tmp/dewy-core-next
```

On Linux x86-64, `--bootstrap` (also spelled `--bootstrap-archive`) builds the historical G2 from the
checked-in source capsule. It also accepts a digest-verified G2 from the seed
cache. Use an empty cache directory for a cold, offline build.

```sh
python3 tools/compiler/build.py --bootstrap --seed-cache ./seed-cache --output ./live
```

The builder compiles the checkout's compiler and library with G2, then compares
adjacent live builds at the same output path. An older G2 can require three live
builds. A mismatch on the third build keeps the last two executables and reports
the first differing byte. The seed digest, cache hit or miss, live generation
hashes and build steps are recorded in `build.json`.

`bootstrap-seed/pin.json` identifies the historical commit, build recipe, host
toolchain, flags and reference digests. The pinned commit is a patched historical
one, 93c44671 with later checker rules backported into its frozen Jo twins, held by
the tag `bootstrap-seed-b70d2307`: the C seed reads only Jo, and newer commits have
no Jo twins to archive. From a clone containing that commit,
`python3 tools/compiler/seed_archive.py generate REV DEST` recreates the archive
and member inventory. The cold-clone test builds offline with an empty cache, then reproduces the
executable at the same path using the verified cached G2.

For a quick compiler edit, reuse an existing toolchain's libraries:

```sh
/tmp/dewy-core/bin/dewy-core build compiler/main.jo -o /tmp/dewy-core/bin/dewy-core
```

Changes in `lib/` require rebuilding the toolchain or setting
`DEWY_CORE_LIB="$PWD/lib"` for the compiler under test. Package a toolchain with
the layout CI uses; packaging verifies the payload against the build manifest:

```sh
python3 -m tools.compiler.package /tmp/dewy-core --output /tmp/dewy-core-linux-x86_64.tar.gz
```

The compiler cross-builds for Windows x64, macOS ARM64 and Linux ARM64
(`python3 -m tools.compiler.hosts build`); the `compiler_hosts` check covers
those builds.

To run the ARM64 concurrency stress suite on real hardware, run
`python3 -m tools.pi_stress --host pi4 --repeat 50` (add `--probes-only` for
just the stress probes in `tests/arm64_stress/`, or `-k WORDS` to filter). It
cross-builds the threaded golden cases and stress probes for `aarch64-linux` in
debug and release modes, runs each binary up to `--repeat` times (capped by
`--max-secs`) on the target over SSH, and exits 0 with `SKIP` when the host is
unreachable.

## Speed and bench

```sh
python3 -m tools.core speed                       # compile speed vs HEAD~1
python3 -m tools.core speed --base master --release
python3 -m tools.core speed --checkpoint speed-checkpoint
python3 -m tools.core bench                       # runtime kernels vs C
python3 -m tools.core bench -k "graph records"
python3 -m tools.core bench --instructions        # runtime kernels, instructions
python3 -m tools.core bench --baseline master     # fail on a >3% kernel regression
```

`speed` is the compile-speed gate. It counts the user-space instructions that
compiling a fixed panel takes: the compiler's own source, a synthetic 22k-line
Dewy program and `examples/dunes.dewy`; small-program latency (hello world and
the median tier 1–3 ladder program); and large-program throughput, each tier-4
flagship (`--release` adds the synthetic program in release mode). A yardstick
table follows: each Dewy item's root source lines, estimated milliseconds and
lines/s (instructions at the reference rate, a load-independent proxy), and its
instructions split into root, library and shared work. It compares this checkout's compiler (working tree included)
with the base commit's and fails when any item needs more than `--limit`
percent (default 1) more. Each compiler is its commit's own fixed point and uses
its commit's library; base compilers are built in a temporary git worktree
(with the current compiler, or the base's C bootstrap when needed) and cached
by commit under `__dewycache__/speed/`. Counts come from `perf_event_open`
(`tools/compiler/count_instructions.c`), or from valgrind's cachegrind where
hardware counters are unavailable, as on CI. Every item runs twice and must
agree within 0.01%. A cached run takes about 30 s with counters, about 6
minutes under valgrind.

When a compiler cost is intended, add a line `speed: accept <reason>` to the
commit message; any such line between the base and HEAD waives the base
comparison. A program's own source growth is never waived that way, because
both compilers compile the same source and the row cannot show it. Two cases
fail unless an accept line names the program (its directory name, or its
number):

- **Fallback:** a base too old to build a program's new source is measured on
  its own copy. The row prints `FALLBACK`, splits compiler from source growth
  and is left out of the throughput and phase gates.
- **Source drift:** for a program whose files changed since the base (only
  those cost an extra measurement), the candidate also compiles the base's
  copy; the report splits compiler alone from source alone. Source growth over
  `--limit` fails.

`--checkpoint TAG` also compares with a fixed revision so that sub-limit losses
cannot compound silently; accept lines never waive it, except a line naming a
program's own growth. The coordinator moves the tag after reviewing accepted
costs:
`git tag -f speed-checkpoint <commit> && git push -f origin speed-checkpoint`.
CI runs the gate (default panel) on every push against the previous pushed
commit.

`bench` builds the [application kernels](../bench/README.md) in Dewy default
and release modes and in C (`cc -O2`), runs each binary a few times
(`--runs`, default 3) and prints median kernel milliseconds, the Dewy/C ratios
and whether all outputs match. It is a quick look on a shared machine, not a
gate. `bench --instructions` counts the user-space instructions of each Dewy
build's whole run instead, with `speed`'s counter. `bench --baseline REV` also
builds REV's compiler as `speed` does (same cache) and fails when any kernel and
mode needs more than `--limit` percent (default 3) more instructions than REV's
build, or prints a different checksum; a base that cannot build a kernel is
noted, not compared. It is the check for the rule that no bench kernel regresses
more than 3%: run it against the main line before merging optimizer, code
generation or library changes. A cached run takes about 20 s with counters.
Without counters it uses valgrind with inputs a tenth the size (`--counter
valgrind` forces this); CI does not run it. `build --time` reports compiler phases and, on Linux x86-64, the
instructions of each phase for the program's code, the library's (`lib/`) and
neither; `DEWY_PAR_TIME=1` adds
optimizer and emission timing. `python3 -m tools.compiler.fuzz` runs bounded
differential checks of native/web, default/release and `-g` builds on
generated programs.

## Source layout and bootstrap

- `compiler/frontend.jo` dispatches Dewy and implementation-language source.
- The live compiler uses Dewy for the frontend, checker, optimizer and code generation.
  Jo modules provide shared storage, opcode tables and platform bridges.
- `lib/` contains containers, platform support, graphics, input, audio and other
  libraries. Dewy programs can import `.jo` library modules directly.
- `bootstrap-seed/` contains the pinned C and Jo bootstrap sources and build recipe.
  The resulting G2 compiles the live sources to a byte-identical fixed point.

## Releases and installers

A toolchain release publishes the packages CI already built and tested for one
commit; nothing is rebuilt. Its tag is `dewy-<language version>-dev.<commit
date, UTC>.<12-digit commit>` (`python3 -m tools.compiler.release tag SHA`), so
each commit has exactly one tag. Tags and releases are never replaced. Assets:
`dewy-core-{linux-x86_64,linux-arm64,macos-arm64,windows-x86_64}.tar.gz` with
`.sha256` sidecars, `install.sh`, `install.ps1` and `SHA256SUMS`. Each archive
holds `dewy-core/` with `bin/`, `lib/`, `PACKAGE.json` (payload hashes) and
`RELEASE`, plain text: `dewy-toolchain-release 1`, then `version`, `platform`
and `revision` lines.

Two channels name releases. **Nightly** is the newest published release:
`.github/workflows/nightly.yml` runs twice a day, at 15:17 and 04:47 UTC, off the hour because GitHub delays top-of-hour schedules by hours (or by hand:
`gh workflow run nightly.yml`), picks master's newest first-parent commit
with a successful push run of CI that certifies (`release nightly`), and
calls `release.yml` for it. It publishes nothing when that commit already
has a release, or when the commit's `.github/workflows` differ from master's
head (GitHub refuses such a release; a commit that changes only paths CI
ignores is never certified, so the nightly waits for the next one).
**Stable** is the `DEWY_STABLE_TAG` repository variable, moved at language
milestones with one command, which checks that the release is published and
complete, sets the variable and redeploys the site; nothing is rebuilt:

```sh
python3 -m tools.compiler.channel --promote TAG
gh workflow run release.yml -f sha=<40-digit commit> -f branch=master [-f site_ref=master]   # one release by hand
```

(A repository variable, not a tracked file: a workflow's built-in token
cannot write variables, but a commit pushed by a workflow would race
`land.sh`'s local fast-forward of master. Promotion runs from a maintainer's
`gh`.)

`.github/workflows/release.yml` (dispatched, or called by `nightly.yml`), in order:

1. Requires the commit to be on `branch` and a successful push run of CI for
   that exact commit in which every job passed, including the speed gate and all
   host checks (`release certify`).
2. Downloads the four packages from that run by run ID and checks them: the
   sidecar, the member paths, the `PACKAGE.json` revision and payload hashes,
   and `RELEASE` (`release assemble`).
3. Creates a draft release, then checks that the draft holds exactly those
   assets.
4. Installs the draft's assets on all four hosts, then builds and runs a
   program natively and for the web.
5. Publishes the release with `--latest=false`, so Latest stays on the archived native release that old installers download. A failed run
   deletes its unpublished draft. The notes list the commit subjects since
   the newest earlier release the commit descends from (`release notes`).
6. Dispatches `deploy-site.yml` on `site_ref` with input `nightly_release`
   (leave `site_ref` empty to skip this).

Install, switch, update and roll back:

```sh
curl -fsSL https://dewy-lang.org/install.sh | bash        # stable; [-s -- --nightly | --release TAG, --prefix DIR --no-modify-path]
dewy update                      # the installed channel's newest release
dewy update --stable | --nightly # switch channel and update
dewy update --release TAG        # install and pin; TAG may be a date YYYY-MM-DD (that day's newest) or a commit
dewy update --list               # all releases, marking stable, nightly, installed and previous
dewy version                     # active tag and channel: "<tag> (stable|nightly|pinned)"; --version prints the tag only
dewy rollback
```

On Windows, `install.ps1 [-Stable|-Nightly|-Release TAG] [-Prefix DIR]
[-NoModifyPath] [-List]` does the same and changes only the user PATH. The
installers support Linux x86_64/aarch64, macOS arm64 and Windows x86_64, and
stop on any other host before changing anything. A channel install checks the
channel file's digests; `--release` checks the release's own `SHA256SUMS`.
`PREFIX/toolchains/channel` records `stable`, `nightly` or `pinned`; a plain
update of a pinned install changes nothing and says how to follow a channel
again. Rollback leaves the channel as it is.

Each install runs as one transaction:

- downloads are verified before extraction;
- archives with links, absolute paths or `..` are rejected;
- the toolchain is staged under `PREFIX/toolchains` (default `~/.dewy`) and
  must pass a smoke test: `--version`, then build and run a small program;
- it is renamed to `toolchains/<tag>`, and the two-line pointer
  `toolchains/current` (active tag, previous tag) is replaced by one rename.

An interrupted install leaves the previous toolchain active; a lock serializes
installers. `PREFIX/bin` holds the launchers `dewy` and `dewy-core` (`.cmd` on
Windows). Both run the active `bin/dewy-core` and handle `update`/`rollback`
themselves with the saved installer (`PREFIX/libexec`). On update, it verifies
and runs the target release's installer before taking the lock, unless that
installer is older: each installer carries a `dewy-installer-revision` line,
and the saved installer is always the newest one that has seen the prefix
(a piped install of a release with an older installer fetches the site's
installer for it). Releases from before the channels have revision 1. A
download failure warns and falls back to the saved installer. `dewy version` and
`dewy --version` print the active release tag. A failed install or update can
be retried with the install command above, or
`irm https://dewy-lang.org/install.ps1 | iex` on Windows.

The installers keep one previous toolchain. A marked block in the shell startup
files puts `PREFIX/bin` first on PATH. A legacy installation (`~/.dewy/current`,
`~/.dewy/dewy`) is left untouched, and `bin/udewy` explains that µDewy is
retired. `DEWY_INSTALL_CHANNEL_URL` and `DEWY_INSTALL_DOWNLOAD_URL` (default
`https://github.com/david-andrew/dewy-lang/releases/download`) select a mirror
or a local directory. `tests/test_installers.py` covers the transactions with
fake releases; its PowerShell checks run on Windows CI.

The website publishes `toolchain-channel.txt` (stable, from
`DEWY_STABLE_TAG`; a master deploy fails without it), `toolchain-nightly.txt`
(the newest release, or the `nightly_release` input) and
`toolchain-releases.txt` (every published release, newest commit date first:
`dewy-toolchain-releases 1`, `release <tag>` lines, `end`). Installers find
the nightly file and the index next to the channel file. The site build
writes them:

```sh
python3 -m tools.compiler.channel --tag TAG --output dist/toolchain-channel.txt   # or --latest; --index
```

The digests come from the release's `SHA256SUMS`, cross-checked against
GitHub's. Channel format version 1:

- ASCII with LF line endings, at most 64 lines;
- first `dewy-toolchain-channel 1`, then `release <tag>`;
- then one `sha256 <64 lowercase hex> <asset>` line for each archive and
  installer;
- last `end`.

Anything else, including a missing `end`, invalid lines or CRLF, makes the
channel invalid. Installers parse it line by line and never evaluate it.

The legacy `native-*`/`udewy-*` releases stay published, labelled "Archived
implementation". The newest complete one stays Latest, so cached legacy
installers keep working. `python3 -m tools.compiler.archive_legacy_releases`
prints the plan, and `--apply` carries it out.

## Releasing the VS Code extension

Versions: the language stays at 0.0.0 until David decides otherwise. The extension
(`editors/vscode/package.json`) only gets **patch** bumps, at most **one release per day**;
a minor bump needs David's approval.

1. Bump the patch version in `editors/vscode/package.json`, commit, push.
2. `git tag vscode-vX.Y.Z && git push origin vscode-vX.Y.Z`.

`.github/workflows/extension.yml` bootstraps the compiler, cross-builds the other hosts,
smoke-checks each toolchain on its own runner and packages one VSIX per platform with the
toolchain bundled (linux-x64, linux-arm64, darwin-arm64, win32-x64), plus a universal VSIX
without one. It publishes them to the VS Code Marketplace and Open VSX with no stored tokens
(GitHub OIDC exchanged for short-lived credentials). Package locally with:

```sh
python3 -m tools.compiler.vsix --output /tmp/dewy.vsix
python3 -m tools.compiler.package /tmp/dewy-core --output /tmp/dewy-core-linux-x86_64.tar.gz
python3 -m tools.compiler.vsix --target linux-x64 --toolchain /tmp/dewy-core-linux-x86_64.tar.gz \
    --output /tmp/dewy-linux-x64.vsix
``` It runs in the GitHub environment `marketplace-publish`, which only admits
`vscode-v*` tags and the main branches.

One-time setup:

- **Marketplace:** Azure managed identity → Federated credentials → GitHub Actions:
  organization `david-andrew` (ID `41205753`), repository `dewy-lang` (ID `141009909`),
  entity Environment `marketplace-publish`. Subject:
  `repo:david-andrew@41205753/dewy-lang@141009909:environment:marketplace-publish`.
  Put the identity's Client ID and Tenant ID in repository variables `AZURE_CLIENT_ID` and
  `AZURE_TENANT_ID`. Run the Extension workflow by hand with *whoami* to print the identity's
  Marketplace id and add it as a Contributor member of the RedFoxLabs publisher.
- **Open VSX:** Settings → Trusted Publishers → namespace RedFoxLabs → GitHub Actions: owner
  `david-andrew`, repository `dewy-lang`, workflow `extension.yml`, environment
  `marketplace-publish`.
