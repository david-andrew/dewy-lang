# A truncating integer quotient, round 1

A Go/Rust port sweep (domain sweep 12) needed C's, Go's and Rust's integer `/`: an exact quotient rounded toward zero.
Dewy has the remainder for it, `mod(a b kind='trunc')`, but not the quotient.

## What exists

- `a // b` floors; `a / b` of integers is an exact fraction.
- `mod(a b kind='floor'|'trunc'|'euclid')` gives the three remainders (LANGUAGE.md, integer operators); a free function by decision ("Not `rem`, not a method").
- `a.divmod(b)` on `int` (and `bigint`) is `[quotient=a//b remainder=a%b]`, floored (`lib/prelude/integers.dewy`); it takes no `kind`.
- `trunc(a / b)` goes through a float.
- Nothing in resources/discussion_points.md names a truncating division. D72 (few globals) keeps the numeric functions global and doesn't mention `mod` or `divmod`.

Today's exact spelling is `(a - mod(a b kind='trunc')) // b`, which every program below uses as its fallback.

## Cold read

Three fresh readers, given the expressions shuffled and nothing about Dewy's division; each gave the value of the call on `-7 2` and a confidence from 1 to 5.

| Entry | Reader 1 | Reader 2 | Reader 3 | Verdict |
|---|---|---|---|---|
| `div(-7 2 kind='trunc')` | -3 (5) | -3 (4) | -3 (5) | pass |
| `div_trunc(-7 2)` | -3 (5) | -3 (3) | -3 (5) | pass |
| `trunc_div(-7 2)` | -3 (5) | -3 (3) | -3 (5) | pass; two readers warned it would be confused with `div_trunc` |
| `quot(-7 2)` | -3, as Haskell's `quot` (3) | -3 (3) | -3 (3) | pass, weak: "the name doesn't state the rounding" |
| `(-7).divmod(2 kind='trunc')` | (-3, -1) (5) | (-3, -1) (3) | (-3, -1) (4) | pass |
| `div(-7 2 kind='floor')` | -4 (5) | -4 (4) | -4 (5) | pass |
| `div(-7 2 kind='euclid')` | -4 (4) | -4 (2) | -4 (4) | pass |
| `div(-7 -2 kind='euclid')` | 4 (4) | 4 (2) | 4 (4) | pass |
| `div(-7 2)` (default) | -4, unsure (3) | -4, unsure (2) | -4, unsure (2) | all guessed floor, the proposed default; all said the default isn't visible |
| `(-7).divmod(2)` (today) | (-4, 1), unsure (3) | (-4, 1), unsure (2) | (-4, 1) (3) | correct |

Every reader read `kind='trunc'` as C's division at 4–5.
The bare `div(-7 2)` was read as flooring by all three, matching `//` and `mod`'s default, but without confidence: a port that leaves out `kind=` gets Python's rounding, as `mod` already does.

## Programs

Five port-style programs in [domainsweep12-r1/](domainsweep12-r1/), marked as in [domainsweep11-r1.md](domainsweep11-r1.md): a line ending in `#P` uses the proposal, and the `#T` lines after it are today's spelling. Today's form of each compiles and runs.

| Program | Port | Why truncation matters |
|---|---|---|
| q1_itoa | Go `strconv.FormatInt`, any base | digits from the truncated remainder, quotient toward zero; `int64.min` needs no special case |
| q2_fixed | C ledger tax, `cents * bps / 10000` | a refund's tax must cancel its sale's (`-164` against `164`; floored it is `-165`) |
| q3_rust_ops | Rust's `/`, `%`, `div_euclid`, `rem_euclid` table | checks `a == b*q + r` for each kind and sign |
| q4_tzoffset | Go's `±HH:MM` from minutes | -330 is -5 h -30 min; floored, -6 h +30 min |
| q5_center | C text layout, `(box - text) / 2` | a label 3 columns too wide starts 1 left, not 2 |

## Grades

Obvious, discoverable, concise, safe by default and complete, 1–5, against Python, Go, Rust, TypeScript and Swift.

| Program | Obvious | Discoverable | Concise | Safe | Complete | Notes |
|---|---|---|---|---|---|---|
| q1 | 5 | 5 | 5 | 5 | 5 | `div` and `mod` with the same `kind=`, side by side |
| q2 | 5 | 5 | 5 | 5 | 5 | exact for any `int`; Python has no exact truncating quotient (`int(a/b)` is a float) and TypeScript's `Math.trunc(a/b)` neither |
| q3 | 5 | 5 | 5 | 5 | 5 | one name, three kinds, for Rust's four methods |
| q4 | 5 | 5 | 4 | 5 | 5 | `divmod(kind='trunc')` gives both, but its record unpacks as `[quotient as h remainder as m]`; separate `div` and `mod` read better. That is how `divmod` returns today, not this question |
| q5 | 5 | 5 | 5 | 5 | 5 | |

24 of 25 at 5. The 4 is `divmod`'s existing record result, outside this question.
Against Go, Rust, C and Swift, `div(a b kind='trunc')` is longer than `a / b`, but in Dewy `/` is exact division, and a port already writes C's `%` as `mod(a b kind='trunc')`, so the quotient takes the same shape.
`div_trunc` read as well but would leave `mod` with `kind=` and `div` with a suffix.

## Proving bounds

`//` gets bounds today: `n // 100` for `0 <=? n <=? 999` indexes a 10-element array, and `n // 10 <=? n` holds for `n >=? 0`.
`mod(n 10 kind='trunc')` gets none: q1 needed `$runtime_assert -base <? d and d <? base` before `DIGITS[d.abs()]`, because `mod` is a plain prelude function.
If `div` were written the same way, it would get no bounds either. It should share `//`'s analysis:
- with `a >=? 0` and `b >? 0`, every kind equals `a // b` and takes its facts;
- otherwise `|div(a b)| <=? |a|`;
- `int64.min` divided by `-1` is the exact `int`, as `//` gives.

`mod`'s `trunc` and `euclid` kinds should get their remainder bounds at the same time: `-|b| <? r <? |b|`, and `0 <=? r <? |b|`.

## Recommendations

1. `div(a b kind='floor'|'trunc'|'euclid')`, with `kind='floor'` the default (equal to `//`), the same operands as `mod` and a divisor proven nonzero. A global beside `mod` under D72.
2. `a.divmod(b kind=…)` takes the same `kind`, giving `[quotient=div(a b kind) remainder=mod(a b kind)]`. The kind set is the existing one applied to a sibling, so it's included in the same question.
3. Taken without asking: `div` gets `//`'s bounds; `mod`'s `trunc` and `euclid` remainders get theirs.
4. The sweep's message finding fits here: integer `/` assigned to an integer should name both `//` and `div(a b kind='trunc')` ("C's `/` truncates: `div(a b kind='trunc')`").
