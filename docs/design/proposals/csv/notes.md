# CSV Module Design — Working Notes

## Brief & Scope
- Framed as **D69** (confirmed next free open-decisions number; highest in `open_decisions.md` is D68).
- Three core questions from `brief.md`:
  1. **Reading**: rows as lists of text, rows as records by header name (typed, numbers checked, failure with row & column), rows as dicts keyed by header, large files streamed row by row (memory), separator other than `,` (TSV), quoting per RFC 4180, BOM, header-less file. What's the one spelling a Python user finds first?
  2. **Writing**: records or lists of rows to CSV text or a file, quoting only where needed, header from record's field names.
  3. **Module and names**: where it lives (`import csv` vs prelude) and what each function is called, consistent with JSON (`from_json`, `to_json`, `parse_json`). Cold read every new name in `~/dev/tmp/naming-1107/`.
- Dogfood: >= 10 realistic programs (CSV to JSON, column sums, filtering rows, joining two CSVs, TSV export, large log streamed, bad data reported with line, writing a report, etc.), graded 1–5 on obvious, discoverable, concise, safe by default, complete vs Python `csv`, Go `encoding/csv`, Rust `csv` crate, TypeScript, Swift.
- Implementation plan sized for one round (Dewy library module, tests, `LANGUAGE.md` section, plus any small compiler hooks if needed).

## Survey Findings So Far
- `lib/std/csv.jo` (old Sloppy stdlib, undocumented in `LANGUAGE.md`):
  - `csv_rows(text: str, sep: u8 = ',') -> str[][]` — skips blank lines, strips UTF-8 BOM, handles quotes & `""`, returns `str[][]`. Prover fact in `compiler/facts_text.dewy` knows every row has `length >= 1`.
  - `to_csv(rows: str[][], sep: u8 = ',') -> str` — quotes fields containing `sep`, `"`, `\n`, `\r`; emits `\n`.
  - `from_csv[T](text: str, sep: u8 = ',') -> T[] | TextError` — maps header names (lowercased, spaces/hyphens -> `_`) to struct fields, unknown columns skipped, missing columns keep defaults; empty/`NA`/`N/A`/`NaN`/`null` -> `NaN` for `f64`, `none` for optional, default for `int`, `false` for `bool` (very loose/surprising!); uses `from_text` hack by serializing to Jo text.
  - Note: `csv_rows`, `from_csv`, `to_csv` are in the Sloppy prelude today, NOT documented in `docs/LANGUAGE.md`, and `compiler/module_paths.dewy:171` still has a Sloppy-era hint `import csv` -> `csv_rows(text) is there without an import`.
- JSON in `docs/LANGUAGE.md`:
  - `from_json<T>(text)` -> `T | TextError` (in prelude, no import). Unknown fields skipped, missing fields keep defaults (`none` for optional), missing required field -> `TextError`. Checks refined integers, reads `secret<T>`, `rational`, `Date`/`Instant`.
  - `to_json(value)` / `to_json(value indent)` -> `string` (in prelude). Refuses `secret<T>` at compile time (D10 proposes `secrets='reveal'`).
  - `parse_json(text)` -> `Json | JsonError` (in prelude).
- Other stdlib modules in Dewy:
  - `import argparse` (`lib/argparse.dewy`) — pure Dewy over `fields(S)`, `$field`, `T(text)`.
  - `import time` (`lib/time.dewy` + `lib/time/*.dewy`, plus prelude `now`, `today`, `date`, `instant`, `zoned`, `Duration`).
  - `import ranges` (`lib/ranges.dewy`), `import net` (`lib/net.dewy`), `import physics` (`lib/physics.dewy`).
  - Note: `import p"@lib/std/files.dewy" as files` appears in D40/D42 proposals (not yet implemented as `files.open`), while `lib/core/os.jo` has `open_file(path: str) -> File?`, `read_line(f: mut File)`, `read_bytes(f: mut File, n: int)`, `close(f: mut File)` and `lib/std/task_input.jo` wraps them as cancelable.
- Generators (D45, landed in `docs/LANGUAGE.md`):
  - `lazy` produces `generator<T>`.
  - Failures travel as values: `generator<Row | CsvError>` or `generator<array<string> | FileError | ...>`.
  - `loop row in stream or_throw { ... }` unwraps items and forwards the failure!
  - `defer` inside `lazy` cleans up open files on normal finish, `break`, failure, or drop!
- Reflection (`compiler/reflect_ops.dewy`):
  - `fields(T)` exposes `f.name` (comptime string) and `f.type` (typeval).
  - Does NOT yet expose `f.has_default` / `f.default` or `T` optional unwrapping directly without checking how `T(text)` / overloads work. Let's probe!
- Errors & Validation (D11, D42, D48, D57):
  - `ValidationError[message input]` is the unified error for `T(text)` (`NotAnInteger`, `TooManyDigits` are children of `ValidationError`).
  - `TextError[message line column path]` is currently used by `from_json` and `from_text` (`JsonError[message line column]` by `parse_json`).
  - One-off errors `error"..." & [...]` and nominal `type of error & [...]` (e.g. `CsvError` or `ParseError` or `TextError`).
