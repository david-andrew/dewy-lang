# Text units: graphemes, code points, bytes, terminal columns (round 1)

Design round following the 10-program text sweep (`the text sweep report`) and D67 Q2 (`docs/design/open_decisions.md`). Checked prior art and established rules in `docs/LANGUAGE.md`, `docs/design/decisions.md`, `docs/design/open_decisions.md` (D38, D49, D55, D66, D67, D72), `resources/discussion_points.md`, `archive/master-pre-restart:site/reference/src/strings.md`, `lib/std/regex.jo`, `lib/std/graphemes.jo`, `lib/std/line_editor.dewy`, `lib/core/str.jo`, and `lib/core/fmt.jo`.

---

## Q1 (a). Regex offsets use graphemes, with `byte_start`/`byte_end` and grapheme-boundary matching

```dewy
let s = "café 123 🎉"
let m = s.find(regex(r"\d+")) or_throw
let before = s[..m.start)                 # "café " (grapheme index 5; proven in bounds)
let after  = s[m.end..]                   # " 🎉"   (grapheme index 8; proven in bounds)
let fast   = s.byte_slice(0 m.byte_start) # "café " (UTF-8 byte offset 6; O(1), proven)
let next   = s.find(regex(r"\w+") m.end)  # start is a grapheme index, like s.find("x" start)

"e\u0301".find(regex(r"e"))               # Missing: "e" is inside cluster "e\u0301"
"cafe\u0301".find(regex(r"\w+"))          # Match "cafe\u0301" (whole word, accent included)
"👨‍👩‍👧‍👦".matches(regex(r"."))                 # true: "." matches one grapheme cluster
"a\r\nb".find(regex(r"\n"))               # Missing: "\n" is inside cluster "\r\n"
"a\r\nb".find(regex(r"\r?\n"))            # Match "\r\n" (start=1, end=2)
```

Turn this on, and `Match.start`, `Match.end`, and `s.find(re start)` use extended grapheme cluster indices—the same coordinate system as `s.length`, slicing, and `s.find(substr)`—so `s[m.start..m.end)` always proves in bounds and equals `m.text`, never silently slicing the wrong characters on non-ASCII text. `Match.byte_start` and `Match.byte_end` expose the UTF-8 byte offsets (proven in bounds and on char boundaries) for O(1) `s.byte_slice(...)` when scanning large buffers. Matches start and end on grapheme cluster boundaries (matching D67 Q2): `.`, `\w`, `\d`, and `\s` match whole grapheme clusters (matching `is_alnum`/`is_digit`/`is_space`), `^` and `$` recognize `\r\n` as a line break, multi-scalar patterns such as `\r?\n` and `e\u0301` still match when both endpoints fall on grapheme boundaries, and empty matches in `find_all` advance by one grapheme cluster.

Performance stays linear and demand-driven:
- `contains`, `matches`, `split`, and string-template `replace` never compute grapheme offsets.
- `find` and `find_all` skip grapheme offset counting when `.start`/`.end` are unread (the common `m.text`/`m.groups` path pays zero scan cost).
- When `.start`/`.end` are read on `find_all`, a single running `(byte, grapheme)` cursor computes every match's offsets in one O(N) pass, never O(N²).
- On ASCII text without `\r`, every byte is already a grapheme boundary, so the lazy DFA and Pike VM fast paths are unchanged.
- `Match` remains a plain value struct without holding a reference to the haystack string, avoiding hidden retention of large buffers (unlike `m.before`/`m.after` properties backed by the haystack).

Should regex `Match.start`/`Match.end` and `s.find(re start)` use grapheme indices, with `m.byte_start`/`m.byte_end` for O(1) `byte_slice`, and grapheme-boundary matching aligned with D67 Q2?

- **Rec:** yes. Every mainstream language aligns regex offsets with string slicing (Python code points, Go/Rust UTF-8 bytes, TypeScript UTF-16 units, Swift grapheme `String.Index`); keeping byte offsets in `m.start`/`m.end` while `s[a..b)` uses graphemes is a silent data-corruption hazard on non-ASCII text. Requiring grapheme boundaries is also mathematically required for `m.start`/`m.end` to be exact grapheme indices and prevents `replace`/`split` from orphaning combining marks or tearing emoji apart. Anyone who needs scalar-level filtering (e.g., stripping combining marks) uses Q2's `s.code_points`.
- **Reversible:** yes before release (the byte-offset rule lives only in `docs/LANGUAGE.md` and was never formally decided; `byte_start`/`byte_end` names are freely changeable after cold read).
- **Unblocks:** safe regex slicing (`s[..m.start)`, `s[m.end..]`), consistent `s.find(pattern start)` across plain strings and regexes, O(1) proven `s.byte_slice(prev m.byte_start)` in template/scanner loops, and Unicode-correct `\w+`/`.` on decomposed text and emoji.

