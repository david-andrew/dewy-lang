# `split_once`: round 1

Splitting a line into exactly two parts at the first separator is the most common parsing step in the Advent of Code dogfood rounds. Without it each program writes `parts = s.split(sep)` and then asserts `parts.length =? 2`.

- **Evidence:** the proof-burden round (programs 06–08, [S2a and D5](../proof-burden/round1.md)) and the third AoC discovery sweep, where it came up in 4 of 15 programs (monkeys, packets, sand, beacons). Probe: [r07_split_once.dewy](r07_split_once.dewy).
- **Shape:** `s.split_once(sep)` gives the text before the first `sep` and the text after it as a returned group, or `Missing` (the prelude's failure for a search that found nothing, as `find` and `index_of` give). Unpacked with the decided group return: `(key value) = line.split_once"=" or_throw`.
- **Precedents:** Rust `split_once` (returns `Option<(&str, &str)>`), Python `str.partition` (three parts, never fails), Go `strings.Cut` (before, after, found).

## Cold read (three readers, names only, shuffled)

The brief ([brief47.md](brief47.md)) asked what each name returns for `"a,b,c"` split on `","`, and what happens when the separator is absent.

| Name | Reads as "before and after the first separator" | Reads as failing when absent | Confidence |
|---|---|---|---|
| `split_once` | 3/3 | 3/3 | 3, 4, 4 |
| `split_at_first` | 3/3 | 3/3 (one hedged) | 3, 3, 3 |
| `split_first` | 3/3 | 1/3 (two expected the whole string and an empty rest) | 3, 3, 3 |
| `split_pair` | 2/3 (one expected it to need exactly one separator) | 3/3 | 3, 2, 3 |
| `split2` | 3/3 | 2/3 | 2, 2, 2 |
| `partition` | 0/3: all read Python's three parts that never fail | 0/3 | 4, 4, 4 |
| `cut` | 0/3: read Go's found flag, or unsure | 0/3 | 4, 2, 3 |

Kept: `split_once`, with `split_at_first` as the alternative. Guesses: [a](guesses47-a.md), [b](guesses47-b.md), [c](guesses47-c.md).
