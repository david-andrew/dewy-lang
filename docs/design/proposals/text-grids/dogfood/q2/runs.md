# Today-variants, run by the coordinator (master 6be2b72d0, this desktop)

| File | Result |
|---|---|
| 02-day03-trusting.today | `[true false false; false true false; false false true]` |
| 03-rsvp-names.today | `[false true false true]`, `[true false true true]` |
| 04-box-ids-hamming.today | `[false false true false false]`, `1` |
| 05-unicode-names.today | grapheme counts correct for `Zoë`, a flag, a ZWJ family; `[false true]` |
| 11-generic-helpers.today | `false`, `true`, `[true false false true]`, `[false false false false]` |

All five ran as the writer expected. `.in?` doesn't exist today (probe `z1`: "expected a member name"),
so the report's `.in?` container rule is out of scope (noted in round1.md).
