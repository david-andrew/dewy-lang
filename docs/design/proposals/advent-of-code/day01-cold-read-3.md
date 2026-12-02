# Cold read 3: the D57 Q4 tag

After your 2026-12-02 suggestions. Three readers with no context. Each was
given `save(path)`, which returns `void | FileError`, and asked whether the tag
accepts four statements: (A) `save(path)`, (B) `save(path) or_throw`,
(C) `save(path);` and (D) `let r = save(path)` with a later `if r is? FileError`.
Intended: A rejected; B, C and D accepted.

| Tag | A | B | C (explicit `;`) | D | Confidence | Verdict |
|---|---|---|---|---|---|---|
| `$no_implicitly_ignored_errors` | 3/3 | 3/3 | 3/3 accept | 3/3 | 4, 4, 5 | reads exactly as intended |
| `$no_silently_ignored_errors` | 3/3 | 3/3 | 3/3 accept | 3/3 | 4, 3, 4 | reads as intended |
| `$no_unacknowledged_errors` | 3/3 | 3/3 | 3/3 accept | 3/3 | 3, 3, 3 | reads as intended, low confidence |
| `$no_ignored_errors` (two rounds) | 6/6 | 6/6 | **6/6 reject** | 6/6 | 2–4 | readers expect `;` to be banned too |
| `$no_discarded_errors` | 3/3 | 3/3 | **3/3 reject** | 3/3 | 3, 3, 5 | same |
| `$no_unhandled_errors` | 3/3 | 3/3 | **3/3 reject** | 3/3 | 3, 4, 3 | same |
| `$no_unhandled_exceptions` | 3/3 | 3/3 | **3/3 reject** | 3/3 | 2, 2, 2 | Dewy has no exceptions; readers unsure what it covers |
