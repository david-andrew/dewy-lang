# D69. A `csv` module (round 1)

Follow-up to the 12-script sweep (`~/dev/tmp/scriptsweep/report/README.md`, Rank 6: `03_csv_to_json.dewy` had to write a 54-line RFC 4180 parser where Python uses `csv.DictReader` in three lines) and the undocumented Sloppy-era `lib/std/csv.jo`.

## Summary

### Recommendations

| Question | Kind | Recommendation | Unblocks | Reversible? |
|---|---|---|---|---|
| **Q1. Reading** | (b) new library surface | Eager readers returning `array<...> \| CsvError` (plus file failures for `Path`): `csv.read<T>(source)` for typed records matched by header (via `T(text)`), `csv.dicts(source)` for `dict<string string>` rows, `csv.rows(source)` for raw `array<string>` rows; plus lazy streaming twins `csv.stream<T>`, `csv.stream_dicts`, `csv.stream_rows` returning `generator<...>` (O(1) memory, automatic `defer` close, per-row error recovery without `or_throw`). Every reader accepts either a `Path` or a `string`, strips a leading UTF-8 BOM, skips blank lines, enforces strict RFC 4180 quoting and rectangular width (on `read`/`dicts`), and takes `delimiter=","` (type `char`), `header=true`, and (on `dicts`) `columns=[]`. Failures return `csv.CsvError` with `message`, `line`, `column`, and `column_name`. | Reading any CSV or TSV file or text safely into records, dicts, or raw rows, including multi-gigabyte files and bad-row reporting. | Yes — additive library module; strict defaults can be relaxed later without breaking callers. |
| **Q2. Writing** | (b) new library surface | `csv.to_text(rows)` returns a CSV `string`; `csv.write(path rows)` writes atomically to a `Path` (accepting either an `array` or a `generator`, deleting the temporary file if a generator fails mid-stream). Both accept typed records (header from `fields(T)`, omitted with `header=false`), `array<dict<string string>>` (optional `columns=[]`, `header=true`), and `array<array<string>>`. Quotes only when needed (`delimiter`, `"`, `\n`, `\r`), escapes `"` as `""`, writes `\n`, and rejects `secret<T>` fields at compile time (matching `to_json`). | Exporting reports, filtered tables, TSVs, and streamed transforms with round-trip fidelity and atomic file safety. | Yes — additive library surface. |
| **Q3. Module and names** | (c) module & names | Place the library in `lib/csv.dewy`, imported as `import csv` (not in the prelude). Remove the undocumented Sloppy `csv_rows`/`from_csv`/`to_csv` from Dewy's prelude surface with a diagnostic pointing to `import csv`. Public names: `csv.read<T>`, `csv.dicts`, `csv.rows`, `csv.stream<T>`, `csv.stream_dicts`, `csv.stream_rows`, `csv.to_text`, `csv.write`, `csv.CsvError` (`message`, `line`, `column`, `column_name`), and keywords `delimiter=`, `header=`, `columns=`. | Zero-cost builds for non-CSV programs, Python-familiar `import csv` discovery, and clean un-prefixed names. | Yes — module location and names are freely changeable before 1.0. |

### Every new spelling (all cold-read in `r50`, `r51`, `r52`)

- Module: `import csv` (`lib/csv.dewy`).
- Reading (eager): `csv.read<T>(source)`, `csv.dicts(source)`, `csv.rows(source)`.
- Reading (streaming): `csv.stream<T>(source)`, `csv.stream_dicts(source)`, `csv.stream_rows(source)`.
- Writing: `csv.to_text(rows)`, `csv.write(path rows)`.
- Error type and fields: `csv.CsvError` (`message:string`, `line:int64`, `column:int64`, `column_name:string`).
- Keyword options: `delimiter:char = ","`, `header:bool = true`, `columns:array<string> = []`.

### Strongest counterarguments

1. **Prelude (`from_csv<T>`, `to_csv`, `csv_rows`) vs. `import csv`.** JSON (`from_json<T>`, `to_json`, `parse_json`) lives in the prelude with no import, and `from_csv<Sale>(x)` / `to_csv(sales)` both passed the cold read (`r50`, confidence 4/4/3 and 4/5/4). A CSV-to-JSON script under `import csv` imports `csv` while calling `to_json` bare.
   *Why `import csv` still wins:* CSV needs eight functions and an error type (raw rows, dicts, typed records, three streaming forms, text write, file write, `CsvError`). Putting all nine in the prelude crowds global scope with awkward prefixes (`stream_csv_dicts`, `write_csv`), adds compile overhead to every non-CSV build, and surprises Python/Go/Rust users whose first instinct is `import csv` — matching `import argparse` (`lib/argparse.dewy`), `import ranges`, and `import time`.
2. **`delimiter=` vs. `separator=`.** D48 (`argparse`) uses `separator=","` for splitting one command-line argument. Using `delimiter=","` in `csv` introduces a second word for a separator across the standard library.
   *Why `delimiter=` still wins:* in `r51`, `delimiter="\t"` scored **4, 5, 5** with zero field-vs-record confusion for two of three readers, while `separator="\t"` scored **4, 4, 4** with two readers noting it could suggest record/line separators; `delimiter=` is also the exact Python `csv` and Rust `csv` spelling that newcomers try first. If library-wide uniformity with D48 matters more, `separator=` also passed 3/3 and is a one-word swap.
