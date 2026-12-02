# Cold read 2: Advent of Code day 1 names

After your D57 answers (2026-12-02). Three readers with no context, the same
method as [day01-cold-read.md](day01-cold-read.md).

| Candidate | Read correctly | Confidence | Notes |
|---|---|---|---|
| `$no_discarded_errors` | 3/3 | 3, 4, 5 | one reader: unsure whether "discarded" covers only an explicit discard or also a forgotten one |
| `$no_ignored_errors` | 3/3 | 3, 3, 5 | two readers: hard to tell apart from `$no_discarded_errors` |
| `return error & [message='not enough numbers' found=n]` | 3/3 | 4, 4, 4 | an error carrying both fields; one reader was surprised that `&`, a type operator, combines `error` with a record value |
| `return error'not enough numbers'` | 3/3 | 3, 3, 5 | an error carrying the message; it can't carry extra fields |
