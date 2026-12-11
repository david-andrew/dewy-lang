# Newcomer first drafts

Sixty programs written as a newcomer to Dewy would write them, frozen before
their first compile and kept here byte for byte. How many compile as written
is our measure of how Dewy feels to a newcomer.

- `rosetta/`: the first sweep (2026-12-10), thirty classic Rosetta Code tasks
  (matrices, sorting, search, puzzles, text, number theory).
- `sweep2/`: the second sweep (2026-12-10), thirty small applications
  (games, parsers, bookkeeping, simulations), with `app.log` and
  `fixtures/replace.txt` as the inputs two of them read.

Each sweep's `first.sha256` holds the hashes taken when its drafts were
frozen; never edit a draft. `expected/` holds the output each sweep checked
(the dice, maze, Monte Carlo and running-statistics programs are checked by
property in `tools/newcomer.py` instead).

`python3 -m tools.core newcomer` builds every draft, runs those that compile,
and prints the score. `record.json` names the drafts that compile today; a
recorded draft that stops compiling, or a run that differs from its record,
fails the command (and the full suite and the nightly run). When a change
makes more drafts compile, or deliberately fewer, update the record with
`--record` in the same commit.