3. **Eager-by-default (`array`) vs. streaming-by-default (`generator`).** Python's `csv.reader` and Rust's `csv::Reader` stream by default, avoiding accidental whole-file loads.
   *Why eager-by-default wins in Dewy:* a fallible `generator<Sale | CsvError>` cannot be collected with `[g...]` into `array<Sale> | CsvError` — it produces `array<Sale | CsvError>`, forcing every ordinary script (CSV-to-JSON, sorting, joining, `.length`, indexing) to write `[loop s in csv.read<Sale>(p) or_throw s]`. Eager `read`/`dicts`/`rows` keep the 80% path to one `or_throw`, while `stream`/`stream_dicts`/`stream_rows` cover large files in one word swap.
4. **Strict RFC 4180 vs. lenient parsing (and exact headers vs. normalized headers).** Old `lib/std/csv.jo` silently accepted unclosed quotes, bare quotes, empty floats as `NaN`, empty bools as `false`, and matched `"Unit Price"` to `unit_price`. Strict parsing rejects messy exports until cleaned or read via `csv.dicts`.
   *Why strict wins:* Dewy is safe by default; silent `NaN` on blank cells and silent swallowing of unclosed quotes corrupt downstream math and merge thousands of rows into one cell. Exact header matching mirrors `from_json<T>`, and a missing-column error automatically checks normalized near-matches (`missing column 'unit_price' (header has 'Unit Price')`).

---

## Prior art and existing Dewy rules

Checked before proposing any spelling:

- **`lib/std/csv.jo`** (prior art from the previous implementation language, undocumented in `docs/LANGUAGE.md`): defines `csv_rows(text: str, sep: u8 = ',') -> str[][]`, `to_csv(rows: str[][], sep: u8 = ',') -> str`, and `from_csv[T](text: str, sep: u8 = ',') -> T[] | TextError`. Takes a `u8` separator (forcing `uint8(59)` in Dewy), strips a UTF-8 BOM, skips blank lines, silently eats unclosed/bare quotes, turns empty/`NA` floats into `NaN` and empty bools into `false`, and serializes rows to Jo text to call `from_text`. `compiler/facts_text.dewy:60-66` records the prover fact that `csv_rows` returns rows of `length >= 1`. `compiler/module_paths.dewy:171` still carries a Sloppy-era hint pointing `import csv` at `csv_rows`.
- **`docs/LANGUAGE.md` (§ Settings and JSON, lines 4756–4796):** `from_json<T>(text)` -> `T | TextError`, `to_json(value [indent])` -> `string`, `parse_json(text)` -> `Json | JsonError`. Record fields match by name in any order; missing fields keep defaults (`none` for `T?`); missing required field is an error; duplicate object keys are an error; unknown fields are skipped; refined integers are checked; `secret<T>` reads (redacting errors) and fails at compile time on write (`lines 5005–5007`).
- **`docs/LANGUAGE.md` (§ Files, lines 5044–5143):** `Path` (`p"…"`) is distinct from `string`. `p.read_text` returns `string | FileNotFound | FileAccessDenied | IsDirectory | FileExists | FileError | InvalidUtf8 | Canceled`. `p.write_text(text)` writes atomically (temp file beside target, fsync, rename, refuses symlinks) and returns the byte count.
- **`docs/LANGUAGE.md` (§ Command-line arguments & text readers, lines 5162–5222; D11 & D57):** `import argparse` (`lib/argparse.dewy`) is pure Dewy over `fields(S)`, `$field`, `T.__has_name`, and `T(text)`. Builtin types read text via `T(text)` -> `T | ValidationError` (`int`, `int64`, `uint8`, `float64`, `bool`, refined ints, literal unions, `Duration`, `rational`, and custom `__read__`).
- **`docs/LANGUAGE.md` (§ Generators, lines 5846–5898; D45):** `lazy` makes a `generator<T>`. Failures travel as union values (`generator<Row | CsvError>`). `loop x in g or_throw` unwraps and forwards failures; `defer` runs on finish, early `break`, failure, or drop; a loop borrows a named generator without ending it so callers can peek the first row and loop over the rest.
- **`docs/design/decisions.md` (D45, D48, D57, D59, D60, D62, D63; `round-common.md`):** `char` is `string<length=1>`. Bare `import csv` resolves `lib/csv.dewy` ahead of `lib/std/csv.jo` (`compiler/module_paths.dewy:150-156`).
- **`docs/design/open_decisions.md`:** D11 Q5 (`ValidationError` for single-value readers), D40/D42 (leaf file failures under `FileError`, automatic `defer` cleanup), D44 (`Canceled` inferred only inside cancellable scopes), D48 Q6/Q7 (`separator=","` in `argparse`), D64 TG1 (loop-as-stream arguments).
- **`resources/discussion_points.md`** and **`archive/master-pre-restart:site/reference/src/`**: searched for `csv`, `delim`, `from_csv`, `to_csv`; neither specifies a CSV module.

---

## Q1 (b). Reading CSV

Turn this on, and `import csv` reads RFC 4180 CSV (and TSV or any single-character delimited format) into typed records, header-keyed dictionaries, or raw string rows, either eagerly into an `array` or lazily through a `generator`:

```dewy
import csv

# 1. Rows as dicts keyed by header (the Python csv.DictReader 3-liner -> 2 lines)
let rows = csv.dicts(p"{cwd}/people.csv") or_throw          # array<dict<string string>>
printl(to_json(rows 2))

# 2. Typed records matched by header name (numbers, dates, refinements, optionals checked)
Qty:type = int64<n => n >? 0>
Sale:type = [date:Date region:string units:Qty price:float64 discount:float64? = none]
let sales = csv.read<Sale>(p"sales.csv") or_throw           # array<Sale>

# 3. Raw lists of text (headerless or dynamic)
let raw = csv.rows(text) or_throw                           # array<array<string>>

# 4. Different delimiter (TSV, semicolon) and headerless files
let items = csv.read<Item>(p"eu.csv" delimiter=";") or_throw
let pts   = csv.read<Point>(raw_text header=false) or_throw # fills fields in declared order
let ds    = csv.dicts(p"raw.csv" header=false columns=["name" "price"]) or_throw
let sub   = csv.dicts(p"wide.csv" columns=["name" "price"]) or_throw  # selects 2 columns

# 5. Streaming a multi-gigabyte file in O(1) memory (closes automatically on break or error)
loop row in csv.stream<LogRow>(p"access.csv") or_throw {
    if row.status >=? 500 { errors += 1; if errors =? 10 break }
}

# 6. Reporting bad cells with line, column, and header name (or skipping bad rows while streaming)
loop item in csv.stream<Sale>(p"sales.csv") {
    match item {
        s:Sale => total += float64(s.units) * s.price
        e:csv.CsvError => printl("line {e.line} ({e.column_name}): {e.message}" file=stderr)
        e:exception => return e
    }
}
```

### Exact reading rules

1. **Input source (`Path` or `string`).** Every reader (`read`, `dicts`, `rows`, `stream`, `stream_dicts`, `stream_rows`) is overloaded on `string` (pure, returns `... | CsvError`, no file errors or `Canceled`) and `Path` (opens/reads the file, carries `$warn_if path isnt? SafePath`, prefixes `CsvError.message` with `{path.name}: `, and includes the file failures of `Path.read_text`). Because `Path` (`p"…"`) and `string` (`"…"`) are distinct types, there is no path-vs-text ambiguity.
2. **RFC 4180 framing (strict by default).**
   - Strips a single leading UTF-8 BOM (`\u{FEFF}`) automatically.
   - Accepts `\r\n` and `\n` row endings; a trailing line break adds no empty row; empty input yields `[]`.
   - Skips completely blank lines (zero bytes before `\n`/`\r\n`, outside quotes), guaranteeing every raw row has `row.length >=? 1` (prover fact). A quoted empty cell `""` on its own line is a 1-column row `[""]`, not a blank line.
   - Inside a quoted field (started by `"` at field start), `delimiter`, `\r`, and `\n` are literal content, and `""` unescapes to `"`.
   - **Strict errors (`CsvError`)**: unclosed quoted field at EOF (reporting the line where the quote opened), bare `"` inside an unquoted field, and unexpected characters after a closing `"` before delimiter/EOL/EOF.
3. **Delimiter (`delimiter:char = ","`).** Any single ASCII byte other than `"`, `\n`, `\r` (enforced via `char` at compile time for length, and `CsvError` for quote/newline/non-ASCII).
4. **Headers and columns (`header:bool = true`, `columns:array<string> = []`).**
   - **Duplicate headers**: rejected with `CsvError` (line 1, column of the duplicate), matching `from_json`.
   - **Typed `read<T>` / `stream<T>` with `header=true`**: matches record field names exactly (consistent with `from_json<T>`). Unknown columns are skipped. Missing columns keep their declared default (`none` for `T?`); a missing required column is a `CsvError` on line 1, with a near-match hint if a case/space/hyphen variant exists (`missing column 'unit_price' (header has 'Unit Price')`).
   - **Typed `read<T>` / `stream<T>` with `header=false`**: line 1 is data, columns fill `T`'s fields in declared order. Requires a named record type (`$assert T.__has_name`, matching `argparse`), because anonymous records sort fields alphabetically.
   - **`dicts` / `stream_dicts`**: preserves column order (`dict` keys are insertion-ordered). With `header=true` and `columns=["a" "b"]`, selects only those columns (error if any is missing). With `header=false` and `columns=["a" "b"]`, line 1 is data and `columns` supplies the keys; `header=false` with empty `columns` is a `CsvError` pointing to `columns=[...]` or `csv.rows`.
   - **Row width (ragged rows)**: in `read`, `dicts`, `stream`, and `stream_dicts`, every data row must have the header's column count (or `T`'s field count when `header=false`); otherwise `CsvError` (`line 12: expected 4 columns, found 2`). Raw `rows` / `stream_rows` allow variable-length rows so irregular sheets remain readable.
5. **Typed cell parsing (D11 `T(text)`).**
   - `string`: verbatim (spaces preserved, `""` is `""`).
   - `T?` (optional): empty cell `""` gives `none`; nonempty parses as `T`.
   - Required non-string types (`int`, `int64`, `uint8`, …, `float64`, `float32`, `bool`, `char`, `Date`, `Instant`, `Duration`, `rational`, refined integers, literal unions `'paid' | 'pending'`, and user types with `__read__`): parsed strictly via `T(cell)`. An empty cell `""` in a required `float64`, `int64`, or `bool` column is a `CsvError` — never silently `NaN`, `0`, or `false`.
   - `secret<T>`: reads as `T`, wraps in `secret`, and omits the cell text from any `CsvError.message` (matching `from_json`).