---

## Q2 (b). Unicode scalar values via `s.code_points` (and `s as array<uint32>`)

```dewy
# LSP UTF-16 column length (streams without allocating when looped directly)
let utf16_cols:int64 = 0
loop cp in line.code_points {
    utf16_cols += if cp >=? 0x10000 { 2 } else { 1 }
}

# Leading scalar of a `char` (proven non-empty: no guard, replaces `ord`)
let c:char = "日"
let cp = c.code_points[0]                        # 0x65E5 (uint32)

# Filter scalars and rebuild text (every element from code_points proves valid for char(cp))
let plain = [loop cp in "e\u0301clair".code_points if not is_combining(cp) char(cp)].join

# Explicit representation view alongside `as array<char>` and `as array<uint8>`
let raw:array<uint32> = "café" as array<uint32>  # [99 97 102 233]
```

Turn this on, and `s.code_points` (and `s as array<uint32>`) exposes a string's Unicode scalar values as `array<uint32>`, sitting cleanly between grapheme clusters (`s.chars` / `s.graphemes` / `s as array<char>`) and UTF-8 bytes (`s as array<uint8>` / `s as array<uint8>`). Direct iteration (`loop cp in s.code_points`) fuses into a zero-allocation UTF-8 scalar cursor, while indexing (`c.code_points[0]`), `.length`, slicing, `.any`, and equality work like any `array`. Because `char` is already Dewy's prelude alias for `string<length=1>` (a grapheme cluster), scalar values use plain `uint32`—so range checks (`cp >=? 0x4E00 and cp <=? 0x9FFF`) and arithmetic (`cp - 0x61`) need no `.value` unwrapping, matching `s as array<uint8>` and the archived `strings.md` representation views. Rebuilding text uses D72 Q6's `char(cp)` (`char | OutOfRange` for arbitrary integers; plain `char` when proven a valid scalar, such as elements of `s.code_points`), avoiding a conflict with `array<uint32> as string` (which already formats as `"[65 66]"`).

Should `s.code_points` (and `s as array<uint32>`) return `array<uint32>` for a text's Unicode scalar values, with `loop cp in s.code_points` fused to zero-allocation streaming?

- **Rec:** yes, named `code_points` (pending cold read of `code_points`, `scalars`, `codepoints`, `unicode_scalars`, `runes`, `utf32` in [coldread-r58.md](coldread-r58.md)). `code_points` matches Dewy's snake_case style (D38 Q1), uses the universally familiar term (D38 Q2), and avoids collision with mathematical "scalar" (0-D value) in Dewy's tensor model; `scalars` is shorter and matches `resources/discussion_points.md`, so the cold read should settle between them. Returning `array<uint32>` with loop fusion beats a `generator<uint32>` (which lacks `.length`, `[0]`, slicing, and equality, and disagrees with `s.chars`, `s.lines`, and `s as array<uint8>`) and beats an opaque scalar struct (which forces `.value` on every range test).
- **Reversible:** yes, an additive library member and cast.
- **Unblocks:** Unicode script/range classification, diacritic stripping, LSP UTF-16 column math, custom text codecs, and a safe `ord` replacement (`c.code_points[0]`) without hand-decoding UTF-8 bytes.

---

## Q3 (b). Terminal column width via `s.display_width`

```dewy
"café".display_width          # 4  (narrow Latin)
"e\u0301".display_width       # 1  (base 1 + combining mark 0)
"日本語".display_width         # 6  (East Asian Wide: 2 each)
"🎉🚀".display_width          # 4  (emoji presentation: 2 each)
"👨‍👩‍👧‍👦".display_width            # 2  (ZWJ emoji sequence: one 2-col cluster)
"🇺🇸".display_width            # 2  (regional indicator flag pair: one 2-col cluster)
"❤\u{FE0F}".display_width     # 2  (VS16 forces emoji presentation)
```

Turn this on, and `s.display_width` returns the `int64` (`>=? 0`) number of monospace terminal columns a string occupies, computed per extended grapheme cluster from Unicode 16 tables (East Asian Width `W`/`F` and emoji clusters count 2; C0/C1 controls, combining marks, joiners, and variation selectors count 0; East Asian Ambiguous `A`—such as `θ` and box-drawing `─│`—and all other characters count 1). It is a pure Unicode measure (no ANSI escape parsing, so `s.display_width` stays protocol-independent; `lib/std/line_editor.dewy` still skips CSI sequences around colored prompts while sharing the same Unicode width table). Printable ASCII uses a SWAR 8-byte fast path.

Should `string` have a `display_width` member returning its terminal column width?

