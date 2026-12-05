# Cold read, text grids round 1

Three fresh readers (three different models), no context beyond `brief.md`; answers in
`guesses-a.md`, `guesses-b.md`, `guesses-c.md`. Snippets in brief order; the key is in
`../notes/key1.tsv`.

## Part 1: what happens when rows differ (A compile error unless proven, B panic, C returned failure)

| # | Snippet | a | b | c | Read as the design means? |
|---|---|---|---|---|---|
| 1 | `try_stack(rows)` | C4 | C4 | C3 | (rejected candidate) reads as fallible |
| 2 | `array<char length=[n n]>(rows)` | C3 | C2 | B3 | 2/3 C, low confidence |
| 3 | `stack(rows) or_throw` | C5 | C5 | C4 | 3/3 C, high: matches H |
| 4 | `stack(rows on_mismatch='error')` | B3 | B3 | C3 | 1/3: the parameter reads as "panic" |
| 5 | `rows as array<char length=[n n]>` | B2 | B3 | A4 | 1/3 A (decided meaning) |
| 6 | `stack(rows)` | C4 | C2 | C3 | 0/3 A: readers expect plain `stack` to be fallible |
| 7 | `let grid:array<…> \| ShapeMismatch = stack(rows)` | C5 | C5 | C4 | 3/3 C, high |
| 8 | `array<char length=[n n]>(rows) or_throw` | C5 | C5 | C4 | 3/3 C, high |
| 9 | `let grid:array<char length=[n n]> = rows` | A4 | A4 | A4 | 3/3 A |
| 10 | `strict_stack(rows)` | B2 | B2 | C3 | 1/3: `strict_` reads as "panics" |

## Part 2: what a failure name covers ((i) one row differs, (ii) all equal but not n, (iii) not n rows)

| Name | a | b | c | Covers all three |
|---|---|---|---|---|
| `WrongShape` | i ii iii (4) | i ii iii (4) | i (3) | 2/3 |
| `Ragged` | i (5) | i (5) | i (4) | 0/3 (precise for unequal rows only) |
| `ShapeMismatch` | i ii iii (4) | i ii iii (4) | i (4) | 2/3 |
| `DimensionMismatch` | ii iii (4) | ii iii (3) | i (3) | 0/3 (misses ragged rows) |
| `BadShape` | i ii iii (4) | i ii iii (4) | i (3) | 2/3 |
| `RaggedRows` | i (5) | i (5) | i (4) | 0/3 |

Reader c answered (i) for every line, so it doesn't separate the names. Kept: `ShapeMismatch`
(highest confidence among the names read as covering every case, and the name in the decided
D11 family's style). `Ragged` would be correct only for a failure that is just unequal rows.

## Part 3: loops as arguments and text in dotted operators

| # | Snippet | Builds an array? (a b c) | Keeps running after the answer? | Reading |
|---|---|---|---|---|
| 1 | `printl("#..#" .=? "#")` | maybe/maybe/yes | n/a | all three expect per-character bools; two say "or a compile error" (confidence 2, 2, 4). Nobody expects today's single `false`. |
| 2 | `max(loop w in words w.length default=0)` | no/no/yes | (needs all) | 3/3 correct |
| 3 | `all(loop line in lines line.length =? size)` | no/no/no | no/no/no | 3/3: no array, stops at the first false |
| 4 | `names .=? "bob"` | yes | n/a | 3/3 compare each name |
| 5 | `any(loop n in 1.. is_prime(n) and n >? 1000)` | no/no/no | no | 3/3 terminates |
| 6 | `(loop line in lines line.length =? size).all` | no/maybe/no | no | 3/3 correct; b unsure whether lazy (2) |
| 7 | `"#..#" as array<char>` | yes | n/a | 3/3 |
| 8 | `all([loop line in lines line.length =? size])` | yes/yes/yes | yes/yes/no | 3/3 builds the array; 2/3 every step runs |
| 9 | `sum(loop o in orders o.total)` | no/no/yes | (needs all) | 3/3 |
| 10 | `printl("#..#".chars .=? "#")` | yes | n/a | 3/3 |
| 11 | `(loop w in words w.upper).join(" ")` | no/maybe/yes | n/a | 3/3 |
| 12 | `all(loop line in lines { printl(line) line.length =? size })` | no | no | 3/3: printing stops at the first mismatch |

## Round 2 (brief2.md; guesses2-a/b/c.md): handler scope and text in dotted operators

Context given: unproven run-time failures don't compile; `or_throw`/`??` handle returned failures.

| # | Snippet | Reading | Matches design H / rule B? |
|---|---|---|---|
| 1 | `stack(rows) or_throw` | compiles; failure passed on | 3/3 |
| 2 | `stack(rows)` | c: doesn't compile (5); a, b: a union, "or doesn't compile" (3) | 1/3 firm, 2/3 hedged |
| 3 | `sum(stack(rows)) or_throw` | a, b: doesn't compile, `or_throw` covers `sum` only; c: covers stack | 2/3 |
| 4 | `stack(rows) ?? empty_grid` | default on failure | 3/3 |
| 5 | guard `if not all(loop r in rows r.length =? w) return ...` then `stack(rows)` | compiles; the guard proves it | 3/3 |
| 6 | `stack(frames) or_throw` | 3-D, failure passed on | 3/3 |
| 7 | `reshape(values h w) or_throw` | failure when h*w doesn't fit | 3/3 |
| 8 | `let g:array<char length=[h w]> \| ShapeMismatch = stack(rows)` | a, b: unclear (2); c: union | 1/3 (snippet flaw: `h`, `w` unbound) |
| 9 | `c .=? '#'` (c a char) | scalar bool | 3/3 |
| 10 | `s .=? '#'` | `array<bool>`, one per character | 3/3 |
| 11 | `s .=? t` | per character; two say lengths must be proven equal | 3/3 |
| 12 | `names .=? s` | one bool per name | 3/3 |

Rule B (strings act as their characters only when no operand is an array; a `char` stays one
value) is read exactly as specified by all three readers.