6. **Streaming (`stream<T>`, `stream_dicts`, `stream_rows`).**
   - Reads files in 64 KiB chunks (handling multi-line quoted fields and multi-byte UTF-8 sequences split across chunk boundaries) and closes the file via `defer` on normal end, early `break`, failure, or drop.
   - Fail-fast callers write `loop row in csv.stream<Sale>(path) or_throw { ... }`.
   - Callers who want to log and skip bad rows loop without `or_throw`: a bad cell or wrong column count yields `CsvError` and advances to the next row; a fatal I/O, UTF-8, header, or EOF-quoting error yields the error and ends the stream.
7. **Error type (`csv.CsvError`).**
   ```dewy
   CsvError:type = type of error & [
       message:string
       line:int64        # 1-based line number in the input
       column:int64      # 1-based column number (1 = first column)
       column_name:string = ""
   ]
   ```
   `message` always includes location and reason (`sales.csv: line 3, column 'qty': '-2' is not 1 or more`), so `or_throw` to `main` prints a complete diagnostic with zero formatting code.

- **Recommendation:** accept Q1 as specified.
- **Unblocks:** replacing ad-hoc CSV parsers in scripts, typed data ingestion with refinements/dates/rationals, and O(1)-memory log processing.
- **Reversible:** yes before release (strict rules can be loosened additively; relaxing them later never breaks valid callers).

---

## Q2 (b). Writing CSV

Turn this on, and `csv.to_text` renders CSV text while `csv.write` writes atomically to a `Path`:

```dewy
import csv

Summary:type = [region:string notes:string count:int64 revenue:float64]

# 1. Typed records -> CSV text or file (header from fields(Summary), quotes only when needed)
let text = csv.to_text(summaries)                                   # string
csv.write(p"report.csv" summaries) or_throw;                        # atomic write; returns byte count
csv.write(p"report.tsv" summaries delimiter="\t") or_throw;         # TSV export
csv.write(p"no_hdr.csv" summaries header=false) or_throw;           # omit header row

# 2. Lists of strings, or dicts with explicit column order
let raw_csv = csv.to_text([["a" "b"] ["1,2" "say \"hi\""]])
let sub_csv = csv.to_text(dicts columns=["name" "score"])

# 3. Streaming write from a generator (constant memory, atomic: temp file removed on stream error)
let errs = lazy loop e in csv.stream<Event>(p"huge.csv") or_throw if e.kind =? "error" e
csv.write(p"errors.csv" errs) or_throw;
```

### Exact writing rules

1. **Two output functions, never ambiguous.** `csv.to_text(rows ...)` always returns `string` (pure); `csv.write(path rows ...)` always writes to a `Path` and returns `int64 | FileFailure` (byte count, matching `Path.write_text`). A 1-argument `csv.write(rows)` is deliberately not offered (failed cold read `r50`: readers split between returning `string` and printing to stdout, confidence 2/2/2).
2. **Input shapes (overloaded).**
   - `array<T>` (typed record): emits header from `fields(T)` in declared order unless `header=false`. Even an empty `array<Summary>` emits `"region,notes,count,revenue\n"` when `header=true`, keeping empty exports schema-valid.
   - `array<dict<string string>>`: uses `columns=` when given, else the first dict's keys in insertion order (empty array with no `columns=` emits `""`). Missing keys write `""`.
   - `array<array<string>>`: writes each row verbatim (no automatic header).
   - `generator<...>` (on `csv.write` — both infallible `generator<T>` and fallible `generator<T | E>`): pulls rows one by one into a buffered temporary file beside `path`, fsyncs, and atomically renames over `path` (refusing symlinks, matching `Path.write_text`). If the generator yields an error mid-stream, `csv.write` closes and deletes the temporary file and returns that error, so the target file is never truncated or half-written.