- **Rec:** yes, named `display_width` (pending cold read of `display_width`, `column_width`, `terminal_width`, `cell_width`, `console_width`, `visual_width` in [coldread-r58.md](coldread-r58.md)). Dewy's own `lib/std/line_editor.dewy` already implements this privately, and every table, word-wrapper, diff viewer, and caret diagnostic needs it. Never returns `-1` on control characters (avoiding C/Python `wcwidth`'s negative-return footgun).
- **Reversible:** yes, an additive library member.
- **Unblocks:** aligned CJK/emoji tables, terminal word-wrapping, column-budget truncation, CLI help and matrix printers, and accurate error-caret placement under non-ASCII source lines.

---

## Q4 (b). Padding and `fmt` stay grapheme-counted by default, with `unit='columns'` on `pad_*`

```dewy
# Default: grapheme count (consistent with .length; preserves rectangular char grids)
let g:array<char length=[lines.length w]> = [loop l in lines l.pad_end(w).chars]
"東京".pad_end(4)                  # "東京  "  (length 4)
fmt'<4'("東京")                    # "東京  "  (length 4; matches pad_end)

# Opt-in: terminal column alignment (for tables, diffs, CLI output)
"東京".pad_end(6 unit='columns')   # "東京  "  (display_width 6, length 4)
"🎉 ok".pad_end(6 unit='columns')  # "🎉 ok "  (display_width 6, length 5)
"東京".pad_center(8 unit='columns')# "  東京  " (display_width 8)
```

Turn this on, and `pad_start`, `pad_end`, `pad_center`, and `fmt` keep counting grapheme clusters by default—matching `s.length`, keeping `pad_*` and `fmt` in agreement, and preserving the prover axiom `s.pad_end(w).length == max(s.length, w)` used to pad ragged lines into rectangular `array<char length=[rows w]>` grids. Adding the optional keyword `unit='chars' | 'columns'` (default `'chars'`) to `pad_start`, `pad_end`, and `pad_center` lets any terminal table or diff viewer align CJK and emoji in one call without writing a custom padding helper. In `'columns'` mode, fill graphemes are appended while `current_width + g.display_width <=? width` (zero-width fill leaves `s` unchanged).

Should `pad_start`/`pad_end`/`pad_center` and `fmt` keep counting graphemes by default, with `unit='columns'` on `pad_start`/`pad_end`/`pad_center` for terminal column alignment?

- **Rec:** yes, keeping graphemes as the default and adding `unit='columns'` (pending cold read of `unit='columns'`, `by='columns'`, `columns=true`, `by_width=true`, `display=true` in [coldread-r58.md](coldread-r58.md)).
  - *Why not columns by default?* Making `pad_end` and `fmt` count terminal columns breaks `s.pad_end(w).length == max(s.length, w)` (breaking existing rectangular char-grid code such as `tests/cases/max_element_bound/kept.dewy`), makes `"東京".pad_end(3)` add zero spaces even though `"東京".length` is 2, has no clean rule for cycling multi-width fill strings (`"x".pad_center(6 "é🙂")`), and ties general-purpose string formatting (including games, GUI apps, and file writers) to terminal-emulator heuristics that vary across Unicode versions and East Asian Ambiguous settings.
  - *Why not `display_width` alone with no padding option?* Every Unicode table and diff viewer would still have to hand-write a 12-line `pad_cell` helper. `unit='columns'` matches D55's `unit=` keyword and makes aligned tables a one-liner.
- **Reversible:** yes, an additive optional keyword argument with default `'chars'`.
- **Unblocks:** one-line CJK/emoji column alignment in tables, diff viewers, and CLI output without breaking grapheme-length proofs or `fmt` consistency.

---

## Q5 (a). CRLF: keep GB3, extend D67 Q2's boundary rule to all string methods

```dewy
"\r\n".length                      # 1  (UAX #29 GB3: CR LF is one grapheme)
"a\r\nb".lines                     # ["a" "b"]  (handles both LF and CRLF)
"a\r\nb".replace("\r\n" "\n")      # "a\nb"     (normalize CRLF -> LF cleanly)

# Consistent with D67 Q2: no grapheme-level method splits inside a cluster
"a\r\nb".find("\n")                # Missing
"a\r\nb".split("\n")               # ["a\r\nb"] (use .lines for LF/CRLF line splitting)
"a\r\n".endswith("\n")             # false
"e\u0301".startswith("e")          # false
"e\u0301".remove_prefix("e")       # "e\u0301"  (never returns an orphaned combining mark "\u0301")

# Char-by-char parsers handle CRLF in one branch with no lookahead:
if c =? "\r\n" or c =? "\n" { ... }
```

