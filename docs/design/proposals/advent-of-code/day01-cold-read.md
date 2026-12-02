# Cold read: Advent of Code day 1 names

Three readers with no context got 16 lines, shuffled, names only, and guessed
the meaning, the risks, whether a setting is safer or less safe, and their
confidence (1–5).

| Candidate | Read correctly | Confidence | Notes | Verdict |
|---|---|---|---|---|
| `$no_discarded_failures` (widened: a bare call that may fail is an error) | 3/3 | 4, 4, 5 | one reader: "discarded" may sound narrower than "ignored" | keep |
| `$no_ignored_failures` | 3/3 | 4, 4, 5 | | keep (alternative) |
| `$explicit_failures` | 0/3 | 3, 3, 3 | read as "failure types must be written in signatures" | drop |
| `$handle_all_failures` | 1/3 | 2, 4, 4 | read as "must recover locally, can't propagate" | drop |
| `MessageError['…']` | 3/3 | 3, 4, 5 | one reader: could mean an error about messaging | keep (preferred) |
| `Failure['…']` | 3/3 | 4, 4, 5 | two of three: sounds like the umbrella of all failures, so `is? Failure` would seem to match any failure | keep, with that risk |
| `GeneralError['…']` | 3/3 | 4, 4, 5 | read as a catch-all supertype | drop |
| `AdHocError['…']` | 3/3 | 3, 3, 5 | "jargon", "reads as sloppy" | drop |
| `Problem['…']` | 3/3 | 3, 4, 4 | vague; sounds milder than an error | drop |
| `error"…"` | 3/3 | 3, 4, 4 | builds a value; some would expect it to throw | keep |
| `fail"…"` | 3/3 | 3, 4, 4 | same | keep (alternative) |
| `product(xs)` | 3/3 | 4, 4, 4 | empty gives 1 | keep (preferred) |
| `prod(xs)` | 3/3 | 3, 3, 4 | all three: could read as "production" | keep |
| `int(text)` | 3/3 | 4, 4, 4 | | keep |
| `int(text base=16)` | 3/3 | 5, 4, 5 | | keep (preferred) |
| `int(text radix=16)` | 3/3 | 4, 4, 5 | "radix" less familiar | keep |