3. **Minimal RFC 4180 quoting and cell formatting.**
   - A cell is wrapped in `"` only if it contains `delimiter`, `"`, `\n`, or `\r`; internal `"` doubles to `""`.
   - Line ending is `\n` (matching Go `encoding/csv`, Rust `csv`, and avoiding Python's `newline=""` trap).
   - Cell types format to their round-tripping text: numbers, `bool` (`"true"`/`"false"`), `Date`, `Instant`, `Duration`, `rational`, refined ints, literal unions, and `T?` (`none` -> `""`).
   - **Secrets:** a record containing a `secret<T>` field is a **compile-time error** on both `csv.to_text` and `csv.write` (matching `to_json`; verified in `probes/probe_secret_write_fail.dewy`).
   - Nested containers (`array`, `dict`, nested record) inside a record cell are a compile-time error: CSV cells are flat values.

- **Recommendation:** accept Q2 as specified.
- **Unblocks:** report exports, TSV generation, filtered CSV pipelines, and safe O(1)-memory streaming transforms.
- **Reversible:** yes (additive library surface; optional `line_ending="\r\n"` can be added later without breaking callers).

---

## Q3 (c). Module location and names

Place the module at `lib/csv.dewy` (`import csv`), with:

| Concept | Name | Cold read (`r50`/`r51`/`r52`) | Alternative kept as runner-up |
|---|---|---|---|
| Module | `import csv` | Standard across Python/Go/Rust; matches `import argparse` | Prelude (`from_csv`, `to_csv`, `csv_rows`) |
| Typed eager read | `csv.read<T>(source)` | 3/3 eager `array<T>` (conf 3, 5, 4 on `Path`; 3, 4, 4 on `string`) | `csv.parse<T>(text)` (text-only: 4, 5, 5) |
| Header-keyed dicts | `csv.dicts(source)` | 3/3 eager `array<dict>` (conf 2, 3, 3) | `csv.dict_rows(source)` (conf 2, 4, 3) |
| Raw rows | `csv.rows(source)` | 3/3 eager `array<array<string>>` (conf 2, 4, 3) | — |
| Typed stream | `csv.stream<T>(source)` | 3/3 lazy `generator<T>` (conf 3, 4, 3) | `csv.iter<T>(source)` (conf 3, 4, 4) |
| Dict stream | `csv.stream_dicts(source)` | 3/3 lazy `generator<dict>` (conf 3, 4, 4) | — |
| Raw row stream | `csv.stream_rows(source)` | 3/3 lazy `generator<array<string>>` (conf 3, 4, 4) | — |
| Render to string | `csv.to_text(rows)` | **3/3 (conf 4, 5, 5)** — top score, zero ambiguity | `csv.format(rows)` (conf 3, 5, 4; one reader flagged format-string ambiguity) |
| Write to file | `csv.write(path rows)` | **3/3 (conf 4, 5, 5)** — top score, zero ambiguity | — |
| Error type | `csv.CsvError` | **3/3 (conf 5, 5, 4)** | — |
| Error fields | `message`, `line`, `column`, `column_name` | `column_name`: **3/3 (conf 4, 5, 4)**; `column`: 3/3 (3, 4, 3) | — (`header` and `field` failed cold read) |
| Delimiter option | `delimiter=","` | **3/3 (conf 4, 5, 5)** | `separator=","` (3/3, conf 4, 4, 4; matches D48) |
| Header toggle | `header=true` | **3/3** on read (3, 5, 3) and write (4, 5, 4) | `has_header=` (read only; awkward on write) |
| Column list | `columns=[]` | **3/3** on write (4, 5, 3), dict select (3/3), and headerless `header=false columns=[...]` (**4, 5, 5**) | — (`header=[...]`, `names=`, `field_names=` all had skip-vs-data ambiguity) |

- **What a Python user finds first:** `import csv` -> `csv.dicts(p"data.csv") or_throw` (for `DictReader`), `csv.rows(p"data.csv") or_throw` (for `reader`), `csv.read<Row>(p"data.csv") or_throw` (typed Dewy upgrade), `delimiter="\t"`, and `csv.write(p"out.csv" rows) or_throw`.
- **Legacy cleanup:** hide Sloppy's `csv_rows`, `from_csv`, `to_csv` from Dewy's prelude in `compiler/surface_names.dewy` with a one-line hint pointing to `import csv`, and delete the outdated `"csv"` entry in `compiler/module_paths.dewy:171`.
- **Recommendation:** accept `import csv` and the names in the table above.
- **Reversible:** yes before release.

---

## Cold-read results (`r50`, `r51`, `r52`)

Three fresh readers per round, candidates shuffled differently per reader, names only, no context beyond Dewy's basic types (`Path`, `string`, `array`, `dict`, `generator`, keyword args). Full briefs and raw responses are in `coldread/r50/`, `r51/`, `r52/`.

### Round `r50` — Core function names (18 candidates)

| Candidate | Read meaning correctly | Read input `x` as | Confidence (a, b, c) | Decision |
|---|---|---|---|---|
| `csv.to_text(sales)` | **3/3** CSV `string` | n/a | **4, 5, 5** | **Keep** (winner for string output) |
| `csv.write(p"out.csv" sales)` | **3/3** write CSV file | n/a | **4, 5, 5** | **Keep** (winner for file output) |
| `csv.parse<Sale>(x)` | **3/3** eager `array<Sale>` | 3/3 text | 4, 5, 5 | Runner-up (text-only expectation) |
| `csv.read<Sale>(x)` | **3/3** eager `array<Sale>` | 3/3 Path | **3, 5, 4** | **Keep** (natural for Path + overloaded for text; verified in `r52`) |
| `to_csv(sales)` | 3/3 CSV `string` | n/a | 4, 5, 4 | Runner-up (prelude option) |
| `from_csv<Sale>(x)` | 3/3 eager `array<Sale>` | 2 text, 1 either | 4, 4, 3 | Runner-up (prelude option) |
| `csv.stream_dicts(x)` | **3/3** lazy `generator<dict>` | 2 Path, 1 either | **3, 4, 4** | **Keep** |
| `csv.stream_rows(x)` | **3/3** lazy `generator<array<string>>` | 2 Path, 1 either | **3, 4, 4** | **Keep** |
| `csv.stream<Sale>(x)` | **3/3** lazy `generator<Sale>` | 3/3 Path | **3, 4, 3** | **Keep** |
| `csv.iter<Sale>(x)` | 3/3 lazy `generator<Sale>` | 3/3 either | 3, 4, 4 | Runner-up |
| `csv.format(sales)` | 3/3 CSV `string` | n/a | 3, 5, 4 | Dropped (weaker than `to_text`; flagged in `r51`) |
| `csv.encode(sales)` | 3/3 CSV `string` | n/a | 4, 5, 3 | Dropped (weaker than `to_text`) |
| `csv.rows(x)` | **3/3** eager `array<array<string>>` | 3/3 either | **2, 4, 3** | **Keep** |
| `csv.dicts(x)` | **3/3** eager `array<dict>` | 3/3 either | **2, 3, 3** | **Keep** |
| `csv.dict_rows(x)` | 3/3 eager `array<dict>` | 2 either, 1 text | 2, 4, 3 | Runner-up (longer than `dicts`) |
| `csv.records<Sale>(x)` | 3/3 eager `array<Sale>` | 3/3 either | 2, 4, 3 | Dropped (weaker than `read`) |
| `csv.each<Sale>(x)` | 3/3 lazy `generator<Sale>` | 3/3 either | 2, 3, 3 | Dropped (lowest confidence) |
| `csv.write(sales)` | **2/3** (1 read stdout!) | n/a | **2, 2, 2** | **Dropped (failed)** |

*(Note: reader `a` assigned confidence 2 to every `either` item because `x` wasn't typed as `Path` or `string`, while getting every return shape 100% right.)*

### Round `r51` — Keyword options & error fields (14 candidates)

| Candidate | Read correctly | Notes / traps caught | Confidence (a, b, c) | Decision |
|---|---|---|---|---|
| `csv.CsvError` | **3/3** | Clear error type | **5, 5, 4** | **Keep** |
| `delimiter="\t"` | **3/3** | Crisp field delimiter | **4, 5, 5** | **Keep** |
| `separator="\t"` | 3/3 | Two readers noted possible record-vs-field ambiguity | 4, 4, 4 | Runner-up (D48 consistency) |
| `CsvError.column_name` | **3/3** | Clear header name of bad column | **4, 5, 4** | **Keep** |
| `CsvError.column` | **3/3** | Clear 1-based position alongside `column_name` | **3, 4, 3** | **Keep** |
| `CsvError.field` | **0/3 clean** | Ambiguous: cell value vs field name vs index | 3, 3, 2 | **Dropped (failed)** |
| `CsvError.header` | **0/3 clean** | Ambiguous: whole header row vs flag vs cell | 2, 2, 2 | **Dropped (failed)** |
| `format(sales header=false)` | **3/3** | Omit header row on write | **4, 5, 4** | **Keep** (`header=`) |
| `read<Sale>(x header=false)` | **3/3** | Input has no header row | **3, 5, 3** | **Keep** (`header=`) |
| `read<Sale>(x has_header=false)` | 3/3 | Clear on read, unusable on write | 3, 5, 4 | Dropped (won't pair with write) |
| `read<Sale>(x headers=false)` | 3/3 | Two readers flagged plural name with boolean | 3, 4, 2 | **Dropped (failed)** |
| `format(dicts columns=[...])` | **3/3** | Select & order output columns | **4, 5, 3** | **Keep** |
| `dicts(x columns=[...])` | **3/3 as select!** | All 3 read as selecting columns from headered file (NOT headerless!) | 3, 3, 3 | **Keep for column selection** |
| `dicts(x headers=[...])` | 3/3 keys, **0/3** clear on line 1 | All 3 flagged skip-vs-data ambiguity on line 1 | 3, 4, 3 | **Dropped (replaced in `r52`)** |

### Round `r52` — Headerless `csv.dicts` & `csv.read` with `text` vs `Path` (8 candidates)

| Candidate | Read line-1 / input unambiguously? | Confidence (a, b, c) | Decision |
|---|---|---|---|
| `csv.dicts(p"data.csv" header=false columns=["name" "price"])` | **3/3 unambiguous: line 1 is data, `columns` supplies keys** (zero ambiguity for b, c) | **4, 5, 5** | **Keep (clear winner)** |
| `csv.to_text(dicts header=false columns=["name" "price"])` | **3/3** write given columns in order, no header line | **3, 5, 4** | **Keep** |
| `csv.read<Sale>(p"sales.csv")` | **3/3** reads file at Path into `Sale` | **3, 5, 4** | **Keep** |
| `csv.read<Sale>(text)` | **3/3** parses in-memory CSV string into `Sale` | **3, 4, 4** | **Keep** |
| `csv.dicts(p"data.csv" header=["name" "price"])` | Ambiguous skip-vs-data (a, b, c) | 2, 4, 3 | Dropped |
| `csv.dicts(p"data.csv" field_names=["name" "price"])` | Ambiguous skip-vs-data (a, b, c) | 3, 3, 3 | Dropped |
| `csv.dicts(p"data.csv" names=["name" "price"])` | Ambiguous / vague (a, b, c) | 3, 3, 2 | Dropped |
| `csv.dicts(p"data.csv" default_headers=["name" "price"])` | Unclear how header presence is detected (a, b, c) | 2, 3, 2 | Dropped |

---

## Dogfood (12 runnable programs)

All 12 programs live in `~/dev/tmp/aoc/csv/dogfood/` and were compiled and executed with `./tools/dewy` (zero warnings, zero `$runtime_checks`) against the working pure-Dewy prototype `~/dev/tmp/aoc/csv/proto/csv.dewy`, plus two `secret<T>` safety probes (`probes/probe_secret_csv.dewy` and `probes/probe_secret_write_fail.dewy`).

### Iteration notes (fixing anything below 5)

- **Program 07 (`07_bad_data_report.dewy`):** initial `match` hit an extra `Canceled` arm today (fixed language-wide by D44 Q1; meanwhile `if r is? csv.CsvError` or `e:exception` works cleanly). Verifying per-row skip-and-log in `csv.stream<Sale>` raised Complete and Safe-by-default to 5.
- **Program 09 (`09_headerless_file.dewy`):** originally used `csv.dicts(raw header=["label" "x" "y"])`; `r52` showed `header=false columns=["label" "x" "y"]` eliminates the skip-vs-data ambiguity (confidence 4/5/5 vs 2/4/3). Updated and re-verified -> Obvious raised from 4 to 5.
- **Program 12 (`12_stream_transform.dewy`):** originally drained the filtered generator manually into an array before calling `csv.write`; adding a generic `write = <T>(path:Path rows:generator<T> ...)` overload that unwraps fallible generators via `or_throw` cut the pipeline to two lines -> Concise raised from 4 to 5.

### Grading table (Dewy vs. Python `csv`, Go `encoding/csv`, Rust `csv` crate, TypeScript, Swift)

Grades are **O / D / C / S / F** (1–5: **O**bvious, **D**iscoverable, **C**oncise, **S**afe by default, **F**eature-complete).

| # | Program (executed in `./tools/dewy`) | Dewy (O/D/C/S/F) | Python `csv` | Go `encoding/csv` | Rust `csv`+`serde` | TypeScript (`csv-parse`) | Swift (`TabularData`) |
|---|---|---|---|---|---|---|---|
| 01 | `01_csv_to_json.dewy` — CSV to pretty JSON (2 lines vs 54 before) | **5 / 5 / 5 / 5 / 5** | 5/5/5/3/5 (`DictReader` loses dup headers, ragged->`None`) | 4/4/2/4/4 (manual map) | 4/4/3/5/5 | 4/4/4/4/5 | 3/3/3/4/3 |
| 02 | `02_column_sums.dewy` — Typed `Sale` (`Date`, refined `Qty`, `float64?`) sum by region | **5 / 5 / 5 / 5 / 5** | 5/5/4/3/4 (manual `int`/`float`/empty checks) | 4/4/2/4/3 (manual `strconv`) | 4/4/4/5/5 (derive+custom validator) | 4/4/3/3/4 (untyped strings unless zod) | 3/3/4/4/4 (no refinements) |
| 03 | `03_filter_rows.dewy` — Literal union `Status` + exact `rational` money -> `csv.write` | **5 / 5 / 5 / 5 / 5** | 5/5/4/3/4 (`Decimal` by hand, `newline=""` trap) | 4/4/2/4/3 | 4/4/4/5/5 | 4/4/3/3/3 | 3/3/3/4/3 |
| 04 | `04_join_two_csvs.dewy` — Inner join `orders` & `customers` into typed report | **5 / 5 / 5 / 5 / 5** | 5/5/4/3/5 | 4/4/2/4/4 | 4/4/4/5/5 | 4/4/4/3/5 | 4/3/4/4/4 |
| 05 | `05_tsv_export.dewy` — BOM + `;` European CSV -> TSV round-trip (`delimiter="\t"`) | **5 / 5 / 5 / 5 / 5** | 4/5/4/3/5 (`utf-8-sig` required manually!) | 3/3/3/4/4 (`r.Comma = ';'`, no BOM strip) | 4/4/4/4/5 (no auto BOM strip) | 4/4/4/4/5 (`bom: true` opt-in) | 3/3/3/4/4 |
| 06 | `06_stream_large_log.dewy` — Stream `LogRow` (`Instant`), early `break`, auto-close | **5 / 5 / 5 / 5 / 5** | 5/5/5/4/5 (`with open`) | 4/4/3/4/5 (`defer f.Close()`) | 4/4/4/5/5 | 3/4/3/4/5 (async iterator boilerplate) | 2/2/2/3/3 (eager DataFrame) |
| 07 | `07_bad_data_report.dewy` — Report `line`/`column`/`column_name` + skip-and-log stream | **5 / 5 / 5 / 5 / 5** | 4/4/3/3/3 (manual line/col tracking on `ValueError`) | 4/4/3/4/4 (`ParseError` for syntax only) | 4/4/4/5/5 (`e.position()`) | 3/3/3/4/4 | 3/3/3/4/3 |
| 08 | `08_write_report.dewy` — Quoting commas/quotes/newlines + empty-table header + atomic write | **5 / 5 / 5 / 5 / 5** | 4/5/4/3/5 (`newline=""`, non-atomic) | 4/4/3/4/4 (manual `[]string`, non-atomic) | 4/4/4/5/5 (non-atomic) | 4/4/4/4/5 | 3/3/3/4/4 |
| 09 | `09_headerless_file.dewy` — Headerless read 3 ways (`rows`, `read header=false`, `dicts header=false columns=`) | **5 / 5 / 5 / 5 / 5** | 5/5/5/4/5 (`fieldnames=`) | 4/4/3/4/4 | 4/4/4/5/5 (`has_headers(false)`) | 4/4/4/4/5 | 3/3/3/4/4 |
| 10 | `10_multiline_rfc4180.dewy` — BOM, CRLF, multiline quotes, blank lines, strict error suite | **5 / 5 / 5 / 5 / 5** | 4/5/4/2/4 (silently eats unclosed/bare quotes!) | 4/4/3/5/5 | 4/4/4/5/5 | 4/4/4/4/5 | 3/3/3/4/3 |
| 11 | `11_dict_filter_reorder.dewy` — Dynamic schema, computed column, `columns=` output | **5 / 5 / 5 / 5 / 5** | 5/5/4/3/5 (`DictWriter` needs `writeheader()`) | 3/3/2/4/4 | 3/3/3/5/4 | 4/4/4/4/5 | 2/2/2/3/3 |
| 12 | `12_stream_transform.dewy` — Stream filter -> `csv.write(dst gen)` atomic pipeline | **5 / 5 / 5 / 5 / 5** | 5/5/4/3/5 (non-atomic on mid-stream error) | 4/4/2/4/5 | 4/4/4/4/5 (non-atomic on error) | 3/3/3/4/5 (`pipeline` streams) | 2/2/2/3/3 |

**Dewy total: 300 / 300 (all 12 programs 5/5/5/5/5 after iterating `07`, `09`, `12`).**
Dewy matches Python's conciseness on dynamic dict scripts (2 lines for CSV-to-JSON), matches Rust's `csv`+`serde` static typing with zero derive boilerplate (plus refined types, `Date`, `rational`, and `secret<T>` compile-time write protection), and beats Python, Go, and Rust on safe defaults (automatic BOM handling, strict quoting, duplicate-header & ragged-row rejection, no `newline=""` trap, and atomic file writes even for streamed pipelines).

---

## Implementation plan (sized for one round)

Everything fits in one self-contained round: a pure-Dewy library module, ~40 lines of tiny compiler/runtime hooks, tests, and a `LANGUAGE.md` section.

1. **New library module: `lib/csv.dewy`** (~450 lines, trap-free, zero `$runtime_checks`, verified by `~/dev/tmp/aoc/csv/proto/csv.dewy`):
   - `CsvError:type = type of error & [message:string line:int64 column:int64 column_name:string = ""]`
   - Strict RFC 4180 byte scanner (BOM strip, `\r\n`/`\n`, blank-line skip, unclosed/bare/trailing quote errors, 64 KiB chunked reader for streaming with multi-byte UTF-8 boundary carry-over).
   - Eager readers (`read<T>`, `dicts`, `rows`) and streaming readers (`stream<T>`, `stream_dicts`, `stream_rows`), each overloaded on `string` and `Path` (with `$warn_if path isnt? SafePath`).
   - Record reflection via `fields(T)`, `$field(f.name)`, `T.__has_name`, `f.__has_default`/`f.__default`, and D11 `T(text)` (with overloads for `string`, `Date`, `Instant`, `rational`, `T?`, `secret<T>`).
   - Writers (`to_text` and atomic `write`) overloaded for `array<T>`, `array<dict<string string>>`, `array<array<string>>`, and (on `write`) `generator<...>`, rejecting `secret<T>` and nested container fields at compile time.
2. **Small compiler & runtime hooks (~40 lines total):**
   - `compiler/reflect_ops.dewy` (~20 lines in `reflect_member`): expose library-only `f.__has_default` (`bool` literal from `f.defval not=? 0`) and `f.__default` (cloning/checking `f.defval`), guarded by `pos_in_lib(pos)` like `T.__has_name`, so omitted CSV columns keep non-optional declared record defaults (matching `from_json`).
   - `compiler/facts_text.dewy` (~3 lines in `fact_csv_rows_call`): recognize `lib/csv.dewy`'s `rows` so every returned row retains the proven `row.length >=? 1` fact.
   - `compiler/surface_names.dewy` & `compiler/module_paths.dewy` (~10 lines): hide legacy Sloppy `csv_rows`/`from_csv`/`to_csv` from Dewy's prelude with a helpful diagnostic pointing to `import csv`, and remove the obsolete `"csv"` entry from `missing_module_hint` (now that `import csv` resolves `lib/csv.dewy`).
   - `lib/std/files.jo` (~40 lines): expose internal streaming helpers `__fsys_open_read(path)` (returning `File | __FileFailure` with full errno classification rather than `File?`) and `__fsys_temp_writer(path)` (write chunks, fsync + atomic rename, or close + unlink on error) for `csv.stream*` and streaming `csv.write`.
3. **Tests:**
   - Add `tests/cases/csv/` covering all 12 dogfood scenarios, RFC 4180 edge cases, chunk-boundary multiline quotes and split UTF-8 characters, record defaults, `secret<T>` compile-time write rejection, and atomic failure cleanup on streaming `csv.write`.
   - Update the 3 internal tests that used the old undocumented Sloppy `csv_rows`/`to_csv` (`tests/ladder/02_csv_sales/core.dewy`, `tests/cases/dogfood/02_csvreport.dewy`, `tests/cases/numsweep2_csv_rows/`) to `import csv`.
4. **Documentation (`docs/LANGUAGE.md`):**
   - Add a `### CSV` subsection directly under `## Settings and JSON` (~60 lines: `import csv`, `csv.read<T>`, `csv.dicts`, `csv.rows`, `csv.stream*`, `csv.to_text`, `csv.write`, `csv.CsvError`, `delimiter=`, `header=`, `columns=`).
5. **Compile-speed impact:**
   - Zero cost on any program that does not `import csv` (the module is not in the prelude and adds no new compiler passes; `reflect_member` only runs inside `fields(T)`).

### Out-of-scope discoveries (reported, not acted on)

1. Inside a `lazy` body, calling `path.name` invalidated the `length=1` refinement of an unrelated immutable `separator:char` parameter (`probes/test_proto.dewy`). Moving `_validate_delim(delimiter)` before `path.name` avoids it in `lib/csv.dewy`, and the underlying prover invalidation is worth a separate fix.
2. Inside a generic `<T>`, calling `T(raw)` when `T = rational` resolves to the struct constructor `rational(int)` instead of the `rational(string)` overload (and `rational(string)` returns `rational?` rather than `rational | ValidationError`, unlike D11's `T(text)` contract). Handled via a 4-line `_Cell<rational>` overload in `lib/csv.dewy`.