Turn this on alongside D67 Q2, and every grapheme-level string search, split, replacement, and affix method (`find`, `rfind`, `contains`, `count`, `split`, `split_once`, `replace`, `startswith`, `endswith`, `remove_prefix`, `remove_suffix`, and regex from Q1) obeys the same grapheme-boundary invariant: none of them ever matches or cuts inside a grapheme cluster. `"\r\n"` stays one grapheme cluster per Unicode UAX #29 GB3. Code that wants line splitting across LF and CRLF uses `s.lines`; code that wants normalized LF uses `s.replace("\r\n" "\n")`; wire-protocol code uses `s.split_once("\r\n\r\n")` or `s as array<uint8>`.

Should `"\r\n"` remain one grapheme (UAX #29 GB3) and all grapheme-level string methods obey D67 Q2's grapheme-boundary rule (rather than special-casing `split("\n")` on CRLF)?

- **Rec:** yes. Special-casing `split("\n")` to split on `"\r\n"` would break `s.split(sep).join(sep) == s` and disagree with `s.find("\n")`; leaving `split`/`startswith`/`endswith`/`remove_prefix`/`remove_suffix` byte-level while `find` is grapheme-boundary-only creates an internal contradiction and lets `remove_prefix("e")` on `"e\u0301"` produce an orphaned combining mark. Once documented prominently (that `"\r\n"` is one grapheme), handling CRLF in char-by-char parsers (`c =? "\r\n" or c =? "\n"`) is actually shorter and safer than lookahead in Python, Go, Rust, or TypeScript.
- **Reversible:** yes before release (paired directly with D67 Q2).
- **Unblocks:** one uniform grapheme-boundary invariant across every `string` method, zero orphaned combining marks from `remove_prefix`/`split`, and full consistency with D67 Q2's evidence paragraph.

---

## Semantics that follow directly (no question needed)

These follow from the decisions above, existing Dewy rules, or bug fixes discovered while inspecting `lib/` and dogfooding:

1. **Regex prover facts:**
   - A successful `m = s.find(re)` establishes `0 <=? m.start <=? m.end <=? s.length` and `0 <=? m.byte_start <=? m.byte_end <=? (s as array<uint8>).length` with both byte offsets proven UTF-8 char boundaries on `s` (for `s.byte_slice`), and every element of `s.find_all(re)` carries the same bounds (monotonically non-overlapping).
   - `s.find(re start)` has the caller obligation `0 <=? start <=? s.length`, identical to `s.find(substr start)`.
   - `s.replace(re (m) => ...)` propagates a literal `Regex`'s known capture group count into `m.groups.length` inside the callback (fixing textsweep finding #6).
2. **`code_points` and `char(cp)` prover facts:**
   - `s.code_points.length >=? s.length` (every grapheme contains at least one scalar), so `c.code_points[0]` proves in bounds on any `c:char` or nonempty string without guards.
   - `loop cp in s.code_points` fuses into a zero-allocation UTF-8 scalar cursor.
   - `char(cp)` (D72 Q6) returns plain `char` when `cp` is proven a valid Unicode scalar (elements of `s.code_points`, valid literals, or a guarded non-surrogate range in `0..=0x10FFFF`), and `char | OutOfRange` otherwise—matching D55's `time.from_posix` rule.
3. **`display_width` prover facts and deduplication:**
   - `0 <=? s.display_width <=? 2 * s.length`; empty strings have width `0`.
   - `lib/std/line_editor.dewy` shares the Unicode 16 width table/helper instead of maintaining a duplicate hardcoded range table.
4. **1-argument `s.byte_slice(start)`:**
   - Overload defaulting `stop` to `(s as array<uint8>).length` (eliminating `let n = (s as array<uint8>).length` at the end of every `find_all` + `byte_slice` loop).
5. **`s.graphemes` return type:**
   - Returns `array<char>`, matching `s.chars` and `s as array<char>` (today `s.graphemes` returns `array<string>`).
6. **`s.lines` bug fix:**
   - Splits on `\r\n` and `\n` only, never stripping a lone trailing `\r` (`"a\rb\r".lines` is `["a\rb\r"]`, fixing `lib/core/str.jo:335` which returned `["a\rb"]`).
7. **`s.split("")` bug fix:**
   - Splits into extended grapheme clusters (`array<char>`), fixing `lib/core/str.jo:197` which currently splits into Unicode scalars (`"e\u0301".split("")` gave `["e" "\u0301"]`).
8. **CRLF documentation and habit warning:**
   - Prominent note in `docs/LANGUAGE.md` under Strings/Graphemes stating that `"\r\n"` is one grapheme (`c =? "\r\n" or c =? "\n"`, `s.lines`, `s.replace("\r\n" "\n")`).
   - Habit warning (under D66) when a program tests `c =? "\r"` together with `next =? "\n"` on `char` values—provably dead code under UAX #29 GB3.
